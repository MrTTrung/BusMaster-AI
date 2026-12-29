# AI Smart Bus — Business Decision Matrix

**Date:** 2026-11-29  
**Scope:** documentation and contract analysis only  
**Authority:** project owner business-decision response dated 2026-11-29  
**Baseline evidence:** `docs/BUSINESS_ANALYSIS.md`, `docs/REQUIREMENTS.md`, `docs/API_SPEC.md`, `docs/DATABASE.md`, `docs/API_INTEGRATION_CONTRACT.md`, current backend source, current Alembic chain, and the 2026-11-29 read-only audit.

> **This document does not authorize source-code changes, database changes, migrations, environment changes, dependency changes, or TASK 14.**  
> PROPOSED items remain unimplemented. OPEN items require a business decision. APPROVED principles still require an explicit implementation authorization before TASK 14.

---

## 0. Status taxonomy

| Label | Meaning |
| --- | --- |
| `APPROVED` | Project owner has approved the decision/constraint. Implementation still needs explicit TASK 14 authorization. |
| `PROPOSED – PENDING APPROVAL` | Direction was supplied but must not be implemented until explicitly approved. |
| `OPEN – BUSINESS DECISION REQUIRED` | No decision may be inferred; owner input is required. |
| `EXISTING IMPLEMENTATION – VERIFIED` | Read-only verified fact about the current code/schema/docs; not a business decision. |
| `PENDING BUSINESS APPROVAL` | Added after the full UI redesign (§13). Nothing may be built or shown for the topic until the owner approves a rule. |

A single topic can have an approved principle and open details. In that case both statuses are shown explicitly.

---

## 1. Updated decision matrix

