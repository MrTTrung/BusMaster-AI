# AI Smart Bus - Backend Security Hardening Report

**Date:** 2026-11-04  
**Task:** Task 12 - Backend security hardening and API contract review  
**Branch:** `feature/backend-foundation`  
**Worktree state:** No branch switch, commit, push, merge, force push, frontend change, `.env` change, database reset, or migration change was performed. All changes remain uncommitted for review.

---

## 1. Objective and scope

Close the HIGH-severity access-control findings from Task 11 for the Vehicle, Driver and Customer modules:

- Vehicle endpoints were public.
- Driver endpoints were public.
- Customer endpoints were public and exposed PII.

The implementation was aligned with `docs/API_SPEC.md`:

- §1.1 - data-changing APIs require authentication and permission checks.
- §1.5 - customer phone/address must not be exposed on public APIs.
- §3.2 - vehicles are Admin/Staff only; the customer-facing `/api/public/vehicles` is only a recommendation pending approval.
- §3.3 - drivers are Admin/Staff for reads and edits, Admin for creation; drivers must not receive admin list endpoints.
- §3.11 - customers are Admin/Staff and explicitly "Not public".
- §4 - role matrix confirms vehicle writes and schedule writes for Staff/Admin.

Implementation prefix is `/api/v1`; the specification uses `/api`.

---

## 2. Endpoint protection before and after

### 2.1 Vehicles

| Method | Path | Documented roles | Before | After | Notes |
| --- | --- | --- | --- | --- | --- |
| GET | `/api/v1/vehicles/` | Admin, Staff | Public `200` | `401` unauthenticated, `403` Driver/Customer, `200` Admin/Staff | Internal fields protected |
| GET | `/api/v1/vehicles/{id}` | Admin, Staff | Public `200` | Same guard | Detail includes odometer/insurance data |
| POST | `/api/v1/vehicles/` | Admin, Staff | Public `201` | `401` unauthenticated, `403` Driver/Customer, `201` Admin/Staff | Documented create |
| PUT | `/api/v1/vehicles/{id}` | Spec lists `PATCH` as Admin/Staff | Public `200` | `401` unauthenticated, `403` Driver/Customer, `200` Admin/Staff | Existing method is `PUT`; see OPEN-2 |
| PATCH | `/api/v1/vehicles/{id}/status` | Not itemized; §4 "Vehicle write" = Staff/Admin | Public `200` | Same Admin/Staff guard | Status transitions remain OPEN-3 |

No vehicle `DELETE` endpoint exists. API_SPEC §3.2 marks hard delete versus inactive as **Q12 OPEN**, so no delete behaviour was added.

### 2.2 Drivers

| Method | Path | Documented roles | Before | After | Notes |
| --- | --- | --- | --- | --- | --- |
| GET | `/api/v1/drivers` and `/` | Admin, Staff | Public `200` | `401` unauthenticated, `403` Driver/Customer, `200` Admin/Staff | Satisfies "Driver must not receive admin list endpoints" |
| GET | `/api/v1/drivers/{id}` | Admin, Staff | Public `200` | Same guard | |
| POST | `/api/v1/drivers` and `/` | Admin | Public `201` | `401` unauthenticated, `403` Staff/Driver/Customer, `201` Admin | Staff can no longer create drivers |
| PUT | `/api/v1/drivers/{id}` | Spec lists `PATCH` as Admin/Staff | Public `200` | `401` unauthenticated, `403` Driver/Customer, `200` Admin/Staff | Existing method is `PUT`; see OPEN-2 |
| PATCH | `/api/v1/drivers/{id}/status` | Not itemized; profile edit is Admin/Staff | Public `200` | Same Admin/Staff guard | Exact status rights remain OPEN-3 |

### 2.3 Customers

| Method | Path | Documented roles | Before | After | Notes |
| --- | --- | --- | --- | --- | --- |
| GET | `/api/v1/customers` and `/` | Admin, Staff, "Not public" | Public `200` | `401` unauthenticated, `403` Driver/Customer, `200` Admin/Staff | PII is no longer public |
| GET | `/api/v1/customers/{id}` | Admin, Staff | Public `200` | Same guard | PII is no longer public |
| POST | `/api/v1/customers` and `/` | Not itemized; §1.1 requires auth | Public `201` | `401` unauthenticated, `403` Driver/Customer, `201` Admin/Staff | Least-privilege internal CRM boundary; see OPEN-1 |
| PUT | `/api/v1/customers/{id}` | Not itemized; §1.1 requires auth | Public `200` | Same guard | Least-privilege internal CRM boundary; see OPEN-1 |

Customer `DELETE` remains unimplemented (`405`); no delete contract was invented.

---

## 3. Role matrix for this hardening scope

