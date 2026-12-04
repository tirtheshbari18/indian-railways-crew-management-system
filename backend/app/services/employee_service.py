from datetime import timedelta

from sqlalchemy.orm import Session

from app.core.datetime_utils import compute_qualification_status, ensure_utc, utc_now
from app.core.security import mask_email, mask_phone
from app.models.employee import Employee, Qualification
from app.models.leave import LeaveRequest
from app.models.roster import DutyRoster
from app.models.user import User, UserRole
from app.schemas.employee import EmployeeDetailRead, EmployeeRead, QualificationRead


def can_view_unmasked_pii(viewer: User, target_employee: Employee) -> bool:
    """Determine if the requesting user can see unmasked personal contact info."""
    if viewer.role in (UserRole.ADMIN.value, UserRole.SUPERVISOR.value):
        return True
    if viewer.role == UserRole.CREW.value and target_employee.user_id == viewer.id:
        return True
    return False


def build_qualification_read(q: Qualification) -> QualificationRead:
    status = compute_qualification_status(q.expires_at)
    days_remaining = (q.expires_at - utc_now().date()).days
    return QualificationRead(
        id=q.id,
        employee_id=q.employee_id,
        qual_type=q.qual_type,  # type: ignore[arg-type]
        title=q.title,
        code=q.code,
        issued_at=q.issued_at,
        expires_at=q.expires_at,
        issuing_authority=q.issuing_authority,
        notes=q.notes,
        status=status,
        days_remaining=days_remaining,
        created_at=q.created_at,
    )


def compute_employee_metrics(db: Session, emp: Employee) -> dict:
    now = utc_now()
    two_weeks_ago = now - timedelta(days=14)

    rosters = (
        db.query(DutyRoster)
        .filter(DutyRoster.employee_id == emp.id, DutyRoster.status != "CANCELLED")
        .order_by(DutyRoster.scheduled_start.asc())
        .all()
    )

    hours_14d = 0.0
    last_completed_end = None
    currently_signed_on = False
    for r in rosters:
        r_start = ensure_utc(r.actual_sign_on or r.scheduled_start)
        r_end = ensure_utc(r.actual_sign_off or r.scheduled_end)
        assert r_start is not None and r_end is not None

        if r.status == "SIGNED_ON":
            currently_signed_on = True

        if r_end >= two_weeks_ago and r_start <= now:
            o_start = max(r_start, two_weeks_ago)
            o_end = min(r_end, now)
            if o_end > o_start:
                hours_14d += (o_end - o_start).total_seconds() / 3600.0

        if r.status == "COMPLETED" and r_end <= now:
            if last_completed_end is None or r_end > last_completed_end:
                last_completed_end = r_end

    rest_hours: float | None = None
    if last_completed_end is not None and not currently_signed_on:
        rest_hours = round((now - last_completed_end).total_seconds() / 3600.0, 1)

    # Check approved leave today
    today = now.date()
    on_approved_leave_today = (
        db.query(LeaveRequest)
        .filter(
            LeaveRequest.employee_id == emp.id,
            LeaveRequest.status == "APPROVED",
            LeaveRequest.start_date <= today,
            LeaveRequest.end_date >= today,
        )
        .first()
        is not None
    )

    quals = db.query(Qualification).filter(Qualification.employee_id == emp.id).all()
    expiring_cnt = sum(1 for q in quals if compute_qualification_status(q.expires_at) == "EXPIRING_SOON")
    expired_cnt = sum(1 for q in quals if compute_qualification_status(q.expires_at) == "EXPIRED")

    if emp.status != "ACTIVE" or on_approved_leave_today:
        avail_flag = "ON_LEAVE" if on_approved_leave_today or emp.status == "ON_LEAVE" else emp.status
    elif currently_signed_on:
        avail_flag = "ON_DUTY"
    elif rest_hours is not None and rest_hours < 16.0:
        avail_flag = "IN_REST"
    else:
        avail_flag = "AVAILABLE"

    return {
        "expiring_qualifications_count": expiring_cnt,
        "expired_qualifications_count": expired_cnt,
        "hours_last_14_days": round(hours_14d, 1),
        "rest_hours_since_last_duty": rest_hours,
        "availability_flag": avail_flag,
        "qualifications": quals,
    }


def serialize_employee(
    db: Session, emp: Employee, viewer: User, *, reveal_pii: bool = False, include_details: bool = False
) -> EmployeeRead | EmployeeDetailRead:
    metrics = compute_employee_metrics(db, emp)
    unmasked = reveal_pii and can_view_unmasked_pii(viewer, emp)

    phone = emp.phone if unmasked else mask_phone(emp.phone)
    email = emp.email if unmasked else mask_email(emp.email)
    emergency = emp.emergency_contact if unmasked else ("Protected (RBAC Masked)" if emp.emergency_contact else None)

    base_kwargs = dict(
        id=emp.id,
        employee_code=emp.employee_code,
        user_id=emp.user_id,
        full_name=emp.full_name,
        designation=emp.designation,
        crew_category=emp.crew_category,
        base_lobby=emp.base_lobby,
        division_code=emp.division_code,
        traction_badge=emp.traction_badge,
        medical_category=emp.medical_category,
        status=emp.status,
        phone=phone,
        email=email,
        emergency_contact=emergency,
        pii_masked=not unmasked,
        date_of_joining=emp.date_of_joining,
        is_demo_record=emp.is_demo_record,
        expiring_qualifications_count=metrics["expiring_qualifications_count"],
        expired_qualifications_count=metrics["expired_qualifications_count"],
        hours_last_14_days=metrics["hours_last_14_days"],
        rest_hours_since_last_duty=metrics["rest_hours_since_last_duty"],
        availability_flag=metrics["availability_flag"],
    )
    if include_details:
        quals: list[QualificationRead] = [build_qualification_read(q) for q in metrics["qualifications"]]
        return EmployeeDetailRead(**base_kwargs, qualifications=quals)
    return EmployeeRead(**base_kwargs)
