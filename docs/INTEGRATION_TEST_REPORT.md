# AI Smart Bus - Backend Integration Test Report

**Date:** 2026-11-04  
**Branch:** `feature/backend-foundation`  
**Base commit:** `991f92e` (`docs: complete business analysis and UI UX design`)  
**Worktree state:** No branch switch, commit, push, merge, or force push was performed. All work remains uncommitted for review.

---

## 1. Objective and scope

Verify the complete backend foundation against the real PostgreSQL database, exercise cross-module HTTP workflows, confirm database constraints and migrations, fix only confirmed integration defects, and confirm that the frontend can integrate against the current API.

In scope:

- Authentication and role-based authorization
- Vehicles, drivers, customers
- Bookings
- Trips and trip stops (read path)
- Schedules
- Price rules
- Payments and refunds
- Incidents
- Maintenance
- Database constraints and transaction behaviour
- OpenAPI/health availability and migration state

Out of scope / not implemented in this phase:

- AI chat, AI parsing, approvals
- Maps, route and fuel estimation
- Reports and notifications
- Frontend changes
- Production payment gateway integration
- Database reset or destructive tests

---

## 2. Environment

| Item | Value |
| --- | --- |
| OS | Windows (win32) |
| Python | 3.11.9 |
| FastAPI | 0.115.4 |
| SQLAlchemy | 2.0.36 |
| Pydantic | 2.9.2 |
| Alembic | 1.14.0 |
| psycopg | 3.2.3 |
| pytest | 8.3.3 |
| Database server | PostgreSQL 18.6 |
| Database name | `ai_smart_bus` |
| Database user | `postgres` |
| Alembic head | `a7c4d2f6b8e1` |
| Test transport | `fastapi.testclient.TestClient` (real HTTP stack, real SQL) |
| Backend root | `C:\AI FOR BUS\backend` |

No `.env` file, secret, frontend file, or existing database row was modified. Test data was created through the API or directly in the test session and removed by a tracked-ID cleanup fixture.

---

## 3. Test approach

### 3.1 New integration suite

Added:

- `backend/tests/integration/__init__.py`
- `backend/tests/integration/test_backend_integration.py`

The suite uses the real database and covers cross-module flows rather than isolated unit behaviour:

- Users are created directly in PostgreSQL because no registration endpoint exists.
- Passwords use `hash_password(..., rounds=4)` for test speed.
- Tokens are obtained through the real `POST /api/v1/auth/login` endpoint.
- Domain entities are created through the HTTP API so endpoint, schema, service, repository and ORM layers are all exercised.
- Every created ID is tracked and deleted in foreign-key-safe order:
  `refunds -> payments -> incidents -> maintenance -> schedules -> trip_stops -> trips -> bookings -> customers -> drivers -> vehicles -> price_rules -> users`.
- Cleanup also removes rows that reference tracked parents, so API-created children cannot leak.
- A module-scoped baseline row count is captured before the suite, and the final test asserts that counts return exactly to baseline.

### 3.2 Regression baseline

The pre-existing suite passed `134` tests before integration testing. It was re-run after the changes:

- Existing tests: **134 passed**
- New integration tests: **52 passed**
- Combined: **186 passed, 0 failed**
- No regression was introduced.

Warnings (`4`) are pre-existing deprecations:

- Pydantic class-based `Config`
- FastAPI `on_event`
- pytest-asyncio default loop scope

---

## 4. Modules and scenarios covered

| Area | Scenarios | Result |
| --- | --- | --- |
| Health / OpenAPI | Health endpoint, OpenAPI document, required paths | PASS |
| Auth | Login success, wrong password, unknown email, inactive account, malformed token, `/auth/me` | PASS |
| Authorization | 9 protected endpoints reject anonymous calls; role matrix for customer, driver, staff, admin | PASS |
| UUID handling | 11 detail endpoints reject malformed UUIDs with 422; unknown valid UUIDs return 404 | PASS |
| Vehicles | Create, read, update, status change, duplicate plate, invalid status | PASS |
| Public-access deviation | Current unauthenticated access to vehicle/driver/customer endpoints documented | PASS (documents deviation) |
| Drivers | Create, read, update, status, duplicate user, duplicate licence | PASS |
| Customers | Create, read, update, duplicate user link | PASS |
| Bookings | Customer own-booking scoping, staff customer requirement, unknown customer, pricing update, status change, price rejection | PASS |
| Trips | Create with all links, driver scoping, other-driver denial, customer denial, stops read, unknown links, partial-row prevention, time validation | PASS |
| Schedules | Create with trip/booking links, filters, driver/customer denial, unknown trip, merged-window validation, status change | PASS |
| Price rules | Admin-only create, staff read, customer denial, XOR selector, effective window, JSONB round-trip, merged update validation | PASS |
| Payments | Create, zero amount, unknown booking, role denial, operator status update, list filter | PASS |
| Refunds | Full PENDING -> APPROVED -> SUCCEEDED flow, partial/full refund, over-limit denial, terminal transitions, zero amount, customer denial | PASS |
| Incidents | Staff incident with all links, driver own-trip report, other-driver denial, customer denial, invalid enum, unknown link, filters | PASS |
| Maintenance | Create, list, read, update, reversed dates, negative cost, unknown vehicle, driver/customer denial | PASS |
| Database constraints | Price-rule XOR, maintenance date order, refund status, positive payment amount (direct SQL, rolled back) | PASS |
| Cleanup | Baseline and final row counts identical | PASS |

