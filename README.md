# Railway Crew Management System (RCMS) — Portfolio Prototype

> **IMPORTANT REGULATORY & DATA DISCLAIMER**
> This is an **educational / portfolio prototype** built to demonstrate full-stack architecture, configurable rule evaluation, RBAC, personal-data protection, and audit logging suitable for railway technology teams (such as CRIS, RailTel, and RDSO).
> - **Synthetic Data Only:** All employees, lobbies (`NDLS-DEMO`, `BCT-DEMO`, `HWH-DEMO`, `SBC-DEMO`), train references, and schedules are synthetic demonstration records.
> - **Not Authoritative:** All duty-hour, rest-period, night-duty, and training-expiry rules are **configurable prototype baselines**. They must be reviewed against current official Indian Railways Hours of Employment Regulations (HOER) and Railway Board circulars before any real-world operational use.
> - **No Live Integrations:** Does not automatically assign real crew or connect to live CRIS / FOIS / CMS control systems.

---

## Demo User IDs & Passwords (Quick Access Box)

> **All accounts below are synthetic demonstration accounts.** You can either type them into the login form or click the matching role card on the login screen.

```text
+--------------------+------------------+------------+---------------------------------------------+
| User ID (Username) | Password         | Role       | Key Capabilities                            |
+--------------------+------------------+------------+---------------------------------------------+
| admin_demo         | DemoAdmin@2026   | ADMIN      | Full access, Rule Engine edits, Bulk Import |
| supervisor_ndls    | DemoSup@2026     | SUPERVISOR | Rostering, Sign-On/Off, Leave Review, PII   |
| crew_lp001         | DemoCrew@2026    | CREW       | Self-Service Portal (DEMO-LP-001), Leaves   |
| crew_alp002        | DemoCrew@2026    | CREW       | Self-Service Portal (DEMO-ALP-002), Leaves  |
| auditor_demo       | DemoAudit@2026   | AUDITOR    | Read-only Reports, Audit Trail, Masked PII  |
+--------------------+------------------+------------+---------------------------------------------+
```

```mermaid
flowchart LR
    U["Demo Login"] --> A["admin_demo (ADMIN)<br/>Pass: DemoAdmin@2026"]
    U --> S["supervisor_ndls (SUPERVISOR)<br/>Pass: DemoSup@2026"]
    U --> C["crew_lp001 / crew_alp002 (CREW)<br/>Pass: DemoCrew@2026"]
    U --> AU["auditor_demo (AUDITOR)<br/>Pass: DemoAudit@2026"]

    A --> A1["Edit Rules + Bulk Import + Full Audit"]
    S --> S1["Assign Rosters + Approve Leaves + Unmask PII (Logged)"]
    C --> C1["Own Roster Sign-On/Off + Rest Meter + Leave Request"]
    AU --> AU1["Read-Only Reports + Compliance + Audit Trail"]
```

---

## 1. Purpose & Key Features

- **Crew Profiles & Qualifications:** Manage demo Loco Pilots (`LP`), Assistant Loco Pilots (`ALP`), Train Managers (`GUARD`), and Crew Controllers (`CONTROLLER`), along with `TRACTION`, `ROUTE_LRD`, `MEDICAL_PME`, `SAFETY_REFRESHER`, and `SIGNALLING` certificates and automatic expiry status (`VALID`, `EXPIRING_SOON`, `EXPIRED`).
- **Roster Calendar & Sign-On / Sign-Off Lifecycle:** 7-day rolling calendar grid and filterable table view (`base_lobby`, `status`, `duty_type`), duty assignment with live **Rule Engine Pre-Check**, and timestamped Sign-On / Sign-Off tracking (`SCHEDULED → SIGNED_ON → COMPLETED`).
- **Configurable Rule Engine:** Admin-configurable thresholds, enable/disable flags, and severities (`WARNING` vs `BLOCK`) for:
  - `MAX_CONTINUOUS_DUTY_HOURS` (default `10.0` hrs)
  - `MIN_HOME_REST_HOURS` (default `16.0` hrs)
  - `MIN_OUTSTATION_REST_HOURS` (default `8.0` hrs)
  - `MAX_FORTNIGHTLY_HOURS` (default `104.0` hrs over 14-day rolling window)
  - `MAX_CONSECUTIVE_NIGHT_DUTIES` (default `4` duties overlapping 22:00–06:00)
  - `REQUIRE_VALID_MEDICAL_AND_TRAINING`
  - `BLOCK_ON_APPROVED_LEAVE` (plus intrinsic `NO_OVERLAPPING_DUTY` hard block)
  - `WARNING` triggers require a documented supervisor `override_reason`; `BLOCK` rules prevent assignment.