| ID | Topic | Status | Recorded decision / constraint | Existing implementation — verified | Integration / approval gate |
| --- | --- | --- | --- | --- | --- |
| D-01 | CORS | `APPROVED` | Use both backend CORS environment allowlist and frontend development proxy. Backend must explicitly allow configured frontend origins. JWT Bearer via `Authorization`. `allow_credentials=false` unless cookie auth is explicitly introduced later. No wildcard origins in production. | `backend/app/main.py:18-24` uses `allow_origins=settings.BACKEND_CORS_ORIGINS`, `allow_credentials=True`, `allow_methods=["*"]`, `allow_headers=["*"]`. `backend/app/core/config.py:21` defaults to `http://localhost:5173` and `http://127.0.0.1:5173`. `frontend/vite.config.ts:13-16` uses port `3000` and no proxy. Read-only inspection of `backend/.env:15` confirms the effective origins include `http://localhost:5173`, `http://localhost:3000`, and `http://127.0.0.1:5173`; no secret values are recorded in this document. | Approval needed before changing CORS config/proxy. Exact non-production and production origin values must be supplied. `allow_credentials` must be set to `false` before TASK 14 auth integration. |
| D-02 | Production `SECRET_KEY` | `APPROVED` | Must come from environment-provided configuration. No hardcoded production secret, no insecure fallback in production. Startup must fail clearly if missing or invalid. Never expose secrets in logs, API responses, docs, or Git. | `backend/app/core/config.py:10` is `SECRET_KEY: str = "change-me-in-production"`; the only validator is for `DATABASE_URL` (`config.py:23-32`). `backend/app/main.py:42-48` only runs `SELECT 1` and swallows exceptions; no secret validation exists. No production secret value is recorded in docs. | Define what counts as “invalid” if more than missing/empty must be checked. Explicit authorization required before config/startup changes. |
| D-03 | Guest booking | `APPROVED` for Shared Ride 2026-12-28 (see §16); Charter still `PROPOSED – PENDING APPROVAL` | Guest booking without account registration is desired, but must not be activated or implemented until identity verification and abuse-prevention requirements are finalized. Nullable `customers.user_id` does not authorize anonymous booking. | No guest booking endpoint. `POST /api/v1/bookings` requires a bearer token and accepts `customer_id`; roles are ADMIN/STAFF/CUSTOMER. `customers.user_id` is nullable (`backend/app/models/customer.py:16-18`) but has no anonymous booking behavior; customer update pops `user_id=None`, so unlinking is not performed (`services/customer.py:71-73`). `BookingCreate` has no guest identity fields. | Requires approval of identity verification, abuse prevention, endpoint contract, and customer-link semantics. |
| D-04 | Guest booking lookup | `APPROVED` for Shared Ride 2026-12-28 (see §16) | Proposed lookup is booking code + customer phone number, returning minimum information only; never expose internal IDs, driver private phone, payment credentials, or other customers’ data. Add rate limiting and prevent enumeration. Keep open until flow and security requirements are approved. | No public lookup endpoint exists. `docs/API_SPEC.md:25` and `:124` mark phone + booking code as a recommendation. No booking code field exists in the current model/schema. | Requires approval of lookup fields, rate-limit policy, response DTO, error semantics, and enumeration protections. |
| D-05 | Booking code | `APPROVED` for guest Shared Ride bookings 2026-12-28 (see §16) | Backend generates a unique, non-guessable code after successful booking creation; shown in confirmation. Do not use sequential IDs as public codes. Exact format/display rules remain open. | No booking code column or generated value exists. Public identifier is currently the UUID `id` internally; API does not expose a human booking code. | Requires format, length/entropy, uniqueness policy, regeneration rules, and display rules before implementation. |
| D-06 | Pricing formula | `OPEN – BUSINESS DECISION REQUIRED` | Do not assume distance-based, duration-based, fixed-route, or combined pricing. Do not invent base fare, per-km/hour rate, surcharge, taxes, discounts, rounding, currency conversion, or rule priority. Keep price rule contract and `rule_payload` opaque. | `backend/app/models/price_rule.py:12-18,41-45` stores `rule_payload` as opaque JSONB and never interprets it. Current endpoints are under `/api/v1/price-rules` (view ADMIN/STAFF, write ADMIN); no `/api/pricing/estimate` endpoint exists. `quoted_price`/`confirmed_price` are caller-supplied decimals on bookings, restricted by role. | Requires a complete owner-approved pricing specification. No pricing behavior may be coded before that. |
| D-07 | Trip cardinality | `OPEN – BUSINESS DECISION REQUIRED` | Do not change DB relationships. Do not assume one booking equals one trip or introduce multiple-trip booking support without approval. | `trips.booking_id` is non-null FK to `bookings.id` (`backend/app/models/trip.py:18-23`). `Trip.booking` is many-to-one; no reverse `bookings.trips` relationship is declared and there is no unique constraint on `trips.booking_id`, so current code/API permits multiple trips per booking. `DATABASE.md:288` says `bookings 1 ── * trips` with “cardinality of legs Unresolved”. `DATABASE.md:184` recommends one trip per booking, pending approval. No passenger table or `stop_count` field exists; `bookings.passenger_count` is an integer count. `trip_stops.trip_id` is non-null FK to `trips.id`; stop writes are not implemented. | Requires owner decision on one-booking-to-one-trip vs one-to-many legs, passenger modelling, stop ownership, and round-trip representation. |
| D-08 | Conflict and rest rules | `EXISTING IMPLEMENTATION – VERIFIED` (overlap guard, updated 2026-12-17) + `OPEN – BUSINESS DECISION REQUIRED` (buffer, rest, maintenance, eligibility) | No arbitrary buffer, turnaround, driver rest, or maintenance blocking duration. Proposed safety principle: confirmed hard conflicts prevent unsafe assignment; potential/incomplete conflicts may warn for human review. Exact definitions require approval. | **Updated 2026-12-17 (TASK 18 BUG-06; the earlier text was out of date).** Overlap prevention now exists: `backend/app/services/trip_guard.py` (`find_conflicts`, `ensure_no_conflict`, `lock_resources`) is called by trip create/update (`services/trip.py`), booking update when the booking already has trips (`services/booking.py`) and schedule create/update/reactivation (`services/schedule.py`). AI confirm (`services/ai/confirm.py`) takes the same advisory locks and re-runs the TASK 17 availability rule (`services/ai/availability.py`: same overlap test, plus vehicle active + `AVAILABLE` + enough seats, driver `ACTIVE` + licence valid on the departure date) before writing. Rule: same vehicle or same driver, windows overlap when `a.start <= b.end and a.end >= b.start` (trip window = booking departure..return, schedule window = start..end), CANCELLED schedules do not occupy, a trip and its own linked schedules do not conflict (D-03 self-exclusion) → HTTP 409. Concurrent writers are serialised with PostgreSQL transaction advisory locks per vehicle/driver. Tests: `backend/tests/api/test_trip_guard.py`, `backend/tests/api/test_schedule_conflicts.py`. Still NOT implemented: buffer/turnaround/driver rest gap (guard docstring: "No buffer / rest gap is added"), maintenance blocking (TASK 17 E2E: a schedule inside a maintenance window was accepted), vehicle-status and driver-licence checks on the manual trip/schedule paths (they exist only in the AI confirm path), and a DB exclusion constraint (`tstzrange`/GiST). The 60-minute mock buffer in `SchedulePage.tsx` no longer exists. | Requires exact conflict definitions, buffer/turnaround/rest values, maintenance blocking semantics, hard-error vs warning classification, and transactional implementation approval. |
| D-09 | Business timezone | `APPROVED` | Authoritative business timezone: `Asia/Ho_Chi_Minh`. Store timestamps in UTC. Convert to `Asia/Ho_Chi_Minh` for user-facing display and input interpretation. Vietnam currently has no DST; use IANA timezone database, not hardcoded offsets. | Most DB timestamp columns use `DateTime(timezone=True)` and `server_default=text("now()")`. `backend/app/services/schedule.py:18-21` explicitly interprets calendar day in UTC. `backend/app/api/v1/endpoints/health.py:23` uses naive `datetime.utcnow()`. `API_SPEC.md:35` still says timezone unresolved. No `ZoneInfo`, `pytz`, `Asia/Ho_Chi_Minh`, or conversion utility exists in backend code or migrations. | Approval needed before changing day filters, health timestamp, docs, and adding display/input conversion. Host/server timezone assumptions must be documented. |
| D-10 | Status enums and transitions | Charter booking: `APPROVED` 2026-12-28, `IMPLEMENTED` except STAFF branch scope (blocked, needs a migration). Payment, schedule and the order of trip statuses: `OPEN – BUSINESS DECISION REQUIRED` | Charter bookings use exactly the six statuses and transitions of section 17. For the open parts: do not add enums or silently normalize values. | `backend/app/services/charter_states.py` enforces the Charter booking rules; `PENDING` was kept, so stored data needs no conversion. Refund has its own confirmed workflow. | Remaining: branch scope of Charter data (section 17), trip order including INCIDENT recovery, payment and schedule value sets. |
| D-11 | Deposits, cancellations, refunds | `OPEN – BUSINESS DECISION REQUIRED` | Do not implement new financial rules. Existing refund protections remain intact. Do not invent deposit percentage, deadlines, refund percentage/eligibility, automatic refund behavior, or extra roles. | Refund service enforces locked rows, positive amounts, total refund cap, confirmed transitions, and payment status recalculation only on `SUCCEEDED`. No deposit/cancellation policy exists. | Requires owner-approved financial rule document before any behavior or endpoint changes. |
| D-12 | Delete vs deactivate | `APPROVED` general principle; `OPEN` exact policies | Prefer deactivation, archival, or soft deletion for operational and financial records. Avoid permanent deletion of records referenced by bookings, trips, payments, refunds, incidents, or audit logs. Permanent deletion requires explicit authorization and respect for referential integrity/legal requirements. Exact policies and roles remain open. | No `@router.delete` endpoint exists in current v1 API. `VehicleRepository.remove()` performs a hard delete but is not called by any endpoint/service. Deactivation-style fields exist for `Vehicle.is_active`, `PriceRule.is_active`, and `User.is_active` (user inactivity blocks auth, but no endpoint toggles it). `VehiclesPage.tsx` has local-only delete dialog; no API. `DATABASE.md:484` recommends no DELETE for financial rows; `API_SPEC.md:96` lists a recommended vehicle DELETE pending Q12. | Requires per-resource policy and role matrix before implementing any delete/deactivate endpoint. |
| D-13 | Public vehicle catalogue | `PROPOSED – PENDING APPROVAL` | Unauthenticated users may eventually see category/type, seat capacity, approved images, public amenities, and general descriptive information. Never expose license plate without explicit approval, driver identity/private phone, internal IDs, maintenance details, or internal operating information. Keep endpoint unimplemented until approved and documented. | Current `/api/v1/vehicles/` and `/{id}` require ADMIN/STAFF (`backend/app/api/v1/endpoints/vehicles.py:16-19,49-53`) and return untyped dicts. No `/public/vehicles` route exists in `backend/app/api/v1/router.py:19-40`. `API_SPEC.md:92` treats public list as a pending recommendation. | Requires approval of public endpoint contract, field allowlist, image approval workflow, and response DTO before implementation. |
| D-14 | User provisioning and RBAC | `APPROVED` general principle; customer registration `APPROVED` 2026-12-22 (TASK 21 owner brief, see §12) | ADMIN creates staff and driver accounts and assigns roles. No public self-registration for ADMIN or STAFF. Guest booking must not create an authenticated account or elevate permissions. Backend authorization is authoritative; frontend route protection is not a security boundary. Since 2026-12-22: public registration creates CUSTOMER accounts only; a customer becomes DRIVER only through an ADMIN-approved driver application; ADMIN changes roles with a recorded reason (§12). | No users router, register endpoint, logout endpoint, or user CRUD exists. Driver create requires an existing `user_id`; customer create may optionally link an existing user but is ADMIN/STAFF-only. Current role sets in endpoints are ADMIN/STAFF/DRIVER/CUSTOMER as documented in `API_INTEGRATION_CONTRACT.md` §1.3. Role is re-read from DB on each request. `API_SPEC.md:86` leaves customer registration unresolved; `:137` leaves staff user management unresolved. | Requires exact user CRUD contract, role-change rules, disable/re-enable rules, password reset ownership, and customer-registration decision. |
| D-15 | AI approval contract | `APPROVED` safety principle; `PROPOSED – PENDING APPROVAL` schema | AI produces suggestions/drafts only. AI must never autonomously confirm/cancel bookings, change confirmed schedules, assign irreversible operational changes, or authorize/execute payments. Human approval required for consequential changes. Proposed fields: suggestion ID, type, target resource/ID, proposed changes, explanation, context reference, created timestamp, model/version, status (`DRAFT`, `PENDING_APPROVAL`, `APPROVED`, `REJECTED`, `EXPIRED`), system actor, human approver/rejecter, decision timestamp, audit reference. | No `app/ai` module, AI endpoint, `ai_interactions` model/table/migration, suggestion table, or approval endpoint exists. No database table or API is authorized by this decision. `API_SPEC.md:182-199` already forbids autonomous confirm/cancel/payment tools. | Requires approval of schema, status values, target resource policy, expiry behavior, implementation authorization, and audit linkage. |
| D-16 | Audit logging | `APPROVED` general principle; `OPEN` retention/access | Record security-sensitive and business-critical events: auth, user/role changes, vehicle/driver changes, booking creation/transitions, trip/schedule changes, price-rule changes, payment/refund actions, incident/maintenance changes, AI approval/rejection, and administrative actions. Include actor, action, target, timestamp, and relevant before/after values; exclude passwords, secrets, and unnecessary PII. Admin-visible access must be restricted. Retention, archival, and exact permissions remain open. | No audit-log model, table, migration, endpoint, middleware, or audit writes exist. `API_SPEC.md:19` and `REQUIREMENTS.md:407` require operation/audit logging but implementation is absent. | Requires approval of retention, archival, access roles, redaction rules, and implementation authorization before storage/API changes. |