### 4.1 Totals

| Category | Count |
| --- | --- |
| New integration tests | 52 |
| New tests PASS | 52 |
| New tests FAIL | 0 |
| New tests BLOCKED | 0 |
| Existing regression tests PASS | 134 |
| Full suite PASS | 186 |
| Full suite FAIL | 0 |
| Unexplained HTTP 500s in final run | 0 |

---

## 5. HTTP results

Key status codes observed from the real application stack:

| Scenario | Expected | Observed |
| --- | --- | --- |
| `GET /health` | 200 | 200 |
| `GET /api/v1/openapi.json` | 200 | 200 |
| Login with valid credentials | 200 | 200 |
| Login with wrong password | 401 | 401 |
| Login with unknown email | 401 | 401 |
| Login with inactive account | 403 | 403 |
| Malformed bearer token | 401 | 401 |
| Protected GET without token (9 endpoints) | 401 | 401 |
| Customer reading schedules/payments/refunds/incidents/maintenance/price-rules | 403 | 403 |
| Driver reading schedules or creating trips | 403 | 403 |
| Staff creating price rules | 403 | 403 |
| Customer reading own bookings | 200 | 200 |
| Customer reading another customer's booking | 403 | 403 |
| Malformed UUID path (11 endpoints) | 422 | 422 |
| Unknown valid UUID path (11 endpoints) | 404 | 404 |
| Vehicle create/read/update/status | 201/200/200/200 | 201/200/200/200 |
| Duplicate vehicle plate | 400 | 400 |
| Duplicate driver user or licence | 409 | 409 |
| Duplicate customer user link | 409 | 409 |
| Booking create by staff without `customer_id` | 422 | 422 |
| Booking create for unknown customer | 404 | 404 |
| Customer setting booking price | 403 | 403 |
| Booking/trip create with unknown linked entity | 404 | 404 |
| Reversed booking/trip/schedule/maintenance windows | 422 | 422 |
| Blank booking/trip status | 422 | 422 |
| Payment with zero amount | 422 | 422 |
| Refund exceeding remaining amount | 409 | 409 |
| Invalid refund transition | 409 | 409 |
| Invalid refund target value (`PENDING` via PATCH) | 422 | 422 |
| Invalid incident enum value | 422 | 422 |
| Invalid incident filter | 400 | 400 |
| Successful booking/trip/schedule/payment/refund/incident/maintenance creation | 201 | 201 |

No unexplained `500` remained in the final run.

### 5.1 Confirmed 500 defects found and fixed

1. **Malformed vehicle UUID returned 500**
   - Endpoint: `GET`, `PUT`, `PATCH /api/v1/vehicles/{vehicle_id}`
   - Cause: path parameter was typed as `str`, so PostgreSQL received an invalid UUID cast.
   - Fix: `backend/app/api/v1/endpoints/vehicles.py` now types `vehicle_id` as `UUID`.
   - Result: malformed UUID -> `422`; unknown valid UUID -> `404`.

2. **Invalid vehicle status returned 500**
   - Endpoint: `PATCH /api/v1/vehicles/{vehicle_id}/status`
   - Cause: the `status` method parameter shadowed the imported `fastapi.status` module in `VehicleService.update_status`, producing `AttributeError: 'str' object has no attribute 'HTTP_400_BAD_REQUEST'`.
   - Fix: renamed the parameter to `new_status` in `backend/app/services/vehicle.py`.
   - Result: invalid status -> `400` with the allowed-value list.

Both defects were found by the new integration tests and are covered by assertions.

---

## 6. Database and migration results

| Check | Result |
| --- | --- |
| `alembic current` | `a7c4d2f6b8e1 (head)` |
| `alembic check` | `No new upgrade operations detected.` |
| Migration execution | No new migration was required |
| Database reset | Not performed |
| Existing data modified | No |

