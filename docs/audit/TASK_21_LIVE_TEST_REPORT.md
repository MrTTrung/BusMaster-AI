# TASK 21 – Live Test Report

**Date:** 2026-12-22 · **Commit under test:** `1d44434` + TASK 21 fixes · Audit: [TASK_21_FULL_PROJECT_AUDIT.md](TASK_21_FULL_PROJECT_AUDIT.md)

## 1. What ran where

| Instance | URL | Code | Database | AI |
| --- | --- | --- | --- | --- |
| Persistent backend | http://127.0.0.1:8000 (Swagger: http://127.0.0.1:8000/api/v1/docs) | working tree | `ai_smart_bus_test` | **provider disabled** (`AI_PROVIDER=disabled` → 503, no network call) |
| Persistent frontend | http://127.0.0.1:3000 (`npm run dev`, Vite 5.4, proxy `/api` → 8000) | working tree | – | – |
| Fake-AI backend (temporary) | http://127.0.0.1:8001 | working tree + test override of `get_llm_client` with a deterministic fake | `ai_smart_bus_test` | fake model `e2e-fake-llm` only |
| Fake-AI frontend (temporary) | http://127.0.0.1:3001 (`VITE_API_BASE_URL=http://127.0.0.1:8001`) | working tree | – | – |

- Health: `GET /health` and `GET /api/v1/health` → `{"status":"ok", "database":"connected"}`, both direct and through the Vite proxy. No CORS errors (same-origin proxy). Nothing connected to AURA.
- The dev database `ai_smart_bus` was only read (row counts). It was not migrated or written to.
- Test data:
  - Every row is tagged: users `t21.*@example.com`, vehicles `T21-*`, booking notes `T21 …`.
  - Created by a seed script that refuses any database whose name does not end in `_test`.
  - Removed and recreated between runs by a matching cleanup.
- The temporary 8001/3001 instances were stopped after testing. 8000/3000 are left running.

## 2. Automated tests

