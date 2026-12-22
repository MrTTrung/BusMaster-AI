# TASK 21 – Full Project Audit (post TASK 20)

**Date:** 2026-12-22 · **Branch:** `feature/frontend-integration` · **Audited commit:** `1d44434`
Related: [Live test report](TASK_21_LIVE_TEST_REPORT.md) · [Bug fix report](TASK_21_BUG_FIX_REPORT.md) · [Acceptance](TASK_21_ACCEPTANCE_REPORT.md)

## A. Git evidence (start of task)

| Item | Value |
| --- | --- |
| Branch | `feature/frontend-integration` |
| Local HEAD | `1d44434ae4bc73e1746f3b01d611fb7d162544b9` |
| Remote HEAD (`origin/feature/frontend-integration`, after fetch) | `1d44434ae4bc73e1746f3b01d611fb7d162544b9` |
| Ahead / behind | 0 / 0 (in sync) |
| Remote | `https://github.com/MrTTrung/BusMaster-AI.git` |
| Recent commits | `1d44434` docs task 20 · `99ca68e` feat(ui) · `4071368` feat(ai) · `7587ec9` feat(analytics) · `0678537` docs gap analysis |

**Work from another session (not TASK 21; left untouched, not staged):** D-16 audit-log work.
- 13 modified: `backend/app/api/v1/endpoints/{auth,drivers,users}.py`, `router.py`, `main.py`, `models/__init__.py`, `services/{booking,driver,payment,price_rule,refund,user}.py`, `tests/conftest.py` (+139/−6 lines).
- Untracked: migration `b9e3f1a7c5d2_add_audit_logs_table.py`, `endpoints/audit_logs.py`, `models/audit_log.py`, `schemas/audit_log.py`, `services/audit.py`, `tests/api/test_audit_logs.py`, `.agent/`, `.agents/`, `docs/audit/task16-screenshots/**`.
- Verified intact at the end of the task (same file list in `git status`).

No `reset`, `clean`, `stash`, `restore`, `checkout --`, amend or force push was used.

## B. Environment