---

## 2. Existing implementation — verified

| Area | Verified fact |
| --- | --- |
| CORS and credentials | Default origin list is 5173 only; read-only `.env:15` inspection confirms effective origins include 5173, 3000, and 127.0.0.1:5173; middleware allows credentials; Vite uses 3000 with no proxy. |
| Secret handling | Insecure default fallback exists in config; only `DATABASE_URL` has a validator; startup `SELECT 1` swallows errors; no production secret guard exists. |
| Guest flows | Since 2026-12-28 Shared Ride has guest booking and lookup (§16). For Charter: no guest booking or guest lookup endpoint. Customer profile may exist without a user account, but no anonymous booking behavior is implemented; `user_id=None` cannot unlink an existing user through customer update. |
| Booking code | No booking-code field, generator, or response value exists. |
| Pricing | `price_rules.rule_payload` is opaque JSONB; current endpoints are `/api/v1/price-rules`; no calculation/estimate engine exists. |
| Status validation | Booking/payment/trip/schedule status values are free-form strings; refund is the only constrained workflow. |
| Conflict prevention | Updated 2026-12-17 (TASK 18 BUG-06): vehicle/driver time-overlap is enforced with HTTP 409 by `services/trip_guard.py` on every trip, schedule and booking-reschedule write path; AI confirm re-runs the same overlap rule plus vehicle-status and driver-licence checks. All are serialised with transaction advisory locks. No rest-gap, buffer, maintenance-blocking or DB exclusion-constraint enforcement exists, and the manual paths have no vehicle-status or licence check; those remain D-08 OPEN items. |
| Time handling | DB timestamp columns are timezone-aware; schedule day filter is UTC; health timestamp is naive UTC; no IANA/`Asia/Ho_Chi_Minh` conversion exists. |
| Delete behavior | No DELETE endpoints in v1; vehicle hard-delete repo method is unused; local vehicle delete in UI has no API. |
| Public vehicle catalogue | No public endpoint; internal vehicle endpoints require ADMIN/STAFF. |
| User management | No users router, user CRUD, registration, or logout endpoint; auth login/me only. |
| AI | No AI module or approval endpoint. |
| Audit log | No audit-log table or endpoint. |
| Refund protections | Locked payment/refund rows, positive-amount checks, committed-refund total cap, confirmed transition map, refund-derived payment status only on success. |
| Tests | Re-verified 2026-11-29 with backend venv: `196 passed, 4 warnings in 11.31s`; Alembic head `a7c4d2f6b8e1`. Details in `docs/INTEGRATION_TEST_REPORT.md` §12. No TASK 14 implementation is authorized. |

---

## 3. Booking / trip / passenger / stop relationship — verified

Current implementation:

```text
customers 1 ── * bookings          (bookings.customer_id, NOT NULL FK)
bookings 1 ── 0..* trips           (trips.booking_id, NOT NULL FK)
                                   SQLAlchemy declares Trip.booking only;
                                   no reverse Booking.trips collection is declared
trips 1 ── 0..* trip_stops         (trip_stops.trip_id, NOT NULL FK;
                                   Trip.stops ordered by stop_order)
```

- There is **no passenger entity/table**. A booking stores `passenger_count` as an integer and `requested_seat_capacity` as an integer.
- There is **no stop array on a booking**. Stops are trip-linked only and currently read-only through the Trip API.
- `trips.booking_id` is non-null, so a trip cannot currently exist without a booking.
- There is no unique constraint on `trips.booking_id`, so the model does not prevent multiple trips for one booking at the database level.
- `schedules` has nullable `trip_id` and `booking_id` FKs plus required `vehicle_id`, `driver_id`, `start_time`, and `end_time`.
- `DATABASE.md:288` says `bookings 1 ── * trips` with cardinality of legs unresolved; `DATABASE.md:184` recommends one trip per booking but marks it pending approval.

**Decision state:** `OPEN – BUSINESS DECISION REQUIRED`. Do not change relationships before approval.

---

## 4. Timezone handling — verified inconsistencies

Approved target: store UTC, display/interpret `Asia/Ho_Chi_Minh`, use IANA database.

Verified current state:

1. Most timestamp columns use `DateTime(timezone=True)` with `server_default=text("now()")` — compatible with UTC storage.
2. `backend/app/services/schedule.py:18-21` builds the day window with `timezone.utc`; this is an explicit UTC interpretation of a business calendar day and conflicts with the approved business timezone.
3. `backend/app/api/v1/endpoints/health.py:23` uses `datetime.utcnow().isoformat() + "Z"` — naive UTC generation with a manually appended `Z`.
4. `backend/app/services/trip.py` and `backend/app/services/schedule.py` validate that paired timestamps have matching timezone awareness; they do not convert to a business timezone.
5. `backend/app/services/incident.py:92,115` uses `datetime.now(timezone.utc)` for default `occurred_at`.
6. `docs/API_SPEC.md:35` still records timezone as Unresolved.
7. No `ZoneInfo`, `pytz`, `Asia/Ho_Chi_Minh` constant, or conversion utility exists in backend code or migrations; no frontend display/input conversion exists.

**Decision state:** `APPROVED`; implementation and docs are not aligned yet. No changes made.

---

## 5. Status values and transition matrix

### 5.1 Current implementation — verified

| Resource | Current storage/validation | Current transitions |
| --- | --- | --- |
| Booking | `String(20)`, default `"PENDING"` on create (`backend/app/models/booking.py:41-43`, `services/booking.py:14,126-128`). Status update accepts any non-empty string up to 20 chars. | No transition validation. No dedicated confirm/lock route. |
| Payment | `String(30)`, operator-supplied free-form (`backend/app/models/payment.py:56-60`). | Operator status patch is free-form. Refund service automatically sets `REFUNDED` or `PARTIALLY_REFUNDED` only when a refund reaches `SUCCEEDED`. |
| Refund | `String(20)` with DB check constraint allowing `PENDING`, `APPROVED`, `REJECTED`, `SUCCEEDED`, `FAILED` (`backend/app/models/refund.py:31-37`). | Confirmed map in `backend/app/services/refund.py:24-30`: `PENDING → APPROVED/REJECTED`; `APPROVED → SUCCEEDED/FAILED`; `REJECTED`, `SUCCEEDED`, `FAILED` terminal. |
| Trip | `String(20)`, caller-supplied; no default (`backend/app/models/trip.py:45-49`). | Status patch accepts any non-empty string up to 20 chars. No lifecycle commands. |
| Schedule | `String(20)`, caller-supplied; no default (`backend/app/models/schedule.py:55-60`). | Status patch accepts any non-empty string up to 20 chars. No lifecycle commands. |

