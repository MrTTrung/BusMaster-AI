# TASK 21 – Customer Registration & Account Management: Implementation Report

**Date:** 2026-12-22 · **Branch:** `feature/frontend-integration` · **Base:** `eac173e`

Status words: **Implemented** = code exists; **Tested** = automated or live test ran and passed in this task; **Not tested** = exists but no test ran; **Not implemented**; **BLOCKED** = waiting for a decision.

## 1. Backend

| Item | Status | Where |
| --- | --- | --- |
| `POST /auth/register` – CUSTOMER only, server-assigned role, unknown fields refused, User + Customer in one transaction, audit `user.register` | Implemented, Tested | `endpoints/auth.py`, `services/account.py`, `schemas/account.py` |
| Password policy at registration and change: not blank, ≥ 8 characters, ≤ 72 bytes; bcrypt via existing `hash_password` | Implemented, Tested | `schemas/account.py`, `core/security.py` (unchanged) |
| E-mail unique (case-insensitive) and phone unique in canonical form (`+84…` = `0…`) | Implemented, Tested (incl. concurrent requests) | `services/account.py`, index `uq_users_phone_canonical` |
| Per-IP registration limit (`REGISTER_MAX_PER_IP=10` per `REGISTER_WINDOW_SECONDS=3600`), `429` + `Retry-After` | Implemented, Tested | `core/config.py`, `services/account.py` |
| `GET/PATCH /customers/me` – own profile; name and phone; User and Customer kept in step; audit `user.profile_update` | Implemented, Tested | `endpoints/customers.py`, `services/account.py` |
| `POST /auth/change-password` – any role; current password required; audit `user.password_change` | Implemented, Tested | `endpoints/auth.py`, `services/account.py` |
| Phone conflict mapped to `409` on `PUT /users` and driver writes | Implemented; Tested for `PUT /users`; driver path Not tested | `services/user.py`, `services/driver.py` |
| Login, `/auth/me`, deactivated account (`403`) | Existing, Tested again | `tests/api/test_registration.py` |
| E-mail/phone verification, password reset, token revocation after password change | Not implemented – `OPEN` (T21-O2…O4) | `BUSINESS_DECISION_MATRIX.md` §12 |

### Migration `c5e7a9d1f3b4` (revises `b9e3f1a7c5d2`)

- Upgrade first counts accounts that share a canonical phone. If any exist it stops with an error and changes nothing. It never edits data.
- Creates `uq_users_phone_canonical` (unique on `regexp_replace(phone, '^\+84', '0')` where phone is not null) and the `driver_applications` table.
- **Tested on `ai_smart_bus_test`:** upgrade → downgrade to `b9e3f1a7c5d2` → upgrade, all succeeded; suite passes at head.
- **Not applied to `ai_smart_bus` (development).** That needs the owner's go-ahead (T21-O7). The read-only check found 0 duplicate phones there, so it should apply cleanly. The dev database is also behind by the D-16 migration `b9e3f1a7c5d2`.

## 2. Frontend

| Screen / change | Status |
| --- | --- |
| `/register` – name, e-mail, phone, password, confirmation; no role field; client checks; duplicate e-mail/phone shown at the field; 429 message; signs in after success | Implemented, Tested in browser |
| `/profile` – all signed-in roles; CUSTOMER edits name and phone; e-mail read-only; password change for every role | Implemented, Tested in browser |
| Login page: register link; customers may be redirected back to `/profile`, `/driver-application`, `/my-driver-application` | Implemented, Tested |
| Public header: "Tài khoản" button; "Đăng ký" when signed out; "Làm tài xế" link for customers (≥ 1280 px; also from the profile page) | Implemented, Tested at 375 / 768 / 1024 / 1280 / 1440 px |
| `/admin/users` – role list includes CUSTOMER on edit; reason required; confirmation dialog listing the effects; only self-change locked | Implemented, Tested in browser |
| Double-submit guard (synchronous ref) on every new form and decision dialog | Implemented, Tested (double click sends one request) |
| Loading, empty and error states | Implemented; loading/empty seen in browser, error state not forced |
| `npm run build` (includes `tsc --noEmit`) | Passed |

