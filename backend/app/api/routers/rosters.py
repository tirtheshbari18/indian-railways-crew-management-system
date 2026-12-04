import json
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_roles
from app.core.datetime_utils import ensure_utc, utc_now
from app.db.session import get_db
from app.models.employee import Employee
from app.models.roster import DutyRoster
from app.models.user import User, UserRole
from app.schemas.roster import (
    DutyRosterCreate,
    DutyRosterRead,
    DutyRosterUpdate,
    RosterValidateRequest,
    RuleValidationResult,
    RuleViolation,
    SignOffRequest,
    SignOnRequest,
)
from app.services.audit_service import record_audit
from app.services.rule_engine import evaluate_roster_rules

router = APIRouter(prefix="/api/rosters", tags=["Duty Rosters & Sign-On/Off"])


def _serialize_roster(roster: DutyRoster, emp: Employee) -> DutyRosterRead:
    s_start = ensure_utc(roster.actual_sign_on or roster.scheduled_start)
    s_end = ensure_utc(roster.actual_sign_off or roster.scheduled_end)
    assert s_start is not None and s_end is not None
    duration = round(max(0.0, (s_end - s_start).total_seconds() / 3600.0), 2)

    warnings: list[RuleViolation] = []
    if roster.rule_warnings_json:
        try:
            raw = json.loads(roster.rule_warnings_json)
            warnings = [RuleViolation(**w) for w in raw]
        except Exception:
            warnings = []

    return DutyRosterRead(
        id=roster.id,
        duty_code=roster.duty_code,
        employee_id=roster.employee_id,
        employee_code=emp.employee_code,
        employee_name=emp.full_name,
        crew_category=emp.crew_category,
        duty_type=roster.duty_type,
        base_lobby=roster.base_lobby,
        sign_on_station=roster.sign_on_station,
        sign_off_station=roster.sign_off_station,
        scheduled_start=ensure_utc(roster.scheduled_start) or roster.scheduled_start,
        scheduled_end=ensure_utc(roster.scheduled_end) or roster.scheduled_end,
        actual_sign_on=ensure_utc(roster.actual_sign_on),
        actual_sign_off=ensure_utc(roster.actual_sign_off),
        duration_hours=duration,
        status=roster.status,
        train_reference=roster.train_reference,
        notes=roster.notes,
        rule_warnings=warnings,
        override_reason=roster.override_reason,
        created_at=ensure_utc(roster.created_at) or roster.created_at,
    )