Status endpoints are generic `PATCH /api/v1/{resource}/{id}/status` routes: Booking/Payment/Refund/Trip/Schedule are ADMIN/STAFF-only. Refund additionally restricts the target to `APPROVED|REJECTED|SUCCEEDED|FAILED`. No `POST /trips/{id}/start`, `/arrive-pickup`, `/complete`, `/bookings/{id}/confirm`, `/lock-price`, `/schedules/{id}/cancel`, or `/schedules/conflicts` endpoint exists. Related resources: Vehicle uses an encoded enum (`AVAILABLE`, `RESERVED`, `IN_TRIP`, `MAINTENANCE`, `INACTIVE`) with no transition rules; Driver status is free-form with default `ACTIVE`; PriceRule uses boolean `is_active`, not a status enum.

### 5.2 Proposed transition matrix — `PROPOSED – PENDING APPROVAL`

> 2026-12-28: the Booking row is superseded by section 17 (approved). `CANCELLED` was added to the trip values. The other rows are still proposals.

This matrix is for review only. It must not be applied to code, schema, or API behavior until approved. It draws only from values already proposed in `DATABASE.md` / `API_SPEC.md`; unresolved values are left open rather than invented.

| Resource | Proposed values | Proposed transitions | Compatibility note |
| --- | --- | --- | --- |
| Booking | `PENDING_REQUEST`, `QUOTED`, `CONFIRMED`, `CANCELLED`, `COMPLETED` — from `DATABASE.md:501` recommendation. | `PENDING_REQUEST → QUOTED / CANCELLED`; `QUOTED → CONFIRMED / CANCELLED`; `CONFIRMED → COMPLETED / CANCELLED`; terminal states remain terminal. | Current implementation uses `PENDING`. Owner must choose whether to keep `PENDING`, rename it, or define a compatibility alias. No silent normalization. |
| Payment | Owner decision required. Only verified refund-derived values are `PARTIALLY_REFUNDED`, `REFUNDED`. | No new transition set proposed; existing refund-derived behavior must remain intact. | Do not constrain current free-form operator values without an approved compatibility plan. |
| Refund | No change. Existing confirmed values: `PENDING`, `APPROVED`, `REJECTED`, `SUCCEEDED`, `FAILED`. | Keep current confirmed map exactly. | Existing implementation is already constrained; no change proposed. |
| Trip | `PLANNED`, `STARTED`, `ARRIVED_PICKUP`, `COMPLETED`, `INCIDENT` — from `DATABASE.md:502` recommendation. | `PLANNED → STARTED`; `STARTED → ARRIVED_PICKUP / INCIDENT`; `ARRIVED_PICKUP → COMPLETED / INCIDENT`; `COMPLETED` terminal. `INCIDENT` recovery path open. | “Cancel trip” status/behavior is not in the recommended set and is not added here. |
| Schedule | `DRAFT`, `CONFIRMED`, `CANCELLED` — lowercase concept in `DATABASE.md:197`, casing open. | `DRAFT → CONFIRMED / CANCELLED`; `CONFIRMED → CANCELLED`; terminal states remain terminal. | Exact casing and whether confirmed schedules can be changed require owner approval. |

---

## 6. Deposits, cancellations, and refunds — missing rules

The following rules are missing and must not be implemented by inference:

- Deposit percentage or fixed deposit amount by booking/vehicle/customer class.
- Cancellation deadline relative to departure time and business timezone.
- Refund eligibility by booking status, payment status, and cancellation timing.
- Refund percentage or fee calculation.
- Whether cancellation is a booking status transition, a separate record, or both.
- Whether any refund is automatic; current implementation requires human status progression.
- Roles allowed to cancel, approve refund, mark refund succeeded/failed, or reverse entries.
- Treatment of deposits, partial payments, overpayments, and multiple payments per booking.
- Required audit evidence for each financial action.

Existing protections that must remain intact: positive amount checks, `ADMIN/STAFF` restriction, payment/refund row locking with consistent lock order, committed-refund total cap, confirmed refund transition map, payment status recalculation only on successful refund, and payment responses exposing `refunded_amount` (SUCCEEDED only), `committed_refund_amount`, and `remaining_refundable_amount`.

---

## 7. Contradictions and alignment gaps with BA / API_SPEC / DATABASE

