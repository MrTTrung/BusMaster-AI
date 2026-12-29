# AI Smart Bus — API Integration Contract

**Date:** 2026-11-05  
**Branch:** `feature/backend-foundation`  
**Task:** TASK 13 — read-only frontend/backend integration audit  
**Evidence:** generated OpenAPI (OpenAPI 3.1, 37 paths, 57 operations: 56 under `/api/v1` plus `GET /health`), endpoint source, Pydantic schemas, service logic, and the current frontend source.

This document describes the **actual implemented contract**, not the aspirational contract in `docs/API_SPEC.md`. Where the two differ, the implementation wins and the difference is called out.

---

## 1. Global contract

### 1.1 Base URL and versioning

| Item | Value |
| --- | --- |
| Backend origin (dev) | `http://localhost:8000` |
| API prefix | `/api/v1` |
| Root health | `GET /health` (outside the prefix) |
| API health | `GET /api/v1/health` |
| Docs | `/api/v1/docs`, `/api/v1/redoc`, `/api/v1/openapi.json`; `/docs` redirects to `/api/v1/docs` |
| Frontend base URL | `VITE_API_BASE_URL`, default `http://localhost:8000` |
| Content type | `application/json` |
| Trailing slashes | Vehicles use `/api/v1/vehicles/`; other collections use no trailing slash. FastAPI redirects the alternate form, which can turn a `POST` into a redirected request. Clients should use the canonical path exactly. |

### 1.2 Authentication

- `POST /api/v1/auth/login` accepts `{ "email": string, "password": string }`.
- Failed logins are throttled (TASK 19): after `LOGIN_MAX_FAILURES` (default 5) wrong passwords for one e-mail from one client IP, or `LOGIN_MAX_FAILURES_PER_IP` (default 50) from one IP, within `LOGIN_FAILURE_WINDOW_SECONDS` (default 900), login answers `429` with a `Retry-After` header (seconds), even for a correct password. A successful login clears the e-mail's counter. Inactive accounts (`403`) are not counted. Counters are per backend process.
- Response: `{ "access_token": string, "token_type": "bearer", "expires_in": int, "user": UserResponse }`.
- `expires_in` is seconds; the backend default is 30 minutes (`ACCESS_TOKEN_EXPIRE_MINUTES=30`).
- Protected requests use `Authorization: Bearer <access_token>`.
- `GET /api/v1/auth/me` returns the current user.
- The role is always re-read from the `users` table on each request. The token does not carry a trusted role claim.
- Login accepts **email only**. There is no phone login.
- Tokens are not refreshable: `REFRESH_TOKEN_DAYS` exists in config but no refresh endpoint exists.
- No logout endpoint, password reset, registration, or user-management endpoint exists.
- Inactive users are rejected at login and on authenticated requests.

### 1.3 Roles and authorization

Roles: `ADMIN`, `STAFF`, `DRIVER`, `CUSTOMER`.

| Module | Read | Write |
| --- | --- | --- |
| Health | Public | — |
| Auth login | Public | — |
| Auth me | Any authenticated role | — |
| Vehicles | ADMIN, STAFF | ADMIN, STAFF |
| Vehicle maintenance | ADMIN, STAFF | ADMIN, STAFF |
| Drivers | ADMIN, STAFF | Update/status: ADMIN, STAFF; Create: ADMIN only |
| Customers | ADMIN, STAFF | ADMIN, STAFF |
| Bookings | ADMIN, STAFF, CUSTOMER (own only) | Create: ADMIN, STAFF, CUSTOMER (own/self); Update/status: ADMIN, STAFF |
| Trips | ADMIN, STAFF, DRIVER (own only) | ADMIN, STAFF |
| Trip stops | ADMIN, STAFF, DRIVER (own trip only) | No write endpoint |
| Schedules | ADMIN, STAFF | ADMIN, STAFF |
| Price rules | ADMIN, STAFF | ADMIN only |
| Payments | ADMIN, STAFF | ADMIN, STAFF |
| Refunds | ADMIN, STAFF | Create: ADMIN, STAFF; Status (approve/reject/succeed/fail): ADMIN only |
| Incidents | ADMIN, STAFF | Create/update: ADMIN, STAFF; Trip report: DRIVER, ADMIN, STAFF |
| Reports / dashboard / AI / users | Not implemented | Not implemented |

Scoping rules enforced in services:

- A CUSTOMER can list/get only bookings linked to their own customer profile.
- A DRIVER can list/get only trips assigned to their own driver profile, and can read stops for those trips.
- A CUSTOMER cannot set `quoted_price` or `confirmed_price`; values are ignored/restricted server-side.
- A DRIVER cannot create or update trips, schedules, or bookings.

**Frontend implication:** hiding a button is not authorization. The backend rejects unauthorized calls with `403`; the frontend must handle that state and render a useful error or a role-appropriate shell.

### 1.4 Response envelope and pagination

All list endpoints return:

```json
{ "items": [], "total": 0, "skip": 0, "limit": 100 }
```

| Item | Value |
| --- | --- |
| Pagination style | Offset pagination |
| `skip` | Default `0`, minimum `0` |
| `limit` | Default `100`, minimum `1`, maximum `1000` |
| Response fields | `items`, `total`, `skip`, `limit` |
| Page-number pagination | Not supported |
| Sorting parameters | Not supported |
| Cursor pagination | Not supported |

All list endpoints accept `skip` and `limit`. Search/filter parameters are per module:

| Module | Search / filter parameters |
| --- | --- |
| Vehicles | `search`, `status` |
| Drivers | `search`, `status` |
| Customers | `search` |
| Bookings | `search`, `status` |
| Trips | `search`, `status`, `booking_id`, `vehicle_id`, `driver_id` |
| Schedules | `search`, `status`, `vehicle_id`, `driver_id`, `trip_id`, `date` |
| Price rules | `vehicle_type`, `seat_capacity`, `is_active` (no `search`) |
| Payments | `search`, `booking_id`, `status` |
| Refunds | `payment_id`, `booking_id`, `status` (no `search`) |
| Incidents | `search`, `incident_type`, `category`, `vehicle_id`, `driver_id`, `trip_id`, `schedule_id` |
| Maintenance (global) | `vehicle_id` (no `search`); per-vehicle list has only `skip`/`limit` |

### 1.5 Default sort order

| List | Order |
| --- | --- |
| Bookings | `created_at DESC, id` |
| Trips | `created_at DESC, id` |
| Customers | `created_at DESC, id` |
| Drivers | `created_at DESC, id` |
| Payments | `payment_date DESC, id` |
| Refunds | `created_at DESC, id` |
| Price rules | `created_at DESC, id` |
| Maintenance | `start_date DESC, id` |
| Incidents | `occurred_at DESC, id` |
| Schedules | `start_time ASC, id` |
| Vehicles | **No explicit `order_by`** — database order is not guaranteed |

The frontend must not assume insertion order except where stated, and should not depend on vehicles being stable without an explicit sort.

### 1.6 Error contract

Errors use FastAPI’s default shape:

```json
{ "detail": "Human-readable message" }
```

Validation errors (`422`) use:

```json
{
  "detail": [
    { "loc": ["body", "field"], "msg": "message", "type": "value_error" }
  ]
}
```

| HTTP | Meaning in this backend |
| --- | --- |
| `400` | Business/domain validation (e.g. invalid vehicle status, empty status) |
| `401` | Missing/invalid/expired token |
| `403` | Authenticated but wrong role or wrong owner |
| `404` | Unknown id |
| `409` | Conflict, including duplicate unique values (e.g. duplicate license plate, since TASK 18 BUG-04) and booking assignment conflicts |
| `422` | Pydantic validation, or specific business validations such as `return_time` earlier than `departure_time` |
| `429` | Too many failed logins (`POST /auth/login` only); see `Retry-After` |

There is **no** `code` field, no error envelope, and no machine-readable error identifier. The frontend can branch on HTTP status, but must not depend on `detail` text being stable.

### 1.7 Identifiers

- All primary keys are UUIDs (PostgreSQL `UUID`), serialized as strings.
- Frontend mock ids such as `BK-202611-01`, `29B-999.45` (as id), and numeric ids are not valid API ids.
- There is **no booking code** field anywhere in the backend. The UI’s `bookingCode` / "Mã đơn" column has no source.
- Foreign keys (`customer_id`, `vehicle_id`, `driver_id`, `booking_id`, `trip_id`, `schedule_id`, `user_id`, `payment_id`) are UUIDs and must come from real API responses.

### 1.8 Dates, times, timezone

- Database columns use `DateTime(timezone=True)`.
- API timestamps are ISO-8601 date-times, normally with `+00:00` / `Z` semantics.
- Date-only fields: `license_expiry`, `registration_expiry`, `insurance_expiry`, `start_date`, `end_date`, `next_due_date` use ISO `YYYY-MM-DD`.
- The OpenAPI format is `date-time` or `date`; no custom timezone field exists.
- The application does **not** define a business timezone. The browser’s local timezone is not transmitted.
- Schedule `date` filtering is computed as **UTC day boundaries** (`00:00Z` to next `00:00Z`), not Vietnam local day boundaries.
- `return_time < departure_time` is rejected with `422`, but only when both values have compatible timezone awareness.
- `timestamp` from the health endpoint is produced with `datetime.utcnow().isoformat() + "Z"`.

**Open decision:** which timezone is authoritative for schedules, display, and day filters. This is not resolved by the code.

### 1.9 Money and decimals

| Field group | JSON type | Notes |
| --- | --- | --- |
| Booking `quoted_price`, `confirmed_price` | string or null | `Decimal` serialized as string (e.g. `"1234567.89"`) since TASK 18 BUG-05; requests accept a string or number |
| Payment `amount`, `refunded_amount`, `committed_refund_amount`, `remaining_refundable_amount` | string | `Decimal` serialized as string |
| Refund `amount` | string | `Decimal` serialized as string |
| Maintenance `odometer`, `cost` | string or null | `Decimal` serialized as string |
| Vehicle `fuel_consumption`, `current_odometer` | number or null | Endpoint casts to `float` |
| Driver/trip `distance_km` | number or null | Schema uses `float`/number |
| Price rule `rule_payload` | arbitrary object | No price formula is defined |

VND has no minor units in this system. The frontend must:

- Accept both number and numeric string.
- Avoid float arithmetic for totals and refunds.
- Format for display only after normalising to a decimal-safe representation.
- Not assume every money field is a `number`.

### 1.10 Enumerations and statuses

Only two database-level enums exist:

- `user_role`: `ADMIN`, `STAFF`, `DRIVER`, `CUSTOMER`.
- `vehicle_status`: `AVAILABLE`, `RESERVED`, `IN_TRIP`, `MAINTENANCE`, `INACTIVE`.

Vehicle status is validated in the service; any other value returns `400`.

Everything else is a free-form `VARCHAR` with a max length, validated only for shape:

| Entity | Field | Constraint |
| --- | --- | --- |
| Booking | `status` | string, max 20; transitions not enforced |
| Driver | `status` | string, max 20; allowed values not enforced |
| Trip | `status` | string, max 20; allowed values not enforced |
| Schedule | `status` | string, max 20; allowed values not enforced |
| Payment | `status` | string, max 30; transitions not enforced |
| Refund | `status` | create always `PENDING`; `PATCH` only accepts `APPROVED`, `REJECTED`, `SUCCEEDED`, `FAILED`, with transitions enforced (see §3.11) |
| Price rule | `is_active` | boolean |
| Incident | `incident_type` | enum: `VEHICLE`, `DRIVER`, `PASSENGER`, `ROUTE`, `OTHER` |
| Incident | `category` | enum: `COLLISION`, `BREAKDOWN`, `SEVERE_TRAFFIC`, `CUSTOMER_LATE`, `OTHER` |

The frontend’s status unions (`BookingStatus`, `TripStatus`) are **narrower than the backend**. Rendering code must tolerate unknown status strings and must not crash on a value outside the union.

### 1.11 Validation highlights

| Field | Rule |
| --- | --- |
| Phone | Backend normalises and validates against `^0\d{9,10}$` or `^\+84\d{9,10}$` |
| License plate | Trimmed and uppercased |
| License number | Trimmed and uppercased |
| Email (login) | `EmailStr` |
| Password | 1–128 characters |
| Vehicle seat capacity | `> 0` |
| Vehicle manufacture year | 1900–2100 |
| Vehicle fuel/odometer | `>= 0` |
| Booking passenger count / requested capacity | Schema integers; business checks in service |
| Price rule | Exactly one of `vehicle_type` or `seat_capacity`; `rule_payload` and `is_active` required |
| Payment | `amount`, `payment_method`, `payment_type`, `payment_date`, `status` required |
| Refund | `payment_id`, `amount` required; amount must not exceed refundable balance |
| Maintenance | `maintenance_type`, `start_date`, `end_date` required; `end_date >= start_date` implied by service validation |
| Incident description | max 5000 |
| Search/filter strings | max 100 where declared |

Validation errors surface as `422` with a `detail` array. Business-rule rejections may be `400`, `409`, or `422` depending on the service.

### 1.12 CORS

Backend allow-list:

- `http://localhost:5173`
- `http://127.0.0.1:5173`

Frontend Vite dev server: port `3000`.

**Integration blocker:** direct browser calls from the current dev server will fail CORS. Resolve before any live integration testing. This audit does not change either side.

---

## 2. Endpoint catalog (56 operations under `/api/v1`)

Legend: **Public** = no token; **Any** = any authenticated role; roles listed explicitly otherwise. All list endpoints accept `skip`/`limit`.

### 2.1 Health (1)

| # | Method | Path | Purpose | Roles | Params / body | Response |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | GET | `/api/v1/health` | API + DB health | Public | — | `{status, service, timestamp, database}` |

`GET /health` (root, outside `/api/v1`) returns `{status, service}` and is also public.

### 2.2 Auth (2)

| # | Method | Path | Purpose | Roles | Params / body | Response |
| --- | --- | --- | --- | --- | --- | --- |
| 2 | POST | `/api/v1/auth/login` | Login | Public | `LoginRequest` | `TokenResponse` |
| 3 | GET | `/api/v1/auth/me` | Current user | Any | — | `UserResponse` |

`LoginRequest`: `email` (email, required), `password` (1–128, required). Unknown fields are rejected (`extra="forbid"`).  
`TokenResponse`: `access_token`, `token_type` (default `bearer`), `expires_in`, `user`.

### 2.3 Vehicles (5)

All: ADMIN, STAFF.

| # | Method | Path | Purpose | Body / params | Response |
| --- | --- | --- | --- | --- | --- |
| 4 | GET | `/api/v1/vehicles/` | List | `skip`, `limit`, `search`, `status` | `{items,total,skip,limit}` (untyped `dict`; no OpenAPI schema) |
| 5 | POST | `/api/v1/vehicles/` | Create | `VehicleCreate` | Vehicle object, `201` (untyped) |
| 6 | GET | `/api/v1/vehicles/{vehicle_id}` | Detail | UUID path | Vehicle object (untyped) |
| 7 | PUT | `/api/v1/vehicles/{vehicle_id}` | Update | `VehicleUpdate` | Vehicle object (untyped) |
| 8 | PATCH | `/api/v1/vehicles/{vehicle_id}/status` | Status | `{status}` | Vehicle object (untyped) |

Vehicle object fields: `id`, `license_plate`, `vehicle_type`, `seat_capacity`, `brand`, `model`, `manufacture_year`, `fuel_consumption` (float), `status`, `registration_expiry`, `insurance_expiry`, `current_odometer` (float), `is_active`, `created_at`, `updated_at`.

### 2.4 Drivers (5)

| # | Method | Path | Purpose | Roles | Body / params | Response |
| --- | --- | --- | --- | --- | --- | --- |
| 9 | GET | `/api/v1/drivers` | List | ADMIN, STAFF | `skip`, `limit`, `search`, `status` | `DriverListResponse` |
| 10 | POST | `/api/v1/drivers` | Create | **ADMIN** | `DriverCreate` | `DriverResponse`, `201` |
| 11 | GET | `/api/v1/drivers/{driver_id}` | Detail | ADMIN, STAFF | UUID | `DriverResponse` |
| 12 | PUT | `/api/v1/drivers/{driver_id}` | Update | ADMIN, STAFF | `DriverUpdate` | `DriverResponse` |
| 13 | PATCH | `/api/v1/drivers/{driver_id}/status` | Status | ADMIN, STAFF | `DriverStatusUpdate` | `DriverResponse` |

