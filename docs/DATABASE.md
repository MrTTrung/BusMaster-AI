# AI Smart Bus — Database Design

**Status:** Draft for approval  
**Git home:** `analysis` (Q18 decided)  
**Source:** `docs/BUSINESS_ANALYSIS.md` §3  
**Engine (Confirmed):** PostgreSQL  
**Keys (Confirmed):** UUID primary keys  
**Money (Confirmed):** VND stored as exact numeric (`NUMERIC`), never floating point  

**Classification**

- **Confirmed table:** listed among the 15 BA tables.
- **Confirmed column:** named in the BA table design.
- **Recommended column:** needed to implement a confirmed function, not named in the BA. Approval required before treating as locked schema.
- **Not in BA 15 tables:** must not be silently added as if the BA already specified them.

---

## 1. Design decisions taken from the BA

1. Do **not** merge `bookings` and `trips`.  
   - Booking = customer hire request.  
   - Trip = confirmed/executed movement of a vehicle.
2. This split supports pending, cancelled, and actual trips.
3. Modular monolith, one PostgreSQL database.
4. Future SaaS would add `organizations` and `organization_id` (P3, **not** in v1 schema unless approved).
5. Assignment conflict checks must be enforceable in a **database transaction**.
6. AI never connects to PostgreSQL directly.

---

## 2. Confirmed tables (15)

| # | Table | Purpose |
| --- | --- | --- |
| 1 | `users` | Login accounts |
| 2 | `customers` | Customer master |
| 3 | `vehicles` | Vehicle master |
| 4 | `drivers` | Driver master |
| 5 | `bookings` | Booking requests / orders |
| 6 | `trips` | Actual trips |
| 7 | `trip_stops` | Pickup / drop / intermediate stops |
| 8 | `schedules` | Vehicle and driver assignments |
| 9 | `price_rules` | Price table |
| 10 | `payments` | Payments |
| 11 | `expenses` | Trip costs |
| 12 | `maintenance` | Maintenance |
| 13 | `notifications` | Notifications |
| 14 | `reviews` | Customer reviews |
| 15 | `ai_interactions` | AI interaction history |

---

## 3. Confirmed columns

### 3.1 `users`

| Column | Type | Meaning |
| --- | --- | --- |
| id | UUID | PK |
| full_name | VARCHAR | Name |
| email | VARCHAR | Email |
| phone | VARCHAR | Phone |
| password_hash | TEXT | Hashed password (Argon2 or bcrypt) |
| role | ENUM | ADMIN, STAFF, DRIVER, CUSTOMER |
| is_active | BOOLEAN | Active flag |

### 3.2 `vehicles`

| Column | Type | Meaning |
| --- | --- | --- |
| id | UUID | PK |
| license_plate | VARCHAR | Plate |
| vehicle_type | VARCHAR | Type |
| seat_capacity | INT | Seats (29 / 35 / 45 initially) |
| brand | VARCHAR | Brand |
| manufacture_year | INT | Year |
| fuel_consumption | DECIMAL | L/100 km |
| status | ENUM | Available, Reserved, In Trip, Maintenance, Inactive |
| registration_expiry | DATE | Inspection expiry |
| insurance_expiry | DATE | Insurance expiry |
| current_odometer | DECIMAL | Odometer |

### 3.3 `drivers`

| Column | Type | Meaning |
| --- | --- | --- |
| id | UUID | PK |
| user_id | UUID | FK to `users` |
| license_number | VARCHAR | License number |
| license_class | VARCHAR | License class |
| license_expiry | DATE | Expiry |
| status | ENUM | Status (**values Unresolved**) |

### 3.4 `bookings`

| Column | Type | Meaning |
| --- | --- | --- |
| id | UUID | PK |
| customer_id | UUID | FK to `customers` |
| pickup_address | TEXT | Pickup |
| destination | TEXT | Destination |
| departure_time | TIMESTAMP | Departure |
| return_time | TIMESTAMP | Return / end |
| passenger_count | INT | Passengers |
| requested_seat_capacity | INT | Requested vehicle size |
| quoted_price | DECIMAL | Quoted price |
| confirmed_price | DECIMAL | Locked price |
| status | ENUM | Status (**values Unresolved**) |
| notes | TEXT | Notes / special requests |

BA also requires number of stops on the request; that may live on `trip_stops` and/or a **Recommended** `stop_count` on bookings.