| # | Topic | Existing document state | New owner response | Classification / required reconciliation |
| --- | --- | --- | --- | --- |
| C-01 | Guest booking | `REQUIREMENTS.md:122` marks “guests do not need an account” as Confirmed; `API_SPEC.md:25` says guest booking create is allowed. | Guest booking is desired but `PROPOSED – PENDING APPROVAL`; not activated until identity/abuse rules are finalized. | `OPEN` contradiction. Owner must decide whether to keep those lines as aspirational or formally downgrade them in `REQUIREMENTS.md` / `API_SPEC.md`. |
| C-02 | Guest lookup | `API_SPEC.md:25,124` and `REQUIREMENTS.md:486` recommend phone + booking code. | Keep open; return minimum data, rate-limit, prevent enumeration. | `PROPOSED – PENDING APPROVAL`; current docs are recommendations, not approvals. No contradiction in intent, but no implementation authorization. |
| C-03 | Timezone | `API_SPEC.md:35` says timezone unresolved; `DATABASE.md` uses generic `TIMESTAMP`. | `Asia/Ho_Chi_Minh` approved; UTC storage; IANA database. | `APPROVED` decision conflicts with current docs and UTC day filter. Docs must be updated after implementation authorization. |
| C-04 | CORS/auth | `API_SPEC.md:32` recommends session or JWT and guest lookup token. | JWT Bearer approved; `allow_credentials=false` unless cookie auth introduced; both backend allowlist and frontend proxy. | Implementation currently has `allow_credentials=True` and no proxy. `APPROVED` decision requires future config change. |
| C-05 | SECRET_KEY | No production-startup rule in baseline docs; config has insecure default. | Environment-only secret; fail fast in production; never log/expose. | `APPROVED`; current config contradicts approved rule. |
| C-06 | Public vehicle catalogue | `API_SPEC.md:92` says customer site needs vehicle list; public path is pending recommendation. | Proposed fields and prohibitions; keep endpoint unimplemented until approved. | No direct contradiction; implementation gap. Requires approval of field allowlist and endpoint contract. |
| C-07 | User provisioning | `API_SPEC.md:86` leaves customer registration unresolved; `:137` leaves staff user management unresolved. | ADMIN creates staff/driver accounts and assigns roles; customer registration remains open. | Partially resolves staff/driver provisioning; customer registration and STAFF powers still `OPEN`. |
| C-08 | Delete/deactivate | `API_SPEC.md:96` lists vehicle DELETE for Admin under Q12; `DATABASE.md:484` recommends no DELETE for financial rows. | Prefer deactivate/archive/soft delete; permanent deletion needs explicit authorization. | General principle aligns with docs; exact per-resource roles remain `OPEN`. |
| C-09 | Status values | `DATABASE.md:488-504` marks most statuses unresolved and recommends names; current code uses free-form strings and a `PENDING` default. | Do not change existing values/transitions; prepare matrix for review. | Transition matrix is `PROPOSED`. Compatibility for current `PENDING` remains an owner decision. |
| C-10 | Refund model | `DATABASE.md` does not list a refunds table; implementation has `refunds` with a confirmed workflow. | Existing refund protections remain intact; no new financial rules. | Implementation is ahead of baseline docs. Documentation reconciliation required; no source change authorized here. |
| C-11 | Conflict prevention | BA/REQUIREMENTS/API_SPEC require conflict prevention; implementation has none. | Exact rules remain open; proposed hard-conflict/warning distinction only. | `OPEN` business rules plus verified implementation gap. Do not use the local 60-minute buffer as policy. |
| C-12 | Trip cardinality | `DATABASE.md:288` says one-to-many with unresolved legs; `:184` recommends one trip per booking. | Do not change DB relationships; report actual relationship. | Current model permits many trips per booking but declares only `Trip.booking`. Owner must decide cardinality. |
| C-13 | AI | `API_SPEC.md:182-199` already forbids autonomous confirm/cancel/payment. | Same principle approved; detailed suggestion schema proposed. | Safety principle aligns. Schema/tables/APIs remain `PROPOSED – PENDING APPROVAL`. |
| C-14 | Audit logging | `API_SPEC.md:19` requires operation logging; `REQUIREMENTS.md:407` requires audit log for schedule/price/payment changes. | Broader approved event list; retention/access open. | Implementation gap. No table/API authorized. |
| C-15 | Booking permission matrix | `API_SPEC.md:283-284` says Guest may `POST /bookings` and has lookup-only GET access. | Guest booking is proposed/deferred; lookup is open. | Current code requires `ADMIN/STAFF/CUSTOMER` for booking create and has no guest lookup. Owner must decide whether to formally revise the spec matrix or approve guest capabilities later. |
| C-16 | Driver trip lifecycle | `API_SPEC.md:141-144,289` says Driver may start/arrive/complete assigned trips; Staff monitors. | No new role decision was supplied. | Current `PATCH /trips/{id}/status` is ADMIN/STAFF-only; Driver can read assigned trips/stops and report incidents but cannot drive lifecycle transitions. This is a spec-vs-implementation inconsistency requiring owner decision. |
| C-17 | Booking workflow endpoints | `API_SPEC.md:121-124` recommends `PATCH /bookings/{id}`, `POST /confirm`, and `POST /lock-price`. | Status enums/transitions remain open; do not break compatibility. | Current API has `PUT /{id}` and generic `PATCH /{id}/status`; confirm/lock-price are absent. Workflow contract requires approval. |
| C-18 | Missing spec modules | `API_SPEC.md` lists AI parse/chat, reports/revenue, maps, notifications, reviews, finance/debt, and dashboard endpoints. | No implementation authorization was given; AI/audit only have principles. | Verified implementation gap. These remain `MISSING API`; do not treat the spec as an implemented contract. |
| C-19 | Public vehicle route | `API_SPEC.md:92` recommends `/api/public/vehicles`. | Keep unimplemented until approved. | No public route exists in router. Requires endpoint/field approval. |
| C-20 | Logout/customer registration | `API_SPEC.md:82-86` mentions logout and leaves registration unresolved. | No public self-registration for ADMIN/STAFF; customer registration remains open. | No logout or registration endpoint exists. Owner must approve registration and session-termination policy. |

---

## 8. Remaining business questions

1. **Guest booking:** What identity verification and abuse-prevention controls are required before activation?
2. **Guest lookup:** Which exact fields are supplied and returned; what rate limits, lockouts, and enumeration protections apply?
3. **Booking code:** What length/format/entropy, uniqueness rules, regeneration rules, and confirmation display rules apply?
4. **Pricing:** What is the complete formula, including base fare, rate inputs, vehicle surcharge, taxes, discounts, rounding, currency, effective dates, and rule priority?
5. **Trip cardinality:** Is one booking exactly one trip, or can it produce multiple legs/trips? How are passengers and round trips represented?
6. **Stops:** Are stops booking-level before assignment, trip-level after assignment, or both? Who may create/update them?
7. **Conflict/rest rules:** What exactly is a hard conflict, what is a warning, and what are the approved buffer, turnaround, driver-rest, and maintenance-blocking values?
8. **Status compatibility:** Which final value sets and transitions are approved, and how are current free-form values and `PENDING` handled without silent normalization?
9. **Deposits/cancellations/refunds:** What deposit, deadline, eligibility, percentage, automation, and role rules apply?
10. **Delete/deactivate:** What is the per-resource policy and which roles may deactivate, archive, or permanently delete?
11. **Public vehicle catalogue:** Is the endpoint approved, and what exact public field allowlist and image-approval rules apply?
12. **User provisioning:** What user CRUD, role-change, disable/re-enable, password-reset, and customer-registration rules apply?
13. **AI suggestion contract:** Are the proposed fields/statuses approved, and are database tables/APIs authorized? What is the expiry rule and audit linkage?
14. **Audit logging:** What retention, archival, access roles, and redaction rules apply?
15. **Timezone implementation:** What server timezone assumptions and display/input contracts should the approved `Asia/Ho_Chi_Minh` policy use?
16. **SECRET_KEY validation:** Beyond missing/empty, what does “invalid” mean, and which environment ownership model is approved?
17. **CORS values:** What exact origins must be allowlisted for development and production under the approved both-mechanisms approach?
18. **API_SPEC permission reconciliation:** Which spec rows should be formally revised to match current implementation (guest booking, driver trip lifecycle, booking workflow endpoints, logout/registration, and missing module endpoints)?

---

## 9. Exact approvals still required from the project owner

| Approval ID | Required approval |
| --- | --- |
| A-01 | Explicit authorization to implement the already-`APPROVED` decisions during TASK 14. This document is not that authorization. |
| A-02 | Approve dev and production CORS origin lists and confirm `allow_credentials=false` for JWT Bearer-only auth. |
| A-03 | Approve `SECRET_KEY` “invalid” criteria and production environment ownership. |
| A-04 | Approve activation or continued deferral of guest booking, including identity verification and abuse-prevention rules. |
| A-05 | Approve guest lookup flow, rate limits, minimum response DTO, and enumeration protections. |
| A-06 | Approve booking-code format/generation/display rules. |
| A-07 | Approve the pricing specification; until then keep `rule_payload` opaque. |
| A-08 | Approve booking/trip/passenger/stop cardinality and any relationship changes. No DB relationship change is currently authorized. |
| A-09 | Approve conflict/rest/maintenance definitions, numeric rules, and hard-error vs warning behavior. |
| A-10 | Approve final status value sets, transition matrix, and compatibility handling for current free-form/`PENDING` values. |
| A-11 | Approve deposit, cancellation, refund, and authorization-role rules. |
| A-12 | Approve per-resource delete/deactivate/archive policies and roles. |
| A-13 | Approve the public vehicle endpoint, field allowlist, and image-approval policy before implementation. |
| A-14 | Approve user CRUD/RBAC administration details and customer-registration policy. |
| A-15 | Approve AI suggestion schema, statuses, tables/APIs, expiry, and audit reference design. |
| A-16 | Approve audit-log storage, event schema, retention, access roles, and redaction rules. |
| A-17 | Approve updates to baseline docs that currently conflict with new decisions, especially `REQUIREMENTS.md` guest-booking status and `API_SPEC.md` timezone/CORS wording. |
| A-18 | Approve sequence and scope of TASK 14 modules after the above decisions. |
| A-19 | Approve formal reconciliation of the `API_SPEC.md` permission matrix with current implementation and owner decisions. |

