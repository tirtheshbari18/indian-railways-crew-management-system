import json
from datetime import UTC, date, datetime, timedelta

from sqlalchemy import func, or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import hash_password, verify_password
from app.models.audit import AuditLog
from app.models.employee import Employee, Qualification
from app.models.leave import LeaveRequest
from app.models.roster import DutyRoster
from app.models.rule import RuleConfig
from app.models.user import User, UserRole
from app.services.rule_engine import DEFAULT_RULES


def ensure_demo_users_present(db: Session) -> None:
    """Ensure all standard demo RBAC accounts exist and have valid hashes when DEMO_MODE is active."""
    if not get_settings().DEMO_MODE:
        return

    demo_specs = [
        ("admin_demo", "admin.demo@railcrew-proto.local", "Arjun Mehta (Demo Admin)", "DemoAdmin@2026", UserRole.ADMIN.value),
        ("supervisor_ndls", "supervisor.ndls@railcrew-proto.local", "Rajeshwar Nair (Demo Controller)", "DemoSup@2026", UserRole.SUPERVISOR.value),
        ("crew_lp001", "vikram.lp001@railcrew-proto.local", "Vikram Singhania (Demo LP)", "DemoCrew@2026", UserRole.CREW.value),
        ("crew_alp002", "priya.alp002@railcrew-proto.local", "Priya Deshmukh (Demo ALP)", "DemoCrew@2026", UserRole.CREW.value),
        ("auditor_demo", "auditor.demo@railcrew-proto.local", "Kavita Rao (Demo Auditor)", "DemoAudit@2026", UserRole.AUDITOR.value),
    ]
    for uname, email, full_name, pwd, role in demo_specs:
        try:
            existing = (
                db.query(User)
                .filter(
                    or_(
                        func.lower(User.username) == uname.lower(),
                        func.lower(User.email) == email.lower(),
                    )
                )
                .first()
            )
            if existing is None:
                db.add(
                    User(
                        username=uname,
                        email=email,
                        full_name=full_name,
                        hashed_password=hash_password(pwd),
                        role=role,
                        is_active=True,
                    )
                )
                db.commit()
            else:
                changed = False
                if not existing.is_active:
                    existing.is_active = True
                    changed = True
                if not verify_password(pwd, existing.hashed_password):
                    existing.hashed_password = hash_password(pwd)
                    changed = True
                if changed:
                    db.commit()
        except IntegrityError:
            db.rollback()