- **Role-Based Access Control (RBAC) & Personal-Data Protection:**
  - Roles: `ADMIN`, `SUPERVISOR`, `CREW`, `AUDITOR`.
  - Phone, email, and emergency contacts are masked (`pii_masked: true`) by default in directory views. Crew users can unmask only their own record; Supervisors/Admins unmasking PII trigger an immutable `PII_REVEAL_*` audit entry.
- **Employee Self-Service Portal:** Crew members view their own unmasked profile, 14-day rolling duty hours, rest elapsed since last duty, assigned shifts with direct **Sign On / Sign Off** buttons, qualification countdowns, and leave requests.
- **Leave & Availability Management:** Overlap-checked leave submission (`CL`, `LAP`, `LHAP`, `SICK`, `TRAINING_LEAVE`) with Supervisor/Admin approval & rejection workflow.
- **Reports, Audit Trail & Bulk Import/Export:**
  - Crew Hours & Rule Warnings report, Training/Medical Compliance report, and filterable Audit Trail.
  - Formula-injection-safe CSV exports (`crew-hours.csv`, `rosters.csv`).
  - Bulk `.csv` and `.json` employee import with row-level validation and sample templates in `data/templates/`.

---

## 2. Architecture

```text
├── backend/
│   ├── alembic/                 # Database migrations (SQLite & PostgreSQL compatible)
│   ├── app/
│   │   ├── api/
│   │   │   ├── deps.py          # JWT Bearer auth & RBAC role guards
│   │   │   └── routers/         # auth, employees, rosters, leaves, rules, reports, audit
│   │   ├── core/                # Pydantic settings, PBKDF2/JWT security, PII masking, UTC utils
│   │   ├── db/                  # SQLAlchemy 2.x Base, SessionLocal, serverless init_db.py
│   │   ├── models/              # User, Employee, Qualification, DutyRoster, LeaveRequest, RuleConfig, AuditLog
│   │   ├── schemas/             # Pydantic v2 validation schemas
│   │   ├── services/            # rule_engine.py, employee_service.py, audit_service.py, seed.py
│   │   └── main.py              # FastAPI app, CORS, lifespan + cold-start DB init & health check
│   ├── tests/                   # Pytest unit & integration tests (rule engine, RBAC, serverless DB)
│   ├── Dockerfile
│   ├── main.py                  # Vercel Services FastAPI entrypoint (exports `app`)
│   ├── ruff.toml                # Ruff linter configuration
│   ├── requirements.txt         # Production/Vercel Python dependencies (includes psycopg[binary])
│   └── requirements-dev.txt     # Local test & lint dependencies (pytest, httpx, ruff)
├── frontend/
│   ├── src/
│   │   ├── api/client.ts        # Typed fetch wrapper, token handling, CSV download helper
│   │   ├── components/          # Layout (responsive sidebar/drawer + disclaimer banner), Badge
│   │   ├── context/AuthContext.tsx
│   │   ├── pages/               # Login, Dashboard, SelfService, RosterCalendar, CrewDirectory, Leaves, Rules, ReportsAudit
│   │   └── types/index.ts
│   ├── Dockerfile
│   ├── nginx.conf
│   └── vite.config.ts
├── data/templates/              # Sample CSV & JSON employee import templates
├── docker-compose.yml           # PostgreSQL 16 + FastAPI Backend + Nginx Frontend
├── vercel.json                  # Vercel Services configuration (backend + frontend + rewrites)
└── .env.example
```

---

## 3. Database Schema Overview

| Table | Purpose | Key Constraints / Relations |
|---|---|---|
| `users` | Auth accounts & RBAC roles | `username` & `email` unique; PBKDF2-HMAC-SHA256 password hash |
| `employees` | Crew profiles & base lobbies | `employee_code` unique; optional 1:1 `user_id` FK for self-service |
| `qualifications` | Medical PME, Safety Refresher, Traction, LRD | FK `employee_id` (cascade delete); expiry date indexed |
| `duty_rosters` | Scheduled & actual sign-on/off records | FK `employee_id`, `created_by_id`; stores `rule_warnings_json` & `override_reason` |
| `leave_requests` | Leave applications & approval state | FK `employee_id`, `reviewed_by_id` |
| `rule_configs` | Configurable duty/rest rule thresholds | `code` unique; `threshold_value`, `severity`, `is_enabled`, `official_review_note` |
| `audit_logs` | Immutable security & operational trail | Records `actor_username`, `actor_role`, `action`, `entity_type`, `summary`, `details_json` |