---

## 10. Documentation-only change log

- Added this decision register: `docs/BUSINESS_DECISION_MATRIX.md`.
- Added cross-reference addendum to `docs/API_INTEGRATION_CONTRACT.md`.
- Added cross-reference addendum to `docs/INTEGRATION_GAP_ANALYSIS.md`.
- Added decision-status pointer to `docs/FRONTEND_INTEGRATION_PLAN.md`.
- Added decision-status pointer to `docs/FRONTEND_INVENTORY.md`.
- Added test re-verification addendum to `docs/INTEGRATION_TEST_REPORT.md`.

**No source code, database schema, migration, environment file, dependency, Git branch, commit, or service was changed.**

**2026-12-17 (TASK 18 BUG-06, documentation only):** D-08 row and the §2 "Conflict prevention" fact were updated to the verified current code (overlap guard implemented; buffer, rest, maintenance blocking and eligibility still OPEN). No decision status was raised to `APPROVED`. A follow-up correction the same day states that AI confirm checks vehicle status and driver licence through the availability rule, while the manual paths do not.

---

## 11. TASK 20 addendum — AI Smart Booking (2026-12-22)

No existing decision was changed. Items TASK 20 introduced or depends on:

| ID | Topic | Status | What exists now | Decision needed / recommendation |
| --- | --- | --- | --- | --- |
| T20-1 | Customer AI assistant (authenticated CUSTOMER) | Implemented per the TASK 20 owner brief | Extraction only; returns the customer's own draft; no fleet, driver or other-customer data; booking only via explicit `POST /bookings` | None for the draft itself. Guest use stays blocked by D-03/D-04 |
| T20-2 | Vehicle ranking weights | `PROPOSED – PENDING APPROVAL` | Configurable defaults capacity fit 50, documents/maintenance 30, customer preference 20; rank only vehicles that pass every hard rule | Approve, change or replace the weights. Recommendation: keep as is until real usage data exists |
| T20-3 | Maintenance record on trip dates | `OPEN` (part of D-08) | Shown as a warning and lowers the documents score; never excludes | Decide whether a maintenance record blocks assignment. Recommendation: block when the record covers the whole trip window |
| T20-4 | Alternative time-slot search window | Search parameter, not policy | ±1..3 h same day, ±24 h, same duration | Confirm the range operators want |
| T20-5 | Definition of "revenue" | `OPEN – BUSINESS DECISION REQUIRED` | Analytics report sums of `quoted_price` / `confirmed_price` by status, labelled as such | Options: (a) confirmed price of non-cancelled bookings, (b) settled payments minus refunds, (c) both. Recommendation: (b) for finance, (a) for operations |
| T20-6 | Demand forecast | `OPEN – BUSINESS DECISION REQUIRED` | Not implemented; the AI refuses forecasts | Approve a method (e.g. same weekday average of the last N weeks) before any forecast is shown |
| T20-7 | Duplicate protection for customer `POST /bookings` | `OPEN` | UI blocks double submission; the backend guard exists only on `/ai/confirm` | Recommendation: same rule as `/ai/confirm` (same customer, departure and route, not CANCELLED → 409) |
| T20-8 | Price estimate / explanation / budget advice | Blocked by D-06 | Not implemented; UI states that no automatic quote exists | Needs the pricing formula |
| T20-9 | Route, distance, ETA | Blocked by D-07/F09 and paid-API authorisation | Not implemented; UI states that no route data exists | Needs a route data model or an authorised maps provider |
| T20-10 | AI provider cost visibility in money | `OPEN` | Token counts per feature (in memory, since process start) | Provide the contracted price per token, and decide if usage must persist (needs a table) |

---

## 12. TASK 21 addendum — customer registration, accounts and driver membership (2026-12-22)

Source: the TASK 21 owner brief and the owner's answers of 2026-12-22. The left column states what was decided; the right column what is still open.

| ID | Topic | Status | What exists now | Decision needed / recommendation |
| --- | --- | --- | --- | --- |
| T21-D1 | Public customer registration | `APPROVED` (owner brief) – implemented | `POST /auth/register`: role always CUSTOMER set by the backend; a `role` or any unknown field is refused (422); a Customer profile is created in the same transaction | None |
| T21-D2 | Phone at registration | `APPROVED` (owner answer: required, unique per account) – implemented | Required; unique across accounts in canonical form (`+84…` = `0…`) by a database index; a staff-created Customer record with the same phone is never linked automatically | None |
| T21-D3 | One role per account | `APPROVED` (owner brief) – implemented | `users.role` is a single value; no multi-role model | None |
| T21-D4 | Driver application approval | `APPROVED` (owner brief) – implemented | ADMIN only; in one transaction: role CUSTOMER → DRIVER, driver profile created, reviewer and time stored, audit rows written. Reject keeps the role and stores the reason | None |
| T21-D5 | Status of a new driver profile | `APPROVED` (owner answer: INACTIVE pending activation) – implemented | Created `INACTIVE`; ADMIN/STAFF activate it in the driver screen | None |
| T21-D6 | DRIVER moved to another role | `APPROVED` (owner answer: keep profile, set INACTIVE) – implemented | Refused while the driver has trips not COMPLETED/CANCELLED; otherwise the profile is kept (trip history) and set INACTIVE; it cannot be set ACTIVE again until the account is DRIVER; moving back to DRIVER reactivates it | None |
| T21-D7 | ADMIN role change | `APPROVED` (owner brief, option B) – implemented | Any existing account, CUSTOMER included; reason (≥ 5 characters) required and stored in the audit log; self-change and removing the last active ADMIN refused | None |
| T21-O1 | Assigning an INACTIVE driver to a trip by hand | `OPEN` (part of D-08 eligibility) | AI availability offers only ACTIVE drivers; manual `POST /trips` checks that the driver's account is DRIVER but not the profile status | Recommendation: refuse manual assignment of a driver whose status is not ACTIVE, once the list of driver statuses is fixed |
| T21-O2 | E-mail or phone verification at registration | `OPEN` | Not implemented; accounts are usable immediately | Decide whether verification is required and which channel |
| T21-O3 | Password reset ("forgot password") | `OPEN` | Not implemented; the login page tells users to contact an administrator | Decide the channel (e-mail link, staff reset) |
| T21-O4 | Sessions after a password change or deactivation | `OPEN` | Deactivation takes effect on the next request (role and status are read from the database); a password change does not revoke tokens already issued (they expire normally) | Decide whether a password change must end other sessions (needs a token version or deny list) |
| T21-O5 | Account enumeration at registration | Accepted risk, `OPEN` | Registration answers "e-mail/phone already used" (needed for a usable form); limited to 10 attempts per IP per hour (in memory) | Decide whether a generic message is preferred; a shared rate-limit store is needed for several server instances |
| T21-O6 | Documents in the driver application | Not approved – not implemented | Licence number, class, expiry, experience and a note only; no upload, no third-party check | Decide whether licence images are needed and where they are stored |
| T21-O7 | Migration on the development database | Done 2026-12-22 (owner approval) | `b9e3f1a7c5d2` (D-16) and `c5e7a9d1f3b4` applied to `ai_smart_bus` after a verified backup; row counts and table checksums unchanged | None |