def seed_initial_data(db: Session) -> None:
    """Populate configurable rules and synthetic demo records if database is empty."""
    # 1. Ensure default configurable rules exist
    existing_rule_codes = {r.code for r in db.query(RuleConfig).all()}
    for rule_def in DEFAULT_RULES:
        if rule_def["code"] not in existing_rule_codes:
            db.add(RuleConfig(**rule_def))
    db.flush()

    # If users already exist, ensure demo accounts are present and do not duplicate full seed
    if db.query(User).count() > 0:
        db.commit()
        ensure_demo_users_present(db)
        return

    now = datetime.now(UTC).replace(minute=0, second=0, microsecond=0)
    today = date.today()

    # 2. Demo RBAC users
    admin_user = User(
        username="admin_demo",
        email="admin.demo@railcrew-proto.local",
        full_name="Arjun Mehta (Demo Admin)",
        hashed_password=hash_password("DemoAdmin@2026"),
        role=UserRole.ADMIN.value,
        is_active=True,
    )
    sup_user = User(
        username="supervisor_ndls",
        email="supervisor.ndls@railcrew-proto.local",
        full_name="Rajeshwar Nair (Demo Controller)",
        hashed_password=hash_password("DemoSup@2026"),
        role=UserRole.SUPERVISOR.value,
        is_active=True,
    )
    crew_user_1 = User(
        username="crew_lp001",
        email="vikram.lp001@railcrew-proto.local",
        full_name="Vikram Singhania (Demo LP)",
        hashed_password=hash_password("DemoCrew@2026"),
        role=UserRole.CREW.value,
        is_active=True,
    )
    crew_user_2 = User(
        username="crew_alp002",
        email="priya.alp002@railcrew-proto.local",
        full_name="Priya Deshmukh (Demo ALP)",
        hashed_password=hash_password("DemoCrew@2026"),
        role=UserRole.CREW.value,
        is_active=True,
    )
    auditor_user = User(
        username="auditor_demo",
        email="auditor.demo@railcrew-proto.local",
        full_name="Kavita Rao (Demo Auditor)",
        hashed_password=hash_password("DemoAudit@2026"),
        role=UserRole.AUDITOR.value,
        is_active=True,
    )
    db.add_all([admin_user, sup_user, crew_user_1, crew_user_2, auditor_user])
    db.flush()

    # 3. Synthetic demo employees
    emp_specs = [
        dict(
            employee_code="DEMO-LP-001",
            user_id=crew_user_1.id,
            full_name="Vikram Singhania",
            designation="Loco Pilot (Mail/Express)",
            crew_category="LP",
            base_lobby="NDLS-DEMO",
            division_code="DLI-DEMO",
            traction_badge="ELECTRIC",
            medical_category="A1",
            status="ACTIVE",
            phone="+91-9810011001",
            email="vikram.lp001@railcrew-proto.local",
            emergency_contact="Meera Singhania (+91-9810099001)",
            date_of_joining=today - timedelta(days=365 * 9),
        ),
        dict(
            employee_code="DEMO-ALP-002",
            user_id=crew_user_2.id,
            full_name="Priya Deshmukh",
            designation="Assistant Loco Pilot",
            crew_category="ALP",
            base_lobby="NDLS-DEMO",
            division_code="DLI-DEMO",
            traction_badge="ELECTRIC",
            medical_category="A1",
            status="ACTIVE",
            phone="+91-9810011002",
            email="priya.alp002@railcrew-proto.local",
            emergency_contact="Anil Deshmukh (+91-9810099002)",
            date_of_joining=today - timedelta(days=365 * 4),
        ),
        dict(
            employee_code="DEMO-GD-003",
            user_id=None,
            full_name="Suresh Kulkarni",
            designation="Train Manager (Guard)",
            crew_category="GUARD",
            base_lobby="NDLS-DEMO",
            division_code="DLI-DEMO",
            traction_badge="NA",
            medical_category="A2",
            status="ACTIVE",
            phone="+91-9810011003",
            email="suresh.gd003@railcrew-proto.local",
            emergency_contact="Sunita Kulkarni (+91-9810099003)",
            date_of_joining=today - timedelta(days=365 * 7),
        ),
        dict(
            employee_code="DEMO-LP-004",
            user_id=None,
            full_name="Mohammed Tariq",
            designation="Loco Pilot (Goods)",
            crew_category="LP",
            base_lobby="BCT-DEMO",
            division_code="MMCT-DEMO",
            traction_badge="DUAL",
            medical_category="A1",
            status="ACTIVE",
            phone="+91-9820011004",
            email="tariq.lp004@railcrew-proto.local",
            emergency_contact="Farah Tariq (+91-9820099004)",
            date_of_joining=today - timedelta(days=365 * 6),
        ),
        dict(
            employee_code="DEMO-ALP-005",
            user_id=None,
            full_name="Ananya Chatterjee",
            designation="Assistant Loco Pilot",
            crew_category="ALP",
            base_lobby="HWH-DEMO",
            division_code="HWH-DEMO",
            traction_badge="ELECTRIC",
            medical_category="A1",
            status="ACTIVE",
            phone="+91-9830011005",
            email="ananya.alp005@railcrew-proto.local",
            emergency_contact="Subhash Chatterjee (+91-9830099005)",
            date_of_joining=today - timedelta(days=365 * 3),
        ),
        dict(
            employee_code="DEMO-LP-006",
            user_id=None,
            full_name="Karthik Subramanian",
            designation="Loco Pilot (Passenger)",
            crew_category="LP",
            base_lobby="SBC-DEMO",
            division_code="SBC-DEMO",
            traction_badge="DIESEL",
            medical_category="A1",
            status="ACTIVE",
            phone="+91-9845011006",
            email="karthik.lp006@railcrew-proto.local",
            emergency_contact="Lakshmi S. (+91-9845099006)",
            date_of_joining=today - timedelta(days=365 * 8),
        ),
        dict(
            employee_code="DEMO-GD-007",
            user_id=None,
            full_name="Deepak Verma",
            designation="Train Manager (Guard)",
            crew_category="GUARD",
            base_lobby="BCT-DEMO",
            division_code="MMCT-DEMO",
            traction_badge="NA",
            medical_category="A2",
            status="TRAINING_HOLD",
            phone="+91-9820011007",
            email="deepak.gd007@railcrew-proto.local",
            emergency_contact="Rekha Verma (+91-9820099007)",
            date_of_joining=today - timedelta(days=365 * 5),
        ),
        dict(
            employee_code="DEMO-LP-008",
            user_id=None,
            full_name="Harpreet Kaur",
            designation="Loco Pilot (Mail/Express)",
            crew_category="LP",
            base_lobby="NDLS-DEMO",
            division_code="DLI-DEMO",
            traction_badge="ELECTRIC",
            medical_category="A1",
            status="ACTIVE",
            phone="+91-9810011008",
            email="harpreet.lp008@railcrew-proto.local",
            emergency_contact="Gurpreet Singh (+91-9810099008)",
            date_of_joining=today - timedelta(days=365 * 11),
        ),
        dict(
            employee_code="DEMO-ALP-009",
            user_id=None,
            full_name="Rohan Joshi",
            designation="Assistant Loco Pilot",
            crew_category="ALP",
            base_lobby="SBC-DEMO",
            division_code="SBC-DEMO",
            traction_badge="DIESEL",
            medical_category="A1",
            status="ON_LEAVE",
            phone="+91-9845011009",
            email="rohan.alp009@railcrew-proto.local",
            emergency_contact="Neha Joshi (+91-9845099009)",
            date_of_joining=today - timedelta(days=365 * 2),
        ),
        dict(
            employee_code="DEMO-CC-010",
            user_id=sup_user.id,
            full_name="Rajeshwar Nair",
            designation="Chief Crew Controller",
            crew_category="CONTROLLER",
            base_lobby="NDLS-DEMO",
            division_code="DLI-DEMO",
            traction_badge="NA",
            medical_category="B1",
            status="ACTIVE",
            phone="+91-9810011010",
            email="supervisor.ndls@railcrew-proto.local",
            emergency_contact="Divya Nair (+91-9810099010)",
            date_of_joining=today - timedelta(days=365 * 14),
        ),
    ]

    employees: dict[str, Employee] = {}
    for spec in emp_specs:
        emp = Employee(**spec, is_demo_record=True)
        db.add(emp)
        employees[spec["employee_code"]] = emp
    db.flush()

    # 4. Qualifications & Training Expiry records
    quals = []
    for code, emp in employees.items():
        if code == "DEMO-GD-007":
            # Intentionally expired Medical PME to showcase rule warning
            quals.append(
                Qualification(
                    employee_id=emp.id,
                    qual_type="MEDICAL_PME",
                    title="Periodical Medical Exam (A2)",
                    code=f"PME-{code}",
                    issued_at=today - timedelta(days=400),
                    expires_at=today - timedelta(days=12),
                    notes="Expired demo record — renewal scheduled.",
                )
            )
        else:
            pme_days = 18 if code == "DEMO-ALP-002" else 240
            quals.append(
                Qualification(
                    employee_id=emp.id,
                    qual_type="MEDICAL_PME",
                    title=f"Periodical Medical Exam ({emp.medical_category})",
                    code=f"PME-{code}",
                    issued_at=today - timedelta(days=150),
                    expires_at=today + timedelta(days=pme_days),
                )
            )

        refresher_days = 14 if code == "DEMO-LP-006" else 180
        quals.append(
            Qualification(
                employee_id=emp.id,
                qual_type="SAFETY_REFRESHER",
                title="Operating & Safety Refresher Course",
                code=f"SAFE-{code}",
                issued_at=today - timedelta(days=180),
                expires_at=today + timedelta(days=refresher_days),
            )
        )

        if emp.crew_category in ("LP", "ALP"):
            quals.append(
                Qualification(
                    employee_id=emp.id,
                    qual_type="TRACTION",
                    title=f"{emp.traction_badge.title()} Loco Competency (WAP-7/WDG-4 Demo)",
                    code=f"TRAC-{code}",
                    issued_at=today - timedelta(days=200),
                    expires_at=today + timedelta(days=320),
                )
            )
            quals.append(
                Qualification(
                    employee_id=emp.id,
                    qual_type="ROUTE_LRD",
                    title=f"{emp.base_lobby} Mainline Route Learning (LRD)",
                    code=f"LRD-{code}",
                    issued_at=today - timedelta(days=45),
                    expires_at=today + timedelta(days=45),
                )
            )
        quals.append(
            Qualification(
                employee_id=emp.id,
                qual_type="SIGNALLING",
                title="Automatic Signalling & Kavach Awareness (Demo)",
                code=f"SIG-{code}",
                issued_at=today - timedelta(days=90),
                expires_at=today + timedelta(days=275),
            )
        )
    db.add_all(quals)
    db.flush()

    # 5. Duty Rosters (past completed, currently signed on, and upcoming scheduled)
    sample_warning_json = json.dumps(
        [
            {
                "rule_code": "MAX_CONTINUOUS_DUTY_HOURS",
                "rule_name": "Maximum Continuous Duty Hours",
                "severity": "WARNING",
                "message": "Planned duty duration (11.0h) exceeds configured limit of 10.0h.",
                "actual_value": "11.0h",
                "threshold_value": "10.0h",
                "official_review_note": "Demo baseline inspired by running duty limits.",
            }
        ]
    )

    rosters = [
        # Completed history for LP-001
        DutyRoster(
            duty_code="DEMO-12001-A",
            employee_id=employees["DEMO-LP-001"].id,
            duty_type="RUNNING",
            base_lobby="NDLS-DEMO",
            sign_on_station="NDLS-DEMO",
            sign_off_station="CNB-OUT-DEMO",
            scheduled_start=now - timedelta(days=4, hours=10),
            scheduled_end=now - timedelta(days=4, hours=2),
            actual_sign_on=now - timedelta(days=4, hours=10),
            actual_sign_off=now - timedelta(days=4, hours=2),
            status="COMPLETED",
            train_reference="DEMO-EXP-101 (Synthetic)",
            notes="Completed outbound demo run.",
            created_by_id=sup_user.id,
        ),
        DutyRoster(
            duty_code="DEMO-12002-B",
            employee_id=employees["DEMO-LP-001"].id,
            duty_type="RUNNING",
            base_lobby="NDLS-DEMO",
            sign_on_station="CNB-OUT-DEMO",
            sign_off_station="NDLS-DEMO",
            scheduled_start=now - timedelta(days=3, hours=16),
            scheduled_end=now - timedelta(days=3, hours=5),
            actual_sign_on=now - timedelta(days=3, hours=16),
            actual_sign_off=now - timedelta(days=3, hours=5),
            status="COMPLETED",
            train_reference="DEMO-EXP-102 (Synthetic)",
            notes="Return leg completed with supervisor documented warning override.",
            rule_warnings_json=sample_warning_json,
            override_reason="Demo crew relief arranged at destination; documented for review.",
            created_by_id=sup_user.id,
        ),
        # Completed earlier shift for ALP-002 (ended 20h ago, so rested & ready)
        DutyRoster(
            duty_code="DEMO-12005-A",
            employee_id=employees["DEMO-ALP-002"].id,
            duty_type="SHUNTING",
            base_lobby="NDLS-DEMO",
            sign_on_station="NDLS-DEMO",
            sign_off_station="NDLS-DEMO",
            scheduled_start=now - timedelta(hours=28),
            scheduled_end=now - timedelta(hours=20),
            actual_sign_on=now - timedelta(hours=28),
            actual_sign_off=now - timedelta(hours=20),
            status="COMPLETED",
            train_reference="DEMO-SHUNT-09",
            created_by_id=sup_user.id,
        ),
        # Currently SIGNED_ON duties
        DutyRoster(
            duty_code="DEMO-12951-LIVE",
            employee_id=employees["DEMO-LP-004"].id,
            duty_type="RUNNING",
            base_lobby="BCT-DEMO",
            sign_on_station="BCT-DEMO",
            sign_off_station="BRC-OUT-DEMO",
            scheduled_start=now - timedelta(hours=3),
            scheduled_end=now + timedelta(hours=5),
            actual_sign_on=now - timedelta(hours=3),
            status="SIGNED_ON",
            train_reference="DEMO-FRT-404 (Synthetic)",
            notes="Active demo running shift.",
            created_by_id=sup_user.id,
        ),
        DutyRoster(
            duty_code="DEMO-12301-LIVE",
            employee_id=employees["DEMO-ALP-005"].id,
            duty_type="RUNNING",
            base_lobby="HWH-DEMO",
            sign_on_station="HWH-DEMO",
            sign_off_station="DGR-OUT-DEMO",
            scheduled_start=now - timedelta(hours=2),
            scheduled_end=now + timedelta(hours=6),
            actual_sign_on=now - timedelta(hours=2),
            status="SIGNED_ON",
            train_reference="DEMO-EXP-302 (Synthetic)",
            created_by_id=sup_user.id,
        ),
        # Upcoming SCHEDULED duties for Calendar & Self-service
        DutyRoster(
            duty_code="DEMO-12004-UP",
            employee_id=employees["DEMO-LP-001"].id,
            duty_type="RUNNING",
            base_lobby="NDLS-DEMO",
            sign_on_station="NDLS-DEMO",
            sign_off_station="AGC-OUT-DEMO",
            scheduled_start=now + timedelta(hours=4),
            scheduled_end=now + timedelta(hours=12),
            status="SCHEDULED",
            train_reference="DEMO-EXP-104 (Synthetic)",
            notes="Upcoming demo shift ready for Sign-On.",
            created_by_id=sup_user.id,
        ),
        DutyRoster(
            duty_code="DEMO-12004-ALP",
            employee_id=employees["DEMO-ALP-002"].id,
            duty_type="RUNNING",
            base_lobby="NDLS-DEMO",
            sign_on_station="NDLS-DEMO",
            sign_off_station="AGC-OUT-DEMO",
            scheduled_start=now + timedelta(hours=4),
            scheduled_end=now + timedelta(hours=12),
            status="SCHEDULED",
            train_reference="DEMO-EXP-104 (Synthetic)",
            created_by_id=sup_user.id,
        ),
        DutyRoster(
            duty_code="DEMO-12004-GD",
            employee_id=employees["DEMO-GD-003"].id,
            duty_type="RUNNING",
            base_lobby="NDLS-DEMO",
            sign_on_station="NDLS-DEMO",
            sign_off_station="AGC-OUT-DEMO",
            scheduled_start=now + timedelta(hours=4),
            scheduled_end=now + timedelta(hours=12),
            status="SCHEDULED",
            train_reference="DEMO-EXP-104 (Synthetic)",
            created_by_id=sup_user.id,
        ),
        DutyRoster(
            duty_code="DEMO-STBY-008",
            employee_id=employees["DEMO-LP-008"].id,
            duty_type="STANDBY",
            base_lobby="NDLS-DEMO",
            sign_on_station="NDLS-DEMO",
            sign_off_station="NDLS-DEMO",
            scheduled_start=now + timedelta(days=1, hours=6),
            scheduled_end=now + timedelta(days=1, hours=14),
            status="SCHEDULED",
            train_reference="STANDBY-LOBBY",
            created_by_id=sup_user.id,
        ),
        DutyRoster(
            duty_code="DEMO-PASS-006",
            employee_id=employees["DEMO-LP-006"].id,
            duty_type="RUNNING",
            base_lobby="SBC-DEMO",
            sign_on_station="SBC-DEMO",
            sign_off_station="MYS-OUT-DEMO",
            scheduled_start=now + timedelta(days=2, hours=2),
            scheduled_end=now + timedelta(days=2, hours=10),
            status="SCHEDULED",
            train_reference="DEMO-PASS-602 (Synthetic)",
            created_by_id=sup_user.id,
        ),
    ]
    db.add_all(rosters)
    db.flush()

    # 6. Leave requests
    leaves = [
        LeaveRequest(
            employee_id=employees["DEMO-ALP-009"].id,
            leave_type="LAP",
            start_date=today - timedelta(days=1),
            end_date=today + timedelta(days=3),
            reason="Family function (Synthetic Demo Leave).",
            status="APPROVED",
            reviewed_by_id=sup_user.id,
            review_notes="Approved in demo lobby roster.",
            reviewed_at=now - timedelta(days=2),
        ),
        LeaveRequest(
            employee_id=employees["DEMO-LP-001"].id,
            leave_type="CL",
            start_date=today + timedelta(days=5),
            end_date=today + timedelta(days=6),
            reason="Personal work (Demo Request).",
            status="PENDING",
        ),
        LeaveRequest(
            employee_id=employees["DEMO-GD-003"].id,
            leave_type="TRAINING_LEAVE",
            start_date=today + timedelta(days=7),
            end_date=today + timedelta(days=9),
            reason="Zonal Safety Seminar attendance (Demo).",
            status="PENDING",
        ),
    ]
    db.add_all(leaves)

    # 7. Initial Audit Log
    db.add(
        AuditLog(
            actor_id=admin_user.id,
            actor_username=admin_user.username,
            actor_role=admin_user.role,
            action="SYSTEM_SEED",
            entity_type="SYSTEM",
            entity_id="DEMO_INIT",
            summary="Initialized RCMS prototype database with clearly labelled synthetic demo data.",
            details_json=json.dumps({"employees": len(emp_specs), "rosters": len(rosters)}),
        )
    )
    db.commit()
