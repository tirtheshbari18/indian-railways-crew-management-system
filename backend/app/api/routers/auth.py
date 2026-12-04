
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.config import get_settings
from app.core.security import create_access_token, verify_password
from app.db.session import get_db
from app.models.employee import Employee
from app.models.user import User
from app.schemas.auth import DemoAccountInfo, LoginRequest, TokenResponse, UserRead
from app.services.audit_service import record_audit
from app.services.seed import ensure_demo_users_present, seed_initial_data

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


def _to_user_read(db: Session, user: User) -> UserRead:
    emp = db.query(Employee).filter(Employee.user_id == user.id).first()
    return UserRead(
        id=user.id,
        username=user.username,
        email=user.email,
        full_name=user.full_name,
        role=user.role,
        is_active=user.is_active,
        employee_id=emp.id if emp else None,
    )


def _find_user(db: Session, identifier: str) -> User | None:
    ident_lower = identifier.strip().lower()
    return (
        db.query(User)
        .filter(
            or_(
                func.lower(User.username) == ident_lower,
                func.lower(User.email) == ident_lower,
            )
        )
        .first()
    )


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    settings = get_settings()
    ident = payload.username.strip()
    user = _find_user(db, ident)
    if settings.DEMO_MODE and (
        user is None or not verify_password(payload.password, user.hashed_password)
    ):
        try:
            seed_initial_data(db)
            ensure_demo_users_present(db)
        except IntegrityError:
            db.rollback()
        user = _find_user(db, ident)

    if not user or not verify_password(payload.password, user.hashed_password):
        record_audit(
            db,
            actor=None,
            actor_username_override=payload.username.strip(),
            actor_role_override="UNKNOWN",
            action="LOGIN_FAILED",
            entity_type="USER",
            summary=f"Failed login attempt for username '{payload.username.strip()}'.",
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password.",
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is disabled.",
        )

    user_read = _to_user_read(db, user)
    token = create_access_token(
        subject=user.username,
        role=user.role,
        user_id=user.id,
        employee_id=user_read.employee_id,
    )
    record_audit(
        db,
        actor=user,
        action="LOGIN_SUCCESS",
        entity_type="USER",
        entity_id=user.id,
        summary=f"User '{user.username}' ({user.role}) logged in.",
    )
    db.commit()
    return TokenResponse(access_token=token, user=user_read)


@router.get("/me", response_model=UserRead)
def get_me(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return _to_user_read(db, current_user)


@router.get("/demo-accounts", response_model=list[DemoAccountInfo])
def list_demo_accounts():
    """Return non-secret demo account descriptions when DEMO_MODE is enabled."""
    settings = get_settings()
    if not settings.DEMO_MODE:
        return []
    return [
        DemoAccountInfo(
            username="admin_demo",
            role="ADMIN",
            full_name="Arjun Mehta (Demo Admin)",
            description="Full system access, configurable rule engine, bulk import, and audit logs.",
        ),
        DemoAccountInfo(
            username="supervisor_ndls",
            role="SUPERVISOR",
            full_name="Rajeshwar Nair (Demo Controller)",
            description="Lobby roster scheduling, sign-on/off, leave approvals, and crew management.",
        ),
        DemoAccountInfo(
            username="crew_lp001",
            role="CREW",
            full_name="Vikram Singhania (Demo Loco Pilot)",
            description="Employee self-service portal, own roster sign-on/off, rest meter, and leave requests.",
        ),
        DemoAccountInfo(
            username="auditor_demo",
            role="AUDITOR",
            full_name="Kavita Rao (Demo Auditor)",
            description="Read-only compliance reports, audit trail inspection, and PII-masked directory.",
        ),
    ]