---

## 13. Post UI redesign addendum — decisions still pending (2026-12-22)

Source: the full UI redesign (`docs/ui/FULL_UI_ACCEPTANCE_REPORT.md`) and the owner's cleanup brief of 2026-12-22. Every item below starts as `PENDING BUSINESS APPROVAL`. No formula, policy or contact detail is assumed here. The "Recommendation" column holds the safety principles from the owner's brief; it is not a decision on the rule itself.

| ID | Topic | Related | Status | What exists now | Decision needed | Recommendation (owner brief) |
| --- | --- | --- | --- | --- | --- | --- |
| P-01 | Revenue calculation | D-06, D-11 | `PENDING BUSINESS APPROVAL` | No revenue figure anywhere. Analytics shows "Tổng giá chốt" (sum of confirmed prices, CANCELLED excluded), labelled "không phải doanh thu" | Which amount counts as revenue (confirmed price, payments received, net of refunds), and on which date (booking, departure, payment) | Do not compute or show revenue until a rule is approved |
| P-02 | Ticket / booking pricing formula | D-06 | `PENDING BUSINESS APPROVAL` | Staff enter the final price by hand. Price rules are stored as opaque JSON and never applied | The formula and its inputs (seats, distance, duration, route, surcharges), rounding, and who may override | No automatic price until a formula is approved |
| P-03 | Support phone and Zalo | — | `PENDING BUSINESS APPROVAL` | Contact buttons appear only when `VITE_SUPPORT_PHONE` / `VITE_SUPPORT_ZALO_URL` are set; today both are empty, so nothing is shown | The official phone number and Zalo link, and who maintains them | Never show placeholder or invented contact details |
| P-04 | Guest booking lookup | D-03, D-04, D-05 | `APPROVED` for Shared Ride 2026-12-28 (§16) | `/lookup` explains that lookup without an account is not available and links to sign in or register | Whether guests may look up a booking, with which proof, and what they may see | Require identity verification (for example booking code plus phone, with rate limiting); return minimum data |
| P-05 | Payment gateway | D-11 | `PENDING BUSINESS APPROVAL` | Staff record payments by hand; no gateway, nothing is marked paid automatically | Whether to use a gateway, which provider, and how results are reconciled | No online payment or automatic "paid" status until approved |
| P-06 | Cancellation policy | D-10, D-11 | Who may cancel and the effect on trips: `APPROVED` 2026-12-28 (section 17). Deadlines and fees: `PENDING BUSINESS APPROVAL` | STAFF cancels PENDING/QUOTED, ADMIN also CONFIRMED; a reason is required and trips are cancelled first. No deadline or fee rule; customers cannot cancel online | Deadlines, fees, online cancellation by the customer | AI never cancels a booking; no automatic fee or refund |
| P-07 | Refund policy | D-11 | `PENDING BUSINESS APPROVAL` | Refunds are requested and processed by staff with existing safeguards; no amount is computed | Eligibility, amount or percentage, timing, approval level | Do not compute refund amounts automatically until a rule is approved |
| P-08 | Driver access to pickup points and route information | D-14 | `PENDING BUSINESS APPROVAL` | DRIVER sees assigned trips, stops entered by staff, and can report incidents. DRIVER cannot read bookings, so pickup address, departure time from the booking and customer contact are not shown | Which booking fields a driver may see for an assigned trip, and when access ends | Driver sees only trips assigned to them; show only the fields needed for the job; no access to other customers' data |

## 14. Smart Mobility addendum (2026-12-24, owner decision)

Source: the project owner's "Master Execution Prompt — Smart Mobility Platform" (2026-12-24). Design: `docs/enterprise/SMART_MOBILITY_ARCHITECTURE.md`; tracking: `docs/enterprise/PRIORITY_SMART_MOBILITY_WORKSTREAM.md`.

| ID | Topic | Status | Decision |
|---|---|---|---|
| SM-01 | Business models | `APPROVED` (supersedes enterprise Q-02 "Charter only" for future scope) | Charter (whole-vehicle hire) and Shared Ride (per-seat booking on a route, chosen pickup/drop-off stop, segment seat inventory) run side by side. Charter behaviour, data and API stay unchanged. |
| SM-02 | Company and branch scope | `APPROVED` | ADMIN: every branch of the company. STAFF: assigned branch only. DRIVER: own data, assigned vehicle and trips. CUSTOMER: own data and bookings. No cross-company access; PostgreSQL RLS stays as an extra layer; backend enforces scope. |
| SM-03 | Driver and vehicle profile | `APPROVED` | Driver submits personal, licence, experience, vehicle, amenities, photos and vehicle documents; ADMIN verifies and approves; only approved profiles are public; changing important data or approved photos requires re-review. No phone, documents or sensitive data shown to customers. |
| SM-04 | Vehicle showcase | `APPROVED` | Customers browse, filter and view vehicles, real approved photos, verified driver profiles and reviews. Illustrations never replace real photos. Licence plate stays non-public unless separately approved (D-13). |
| SM-05 | Vehicle blog | `APPROVED` | Categories as listed by the owner; ADMIN/STAFF edit, review, publish; DRIVER submits for review; CUSTOMER reads, saves, shares; unpublished posts never public. Reviews only after a completed trip, vehicle and driver reviews separate, no duplicates, no fake reviews. |
| SM-06 | Live trip and shared mobility | `APPROVED` | Approved stops only; seat availability; ETA only when data is reliable; drivers start/end trips, mark boarding/alighting; no fake GPS; location shared only as long and as widely as needed; clear state when GPS is lost or stale. |
| SM-K-Q1 | Stop approval basis | `APPROVED` (2026-12-25) | Approving a Shared Ride stop records its basis: the approving authority or unit, the reference (document number or other basis) and optionally the document date and a note. The approver and time are recorded by the system. A stop cannot be approved without a basis. The basis is kept in the stop and in the audit trail; no file is attached until storage is approved (Q-04). |
| SM-K-Q3 | Demo data on staging | `APPROVED` (2026-12-25) | Demo organizations are allowed on staging even when staging runs `APP_ENV=production`. Staging is recognised by a separate deployment setting (`DEPLOYMENT_ENVIRONMENT=staging`), never guessed. On a production deployment (real business) a demo organization is never created and never operates: its users cannot sign in or call the API. |
| SM-07 | Vehicle documents | `APPROVED` | Registration, insurance, inspection, badge, transport licence, other. Alerts at 30/15/7/1 days and while overdue; in-app only (no SMS/email yet); statuses valid / expiring / expired / pending verification; history and verifier recorded. |