---

## 4. API Endpoints Summary

Interactive OpenAPI / Swagger docs are available at `http://localhost:8000/docs` when the backend is running.

- **Auth:** `POST /api/auth/login`, `GET /api/auth/me`, `GET /api/auth/demo-accounts`
- **Employees & Qualifications:** `GET /api/employees`, `GET /api/employees/{id}`, `POST /api/employees`, `PATCH /api/employees/{id}`, `POST /api/employees/{id}/qualifications`, `DELETE /api/employees/{id}/qualifications/{qual_id}`
- **Rosters & Sign-On/Off:** `GET /api/rosters`, `POST /api/rosters/validate-preview`, `POST /api/rosters`, `PATCH /api/rosters/{id}`, `POST /api/rosters/{id}/sign-on`, `POST /api/rosters/{id}/sign-off`, `POST /api/rosters/{id}/cancel`
- **Leaves:** `GET /api/leaves`, `POST /api/leaves`, `POST /api/leaves/{id}/review`
- **Rules:** `GET /api/rules`, `PATCH /api/rules/{rule_code}` (`ADMIN` only)
- **Reports, Export & Import:** `GET /api/reports/dashboard`, `GET /api/reports/crew-hours`, `GET /api/reports/training-compliance`, `GET /api/reports/export/crew-hours.csv`, `GET /api/reports/export/rosters.csv`, `POST /api/reports/import/employees`
- **Audit Trail & Health:** `GET /api/audit-logs`, `GET /api/health`

---

## 5. Setup & Run Instructions (Windows PowerShell)

### Prerequisites
- Python 3.12+ (verified on Python 3.14.7)
- Node.js 20+ & npm (verified on Node v24.14.1, npm 11.11.0)
- Optional: Docker Desktop (for PostgreSQL + containerized multi-service stack)

### Option A: Local Development (Zero-Dependency SQLite)

1. **Copy environment template (optional — defaults work out-of-the-box in dev):**
   ```powershell
   Copy-Item .env.example .env
   ```

2. **Setup and start the Backend (`http://localhost:8000`):**
   ```powershell
   cd backend
   python -m venv .venv
   .\.venv\Scripts\pip.exe install -r requirements.txt
   .\.venv\Scripts\alembic.exe upgrade head
   .\.venv\Scripts\uvicorn.exe app.main:app --reload --host 127.0.0.1 --port 8000
   ```

3. **In a second PowerShell terminal, setup and start the Frontend (`http://localhost:5173`):**
   ```powershell
   cd frontend
   npm install
   npm run dev
   ```

4. Open `http://localhost:5173` in your browser and select any of the seeded demo accounts on the login screen.

### Option B: Docker Compose (PostgreSQL 16 + FastAPI + Nginx)

```powershell
Copy-Item .env.example .env
docker compose up --build
```
- Frontend: `http://localhost:3000`
- Backend API & Swagger: `http://localhost:8000/docs`

### Option C: Deploy to Vercel (Multi-Service Project: `backend` + `frontend`)

This repository is configured for **Vercel Services** via root `vercel.json` with `services.backend` (`root: "backend"`, `framework: "fastapi"`, `entrypoint: "main.py"`) and `services.frontend` (`root: "frontend"`, `framework: "vite"`), plus ORM/serverless safeguards:
- **PostgreSQL URL Normalization:** Automatically converts `postgres://` or `postgresql://` into `postgresql+psycopg://` for SQLAlchemy 2.x + `psycopg` v3, and uses `NullPool` on Vercel to avoid connection exhaustion.
- **Cold-Start Schema & Seed Protection:** Idempotent `ensure_database_initialized()` runs on startup and via request middleware so serverless cold starts never raise missing-table ORM errors.
- **Ephemeral `/tmp` SQLite Fallback:** If `DATABASE_URL` is not configured in Vercel Environment Variables, SQLite automatically targets `/tmp/railcrew_demo.db` (note: `/tmp` resets across cold starts; connect **Neon / Supabase / Vercel Postgres** via `DATABASE_URL` for persistent cloud storage).