`DriverCreate` requires `user_id` (existing user), `license_number`, `license_class`, `license_expiry`; optional `status`, `phone`. Since TASK 19 the user must have role `DRIVER` (approved decision); any other role answers `409`. Create the account first with `POST /api/v1/users`.

### 2.5 Customers (4)

All: ADMIN, STAFF.

| # | Method | Path | Purpose | Body / params | Response |
| --- | --- | --- | --- | --- | --- |
| 14 | GET | `/api/v1/customers` | List | `skip`, `limit`, `search` | `CustomerListResponse` |
| 15 | POST | `/api/v1/customers` | Create | `CustomerCreate` | `CustomerResponse`, `201` |
| 16 | GET | `/api/v1/customers/{customer_id}` | Detail | UUID | `CustomerResponse` |
| 17 | PUT | `/api/v1/customers/{customer_id}` | Update | `CustomerUpdate` | `CustomerResponse` |

`CustomerCreate` requires `full_name`, `phone`; optional `user_id` links the customer profile to a user account.

### 2.6 Bookings (5)

| # | Method | Path | Purpose | Roles | Body / params | Response |
| --- | --- | --- | --- | --- | --- | --- |
| 18 | GET | `/api/v1/bookings` | List | ADMIN, STAFF, CUSTOMER (own) | `skip`, `limit`, `search`, `status` | `BookingListResponse` |
| 19 | POST | `/api/v1/bookings` | Create | ADMIN, STAFF, CUSTOMER | `BookingCreate` | `BookingResponse`, `201` |
| 20 | GET | `/api/v1/bookings/{booking_id}` | Detail | ADMIN, STAFF, CUSTOMER (own) | UUID | `BookingResponse` |
| 21 | PUT | `/api/v1/bookings/{booking_id}` | Update | ADMIN, STAFF | `BookingUpdate` | `BookingResponse` |
| 22 | PATCH | `/api/v1/bookings/{booking_id}/status` | Status step (D-10) | ADMIN, STAFF | `BookingStatusUpdate` | `BookingResponse` |
| 22a | GET | `/api/v1/bookings/{booking_id}/transitions` | Next steps for this user | ADMIN, STAFF | UUID | `BookingTransitionsResponse` |

**Status steps (D-10, 2026-12-28; rules in `BUSINESS_DECISION_MATRIX.md` §17):**

- `BookingStatusUpdate`: `status` (`PENDING|QUOTED|CONFIRMED|COMPLETED|REJECTED|CANCELLED`, case-insensitive), `reason?` (3..500; required for `REJECTED` and `CANCELLED`), `customer_agreed?` (must be `true` for `CONFIRMED`), `quoted_price?` (only with `QUOTED`), `confirmed_price?` (only with `CONFIRMED`). A price already on the booking is enough. Price and status are saved together or not at all.
- **Breaking change:** free-text statuses are refused (`422`), a step outside the state machine is `409`, and `{"status": "CONFIRMED"}` alone is no longer enough.
- `422`: `BOOKING_QUOTE_REQUIRED`, `BOOKING_PRICE_REQUIRED`, `BOOKING_AGREEMENT_REQUIRED`, `BOOKING_REASON_REQUIRED`. `409`: `BOOKING_HAS_TRIPS`, `BOOKING_HAS_SCHEDULES`, `BOOKING_TRIP_EVIDENCE`, `BOOKING_TRIPS_UNFINISHED`. `403`: `BOOKING_ADMIN_CANCEL_ONLY`.
- `BookingTransitionsResponse`: `{booking_id, status, is_final, options: [{status, blocker, requires_reason, requires_customer_agreement, requires_price, warnings}]}`. Steps the role may not take are left out; `blocker` is a Vietnamese sentence or `null`. Clients show these options and keep no transition table of their own.
- `PUT /bookings/{id}` cannot clear a price the current status relies on (`409 BOOKING_PRICE_LOCKED`).

**Create rules:**

- ADMIN/STAFF must supply `customer_id`.
- CUSTOMER may omit `customer_id`; the server resolves the profile linked to the authenticated user.
- A CUSTOMER without a linked customer profile receives `403`.
- A CUSTOMER cannot set `quoted_price` / `confirmed_price`.
- New bookings are always created with `status="PENDING"`; the client cannot choose an initial status.
- There is no guest path for Charter. Shared Ride has one: see §16.2, guest booking.
- `passenger_count > 0` and `requested_seat_capacity > 0` are required by validation.
- `return_time` must not be earlier than `departure_time`.

**Response fields:** `id`, `customer_id`, `customer_name`, `customer_phone`, `customer_email`, `pickup_address`, `destination`, `departure_time`, `return_time`, `passenger_count`, `requested_seat_capacity`, `quoted_price`, `confirmed_price`, `status`, `operational_status` (`ASSIGNED`, `IN_TRIP` or `null`, derived from the trips), `notes`, `warnings` (filled only by the status change that caused them), `created_at`, `updated_at`.

There is **no** booking code, vehicle id, driver id, payment total, or paid amount on this response.

### 2.7 Trips (6)

| # | Method | Path | Purpose | Roles | Body / params | Response |
| --- | --- | --- | --- | --- | --- | --- |
| 23 | GET | `/api/v1/trips` | List | ADMIN, STAFF, DRIVER (own) | `skip`, `limit`, `search`, `status`, `booking_id`, `vehicle_id`, `driver_id` | `TripListResponse` |
| 24 | POST | `/api/v1/trips` | Create | ADMIN, STAFF | `TripCreate` | `TripResponse`, `201` |
| 25 | GET | `/api/v1/trips/{trip_id}` | Detail | ADMIN, STAFF, DRIVER (own) | UUID | `TripResponse` |
| 26 | PUT | `/api/v1/trips/{trip_id}` | Update | ADMIN, STAFF | `TripUpdate` | `TripResponse` |
| 27 | PATCH | `/api/v1/trips/{trip_id}/status` | Status | ADMIN, STAFF | `TripStatusUpdate` | `TripResponse` |
| 28 | GET | `/api/v1/trips/{trip_id}/stops` | Stops | ADMIN, STAFF, DRIVER (own trip) | UUID | `TripStopResponse[]` |

`TripCreate` requires `booking_id`, `vehicle_id`, `driver_id`, `status`. Optional `actual_start`, `actual_end`, `distance_km`.

Vehicle and driver overlaps are refused (`409`). There is no capacity, maintenance or licence check in trip creation/update.

**Time window of a trip (P1 schedule conflict, approved 2026-12-29):**

- A trip occupies its vehicle and driver from the booking's `departure_time` to its `return_time` (the expected end). All trips of a booking share that window.
- **Breaking change:** `POST /trips`, `POST /ai/confirm`, and `PUT /trips/{id}` with `booking_id`, `vehicle_id` or `driver_id` answer `422 TRIP_END_REQUIRED` while the booking has no `return_time`. Set it first with `PUT /bookings/{id}`. The server never guesses a duration. `POST /bookings` still accepts a booking without it.
- `return_time` must be **later** than `departure_time` (`422 TIME_RANGE_INVALID`; equal is refused). `PUT /bookings/{id}` checks this only when one of the two is sent.
- `PUT /bookings/{id}` with `return_time: null` is refused while the booking has a trip that is not `CANCELLED` (`409 TRIP_END_IN_USE`).
- Trips may touch: one may start at the very moment the previous one ends. The same rule applies to schedules and Shared Ride trips. No buffer is added (Q6 is open).
- Old trips whose booking has no valid `return_time`: an unfinished one blocks its vehicle and driver from its departure on, until the time is entered; the `409` names the booking to complete. A `COMPLETED` one blocks until its `actual_end`, or not at all without one, and cannot be reopened (`422 TRIP_END_REQUIRED`).
- The `409` text gives Vietnam time and short codes: `Trùng giờ: Xe 51B-123.45 và tài xế đã có chuyến #e7d1bdab từ 09/02/2027 02:22 đến 09/02/2027 12:22 (giờ Việt Nam)`.
- `409 CHANGED_MEANWHILE`: other writers kept changing the same trip; read it again and retry.

Trip status is one of `PLANNED`, `STARTED`, `ARRIVED_PICKUP`, `COMPLETED`, `INCIDENT`, `CANCELLED`; the order is not enforced except around `CANCELLED` (D-10):

- `TripStatusUpdate` takes `reason?` (3..500), required for `CANCELLED` (`422 TRIP_REASON_REQUIRED`). Only `PLANNED` and `INCIDENT` trips can be cancelled. The vehicle and driver are freed and linked schedules are cancelled in the same transaction. A cancelled trip is final (`409 TRIP_CANCELLED`); a trip cannot be created `CANCELLED`.
- A `COMPLETED`, `REJECTED` or `CANCELLED` booking takes no new trip (`409 BOOKING_CLOSED`). A completed trip of a completed booking is locked, except its distance (`409 TRIP_LOCKED`).
- A schedule cannot be active for a rejected or cancelled booking or a cancelled trip (`409 BOOKING_CLOSED`).

### 2.8 Schedules (5)

All: ADMIN, STAFF.

| # | Method | Path | Purpose | Body / params | Response |
| --- | --- | --- | --- | --- | --- |
| 29 | GET | `/api/v1/schedules` | List | `skip`, `limit`, `search`, `status`, `vehicle_id`, `driver_id`, `trip_id`, `date` | `ScheduleListResponse` |
| 30 | POST | `/api/v1/schedules` | Create | `ScheduleCreate` | `ScheduleResponse`, `201` |
| 31 | GET | `/api/v1/schedules/{schedule_id}` | Detail | UUID | `ScheduleResponse` |
| 32 | PUT | `/api/v1/schedules/{schedule_id}` | Update | `ScheduleUpdate` | `ScheduleResponse` |
| 33 | PATCH | `/api/v1/schedules/{schedule_id}/status` | Status | `ScheduleStatusUpdate` | `ScheduleResponse` |

`ScheduleCreate` requires `vehicle_id`, `driver_id`, `start_time`, `end_time`, `status`; optional `trip_id`, `booking_id`, `include_deadhead`.

**Overlaps are refused with `409` (same rule as trips, §2.7). No conflict-preview endpoint, no vehicle-suggestion endpoint, no cancel command.** `date` filters a single UTC day.

### 2.9 Price rules (5)

| # | Method | Path | Purpose | Roles | Body / params | Response |
| --- | --- | --- | --- | --- | --- | --- |
| 34 | GET | `/api/v1/price-rules` | List | ADMIN, STAFF | `skip`, `limit`, `vehicle_type`, `seat_capacity`, `is_active` | `PriceRuleListResponse` |
| 35 | POST | `/api/v1/price-rules` | Create | **ADMIN** | `PriceRuleCreate` | `PriceRuleResponse`, `201` |
| 36 | GET | `/api/v1/price-rules/{price_rule_id}` | Detail | ADMIN, STAFF | UUID | `PriceRuleResponse` |
| 37 | PUT | `/api/v1/price-rules/{price_rule_id}` | Update | **ADMIN** | `PriceRuleUpdate` | `PriceRuleResponse` |
| 38 | PATCH | `/api/v1/price-rules/{price_rule_id}/status` | Activate/deactivate | **ADMIN** | `{is_active}` | `PriceRuleResponse` |

`PriceRuleCreate` requires `rule_payload` (object), `is_active` (boolean), and exactly one of `vehicle_type` or `seat_capacity`. Optional `effective_from`, `effective_to` (date-times).

There is no pricing calculation endpoint. The meaning of `rule_payload` is not defined.

### 2.10 Payments (4)

All: ADMIN, STAFF.

| # | Method | Path | Purpose | Body / params | Response |
| --- | --- | --- | --- | --- | --- |
| 39 | GET | `/api/v1/payments` | List | `skip`, `limit`, `search`, `booking_id`, `status` | `PaymentListResponse` |
| 40 | POST | `/api/v1/payments` | Create | `PaymentCreate` | `PaymentResponse`, `201` |
| 41 | GET | `/api/v1/payments/{payment_id}` | Detail | UUID | `PaymentResponse` |
| 42 | PATCH | `/api/v1/payments/{payment_id}/status` | Status | `PaymentStatusUpdate` | `PaymentResponse` |

`PaymentCreate` requires `booking_id`, `amount`, `payment_method`, `payment_type`, `payment_date`, `status`.

`PaymentResponse` includes computed refund fields: `refunded_amount`, `committed_refund_amount`, `remaining_refundable_amount`. The internal `totals` aggregate is not exposed as a top-level field.

Payment status transitions are not enforced; values are free-form up to 30 characters. Exception (TASK 18.1.1): `POST /payments` rejects `REFUNDED` and `PARTIALLY_REFUNDED` (case-insensitive) with `422` at `body.status`, because only the refund service writes those values when a refund succeeds. `PATCH /payments/{id}/status` also rejects these two values with `422` (TASK 18 BUG-01). Since TASK 19 it answers `409` when the payment is already `PARTIALLY_REFUNDED` or `REFUNDED`: those statuses change only when a refund succeeds, never through this endpoint. The frontend does not use this endpoint.

### 2.11 Refunds (4)

List, detail and create: ADMIN, STAFF. Status transitions (`PATCH .../status`): ADMIN only — STAFF receives `403` (owner decision, TASK 18.2). DRIVER and CUSTOMER receive `403` on every refund endpoint. The role is read from the authenticated database user, never from token claims.

| # | Method | Path | Purpose | Body / params | Response |
| --- | --- | --- | --- | --- | --- |
| 43 | GET | `/api/v1/refunds` | List | `skip`, `limit`, `payment_id`, `booking_id`, `status` | `RefundListResponse` |
| 44 | POST | `/api/v1/refunds` | Create | `RefundCreate` | `RefundResponse`, `201` |
| 45 | GET | `/api/v1/refunds/{refund_id}` | Detail | UUID | `RefundResponse` |
| 46 | PATCH | `/api/v1/refunds/{refund_id}/status` | Transition (ADMIN only) | `RefundStatusUpdate` | `RefundResponse` |

`RefundCreate` requires `payment_id`, `amount`. New refunds start `PENDING`.

Allowed transitions:

- `PENDING → APPROVED` or `REJECTED`
- `APPROVED → SUCCEEDED` or `FAILED`

A successful refund recalculates the payment status to `PARTIALLY_REFUNDED` or `REFUNDED`.

### 2.12 Incidents (5)

| # | Method | Path | Purpose | Roles | Body / params | Response |
| --- | --- | --- | --- | --- | --- | --- |
| 47 | GET | `/api/v1/incidents` | List | ADMIN, STAFF | `skip`, `limit`, `search`, `incident_type`, `category`, `vehicle_id`, `driver_id`, `trip_id`, `schedule_id` | `IncidentListResponse` |
| 48 | POST | `/api/v1/incidents` | Create | ADMIN, STAFF | `IncidentCreate` | `IncidentResponse`, `201` |
| 49 | GET | `/api/v1/incidents/{incident_id}` | Detail | ADMIN, STAFF | UUID | `IncidentResponse` |
| 50 | PUT | `/api/v1/incidents/{incident_id}` | Update | ADMIN, STAFF | `IncidentUpdate` | `IncidentResponse` |
| 51 | POST | `/api/v1/trips/{trip_id}/incidents` | Driver trip report | DRIVER, ADMIN, STAFF | `TripIncidentCreate` | `IncidentResponse`, `201` |

`incident_type` and `category` are the only backend enums besides roles and vehicle status. `TripIncidentCreate` requires only `incident_type`, `category`, `description`, optional `occurred_at`; the trip id comes from the path.

### 2.13 Vehicle maintenance (5)

All: ADMIN, STAFF.

| # | Method | Path | Purpose | Body / params | Response |
| --- | --- | --- | --- | --- | --- |
| 52 | GET | `/api/v1/vehicles/{vehicle_id}/maintenance` | Per-vehicle list | `skip`, `limit` | `MaintenanceListResponse` |
| 53 | POST | `/api/v1/vehicles/{vehicle_id}/maintenance` | Create for vehicle | `MaintenanceCreate` | `MaintenanceResponse`, `201` |
| 54 | GET | `/api/v1/maintenance` | Global list | `skip`, `limit`, `vehicle_id` | `MaintenanceListResponse` |
| 55 | GET | `/api/v1/maintenance/{maintenance_id}` | Detail | UUID | `MaintenanceResponse` |
| 56 | PUT | `/api/v1/maintenance/{maintenance_id}` | Update | `MaintenanceUpdate` | `MaintenanceResponse` |