Not changed: token storage (`sessionStorage`), the authentication architecture, the AI Smart Booking logic of TASK 20, and the visual design system.

## 3. Changes to existing behaviour

| Before | After | Why |
| --- | --- | --- |
| `UserUpdate.role` refused `CUSTOMER` (D-14 open) | Allowed, with `role_change_reason` | Brief option B |
| A user with a driver profile had to stay `DRIVER` | Allowed to leave when no unfinished trip; profile kept `INACTIVE` | Owner decision |
| Several accounts could share a phone | Unique per account (database index) | Owner decision |
| Manual trip creation accepted any driver profile | Refused (`409`) when the profile's account is not `DRIVER` | Prevents scheduling a former driver |
| Driver status could be set `ACTIVE` for any profile | Refused (`409`) when the account is not `DRIVER` | Keeps a kept profile inactive |
| Public header nav shown from 768 px | Shown from 1024 px (buttons cover 768–1023 px) | Header overflowed with the added account links (found by the regression run) |

Three existing tests in `tests/api/test_users.py` encoded the old rules. They were updated to the owner's decisions: the fixed shared phone in the payload helper, the role-change test and the "role takes effect immediately" test. No other existing test was changed.

## 4. Tests

| Suite | Result |
| --- | --- |
| Backend full suite (`ai_smart_bus_test`, T21 seed data removed) | **427 passed**, 0 failed, 0 skipped, 0 errors (361 before; 66 new). With the T21 seed loaded: 425 passed, 2 skipped (`test_ai.py:308`, `test_users.py:286` skip when extra vehicles / an extra active ADMIN exist) |
| New: `test_registration.py` 26 · `test_driver_applications.py` 25 · `test_role_change.py` 15 | all passed |
| Live API smoke on port 8000 (real app, test DB, AI disabled) | 35/35 |
| Browser – accounts walkthrough (`accounts` mode) | 52/52, 0 console errors |
| Browser – earlier TASK 21 audit walkthrough (`live` mode, regression) | 84/84, 0 console errors |
| Leftover test rows after runs | 0 (checked) |

Details per case: `TASK_21_SECURITY_TEST_REPORT.md`.

## 5. Bugs found and fixed during this task

| ID | Severity | Found by | Problem | Fix |
| --- | --- | --- | --- | --- |
| T21-B1 | P3 | browser | Two clicks in the same tick sent the driver application twice (the backend refused the second with `409`; no bad data) | Synchronous `useRef` guard on all new submit/decision handlers |
| T21-B2 | P3 | browser | 33 px horizontal overflow at 375 px for a signed-in non-customer (extra header button) | Booking button hidden below `sm` for every signed-in user |
| T21-B3 | P3 | regression run | ~180 px overflow at 768 px for a customer after the nav got `whitespace-nowrap` | Nav from `lg`; driver link from `xl`; header checked at five widths |
| T21-B4 | P4 | screenshot review | Desktop nav links wrapped to two lines; e-mail line broke mid-word on mobile admin list | `whitespace-nowrap`; `break-all` only on the e-mail |

## 6. Changed files

Backend: `api/v1/endpoints/{auth,customers,driver_applications}.py`, `api/v1/router.py`, `core/config.py`, `models/{__init__,user,driver_application}.py`, `schemas/{account,driver_application,user}.py`, `services/{account,driver_application,driver,trip,user}.py`, `alembic/versions/c5e7a9d1f3b4_add_driver_applications_and_phone_unique.py`, `.env.example`, `tests/conftest.py`, `tests/api/{account_factory,test_registration,test_driver_applications,test_role_change,test_users}.py`.

Frontend: `routes/index.tsx`, `components/layout/{AdminLayout,PublicLayout}.tsx`, `pages/auth/{LoginPage,RegisterPage}.tsx`, `pages/public/{ProfilePage,DriverApplicationPages}.tsx`, `pages/admin/{DriverApplicationsPage,UsersPage}.tsx`, `services/{account,driver-applications,users}.ts`.

Docs: `docs/API_INTEGRATION_CONTRACT.md` (§2.14, §11), `docs/BUSINESS_DECISION_MATRIX.md` (D-14, §12), the five TASK 21 account reports.