@router.get("", response_model=list[DutyRosterRead])
def list_rosters(
    employee_id: int | None = Query(default=None),
    base_lobby: str | None = Query(default=None, max_length=40),
    status_filter: str | None = Query(default=None, alias="status", max_length=24),
    duty_type: str | None = Query(default=None, max_length=32),
    start_from: datetime | None = Query(default=None),
    end_to: datetime | None = Query(default=None),
    mine_only: bool = Query(default=False),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(DutyRoster, Employee).join(Employee, DutyRoster.employee_id == Employee.id)

    if mine_only or current_user.role == UserRole.CREW.value and employee_id is None and mine_only:
        my_emp = db.query(Employee).filter(Employee.user_id == current_user.id).first()
        if not my_emp:
            return []
        query = query.filter(DutyRoster.employee_id == my_emp.id)
    elif employee_id is not None:
        query = query.filter(DutyRoster.employee_id == employee_id)

    if base_lobby:
        query = query.filter(DutyRoster.base_lobby == base_lobby)
    if status_filter:
        query = query.filter(DutyRoster.status == status_filter)
    if duty_type:
        query = query.filter(DutyRoster.duty_type == duty_type)
    if start_from:
        query = query.filter(DutyRoster.scheduled_end >= ensure_utc(start_from))
    if end_to:
        query = query.filter(DutyRoster.scheduled_start <= ensure_utc(end_to))

    rows = query.order_by(DutyRoster.scheduled_start.asc()).all()
    return [_serialize_roster(r, emp) for r, emp in rows]


@router.post("/validate-preview", response_model=RuleValidationResult)
def validate_roster_preview(
    payload: RosterValidateRequest,
    current_user: User = Depends(require_roles([UserRole.ADMIN, UserRole.SUPERVISOR])),
    db: Session = Depends(get_db),
):
    emp = db.query(Employee).filter(Employee.id == payload.employee_id).first()
    if not emp:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Employee not found.")

    return evaluate_roster_rules(
        db,
        employee=emp,
        duty_type=payload.duty_type,
        sign_on_station=payload.sign_on_station,
        sign_off_station=payload.sign_off_station,
        scheduled_start=payload.scheduled_start,
        scheduled_end=payload.scheduled_end,
        exclude_roster_id=payload.exclude_roster_id,
    )


@router.post("", response_model=DutyRosterRead, status_code=status.HTTP_201_CREATED)
def create_roster(
    payload: DutyRosterCreate,
    current_user: User = Depends(require_roles([UserRole.ADMIN, UserRole.SUPERVISOR])),
    db: Session = Depends(get_db),
):
    emp = db.query(Employee).filter(Employee.id == payload.employee_id).first()
    if not emp:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Employee not found.")

    validation = evaluate_roster_rules(
        db,
        employee=emp,
        duty_type=payload.duty_type,
        sign_on_station=payload.sign_on_station,
        sign_off_station=payload.sign_off_station,
        scheduled_start=payload.scheduled_start,
        scheduled_end=payload.scheduled_end,
    )

    if validation.has_blocks:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={
                "message": "Roster assignment blocked by safety/scheduling rules.",
                "validation": validation.model_dump(),
            },
        )

    if validation.has_warnings and (not payload.override_reason or len(payload.override_reason.strip()) < 5):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={
                "message": "Configurable rule warning(s) triggered. Provide a documented override reason (min 5 chars) to proceed.",
                "validation": validation.model_dump(),
            },
        )

    warnings_json = (
        json.dumps([w.model_dump() for w in validation.warnings])
        if validation.warnings
        else None
    )

    roster = DutyRoster(
        duty_code=payload.duty_code.strip().upper(),
        employee_id=emp.id,
        duty_type=payload.duty_type,
        base_lobby=payload.base_lobby.strip().upper(),
        sign_on_station=payload.sign_on_station.strip().upper(),
        sign_off_station=payload.sign_off_station.strip().upper(),
        scheduled_start=ensure_utc(payload.scheduled_start),
        scheduled_end=ensure_utc(payload.scheduled_end),
        status="SCHEDULED",
        train_reference=payload.train_reference,
        notes=payload.notes,
        rule_warnings_json=warnings_json,
        override_reason=payload.override_reason.strip() if payload.override_reason else None,
        created_by_id=current_user.id,
    )
    db.add(roster)
    db.flush()

    action_name = "ROSTER_RULE_OVERRIDE" if validation.has_warnings else "ROSTER_CREATE"
    record_audit(
        db,
        actor=current_user,
        action=action_name,
        entity_type="DUTY_ROSTER",
        entity_id=roster.id,
        summary=(
            f"Assigned {roster.duty_code} ({roster.duty_type}) to {emp.employee_code}"
            + (f" with {len(validation.warnings)} warning override(s)." if validation.has_warnings else ".")
        ),
        details={
            "warnings": [w.rule_code for w in validation.warnings],
            "override_reason": roster.override_reason,
        },
    )
    db.commit()
    db.refresh(roster)
    return _serialize_roster(roster, emp)


@router.patch("/{roster_id}", response_model=DutyRosterRead)
def update_roster(
    roster_id: int,
    payload: DutyRosterUpdate,
    current_user: User = Depends(require_roles([UserRole.ADMIN, UserRole.SUPERVISOR])),
    db: Session = Depends(get_db),
):
    roster = db.query(DutyRoster).filter(DutyRoster.id == roster_id).first()
    if not roster:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Duty roster not found.")

    emp = db.query(Employee).filter(Employee.id == roster.employee_id).first()
    assert emp is not None

    new_start = ensure_utc(payload.scheduled_start or roster.scheduled_start)
    new_end = ensure_utc(payload.scheduled_end or roster.scheduled_end)
    assert new_start is not None and new_end is not None
    if new_end <= new_start:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Scheduled end must be after scheduled start.",
        )

    new_type = payload.duty_type or roster.duty_type
    new_on = (payload.sign_on_station or roster.sign_on_station).strip().upper()
    new_off = (payload.sign_off_station or roster.sign_off_station).strip().upper()

    if payload.status != "CANCELLED":
        validation = evaluate_roster_rules(
            db,
            employee=emp,
            duty_type=new_type,
            sign_on_station=new_on,
            sign_off_station=new_off,
            scheduled_start=new_start,
            scheduled_end=new_end,
            exclude_roster_id=roster.id,
        )
        if validation.has_blocks:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail={"message": "Update blocked by rules.", "validation": validation.model_dump()},
            )
        override_text = payload.override_reason if payload.override_reason is not None else roster.override_reason
        if validation.has_warnings and (not override_text or len(override_text.strip()) < 5):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail={
                    "message": "Rule warnings triggered; provide override_reason.",
                    "validation": validation.model_dump(),
                },
            )
        roster.rule_warnings_json = (
            json.dumps([w.model_dump() for w in validation.warnings]) if validation.warnings else None
        )
        roster.override_reason = override_text

    roster.duty_type = new_type
    roster.sign_on_station = new_on
    roster.sign_off_station = new_off
    roster.scheduled_start = new_start
    roster.scheduled_end = new_end
    if payload.train_reference is not None:
        roster.train_reference = payload.train_reference
    if payload.notes is not None:
        roster.notes = payload.notes
    if payload.status is not None:
        roster.status = payload.status

    record_audit(
        db,
        actor=current_user,
        action="ROSTER_UPDATE",
        entity_type="DUTY_ROSTER",
        entity_id=roster.id,
        summary=f"Updated duty roster {roster.duty_code} ({roster.status}).",
    )
    db.commit()
    db.refresh(roster)
    return _serialize_roster(roster, emp)