### 6.1 Row counts before and after

Baseline (before integration suite):

| Table | Rows |
| --- | ---: |
| `alembic_version` | 1 |
| `users` | 2 |
| `drivers` | 1 |
| `vehicles` | 1 |
| `bookings` | 0 |
| `customers` | 0 |
| `trips` | 0 |
| `trip_stops` | 0 |
| `schedules` | 0 |
| `price_rules` | 0 |
| `payments` | 0 |
| `refunds` | 0 |
| `incidents` | 0 |
| `maintenance` | 0 |
| **TOTAL** | **5** |

Final counts after the full suite were identical, including the explicit `test_zz_row_counts_return_to_baseline` assertion. No test data remained.

### 6.2 Constraints verified

Verified through both HTTP validation and direct database inserts (each failed insert was rolled back):

- `ck_price_rules_single_selector` - exactly one of `vehicle_type` / `seat_capacity`
- `ck_maintenance_dates_ordered` - `end_date >= start_date`
- `ck_refunds_status_allowed` - only documented refund statuses
- `ck_payments_amount_positive` - payment amount greater than zero
- Unique constraints for vehicle plates, driver users, driver licences and customer user links

Transactions were also checked for atomicity: failed trip creation with an unknown booking, vehicle or driver did not leave a partial trip row.

---

## 7. Changed files

| File | Change |
| --- | --- |
| `backend/app/api/v1/endpoints/vehicles.py` | Vehicle path parameter typed as `UUID` to stop 500 on malformed IDs |
| `backend/app/services/vehicle.py` | Renamed shadowing `status` parameter to `new_status` to stop 500 on invalid status |
| `backend/tests/integration/__init__.py` | New integration test package |
| `backend/tests/integration/test_backend_integration.py` | New 52-test cross-module integration suite with tracked cleanup and row-count guard |
| `docs/INTEGRATION_TEST_REPORT.md` | This report |

No frontend file, `.env`, secret, migration, API contract, business rule, enum or pricing/payment policy was changed.

---

## 8. Remaining issues

### 8.1 HIGH - Vehicle, driver and customer endpoints are public

`docs/API_SPEC.md` §1 and §3 require authentication and Admin/Staff roles for internal vehicle, driver and customer operations. The current implementation has no auth dependency on these routers, including mutating calls:

- `POST/PUT/PATCH /api/v1/vehicles...`
- `POST/PUT/PATCH /api/v1/drivers...`
- `POST/PUT /api/v1/customers...`
- `GET /api/v1/customers` exposes customer name, phone and email without authentication.

Existing tests currently assert public vehicle read access, and the new suite records the current behaviour in `test_internal_reads_without_auth_document_contract_deviation`. Fixing this requires adding role dependencies and updating the existing public-access test. That is a contract and test change, so it is left OPEN pending approval.

**Frontend guidance:** always send the bearer token, and do not expose these internal endpoints to unauthenticated users. Do not treat public access as a supported contract.

### 8.2 HIGH / OPEN - No vehicle or driver overlap enforcement

Confirmed business rules require preventing vehicle and driver scheduling conflicts, but neither trip creation nor schedule creation checks overlaps. Schedule status semantics, cancelled-schedule handling, buffer/rest-gap rules and the database enforcement technique remain OPEN Q6. The integration suite intentionally does not assert conflict behaviour because the expected rule is not approved.

### 8.3 MEDIUM - Missing endpoints required by the contract

- No pricing estimate endpoint (`POST /api/pricing/estimate`) and no pricing formula; price rules are opaque JSON (Q5).
- No trip-stop write endpoint (`PATCH /api/trips/{id}/stops`); stops are read-only.
- No user registration or guest booking path; `POST /api/v1/bookings` requires a bearer token. API_SPEC allows guest booking creation, with lookup still OPEN Q2.
- No vehicle deletion endpoint (Q12).
- No AI, maps, reports or notifications modules in this backend phase.

### 8.4 MEDIUM - Status values are free-form

Booking, trip, schedule, payment and driver statuses accept operator-supplied strings because the business has not finalized enums or transitions (DATABASE.md §9). Refund transitions are the exception: they are confirmed and enforced.

### 8.5 LOW - Trailing-slash consistency

Vehicle routes are registered as `/api/v1/vehicles/`, while the rest of the API commonly exposes both slash variants. Clients requesting `/api/v1/vehicles` receive a redirect. Frontend should use the canonical paths returned by the OpenAPI document.

### 8.6 LOW - Error envelope