### 3.5 `trips`

| Column | Type | Meaning |
| --- | --- | --- |
| id | UUID | PK |
| booking_id | UUID | FK to `bookings` |
| vehicle_id | UUID | Assigned vehicle |
| driver_id | UUID | Assigned driver |
| actual_start | TIMESTAMP | Actual start |
| actual_end | TIMESTAMP | Actual end |
| distance_km | DECIMAL | Distance |
| status | ENUM | Status (**values Unresolved**) |

### 3.6 `payments`

| Column | Type | Meaning |
| --- | --- | --- |
| id | UUID | PK |
| booking_id | UUID | FK to `bookings` |
| amount | DECIMAL | Amount |
| payment_method | VARCHAR | Cash / transfer |
| payment_type | VARCHAR | Deposit / payment |
| payment_date | TIMESTAMP | When paid |
| status | ENUM | Status (**values Unresolved**) |

### 3.7 `expenses`

| Column | Type | Meaning |
| --- | --- | --- |
| id | UUID | PK |
| trip_id | UUID | FK to `trips` |
| category | VARCHAR | Cost category |
| amount | DECIMAL | Amount |
| description | TEXT | Description |
| expense_date | DATE | Date |

**Confirmed cost categories (values, not necessarily a DB enum):** fuel; driver wage; tolls; meals/lodging; parking; allocated maintenance and depreciation; incidentals.

---

## 4. Recommended columns and incomplete tables

The BA lists `customers`, `trip_stops`, `schedules`, `price_rules`, `maintenance`, `notifications`, `reviews`, `ai_interactions` without column dictionaries. The following is a **Recommended** mapping from confirmed functions only. It is not an invented product module.

### 4.1 `customers` (Recommended columns)

| Column | Type | Rationale from BA |
| --- | --- | --- |
| id | UUID | PK |
| user_id | UUID NULL | Guest may have no account |
| full_name | VARCHAR | Booking + CRM |
| phone | VARCHAR | Required on request |
| email | VARCHAR NULL | Optional on request |
| loyalty_class | VARCHAR NULL | “Phân loại khách hàng thân thiết” |
| notes | TEXT NULL | CRM |

**Unresolved:** uniqueness of phone; merge of guest records.

### 4.2 `trip_stops` (Recommended columns)

| Column | Type | Rationale |
| --- | --- | --- |
| id | UUID | PK |
| trip_id | UUID | FK |
| stop_order | INT | Sequence |
| stop_type | VARCHAR | pickup / drop / intermediate |
| address | TEXT | Place |
| lat / lng | DECIMAL NULL | Map integration |
| planned_time | TIMESTAMP NULL | Planning |

Alternatively stops could hang off `bookings` before a trip exists. **OPEN Q3** (round-trip / when a trip exists). **RECOMMENDATION – PENDING APPROVAL:** one `trips` row per booking covering departure→return; stops belong to that trip after assignment. Until assignment, stop count may be stored on the booking.

### 4.3 `schedules` (Recommended columns)

| Column | Type | Rationale |
| --- | --- | --- |
| id | UUID | PK |
| vehicle_id | UUID | Resource |
| driver_id | UUID | Resource |
| trip_id | UUID NULL | Link to trip |
| booking_id | UUID NULL | Link to request/hold |
| start_time | TIMESTAMP | Occupancy window |
| end_time | TIMESTAMP | Occupancy window |
| status | VARCHAR | draft / confirmed / cancelled |
| include_deadhead | BOOLEAN | Travel to pickup / return |

**Confirmed need:** occupancy windows must include deadhead when required.  
**Confirmed need:** no overlapping **confirmed** occupancy for the same vehicle or driver.

**Recommended integrity (needs approval of implementation technique):**

- Exclusion constraint / `tstzrange` + GiST on confirmed vehicle rows.
- Same for confirmed driver rows.
- Draft AI schedules do not occupy the exclusive slot until human approval.

### 4.4 `price_rules` (Recommended columns)

| Column | Type | Rationale |
| --- | --- | --- |
| id | UUID | PK |
| vehicle_type or seat_capacity | VARCHAR / INT | Quote by requested type |
| rule_payload | JSONB or discrete columns | Formula **Unresolved Q5** |
| is_active | BOOLEAN | Table versioning |
| effective_from / effective_to | DATE | Optional validity |

