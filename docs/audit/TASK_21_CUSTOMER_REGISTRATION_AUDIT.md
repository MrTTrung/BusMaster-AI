# TASK 21 – Customer Registration: Pre-implementation Audit (Phase 1–2)

**Date:** 2026-12-22 · **Branch:** `feature/frontend-integration` · **Base:** `eac173e` (D-16 audit trail, committed first at the owner's request)

This report records the state found before any TASK 21 account code was written, and the design that followed. What was built and tested is in `TASK_21_CUSTOMER_REGISTRATION_IMPLEMENTATION_REPORT.md`, `TASK_21_DRIVER_MEMBERSHIP_REPORT.md` and `TASK_21_SECURITY_TEST_REPORT.md`.

## 1. Git state at start

| Item | Found | Action |
| --- | --- | --- |
| Uncommitted D-16 audit-trail work from another session (19 files, overlapping `auth.py`, `users.py`, `services/user.py`, `conftest.py`) | Conflicted with the files TASK 21 had to change | Owner chose "commit D-16 first". Reviewed, migration round trip and full suite (361 passed) verified, committed unchanged as `eac173e`, pushed |
| `.agent/`, `.agents/` | Untracked, not part of this task | Left untouched |
| Local vs remote | Equal after `eac173e` | — |

## 2. Authentication and accounts as found

| Area | Found in code | Evidence |
| --- | --- | --- |
| Login | `POST /auth/login`, JWT HS256 (`sub`, `type=access`, `role`), no refresh token | `api/v1/endpoints/auth.py`, `core/security.py` |
| Session storage | Frontend keeps the token in `sessionStorage` | `frontend/src/lib/auth-storage.ts` |
| Role check | Role and `is_active` re-read from the database on every request | `api/deps/auth.py` (`get_current_user`, `require_roles`) |
| Password hashing | bcrypt via `hash_password` / `verify_password`, 72-byte limit enforced | `core/security.py` |
| Login throttling | In-memory per e-mail and per IP | `core/rate_limit.py` |
| Registration | **None** – no endpoint, no page | — |
| Own profile | **None** for customers; `/auth/me` read-only for all | — |
| User management | ADMIN-only `/users` (TASK 19); `CUSTOMER` could not be created or assigned (D-14 OPEN); a user with a driver profile was locked to `DRIVER` | `schemas/user.py`, `services/user.py` |
| Phone | `users.phone` nullable and **not unique**; `customers.phone` indexed, not unique | `models/user.py`, `models/customer.py` |
| Customer ↔ user link | `customers.user_id` nullable + unique; CUSTOMER bookings resolve the customer through it | `repositories/booking.py` |
| Driver profile | `drivers.user_id` unique, `license_number` unique, free-text `status` (default `ACTIVE`); only a `DRIVER` user may own one | `models/driver.py`, `services/driver.py` |
| Manual trip creation | Did not check the driver's account role or profile status | `services/trip.py` |
| Audit trail | D-16 `audit.stage(...)` writes in the same transaction; secrets excluded | `services/audit.py` |

## 3. Data checks (read-only)

| Database | Alembic head | Users | Duplicate phones (canonical `+84…` = `0…`) |
| --- | --- | --- | --- |
| `ai_smart_bus` (development) | `a7c4d2f6b8e1` (D-16 migration not yet applied there) | 5 (ADMIN 1, STAFF 2, DRIVER 2; 3 without phone) | 0 |
| `ai_smart_bus_test` | `b9e3f1a7c5d2` | test fixtures | 0 |

The development database was only read. No migration was run on it.

## 4. Gaps against the TASK 21 brief

1. No public registration; no guarantee that a client cannot choose its role.
2. Phone not unique, so "one account per phone" could not be enforced.
3. No customer profile page or password change.
4. No driver application model, endpoint or review screen.
5. Role-change rules from TASK 19 contradicted the brief (CUSTOMER locked; DRIVER profile locked to DRIVER; no reason recorded).
6. A trip could be assigned to a driver profile whose account was no longer `DRIVER`.

## 5. Owner decisions (2026-12-22)

| Question | Answer |
| --- | --- |
| Uncommitted D-16 work | Commit D-16 first |
| Phone at registration | Required, unique per account |
| DRIVER moved to another role | Keep the driver profile, set it `INACTIVE`; refuse while unfinished trips exist |
| Driver profile created on approval | `INACTIVE`, activated later by ADMIN/STAFF |

Recorded in `docs/BUSINESS_DECISION_MATRIX.md` §12 (T21-D1 … T21-D7) and the D-14 row.

## 6. Design (Phase 2)

| Element | Design | Reason |
| --- | --- | --- |
| Registration | `POST /auth/register`, body `extra="forbid"`, role set by the server to `CUSTOMER`, User + Customer created in one transaction | Client cannot send a role at all; one transaction avoids orphan accounts |
| Duplicate protection | Existing `users:write` advisory lock + case-insensitive e-mail check + canonical phone check; a unique expression index `uq_users_phone_canonical` as the final guard | Correct under concurrent requests |
| Existing walk-in Customer with the same phone | Never linked automatically | Linking would hand someone else's booking history to whoever registers first |
| Abuse | Per-IP limit `REGISTER_MAX_PER_IP` / `REGISTER_WINDOW_SECONDS` (10 per hour) on the existing in-memory limiter | No new package or store |
| Profile | `GET/PATCH /customers/me` (CUSTOMER), name and phone only; `POST /auth/change-password` for every role | E-mail is the login identifier; not changeable here |
| Driver application | New table `driver_applications` with one-`PENDING`-per-user partial unique index; status `PENDING`/`APPROVED`/`REJECTED`/`CANCELLED` | Database enforces "no second pending application" |
| Approval | ADMIN only, one transaction: lock application → lock user → create/reuse driver profile (`INACTIVE`) → role `DRIVER` → audit rows | Owner decisions; no partial state |
| Role management | `UserUpdate.role_change_reason` required on a role change; side effects on driver/customer profiles in the same transaction | Brief option B and owner decisions |
| Not done by design | Document upload, third-party licence checks, multi-company model, token storage change, refresh tokens | Not approved by the brief |
