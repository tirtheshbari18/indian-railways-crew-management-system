
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import require_roles
from app.core.datetime_utils import ensure_utc
from app.db.session import get_db
from app.models.audit import AuditLog
from app.models.user import User, UserRole
from app.schemas.audit import AuditLogRead

router = APIRouter(prefix="/api/audit-logs", tags=["Audit Trail"])


@router.get("", response_model=list[AuditLogRead])
def list_audit_logs(
    action: str | None = Query(default=None, max_length=64),
    entity_type: str | None = Query(default=None, max_length=48),
    actor_username: str | None = Query(default=None, max_length=64),
    limit: int = Query(default=100, ge=1, le=500),
    current_user: User = Depends(require_roles([UserRole.ADMIN, UserRole.SUPERVISOR, UserRole.AUDITOR])),
    db: Session = Depends(get_db),
):
    query = db.query(AuditLog)
    if action:
        query = query.filter(AuditLog.action.ilike(f"%{action.strip()}%"))
    if entity_type:
        query = query.filter(AuditLog.entity_type == entity_type.strip().upper())
    if actor_username:
        query = query.filter(AuditLog.actor_username.ilike(f"%{actor_username.strip()}%"))

    logs = query.order_by(AuditLog.created_at.desc(), AuditLog.id.desc()).limit(limit).all()
    return [
        AuditLogRead(
            id=log.id,
            actor_id=log.actor_id,
            actor_username=log.actor_username,
            actor_role=log.actor_role,
            action=log.action,
            entity_type=log.entity_type,
            entity_id=log.entity_id,
            summary=log.summary,
            details_json=log.details_json,
            created_at=ensure_utc(log.created_at) or log.created_at,
        )
        for log in logs
    ]
