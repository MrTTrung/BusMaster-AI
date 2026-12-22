# TASK 22 – Acceptance report

Environment: dev server on port 3000, backend on port 8000 against the **test
database** (`ai_smart_bus_test`), AI provider disabled. The development
database was not touched. Test accounts are the T21 seed accounts; accounts
created by the UI run (`@t21ui.example.com`) were deleted afterwards
(3 removed). Run date 2026-12-22.

## 1. Results

| Suite | Result |
|---|---|
| Type check (`tsc --noEmit`) | PASS (exit 0) |
| Production build (`npm run build`) | PASS (exit 0) |
| Accounts browser walkthrough (registration, profile, driver application, STAFF denial, ADMIN approval, role change, responsive) | **56/56 PASS**, 0 console errors |
| General browser regression (auth, RBAC, booking, AI-disabled paths) | **84/84 PASS**, 0 console errors |
| Responsive sweep (10 pages × 5 widths) | 50/50 no overflow, 0 console errors |
| Reduced motion probe, keyboard probe | PASS (see responsive report) |
| Backend tests | Not re-run: no backend file changed in TASK 22 |

Failed HTTP requests seen during the runs are the negative cases the tests
provoke on purpose: duplicate email / phone (409), wrong current password
(400), another customer's booking (403), expired session (401), AI disabled (503).

## 2. Acceptance criteria

| Criterion | Status | Evidence |
|---|---|---|
| Consistent UI across auth, profile, membership, admin | Done | Shared `AuthShell`, `FormField`, `Sheet`, status components; screenshots per phase |
| Register works with the real API, always CUSTOMER | PASS | "register request carries no role", "signed in as CUSTOMER" |
| Login works, redirect by role | PASS | live suite login checks; approved applicant lands in `/driver` |
| Profile edit and password change | PASS | "new phone persisted", "wrong current password reported" |
| Driver application: 3 steps, no extra fields, no upload | PASS | "review step shows the licence", "nothing sent before confirming", "no document upload requested" |
| One request on double click | PASS | "double click sends one application – 1"; reject double click sent once |
| After sending: PENDING, role stays CUSTOMER | PASS | "pending application listed"; status page shows "Khách hàng" |
| STAFF cannot review | PASS | "STAFF nav has no driver-applications link", "STAFF direct URL is refused" |
| ADMIN approve: confirmation, UI from backend | PASS | "panel shows the status returned by the backend", "approved application shows reviewer and new role" |
| ADMIN reject needs a reason | PASS | empty reason → "Lý do từ chối tối thiểu 5 ký tự"; applicant sees the reason |
| Role change only by ADMIN, with reason and confirmation | PASS | "reason is required", "confirmation lists effects and reason", "role is STAFF in the backend" |
| No fake data / fake success / frontend role change | Done | Counts from API `total`; panel uses the API response; no role written by the frontend |
| No decorative AI robot, no 3D | Done | Only an SVG coach in the auth hero |
| Responsive 375–1920 | PASS | Responsive report |
| Subtle motion, reduced motion respected | PASS | Responsive report §4 |
| No regression in Auth, RBAC, Booking | PASS | 84/84 live suite |

## 3. Known limits and owner items

1. **Photography:** the hero uses an original SVG coach; real licensed coach photos can be supplied by the owner.
2. **No remember-me / password reset:** not supported by the backend (T21-O3).
3. **Registration rate limit** (10 per IP per hour, in memory) can be reached during repeated manual testing; the UI shows the 429 message.
4. **Development DB migration** for TASK 21 (`c5e7a9d1f3b4` and the D-16 migration) is still waiting for owner approval; TASK 22 needs no migration.
5. Tested in Chrome only; no screen-reader or contrast-tool run (see responsive report §6).

## 4. Commit and push

See the final hand-over message: commits are made by module with explicit
file paths, then pushed to `feature/frontend-integration` only.