The BA requires a configurable price table and recalculation from it. **OPEN Q5:** the formula is not in the BA. **RECOMMENDATION – PENDING APPROVAL:** persist rules as data; do not invent a tariff.

### 4.5 `maintenance` (Recommended columns)

| Column | Type | Rationale |
| --- | --- | --- |
| id | UUID | PK |
| vehicle_id | UUID | FK |
| maintenance_type | VARCHAR | Repair vs scheduled service |
| start_date / end_date | DATE or TIMESTAMP | Blocks dispatch |
| odometer | DECIMAL | History + km tracking |
| cost | NUMERIC | Allocatable cost |
| description | TEXT | History |
| next_due_date | DATE NULL | Admin warning |

### 4.6 `notifications` (Recommended columns)

| Column | Type | Rationale |
| --- | --- | --- |
| id | UUID | PK |
| user_id | UUID NULL | Recipient account |
| channel | VARCHAR | in-app / email / Zalo / SMS (**OPEN Q11**) |
| event_type | VARCHAR | The six BA events |
| payload | JSONB | Context |
| scheduled_at | TIMESTAMP | Reminder timing |
| sent_at | TIMESTAMP NULL | Delivery |
| status | VARCHAR | pending / sent / failed |

### 4.7 `reviews` (Recommended columns)

| Column | Type | Rationale |
| --- | --- | --- |
| id | UUID | PK |
| booking_id | UUID | After trip |
| customer_id | UUID | Author |
| driver_id | UUID NULL | Driver rating in M07 |
| rating | INT | Score **scale Unresolved** |
| comment | TEXT | Text |
| created_at | TIMESTAMP | Audit |

### 4.8 `ai_interactions` (Recommended columns)

| Column | Type | Rationale |
| --- | --- | --- |
| id | UUID | PK |
| user_id | UUID | Who chatted |
| channel | VARCHAR | text / voice / ocr / message |
| input_ref | TEXT | Prompt or file reference (no secrets) |
| parsed_payload | JSONB | Extracted fields |
| intent | VARCHAR | Chat vs parse-booking |
| result_summary | TEXT | Model explanation |
| created_draft_booking_id | UUID NULL | Draft link |
| created_at | TIMESTAMP | History |

Do not store provider API keys. Minimize storage of raw ID images if OCR is used (**Recommended** privacy).

### 4.9 Cross-cutting Recommended columns

For operational tables: `created_at`, `updated_at`, `created_by`.  
BA requires an audit of schedule, price, and payment changes. That may be columns plus a dedicated log (**see §6**).

---

## 5. Relationships (Confirmed intent + Recommended cardinalities)

```text
users 1 ── 0..1 drivers          (drivers.user_id)
users 1 ── 0..1 customers        (customers.user_id, nullable for guests)
customers 1 ── * bookings
bookings 1 ── * trips            (cardinality of legs Unresolved)
bookings 1 ── * payments
bookings 1 ── * reviews          (Recommended FK)
trips 1 ── * trip_stops
trips 1 ── * expenses
trips 0..1 ── 0..1 schedules     (or 1 trip : 1 schedule; Unresolved)
vehicles 1 ── * trips
vehicles 1 ── * schedules
vehicles 1 ── * maintenance
drivers 1 ── * trips
drivers 1 ── * schedules
price_rules  is referenced by pricing service, not necessarily FK from bookings
users 1 ── * notifications
users 1 ── * ai_interactions
```

**Important:** `quoted_price` / `confirmed_price` live on `bookings`. `payments.amount` is money collected. These must not be collapsed into one field.

**Consistency note:** `trips` and `schedules` can both carry `vehicle_id` / `driver_id`. That dual occupancy is **OPEN** (not specified as two writers in the BA). **RECOMMENDATION – PENDING APPROVAL:** `schedules` is the exclusive occupancy calendar (including deadhead); `trips` records execution. Confirmed overlap checks run on `schedules` inside a transaction.

---

## 6. Confirmed functions without a BA table

These needs are **Confirmed**; extra tables are **Recommended** only:

