from datetime import UTC, datetime, timedelta

from sqlalchemy.orm import Session

from app.models.employee import Employee
from app.models.leave import LeaveRequest
from app.models.roster import DutyRoster
from app.models.rule import RuleConfig
from app.services.rule_engine import evaluate_roster_rules


def test_compliant_duty_passes_without_warnings(db_session: Session):
    emp = db_session.query(Employee).filter(Employee.employee_code == "DEMO-LP-008").first()
    assert emp is not None
    start = datetime.now(UTC) + timedelta(days=5, hours=8)
    end = start + timedelta(hours=8)

    result = evaluate_roster_rules(
        db_session,
        employee=emp,
        duty_type="RUNNING",
        sign_on_station="NDLS-DEMO",
        sign_off_station="AGC-OUT-DEMO",
        scheduled_start=start,
        scheduled_end=end,
    )
    assert result.is_allowed is True
    assert result.has_blocks is False
    assert result.has_warnings is False


def test_max_continuous_duty_hours_triggers_warning_and_configurable_block(db_session: Session):
    emp = db_session.query(Employee).filter(Employee.employee_code == "DEMO-LP-008").first()
    assert emp is not None
    start = datetime.now(UTC) + timedelta(days=5, hours=8)
    end = start + timedelta(hours=11, minutes=30)

    res = evaluate_roster_rules(
        db_session,
        employee=emp,
        duty_type="RUNNING",
        sign_on_station="NDLS-DEMO",
        sign_off_station="AGC-OUT-DEMO",
        scheduled_start=start,
        scheduled_end=end,
    )
    assert res.has_warnings is True
    assert any(w.rule_code == "MAX_CONTINUOUS_DUTY_HOURS" for w in res.warnings)

    # Reconfigure rule to BLOCK
    rule = db_session.query(RuleConfig).filter(RuleConfig.code == "MAX_CONTINUOUS_DUTY_HOURS").first()
    assert rule is not None
    rule.severity = "BLOCK"
    db_session.commit()

    res_blocked = evaluate_roster_rules(
        db_session,
        employee=emp,
        duty_type="RUNNING",
        sign_on_station="NDLS-DEMO",
        sign_off_station="AGC-OUT-DEMO",
        scheduled_start=start,
        scheduled_end=end,
    )
    assert res_blocked.is_allowed is False
    assert res_blocked.has_blocks is True
    assert any(b.rule_code == "MAX_CONTINUOUS_DUTY_HOURS" for b in res_blocked.blocks)


def test_min_home_rest_hours_violation(db_session: Session):
    emp = db_session.query(Employee).filter(Employee.employee_code == "DEMO-LP-008").first()
    assert emp is not None
    base = datetime.now(UTC).replace(minute=0, second=0, microsecond=0) + timedelta(days=6)

    prior = DutyRoster(
        duty_code="TEST-PRIOR-HOME",
        employee_id=emp.id,
        duty_type="RUNNING",
        base_lobby=emp.base_lobby,
        sign_on_station="AGC-OUT-DEMO",
        sign_off_station=emp.base_lobby,
        scheduled_start=base,
        scheduled_end=base + timedelta(hours=8),
        status="COMPLETED",
    )
    db_session.add(prior)
    db_session.commit()

    # Schedule next duty with only 6 hours rest at home (minimum default is 16h)
    next_start = base + timedelta(hours=14)
    next_end = next_start + timedelta(hours=6)

    res = evaluate_roster_rules(
        db_session,
        employee=emp,
        duty_type="RUNNING",
        sign_on_station=emp.base_lobby,
        sign_off_station="AGC-OUT-DEMO",
        scheduled_start=next_start,
        scheduled_end=next_end,
    )
    assert any(w.rule_code == "MIN_HOME_REST_HOURS" for w in res.warnings)


def test_expired_qualification_and_approved_leave_detection(db_session: Session):
    # DEMO-GD-007 has expired Medical PME in seed data
    emp_expired = db_session.query(Employee).filter(Employee.employee_code == "DEMO-GD-007").first()
    assert emp_expired is not None
    start = datetime.now(UTC) + timedelta(days=4, hours=9)
    res_qual = evaluate_roster_rules(
        db_session,
        employee=emp_expired,
        duty_type="RUNNING",
        sign_on_station="BCT-DEMO",
        sign_off_station="BRC-OUT-DEMO",
        scheduled_start=start,
        scheduled_end=start + timedelta(hours=7),
    )
    assert any(w.rule_code == "REQUIRE_VALID_MEDICAL_AND_TRAINING" for w in res_qual.warnings)

    # Approved leave overlap triggers BLOCK
    emp_ok = db_session.query(Employee).filter(Employee.employee_code == "DEMO-LP-008").first()
    assert emp_ok is not None
    leave_day = (datetime.now(UTC) + timedelta(days=10)).date()
    db_session.add(
        LeaveRequest(
            employee_id=emp_ok.id,
            leave_type="CL",
            start_date=leave_day,
            end_date=leave_day,
            reason="Test leave block",
            status="APPROVED",
        )
    )
    db_session.commit()

    lv_start = datetime.combine(leave_day, datetime.min.time(), tzinfo=UTC) + timedelta(hours=8)
    res_leave = evaluate_roster_rules(
        db_session,
        employee=emp_ok,
        duty_type="RUNNING",
        sign_on_station="NDLS-DEMO",
        sign_off_station="AGC-OUT-DEMO",
        scheduled_start=lv_start,
        scheduled_end=lv_start + timedelta(hours=6),
    )
    assert res_leave.is_allowed is False
    assert any(b.rule_code == "BLOCK_ON_APPROVED_LEAVE" for b in res_leave.blocks)


def test_consecutive_night_duties_rule(db_session: Session):
    emp = db_session.query(Employee).filter(Employee.employee_code == "DEMO-LP-008").first()
    assert emp is not None
    base_day = datetime.now(UTC).replace(hour=23, minute=0, second=0, microsecond=0) + timedelta(days=15)
    for idx in range(4):
        s = base_day + timedelta(days=idx)
        db_session.add(
            DutyRoster(
                duty_code=f"NIGHT-{idx}",
                employee_id=emp.id,
                duty_type="RUNNING",
                base_lobby=emp.base_lobby,
                sign_on_station=emp.base_lobby,
                sign_off_station=emp.base_lobby,
                scheduled_start=s,
                scheduled_end=s + timedelta(hours=5),
                status="SCHEDULED",
            )
        )
    db_session.commit()

    fifth_start = base_day + timedelta(days=4)
    res = evaluate_roster_rules(
        db_session,
        employee=emp,
        duty_type="RUNNING",
        sign_on_station=emp.base_lobby,
        sign_off_station=emp.base_lobby,
        scheduled_start=fifth_start,
        scheduled_end=fifth_start + timedelta(hours=5),
    )
    assert any(w.rule_code == "MAX_CONSECUTIVE_NIGHT_DUTIES" for w in res.warnings)
