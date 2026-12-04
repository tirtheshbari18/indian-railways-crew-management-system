from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from app.core.datetime_utils import compute_qualification_status, ensure_utc
from app.models.employee import Employee, Qualification
from app.models.leave import LeaveRequest
from app.models.roster import DutyRoster
from app.models.rule import RuleConfig
from app.schemas.roster import RuleValidationResult, RuleViolation

DEFAULT_RULES = [
    {
        "code": "MAX_CONTINUOUS_DUTY_HOURS",
        "name": "Maximum Continuous Duty Hours",
        "description": "Flags or blocks a single duty shift exceeding configured continuous hours.",
        "threshold_value": 10.0,
        "unit": "hours",
        "severity": "WARNING",
        "is_enabled": True,
        "official_review_note": (
            "Demo baseline inspired by running duty limits; must be reviewed against current "
            "official HOER / Railway Board rules."
        ),
    },
    {
        "code": "MIN_HOME_REST_HOURS",
        "name": "Minimum Home Headquarters Rest",
        "description": "Minimum rest hours required after signing off at the crew member's base lobby.",
        "threshold_value": 16.0,
        "unit": "hours",
        "severity": "WARNING",
        "is_enabled": True,
        "official_review_note": (
            "Configurable prototype threshold; verify against official HQ rest rules for crew category."
        ),
    },
    {
        "code": "MIN_OUTSTATION_REST_HOURS",
        "name": "Minimum Outstation Rest",
        "description": "Minimum rest hours required after signing off at an outstation lobby.",
        "threshold_value": 8.0,
        "unit": "hours",
        "severity": "WARNING",
        "is_enabled": True,
        "official_review_note": (
            "Configurable prototype threshold; verify against official outstation rest directives."
        ),
    },
    {
        "code": "MAX_FORTNIGHTLY_HOURS",
        "name": "Maximum 14-Day Cumulative Duty Hours",
        "description": "Rolling 14-day cumulative duty hours ceiling across scheduled and completed shifts.",
        "threshold_value": 104.0,
        "unit": "hours",
        "severity": "WARNING",
        "is_enabled": True,
        "official_review_note": (
            "Illustrative 14-day ceiling; review against current HOER classification and statutory hours."
        ),
    },
    {
        "code": "MAX_CONSECUTIVE_NIGHT_DUTIES",
        "name": "Maximum Consecutive Night Duties",
        "description": "Limits consecutive duties overlapping night hours (22:00-06:00).",
        "threshold_value": 4.0,
        "unit": "duties",
        "severity": "WARNING",
        "is_enabled": True,
        "official_review_note": (
            "Configurable fatigue management guideline; review against current Railway Board night duty circulars."
        ),
    },
    {
        "code": "REQUIRE_VALID_MEDICAL_AND_TRAINING",
        "name": "Valid Medical & Safety Training Check",
        "description": "Checks for expired Medical PME, Safety Refresher, or Traction/LRD certifications.",
        "threshold_value": 1.0,
        "unit": "flag",
        "severity": "WARNING",
        "is_enabled": True,
        "official_review_note": (
            "Prototype safety check; confirm statutory competency/medical grounding rules with Zonal HQ."
        ),
    },
    {
        "code": "BLOCK_ON_APPROVED_LEAVE",
        "name": "Conflict with Approved Leave / Inactive Status",
        "description": "Prevents assigning duties when crew member is on approved leave or inactive.",
        "threshold_value": 1.0,
        "unit": "flag",
        "severity": "BLOCK",
        "is_enabled": True,
        "official_review_note": (
            "Operational safeguard; review leave cancellation / recall rules with Crew Control SOP."
        ),
    },
]


