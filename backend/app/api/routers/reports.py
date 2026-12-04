import csv
import io
import json
from datetime import date, timedelta

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_roles
from app.core.datetime_utils import compute_qualification_status, ensure_utc, utc_now
from app.core.security import sanitize_csv_cell
from app.db.session import get_db
from app.models.employee import Employee, Qualification
from app.models.leave import LeaveRequest
from app.models.roster import DutyRoster
from app.models.user import User, UserRole
from app.schemas.report import (
    CrewHoursReportRow,
    DashboardSummary,
    ImportResult,
    LobbyAvailability,
    TrainingComplianceRow,
)
from app.services.audit_service import record_audit
from app.services.employee_service import compute_employee_metrics

router = APIRouter(prefix="/api/reports", tags=["Dashboard, Reports & Import/Export"])


@router.get("/dashboard", response_model=DashboardSummary)
def get_dashboard_summary(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    now = utc_now()
    horizon = now + timedelta(hours=48)
    employees = db.query(Employee).all()
    rosters = db.query(DutyRoster).filter(DutyRoster.status != "CANCELLED").all()
    quals = db.query(Qualification).all()
    pending_leaves = db.query(LeaveRequest).filter(LeaveRequest.status == "PENDING").count()

    signed_on_cnt = sum(1 for r in rosters if r.status == "SIGNED_ON")
    scheduled_48h_cnt = 0
    warning_duties_cnt = 0
    for r in rosters:
        r_start = ensure_utc(r.scheduled_start)
        if r.status == "SCHEDULED" and r_start and now <= r_start <= horizon:
            scheduled_48h_cnt += 1
        if r.rule_warnings_json:
            warning_duties_cnt += 1

    expiring_cnt = sum(1 for q in quals if compute_qualification_status(q.expires_at) == "EXPIRING_SOON")
    expired_cnt = sum(1 for q in quals if compute_qualification_status(q.expires_at) == "EXPIRED")

    lobby_map: dict[str, dict[str, int]] = {}
    for emp in employees:
        bucket = lobby_map.setdefault(
            emp.base_lobby,
            {"total": 0, "available": 0, "signed_on": 0, "on_leave": 0, "training_hold": 0},
        )
        bucket["total"] += 1
        metrics = compute_employee_metrics(db, emp)
        flag = metrics["availability_flag"]
        if flag == "ON_DUTY":
            bucket["signed_on"] += 1
        elif flag == "ON_LEAVE":
            bucket["on_leave"] += 1
        elif flag in ("TRAINING_HOLD", "INACTIVE"):
            bucket["training_hold"] += 1
        else:
            bucket["available"] += 1

    lobby_breakdown = [
        LobbyAvailability(
            base_lobby=lobby,
            total_crew=vals["total"],
            available_crew=vals["available"],
            signed_on_crew=vals["signed_on"],
            on_leave_crew=vals["on_leave"],
            training_hold_crew=vals["training_hold"],
        )
        for lobby, vals in sorted(lobby_map.items())
    ]

    return DashboardSummary(
        total_employees=len(employees),
        active_employees=sum(1 for e in employees if e.status == "ACTIVE"),
        signed_on_duties=signed_on_cnt,
        scheduled_duties_next_48h=scheduled_48h_cnt,
        pending_leave_requests=pending_leaves,
        expiring_qualifications=expiring_cnt,
        expired_qualifications=expired_cnt,
        duties_with_rule_warnings=warning_duties_cnt,
        lobby_breakdown=lobby_breakdown,
        prototype_notice=(
            "PROTOTYPE / DEMO DATA: Synthetic crew records and configurable rules only. "
            "Review all duty/rest thresholds against current official Indian Railways rules."
        ),
    )


@router.get("/crew-hours", response_model=list[CrewHoursReportRow])
def get_crew_hours_report(
    base_lobby: str | None = Query(default=None),
    current_user: User = Depends(require_roles([UserRole.ADMIN, UserRole.SUPERVISOR, UserRole.AUDITOR])),
    db: Session = Depends(get_db),
):
    query = db.query(Employee).order_by(Employee.employee_code.asc())
    if base_lobby:
        query = query.filter(Employee.base_lobby == base_lobby)
    employees = query.all()

    rows: list[CrewHoursReportRow] = []
    for emp in employees:
        rosters = (
            db.query(DutyRoster)
            .filter(DutyRoster.employee_id == emp.id, DutyRoster.status != "CANCELLED")
            .all()
        )
        completed_cnt = sum(1 for r in rosters if r.status == "COMPLETED")
        scheduled_cnt = sum(1 for r in rosters if r.status in ("SCHEDULED", "SIGNED_ON"))
        warning_cnt = sum(1 for r in rosters if r.rule_warnings_json)

        total_hours = 0.0
        for r in rosters:
            s = ensure_utc(r.actual_sign_on or r.scheduled_start)
            e = ensure_utc(r.actual_sign_off or r.scheduled_end)
            if s and e and e > s:
                total_hours += (e - s).total_seconds() / 3600.0

        metrics = compute_employee_metrics(db, emp)
        rows.append(
            CrewHoursReportRow(
                employee_id=emp.id,
                employee_code=emp.employee_code,
                full_name=emp.full_name,
                crew_category=emp.crew_category,
                base_lobby=emp.base_lobby,
                completed_duties=completed_cnt,
                scheduled_duties=scheduled_cnt,
                total_duty_hours=round(total_hours, 1),
                hours_last_14_days=metrics["hours_last_14_days"],
                warning_duties_count=warning_cnt,
            )
        )
    return rows


@router.get("/training-compliance", response_model=list[TrainingComplianceRow])
def get_training_compliance_report(
    status_filter: str | None = Query(default=None, alias="status"),
    current_user: User = Depends(require_roles([UserRole.ADMIN, UserRole.SUPERVISOR, UserRole.AUDITOR])),
    db: Session = Depends(get_db),
):
    today = utc_now().date()
    rows_db = (
        db.query(Qualification, Employee)
        .join(Employee, Qualification.employee_id == Employee.id)
        .order_by(Qualification.expires_at.asc())
        .all()
    )
    output: list[TrainingComplianceRow] = []
    for q, emp in rows_db:
        q_status = compute_qualification_status(q.expires_at, today)
        if status_filter and q_status != status_filter:
            continue
        output.append(
            TrainingComplianceRow(
                employee_id=emp.id,
                employee_code=emp.employee_code,
                full_name=emp.full_name,
                base_lobby=emp.base_lobby,
                qual_type=q.qual_type,
                title=q.title,
                code=q.code,
                expires_at=q.expires_at.isoformat(),
                status=q_status,
                days_remaining=(q.expires_at - today).days,
            )
        )
    return output


@router.get("/export/crew-hours.csv")
def export_crew_hours_csv(
    current_user: User = Depends(require_roles([UserRole.ADMIN, UserRole.SUPERVISOR, UserRole.AUDITOR])),
    db: Session = Depends(get_db),
):
    rows = get_crew_hours_report(base_lobby=None, current_user=current_user, db=db)
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow([
        "Employee Code (Demo)",
        "Full Name",
        "Category",
        "Base Lobby",
        "Completed Duties",
        "Scheduled/Active Duties",
        "Total Duty Hours",
        "14-Day Rolling Hours",
        "Duties With Rule Warnings",
    ])
    for row in rows:
        writer.writerow([
            sanitize_csv_cell(row.employee_code),
            sanitize_csv_cell(row.full_name),
            sanitize_csv_cell(row.crew_category),
            sanitize_csv_cell(row.base_lobby),
            row.completed_duties,
            row.scheduled_duties,
            row.total_duty_hours,
            row.hours_last_14_days,
            row.warning_duties_count,
        ])

    record_audit(
        db,
        actor=current_user,
        action="REPORT_EXPORT_CSV",
        entity_type="REPORT",
        entity_id="crew-hours",
        summary=f"Exported crew hours CSV report ({len(rows)} rows).",
    )
    db.commit()

    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=rcms_demo_crew_hours.csv"},
    )