The contract recommends `{ "detail": "...", "code": "..." }`; the implementation returns FastAPI's `detail` only. No frontend contract decision has been approved.

---

## 9. OPEN business questions

| ID | Question | Impact |
| --- | --- | --- |
| Q2 | Guest booking lookup mechanism and whether guest creation is enabled | Guest frontend flow; current API requires auth |
| Q3 | Trip stop workflow and who may edit stops | No stop write endpoint |
| Q5 | Pricing formula, rule precedence, duplicate/overlap policy, who may view rules | No estimate endpoint; rules are opaque |
| Q6 | Vehicle/driver conflict rules, buffers, rest gaps, cancelled schedules | Conflict prevention not implemented |
| Q9 | Final enums and transitions for booking, trip, schedule, payment and driver statuses | Free-form status values |
| Q12 | Vehicle deletion: hard delete or inactive only | No deletion endpoint |
| Q19 | Incident storage and trip-linked reporting scope | Current implementation stores trip-linked incidents without severity/status workflow |
| - | Final timezone policy | Schedule day filtering currently uses UTC |
| - | Whether internal vehicle/driver/customer endpoints should be auth-protected now | HIGH public-data deviation above |

The refund table and its workflow are not in the BA data model, but the workflow was confirmed by the project owner and is implemented and tested.

---

## 10. Frontend readiness conclusion

**Conditional readiness.** The core backend foundation is stable and can be integrated by the frontend for internal or staging work:

- Auth, role checks and scoped access work for bookings, trips, schedules, payments, refunds, incidents and maintenance.
- CRUD and lifecycle flows for vehicles, drivers, customers, bookings, trips, schedules, price rules, payments, refunds, incidents and maintenance return consistent 200/201 responses.
- Validation returns 400/409/422 instead of 500 for the tested error paths.
- Migrations are at head and no new migration is required.
- The test suite cleans up after itself and the database is unchanged.

**Not ready for production or unauthenticated customer-facing use** until these are resolved:

1. Add authentication and role checks to vehicle, driver and customer endpoints (HIGH).
2. Approve and implement vehicle/driver overlap enforcement (HIGH).
3. Agree pricing formula and add the estimate endpoint (MEDIUM).
4. Decide guest booking and registration flows (MEDIUM).
5. Add trip-stop write support if the UI needs stop editing (MEDIUM).
6. Confirm status enums and transitions (MEDIUM).

Recommended frontend coordination:

- Use the `/api/v1` prefix and the OpenAPI document as the source of truth.
- Always send the bearer token, including for vehicle, driver and customer calls, so the UI remains correct after auth is added.
- Treat prices as decimal values, not floats, in UI state and formatting.
- Do not assume conflict detection, pricing calculation, guest checkout, stop editing, AI, maps, reports or notifications exist yet.
- Coordinate any contract changes before integrating.

---

## 11. Commands run

```powershell
# New integration suite only
cd C:\AI FOR BUS\backend
.\.venv\Scripts\python.exe -m pytest tests/integration -q --tb=short
# 52 passed, 4 warnings in 4.33s

# Full regression suite
.\.venv\Scripts\python.exe -m pytest -q --tb=short
# 186 passed, 4 warnings in 10.57s

# Migration state
.\.venv\Scripts\python.exe -m alembic current
# a7c4d2f6b8e1 (head)

.\.venv\Scripts\python.exe -m alembic check
# No new upgrade operations detected.

# Row counts
.\.venv\Scripts\python.exe C:\Users\ASUS\AppData\Local\Temp\opencode\count_rows.py
# TOTAL: 5 (same as baseline)
```

---

## 12. Re-verification addendum — 2026-11-29 (TASK 13)

**Scope:** read-only audit plus test execution against the configured local `ai_smart_bus` PostgreSQL database. No production data was reset. No source, schema, environment, or dependency was changed. Pytest cache writing was disabled for this run.

Command:

```powershell
cd C:\AI FOR BUS\backend
.\.venv\Scripts\python.exe -m pytest -q --tb=no -p no:cacheprovider
```

Result:

```text
196 passed, 4 warnings in 11.31s
```

Warnings are non-fatal and pre-existing:

- `pytest-asyncio` default fixture loop scope unset.
- Pydantic v2 class-based `Config` deprecation (`config.py`).
- FastAPI `@app.on_event("startup")` deprecation in `app/main.py`.

Migration state was also re-verified read-only:

```text
a7c4d2f6b8e1 (head)
```

Conclusion: the historical `196 passed` claim from TASK 12 is valid for the current repository state. The older `186 passed` figure in §11 remains a historical TASK 11 result and is superseded by this re-verification. This does not authorize TASK 14 implementation.