def _check_sign_permission(current_user: User, emp: Employee) -> None:
    if current_user.role in (UserRole.ADMIN.value, UserRole.SUPERVISOR.value):
        return
    if current_user.role == UserRole.CREW.value and emp.user_id == current_user.id:
        return
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="You can only sign on/off your own assigned duty.",
    )


@router.post("/{roster_id}/sign-on", response_model=DutyRosterRead)
def sign_on_duty(
    roster_id: int,
    payload: SignOnRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    roster = db.query(DutyRoster).filter(DutyRoster.id == roster_id).first()
    if not roster:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Duty roster not found.")
    emp = db.query(Employee).filter(Employee.id == roster.employee_id).first()
    assert emp is not None

    _check_sign_permission(current_user, emp)

    if roster.status != "SCHEDULED":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot sign on duty in status '{roster.status}'.",
        )

    sign_on_time = ensure_utc(payload.actual_sign_on) or utc_now()
    roster.actual_sign_on = sign_on_time
    roster.status = "SIGNED_ON"
    if payload.notes:
        roster.notes = f"{roster.notes}\n[Sign-On] {payload.notes}".strip() if roster.notes else f"[Sign-On] {payload.notes}"

    record_audit(
        db,
        actor=current_user,
        action="SIGN_ON",
        entity_type="DUTY_ROSTER",
        entity_id=roster.id,
        summary=f"{emp.employee_code} signed ON for duty {roster.duty_code}.",
        details={"actual_sign_on": sign_on_time.isoformat()},
    )
    db.commit()
    db.refresh(roster)
    return _serialize_roster(roster, emp)


@router.post("/{roster_id}/sign-off", response_model=DutyRosterRead)
def sign_off_duty(
    roster_id: int,
    payload: SignOffRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    roster = db.query(DutyRoster).filter(DutyRoster.id == roster_id).first()
    if not roster:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Duty roster not found.")
    emp = db.query(Employee).filter(Employee.id == roster.employee_id).first()
    assert emp is not None

    _check_sign_permission(current_user, emp)

    if roster.status != "SIGNED_ON":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot sign off duty in status '{roster.status}'. Must be SIGNED_ON first.",
        )

    sign_off_time = ensure_utc(payload.actual_sign_off) or utc_now()
    sign_on_ref = ensure_utc(roster.actual_sign_on or roster.scheduled_start)
    assert sign_on_ref is not None
    if sign_off_time <= sign_on_ref:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Sign-off timestamp must be after sign-on timestamp.",
        )

    roster.actual_sign_off = sign_off_time
    roster.status = "COMPLETED"
    if payload.notes:
        roster.notes = f"{roster.notes}\n[Sign-Off] {payload.notes}".strip() if roster.notes else f"[Sign-Off] {payload.notes}"

    record_audit(
        db,
        actor=current_user,
        action="SIGN_OFF",
        entity_type="DUTY_ROSTER",
        entity_id=roster.id,
        summary=f"{emp.employee_code} signed OFF from duty {roster.duty_code}.",
        details={"actual_sign_off": sign_off_time.isoformat()},
    )
    db.commit()
    db.refresh(roster)
    return _serialize_roster(roster, emp)


@router.post("/{roster_id}/cancel", response_model=DutyRosterRead)
def cancel_duty(
    roster_id: int,
    current_user: User = Depends(require_roles([UserRole.ADMIN, UserRole.SUPERVISOR])),
    db: Session = Depends(get_db),
):
    roster = db.query(DutyRoster).filter(DutyRoster.id == roster_id).first()
    if not roster:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Duty roster not found.")
    emp = db.query(Employee).filter(Employee.id == roster.employee_id).first()
    assert emp is not None

    if roster.status == "COMPLETED":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Completed duties cannot be cancelled.",
        )

    roster.status = "CANCELLED"
    record_audit(
        db,
        actor=current_user,
        action="ROSTER_CANCEL",
        entity_type="DUTY_ROSTER",
        entity_id=roster.id,
        summary=f"Cancelled duty roster {roster.duty_code} for {emp.employee_code}.",
    )
    db.commit()
    db.refresh(roster)
    return _serialize_roster(roster, emp)