`MaintenanceCreate` requires `maintenance_type`, `start_date`, `end_date`; optional `odometer`, `cost`, `description`, `next_due_date`. Money fields serialize as strings.

### 2.14 Users (5) – TASK 19

All: **ADMIN** only (D-14). Other roles `403`, no token `401`.

| # | Method | Path | Purpose | Body / params | Response |
| --- | --- | --- | --- | --- | --- |
| 57 | GET | `/api/v1/users` | List | `skip`, `limit` (1–200), `search` (name/email/phone), `role`, `is_active` | `UserListResponse` |
| 58 | GET | `/api/v1/users/{user_id}` | Detail | UUID | `UserAdminResponse` |
| 59 | POST | `/api/v1/users` | Create | `UserCreate` | `UserAdminResponse`, `201` |
| 60 | PUT | `/api/v1/users/{user_id}` | Partial update | `UserUpdate` | `UserAdminResponse` |
| 61 | PATCH | `/api/v1/users/{user_id}/status` | Activate / deactivate | `{ "is_active": bool }` | `UserAdminResponse` |

- `UserCreate`: `full_name`, `email` (stored lower-case), optional `phone`, `role` in `ADMIN`/`STAFF`/`DRIVER`, `password` (8 characters to 72 bytes), optional `is_active` (default true). `CUSTOMER` → `422` (customers register themselves, §11). Duplicate e-mail (any case) → `409`; phone already used by another account (`+84…` = `0…`) → `409` (TASK 21).
- `UserUpdate`: any of `full_name`, `email`, `phone` (`null` clears), `role` (`ADMIN`/`STAFF`/`DRIVER`/`CUSTOMER`), `role_change_reason`. A role change without `role_change_reason` (≥ 5 characters) → `422`; the reason is stored in the audit log. `null` for the other fields → `422`. The password is not changed here.
- `UserAdminResponse`: user fields plus `driver_id` and `customer_id` (linked profiles, or `null`). Never contains the password hash.
- Guards (`409` unless noted): own role change; own deactivation; demoting or deactivating the last active ADMIN; moving a `DRIVER` away from `DRIVER` while the driver has trips not `COMPLETED`/`CANCELLED`. User writes are serialised with a transaction advisory lock.
- Side effects of a role change (TASK 21, same transaction): leaving `DRIVER` keeps the driver profile and sets it `INACTIVE`; returning to `DRIVER` sets it `ACTIVE`; becoming `CUSTOMER` creates a Customer profile if there is none (phone required, else `422`); leaving `CUSTOMER` keeps the Customer profile and bookings and cancels a `PENDING` driver application.
- Role and active state are re-read from the database on every request, so changes apply to existing tokens immediately.

---

## 3. Entity field contracts and frontend mapping

### 3.1 Auth / user

| API field | Type | Frontend need | Mapping note |
| --- | --- | --- | --- |
| `access_token` | string | Session token | Store securely; never log |
| `token_type` | string | Header scheme | Use `Bearer` |
| `expires_in` | int | Expiry timer | Seconds; derive absolute expiry at login |
| `user.id` | UUID | `userId` | String |
| `user.full_name` | string | Display name | Replaces hardcoded "Admin Quản Trị" |
| `user.email` | string | Account label | — |
| `user.phone` | string/null | Optional | — |
| `user.role` | string | Role guard | `ADMIN`/`STAFF`/`DRIVER`/`CUSTOMER` |
| `user.is_active` | bool | Account state | Reject inactive sessions |
| `created_at`, `updated_at` | datetime | Audit display | — |

### 3.2 Vehicle

| API field | Type | Frontend field | Mapping note |
| --- | --- | --- | --- |
| `id` | UUID | `id` | Direct |
| `license_plate` | string | `licensePlate` | snake→camel |
| `vehicle_type` | string | `vehicleType` | snake→camel |
| `seat_capacity` | int | `seatCapacity` | snake→camel |
| `brand`, `model` | string/null | `brand`, `model` | Nullable in API; UI currently assumes strings |
| `manufacture_year` | int/null | `manufactureYear` | Nullable |
| `fuel_consumption` | number/null | `fuelConsumption` | API number |
| `status` | enum string | `status` | Only enforced enum |
| `registration_expiry` | date/null | `registrationExpiry` | Nullable |
| `insurance_expiry` | date/null | `insuranceExpiry` | Nullable |
| `current_odometer` | number/null | `currentOdometer` | API number |
| `is_active` | bool | *(missing)* | Add to UI model |
| `created_at`, `updated_at` | datetime | *(missing)* | Add if needed |

### 3.3 Driver

| API field | Type | Frontend field | Mapping note |
| --- | --- | --- | --- |
| `id` | UUID | `id` | Direct |
| `user_id` | UUID | `userId` | Required on create |
| `full_name` | string/null | `fullName` | Joined from user |
| `phone` | string/null | `phone` | Joined from user |
| `email` | string/null | *(missing)* | Add if needed |
| `license_number` | string | `licenseNumber` | Uppercased by backend |
| `license_class` | string | `licenseClass` | UI narrows to `D`/`E`; API is free string |
| `license_expiry` | date | `licenseExpiry` | Date only |
| `status` | string | `status` | Free-form; UI union `ACTIVE/ON_TRIP/OFF_DUTY` is not enforced |
| `completed_trips_count` | *(absent)* | `completedTripsCount` | **No backend source** |
| `created_at`, `updated_at` | datetime | *(missing)* | — |

### 3.4 Customer

| API field | Type | Frontend field | Mapping note |
| --- | --- | --- | --- |
| `id` | UUID | `id` | Direct |
| `user_id` | UUID/null | *(missing)* | Links to login account |
| `full_name` | string | `fullName` / `customer` | — |
| `phone` | string | `phone` | Normalised/validated by backend |
| `email` | string/null | `email` | Nullable |
| `loyalty_class` | string/null | `loyaltyClass` | Free-form |
| `notes` | string/null | *(missing)* | — |
| `created_at`, `updated_at` | datetime | *(missing)* | — |

No total spend, debt, trip count, or booking history is returned.

### 3.5 Booking

| API field | Type | Frontend field | Mapping note |
| --- | --- | --- | --- |
| `id` | UUID | `id` | UI currently uses a booking code here |
| `customer_id` | UUID | *(missing)* | Required to join customers |
| `customer_name` | string/null | `customer` | Denormalised for display |
| `customer_phone` | string/null | `phone` | — |
| `customer_email` | string/null | *(missing)* | — |
| `pickup_address` | string | `pickupAddress` | — |
| `destination` | string | `destination` | UI displays a combined route |
| `departure_time` | datetime | `departureTime` | ISO → local display |
| `return_time` | datetime/null | `returnTime` | Nullable |
| `passenger_count` | int | `passengerCount` | — |
| `requested_seat_capacity` | int | `requestedSeatCapacity` | — |
| `quoted_price` | string/null | `quotedPrice` | Decimal string; kept as a string in the frontend |
| `confirmed_price` | string/null | `confirmedPrice` | Decimal string; kept as a string in the frontend |
| `status` | string | `status` | Free-form |
| `notes` | string/null | `notes` | — |
| `created_at`, `updated_at` | datetime | `createdAt` | — |
| *(absent)* | — | `bookingCode` | **No backend field** |
| *(absent)* | — | `plate`, `driver`, `paidAmount` | **No backend field on booking** |

### 3.6 Trip / trip stop

| API field | Type | Frontend need | Mapping note |
| --- | --- | --- | --- |
| `id` | UUID | Trip id | — |
| `booking_id` | UUID | Booking link | — |
| `vehicle_id` | UUID | Vehicle link | — |
| `driver_id` | UUID | Driver link | — |
| `vehicle_license_plate` | string/null | Display plate | Denormalised |
| `driver_name` | string/null | Display driver | Denormalised |
| `actual_start`, `actual_end` | datetime/null | Execution times | — |
| `distance_km` | number/null | Distance | — |
| `status` | string | Status | Free-form |
| `created_at`, `updated_at` | datetime | Audit | — |
| Stop: `id`, `trip_id` | UUID | — | — |
| Stop: `stop_order` | int | Sequence | — |
| Stop: `stop_type` | string | Pickup/dropoff | Not enumerated in schema |
| Stop: `address` | string | Display | — |
| Stop: `lat`, `lng` | number/null | Map | Optional |
| Stop: `planned_time` | datetime/null | Schedule | — |

### 3.7 Schedule

| API field | Type | Frontend need | Mapping note |
| --- | --- | --- | --- |
| `id` | UUID | Schedule id | — |
| `vehicle_id`, `driver_id` | UUID | Lanes/resources | — |
| `trip_id`, `booking_id` | UUID/null | Links | Optional |
| `vehicle_license_plate` | string/null | Lane label | — |
| `driver_name` | string/null | Lane label | — |
| `start_time`, `end_time` | datetime | Gantt block | ISO → local |
| `status` | string | Block status | Free-form |
| `include_deadhead` | bool | Planning hint | — |
| `created_at`, `updated_at` | datetime | Audit | — |

### 3.8 Price rule

| API field | Type | Frontend need | Mapping note |
| --- | --- | --- | --- |
| `id` | UUID | Rule id | — |
| `vehicle_type` | string/null | Selector | Exactly one of this or seat capacity |
| `seat_capacity` | int/null | Selector | — |
| `rule_payload` | object | Rule definition | Schema is free-form; no UI semantics defined |
| `is_active` | bool | Enabled | — |
| `effective_from`, `effective_to` | datetime/null | Validity | — |
| `created_at`, `updated_at` | datetime | Audit | — |

### 3.9 Payment

| API field | Type | Frontend need | Mapping note |
| --- | --- | --- | --- |
| `id` | UUID | Payment id | — |
| `booking_id` | UUID | Booking link | — |
| `amount` | string | Amount | Parse decimal string |
| `payment_method`, `payment_type` | string | Labels | Free-form |
| `payment_date` | datetime | Date | — |
| `status` | string | Status | Free-form |
| `refunded_amount` | string | Refunded total | Computed |
| `committed_refund_amount` | string | Pending refunds | Computed |
| `remaining_refundable_amount` | string | Refundable balance | Computed |
| `created_at`, `updated_at` | datetime | Audit | — |

### 3.10 Refund

| API field | Type | Mapping note |
| --- | --- | --- |
| `id` | UUID | — |
| `payment_id` | UUID | Payment link |
| `booking_id` | UUID | Derived from payment |
| `amount` | string | Decimal |
| `status` | string | `PENDING`/`APPROVED`/`REJECTED`/`SUCCEEDED`/`FAILED` |
| `created_at`, `updated_at` | datetime | — |

### 3.11 Incident

| API field | Type | Mapping note |
| --- | --- | --- |
| `id` | UUID | — |
| `incident_type` | enum string | `VEHICLE`/`DRIVER`/`PASSENGER`/`ROUTE`/`OTHER` |
| `category` | enum string | `COLLISION`/`BREAKDOWN`/`SEVERE_TRAFFIC`/`CUSTOMER_LATE`/`OTHER` |
| `description` | string | max 5000 |
| `occurred_at` | datetime | Defaults server-side if omitted |
| `vehicle_id`, `driver_id`, `trip_id`, `schedule_id` | UUID/null | Optional links |
| `created_at`, `updated_at` | datetime | — |

### 3.12 Maintenance

| API field | Type | Mapping note |
| --- | --- | --- |
| `id` | UUID | — |
| `vehicle_id` | UUID | — |
| `maintenance_type` | string | Free-form |
| `start_date`, `end_date` | date | Date-only |
| `odometer` | string/null | Decimal string |
| `cost` | string/null | Decimal string |
| `description` | string/null | — |
| `next_due_date` | date/null | — |
| `created_at`, `updated_at` | datetime | — |

### 3.13 Cross-cutting mapping rules

| Concern | Rule |
| --- | --- |
| Naming | API is `snake_case`; frontend is `camelCase`. Add one mapper layer; do not rename API fields in components. |
| Nullability | Treat every optional field as nullable. Current UI types assume non-null strings/numbers in many places. |
| Money | Normalise number and string to a decimal-safe type; format at the edge. |
| Dates | Parse ISO explicitly. Never rely on `new Date("YYYY-MM-DD HH:mm")` browser-specific parsing. |
| IDs | UUID strings only. Never confuse plate/booking code with an id. |
| Enums | Treat unknown statuses as displayable text, not as a crash. |
| Pagination | Always send `skip`/`limit`; read `total` for counts. Do not assume the first page is all data. |
| Search | Search is server-side and module-specific; the admin global search cannot be implemented with one endpoint. |
| Errors | Inspect status first; parse `detail` as string or array. |
| Auth | Attach bearer token to every private call; on `401` clear the session and redirect to login. |

---

## 4. Feature mapping register (69 rows)

Status definitions:

- **READY** — the endpoint and core contract are usable with routine naming/format adapters.
- **PARTIAL** — an endpoint exists, but a required sub-operation, field, or rule is missing.
- **MISSING API** — no backend endpoint exists for the feature.
- **CONTRACT MISMATCH** — an endpoint exists but the data shape or semantics differ materially.
- **OPEN** — blocked by an unresolved business decision, not just missing code.