**Steps on Vercel:**
1. Import `tirtheshbari18/indian-railways-crew-management-system` in Vercel (leave **Root Directory** as `.`).
2. Add Environment Variables in Vercel Project Settings:
   - `SECRET_KEY`: a strong random string
   - `DEMO_MODE`: `true` (or `false` to hide the demo-account listing endpoint)
   - `DATABASE_URL` *(recommended for persistence)*: your PostgreSQL connection string (e.g., Neon/Supabase/Vercel Postgres)
3. Deploy — Vercel builds `frontend` and `backend` independently and routes `/api/*` → `backend` and `/(.*)` → `frontend`.
4. Test locally with `vercel dev` if you have the Vercel CLI installed.

### Connecting a Real Database or Official Integration Later
- **PostgreSQL:** Set `DATABASE_URL="postgresql+psycopg://user:password@host:5432/dbname"` in `.env`, install `backend/requirements-postgres.txt`, and run `alembic upgrade head`.
- **Official Crew / Auth / Control Adapters:** Replace the synthetic seed loader (`app/services/seed.py`) and local JWT login (`app/api/routers/auth.py`) with authorized SSO/OIDC and sanctioned read/write service adapters behind the existing service interfaces, after completing official security accreditation and HOER rule verification.

---

## 6. Environment Variables

| Variable | Default | Description |
|---|---|---|
| `APP_NAME` | `Railway Crew Management System (Demo Prototype)` | Application display title |
| `ENVIRONMENT` | `development` | `development` or `production` |
| `DEMO_MODE` | `true` | Enables `/api/auth/demo-accounts` convenience listing |
| `SECRET_KEY` | dev fallback | **Required to override in production** for JWT signing |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `480` | JWT session duration in minutes |
| `DATABASE_URL` | `sqlite:///./railcrew_demo.db` | SQLAlchemy DB URL (SQLite or PostgreSQL) |
| `CORS_ORIGINS` | `http://localhost:5173,...` | Comma-separated allowed frontend origins |
| `VITE_API_BASE_URL` | `""` (uses Vite/Nginx proxy) | Optional explicit backend base URL for frontend |

---

## 7. Demo Accounts (Synthetic Seed Data)

| Username | Password | Role | Scope |
|---|---|---|---|
| `admin_demo` | `DemoAdmin@2026` | `ADMIN` | Full access, rule engine configuration, bulk import, audit logs |
| `supervisor_ndls` | `DemoSup@2026` | `SUPERVISOR` | Crew management, roster assignment, sign-on/off, leave review |
| `crew_lp001` | `DemoCrew@2026` | `CREW` | Self-service portal for `DEMO-LP-001`, own sign-on/off, leave request |
| `auditor_demo` | `DemoAudit@2026` | `AUDITOR` | Read-only reports, compliance, audit trail, masked PII directory |

---

## 8. Testing, Linting & Build Verification

```powershell
# Backend tests & lint
cd backend
.\.venv\Scripts\ruff.exe check app tests
.\.venv\Scripts\python.exe -m pytest -v

# Frontend typecheck & production build
cd ..\frontend
npm run typecheck
npm run build
```

---

## 9. Known Limitations & Future Improvements

- **Not Authoritative:** Rule formulas are illustrative baselines (e.g., UTC-based night window `22:00–06:00`, simplified single-previous-shift rest lookup) and must be calibrated for local time zones, continuous vs. intensive vs. essentially intermittent HOER classifications, and periodic rest calendars.
- **Map View:** Omitted intentionally because base lobbies are synthetic codes; Leaflet/OpenStreetMap can be added cleanly once real station coordinates are supplied from a licensed geospatial dataset.
- **Future Enhancements:**
  - Multi-leg link/beat planning with crew pairing (LP + ALP + Guard) validation
  - Automated PDF duty-card & fortnightly muster generation
  - WebSocket real-time lobby call-book alerts
  - OIDC/SAML SSO integration and fine-grained division-scoped row-level authorization

---

## 10. Portfolio Screenshots to Capture

1. **Login Screen** showing role switcher cards and regulatory prototype notice.
2. **Supervisor Dashboard** with Base Lobby readiness bars and qualification expiry alerts.
3. **Roster Calendar (7-Day Grid)** and **Assign Duty Modal** demonstrating live Rule Engine warning + override reason capture.
4. **Employee Self-Service Portal** (`crew_lp001`) showing 14-day hours, rest elapsed, and Sign-On/Sign-Off workflow.
5. **Configurable Rule Engine** (`/rules`) and **Audit Trail** (`/reports`) showing logged `PII_REVEAL` and `RULE_UPDATE` events.