@router.get("/export/rosters.csv")
def export_rosters_csv(
    current_user: User = Depends(require_roles([UserRole.ADMIN, UserRole.SUPERVISOR, UserRole.AUDITOR])),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(DutyRoster, Employee)
        .join(Employee, DutyRoster.employee_id == Employee.id)
        .order_by(DutyRoster.scheduled_start.desc())
        .all()
    )
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow([
        "Duty Code",
        "Employee Code",
        "Employee Name",
        "Duty Type",
        "Base Lobby",
        "Sign On Station",
        "Sign Off Station",
        "Scheduled Start UTC",
        "Scheduled End UTC",
        "Actual Sign On UTC",
        "Actual Sign Off UTC",
        "Status",
        "Train Reference",
        "Override Reason",
    ])
    for r, emp in rows:
        writer.writerow([
            sanitize_csv_cell(r.duty_code),
            sanitize_csv_cell(emp.employee_code),
            sanitize_csv_cell(emp.full_name),
            sanitize_csv_cell(r.duty_type),
            sanitize_csv_cell(r.base_lobby),
            sanitize_csv_cell(r.sign_on_station),
            sanitize_csv_cell(r.sign_off_station),
            r.scheduled_start.isoformat() if r.scheduled_start else "",
            r.scheduled_end.isoformat() if r.scheduled_end else "",
            r.actual_sign_on.isoformat() if r.actual_sign_on else "",
            r.actual_sign_off.isoformat() if r.actual_sign_off else "",
            sanitize_csv_cell(r.status),
            sanitize_csv_cell(r.train_reference or ""),
            sanitize_csv_cell(r.override_reason or ""),
        ])

    record_audit(
        db,
        actor=current_user,
        action="REPORT_EXPORT_CSV",
        entity_type="REPORT",
        entity_id="rosters",
        summary=f"Exported duty rosters CSV report ({len(rows)} rows).",
    )
    db.commit()

    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=rcms_demo_rosters.csv"},
    )