| Frontend Page | Chức năng | Backend API | Method | Auth/Role | Mapping | Status |
| --- | --- | --- | --- | --- | --- | --- |
| LoginPage | F01 — Đăng nhập bằng email/mật khẩu | `/api/v1/auth/login` | POST | Public | `email`,`password` → `access_token`,`token_type`,`expires_in`,`user`; store token, map `user.role` | READY |
| LoginPage / AdminLayout | F02 — Lấy phiên hiện tại | `/api/v1/auth/me` | GET | Any | `user.id/full_name/role/is_active` → shell identity and role | READY |
| LoginPage / api-client | F03 — Hết hạn token / refresh | — | — | — | Only `401` exists; `expires_in` is returned but no refresh endpoint | PARTIAL |
| AdminLayout | F04 — Đăng xuất | — | — | — | No logout endpoint; client can only discard the token | MISSING API |
| LoginPage | F05 — Quên mật khẩu | — | — | — | Link is inert; no reset request/confirm endpoint | MISSING API |
| LoginPage | F06 — Tự đăng ký / đặt lại mật khẩu | — | — | — | Policy and flow are undecided | OPEN |
| HomePage | F07 — Danh sách đội xe công khai | — | — | — | `/api/v1/vehicles` is ADMIN/STAFF only; no public catalogue endpoint | OPEN |
| BookingRequestPage | F08 — Gửi yêu cầu đặt xe công khai | `/api/v1/bookings` | POST | ADMIN, STAFF, CUSTOMER | Form has name/phone/email + fixed price; API needs `customer_id` or a linked CUSTOMER profile, ignores name/phone/email, forces `PENDING`, returns UUID not code | PARTIAL |
| BookingRequestPage | F09 — Báo giá ước tính | — | — | — | Fixed `6,800,000`; no pricing/estimate endpoint and formula is unresolved | OPEN |
| BookingLookupPage | F10 — Tra cứu đơn cho khách | — | — | — | No guest lookup endpoint and no booking code to look up | OPEN |
| AdminLayout / routes | F11 — Route guard và shell theo vai trò | `/api/v1/auth/me` | GET | Any | API supplies role; frontend has no guard or role filter yet | PARTIAL |
| AdminLayout | F12 — Tìm kiếm toàn cục | — | — | — | Search is per-module; no cross-entity search endpoint | MISSING API |
| AdminLayout | F13 — Thông báo | — | — | — | Bell is decorative; no notification endpoint | MISSING API |
| DashboardPage | F14 — Kiểm tra sức khoẻ backend | `/api/v1/health` | GET | Public | `status`,`service`,`timestamp`,`database` already consumed by `BackendHealthCheck` | READY |
| DashboardPage | F15 — Tổng hợp KPI điều hành | — | — | — | No dashboard endpoint; would require client aggregation of vehicles/bookings/payments plus debt/profit data that does not exist | PARTIAL |
| BookingsPage | F16 — Danh sách/chi tiết đơn | `/api/v1/bookings`, `/api/v1/bookings/{booking_id}` | GET | ADMIN, STAFF, CUSTOMER (own) | `items[]`, `total`; map `customer_name`/`customer_phone`; detail by UUID | READY |
| BookingsPage | F17 — Tạo đơn nội bộ | `/api/v1/bookings` | POST | ADMIN, STAFF | Requires `customer_id`; server forces `PENDING`; cannot set status | READY |
| BookingsPage | F18 — Cập nhật đơn | `/api/v1/bookings/{booking_id}` | PUT | ADMIN, STAFF | Accepts partial booking fields incl. prices | READY |
| BookingsPage | F19 — Báo giá / chốt giá | `/api/v1/bookings/{booking_id}` | PUT | ADMIN, STAFF | Prices are writable, but there is no dedicated quote/lock action or state guard | PARTIAL |
| BookingsPage | F20 — Hợp đồng dòng đơn (mã đơn, xe, tài xế, đã trả) | `/api/v1/bookings` | GET | ADMIN, STAFF, CUSTOMER (own) | No `bookingCode`, `vehicle`, `driver`, or `paidAmount`; ids are UUID and camelCase mapping is required | CONTRACT MISMATCH |
| BookingsPage | F21 — Luồng chuyển trạng thái đơn | `/api/v1/bookings/{booking_id}/transitions`, `/api/v1/bookings/{booking_id}/status` | GET, PATCH | ADMIN, STAFF | D-10 state machine, §2.6 | DONE |
| BookingsPage | F22 — Khách xác nhận báo giá | — | — | — | No customer confirmation endpoint or quote token | MISSING API |
| BookingsPage | F23 — Phân công xe/tài xế cho đơn | — | — | — | Trip creation links booking→vehicle/driver, but no assignment endpoint and no conflict check | MISSING API |
| SchedulePage | F24 — Danh sách/chi tiết lịch | `/api/v1/schedules`, `/api/v1/schedules/{schedule_id}` | GET | ADMIN, STAFF | `items[]`, filters `vehicle_id`/`driver_id`/`trip_id`/`date`; detail by UUID | READY |
| SchedulePage | F25 — Cập nhật trạng thái lịch | `/api/v1/schedules/{schedule_id}/status` | PATCH | ADMIN, STAFF | Free-form status string | READY |
| SchedulePage | F26 — Tạo/sửa lịch | `/api/v1/schedules`, `/api/v1/schedules/{schedule_id}` | POST/PUT | ADMIN, STAFF | `vehicle_id`,`driver_id`,`start_time`,`end_time`,`status` required; no overlap check | PARTIAL |
| SchedulePage | F27 — Gantt ngày/tuần/tháng | `/api/v1/schedules` | GET | ADMIN, STAFF | Provides blocks and resource labels; `date` is UTC-day only and there is no range query | PARTIAL |
| SchedulePage | F28 — Xem trước xung đột | — | — | — | No conflict-preview endpoint or conflict object in responses | MISSING API |
| SchedulePage | F29 — Gợi ý xe trống | — | — | — | No availability/suggestion endpoint; list has no time-range filter | MISSING API |
| SchedulePage | F30 — Huỷ lịch | — | — | — | Only generic status PATCH; no cancel command or side effects | MISSING API |
| SchedulePage | F31 — Chặn xung đột xe/tài xế | — | — | — | Backend does not enforce overlap, rest gap, maintenance, or capacity | OPEN |
| TripsPage | F32 — Danh sách/chi tiết chuyến | `/api/v1/trips`, `/api/v1/trips/{trip_id}` | GET | ADMIN, STAFF, DRIVER (own) | Filters `booking_id`/`vehicle_id`/`driver_id`/`status`; UUID detail | READY |
| TripsPage | F33 — Cập nhật trạng thái chuyến | `/api/v1/trips/{trip_id}/status` | PATCH | ADMIN, STAFF | Free-form status | READY |
| TripsPage | F34 — Đọc điểm dừng | `/api/v1/trips/{trip_id}/stops` | GET | ADMIN, STAFF, DRIVER (own trip) | Returns ordered stop array | READY |
| TripsPage | F35 — Tạo/sửa chuyến | `/api/v1/trips`, `/api/v1/trips/{trip_id}` | POST/PUT | ADMIN, STAFF | Required `booking_id`,`vehicle_id`,`driver_id`,`status`; no validation of conflicts/capacity | PARTIAL |
| TripsPage / DriverTripsPage | F36 — Lệnh vòng đời chuyến (start/arrive/complete) | — | — | — | Only generic status PATCH; no commands, side effects, or driver execution endpoint | MISSING API |
| TripsPage | F37 — Ghi điểm dừng | — | — | — | Stops are read-only; no create/update/delete stop endpoint | MISSING API |
| VehiclesPage | F38 — Danh sách/chi tiết xe | `/api/v1/vehicles/`, `/api/v1/vehicles/{vehicle_id}` | GET | ADMIN, STAFF | Untyped payload; map fields; no guaranteed order | READY |
| VehiclesPage | F39 — Thêm xe | `/api/v1/vehicles/` | POST | ADMIN, STAFF | `license_plate`,`vehicle_type`,`seat_capacity` required; plate normalized | READY |
| VehiclesPage | F40 — Sửa xe | `/api/v1/vehicles/{vehicle_id}` | PUT | ADMIN, STAFF | Partial update incl. `is_active` | READY |
| VehiclesPage | F41 — Đổi trạng thái xe | `/api/v1/vehicles/{vehicle_id}/status` | PATCH | ADMIN, STAFF | Enforced enum `AVAILABLE/RESERVED/IN_TRIP/MAINTENANCE/INACTIVE` | READY |
| VehiclesPage | F42 — Xem bảo dưỡng | `/api/v1/vehicles/{vehicle_id}/maintenance`, `/api/v1/maintenance` | GET | ADMIN, STAFF | Per-vehicle and global lists | READY |
| VehiclesPage | F43 — Ghi bảo dưỡng | `/api/v1/vehicles/{vehicle_id}/maintenance`, `/api/v1/maintenance/{maintenance_id}` | POST/PUT | ADMIN, STAFF | Create requires type/dates; money strings | READY |
| VehiclesPage | F44 — Ảnh/giấy tờ xe | — | — | — | No upload or document endpoint | MISSING API |
| VehiclesPage | F45 — Xoá/ngừng sử dụng xe | — | — | — | No delete; `is_active` via PUT only; deletion policy is unresolved | OPEN |
| DriversPage | F46 — Danh sách/chi tiết tài xế | `/api/v1/drivers`, `/api/v1/drivers/{driver_id}` | GET | ADMIN, STAFF | Joined `full_name`/`phone`/`email`; free-form status | READY |
| DriversPage | F47 — Sửa tài xế | `/api/v1/drivers/{driver_id}` | PUT | ADMIN, STAFF | Licence fields + status | READY |
| DriversPage | F48 — Đổi trạng thái tài xế | `/api/v1/drivers/{driver_id}/status` | PATCH | ADMIN, STAFF | Free-form status | READY |
| DriversPage | F49 — Thêm tài xế | `/api/v1/drivers` | POST | ADMIN | Requires existing `user_id`; no user-creation flow | PARTIAL |
| DriversPage | F50 — Thống kê tài xế (số chuyến, đánh giá) | — | — | — | `completedTripsCount`/rating have no backend source | MISSING API |
| CustomersPage | F51 — Danh sách/chi tiết khách | `/api/v1/customers`, `/api/v1/customers/{customer_id}` | GET | ADMIN, STAFF | Search by name/phone/email; UUID detail | READY |
| CustomersPage | F52 — Thêm khách | `/api/v1/customers` | POST | ADMIN, STAFF | `full_name`,`phone` required; optional `user_id` | READY |
| CustomersPage | F53 — Sửa khách | `/api/v1/customers/{customer_id}` | PUT | ADMIN, STAFF | Partial update | READY |
| CustomersPage | F54 — Hồ sơ 360 (chi tiêu, công nợ, hạng) | — | — | — | No aggregates; `loyalty_class` is free text only | MISSING API |
| CustomersPage | F55 — Lịch sử đơn/chuyến của khách | — | — | — | Booking list has no `customer_id` filter; no customer history endpoint | MISSING API |
| Public portal / Customer | F56 — Khách tự xem hồ sơ | — | — | — | No customer self-profile endpoint; `me` returns account only | OPEN |
| FinancePage | F57 — CRUD quy tắc giá | `/api/v1/price-rules`, `/api/v1/price-rules/{price_rule_id}` | GET/POST/PUT/PATCH | Read ADMIN/STAFF; write ADMIN | `rule_payload` is free-form; no calculation semantics | READY |
| FinancePage | F58 — Sổ thanh toán/hoàn tiền | `/api/v1/payments`, `/api/v1/refunds` (+ detail/status) | GET/POST/PATCH | ADMIN, STAFF (refund status: ADMIN only) | Decimal strings; refund state machine enforced | READY |
| FinancePage | F59 — Chi phí vận hành | — | — | — | No expense endpoint; only maintenance cost exists | MISSING API |
| FinancePage | F60 — Công nợ khách hàng | — | — | — | No receivable/debt endpoint or aggregate | MISSING API |
| AIAssistantPage | F61 — Chat với AI | — | — | — | No AI chat endpoint | MISSING API |
| AIAssistantPage | F62 — Bóc tách yêu cầu đặt xe | — | — | — | No parse-booking endpoint | MISSING API |
| AIAssistantPage | F63 — Phê duyệt đề xuất AI | — | — | — | No approval workflow endpoint; human-approval rules unresolved | MISSING API |
| ReportsPage / DashboardPage | F64 — Doanh thu/lợi nhuận/biểu đồ | — | — | — | No report/aggregation endpoint | MISSING API |
| ReportsPage | F65 — Xuất Excel | — | — | — | No export endpoint | MISSING API |
| UsersPage | F66 — Quản lý tài khoản/phân quyền | — | — | — | No user CRUD/role endpoint; admin policy unresolved | OPEN |
| DriverTripsPage / Incidents | F67 — API sự cố | `/api/v1/incidents`, `/api/v1/trips/{trip_id}/incidents` | GET/POST/PUT | ADMIN, STAFF; trip report DRIVER/ADMIN/STAFF | Typed incident enums; driver can report on own trip | READY |
| DriverTripsPage | F68 — UI báo sự cố | `/api/v1/trips/{trip_id}/incidents` | POST | DRIVER, ADMIN, STAFF | Button only calls `alert()`; no form, trip id, or wiring | PARTIAL |
| DriverTripsPage | F69 — Chia sẻ GPS | — | — | — | GPS toggle is local state; no location endpoint | MISSING API |

**Register counts:** 26 READY, 10 PARTIAL, 23 MISSING API, 1 CONTRACT MISMATCH, 9 OPEN = **69**.

### 4.1 Counts by module

| Module | READY | PARTIAL | MISSING API | CONTRACT MISMATCH | OPEN | Total |
| --- | --- | --- | --- | --- | --- | --- |
| Auth | 2 | 1 | 2 | 0 | 1 | 6 |
| Public booking / lookup | 0 | 1 | 0 | 0 | 3 | 4 |
| Admin shell | 0 | 1 | 2 | 0 | 0 | 3 |
| Dashboard | 1 | 1 | 0 | 0 | 0 | 2 |
| Bookings | 3 | 1 | 2 | 1 | 1 | 8 |
| Schedule | 2 | 2 | 3 | 0 | 1 | 8 |
| Trips | 3 | 1 | 2 | 0 | 0 | 6 |
| Vehicles | 6 | 0 | 1 | 0 | 1 | 8 |
| Drivers | 3 | 1 | 1 | 0 | 0 | 5 |
| Customers | 3 | 0 | 2 | 0 | 1 | 6 |
| Finance | 2 | 0 | 2 | 0 | 0 | 4 |
| AI assistant | 0 | 0 | 3 | 0 | 0 | 3 |
| Reports | 0 | 0 | 2 | 0 | 0 | 2 |
| Users | 0 | 0 | 0 | 0 | 1 | 1 |
| Driver / incidents | 1 | 1 | 1 | 0 | 0 | 3 |
| **Total** | **26** | **10** | **23** | **1** | **9** | **69** |

Note: module subtotals above group a few features differently from the screen list for readability; the grand total matches the register.

---

## 5. Screen-level contract summary

| Screen | Contract posture | Reason |
| --- | --- | --- |
| HomePage | OPEN | Public fleet catalogue endpoint and policy missing |
| BookingRequestPage | OPEN | Guest booking and pricing unresolved |
| BookingLookupPage | OPEN | Guest lookup and booking code unresolved |
| LoginPage | CONTRACT MISMATCH | Email-only API vs "email or phone" UI; no session handling |
| Admin shell / Dashboard | PARTIAL | Identity and health available; KPIs/reports missing |
| BookingsPage | CONTRACT MISMATCH | Row model includes fields the API does not return |
| SchedulePage | OPEN | Conflict prevention is an unresolved business rule |
| TripsPage | PARTIAL | Core CRUD exists; lifecycle commands and stop writes missing |
| VehiclesPage | PARTIAL | Core CRUD exists; images and delete policy missing |
| DriversPage | PARTIAL | Core CRUD exists; create needs a user; aggregates missing |
| CustomersPage | PARTIAL | Core CRUD exists; 360 metrics/history missing |
| FinancePage | PARTIAL | Ledger and price rules exist; expenses/debt missing |
| AIAssistantPage | MISSING API | No AI endpoints |
| ReportsPage | MISSING API | No reporting/export endpoints |
| UsersPage | MISSING API | No user-management endpoint |
| RoutesPage | MISSING API | No maps/route/fuel endpoint |
| Driver trips | PARTIAL | Trip status/stops/incident exist; commands and GPS missing |
| Driver schedule | CONTRACT MISMATCH | Route renders the trip screen; no driver schedule view |
| Driver incident | PARTIAL | Incident API exists; form is an `alert()` |
| Driver profile | CONTRACT MISMATCH | Route renders the trip screen; no profile data |
| NotFoundPage | Static | No integration needed |

---

## 6. Contract blockers and decisions

These items prevent a complete integration. They are recorded, **not decided**, by this audit.

| ID | Topic | Why it blocks integration | Impacted screens |
| --- | --- | --- | --- |
| B1 | CORS port mismatch | Vite runs on `3000`; backend allows `5173` only | All live calls |
| B2 | No booking code | UI and lookup are built around a human code; API exposes UUID only | Bookings, Lookup, BookingRequest |
| B3 | Guest booking/lookup | Public portal cannot authenticate, and bookings require a customer profile | BookingRequest, Lookup |
| B4 | Customer self-profile | CUSTOMER cannot fetch a customer profile through `/customers` | Customer portal |
| B5 | Pricing/quote policy | No estimate endpoint; `quoted_price`/`confirmed_price` are free numbers | BookingRequest, Bookings, Finance |
| B6 | Booking status workflow | Allowed statuses/transitions are not defined | Bookings |
| B7 | Schedule conflict rules | No overlap, rest-gap, maintenance, or capacity enforcement | Schedule, Trips, Bookings |
| B8 | Timezone policy | DB is timezone-aware; schedule day filter is UTC; no business timezone | Schedule, Bookings, Trips, Finance |
| B9 | Driver/user provisioning | Driver create needs an existing `user_id`; no user CRUD | Drivers, Users |
| B10 | Role policy for user admin | Who may create/disable users and reset passwords is undecided | Users |
| B11 | AI human-approval contract | No AI endpoints and no approval/audit model | AI Assistant, Schedule |
| B12 | Public fleet policy | `/vehicles` is internal; no public catalogue contract | Home |
| B13 | Missing modules | Reports, AI, users, routes/fuel, notifications, expenses, debt, GPS, images, exports | Multiple |
| B14 | Vehicle response typing | Vehicle endpoints return untyped `dict`, so no generated client types | Vehicles |

---

## 7. Contract verification checklist

Before declaring a module integrated:

- [ ] Call the canonical path (trailing slash for vehicles) with a valid bearer token.
- [ ] Confirm the role used is the least-privileged role that should access the screen.
- [ ] Verify `401` (no token), `403` (wrong role/owner), `404` (unknown id), and `422` (invalid body) are rendered distinctly.
- [ ] Verify list `total`, `skip`, and `limit` drive pagination and counts.
- [ ] Verify search/filter parameters are sent server-side, not applied only to the current page.
- [ ] Verify UUIDs are preserved as strings and never replaced with display codes.
- [ ] Verify snake_case→camelCase mapping is centralised.
- [ ] Verify nullable API fields do not become `"null"` or `NaN` in the UI.
- [ ] Verify money renders correctly from both number and string sources.
- [ ] Verify ISO timestamps display in the agreed business timezone.
- [ ] Verify unknown status strings render safely.
- [ ] Verify the UI does not offer an action that the backend will reject.
- [ ] Verify no token, secret, or full customer PII is logged.

