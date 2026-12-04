
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_roles
from app.core.datetime_utils import ensure_utc, utc_now
from app.db.session import get_db
from app.models.employee import Employee
from app.models.leave import LeaveRequest
from app.models.user import User, UserRole
from app.schemas.leave import LeaveRequestCreate, LeaveRequestRead, LeaveReviewRequest
from app.services.audit_service import record_audit

router = APIRouter(prefix="/api/leaves", tags=["Leave Management"])


def _serialize_leave(lv: LeaveRequest, emp: Employee) -> LeaveRequestRead:
    days_count = (lv.end_date - lv.start_date).days + 1
    return LeaveRequestRead(
        id=lv.id,
        employee_id=lv.employee_id,
        employee_code=emp.employee_code,
        employee_name=emp.full_name,
        base_lobby=emp.base_lobby,
        leave_type=lv.leave_type,
        start_date=lv.start_date,
        end_date=lv.end_date,
        days_count=days_count,
        reason=lv.reason,
        status=lv.status,
        review_notes=lv.review_notes,
        reviewed_at=ensure_utc(lv.reviewed_at),
        created_at=ensure_utc(lv.created_at) or lv.created_at,
    )


@router.get("", response_model=list[LeaveRequestRead])
def list_leaves(
    status_filter: str | None = Query(default=None, alias="status", max_length=24),
    employee_id: int | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(LeaveRequest, Employee).join(Employee, LeaveRequest.employee_id == Employee.id)

    if current_user.role == UserRole.CREW.value:
        my_emp = db.query(Employee).filter(Employee.user_id == current_user.id).first()
        if not my_emp:
            return []
        query = query.filter(LeaveRequest.employee_id == my_emp.id)
    elif employee_id is not None:
        query = query.filter(LeaveRequest.employee_id == employee_id)

    if status_filter:
        query = query.filter(LeaveRequest.status == status_filter)

    rows = query.order_by(LeaveRequest.created_at.desc()).all()
    return [_serialize_leave(lv, emp) for lv, emp in rows]


@router.post("", response_model=LeaveRequestRead, status_code=status.HTTP_201_CREATED)
def create_leave_request(
    payload: LeaveRequestCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if current_user.role == UserRole.AUDITOR.value:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Auditors have read-only access and cannot submit leave requests.",
        )

    if current_user.role == UserRole.CREW.value:
        emp = db.query(Employee).filter(Employee.user_id == current_user.id).first()
        if not emp:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Linked crew profile not found.")
        if payload.employee_id is not None and payload.employee_id != emp.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Crew members can only submit leave requests for themselves.",
            )
    else:
        if payload.employee_id is None:
            emp = db.query(Employee).filter(Employee.user_id == current_user.id).first()
            if not emp:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="Please specify employee_id for this leave request.",
                )
        else:
            emp = db.query(Employee).filter(Employee.id == payload.employee_id).first()
            if not emp:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Employee not found.")

    overlap = (
        db.query(LeaveRequest)
        .filter(
            LeaveRequest.employee_id == emp.id,
            LeaveRequest.status.in_(["PENDING", "APPROVED"]),
            LeaveRequest.start_date <= payload.end_date,
            LeaveRequest.end_date >= payload.start_date,
        )
        .first()
    )
    if overlap:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Overlaps with existing {overlap.status.lower()} leave ({overlap.start_date} to {overlap.end_date}).",
        )

    lv = LeaveRequest(
        employee_id=emp.id,
        leave_type=payload.leave_type,
        start_date=payload.start_date,
        end_date=payload.end_date,
        reason=payload.reason.strip(),
        status="PENDING",
    )
    db.add(lv)
    db.flush()
    record_audit(
        db,
        actor=current_user,
        action="LEAVE_REQUEST_CREATE",
        entity_type="LEAVE_REQUEST",
        entity_id=lv.id,
        summary=f"Submitted {lv.leave_type} leave ({lv.start_date} to {lv.end_date}) for {emp.employee_code}.",
    )
    db.commit()
    db.refresh(lv)
    return _serialize_leave(lv, emp)


@router.post("/{leave_id}/review", response_model=LeaveRequestRead)
def review_leave_request(
    leave_id: int,
    payload: LeaveReviewRequest,
    current_user: User = Depends(require_roles([UserRole.ADMIN, UserRole.SUPERVISOR])),
    db: Session = Depends(get_db),
):
    lv = db.query(LeaveRequest).filter(LeaveRequest.id == leave_id).first()
    if not lv:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Leave request not found.")
    if lv.status != "PENDING":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Leave request already processed ({lv.status}).",
        )

    emp = db.query(Employee).filter(Employee.id == lv.employee_id).first()
    assert emp is not None

    lv.status = payload.decision
    lv.review_notes = payload.review_notes
    lv.reviewed_by_id = current_user.id
    lv.reviewed_at = utc_now()

    today = utc_now().date()
    if payload.decision == "APPROVED" and lv.start_date <= today <= lv.end_date:
        emp.status = "ON_LEAVE"

    record_audit(
        db,
        actor=current_user,
        action=f"LEAVE_{payload.decision}",
        entity_type="LEAVE_REQUEST",
        entity_id=lv.id,
        summary=f"{payload.decision} leave request #{lv.id} for {emp.employee_code}.",
        details={"review_notes": payload.review_notes},
    )
    db.commit()
    db.refresh(lv)
    return _serialize_leave(lv, emp)