| Need | BA source | Recommended handling |
| --- | --- | --- |
| Vehicle images | M01 | `vehicle_images` or object storage + URL table |
| Repair history vs maintenance | M01 | May fit `maintenance` |
| Driver incident history | M07 | `incidents` or trip notes — **Q19** |
| Driver work calendar beyond trips | M07 | May fit `schedules` |
| Audit of schedule, price, payment | §8 | `audit_logs` |
| Lost-connection recovery | §8 | Application/outbox, not a BA table |
| GPS points | M05 P2 | Defer; do not add as v1 confirmed schema |
| `organizations` | §11 P3 | Defer |

---

## 7. Mermaid ER diagram

Solid boxes = confirmed tables. Column lists mix confirmed names and clearly marked recommended FKs.

```mermaid
erDiagram
  users {
    uuid id PK
    varchar full_name
    varchar email
    varchar phone
    text password_hash
    enum role
    boolean is_active
  }

  customers {
    uuid id PK
    uuid user_id FK
    varchar full_name
    varchar phone
    varchar email
  }

  vehicles {
    uuid id PK
    varchar license_plate
    varchar vehicle_type
    int seat_capacity
    varchar brand
    int manufacture_year
    decimal fuel_consumption
    enum status
    date registration_expiry
    date insurance_expiry
    decimal current_odometer
  }

  drivers {
    uuid id PK
    uuid user_id FK
    varchar license_number
    varchar license_class
    date license_expiry
    enum status
  }

  bookings {
    uuid id PK
    uuid customer_id FK
    text pickup_address
    text destination
    timestamp departure_time
    timestamp return_time
    int passenger_count
    int requested_seat_capacity
    decimal quoted_price
    decimal confirmed_price
    enum status
    text notes
  }

  trips {
    uuid id PK
    uuid booking_id FK
    uuid vehicle_id FK
    uuid driver_id FK
    timestamp actual_start
    timestamp actual_end
    decimal distance_km
    enum status
  }

  trip_stops {
    uuid id PK
    uuid trip_id FK
  }

  schedules {
    uuid id PK
    uuid vehicle_id FK
    uuid driver_id FK
    uuid trip_id FK
  }

  price_rules {
    uuid id PK
  }

  payments {
    uuid id PK
    uuid booking_id FK
    decimal amount
    varchar payment_method
    varchar payment_type
    timestamp payment_date
    enum status
  }

  expenses {
    uuid id PK
    uuid trip_id FK
    varchar category
    decimal amount
    text description
    date expense_date
  }

  maintenance {
    uuid id PK
    uuid vehicle_id FK
  }

  notifications {
    uuid id PK
  }

  reviews {
    uuid id PK
    uuid booking_id FK
  }

  ai_interactions {
    uuid id PK
    uuid user_id FK
  }

  users ||--o| drivers : "user_id"
  users ||--o| customers : "user_id"
  customers ||--o{ bookings : "customer_id"
  bookings ||--o{ trips : "booking_id"
  bookings ||--o{ payments : "booking_id"
  bookings ||--o{ reviews : "booking_id"
  trips ||--o{ trip_stops : "trip_id"
  trips ||--o{ expenses : "trip_id"
  vehicles ||--o{ trips : "vehicle_id"
  vehicles ||--o{ schedules : "vehicle_id"
  vehicles ||--o{ maintenance : "vehicle_id"
  drivers ||--o{ trips : "driver_id"
  drivers ||--o{ schedules : "driver_id"
  trips ||--o| schedules : "trip_id"
  users ||--o{ notifications : "recipient"
  users ||--o{ ai_interactions : "user_id"
```

---

## 8. Integrity rules to implement in the database (Confirmed behavior)

1. Unique `vehicles.license_plate` (**Recommended** uniqueness; BA manages plates).
2. `bookings.quoted_price` and `bookings.confirmed_price` are independent.
3. `payments` never created solely from an AI chat claim.
4. Confirmed `schedules` (or equivalent occupancy) for one vehicle must not overlap.
5. Confirmed occupancy for one driver must not overlap.
6. Vehicle in `Maintenance` or `Inactive` cannot take a new confirmed assignment.
7. Driver with expired license cannot take a new confirmed assignment.
8. Mutating operations are audited for schedule, price, and payment.
9. Financial rows are not physically deleted without a control process (**Recommended:** forbid DELETE; use reversing entries).

---

## 9. Enumerations still Unresolved

The BA names enums but does not list all values except vehicle status and user role.

