
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_roles
from app.db.session import get_db
from app.models.employee import Employee, Qualification
from app.models.user import User, UserRole
from app.schemas.employee import (
    EmployeeCreate,
    EmployeeDetailRead,
    EmployeeRead,
    EmployeeUpdate,
    QualificationCreate,
    QualificationRead,
)
from app.services.audit_service import record_audit
from app.services.employee_service import (
    build_qualification_read,
    can_view_unmasked_pii,
    serialize_employee,
)

router = APIRouter(prefix="/api/employees", tags=["Employees & Qualifications"])


@router.get("", response_model=list[EmployeeRead])
def list_employees(
    search: str | None = Query(default=None, max_length=80),
    base_lobby: str | None = Query(default=None, max_length=40),
    crew_category: str | None = Query(default=None, max_length=32),
    status_filter: str | None = Query(default=None, alias="status", max_length=32),
    availability: str | None = Query(default=None, max_length=32),
    reveal_pii: bool = Query(default=False),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(Employee).order_by(Employee.employee_code.asc())
    if base_lobby:
        query = query.filter(Employee.base_lobby == base_lobby)
    if crew_category:
        query = query.filter(Employee.crew_category == crew_category)
    if status_filter:
        query = query.filter(Employee.status == status_filter)
    if search:
        term = f"%{search.strip()}%"
        query = query.filter(
            (Employee.full_name.ilike(term))
            | (Employee.employee_code.ilike(term))
            | (Employee.designation.ilike(term))
        )

    employees = query.all()
    if reveal_pii and current_user.role in (UserRole.ADMIN.value, UserRole.SUPERVISOR.value):
        record_audit(
            db,
            actor=current_user,
            action="PII_REVEAL_LIST",
            entity_type="EMPLOYEE",
            summary=f"Revealed personal contact info in employee directory ({len(employees)} records).",
        )
        db.commit()

    results: list[EmployeeRead] = []
    for emp in employees:
        item = serialize_employee(db, emp, current_user, reveal_pii=reveal_pii)
        if availability and item.availability_flag != availability:
            continue
        results.append(item)
    return results


@router.get("/{employee_id}", response_model=EmployeeDetailRead)
def get_employee_detail(
    employee_id: int,
    reveal_pii: bool = Query(default=False),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    emp = db.query(Employee).filter(Employee.id == employee_id).first()
    if not emp:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Employee not found.")

    if reveal_pii and not can_view_unmasked_pii(current_user, emp):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Permission denied to unmask personal contact data for another employee.",
        )

    if reveal_pii:
        record_audit(
            db,
            actor=current_user,
            action="PII_REVEAL_DETAIL",
            entity_type="EMPLOYEE",
            entity_id=emp.id,
            summary=f"Viewed unmasked contact details for {emp.employee_code}.",
        )
        db.commit()

    return serialize_employee(db, emp, current_user, reveal_pii=reveal_pii, include_details=True)


@router.post("", response_model=EmployeeDetailRead, status_code=status.HTTP_201_CREATED)
def create_employee(
    payload: EmployeeCreate,
    current_user: User = Depends(require_roles([UserRole.ADMIN, UserRole.SUPERVISOR])),
    db: Session = Depends(get_db),
):
    code = payload.employee_code.strip().upper()
    if db.query(Employee).filter(Employee.employee_code == code).first():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Employee code '{code}' already exists.",
        )

    emp = Employee(
        employee_code=code,
        user_id=payload.user_id,
        full_name=payload.full_name.strip(),
        designation=payload.designation.strip(),
        crew_category=payload.crew_category,
        base_lobby=payload.base_lobby.strip().upper(),
        division_code=payload.division_code.strip().upper(),
        traction_badge=payload.traction_badge.strip().upper(),
        medical_category=payload.medical_category.strip().upper(),
        status=payload.status,
        phone=payload.phone,
        email=payload.email,
        emergency_contact=payload.emergency_contact,
        date_of_joining=payload.date_of_joining,
        is_demo_record=True,
    )
    db.add(emp)
    db.flush()
    record_audit(
        db,
        actor=current_user,
        action="EMPLOYEE_CREATE",
        entity_type="EMPLOYEE",
        entity_id=emp.id,
        summary=f"Created crew profile {emp.employee_code} ({emp.full_name}).",
    )
    db.commit()
    db.refresh(emp)
    return serialize_employee(db, emp, current_user, reveal_pii=True, include_details=True)


@router.patch("/{employee_id}", response_model=EmployeeDetailRead)
def update_employee(
    employee_id: int,
    payload: EmployeeUpdate,
    current_user: User = Depends(require_roles([UserRole.ADMIN, UserRole.SUPERVISOR])),
    db: Session = Depends(get_db),
):
    emp = db.query(Employee).filter(Employee.id == employee_id).first()
    if not emp:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Employee not found.")

    changes = payload.model_dump(exclude_unset=True)
    for field, value in changes.items():
        if isinstance(value, str) and field in ("base_lobby", "division_code", "traction_badge", "medical_category"):
            value = value.strip().upper()
        setattr(emp, field, value)

    record_audit(
        db,
        actor=current_user,
        action="EMPLOYEE_UPDATE",
        entity_type="EMPLOYEE",
        entity_id=emp.id,
        summary=f"Updated crew profile {emp.employee_code}.",
        details={"updated_fields": list(changes.keys())},
    )
    db.commit()
    db.refresh(emp)
    return serialize_employee(db, emp, current_user, reveal_pii=True, include_details=True)


@router.post("/{employee_id}/qualifications", response_model=QualificationRead, status_code=status.HTTP_201_CREATED)
def add_qualification(
    employee_id: int,
    payload: QualificationCreate,
    current_user: User = Depends(require_roles([UserRole.ADMIN, UserRole.SUPERVISOR])),
    db: Session = Depends(get_db),
):
    emp = db.query(Employee).filter(Employee.id == employee_id).first()
    if not emp:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Employee not found.")

    qual = Qualification(
        employee_id=emp.id,
        qual_type=payload.qual_type,
        title=payload.title.strip(),
        code=payload.code.strip().upper(),
        issued_at=payload.issued_at,
        expires_at=payload.expires_at,
        issuing_authority=payload.issuing_authority.strip(),
        notes=payload.notes,
    )
    db.add(qual)
    db.flush()
    record_audit(
        db,
        actor=current_user,
        action="QUALIFICATION_ADD",
        entity_type="QUALIFICATION",
        entity_id=qual.id,
        summary=f"Added {qual.qual_type} ({qual.code}) for {emp.employee_code}.",
    )
    db.commit()
    db.refresh(qual)
    return build_qualification_read(qual)


@router.delete("/{employee_id}/qualifications/{qual_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_qualification(
    employee_id: int,
    qual_id: int,
    current_user: User = Depends(require_roles([UserRole.ADMIN, UserRole.SUPERVISOR])),
    db: Session = Depends(get_db),
):
    qual = (
        db.query(Qualification)
        .filter(Qualification.id == qual_id, Qualification.employee_id == employee_id)
        .first()
    )
    if not qual:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Qualification not found.")

    record_audit(
        db,
        actor=current_user,
        action="QUALIFICATION_DELETE",
        entity_type="QUALIFICATION",
        entity_id=qual.id,
        summary=f"Removed qualification {qual.code} from employee #{employee_id}.",
    )
    db.delete(qual)
    db.commit()
    return None