| Resource / action | Guest | Customer | Driver | Staff | Admin |
| --- | --- | --- | --- | --- | --- |
| Vehicle list/detail | No | No | No | Yes | Yes |
| Vehicle create/edit/status | No | No | No | Yes | Yes |
| Vehicle hard delete | No | No | No | No | Pending Q12 |
| Driver list/detail | No | No | No | Yes | Yes |
| Driver create | No | No | No | No | Yes |
| Driver edit/status | No | No | No | Yes | Yes |
| Customer CRM list/detail | No | No | No | Yes | Yes |
| Customer CRM create/edit | No | No | No | Yes | Yes (OPEN-1) |
| Customer own CRM record | No | No self-service route documented | No | N/A | N/A |
| Vehicle maintenance | No | No | No | Yes | Yes (already protected) |

External roles receive no new permissions. `CUSTOMER` and `DRIVER` were not granted access merely because a self-service route might seem useful.

---

## 4. Code changes

| File | Change |
| --- | --- |
| `backend/app/api/v1/endpoints/vehicles.py` | Added existing `require_roles("ADMIN", "STAFF")` dependency to list, detail, create, update and status endpoints. |
| `backend/app/api/v1/endpoints/drivers.py` | Added `require_roles("ADMIN", "STAFF")` to reads and edits; `require_roles("ADMIN")` to driver creation; `require_roles("ADMIN", "STAFF")` to status. |
| `backend/app/api/v1/endpoints/customers.py` | Added `require_roles("ADMIN", "STAFF")` to list, detail, create and update. |
| `backend/tests/api/test_vehicles.py` | Reworked to cover 401/403/200/201, invalid tokens, forged role claims, detail and write guards. |
| `backend/tests/api/test_drivers.py` | Reworked all existing lifecycle/validation assertions to run as the documented role; added 401/403, Admin-only creation, forged-role and cross-role tests. |
| `backend/tests/api/test_customers.py` | Reworked all existing CRM assertions to use Staff/Admin; added 401/403, forged-role and cross-customer denial tests. |
| `backend/tests/api/test_bookings.py` | Updated the former "public endpoints still work" regression to require Staff authentication. |
| `backend/tests/api/test_payments.py` | Added Staff Bearer header to the vehicle/driver/customer regression reads. |
| `backend/tests/api/test_price_rules.py` | Same Staff Bearer header update. |
| `backend/tests/api/test_refunds.py` | Same Staff Bearer header update. |
| `backend/tests/api/test_schedules.py` | Same Staff Bearer header update. |
| `backend/tests/api/test_trips.py` | Same Staff Bearer header update. |
| `backend/tests/integration/test_backend_integration.py` | Seeded vehicles/customers as Staff and drivers as Admin; added headers to internal reads; replaced the Task 11 public-access deviation test with a role-enforcement test. |

No service, repository, schema, model, migration, authentication or frontend logic was rewritten.

### Why existing tests were changed

The changed assertions encoded the old, known-wrong behaviour that internal endpoints were public. The new assertions come directly from the confirmed contract:

- API_SPEC §3.2/§3.3/§3.11: Admin/Staff for vehicle, driver and customer reads.
- API_SPEC §3.3: Admin-only driver creation.
- API_SPEC §1.1/§1.5: authenticated writes and non-public customer PII.

Meaningful assertions (validation, duplicate conflicts, 404s, search, pagination, lifecycle) were retained. Only the caller identity changed.

---

## 5. Security test coverage

### 5.1 Unit/API tests

| Case | Vehicles | Drivers | Customers |
| --- | --- | --- | --- |
| No token -> `401` | GET, POST | GET list/detail, POST, PUT, PATCH | GET, POST, PUT |
| Invalid token -> `401` | GET | GET | GET |
| Valid token, wrong role -> `403` | Driver/Customer GET/POST/PUT/PATCH | Driver/Customer read/edit; Staff/Driver/Customer create | Driver/Customer GET/POST/PUT |
| Correct role -> success | Staff/Admin `200`/`201` | Admin create `201`; Admin/Staff read/edit `200` | Staff/Admin read `200`, create `201`, update `200` |
| Forged role claim cannot escalate | CUSTOMER token claiming `ADMIN` -> `403` | DRIVER token claiming `ADMIN` -> `403` | CUSTOMER token claiming `ADMIN` -> `403` |
| Cross-customer access blocked | N/A | N/A | CUSTOMER reading/updating own or another CRM record -> `403` |

The role is always re-read from the PostgreSQL `users` row inside `get_current_user`/`require_roles`; the JWT `role` claim is never used for authorization.

### 5.2 Results

| Run | Result |
| --- | --- |
| Modified modules (`test_vehicles.py`, `test_drivers.py`, `test_customers.py`) | **42 passed** |
| PostgreSQL integration suite (`tests/integration/test_backend_integration.py`) | **52 passed** |
| Full backend regression (`pytest -q`) | **196 passed, 0 failed, 4 warnings** |

