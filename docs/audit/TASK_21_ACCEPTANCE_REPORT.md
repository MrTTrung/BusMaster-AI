# TASK 21 – Acceptance Report

**Date:** 2026-12-22 · **Branch:** `feature/frontend-integration` · **Base:** `1d44434`

## F. Release readiness: **READY FOR CONTROLLED DEMO**

Not READY FOR RELEASE, because:
1. Pricing (D-06), routes/ETA (D-07), booking code (D-05), statuses (D-10) and cancellation (D-11) are still open.
2. Gemini has not been verified under an authorised test. The only real calls (BUG-01) were accidental and are not evidence of quality.
3. The backend does not enforce seats ≥ passengers or a future departure (BUG-04, decision T21-1), and has no duplicate-booking guard for customers (T20-7).
4. AI rate limit and usage are held in memory (single process).

No P0 or P1 defect remains in the application. BUG-01 was a test-process error, now closed. P2 BUG-02 and BUG-03 are fixed with tests.

## Summary of evidence

| Area | Result |
| --- | --- |
| Git | start: local = remote = `1d44434`; other session's audit-log work untouched |
| Backend tests | 361 passed (working tree) · 346 passed (clean HEAD + TASK 21 files) · 0 failed / 0 skipped / 0 errors |
| Frontend | type check + production build pass; no lint or test tooling exists |
| Live API smoke | 51/53 (2 = BUG-04, blocked by decision) |
| Browser | 84/84 live (AI disabled) + 20/20 fake AI; 0 console errors; 0 unexpected failed requests; 20 pages; 3 viewports |
| RBAC | 85 routes → 401 without a token; 56-combination role matrix correct; customer and driver scoping verified in API and UI |
| Paid AI | 2 accidental calls (2,484 tokens), cause fixed; none since |

## Business blockers

| Decision | Blocks |
| --- | --- |
| D-05 Booking code | booking code display, guest lookup (`/lookup` is a placeholder) |
| D-06 Pricing | quotes, price assistant, revenue figures |
| D-07 Routes / cardinality | route, distance, ETA, multi-leg trips |
| D-10 / D-11 Statuses, cancellation | status workflow, customer cancellation |
| T20-2 Scoring weights | official vehicle ranking (proposed 50/30/20 in use) |
| T20-5 Revenue, T20-6 Forecast | revenue KPI and forecasting in analytics |
| T20-7 Duplicate booking | backend guard for customer bookings |
| T21-1 Booking input rules | backend enforcement of seats ≥ passengers and future departure |

## Manual test handoff

**Running now (left up for you):**

| What | URL |
| --- | --- |
| Frontend | http://127.0.0.1:3000 |
| Backend | http://127.0.0.1:8000 (health: `/health`, `/api/v1/health`) |
| Swagger | http://127.0.0.1:8000/api/v1/docs |
| Database | `ai_smart_bus_test`: **test database**, not dev, not production |
| AI | **switched off** (`AI_PROVIDER=disabled`): the chat and AI questions answer "temporarily unavailable" and make no paid call. The manual booking form and every non-AI feature work. |

**Test accounts:** created in `ai_smart_bus_test` only. They all share one password, given in the TASK 21 hand-off message and not stored in the repository.

| Role | Email | Notes |
| --- | --- | --- |
| ADMIN | `t21.admin@example.com` | everything, incl. AI usage card and user management |
| STAFF | `t21.staff@example.com` | operations and analytics, no user management |
| DRIVER | `t21.driver@example.com` | has 1 planned trip (vehicle `T21-29A.001`) |
| DRIVER | `t21.driver2@example.com` | no trips (for scoping) |
| CUSTOMER | `t21.customer@example.com` | 3 bookings (2 pending, 1 cancelled) |
| CUSTOMER | `t21.customer2@example.com` | 2 bookings (1 confirmed with a trip) |

Seeded fleet: `T21-29A.001` (29 seats), `T21-45A.002` (45 seats, insurance expired → warning), `T21-29L.003` (29 seats Limousine, maintenance record tomorrow and the day after → warning), `T21-16M.004` (16 seats, status MAINTENANCE → never offered).

**Suggested manual flows**
1. Customer: `/book` → fill the form by hand → "Xem lại và gửi yêu cầu" → tick → confirm → "Đơn của tôi".
2. Customer: try to open `/admin/dashboard`, and a booking id of `t21.customer2` under `/my-bookings/<id>`.
3. Admin: Đơn đặt xe, Phân tích đặt xe (change dates, "Xem dạng bảng"), Xe, Chuyến.
4. Admin: Trợ lý AI → the request shows the "AI unavailable" message (expected while AI is off).
5. Driver: `/driver/trips`; then driver2 sees nothing.
6. Phone-size window: `/book`, the admin menu button.

**Not working yet, by decision:** prices and quotes, route/distance/ETA, booking codes and guest lookup, cancellation, status workflow, revenue and forecast.

**Enabling real AI** requires your explicit approval of paid calls. Restart the backend without `AI_PROVIDER=disabled` (it then uses `AI_API_KEY` from `backend/.env`).

**If the servers stop** (PowerShell; do not print secrets):
```powershell
# backend, from backend/  — point DATABASE_URL at ai_smart_bus_test (same credentials as backend/.env)
$env:DATABASE_URL = '<backend/.env DATABASE_URL with database name ai_smart_bus_test>'
$env:AI_PROVIDER = 'disabled'      # do NOT use $env:AI_API_KEY = '' — PowerShell deletes the variable
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
# frontend, from frontend/
npm run dev
```
Running `pytest` uses the same `ai_smart_bus_test` database. Each test removes only its own rows, so the T21 accounts normally survive. Their vehicles do make `test_ai.py:308` skip.

## Commits

TASK 21 commits are made by module with explicit paths (see `git log`):
1. `fix(ai)`: customer-safe AI errors + regression test
2. `fix(ui)`: floating contact buttons no longer cover the booking chat on mobile
3. `docs(audit)`: the four TASK 21 reports

TASK 20 commits were not modified.