def _overlaps_night_window(start_dt: datetime, end_dt: datetime) -> bool:
    """Return True if [start_dt, end_dt] overlaps 22:00-06:00 on any covered day."""
    cursor = start_dt
    while cursor < end_dt:
        if cursor.hour >= 22 or cursor.hour < 6:
            return True
        cursor += timedelta(hours=1)
    # Also check end_dt minute if short boundary crossing
    if end_dt.hour < 6 or (end_dt.hour == 22 and end_dt.minute > 0) or end_dt.hour > 22:
        return True
    return False


def _add_violation(
    warnings: list[RuleViolation],
    blocks: list[RuleViolation],
    violation: RuleViolation,
) -> None:
    if violation.severity == "BLOCK":
        blocks.append(violation)
    else:
        warnings.append(violation)


def evaluate_roster_rules(
    db: Session,
    *,
    employee: Employee,
    duty_type: str,
    sign_on_station: str,
    sign_off_station: str,
    scheduled_start: datetime,
    scheduled_end: datetime,
    exclude_roster_id: int | None = None,
) -> RuleValidationResult:
    """Evaluate all enabled configurable rules and hard conflict checks for a proposed roster."""
    start_utc = ensure_utc(scheduled_start)
    end_utc = ensure_utc(scheduled_end)
    assert start_utc is not None and end_utc is not None

    rules_list = db.query(RuleConfig).all()
    rules: dict[str, RuleConfig] = {r.code: r for r in rules_list}

    warnings: list[RuleViolation] = []
    blocks: list[RuleViolation] = []

    duration_hours = (end_utc - start_utc).total_seconds() / 3600.0

    # 1. Intrinsic overlap check: never allow double-booking an active shift
    existing_duties = (
        db.query(DutyRoster)
        .filter(
            DutyRoster.employee_id == employee.id,
            DutyRoster.status != "CANCELLED",
        )
        .order_by(DutyRoster.scheduled_start.asc())
        .all()
    )
    if exclude_roster_id is not None:
        existing_duties = [d for d in existing_duties if d.id != exclude_roster_id]

    for d in existing_duties:
        d_start = ensure_utc(d.actual_sign_on or d.scheduled_start)
        d_end = ensure_utc(d.actual_sign_off or d.scheduled_end)
        assert d_start is not None and d_end is not None
        if start_utc < d_end and end_utc > d_start:
            blocks.append(
                RuleViolation(
                    rule_code="NO_OVERLAPPING_DUTY",
                    rule_name="Overlapping Duty Assignment",
                    severity="BLOCK",
                    message=(
                        f"Overlaps with existing duty {d.duty_code} "
                        f"({d_start.strftime('%Y-%m-%d %H:%M')} - {d_end.strftime('%Y-%m-%d %H:%M')} UTC)."
                    ),
                    actual_value=d.duty_code,
                    threshold_value="No overlap",
                    official_review_note="Core scheduling integrity constraint.",
                )
            )

    # 2. Approved leave & employee status check
    leave_rule = rules.get("BLOCK_ON_APPROVED_LEAVE")
    if leave_rule and leave_rule.is_enabled:
        if employee.status in ("INACTIVE", "ON_LEAVE"):
            _add_violation(
                warnings,
                blocks,
                RuleViolation(
                    rule_code=leave_rule.code,
                    rule_name=leave_rule.name,
                    severity=leave_rule.severity,  # type: ignore[arg-type]
                    message=f"Employee {employee.employee_code} currently has status '{employee.status}'.",
                    actual_value=employee.status,
                    threshold_value="ACTIVE",
                    official_review_note=leave_rule.official_review_note,
                ),
            )

        duty_start_date = start_utc.date()
        duty_end_date = end_utc.date()
        overlapping_leaves = (
            db.query(LeaveRequest)
            .filter(
                LeaveRequest.employee_id == employee.id,
                LeaveRequest.status == "APPROVED",
                LeaveRequest.start_date <= duty_end_date,
                LeaveRequest.end_date >= duty_start_date,
            )
            .all()
        )
        for lv in overlapping_leaves:
            _add_violation(
                warnings,
                blocks,
                RuleViolation(
                    rule_code=leave_rule.code,
                    rule_name=leave_rule.name,
                    severity=leave_rule.severity,  # type: ignore[arg-type]
                    message=(
                        f"Conflicts with approved {lv.leave_type} leave "
                        f"({lv.start_date.isoformat()} to {lv.end_date.isoformat()})."
                    ),
                    actual_value=f"{lv.start_date}..{lv.end_date}",
                    threshold_value="No approved leave overlap",
                    official_review_note=leave_rule.official_review_note,
                ),
            )

    # 3. Max continuous duty hours
    max_duty_rule = rules.get("MAX_CONTINUOUS_DUTY_HOURS")
    if max_duty_rule and max_duty_rule.is_enabled:
        if duration_hours > max_duty_rule.threshold_value:
            _add_violation(
                warnings,
                blocks,
                RuleViolation(
                    rule_code=max_duty_rule.code,
                    rule_name=max_duty_rule.name,
                    severity=max_duty_rule.severity,  # type: ignore[arg-type]
                    message=(
                        f"Planned duty duration ({duration_hours:.1f}h) exceeds configured limit "
                        f"of {max_duty_rule.threshold_value:.1f}h."
                    ),
                    actual_value=f"{duration_hours:.1f}h",
                    threshold_value=f"{max_duty_rule.threshold_value:.1f}h",
                    official_review_note=max_duty_rule.official_review_note,
                ),
            )

    # 4. Rest period check against immediately preceding duty
    prev_duty: DutyRoster | None = None
    for d in existing_duties:
        d_end = ensure_utc(d.actual_sign_off or d.scheduled_end)
        assert d_end is not None
        if d_end <= start_utc:
            prev_duty = d

    if prev_duty is not None:
        prev_end = ensure_utc(prev_duty.actual_sign_off or prev_duty.scheduled_end)
        assert prev_end is not None
        rest_hours = (start_utc - prev_end).total_seconds() / 3600.0
        at_home_lobby = prev_duty.sign_off_station.upper() == employee.base_lobby.upper()
        rest_rule = rules.get("MIN_HOME_REST_HOURS" if at_home_lobby else "MIN_OUTSTATION_REST_HOURS")
        if rest_rule and rest_rule.is_enabled and rest_hours < rest_rule.threshold_value:
            location_label = "home headquarters" if at_home_lobby else "outstation"
            _add_violation(
                warnings,
                blocks,
                RuleViolation(
                    rule_code=rest_rule.code,
                    rule_name=rest_rule.name,
                    severity=rest_rule.severity,  # type: ignore[arg-type]
                    message=(
                        f"Only {rest_hours:.1f}h rest after prior duty {prev_duty.duty_code} "
                        f"at {location_label} ({prev_duty.sign_off_station}); "
                        f"configured minimum is {rest_rule.threshold_value:.1f}h."
                    ),
                    actual_value=f"{rest_hours:.1f}h",
                    threshold_value=f"{rest_rule.threshold_value:.1f}h",
                    official_review_note=rest_rule.official_review_note,
                ),
            )

    # 5. Rolling 14-day cumulative duty hours
    fortnight_rule = rules.get("MAX_FORTNIGHTLY_HOURS")
    if fortnight_rule and fortnight_rule.is_enabled:
        window_start = end_utc - timedelta(days=14)
        cumulative = duration_hours
        for d in existing_duties:
            d_start = ensure_utc(d.actual_sign_on or d.scheduled_start)
            d_end = ensure_utc(d.actual_sign_off or d.scheduled_end)
            assert d_start is not None and d_end is not None
            if d_end >= window_start and d_start <= end_utc:
                overlap_start = max(d_start, window_start)
                overlap_end = min(d_end, end_utc)
                if overlap_end > overlap_start:
                    cumulative += (overlap_end - overlap_start).total_seconds() / 3600.0
        if cumulative > fortnight_rule.threshold_value:
            _add_violation(
                warnings,
                blocks,
                RuleViolation(
                    rule_code=fortnight_rule.code,
                    rule_name=fortnight_rule.name,
                    severity=fortnight_rule.severity,  # type: ignore[arg-type]
                    message=(
                        f"14-day cumulative duty hours ({cumulative:.1f}h) exceed configured cap "
                        f"of {fortnight_rule.threshold_value:.1f}h."
                    ),
                    actual_value=f"{cumulative:.1f}h",
                    threshold_value=f"{fortnight_rule.threshold_value:.1f}h",
                    official_review_note=fortnight_rule.official_review_note,
                ),
            )

    # 6. Consecutive night duties
    night_rule = rules.get("MAX_CONSECUTIVE_NIGHT_DUTIES")
    if night_rule and night_rule.is_enabled and _overlaps_night_window(start_utc, end_utc):
        consecutive_nights = 1
        prior_duties = [
            d
            for d in existing_duties
            if (ensure_utc(d.actual_sign_off or d.scheduled_end) or start_utc) <= start_utc
        ]
        for d in reversed(prior_duties):
            d_start = ensure_utc(d.actual_sign_on or d.scheduled_start)
            d_end = ensure_utc(d.actual_sign_off or d.scheduled_end)
            assert d_start is not None and d_end is not None
            if _overlaps_night_window(d_start, d_end):
                consecutive_nights += 1
            else:
                break
        if consecutive_nights > int(night_rule.threshold_value):
            _add_violation(
                warnings,
                blocks,
                RuleViolation(
                    rule_code=night_rule.code,
                    rule_name=night_rule.name,
                    severity=night_rule.severity,  # type: ignore[arg-type]
                    message=(
                        f"Results in {consecutive_nights} consecutive night-window duties "
                        f"(limit: {int(night_rule.threshold_value)})."
                    ),
                    actual_value=str(consecutive_nights),
                    threshold_value=str(int(night_rule.threshold_value)),
                    official_review_note=night_rule.official_review_note,
                ),
            )

    # 7. Medical & Safety Training / Qualification validity
    qual_rule = rules.get("REQUIRE_VALID_MEDICAL_AND_TRAINING")
    if qual_rule and qual_rule.is_enabled:
        quals = db.query(Qualification).filter(Qualification.employee_id == employee.id).all()
        ref_date = start_utc.date()
        expired = [q for q in quals if compute_qualification_status(q.expires_at, ref_date) == "EXPIRED"]
        if expired:
            titles = ", ".join(f"{q.title} (expired {q.expires_at.isoformat()})" for q in expired[:3])
            _add_violation(
                warnings,
                blocks,
                RuleViolation(
                    rule_code=qual_rule.code,
                    rule_name=qual_rule.name,
                    severity=qual_rule.severity,  # type: ignore[arg-type]
                    message=f"Crew has expired qualification/medical record(s): {titles}.",
                    actual_value=f"{len(expired)} expired",
                    threshold_value="0 expired",
                    official_review_note=qual_rule.official_review_note,
                ),
            )
        elif duty_type == "RUNNING" and employee.crew_category in ("LP", "ALP"):
            has_valid_medical = any(
                q.qual_type == "MEDICAL_PME"
                and compute_qualification_status(q.expires_at, ref_date) != "EXPIRED"
                for q in quals
            )
            if not has_valid_medical:
                _add_violation(
                    warnings,
                    blocks,
                    RuleViolation(
                        rule_code=qual_rule.code,
                        rule_name=qual_rule.name,
                        severity=qual_rule.severity,  # type: ignore[arg-type]
                        message="Running crew has no valid Medical PME record on file for this duty date.",
                        actual_value="Missing PME",
                        threshold_value="Valid PME",
                        official_review_note=qual_rule.official_review_note,
                    ),
                )

    return RuleValidationResult(
        is_allowed=len(blocks) == 0,
        has_warnings=len(warnings) > 0,
        has_blocks=len(blocks) > 0,
        warnings=warnings,
        blocks=blocks,
    )