| Suite | Environment | Result |
| --- | --- | --- |
| Backend pytest, start of task | working tree (HEAD + other session's uncommitted audit work) | **360 passed**, 0 failed, 0 skipped, 0 errors |
| Backend pytest, start of task | clean HEAD `1d44434` (temporary worktree) | **345 passed**, 0 failed, 0 skipped |
| Backend pytest, after fixes | working tree | **361 passed**, 0 failed, 0 skipped |
| Backend pytest, after fixes | clean HEAD + TASK 21 files only | **346 passed**, 0 failed, 0 skipped |
| AI test files only, with T21 seed data present | working tree | 34 passed, 1 skipped (`test_ai.py:308` skips by design when other eligible vehicles exist in the test DB) |
| Frontend `npm run build` (`tsc --noEmit` + `vite build`) | working tree | pass (before and after fixes) |
| Frontend lint / unit tests | – | none configured in the project (not added: needs approval) |

The 15-test difference between the working tree and clean HEAD is the other session's `tests/api/test_audit_logs.py`. All AI tests use fake providers; no automated test can reach Gemini.

## 3. Live API smoke (backend 8000)

**51/53 checks passed.** The two failures are BUG-04 (backend accepts seats < passengers and past departures; BLOCKED – decision).

| Area | Evidence |
| --- | --- |
| Authentication | 6 role logins OK; wrong password and unknown user → identical 401; malformed body → 422; invalid token → 401; **expired** token (correct signature, past `exp`) → 401; `/auth/me` has no password hash |
| No token | all **85** protected route/method pairs → 401 |
| Role matrix | 14 endpoints × 4 roles = **56** combinations, all as expected (200 / 403) |
| Customer isolation | customer sees only own 3 seeded bookings; another customer's booking → 403; customer cannot set status/price (422 `extra_forbidden`) or change status (403) |
| Error codes | 404 unknown booking; 422 malformed id, `passenger_count=0`, inverted or >366-day analytics period; **409** vehicle double-booking and driver double-booking |
| Driver scope | driver sees only own trip; second driver sees none; second driver opening the trip → 403; trip payload has no customer identity; driver → bookings/customers 403 |
| Money | `confirmed_price` returned as exact strings (`"4200000.50"`) |
| AI (provider disabled) | anon 401; customer on staff endpoint 403; staff on customer endpoint 403; customer draft 503 with the generic message (no config names); staff endpoint keeps the operator detail |
| Availability (no LLM) | MAINTENANCE-status vehicle excluded; maintenance record on trip dates → warning; expired insurance → warning; every candidate has score + breakdown; customer → 403 |
| Analytics | staff 200; no customer identity in the payload |
| 5xx | none |

## 4. Browser walkthrough (headless Chrome via DevTools protocol)

**Live instance (3000 → 8000, AI disabled): 84/84 checks. Fake-AI instance (3001 → 8001): 20/20 checks.**
Console errors: **0**. Uncaught exceptions: **0**. Pages checked: **20** (`/`, `/book`, `/login`, `/my-bookings`, `/my-bookings/:id`, 14 admin pages, `/driver/trips`).

Failed API requests in the live run: 6, all expected:
- 2 × 503: AI disabled.
- 2 × 403: another customer's booking.
- 2 × 401: corrupted-token test.

The fake-AI run had 0 failed requests.

### Customer
| # | Scenario | Result |
| --- | --- | --- |
| 1–2 | Home page; `/book` anonymous asks to sign in | pass |
| 3 | AI chat (fake): Vietnamese request fills pickup, destination, 25 passengers, 29 seats; "ngày mai" → correct date | pass |
| 4–5 | Follow-up "7h sáng" fills the time and keeps the other fields; off-topic message keeps the draft | pass |
| 6–7 | Manual edit survives a later AI turn; no fleet or driver data on the customer page | pass |
| 8–9 | Empty form → required errors; seats < passengers, past date and non-numeric count all blocked | pass |
| 10–11 | Confirm button disabled until acknowledged; **no booking exists while the dialog is open** | pass |
| 12–13 | Confirmation → PENDING; **double click → exactly one booking** | pass |
| 14–15 | My bookings count = API total; another customer's booking URL shows no data | pass |
| 16 | Customer blocked from `/admin/dashboard`, `/admin/booking-analytics`, `/driver/trips` | pass |
| – | AI disabled: chat shows "Trợ lý AI tạm thời không khả dụng…", form keeps working | pass (after BUG-02 fix) |

### Admin / Staff
| # | Scenario | Result |
| --- | --- | --- |
| 1–3 | Login; all 14 admin pages render without error boundary or console errors; bookings list shows API data | pass |
| 4–5 | AI assistant (fake): busy vehicles and the MAINTENANCE vehicle not offered; free vehicle shown with "85 điểm ⚠" and breakdown + maintenance warning | pass |
| 6–7 | Both drivers busy → "Không có tài xế hợp lệ" + alternative slots; "Dùng khung này" only edits the form and asks for "Kiểm tra lại"; after the recheck a driver is available | pass |
| 8–9 | Analytics: KPI equals API total; charts render | pass |
| 10 | Verifiable question → answer equals backend total and cites "Tổng số đơn trong kỳ" | pass |
| 11 | Question whose answer contains an invented figure (fake model returns 987654321) → page shows "Các số sau không có trong dữ liệu gốc…" | pass |
| 12 | Usage card ADMIN only (STAFF does not see it; API 403) | pass |
| 13 | STAFF: analytics allowed; `/admin/users` shows no user data | pass |
| 14 | AI disabled: assistant and analytics question show a message; analytics numbers still shown | pass |

### Driver
Lands on `/driver/trips`, sees own trip `T21-29A.001`, no customer name or phone. Blocked from `/admin/dashboard`, `/admin/bookings` and `/my-bookings`. A second driver does not see the trip.

### Session
Reload restores the session. A corrupted token returns the user to `/login` without a crash. After logout, protected pages redirect to `/login`.

### Responsive (390 × 844 mobile, 820 × 1180 tablet, 1440 × 1000 desktop)
| Check | Result |
| --- | --- |
| Horizontal overflow on `/`, `/book`, `/my-bookings`, 5 admin pages, `/driver/trips` at 3 sizes | 0 px everywhere |
| Mobile admin sidebar opens and shows navigation | pass |
| Floating Zalo/Call buttons on `/book` | **covered the chat send button at 390 px (BUG-03)**; after the fix they are hidden below `sm` on `/book` only; send button reachable at 390 and 820 px |
| Charts on mobile | render, no overflow; tables available via "Xem dạng bảng" |

## 5. Not covered
- Real Gemini quality, latency and cost: not authorised. The 2 accidental calls in BUG-01 are not a quality test.
- Load and performance testing.
- Real mobile devices (emulated viewports only).
- Lint and unit tests for the frontend (no tooling in the project).