| Item | Value |
| --- | --- |
| Python (backend venv) | 3.11.9 (system Python 3.15.2 is not used) |
| Node / npm | v26.13.0 / 11.20.0 |
| PostgreSQL | service `postgresql-x64-18` running |
| Dev database | `ai_smart_bus`, Alembic `a7c4d2f6b8e1`; 5 users (ADMIN 1, STAFF 2, DRIVER 2), 1 customer, 2 vehicles, 0 bookings. **Read-only in TASK 21.** |
| Test database | `ai_smart_bus_test`, Alembic `b9e3f1a7c5d2` (includes the other session's audit table) |
| Alembic head in tree | `b9e3f1a7c5d2` (uncommitted, other session). Dev DB not migrated: the app enables the audit trail only when `audit_logs` exists, so the working tree runs on the dev DB without it. |
| Backend env | `.env` present; values not printed. `AI_API_KEY` **is set** in the dev `.env` (see BUG-01). |
| Frontend env | only `.env.example`; `VITE_API_BASE_URL` empty → Vite proxy `/api` → `http://localhost:8000` |
| Ports at start | 8000, 8001, 3000, 3001, 5173 all free; no AURA process found or touched |

## C. Backend audit

**Routes and RBAC (introspected from the running app, then probed live).** 85 route/method pairs require authentication; only `/health`, `/docs`, `/api/v1/health` and `/api/v1/auth/login` are public. Every business route uses `require_roles`.

| Area | Roles (from code) | Live result |
| --- | --- | --- |
| Users, audit logs, `GET /ai/usage` | ADMIN | STAFF/DRIVER/CUSTOMER → 403 |
| Vehicles, drivers, customers, schedules, payments, refunds, incidents, maintenance, analytics | ADMIN, STAFF (driver create, price-rule write, refund status: ADMIN only) | DRIVER/CUSTOMER → 403 |
| Bookings | ADMIN, STAFF, CUSTOMER (customer scoped to own) | cross-customer read → 403 |
| Trips | ADMIN, STAFF, DRIVER (driver scoped to own) | other driver's trip → 403; list shows only own |
| AI | staff tools ADMIN/STAFF; customer draft CUSTOMER only | role checked before provider configuration |

**Data handling**
- Money (`quoted_price`, `confirmed_price`, payments, refunds, analytics sums) is serialised as exact decimal strings; no money field is converted to float. Floats are used only for distance, coordinates, fuel consumption and odometer.
- P3: `vehicles.py` uses `float(x) if x else None`, so an odometer or fuel value of exactly 0 is returned as `null`.
- Trip responses contain plate, driver name and status, no customer identity. `/auth/me` returns no password hash.
- Login errors are identical for an unknown email and a wrong password.
- Error bodies use FastAPI's `{"detail": ...}` format throughout. No 5xx occurred in the live smoke run.

**Booking validation**
- `BookingCreate` forbids extra fields: a customer cannot set `status` or `confirmed_price` (422). It also checks counts ≥ 1 and return ≥ departure.
- Not enforced by the backend (the UI enforces both): requested seats ≥ passengers, and departure in the future. Neither rule is in the BA or the decision matrix, so it is recorded as **BUG-04, BLOCKED – decision**.
- Conflict guard: vehicle and driver double-booking both return 409 with the conflicting trip.

**AI**
- AI never writes: drafts and analytics are read-only, and `/ai/confirm` is a separate staff action that re-validates everything.
- Model output is schema-bound; ids and metric keys are whitelisted.
- Analytics send aggregates only (verified: no names, phones or emails in the payload).
- Customer AI errors exposed configuration text → **BUG-02**, fixed.

**Logging:** uvicorn access log only. No request bodies, tokens or passwords appear in logs. The new customer error path logs the original provider detail server-side.

## D. Frontend audit

| Check | Result |
| --- | --- |
| Mock data in integrated modules | None. `lib/mock-data.ts` (route prices) and `pages/admin/ReportsPage.tsx` (hardcoded revenue and utilisation) are **not routed**: `/admin/routes` and `/admin/reports` render `DeferredPage`. Dead prototype code (P3, BUG-06). |
| Fake prices | None in live pages. `/book` states that no price is calculated (D-06). |
| Unavailable vehicles | AI candidates exclude MAINTENANCE status and busy vehicles (verified live). The vehicles page shows the real status. |
| Other customers' data | My bookings and booking detail are scoped by the backend. A foreign booking URL shows "Không tải được dữ liệu" (P3 wording, BUG-07). |
| Guest lookup `/lookup` | Honest placeholder: says lookup is not available yet (D-04/D-05); no fake result. |
| Auth | Token in `sessionStorage`. Corrupted or expired token → back to `/login`. Logout clears the session. Reload restores it. |
| Loading / error / empty states | Present on all routed pages visited. No uncaught exceptions or console errors (0 in 104 browser checks). |
| Tooling | `npm run build` = `tsc --noEmit && vite build`. No lint config and no test runner (adding one needs approval). |

## E. Business decisions (from `docs/BUSINESS_DECISION_MATRIX.md`)

| Decision | Current status | Impact | Required action |
| --- | --- | --- | --- |
| D-05 Booking code | PROPOSED – pending approval | No booking code; guest lookup impossible | Approve the format, or keep UUIDs |
| D-06 Pricing | OPEN | No quote, price estimate or budget advice | Approve a pricing formula |
| D-07 Routes / trip cardinality | OPEN | No route, distance or ETA; one booking may have several trips | Decide cardinality and route source |
| D-10 Statuses | OPEN | Booking status is free text | Approve the enum and transitions |
| D-11 Deposits / cancellation | OPEN | No cancellation or deposit policy | Decide the policy |
| T20-2 Vehicle scoring weights | PROPOSED – pending approval | Ranking only (hard rules unchanged) | Confirm or change 50/30/20 |
| T20-5 Revenue definition | OPEN | Analytics shows price sums per status, not "revenue" | Define revenue |
| T20-6 Forecasting | OPEN | No forecast | Choose a method, or drop |
| T20-7 Duplicate customer booking | OPEN | UI blocks double click; backend does not | Choose a policy (recommended: same rule as `/ai/confirm`) |
| New: T21-1 Booking input rules | OPEN (raised by TASK 21) | API accepts seats < passengers and past departures | Approve "seats ≥ passengers" and "customer departure must be in the future" |
| T20-9 / T20-10 Route API, AI cost in money | OPEN | Needs paid-API authorisation and a price table | Owner decision |

No price, distance, ETA, booking code or duplicate policy was introduced in TASK 21.
