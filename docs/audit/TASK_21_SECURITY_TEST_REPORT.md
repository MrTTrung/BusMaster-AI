# TASK 21 – Accounts & Driver Membership: Security Test Report

**Date:** 2026-12-22 · **Branch:** `feature/frontend-integration`

**Environment.** Backend tests ran on `ai_smart_bus_test`. Live tests used the real app on `127.0.0.1:8000` against the same test database, with `AI_PROVIDER=disabled`; the frontend was Vite on `127.0.0.1:3000`, driven by headless Chrome over CDP.

No paid or external API was called. The development database was not written to. Test passwords are not recorded in this repository.

Legend: **A** = automated pytest, **L** = live API smoke, **B** = browser.

## 1. Privilege escalation and mass assignment

| Case | Expected | Result | By |
| --- | --- | --- | --- |
| Register with `role` = ADMIN / STAFF / DRIVER / CUSTOMER / `admin` | `422`, no account | Pass | A, L |
| Register with `is_active`, `id`, `password_hash`, `customer_id` | `422`, no account | Pass | A, L (is_active) |
| Register form has no role field; request body has no `role` | — | Pass | B |
| `PATCH /customers/me` with `role`, `email`, `is_active`, `id` | `422`, nothing changed | Pass | A, L (role) |
| CUSTOMER / STAFF / DRIVER call `PUT /users/{id}` to change a role (incl. own) | `403` | Pass | A, L |
| ADMIN changes own role | `409` | Pass | A |
| Role change without reason / reason < 5 chars | `422`, role unchanged | Pass | A, L, B |
| `POST /users` with role CUSTOMER | `422` | Pass | A |
| Driver application with `status`, `user_id`, `role`, `reviewed_by` | `422` | Pass | A |
| Profile of a former driver set `ACTIVE` while account is not DRIVER | `409` | Pass | A |
| Trip assigned to a profile whose account is not DRIVER | `409` | Pass | A |

## 2. Authorization (RBAC) and IDOR

| Case | Expected | Result | By |
| --- | --- | --- | --- |
| `/admin/driver-applications` list/detail/approve/reject by CUSTOMER, STAFF, DRIVER | `403` | Pass | A, L |
| Same without a token | `401` | Pass | A, L |
| STAFF sees no nav link; direct URL shows "Không có quyền truy cập" | — | Pass | B |
| STAFF / ADMIN / DRIVER submit an application | `403` | Pass | A, L |
| Customer cancels another customer's application | `404` (no existence leak) | Pass | A, L |
| Customer lists applications | only own | Pass | A, L |
| `/customers/me` by ADMIN / STAFF / DRIVER | `403` | Pass | A |
| Approved applicant's old token | now acts as DRIVER (`/customers/me` `403`) | Pass | A, L |
| Deactivated account: login refused; existing token `403` | — | Pass | A |

## 3. Integrity and concurrency

| Case | Expected | Result | By |
| --- | --- | --- | --- |
| 2 concurrent registrations, same e-mail | 1 × `201`, 1 × `409`, one row | Pass | A |
| 2 concurrent registrations, same phone | 1 × `201`, 1 × `409`, one row | Pass | A |
| Duplicate e-mail in other case; phone as `+84…` vs `0…` | `409` | Pass | A, L, B |
| Phone of another account through `PATCH /customers/me` or `PUT /users` | `409` | Pass | A |
| Staff-created walk-in Customer with the same phone | not linked to the new account | Pass | A |
| Second pending application | `409` | Pass | A, L, B |
| 3 concurrent submissions by one customer | 1 created | Pass | A |
| Approve twice; reject after approve | `409` | Pass | A, L |
| 3 concurrent approvals by 3 ADMINs | 1 × `200`, 2 × `409`, one driver profile | Pass | A |
| Approval fails midway (forced error) | full rollback: role CUSTOMER, no driver, PENDING | Pass | A |
| Approval by an ADMIN deactivated meanwhile | `403` | Pass | A |
| DRIVER with an unfinished trip moved to another role | `409`; role and profile unchanged | Pass | A |
| Double click on "Gửi đơn" | one request | Pass (after fix T21-B1) | B |

## 4. Credentials and sensitive data

| Check | Result | By |
| --- | --- | --- |
| Password stored as bcrypt hash (existing `hash_password`), verifies, never equals the plain text | Pass | A |
| No `password` / `password_hash` in any response (register, profile, users) | Pass | A, L |
| Audit rows for registration contain no password (redaction of `password`, `password_hash`, `token`, `secret`) | Pass | A |
| New backend services contain no logging calls; new frontend code has no `console.*`, `localStorage` or `dangerouslySetInnerHTML` | Pass (code search) | review |
| Password change needs the current password; same password refused; old password stops working | Pass | A, L |
| Registration limited to 10 attempts per IP per hour; `429` + `Retry-After` | Pass | A |
| Password ≥ 8 characters, not blank, ≤ 72 bytes (bcrypt limit) | Pass | A, B |

## 5. Not tested / known limits

| Item | Why / state |
| --- | --- |
| Rate limits across several server processes | Limiter is in memory per process (existing design). One process tested |
| Account enumeration through registration | The form says "e-mail/phone already used"; mitigated only by the IP limit. Accepted risk, `OPEN` (T21-O5) |
| Revoking tokens after a password change | Not implemented (stateless JWT); `OPEN` (T21-O4) |
| CSRF | Not applicable to the current design: the token is sent in the `Authorization` header from `sessionStorage`, not in a cookie |
| XSS | React escaping only; no new raw-HTML rendering. No dedicated XSS test ran |
| Approval with an expired licence or a licence taken after submission | Code path present; no test ran |
| Phone conflict through driver writes | Mapped to `409`; no test ran |
| Load / brute-force at scale | Not in scope |

## 6. Totals

| Run | Result |
| --- | --- |
| pytest full suite (T21 seed removed) | 427 passed, 0 failed, 0 skipped |
| New security-relevant pytest cases (`test_registration`, `test_driver_applications`, `test_role_change`) | 66 passed |
| Live API smoke | 35/35 |
| Browser accounts walkthrough | 52/52, 0 console errors; the 3 failed API calls are the intended negative cases (2 × duplicate `409`, 1 × wrong password `400`) |
| Browser regression (earlier audit walkthrough) | 84/84, 0 console errors |
