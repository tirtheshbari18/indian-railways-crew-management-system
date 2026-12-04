
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_roles
from app.core.datetime_utils import ensure_utc
from app.db.session import get_db
from app.models.rule import RuleConfig
from app.models.user import User, UserRole
from app.schemas.rule import RuleConfigRead, RuleConfigUpdate
from app.services.audit_service import record_audit

router = APIRouter(prefix="/api/rules", tags=["Configurable Rule Engine"])


def _serialize_rule(rule: RuleConfig) -> RuleConfigRead:
    return RuleConfigRead(
        id=rule.id,
        code=rule.code,
        name=rule.name,
        description=rule.description,
        threshold_value=rule.threshold_value,
        unit=rule.unit,
        severity=rule.severity,
        is_enabled=rule.is_enabled,
        official_review_note=rule.official_review_note,
        updated_at=ensure_utc(rule.updated_at) or rule.updated_at,
    )


@router.get("", response_model=list[RuleConfigRead])
def list_rules(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rules = db.query(RuleConfig).order_by(RuleConfig.id.asc()).all()
    return [_serialize_rule(r) for r in rules]


@router.patch("/{rule_code}", response_model=RuleConfigRead)
def update_rule(
    rule_code: str,
    payload: RuleConfigUpdate,
    current_user: User = Depends(require_roles([UserRole.ADMIN])),
    db: Session = Depends(get_db),
):
    rule = db.query(RuleConfig).filter(RuleConfig.code == rule_code).first()
    if not rule:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Rule not found.")

    changes = payload.model_dump(exclude_unset=True)
    for field, value in changes.items():
        setattr(rule, field, value)
    rule.updated_by_id = current_user.id

    record_audit(
        db,
        actor=current_user,
        action="RULE_UPDATE",
        entity_type="RULE_CONFIG",
        entity_id=rule.code,
        summary=f"Updated configurable rule '{rule.code}'.",
        details=changes,
    )
    db.commit()
    db.refresh(rule)
    return _serialize_rule(rule)