| Enum | Confirmed values | Gap |
| --- | --- | --- |
| `users.role` | ADMIN, STAFF, DRIVER, CUSTOMER | — |
| `vehicles.status` | Available, Reserved, In Trip, Maintenance, Inactive | Transition rules |
| `drivers.status` | — | Not listed |
| `bookings.status` | Pending request implied; cancelled implied | Full set not listed |
| `trips.status` | Running implied; start/arrive/end implied | Full set not listed |
| `payments.status` | — | Not listed |

**RECOMMENDATION – PENDING APPROVAL (not BA text):** booking statuses `PENDING_REQUEST`, `QUOTED`, `CONFIRMED`, `CANCELLED`, `COMPLETED`.  
**RECOMMENDATION – PENDING APPROVAL (not BA text):** trip statuses `PLANNED`, `STARTED`, `ARRIVED_PICKUP`, `COMPLETED`, `INCIDENT`.

**Update 2026-12-28 (D-10, approved):** Charter `bookings.status` is `PENDING`, `QUOTED`, `CONFIRMED`, `COMPLETED`, `REJECTED` or `CANCELLED`, and `trips.status` also accepts `CANCELLED`. The backend service enforces this; there is no database CHECK and no migration. Rules: `BUSINESS_DECISION_MATRIX.md` §17.

Until approved, implementation must not treat the other names as BA law.

---

## 10. Mapping to ORM / migrations (Recommendation)

When implementation is approved: SQLAlchemy models + Alembic. One PostgreSQL schema. Exclusion constraints for overlaps are preferred over application-only checks, because the BA requires transaction-safe conflict prevention.

---

## 11. Enterprise addendum — organizations and tenant keys (2026-12-24, decision Q-01)

Migration `e1a2b3c4d5f6` (after `c5e7a9d1f3b4`):

- New table `organizations` (`id`, `code` unique, `name`, `is_active`, timestamps). The migration creates the organization `default` and assigns every existing row to it.
- New table `branches` (`organization_id`, `code` unique per organization, `name`, `address`, `phone`, `is_active`, timestamps).
- `organization_id UUID NOT NULL` (FK `organizations.id`, indexed) on the 15 business tables, plus `UNIQUE (organization_id, id)`.
- Composite foreign keys `(organization_id, <parent>_id) → <parent> (organization_id, id)` on 20 references: the database refuses a row that points at another organization's row. `audit_logs.actor_user_id` and `driver_applications.reviewed_by` (ON DELETE SET NULL) keep single-column keys.
- `vehicles.license_plate` and `drivers.license_number`: unique per organization instead of globally. `users.email` and the canonical phone index stay global (login identity).
- Query filtering and stamping of new rows: `backend/app/core/tenancy.py` (fail-closed). Row-Level Security is the second layer, added by migration `f2b3c4d5e6a7` (section 12).
- Downgrade removes the new tables and columns; it stops if two organizations share a plate or licence number.

Tables: 17 business tables + `alembic_version`.

## 12. Enterprise addendum — Row-Level Security (2026-12-24, decision Q-01)

Migration `f2b3c4d5e6a7` (after `e1a2b3c4d5f6`); definitions in `backend/app/db/rls.py`; operations in `docs/deployment/DATABASE_ROLES_RLS.md`.

- `ENABLE` and `FORCE ROW LEVEL SECURITY` on the 16 tables with `organization_id` and on `organizations`. One policy per table, `tenant_isolation`: `organization_id = app_current_org()` (`id = app_current_org()` on `organizations`) for both `USING` and `WITH CHECK`.
- `app_current_org()` reads the transaction-local setting `app.organization_id` and raises `42501` when it is not set: a missing context is an error, never an empty or full result.
- `SECURITY DEFINER` lookups with a fixed `search_path`, not executable by `PUBLIC`: `app_org_for_email(text)`, `app_org_for_user(uuid)`, `app_org_for_code(text)` (active organizations only). Each returns one UUID.
- Group role `bus_app_runtime` (`NOLOGIN NOBYPASSRLS`, no superuser): DML on the business tables; `audit_logs` `SELECT, INSERT` only; `organizations` `SELECT` and `UPDATE (name, updated_at)`; nothing on `alembic_version`; no `TRUNCATE`. The backend's login role is a member and owns nothing.
- Global unique keys that cross organizations: `users.email` and the canonical phone index. Under RLS a duplicate is detected by the constraint and returned as `409`.
- Downgrade drops the policies, functions and grants and disables RLS; no data changes; roles are kept.