Still open (not invented; controlled configuration used meanwhile, see workstream "Quyết định còn thiếu"): segment pricing policy (D-06 → ADMIN-entered fare per stop pair), Shared Ride cancellation/refund (D-11 → staff cancel with reason; customer self-cancel off unless a company sets a cut-off), Shared Ride payment (Q-05), file storage for photos/documents (Q-04), stop approver (ADMIN, with the recorded basis of SM-K-Q1), seat choice (system assigns), booking code (D-05), GPS staleness threshold (technical setting, 120 s default).

## 15. Social Mobility addendum (2026-12-25)

Requested by the owner's Social Mobility prompt: feed of real trips, follow, likes, comments, saves, reports, in-app notifications. The assumptions below are `PENDING APPROVAL` unless marked otherwise; they are the narrowest working choice and can be changed without a data migration.

| ID | Assumption in use | Status |
|---|---|---|
| SOC-A1 | Comments show at once; only ADMIN hides or restores, with a reason; STAFF reads the reports of its branch | `PENDING APPROVAL` |
| SOC-A2 | Customers appear as "Khách hàng #XXXXXX"; staff as "Nhà xe · company"; drivers by approved display name only | `PENDING APPROVAL` |
| SOC-A3, A4 | One reply level; authors edit or soft-delete their own visible comments | `PENDING APPROVAL` |
| SOC-A5 | 10 comments per 5 minutes; same text refused within 60 s; one report per person and comment. **Comment reports: 10 per 10 minutes per account**, for ADMIN, STAFF, DRIVER and CUSTOMER alike, counted apart from comments; duplicate or invalid reports do not count; over the limit → HTTP 429 with the waiting time, the report is not stored, the account is not locked | `APPROVED` (owner, 2026-12-28) |
| SOC-A6 | Likes do not create notifications | `PENDING APPROVAL` |

Not implemented, waiting for the owner (details: `docs/enterprise/SOCIAL_MOBILITY_SPEC.md` §3): SOC-Q1 several operators on one site, SOC-Q2 map service, SOC-Q3 vehicle photos, SOC-Q4 "departing soon" notification, SOC-Q5 posts written by customers, SOC-Q6 public customer profiles, SOC-Q7 approaching by distance.

## 16. Guest booking (2026-12-28)

Requested by the owner's Guest Booking brief. Scope: Shared Ride. Charter still needs an account.

| Rule | Status |
|---|---|
| A visitor books with name and phone; e-mail and note are optional. No account is created, and the booking is never attached to an existing customer by phone | From the brief |
| Random, unique 10-character booking code; lookup needs code and phone; the answer has no personal data | From the brief; code format is a technical choice |
| Repeated clicks make one booking; seats are checked under the trip lock | From the brief |
| No payment is taken or recorded for a guest | From the brief |
| No SMS check of the phone number: somebody can type a number that is not theirs | `APPROVED` 2026-12-28 with the build; needs a paid SMS service to change |
| A guest cannot cancel online; it contacts the operator | `APPROVED` 2026-12-28 with the build |
| At most 5 seats per guest booking; 10 bookings per hour per IP and 5 per phone | `APPROVED` 2026-12-28; changed by settings (`GUEST_BOOKING_*`) |

## 17. Charter booking state machine (D-10, approved by the owner 2026-12-28)

Statuses: `PENDING`, `QUOTED`, `CONFIRMED`, `COMPLETED`, `REJECTED`, `CANCELLED`. The last three are final: a new deal is a new booking.

| From | To | Who | Condition |
|---|---|---|---|
| `PENDING` | `QUOTED` | ADMIN, STAFF | Quoted price entered |
| `PENDING`, `QUOTED` | `CONFIRMED` | ADMIN, STAFF | Confirmed price entered, and the employee records that the customer agreed |
| `PENDING`, `QUOTED` | `REJECTED`, `CANCELLED` | ADMIN, STAFF | Reason; no trip or schedule still active |
| `CONFIRMED` | `COMPLETED` | ADMIN, STAFF | At least one trip; every trip not cancelled is `COMPLETED` with actual start and end times in the past |
| `CONFIRMED` | `CANCELLED` | ADMIN | Reason; no trip or schedule still active |

| Rule | Status |
|---|---|
| `ASSIGNED` and `IN_TRIP` are derived from the trips (`operational_status`), never stored | `APPROVED`, implemented |
| Cancel the Charter trip first. That frees the vehicle and driver and cancels the schedules linked to the trip | `APPROVED`, implemented. Technical choices: only a `PLANNED` or `INCIDENT` trip can be cancelled, a reason is required, a cancelled trip is final |
| No new trip on a `CANCELLED` or `REJECTED` booking | `APPROVED`, implemented. Also applied to `COMPLETED` bookings; schedules follow the same rule for cancelled work |
| Money already collected: cancelling is allowed with a warning; a refund is never created automatically, a manual one is audited | `APPROVED`, implemented |
| Completion is never inferred from the departure time | `APPROVED`, implemented |
| AI cannot change a Charter status | `APPROVED`, implemented (no AI code path writes it; tested) |
| Every change is audited: person, old and new status, reason, time, recorded agreement and price. A confirmation entered after the departure time is marked `recorded_after_departure` | Implemented |
| STAFF only reaches Charter data of its assigned branch | `APPROVED`, **NOT IMPLEMENTED – BLOCKED**: `bookings`, `trips`, `vehicles`, `drivers` and `customers` have no branch column. It needs a migration, a rule for assigning a branch to existing and online bookings, and a rule for STAFF without a branch. Until then STAFF sees the Charter data of the whole company, as before |

Historical bookings whose trip really ran but was never recorded: no shortcut to `COMPLETED` exists. When the real price, vehicle, driver and times are known, staff record them through the normal steps, and the audit log shows the real time of entry. When any of them is unknown, the booking stays as it is until the owner approves a way to close it without that evidence.

## 18. Vehicle and driver time windows (P1, approved by the owner 2026-12-29)

This replaces the overlap rule written in the D-08 row (`<=`, `>=`, and "departure only" for a booking without a return time). Buffer, rest time and maintenance blocking (Q6, D-08) stay open.

| Rule | Status |
|---|---|
| The booking's return time is the expected end: the moment the vehicle and driver are free again | `APPROVED`, implemented |
| All trips of a booking share its window | `APPROVED`, implemented |
| No trip is created or reassigned while the booking has no return time; a duration is never guessed | `APPROVED`, implemented for manual trips and confirmed AI drafts |
| An old unfinished trip without a return time blocks its vehicle and driver until a valid one is entered | `APPROVED`, implemented. Old rows are never filled in automatically |
| A trip may start exactly when the previous one ends | `APPROVED`, implemented for trips, schedules and Shared Ride |
| Conflict messages use `Asia/Ho_Chi_Minh` | `APPROVED`, implemented |
| Customers may still send a request without a return time; staff add it before assigning a trip | Default stated in the approved plan |
| A `COMPLETED` trip occupies its window until the expected end, also when it finished early | Default stated in the approved plan |

Display and AI input (Phase 2.7, owner request 2026-12-29; no rule above changes): an unknown end is shown as "Chưa xác định giờ kết thúc" with a warning that the vehicle and driver stay held, and is sent to the AI as unknown. A return clock without a day in a staff AI request is asked about; it replaces the TASK 17 reading "same day as the departure".

Rule in code: `backend/app/services/trip_guard.py`. Tests: `backend/tests/api/test_trip_end_time.py`. Plan: `docs/frontend-redesign/P1_SCHEDULE_CONFLICT_TECHNICAL_PLAN.md`.