The previous baseline was 186 passing tests. All 186 remain represented; the net increase is 10 new security assertions, and 6 regression tests were authenticated as described above.

### 5.3 PostgreSQL state

| Check | Result |
| --- | --- |
| Database | `ai_smart_bus` on PostgreSQL 18.6 |
| Alembic head | `a7c4d2f6b8e1` (unchanged) |
| Migrations added | None |
| Row counts after tests | `users=2`, `drivers=1`, `vehicles=1`, `alembic_version=1`; all other tracked tables `0` |
| Baseline preserved | Yes (same 5 rows as Task 11) |

The integration suite sends HTTP requests through the FastAPI stack against the real PostgreSQL database, including real login tokens, JWT verification, database-backed role checks, 401/403 responses and cross-role access attempts.

### 5.4 OpenAPI

All protected routes now advertise the `HTTPBearer` security scheme in the generated OpenAPI document, including the vehicle status sub-resource and customer create/update.

---

## 6. OPEN issues and BA-decision blockers

These were **not** decided or implemented by this task.

| ID | Issue | Current handling |
| --- | --- | --- |
| OPEN-1 | API_SPEC §3.11 documents only customer reads. Customer create/update roles are not itemized. | Endpoints are protected with Admin/Staff as a least-privilege internal CRM boundary because §1.1 requires authentication for writes. Exact write rights and whether guest/staff may create customers need BA confirmation. |
| OPEN-2 | API_SPEC lists `PATCH` for vehicle/driver edit, but the implementation exposes `PUT`. | Existing `PUT` is protected with the documented edit roles. No `PATCH` alias or route rename was added, to avoid an unapproved contract change. Contract reconciliation needs approval. |
| OPEN-3 | Vehicle and driver `/status` endpoints are not itemized; driver status values/transitions are not finalized. | Protected by the documented internal write boundary (Admin/Staff). Exact status permissions and transitions remain pending. |
| OPEN-4 | Customer-facing public vehicle list `/api/public/vehicles` is only a recommendation pending approval. | Not implemented. Internal `/api/v1/vehicles` remains Admin/Staff only. |
| OPEN-5 | No documented self-service route for a CUSTOMER to read or edit their own CRM profile. | CUSTOMER is denied all `/customers` routes, including their own record. If self-service is required, a dedicated scoped endpoint and contract need BA approval. |
| OPEN-6 | Operation logging for data-changing APIs is required by §1.1 but no audit-log implementation exists. | Not added in this task. Data-changing endpoints now require authentication/authorization, but write auditing remains a gap. |
| OPEN-7 | Vehicle hard delete versus inactive (Q12) and customer delete are unresolved. | No delete endpoints were added. |

---

## 7. Remaining risks reviewed but not implemented

These require business approval and were intentionally left unchanged:

- **Vehicle/driver schedule overlap - OPEN Q6.** No overlap or rest-gap enforcement was added.
- **Pricing estimate formula/API.** No formula or endpoint was introduced.
- **Guest booking.** Not implemented; guest booking and guest customer creation remain separate open decisions.
- **Trip-stop write API.** Not implemented.
- **Status enums.** Vehicle status validation is unchanged; driver status remains free-form pending DA approval.
- **Registration.** Customer self-registration remains unresolved.

---

## 8. Frontend readiness

Status: **partially ready; authenticated integration is now required.**

- The current frontend pages use local mock data and do not yet call these endpoints, so no frontend code was changed or broken.
- Admin/Staff screens must attach `Authorization: Bearer <token>` to all vehicle, driver and customer calls.
- The frontend must handle `401` (login/refresh flow) and `403` (hide or disable actions for the current role).
- Driver and Customer UI shells must not call `/vehicles`, `/drivers` or `/customers`; those calls now return `403`.
- Public marketing vehicle browsing cannot use `/api/v1/vehicles`. It needs the pending `/api/public/vehicles` decision (OPEN-4).
- Customer self-service profile/history needs a new scoped contract (OPEN-5).
- Customer create/update should only be called from internal CRM screens until OPEN-1 is confirmed.

---

## 9. Conclusion

The Task 11 HIGH-severity findings are closed for the documented scope:

- Vehicle, Driver and Customer internal endpoints now require valid JWTs.
- Roles are read from PostgreSQL, never trusted from the client.
- Driver creation is Admin-only.
- Driver and Customer roles cannot access internal fleet/CRM functions.
- Customer PII is no longer readable or writable anonymously.
- A CUSTOMER cannot read another customer's CRM record.
- All 186 previous tests remain covered; the full suite is **196 passed**.

Remaining work is limited to decisions that require Business Analyst approval (OPEN-1 to OPEN-7), not to unprotected endpoints in the reviewed modules.

**No commit, push or merge was performed.**