@router.post("/import/employees", response_model=ImportResult)
async def import_employees(
    file: UploadFile = File(...),
    current_user: User = Depends(require_roles([UserRole.ADMIN, UserRole.SUPERVISOR])),
    db: Session = Depends(get_db),
):
    raw_bytes = await file.read()
    if len(raw_bytes) > 2 * 1024 * 1024:
        raise HTTPException(status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, detail="File exceeds 2 MB limit.")

    text = raw_bytes.decode("utf-8-sig", errors="replace")
    filename = (file.filename or "").lower()

    records: list[dict] = []
    if filename.endswith(".json"):
        try:
            parsed = json.loads(text)
            if not isinstance(parsed, list):
                raise ValueError("JSON root must be an array of employee objects.")
            records = parsed
        except Exception as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Invalid JSON: {exc}") from exc
    elif filename.endswith(".csv"):
        reader = csv.DictReader(io.StringIO(text))
        records = list(reader)
    else:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported file format. Upload a .csv or .json file.",
        )

    created = 0
    skipped = 0
    errors: list[str] = []
    valid_categories = {"LP", "ALP", "GUARD", "CONTROLLER"}

    for idx, row in enumerate(records, start=1):
        code = str(row.get("employee_code") or "").strip().upper()
        name = str(row.get("full_name") or "").strip()
        designation = str(row.get("designation") or "").strip()
        category = str(row.get("crew_category") or "").strip().upper()
        lobby = str(row.get("base_lobby") or "").strip().upper()
        division = str(row.get("division_code") or "DEMO-DIV").strip().upper()

        if not code or not name or not designation or not lobby:
            errors.append(f"Row {idx}: missing required fields (employee_code, full_name, designation, base_lobby).")
            skipped += 1
            continue
        if category not in valid_categories:
            errors.append(f"Row {idx} ({code}): invalid crew_category '{category}'. Must be one of {sorted(valid_categories)}.")
            skipped += 1
            continue
        if db.query(Employee).filter(Employee.employee_code == code).first():
            errors.append(f"Row {idx} ({code}): duplicate employee_code skipped.")
            skipped += 1
            continue

        doj_raw = row.get("date_of_joining")
        doj: date | None = None
        if doj_raw:
            try:
                doj = date.fromisoformat(str(doj_raw).strip())
            except ValueError:
                errors.append(f"Row {idx} ({code}): invalid date_of_joining '{doj_raw}' (expected YYYY-MM-DD).")
                skipped += 1
                continue

        emp = Employee(
            employee_code=code,
            full_name=name,
            designation=designation,
            crew_category=category,
            base_lobby=lobby,
            division_code=division,
            traction_badge=str(row.get("traction_badge") or "ELECTRIC").strip().upper(),
            medical_category=str(row.get("medical_category") or "A1").strip().upper(),
            status="ACTIVE",
            phone=str(row.get("phone") or "") or None,
            email=str(row.get("email") or "") or None,
            date_of_joining=doj,
            is_demo_record=True,
        )
        db.add(emp)
        created += 1

    record_audit(
        db,
        actor=current_user,
        action="BULK_IMPORT_EMPLOYEES",
        entity_type="EMPLOYEE",
        summary=f"Bulk imported {created} crew profiles ({skipped} skipped) from {file.filename}.",
    )
    db.commit()
    return ImportResult(created_count=created, skipped_count=skipped, errors=errors[:25])
