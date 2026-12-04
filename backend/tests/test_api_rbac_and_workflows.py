import io
from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient

from tests.conftest import login_token


def test_rbac_and_pii_masking(client: TestClient):
    crew_token = login_token(client, "crew_lp001", "DemoCrew@2026")
    sup_token = login_token(client, "supervisor_ndls", "DemoSup@2026")
    auditor_token = login_token(client, "auditor_demo", "DemoAudit@2026")
    admin_token = login_token(client, "admin_demo", "DemoAdmin@2026")

    # CREW sees masked PII in directory
    resp = client.get("/api/employees", headers={"Authorization": f"Bearer {crew_token}"})
    assert resp.status_code == 200
    rows = resp.json()
    assert len(rows) >= 5
    assert all(r["pii_masked"] is True for r in rows)

    # CREW cannot unmask another employee's PII
    other_emp = next(r for r in rows if r["employee_code"] == "DEMO-GD-003")
    resp_forbidden = client.get(
        f"/api/employees/{other_emp['id']}?reveal_pii=true",
        headers={"Authorization": f"Bearer {crew_token}"},
    )
    assert resp_forbidden.status_code == 403

    # CREW can unmask own PII
    own_emp = next(r for r in rows if r["employee_code"] == "DEMO-LP-001")
    resp_self = client.get(
        f"/api/employees/{own_emp['id']}?reveal_pii=true",
        headers={"Authorization": f"Bearer {crew_token}"},
    )
    assert resp_self.status_code == 200
    assert resp_self.json()["pii_masked"] is False

    # CREW & SUPERVISOR cannot modify configurable rules (ADMIN only)
    for tk in (crew_token, sup_token, auditor_token):
        r_rule = client.patch(
            "/api/rules/MAX_CONTINUOUS_DUTY_HOURS",
            json={"threshold_value": 9.0},
            headers={"Authorization": f"Bearer {tk}"},
        )
        assert r_rule.status_code == 403

    r_admin_rule = client.patch(
        "/api/rules/MAX_CONTINUOUS_DUTY_HOURS",
        json={"threshold_value": 9.5},
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert r_admin_rule.status_code == 200
    assert r_admin_rule.json()["threshold_value"] == 9.5


def test_roster_warning_override_and_sign_on_off_lifecycle(client: TestClient):
    sup_token = login_token(client, "supervisor_ndls", "DemoSup@2026")
    crew_token = login_token(client, "crew_lp001", "DemoCrew@2026")

    emps = client.get("/api/employees", headers={"Authorization": f"Bearer {sup_token}"}).json()
    lp1 = next(e for e in emps if e["employee_code"] == "DEMO-LP-001")

    start = (datetime.now(UTC) + timedelta(days=3, hours=8)).replace(microsecond=0)
    end = start + timedelta(hours=11)  # Exceeds 10h continuous limit

    # Without override_reason, creation should fail with 422
    r_fail = client.post(
        "/api/rosters",
        json={
            "duty_code": "DEMO-TEST-OVR1",
            "employee_id": lp1["id"],
            "duty_type": "RUNNING",
            "base_lobby": "NDLS-DEMO",
            "sign_on_station": "NDLS-DEMO",
            "sign_off_station": "CNB-OUT-DEMO",
            "scheduled_start": start.isoformat(),
            "scheduled_end": end.isoformat(),
        },
        headers={"Authorization": f"Bearer {sup_token}"},
    )
    assert r_fail.status_code == 422

    # With documented override_reason, creation succeeds
    r_ok = client.post(
        "/api/rosters",
        json={
            "duty_code": "DEMO-TEST-OVR1",
            "employee_id": lp1["id"],
            "duty_type": "RUNNING",
            "base_lobby": "NDLS-DEMO",
            "sign_on_station": "NDLS-DEMO",
            "sign_off_station": "CNB-OUT-DEMO",
            "scheduled_start": start.isoformat(),
            "scheduled_end": end.isoformat(),
            "override_reason": "Supervisor documented demo relief plan.",
        },
        headers={"Authorization": f"Bearer {sup_token}"},
    )
    assert r_ok.status_code == 201, r_ok.text
    roster_id = r_ok.json()["id"]
    assert len(r_ok.json()["rule_warnings"]) >= 1

    # Crew signs ON own duty
    sign_on_ts = start
    r_on = client.post(
        f"/api/rosters/{roster_id}/sign-on",
        json={"actual_sign_on": sign_on_ts.isoformat(), "notes": "Signed on at lobby."},
        headers={"Authorization": f"Bearer {crew_token}"},
    )
    assert r_on.status_code == 200
    assert r_on.json()["status"] == "SIGNED_ON"

    # Crew signs OFF own duty
    r_off = client.post(
        f"/api/rosters/{roster_id}/sign-off",
        json={"actual_sign_off": (sign_on_ts + timedelta(hours=9)).isoformat()},
        headers={"Authorization": f"Bearer {crew_token}"},
    )
    assert r_off.status_code == 200
    assert r_off.json()["status"] == "COMPLETED"


def test_leave_approval_and_csv_import_export(client: TestClient):
    crew_token = login_token(client, "crew_alp002", "DemoCrew@2026")
    sup_token = login_token(client, "supervisor_ndls", "DemoSup@2026")

    start_d = (datetime.now(UTC) + timedelta(days=12)).date()
    r_lv = client.post(
        "/api/leaves",
        json={
            "leave_type": "CL",
            "start_date": start_d.isoformat(),
            "end_date": (start_d + timedelta(days=1)).isoformat(),
            "reason": "Demo medical checkup",
        },
        headers={"Authorization": f"Bearer {crew_token}"},
    )
    assert r_lv.status_code == 201
    leave_id = r_lv.json()["id"]

    r_rev = client.post(
        f"/api/leaves/{leave_id}/review",
        json={"decision": "APPROVED", "review_notes": "Approved for demo test."},
        headers={"Authorization": f"Bearer {sup_token}"},
    )
    assert r_rev.status_code == 200
    assert r_rev.json()["status"] == "APPROVED"

    # CSV import with formula-like name to verify export sanitization
    csv_body = (
        "employee_code,full_name,designation,crew_category,base_lobby,division_code\n"
        "DEMO-IMP-101,=1+1DemoName,Assistant Loco Pilot,ALP,NDLS-DEMO,DLI-DEMO\n"
    )
    r_imp = client.post(
        "/api/reports/import/employees",
        files={"file": ("employees.csv", io.BytesIO(csv_body.encode("utf-8")), "text/csv")},
        headers={"Authorization": f"Bearer {sup_token}"},
    )
    assert r_imp.status_code == 200
    assert r_imp.json()["created_count"] == 1

    r_csv = client.get(
        "/api/reports/export/crew-hours.csv",
        headers={"Authorization": f"Bearer {sup_token}"},
    )
    assert r_csv.status_code == 200
    assert "'=1+1DemoName" in r_csv.text


def test_case_insensitive_and_email_login_plus_demo_self_heal(client: TestClient, db_session):
    from app.models.user import User

    # Case-insensitive username
    r_case = client.post("/api/auth/login", json={"username": "  Supervisor_NDLS ", "password": "DemoSup@2026"})
    assert r_case.status_code == 200, r_case.text

    # Email login
    r_email = client.post(
        "/api/auth/login",
        json={"username": "admin.demo@railcrew-proto.local", "password": "DemoAdmin@2026"},
    )
    assert r_email.status_code == 200, r_email.text

    # Simulate stale/corrupted hash in pre-existing DB; DEMO_MODE self-heals on login
    sup = db_session.query(User).filter(User.username == "supervisor_ndls").first()
    assert sup is not None
    sup.hashed_password = "stale_or_invalid_hash"
    db_session.commit()

    r_heal = client.post("/api/auth/login", json={"username": "supervisor_ndls", "password": "DemoSup@2026"})
    assert r_heal.status_code == 200, r_heal.text