---

## 8. Re-verification addendum — 2026-11-29

**Scope:** read-only. Backend `.py` sources were last modified 2026-11-04, so the implemented 56-operation contract above is unchanged. Seven frontend pages were modified 2026-11-09; the frontend still calls only `GET /api/v1/health`.

### 8.1 Verified environment facts

| Check | Result |
| --- | --- |
| PostgreSQL service | `postgresql-x64-18` — Running, Automatic |
| Alembic state | `a7c4d2f6b8e1 (head)` — verified with read-only `python -m alembic current` |
| Backend process on port 8000 | Not listening; no live OpenAPI/health inflation performed |
| Backend dependency file | `backend/requirements.txt` unchanged since 2026-11-02 |
| Python used by backend venv | `3.11.9` (system `python` is `3.15.2`; use the backend venv) |

### 8.2 CORS correction to §1.12 / blocker B1

`backend/app/core/config.py:21` defines the default allow-list as `http://localhost:5173` and `http://127.0.0.1:5173`. However, `backend/.env.example` (unchanged since 2026-11-02) lists `http://localhost:5173`, `http://localhost:3000`, and `http://127.0.0.1:5173`. The actual runtime allow-list depends on `backend/.env`, which was not read during the original audit. Therefore B1 was **NEEDS INVESTIGATION / environment-dependent**, not a confirmed blocker and not confirmed resolved. Vite remains on port `3000` with no proxy (`vite.config.ts:13-16`). A later read-only inspection during the 2026-11-29 business-decision recording confirmed the effective `.env` origins; see §9. No secret values are reproduced here.

### 8.3 New frontend interactions and their contract status

All new UI interactions map to register rows already in §4; none creates a new backend capability:

| New UI interaction (2026-11-09) | Register row | Status | Contract note |
| --- | --- | --- | --- |
| Vehicle add/edit dialog (`VehiclesPage.tsx:331-435`) | F39 / F40 | READY | Form collects `license_plate`, `vehicle_type`, `seat_capacity`, `brand`, `manufacture_year`, fuel/odometer, two expiry dates, `status`. API uses snake_case; expiry dates are `YYYY-MM-DD`; numbers are nullable. |
| Vehicle local delete (`VehiclesPage.tsx:150-154`) | F45 | OPEN (Q12) | No API. Must be disabled until a delete/deactivate policy is approved. |
| Booking create/quote/confirm/cancel dialogs (`BookingsPage.tsx:304-369`, `135-166`) | F17 / F19 / F21 | READY / PARTIAL / OPEN | Create requires `customer_id` for ADMIN/STAFF. Backend has no booking code, no dedicated confirm/cancel action and no approved status transitions. |
| Schedule assignment dialog (`SchedulePage.tsx:255-309`) | F26 / F28 | PARTIAL / MISSING API | `POST /schedules` requires `vehicle_id`, `driver_id`, `start_time`, `end_time`, `status`. The UI's 60-minute overlap buffer is local-only; Q6 is open. |
| Driver creation with synthetic user id (`DriversPage.tsx:105-129`) | F49 | PARTIAL | `user_id` must be a real existing UUID; no user-provisioning API exists. |
| Customer add/edit (`CustomersPage.tsx:211-246`) | F52 / F53 | READY | `full_name` + `phone` required; backend normalises/validates phone. |
| Route price estimator (`RoutesPage.tsx:262-316`) | F09 / routes group | OPEN / MISSING API | No maps/route/fuel or pricing-estimate endpoint. |
| Trip incident dialog (`TripsPage.tsx:196-216`) | F68 | PARTIAL | `POST /api/v1/trips/{trip_id}/incidents` exists but is not called. |

No field, endpoint, role or business rule in the 69-row register was added, removed or reclassified by this re-verification except the CORS blocker status above.

**No code, configuration, database or environment value was changed by this addendum.**

---

## 9. Business decision status addendum — 2026-11-29

**Scope:** documentation/contract record only. This addendum does **not** authorize TASK 14 or any source/configuration/database change.

The project owner supplied business decisions on 2026-11-29. The canonical matrix is `docs/BUSINESS_DECISION_MATRIX.md`. It classifies every topic as one or more of:

1. `APPROVED`
2. `PROPOSED – PENDING APPROVAL`
3. `OPEN – BUSINESS DECISION REQUIRED`
4. `EXISTING IMPLEMENTATION – VERIFIED`

Contract effects recorded without implementation:

| Topic | Decision status | Contract effect |
| --- | --- | --- |
| CORS | `APPROVED` | Both backend environment allowlist and frontend development proxy; JWT Bearer; `allow_credentials=false`; no production wildcard. Current implementation still has `allow_credentials=True`, 5173-only config defaults, no Vite proxy, and a read-only-verified `.env` origin list containing 5173/3000/127.0.0.1:5173. |
| `SECRET_KEY` | `APPROVED` | Environment-only secret, no insecure production fallback, startup must fail clearly if missing/invalid. Current config still has a hardcoded fallback and no startup guard. |
| Timezone | `APPROVED` | Store UTC; display/interpret in `Asia/Ho_Chi_Minh`; use IANA database. Current schedule day filter is UTC and health timestamp is naive UTC. |
| Delete/deactivate | `APPROVED` general principle; `OPEN` details | Prefer deactivation/archive/soft delete; no destructive endpoint is authorized yet. |
| User/RBAC | `APPROVED` general principle; `OPEN` details | ADMIN provisions staff/driver accounts; backend remains authoritative. No user CRUD endpoint is authorized yet. |
| AI | `APPROVED` safety principle; `PROPOSED` schema | Suggestions/drafts only; human approval required. No AI table/API is authorized. |
| Audit logging | `APPROVED` principle; `OPEN` retention/access | Must identify actor/action/target/timestamp and avoid secrets/PII. No audit table/API is authorized. |
| Guest booking/lookup, booking code, pricing, cardinality, conflicts, statuses, financial rules, public vehicle catalogue | `PROPOSED` or `OPEN` | Must not be inferred into the contract or implemented without explicit approval. |

The 69-row integration register in §4 is unchanged by this addendum. Open decision gates remain open; approved principles only become implementable after explicit TASK 14 authorization.

**No code, configuration, database or environment value was changed by this addendum.**

## 10. TASK 20 addendum — AI Smart Booking (2026-12-22)

New endpoints (all under `/api/v1`). Authentication and the role check run before any AI provider check, so 401/403 never reveal whether AI is configured.

| Method & path | Roles | LLM | Writes | Request → response |
| --- | --- | --- | --- | --- |
| `POST /ai/parse-booking` (extended) | ADMIN, STAFF | yes, rate-limited | no | `{text, previous?}`; `previous` = `AIDraftContext` (the current draft). `text` ≥ 5 chars on a first message, ≥ 2 on a follow-up. Response adds `alternative_slots[]`; vehicle candidates add `score` (0–100) and `score_breakdown[]` |
| `POST /ai/customer/booking-draft` | CUSTOMER | yes, rate-limited | no | `{text, previous?}` → `AICustomerDraftResponse`: own draft only (`extracted`, `missing_fields`, `clarification_questions`, `warnings`). No fleet, driver, plate or other-customer data. `customer_name`/`customer_phone` always null |
| `POST /ai/availability` (extended) | ADMIN, STAFF | no | no | Optional `vehicle_class`, `preferred_seat_capacity` (1–100) only change the ranking |
| `POST /ai/time-slots` | ADMIN, STAFF | no | no | Same body as availability → `{requested_departure, requested_return, slots[], notes[]}`; window shifted ±1..3 h, ±24 h, same duration, future only, max 5 |
| `POST /ai/booking-analytics/ask` | ADMIN, STAFF | yes, rate-limited | no | `{question (3–500), date_from?, date_to?, basis}` → `{answer, answerable, cited_metrics[], unverified_numbers[], follow_up_questions[], analytics, model}` |
| `GET /ai/usage` | ADMIN | no | no | Token usage per feature/model since process start, plus the rate-limit settings |
| `GET /bookings/analytics` | ADMIN, STAFF | no | no | Query `date_from`, `date_to` (inclusive, Asia/Ho_Chi_Minh, ≤ 366 days, default current month), `basis` = `created` \| `departure` → `BookingAnalyticsResponse` (money as Decimal strings) |

Reused without change: `POST /bookings` (the customer's explicit confirmation creates the booking, status `PENDING`), `GET /bookings` and `GET /bookings/{id}` (customer-scoped), `POST /ai/confirm`.

Errors: `429` + `Retry-After` when the per-user AI limit is reached (no provider call is made); `503` when the AI key is missing; `502/504` provider errors and timeouts; `422` validation (including `date_to < date_from` and periods over 366 days).

Frontend: `/book` (customer smart booking), `/my-bookings`, `/my-bookings/:bookingId` (CUSTOMER), `/admin/booking-analytics` (ADMIN, STAFF); `services/ai.ts`, `services/booking-analytics.ts`.

---

## 11. TASK 21 addendum — accounts and driver membership (2026-12-22)

New endpoints (all under `/api/v1`). Every request body refuses unknown fields (`422`), so `role`, `is_active`, `user_id`, `status` or reviewer fields cannot be sent.

| Method & path | Roles | Request → response |
| --- | --- | --- |
| `POST /auth/register` | public | `{full_name (≥ 2 chars), email, phone, password}` → `UserResponse`, `201`. Role is always `CUSTOMER`; a Customer profile is created. Duplicate e-mail or phone → `409`; more than `REGISTER_MAX_PER_IP` attempts per `REGISTER_WINDOW_SECONDS` from one IP → `429` + `Retry-After` |
| `POST /auth/change-password` | any signed-in role | `{current_password, new_password}` → `204`. Wrong current password or same password → `400`; policy as `UserCreate` (`422`) |
| `GET /customers/me` | CUSTOMER | → `MyProfileResponse` `{id, full_name, email, phone, role, is_active, created_at, customer_id}` |
| `PATCH /customers/me` | CUSTOMER | `{full_name?, phone?}` → `MyProfileResponse`. E-mail and role cannot be changed here (`422`); phone used by another account → `409`. User and Customer profile are updated together |
| `POST /driver-applications` | CUSTOMER | `{license_number, license_class, license_expiry (after today), experience_years (0–60), note? (≤ 2000)}` → `DriverApplicationResponse`, `201`. Name and phone are copied from the account (phone missing → `422`). A second `PENDING` application → `409`; licence number of another driver → `409` |
| `GET /driver-applications/me` | CUSTOMER, DRIVER | → own applications, newest first (no reviewer identity) |
| `POST /driver-applications/{id}/cancel` | CUSTOMER | Own `PENDING` application → `CANCELLED`. Another user's application → `404`; not pending → `409` |
| `GET /admin/driver-applications` | ADMIN | `status?` (`PENDING`/`APPROVED`/`REJECTED`/`CANCELLED`), `search?` (name, phone, licence, e-mail), `skip`, `limit` (1–200) → `{items, total, skip, limit}`; items add `applicant_email`, `applicant_role`, `reviewer_name` |
| `GET /admin/driver-applications/{id}` | ADMIN | → `DriverApplicationResponse` (admin view) |
| `POST /admin/driver-applications/{id}/approve` | ADMIN | `{note?}` → one transaction: role `CUSTOMER` → `DRIVER`, driver profile created `INACTIVE` (or the kept profile reused), application `APPROVED` with `reviewed_by`, `reviewed_at`, `driver_id`, audit rows. Not pending → `409`; applicant inactive, no longer `CUSTOMER`, expired licence or licence of another driver → `409` |
| `POST /admin/driver-applications/{id}/reject` | ADMIN | `{reason (≥ 5 chars)}` → application `REJECTED`, reason stored, role unchanged. Not pending → `409` |

Other changes: `PATCH /drivers/{id}/status` and `PUT /drivers/{id}` refuse `ACTIVE` for a profile whose account is not `DRIVER` (`409`); `POST/PUT /trips` refuse a driver profile whose account is not `DRIVER` (`409`). STAFF gets `403` on every `/admin/driver-applications` route.

Frontend: `/register`, `/profile` (all signed-in roles; editing for CUSTOMER), `/driver-application` (CUSTOMER), `/my-driver-application` (CUSTOMER, DRIVER), `/admin/driver-applications` (ADMIN); role change with reason and confirmation in `/admin/users`. Services: `services/account.ts`, `services/driver-applications.ts`, `services/users.ts`.

---

## 12. TASK 23 addendum — AI safety, cost control and copilots (2026-12-23)

### 12.1 Safety and cost controls (Phase 5, all AI endpoints that may call the LLM)

- Rate limits: per user (`AI_MAX_REQUESTS_PER_USER`, default 30) **and** per client IP (`AI_MAX_REQUESTS_PER_IP`, default 120) in the same window (`AI_RATE_LIMIT_WINDOW_SECONDS`, default 600). Either limit answers `429` + `Retry-After`, after authentication and before any provider call.
- Prompt length: system + prompt longer than `AI_MAX_PROMPT_CHARS` (default 24 000) → `413` with a Vietnamese message; no provider call.
- Output: `maxOutputTokens` = `AI_MAX_OUTPUT_TOKENS` (default 2048) + `AI_THINKING_BUDGET` (default 512, sent as `thinkingConfig.thinkingBudget`; a negative value leaves the provider default). A cut-off answer (`finishReason: MAX_TOKENS`) → `502`, never a partial result.
- Duplicate requests: an identical request (same user, feature, prompt) within `AI_DEDUP_TTL_SECONDS` (default 120; 0 = off) gets the first answer again without a provider call; concurrent identical requests share one call. Failures are not reused.
- Timeout per provider call: `AI_TIMEOUT_SECONDS` (default 30, was 45); one retry on HTTP 500/503 only.
- `AI_PROVIDER=disabled` → `503` "AI đang tắt" (customer endpoint: the generic customer message).
- `GET /ai/usage` adds `rate_limit_per_ip`, `max_output_tokens`, `thinking_budget`, `max_prompt_chars`, `dedup_ttl_seconds`; each row adds `reused_calls`. No money cost is shown (no approved price list).
- Data sent to the provider: driver names are no longer sent when choosing a vehicle/driver (id, licence class and expiry only). The conversation draft is sent inside an untrusted `<draft_context>` block.

### 12.2 Operations copilot (Phase 2)

| Endpoint | Roles | LLM | Writes | Contract |
|---|---|---|---|---|
| `GET /ai/operations/snapshot?horizon_days=7` | ADMIN, STAFF | no | no | `horizon_days` 1–31 (else `422`). → `OperationsSnapshot`: `generated_at`, `timezone`, `window_start/end` (now → now + horizon), `incidents_since` (now − horizon), `metrics[]` (`{key,label,value}`), counts by status (vehicles, drivers, trips in window, bookings), `vehicle_issues[]`, `maintenance[]` (`state`: ongoing/upcoming/due/overdue), `incidents[]` (no description), `driver_issues[]`, `trip_issues[]` (`end_time` null = unknown end, see 12.6), `conflicts[]` (trip pairs sharing vehicle/driver; `end_time`/`other_end_time` null = unknown end), `vehicle_load[]` (trip counts, not utilisation), `notes[]`. Lists max 20 |
| `POST /ai/operations/ask` | ADMIN, STAFF | yes, rate-limited | no | `{question (3–500), horizon_days?}` → `OperationsAnswer`: `answer`, `answerable`, `facts[]` (cited metrics with backend values), `insights[]`, `suggestions[]` (`{text, reason}`; no reason → dropped), `insufficient_data[]`, `unverified_numbers[]`, `snapshot`, `model`, `requires_human_action: true` |

The provider receives driver and trip aliases (`TX-01`, `CH-01`), never driver names, phone numbers, licence numbers, customer data or incident descriptions; the backend maps aliases back in the answer. Flags are "cần kiểm tra" warnings only (D-08, Q6, D-10 open).

### 12.3 Analytics comparison (Phase 3)

`POST /ai/booking-analytics/ask` adds `previous_period`: `{date_from, date_to, basis, total_bookings, passengers_total, by_status[], total_change, total_percent_change}` for the period of the same length and basis that ends the day before the current one. Counts use the same fixed queries; `total_percent_change` is `null` when the previous count is 0. The model also receives `prev:*` and `change:*` metrics. Revenue, profit and pricing questions are answered `answerable: false` while P-01 and P-02 are pending; "Tổng giá chốt" keeps its own label.

### 12.4 Scheduling report (Phase 4)

| Endpoint | Roles | LLM | Writes | Contract |
|---|---|---|---|---|
| `GET /ai/scheduling/report?horizon_days=7` | ADMIN, STAFF | no | no | → `SchedulingReport`: `generated_at`, `horizon_days`, `window_start/end`, `items[]`, `notes[]`, `requires_human_action: true`. Each item: `kind` (`conflict` = trips sharing a vehicle/driver with overlapping windows; `resource_status` = trip whose vehicle is MAINTENANCE/INACTIVE/not active or whose driver is not ACTIVE), `conflict` (or null), `reasons[]`, `resolution` `{trip_id, booking_id, departure_time, end_time (null = unknown end, then no alternatives), required_seats, replace, vehicle_alternatives[≤3] {vehicle_id, license_plate, vehicle_type, seat_capacity, score, warnings, reason}, driver_alternatives[≤3] {driver_id, full_name, license_class, license_expiry, reason}, notes[]}` |

Alternatives come from the existing availability rule for that trip's own window; for a conflicting pair they are computed for the trip that departs later. Nothing is applied: changes go through `PUT /trips` (RBAC, advisory locks, conflict re-check). When nothing is free, `notes[]` explains why from the backend's exclusion reasons.

### 12.5 Frontend (Phase 6)

`/admin/ai-operations` (ADMIN, STAFF; menu "Copilot vận hành"): snapshot KPIs, ask tab with the four labelled parts of the answer, scheduling report with alternatives and a link to `/admin/trips` (no apply button), vehicle/maintenance, driver, trip, booking/incident tabs. `/admin/booking-analytics`: data scope line, previous-period comparison, reused-call column in the usage card. `/book`: lone return clock kept and the return date asked; values understood listed in the reply. Services: `services/ai-operations.ts`, `services/booking-analytics.ts`, `services/ai.ts`.

### 12.6 Unknown trip end (Phase 2.7, 2026-12-29)

A booking may have no return time, or an old one that is not after the departure. The departure is never returned, shown or sent to the AI in its place.

| Where | Value when the end is unknown |
|---|---|
| Snapshot `trip_issues[].end_time`, `conflicts[].end_time` / `other_end_time`; scheduling report `resolution.end_time` | `null`. A completed trip gives `actual_end`. `reasons[]` says "Chưa xác định giờ kết thúc" and that the vehicle and driver stay held until the booking has a valid return time |
| Scheduling report, trip to re-plan has no known end | `vehicle_alternatives` and `driver_alternatives` are empty; `notes[]` asks for the return time first |
| `POST /ai/availability`, `POST /ai/parse-booking`: `availability.window_end` | `null` when no return time was given; only the departure was checked (`notes[]`) |
| `POST /ai/parse-booking` (staff): `missing_fields`, `clarification_questions` | Include "Giờ về (giờ kết thúc dự kiến)" and a question. A return clock without a day is kept in `extracted.return_clock`; it is no longer read as the departure day |
| Data sent to the AI provider | The words "chưa xác định" / "Chưa xác định giờ kết thúc", never a time |

Creating or confirming a trip still answers `422 TRIP_END_REQUIRED` without a return time; the occupation rule in `trip_guard.py` is unchanged.

## 13. TASK 24 addendum — voice, documents, writing, Copilot tools (2026-12-23)

Router `app/api/v1/endpoints/ai_copilot.py`, mounted under `/api/v1/ai`. Schemas are in `app/schemas/ai_copilot.py`. Frontend client: `frontend/src/services/ai-copilot.ts`. "rate-limited" means the TASK 23 limits in §12.1 apply (30 per 10 min per user, 120 per IP, deduplication, usage tracking). All tests use fake providers.

### 13.1 Capabilities and voice

| Endpoint | Roles | LLM | Contract |
|---|---|---|---|
| `GET /ai/copilot/capabilities` | all 4 | no | → `{role, ai_enabled, voice {browser_stt, server_stt_enabled, max_seconds, languages}, documents {enabled, max_bytes, max_pages, max_rows, max_per_user, ttl_seconds, extensions}, writing_enabled, tools[]}`. `documents.enabled` and `writing_enabled` are true for ADMIN and STAFF only |
| `POST /ai/voice/transcribe?language=vi\|en\|ko` | all 4 | yes, rate-limited | Raw body `audio/wav` (PCM16 mono, 8–48 kHz, 0.3–60 s). Returns `{text, language, unclear, seconds, model}`. The text is for the user to edit, never auto-sent. Errors: `503` when `AI_VOICE_SERVER_STT_ENABLED=false` (default); `415` wrong type; `413` too long or too big; `400` invalid or too short; `501` provider without audio. Audio is not stored |

### 13.2 Documents (ADMIN, STAFF)

| Endpoint | LLM | Contract |
|---|---|---|
| `POST /ai/documents?filename=` | no | Raw body, at most 5 MB. Extension, MIME and byte signature must match (pdf, docx, xlsx, csv, txt, png, jpg/jpeg). → `201 DocumentInfo {id, name, kind, size, pages, sheets[], rows, chars, chunks, width, height, warnings[], stats[], personal_data_found, expires_at}`. Errors: `415`/`400` invalid, macro, entity, encrypted or abnormal compression ratio (zip bomb); `413` larger than 5 MB or too large once decompressed. A PDF over 50 pages or a table over 5000 rows is accepted, but only the first 50 pages / 5000 rows are read and a warning says so (verified in TASK 25); `409` more than 5 open documents; `429` more than 20 uploads per 10 min. Stored in memory for 30 min, private to user and role |
| `GET /ai/documents` | no | `{items: DocumentInfo[]}` |
| `DELETE /ai/documents/{id}` | no | `204`; `404` for other users or expired documents |
| `GET /ai/documents/{id}/search?q=` | no | Local keyword search → `{document_id, query, hits[{chunk_id, label, snippet, score}]}` |
| `POST /ai/documents/ask` | yes, rate-limited | `{document_ids[1–2], question 3–1000, task qa\|summarize\|extract\|explain_table\|compare\|find\|report, consent}`. `consent` must be true for every question (`400`, no AI call). → `DocumentAnswer {answer, key_points[], citations[{document_id, document_name, source_id, label, quote, verified}], dropped_citations, insufficient_information, missing[], unverified_numbers[], excerpts_sent, total_excerpts, masked_items, coverage_note, model}` |

### 13.3 Writing (ADMIN, STAFF)

`POST /ai/writing` (rate-limited): `{task email|report|notice|customer_message|summarize|translate|proofread|rewrite_professional, text 1–8000, instructions?, audience?, target_language vi|en|ko, tone formal|friendly|neutral}` → `{task, language, title, content, notes[], placeholders[], warnings[], unverified_numbers[], personal_items_hidden, model}`. Emails and phone numbers are pseudonymised before the provider call and restored in the draft. Nothing is sent to anyone. A malformed provider answer returns `502`.

### 13.4 Copilot orchestrator

| Endpoint | Roles | Contract |
|---|---|---|
| `GET /ai/copilot/tools` | all 4 | `{role, tools[{name, description, kind READ\|PREPARE\|WRITE, api, confirmation, result}]}`, filtered by role. See `docs/ai/AI_TOOL_REGISTRY.md` |
| `POST /ai/copilot/ask` | all 4, rate-limited | `{message 1–2000, conversation_id?, page?}` → `CopilotReply {conversation_id, mode reply\|clarify\|tools, answer, tool_results[{tool, kind, ok, title, summary, error, columns[], rows[][], notes[], link, draft}], rejected_calls[{tool, reason}], pending_actions[PendingAction], follow_up[], unverified_numbers[], refs{code: label}, model}`. Returns `409` while the same conversation is busy. Errors are made customer-safe for CUSTOMER and DRIVER |

### 13.5 Confirmed actions

| Endpoint | Roles | Contract |
|---|---|---|
| `GET /ai/copilot/actions` | all 4 | `{items: PendingAction[]}` of the caller (`{id, tool, title, impact[], fields[][], warnings[], expires_at, status}`) |
| `POST /ai/copilot/actions/{id}/confirm` | all 4 (role re-checked per tool) | Body exactly `{"confirm": true}`: only the JSON boolean `true` is accepted; `1`, `1.0`, `"true"`, `false` or a missing field return `422` (tightened in TASK 25). Re-validates permissions and data, then writes with audit `ai_action.*` → `ActionResultOut {id, tool, status DONE, already_executed, message, record[][], link}`. A repeat confirm returns `already_executed: true` and writes nothing. Errors: `404` not the owner; `409` running, cancelled or failed; `410` expired (10 min); `403` role no longer allowed |
| `POST /ai/copilot/actions/{id}/cancel` | all 4 | `{status: CANCELLED}` |

WRITE tools: `report_incident` (ADMIN, STAFF, DRIVER for own trips, behaves like `POST /trips/{id}/incidents`) and `create_maintenance` (ADMIN, STAFF, behaves like `POST /vehicles/{id}/maintenance`). No tool prices, assigns drivers, edits confirmed schedules, confirms payments, refunds or cancels bookings.

### 13.6 Conversations

| Endpoint | Contract |
|---|---|
| `GET /ai/copilot/conversations` | `{items[{id, title, turns, updated_at, expires_at}], ttl_seconds, max_turns}` |
| `GET /ai/copilot/conversations/{id}` | `+ items[{role, text, at, tools[]}], refs{}`; `404` for other users, other roles or expired conversations |
| `DELETE /ai/copilot/conversations/{id}` | `204` |

Kept in memory per `user.id:role`: 30 min TTL, 20 turns, 6 turns sent as context, at most 5 conversations per user. Text only.

### 13.7 Frontend

- Routes:
  - `/admin/copilot` (ADMIN, STAFF; menu "Trợ lý đa năng"; tabs Trò chuyện / Tài liệu / Soạn thảo);
  - `/driver/copilot` (header icon);
  - `/copilot` (CUSTOMER; top navigation and account menu "Trợ lý AI").
- Voice: `src/lib/voice/{stt,tts,use-speech}.ts`.
- `api-client` no longer forces `Content-Type: application/json` when the caller sets its own type (raw uploads).

## 14. TASK 26 addendum — production hardening (2026-12-23)

Additive changes. Existing clients keep working, except for the new `409` on `POST /ai/documents/ask`.

### 14.1 Documents: names, addresses and the review gate (ISSUE-03)

- Before anything is sent to the provider, these are replaced by placeholders: emails, phone numbers, ID-like digit runs, names (labelled, titled, Vietnamese family-name runs, table columns such as "Họ tên"/"Name") and addresses (labelled, street patterns, VN/UK/US/KR formats, table columns such as "Địa chỉ"/"Address"). Placeholders: `[email]`, `[số điện thoại]`, `[dãy số]`, `[họ tên]`, `[địa chỉ]`. This covers excerpts, the document name, sheet names and column labels. Citations keep their page/sheet/line labels. The stored original and the local search are not changed.
- The rules cannot recognise every name. Capitalised phrases left after masking, address-like lines and every image are reported. Unless the user confirms, nothing is sent:
  - `POST /ai/documents/ask` returns **`409`** with `detail = {code: "pii_review_required", message, phrases[≤20], more}`. Nothing is sent to the provider and the phrases are not logged.
  - To send anyway, repeat the request with `allow_unmasked_personal_data: true` (default `false`). This is a separate tick in the UI, apart from `consent`.
- New fields:
  - `DocumentInfo.personal_data_kinds {email, phone, id_number, name, address: count}`;
  - `DocumentAnswer.masked_by_kind {…}` and `DocumentAnswer.unmasked_phrases_confirmed`.

### 14.2 Images (ISSUE-10)

JPEG and PNG are rebuilt before they are stored or sent:
- **JPEG:** keeps only the decode segments (DQT, DHT, DRI, SOF, SOS + entropy data for every scan, a 14-byte Adobe APP14) and a bare JFIF header. It drops APP1–APP13 and APP15 (EXIF/GPS/camera/time/orientation, XMP, ICC, MPF), COM, thumbnails, segments between scans and bytes after EOI (for example a Samsung MotionPhoto video).
- **PNG:** keeps IHDR, PLTE, tRNS, IDAT and IEND only.

Nothing is written to disk.

### 14.3 Copilot: refusal kinds and business decisions (ISSUE-09)

- `CopilotReply.refusal?: {kind, code?, message}`. The backend writes it and the model never words it.

  | kind | When | AI calls |
  |---|---|---|
  | `not_approved` | the question depends on an open business decision: P-01 revenue/profit, P-02 pricing formula | none: the check runs before the provider is built and works with AI off |
  | `permission` | every tool the plan named is outside the caller's role | plan only; its own text is discarded |
  | `no_data` | every lookup succeeded and returned an empty table | plan only |

  A system error is still an HTTP error (`5xx`, provider-safe text for CUSTOMER/DRIVER), never a refusal.
- `GET /ai/copilot/business-decisions` (all 4 roles): `{items[{code, title, status, effect}]}` (P-01, P-02, D-08/Q6; status `PENDING_BUSINESS_APPROVAL`).

### 14.4 No internal ids in user-visible text (ISSUE-05)

- Conflict reasons name the other trip as "chuyến xe liên quan khởi hành dd/mm/yyyy HH:MM".
- Action results no longer include "Mã sự cố" / "Mã bảo dưỡng" (8-character id slices); they show "Trạng thái: Đã lưu vào hệ thống" instead.

### 14.5 One worker (ISSUE-04)

- Conversations, documents, previews and the AI limits are kept in process memory. Run the backend as **one** process.
- At startup the backend logs a warning when `--workers`/`-w`, `WEB_CONCURRENCY`, `UVICORN_WORKERS` or `GUNICORN_CMD_ARGS` ask for more than one worker.
- After a restart, old conversations and previews return `404`, and confirming them writes nothing. The UI then explains that the preview is gone and nothing was written.

### 14.6 Model configuration

- `AI_MODEL` is the only model setting. The default and `.env.example` value is `gemini-3.5-flash-lite`, the model validated in TASK 25.
- `temperature` is no longer sent.

---

## 15. Enterprise addendum — organizations (tenants) and branches (2026-12-24, decision Q-01)

### 15.1 Isolation rule (all endpoints)

- Every business row belongs to one organization. A signed-in request sees and writes only its account's organization; the organization is taken from the account on the server and is **never** read from the request body, query or headers.
- An id that belongs to another organization behaves exactly like an unknown id (`404`, or `422` where the endpoint validates references). Lists never include other organizations' rows.
- Public sign-up (`POST /api/v1/auth/register`) creates the account in the organization configured by `PUBLIC_ORGANIZATION_CODE` (default `default`). Login is by e-mail, which stays unique across organizations; phone numbers also stay unique across organizations.
- The database enforces the same rule with PostgreSQL Row-Level Security (migration `f2b3c4d5e6a7`). No endpoint, header or parameter changes. Registering with an e-mail or phone already used in any organization returns `409` with the usual message, and never names the other organization.
- An account whose organization is inactive gets `403 {"detail": "Organization is inactive"}` on login and on every authenticated request.
- `vehicles.license_plate` and `drivers.license_number` are unique **per organization** (`409` on a duplicate inside the same organization).
- Organizations are created on the server only: `python -m app.cli.create_organization --code <code> --name <name>`, then `python -m app.cli.create_user --organization <code> ...`. There is no API to create or delete an organization, and no new role.

### 15.2 Endpoints

View: **ADMIN**, **STAFF**. Change: **ADMIN**. Other roles `403`, no token `401`. Unknown fields → `422` (`organization_id`, `code` on update included).

| Method | Path | Purpose | Body / params | Response |
| --- | --- | --- | --- | --- |
| GET | `/api/v1/organizations/current` | The caller's organization | – | `OrganizationResponse` (`id`, `code`, `name`, `is_active`, `created_at`, `updated_at`) |
| PATCH | `/api/v1/organizations/current` | Rename (ADMIN) | `{ "name": str }` (1–255, trimmed) | `OrganizationResponse` |
| GET | `/api/v1/branches` | List | `skip`, `limit` (1–500), `search` (code/name), `is_active` | `BranchListResponse`, sorted by `code` |
| POST | `/api/v1/branches` | Create (ADMIN) | `code` (`^[A-Za-z0-9][A-Za-z0-9_-]{0,49}$`, stored upper-case), `name`, optional `address` (≤500), `phone` (≤50) | `BranchResponse`, `201`; same code in the organization → `409` |
| GET | `/api/v1/branches/{branch_id}` | Detail | UUID | `BranchResponse` |
| PATCH | `/api/v1/branches/{branch_id}` | Partial update (ADMIN) | any of `name`, `address`, `phone` (`null` clears), `is_active` | `BranchResponse` |

Branches are never deleted, only deactivated (D-12). Organization renames and branch writes are recorded in the audit log (`organization.update`, `branch.create`, `branch.update`).

## 16. Smart Mobility (2026-12-24, decisions SM-01..SM-07)

Design: `docs/enterprise/SMART_MOBILITY_ARCHITECTURE.md`. Charter endpoints (§1–§15) are unchanged.

### 16.1 Branch assignment (SM-A2)

- `PUT /api/v1/users/{id}/branch`, ADMIN only. Body `{"branch_id": "<uuid>" | null}`; unknown fields → `422`.
  - Only STAFF accounts are assigned (`422` otherwise).
  - The branch must belong to the caller's company (`404`) and be active (`409`). `null` clears it.
  - Audited as `user.branch_assign`.
- `branch_id` is added to `UserAdminResponse` and to `GET /auth/me`.
- Changing a STAFF account to another role clears its branch.
- Scope: ADMIN sees every branch of the company. STAFF sees only its branch on branch-scoped data (Shared Ride tables). A STAFF account without a branch gets `403 {"detail": "No branch is assigned to this account"}` there. A row of another branch behaves like an unknown row (`404`).


### 16.2 Shared Ride core (Phase B)

Prefix `/api/v1/mobility`. Branch scope as in §16.1 on every operations endpoint; company isolation by tenancy and RLS. Request bodies refuse unknown fields (`422`). Every write is audited.

**Stops** — ADMIN, STAFF.
- `GET /stops?status&branch_id&search&skip&limit` → `{items, total, skip, limit}`.
- `POST /stops` `{code, name, address, lat?, lng?, branch_id?}` → `201`.
  - The new stop is `PENDING_APPROVAL`. STAFF creates only in its branch (`403` for another branch). ADMIN must name `branch_id` (`422`).
  - Code is upper-cased and unique per company (`409`). `lat`/`lng` are given together (`409`) and must be in range (`422`).
- `GET /stops/{id}`, `PATCH /stops/{id}`.
  - STAFF may edit only while the stop is pending (`409`); ADMIN may edit any stop.
- `PATCH /stops/{id}/status` `{status: APPROVED|INACTIVE}`, ADMIN only.
  - `INACTIVE` → `409` while a scheduled, open or running trip uses the stop.

**Routes** — ADMIN, STAFF.
- `GET /routes?is_active&search`, `POST /routes` `{code, name, branch_id?, stops:[{stop_id, minutes_from_start, allow_pickup?, allow_dropoff?}]}`.
- `GET /routes/{id}`, `PATCH /routes/{id}`, `PUT /routes/{id}/stops` `{stops}`.
- Stop list rules:
  - ≥ 2 stops, no repeats (`422`);
  - minutes start at 0 and strictly increase (`422`);
  - the first stop allows pickup and the last allows drop-off;
  - every stop is `APPROVED` (`409`) and in the route's branch (`422`).
- Replacing the stop list → `409` once the route has trips.

**Fares** — per stop pair, entered by ADMIN (decision SM-Q1: no formula).
- `GET /routes/{id}/fares` (ADMIN, STAFF).
- `PUT /routes/{id}/fares` `{fares:[{from_stop_id, to_stop_id, amount_per_seat, is_active?}]}`, ADMIN only.
  - Upsert. `from` must come before `to` on the route; amount > 0 (`422`).

**Trips** — ADMIN, STAFF.
- `GET /trips?status&route_id&date_from&date_to`.
- `POST /trips` `{route_id, vehicle_id, driver_id, departure_time (with time zone), seat_capacity?}` → `201` `SCHEDULED`.
  - Stop times are copied from the route; arrival is the last stop's time.
  - `seat_capacity` defaults to the vehicle's seats and may not exceed them (`422`).
  - The vehicle must be active and the driver `ACTIVE` (`409`).
  - Departure must be in the future (`422`).
  - Vehicle or driver overlapping a Charter trip or another Shared Ride trip → `409`. Charter checks Shared Ride trips too.
- `GET /trips/{id}`, `PATCH /trips/{id}` (only `SCHEDULED`/`OPEN`).
  - Changing the departure → `409` while active bookings exist.
  - `seat_capacity` may not drop below a seat already sold (`409`).
- `POST /trips/{id}/open` (`SCHEDULED` → `OPEN`).
- `POST /trips/{id}/cancel` `{reason ≥ 5}` → `409` while active bookings exist.
- `GET /trips/{id}/bookings`.
- `RideTripResponse` includes `stops[]`, `vehicle_plate` (operations only) and `booked_seats_max` (highest load on any segment).

**Bookings** — CUSTOMER (own profile), ADMIN, STAFF (`customer_id` required, `422`; customer in scope, `404`).
- `POST /bookings` `{ride_trip_id, pickup_stop_id, dropoff_stop_id, seats 1–20, customer_id?}` → `201` `BOOKED`.
  - The trip must be `OPEN`, or `IN_PROGRESS` with the pickup not yet passed (`409`).
  - Pickup comes before drop-off on the trip (`422`), and both stops are approved.
  - Fare missing → `409 "FARE_NOT_CONFIGURED…"`.
  - Not enough free seats on every segment between pickup and drop-off → `409 "Not enough seats on this part of the trip: N left"`.
  - Seats are assigned by the system: the lowest free numbers.
  - The fare is copied onto the booking: `total_amount = fare_per_seat × seats`.
  - No payment is taken (SM-Q3 open).
- Inventory guarantee:
  - one row per (trip, seat, segment), primary key in the database, so a seat is never sold twice on a segment;
  - bookings on one trip are serialised by a row lock on the trip;
  - tested with 8 parallel requests on 3 seats: 3 succeed and 5 get `409`.
- `GET /bookings?trip_id&status` (CUSTOMER sees only its own), `GET /bookings/{id}`.
- `POST /bookings/{id}/cancel` `{reason?}`, only while `BOOKED`; seats are released.
  - Staff path: `reason` ≥ 5 is required.
  - Customer path: `403` unless the company has set `ride_customer_cancel_cutoff_minutes` (off by default, SM-Q2); `409` inside the cutoff.
  - No automatic refund.

**Driver** — DRIVER, only trips assigned to them (`404` otherwise).
- `GET /driver/trips?include_finished`.
- `GET /driver/trips/{id}` → `{trip, manifest[]}`. The manifest holds the customer name, seats, stops and status — no phone or e-mail.
- `POST /driver/trips/{id}/start` (`SCHEDULED`/`OPEN` → `IN_PROGRESS`).
- `POST /driver/trips/{id}/complete` → `409` while passengers are booked or on board.
- `POST /driver/bookings/{id}/board|alight|no-show`, only while the trip is `IN_PROGRESS`.
  - `BOOKED` → `BOARDED` → `COMPLETED`; `BOOKED` → `NO_SHOW` releases the seats.

**Company setting.**
- `GET /settings` (ADMIN, STAFF).
- `PUT /settings` `{ride_customer_cancel_cutoff_minutes: 0..43200 | null}`, ADMIN only. Audited as `organization.mobility_settings`.

**Public (no account, the public company)** — an allow-list of fields only.
- `GET /public/stops?search` → `{id, code, name, address, lat, lng}` of approved stops.
- `GET /public/trips?from_stop_id&to_stop_id&on=YYYY-MM-DD` (day in Asia/Ho_Chi_Minh).

**Guest booking (no account, 2026-12-28, migration `c4e6a8b0d2f4`)**

- `POST /public/bookings`: `ride_trip_id`, `pickup_stop_id`, `dropoff_stop_id`, `seats`, `full_name`, `phone`, optional `email` and `note`, and `idempotency_key` (UUID made once per form). `201` with the ticket.
  - Same trip, stop, fare and seat checks as every booking, under the same trip lock. Status `BOOKED`; no payment is created.
  - The same key and same data return the first booking; the same key with other data: `409 GUEST_REQUEST_REUSED`.
  - `403 GUEST_BOOKING_OFF`, `422 GUEST_TOO_MANY_SEATS`, `429 GUEST_BOOKING_RATE_LIMITED` (with `Retry-After`).
- `POST /public/bookings/lookup`: `booking_code` and `phone`, both required (POST keeps the phone out of URLs and logs). Any mismatch: the same `404 GUEST_BOOKING_NOT_FOUND`. Too many failures: `429 GUEST_LOOKUP_RATE_LIMITED`.
- The ticket has code, status, route, operator name, times, stops, seats and amounts. It has no name, phone, e-mail, note, cancel reason or internal id.
- Each guest booking creates its own customer row with no user. It is never matched to an existing customer or account by phone.
- ADMIN/STAFF get `guest` (`booking_code`, `full_name`, `phone`, `email`, `note`) on bookings in their scope; it is `null` for account bookings. DRIVER sees the passenger name only (P-08).
- A guest cannot cancel online; staff cancel as usual.
- Settings: `GUEST_BOOKING_ENABLED` (true), `GUEST_BOOKING_MAX_SEATS` (5), `GUEST_BOOKING_MAX_PER_IP` (10), `GUEST_BOOKING_MAX_PER_PHONE` (5), `GUEST_BOOKING_WINDOW_SECONDS` (3600), `GUEST_LOOKUP_MAX_FAILURES` (5, per IP and code), `GUEST_LOOKUP_MAX_FAILURES_PER_IP` (20), `GUEST_LOOKUP_WINDOW_SECONDS` (900). Counters live in the memory of one backend process.
  - Returns `{ride_trip_id, route_code, route_name, status, vehicle_type, seat_capacity, pickup_stop_id, dropoff_stop_id, pickup_time, dropoff_time, available_seats, fare_per_seat|null}`.
  - No plate, driver or customer data.

### 16.3 Live Trip (Phase C, SM-06)

Positions come only from the assigned driver's device. Nothing is simulated.

**Sending a position** — `POST /driver/trips/{id}/locations` (DRIVER, own trip, `404` otherwise).
- Body: `{lat, lng, accuracy_m?, recorded_at (with time zone)}` → `201 {recorded_at, received_at}`.
- Accepted only while the trip is `IN_PROGRESS` (`409`).
- `422` when:
  - coordinates are out of range;
  - `recorded_at` is more than `LOCATION_FUTURE_TOLERANCE_SECONDS` (30 s) ahead of the server;
  - `recorded_at` is before the trip started;
  - the body has unknown fields.
- Append-only: the runtime role has `SELECT, INSERT` only on `ride_trip_locations`. Positions are not audited one by one; the row is the record.

**Stop progress** — `POST /driver/trips/{id}/stops/{stop_order}/arrive|depart` → `RideTripResponse`.
- Only while the trip is `IN_PROGRESS`, and in route order: arrive at a stop only after leaving the previous one, and leave a stop only after arriving (`409`).
- An unknown `stop_order` → `422`.
- Audited as `ride_trip.stop_arrive` / `ride_trip.stop_depart`.
- Once a stop is left, no new booking can be picked up there.

**Live view** — `LiveTripResponse`.
- Who can read it:
  - `GET /bookings/{id}/live`: the customer who owns an active (`BOOKED`/`BOARDED`) booking, or ADMIN/STAFF within branch scope;
  - `GET /trips/{id}/live`: ADMIN/STAFF within branch scope.
  - `409` unless the trip is `IN_PROGRESS`, or when the booking is no longer active.
- Fields:
  - `freshness`: `NO_SIGNAL` (no position received yet), `STALE` (last position older than `LOCATION_STALE_SECONDS`, 120 s, a technical setting), or `LIVE`;
  - `location {lat, lng, accuracy_m, recorded_at}` (the last real position), with `location_age_seconds`;
  - `estimate_basis` and `delay_minutes`;
  - `stops[] {stop_order, stop_name, planned_time, arrived_at, departed_at, eta}`;
  - customer view only: `pickup_order` and `dropoff_order`.
- No driver identity, no `reported_by`, no plate in the customer view.
- ETA: no map service is approved (Q-05).
  - Before the first departure: `eta` = planned time, `estimate_basis = "schedule"`.
  - After that: planned time + the delay observed at the last stop left, `estimate_basis = "schedule_with_observed_delay"`.
  - `eta` is null for stops already reached.

### 16.4 Vehicle documents (SM-D1)

Prefix `/api/v1/vehicle-documents`. ADMIN and STAFF only; DRIVER, CUSTOMER and visitors get `403`/`401`. Company isolation through tenancy and RLS. No file is uploaded: file storage is not approved (Q-04).

**Endpoints.**
- `GET ?vehicle_id&doc_type&status&alerts_only` → a list, most urgent expiry first.
- `POST` `{vehicle_id, doc_type, title?, document_number?, issuer?, issued_on?, expires_on?, note?}` → `201`.
  - `doc_type` is one of `REGISTRATION`, `INSURANCE`, `INSPECTION`, `BADGE`, `TRANSPORT_LICENSE`, `OTHER`.
  - `OTHER` requires a `title`.
  - `expires_on` may not be before `issued_on` (`422`).
  - Unknown vehicle → `404`.
  - One current document per vehicle and type, except `OTHER`: a second one → `409`. A renewal is a `PATCH`.
- `GET /{id}`; `PATCH /{id}` (same fields, except `vehicle_id` and `doc_type`).
  - Changing `document_number`, `issuer`, `issued_on` or `expires_on` of a verified document clears the verification (`verification_cleared` in the audit entry).
- `POST /{id}/verify`, ADMIN only (assumption SM-Q9). Records `verified_by` and `verified_at`; `409` if already verified.
- `GET /{id}/history` → audit entries `{occurred_at, action, actor_name, actor_role, changes{before, after}}`, newest first.

**Computed fields** (Asia/Ho_Chi_Minh calendar date).
- `days_left`.
- `status`: `PENDING_VERIFICATION` (not verified), then `EXPIRED` (days_left < 0), `EXPIRING` (≤ 30) or `VALID`.
- `alert`: `OVERDUE` (< 0), `D1` (≤ 1), `D7` (≤ 7), `D15` (≤ 15), `D30` (≤ 30), or null.
  - The alert is shown whatever the verification state.
  - Alerts are in the application only: no SMS or e-mail.

### 16.5 Driver and vehicle public profiles (SM-D2, decision SM-04)

Prefix `/api/v1/profiles`. Each profile has a working copy (`content`) and the last approved snapshot (`published`). The public will only ever read `published` (Phase E).

**Workflow:** `DRAFT` → `PENDING_REVIEW` → `APPROVED` / `REJECTED`.
- Saving changed content:
  - `DRAFT`/`REJECTED` → `DRAFT`;
  - `PENDING_REVIEW` stays under review;
  - an `APPROVED` profile goes back to `PENDING_REVIEW`. Every public field counts as important, and the approved snapshot stays public meanwhile.
- Saving unchanged content changes nothing.
- Submit needs a `headline` (vehicle) or `display_name` (driver): `422` otherwise.
- Approve copies the content into `published`.
- Reject `{reason ≥ 5}` keeps the earlier `published`.
- Every step is audited (`vehicle_profile.*`, `driver_profile.*`).

**Endpoints.**
- ADMIN/STAFF:
  - `GET /vehicles|drivers?status`;
  - `GET /vehicles|drivers/{subject_id}` (`404` "Profile not created yet");
  - `PUT /vehicles/{vehicle_id}` `{headline?, description?, amenities[]}`;
  - `PUT /drivers/{driver_id}` `{display_name?, bio?, years_experience 0–60?, languages[]}`;
  - `POST /vehicles|drivers/{id}/submit`.
- ADMIN only: `POST /vehicles|drivers/{id}/approve`, `POST /vehicles|drivers/{id}/reject`.
- DRIVER, own profile only: `GET|PUT /me/driver`, `POST /me/driver/submit`.

**Validation.**
- Public text must not contain an e-mail address or a phone-like run of 9 or more digits (`422`).
- Lists: amenities ≤ 20 × 60 characters, languages ≤ 10 × 40. Duplicates are dropped and empty items removed.
- Unknown fields → `422`. This also refuses a plate or a photo URL: file storage is not approved (Q-04, SM-D3).

**Response:** `{id, kind, subject_id, subject_label, content, status, published, published_at, submitted_at, reviewed_at, review_note, has_unpublished_changes, updated_at}`. `subject_label` (plate or account name) is for staff and the owner only.

### 16.6 Trip reviews (SM-E2, decision SM-05)

Prefix `/api/v1/reviews`. Migration `f5a7b9c1d3e5`, table `reviews` (RLS FORCE, composite tenant FKs).

**Rules.**
- Only the customer who owns a completed trip can review it:
  - Shared Ride: a `ride_booking` with status `COMPLETED`;
  - Charter: a booking of the customer whose `trip.status` is `COMPLETED`.
- The vehicle and the driver are taken from the trip, never from the request. They are reviewed separately, once each per booking or trip: a duplicate returns `409`.
- Anything else returns `404` (not yours, other company) or `422` (not completed).
- A review is never edited or deleted. ADMIN can hide it with a reason (audited `review.hide`) or restore it (`review.unhide`). Hidden reviews do not count in public ratings.

**Endpoints.**
- CUSTOMER:
  - `GET /eligible` → `[{source: ride|charter, source_id, title, completed_at, vehicle_reviewed, driver_reviewed}]`;
  - `GET /mine`;
  - `POST ""` `{source, source_id, subject: VEHICLE|DRIVER, rating 1–5, comment? ≤ 1000}` → `201`.
- ADMIN/STAFF: `GET ?status=VISIBLE|HIDDEN`.
- ADMIN only: `POST /{id}/hide` `{reason ≥ 5}`, `POST /{id}/unhide`.

**Validation.** The comment may not contain an e-mail address or a phone number (same check as §16.5). Unknown fields → `422`.

**Response:** `{id, subject_type, subject_label, source, source_id, rating, comment, status, hidden_reason, created_at}`.

### 16.7 Public showcase (SM-E1)

Prefix `/api/v1/showcase`. No account needed; it serves the public company only (`get_public_db`, RLS applies).

**What is shown.**
- Only profiles with an ADMIN-approved snapshot (`published`): active vehicles and `ACTIVE` drivers. An edit under review never changes the public version.
- Ids are profile ids, never vehicle, driver or user ids.
- Allowlist only:
  - no plate (D-13), phone, e-mail, licence number, documents or customer identity;
  - no photos until storage is approved (SM-D3).
- Ratings are the average and count of `VISIBLE` reviews. A public review is `{rating, comment, created_at}`, with no name.

**Endpoints.**
- `GET /vehicles?seats_min&vehicle_type&q` → `[{id, headline, description, amenities, vehicle_type, seat_capacity, brand, model, manufacture_year, rating_avg, rating_count, published_at}]`;
- `GET /vehicles/{profile_id}` → the same fields plus `reviews[]`;
- `GET /drivers` → `[{id, display_name, bio, years_experience, languages, rating_avg, rating_count, published_at}]`;
- `GET /drivers/{profile_id}` → the same fields plus `reviews[]`.
- Unknown or unpublished → `404`.

### 16.8 Blog (SM-F1, BR-25)

Prefix `/api/v1/blog`. Migration `a7b9c1d3e5f7`: `blog_categories`, `blog_posts`, `blog_bookmarks` (RLS FORCE, composite tenant FKs).

**Workflow.** `DRAFT` → `PENDING_REVIEW` → `PUBLISHED` or `REJECTED`. Only the published snapshot is public.
- Authors (ADMIN, STAFF, DRIVER) create posts. Only the author edits or submits a post: anyone else gets `404`.
- Submit needs a non-empty `body` (`422`).
- SM-K: submit and approve refuse a post whose title, excerpt or body still contains an editorial note `[[BIÊN TẬP: ...]]` (`422`). The BusMaster Journal seed creates its drafts with such notes, so they cannot be published unedited.
- Editing a `PUBLISHED` post sends it back to `PENDING_REVIEW`; the published snapshot stays public until the new version is approved. Editing a `REJECTED` post makes it `DRAFT`.
- ADMIN/STAFF approve (content → published snapshot) or reject `{reason ≥ 5}` (an earlier snapshot stays public).
- ADMIN only: take a published post down `{reason}`. The post becomes `REJECTED` and the snapshot is removed.
- Every step is audited (`blog_post.*`, `blog_category.*`).
- The blog is company-wide, not branch-scoped (SM-Q11).

**Endpoints.**
- Public (no account, public company only):
  - `GET /public/categories` (active only);
  - `GET /public/posts?category_id&q` → `[{id, title, excerpt, category, published_at}]`;
  - `GET /public/posts/{id}` → the same fields plus `body`.
  - No author identity.
- Any signed-in user: `GET /bookmarks`, `PUT /bookmarks/{post_id}` (published posts only, idempotent, `204`), `DELETE /bookmarks/{post_id}` (`204`).
- Authors:
  - `GET /categories`;
  - `GET /posts/mine`;
  - `POST /posts` and `PUT /posts/{id}` `{title 3–160, excerpt? ≤ 300, body? ≤ 20000, category_id?}`;
  - `GET /posts/{id}` (a DRIVER only their own);
  - `POST /posts/{id}/submit`.
- ADMIN/STAFF:
  - `GET /posts?status`;
  - `POST /posts/{id}/approve`, `POST /posts/{id}/reject`;
  - `POST /categories` and `PUT /categories/{id}` `{name 2–80, is_active}`. Names are unique per company, case-insensitive (`409`). An inactive category cannot be used (`422`).
- ADMIN: `POST /posts/{id}/take-down`.

**Content.** Plain text: the client renders no HTML. Unknown fields such as an image URL → `422`, because storage is not approved (Q-04).

**Response (author and staff view):** `{id, author_id, author_name, content, status, published, published_at, submitted_at, reviewed_at, review_note, has_unpublished_changes, updated_at}`.

## 17. ERP — Vehicle running costs (ERP-1, decision Q-03, 2026-12-24)

Prefix `/api/v1/vehicle-costs`. Migration `b9c1d3e5f7a9`, table `vehicle_costs` (RLS FORCE, composite tenant FKs).

**Rules.**
- Q-03: costs are recorded data only. There is no ledger, no tax treatment and no payroll. Amounts are VND as entered.
- Categories: `FUEL`, `TOLL`, `OTHER`.
- `liters` is allowed only for `FUEL`. `amount` > 0. `incurred_on` cannot be after today (Asia/Ho_Chi_Minh).
- Optional link to **one** trip, either `charter_trip_id` or `ride_trip_id`. The trip must have been run by the same vehicle (`422`); an unknown trip returns `404`.
- A row is never edited or deleted. ADMIN voids it with a reason (audited `vehicle_cost.void`). Voided rows leave every total and are listed only with `include_voided=true`.
- Costs are company-wide: Charter vehicles have no branch yet (SM-H1).
- Receipts (files) are not accepted until storage is approved (Q-04); unknown fields → `422`.

**Endpoints.**
- ADMIN/STAFF:
  - `GET ?vehicle_id&category&date_from&date_to&include_voided&skip&limit` → `{items, total, skip, limit}`;
  - `POST ""` `{vehicle_id, category, amount, incurred_on, liters?, odometer?, charter_trip_id?, ride_trip_id?, note? ≤ 500}` → `201`;
  - `GET /summary?date_from&date_to&vehicle_id?` → per vehicle `{vehicle_id, vehicle_plate, fuel, toll, other, maintenance, total, fuel_liters}`. `maintenance` sums `maintenance.cost` whose `start_date` is in the range. `date_from` after `date_to` → `422`.
- ADMIN only: `POST /{id}/void` `{reason ≥ 5}`. Voiding a voided row → `409`.

**Response:** `{id, vehicle_id, vehicle_plate, category, amount, incurred_on, liters, odometer, charter_trip_id, ride_trip_id, note, status: RECORDED|VOIDED, void_reason, recorded_by_name, created_at}`.

## 18. SM-K — Seed data, import and demo organizations (2026-12-24)

No new endpoint. Details: `docs/enterprise/SM_K_SEED_DATA_CONTENT_PLAN.md`.

- **Demo organizations.** `organizations.is_demo` (migration `c1d3e5f7a9b2`) is set only by the owner tool `create_organization --demo`. In a demo organization:
  - `POST /api/v1/mobility/bookings` (customer or staff) → `409 "Demo data cannot be booked"` (`code` `DEMO_NOT_BOOKABLE`);
  - `POST /api/v1/bookings` (charter request) → `409 "Demo data cannot be booked"` (`code` `DEMO_NOT_BOOKABLE`).
  The check runs after authentication and branch checks, before the trip status check.
- **Production deployment (SM-K-Q3, 2026-12-25).** `DEPLOYMENT_ENVIRONMENT` (`local` | `staging` | `production`; unset = production when `APP_ENV=production`). On `production`, a demo organization's sign-in and every authenticated request → `403 "Demo organizations are not available on this deployment"`; public endpoints → the same `403` if the public organization is a demo one. On `staging`, demo organizations work (bookings still `409`).
- **Demo flag for the client.** `GET /auth/me` and the login response `user` carry `organization_is_demo` (bool). `GET /api/v1/site` (public, no auth) → `{is_demo}` for the public organization. The client shows a DEMO banner.
- **Stop approval basis (SM-K-Q1).** `PATCH /api/v1/mobility/stops/{id}/status` `{status: "APPROVED", approval_authority ≤ 255, approval_reference ≤ 255, approval_document_date?, approval_note? ≤ 1000}`: authority and reference are required (`422 STOP_APPROVAL_BASIS_REQUIRED`); the document date cannot be in the future (`422 STOP_APPROVAL_DATE_FUTURE`). `{status: "INACTIVE"}` needs no basis. `StopResponse` gains the four fields (null for stops approved earlier).
- **409/422 envelope.** Every 409 and 422 response keeps `detail` unchanged (text, list or object) and adds `code` (stable, upper snake case) and `message` (Vietnamese). Request-validation items keep `loc`, `msg`, `type` and gain `msg_vi`; `code` is `VALIDATION_ERROR`. A detail without a translation gets `code` `CONFLICT` / `UNPROCESSABLE` and a generic message. Clients show `message`; tests and scripts may keep reading `detail`.
- **401/403/404/429 envelope (full product integration, 2026-12-25).** The same three fields are added to 401, 403, 404 and 429: `code` such as `UNAUTHENTICATED`, `INVALID_CREDENTIALS`, `FORBIDDEN`, `OTHER_BRANCH`, `NO_ACCESS`, `<THING>_NOT_FOUND` (`VEHICLE_NOT_FOUND`, `STOP_NOT_FOUND`, …), `LOGIN_RATE_LIMITED`; untranslated texts get `UNAUTHENTICATED` / `FORBIDDEN` / `NOT_FOUND` / `TOO_MANY_REQUESTS` and a generic Vietnamese sentence; a detail already in Vietnamese is kept as `message`. A 404 message never says whether the record exists in another company or branch. Headers (`WWW-Authenticate`, `Retry-After`) are unchanged. Other statuses (400, 413, 5xx) stay `{"detail": ...}`.
- **Unreadable text (2026-12-28).** Half of a surrogate pair, NaN, Infinity, a body that is not text or is nested too deeply: `422 VALIDATION_ERROR`; what cannot be written back in `input` is replaced (`U+FFFD`, `"nan"`) or, for deep nesting, left out. Text the database refuses (a NUL character): `422 INVALID_TEXT`, `detail` is a fixed sentence. Invalid UTF-8 inside a JSON body stays `400`.
- **UI label.** The blog is shown as "BusMaster Journal". Routes and endpoints are unchanged (`/blog`, `/api/v1/blog`).
- **CLIs** (server side, not HTTP): `app.cli.seed_journal`, `app.cli.import_data`. They call the same services as the endpoints, so the endpoint rules and audit apply.

## 19. Social Mobility (2026-12-25)

Base path `/api/v1/social`. Migration `b2d4f6a8c0e2`. Full endpoint table and events: `docs/enterprise/SOCIAL_MOBILITY_SPEC.md` §5–§6.

- **A post is a Shared Ride trip.** There is no create-post endpoint. `/public/*` needs no account and reads the public company; every other endpoint needs an account and reads that account's company. No endpoint accepts a company or user id.
- **Input limits**: `skip` ≤ 1,000,000 everywhere in this section; text with a NUL character is refused (`422 VALIDATION_ERROR`).
- **`GET /public/feed`, `GET /feed`** `?status(repeatable)&route_id&vehicle_type&skip&limit ≤ 50` → `{items: TripPost[], total, skip, limit}`. `CANCELLED` trips are not in the feed; `GET /trips/{id}` still returns them for shared links.
- **`TripPost`** has no coordinates, plate, phone, e-mail or user id. `gps_status` is `LIVE | STALE | NO_SIGNAL` and only set while `IN_PROGRESS`. `seats_available` is the lowest number of free seats over all segments. `booking_hint` `{from_stop_id, to_stop_id, day}` is null when the trip cannot be booked. `driver` and `vehicle.profile_id` appear only for approved profiles. `viewer` `{liked, saved, my_booking_id}` is null for visitors.
- **Likes, saves, follow**: `PUT` / `DELETE`, idempotent → `{active, count}`.
- **Comments**: `POST /trips/{id}/comments` `{body 1..1000, parent_id?}`; one reply level. Errors: `422 COMMENT_EMPTY | COMMENT_TOO_LONG | REPLY_DEPTH`, `409 DUPLICATE_COMMENT | COMMENT_NOT_VISIBLE`, `429 COMMENT_RATE_LIMITED` with `Retry-After`. Another author's comment → `404`. Delete is soft. `author` is `{label, kind}`, never a name of a customer.
- **Report limit (SOC-A5, 2026-12-28)**: `POST /comments/{id}/report` accepts 10 reports per 10 minutes and account, every role, counted apart from comments. Then `429 COMMENT_REPORT_RATE_LIMITED` with `Retry-After` (seconds); nothing is stored. Refused reports (`404`, `409 DUPLICATE_REPORT`, `422`) do not count.
- **Moderation**: `GET /moderation/reports?status` ADMIN, STAFF (own branch). Hide `{reason ≥ 3}`, unhide, dismiss: ADMIN only, audited.
- **Notifications**: own rows only; `GET /notifications?unread_only&skip&limit`, `/notifications/unread-count` → `{unread}`, `POST /notifications/{id}/read`, `POST /notifications/read-all` → `{updated}`. Written in the transaction of the event that causes them. In-app only.
- **Demo network (staging/local only).** With `DEMO_NETWORK_ORGANIZATION_CODES` set and the session's own company a demo company in that list, the read endpoints above, `/showcase/*` and `/blog/public/*` cover every listed demo company (details: `docs/enterprise/SOCIAL_DEMO.md`). Otherwise their results are unchanged. Writes always stay in the account's own company. Additive fields:
  - `TripPost.operator` `{name, slug, is_demo}` (`slug` null for a real company); `TripPost.interactive` is false for a signed-in user on another company's trip (`viewer` is then null). `gps_status` and `last_position_at` are always null for a demo company.
  - Comment `author.avatar` (seeded demo accounts, else null); seeded customers show their invented name. Public blog posts have `operator` (`null` outside the network).
  - `GET /public/feed`, `GET /feed` accept `operator=<slug>`, a filter inside the server's list only; `filters` adds `operators [{slug, name}]`.
- **`GET /public/operators`, `/operators`** → `OperatorProfile[]` (one item on a real site). **`GET /public/operators/{slug}`, `/operators/{slug}`** → `OperatorProfile` + `vehicles`, `drivers`; `404` outside the demo network. **`GET /public/members`** → fictional demo members; `[]` on a real site.
- **Additions (2026-12-26).** `GET /public/feed` and `/feed` accept `driver_id` (id of a published driver profile). Running trips are listed most recent departure first. `/showcase/*` items carry `is_demo`; drivers also `avatar` (null outside demo companies).
- **`503 DATABASE_NOT_MIGRATED`** (any endpoint): the code needs a table or column the database does not have yet. The body keeps the usual `detail`, `code`, `message`; the traceback stays in the server log. On production the backend refuses to start in that state.
