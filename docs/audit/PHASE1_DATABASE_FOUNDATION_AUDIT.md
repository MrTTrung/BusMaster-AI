# PHASE 1 - DATABASE FOUNDATION AUDIT (ANALYSIS ONLY)

Date: 2026-11-02  
Branch: feature/backend-foundation  
Base commit: 991f92e  
Constraints: Analysis only. No model/migration creation. No commits/pushes. Frontend untouched.

## 1) Files Read
- docs/DATABASE.md
- docs/ARCHITECTURE.md  
- docs/REQUIREMENTS.md
- docs/API_SPEC.md
- docs/DEVELOPMENT_ROADMAP.md
- backend/app/db/base.py (existing)
- backend/app/db/session.py (existing)
- backend/alembic/env.py (existing)
- backend/app/models/ (empty)
- backend/alembic/versions/ (empty)

## 2) Existing State (Backend)
- base.py: only `DeclarativeBase`
- session.py: engine, SessionLocal, get_db configured
- models/: empty directory
- alembic/env.py: imports Base.metadata but does not import any models
- alembic/versions/: empty (no revisions)
- PostgreSQL 18.6 running, SQLAlchemy connectivity verified

## 3) Approved Model Inventory (from docs/DATABASE.md)

### 3.1 CONFIRMED tables (15) from BA
Based strictly on DATABASE.md §2:

| # | Table | Status | Notes |
|---|-------|--------|-------|
| 1 | users | Confirmed | Login accounts, role enum (ADMIN,STAFF,DRIVER,CUSTOMER) |
| 2 | customers | Confirmed (table) | Columns partially specified as Recommended |
| 3 | vehicles | Confirmed | Status enum values given, license_plate, capacity, etc. |
| 4 | drivers | Confirmed | FK to users, license fields, status enum unresolved |
| 5 | bookings | Confirmed | Request/quote/lock flow, quoted_price/confirmed_price separate |
| 6 | trips | Confirmed | Execution, FK to bookings/vehicles/drivers |
| 7 | trip_stops | Confirmed (table) | Columns Recommended |
| 8 | schedules | Confirmed (table) | Occupancy calendar, critical for conflicts |
| 9 | price_rules | Confirmed (table) | Configurable pricing, formula unresolved (Q5) |
| 10 | payments | Confirmed | amount/payment_method/payment_type/status |
| 11 | expenses | Confirmed | Trip costs, categories listed |
| 12 | maintenance | Confirmed (table) | Vehicle maintenance/repair |
| 13 | notifications | Confirmed (table) | Reminder system (M08 gap noted) |
| 14 | reviews | Confirmed (table) | Post-trip reviews |
| 15 | ai_interactions | Confirmed | AI audit trail |

### 3.2 Detailed Column/Constraint Proposal (strictly from docs)

#### users
| Column | SQLAlchemy Type | Constraints | Notes |
|--------|-----------------|-------------|-------|
| id | UUID (as_uuid=True) | PK, default gen_random_uuid() | Confirmed |
| full_name | String/VARCHAR | NOT NULL | Confirmed |
| email | String/VARCHAR | NOT NULL/UNIQUE? (not specified) | Confirmed - recommend UNIQUE if used for login |
| phone | String/VARCHAR | NOT NULL? | Confirmed |
| password_hash | Text | NOT NULL | Argon2/bcrypt per security rules |
| role | Enum('ADMIN','STAFF','DRIVER','CUSTOMER') or VARCHAR+check | NOT NULL | Confirmed values |
| is_active | Boolean | NOT NULL, default True | Confirmed |

#### vehicles
| Column | SQLAlchemy Type | Constraints | Notes |
|--------|-----------------|-------------|-------|
| id | UUID | PK | Confirmed |
| license_plate | String/VARCHAR | UNIQUE (Recommended per §8) | Confirmed |
| vehicle_type | String/VARCHAR | NOT NULL | Confirmed |
| seat_capacity | Integer | NOT NULL (29/35/45 initial) | Confirmed |
| brand | String/VARCHAR | NOT NULL? | Confirmed |
| manufacture_year | Integer | NOT NULL? | Confirmed |
| fuel_consumption | Numeric(precision, scale) | NOT NULL? | Confirmed |
| status | Enum for 5 states | NOT NULL | Available,Reserved,In Trip,Maintenance,Inactive |
| registration_expiry | Date | NOT NULL? | Confirmed |
| insurance_expiry | Date | NOT NULL? | Confirmed |
| current_odometer | Numeric | NOT NULL? | Confirmed |

#### customers (Recommended columns per §4.1)
| Column | SQLAlchemy Type | Constraints | Notes |
|--------|-----------------|-------------|-------|
| id | UUID | PK | Recommended |
| user_id | UUID | FK(users.id), UNIQUE, NULLABLE | Guest may have no account |
| full_name | String/VARCHAR | NOT NULL | Recommended |
| phone | String/VARCHAR | NOT NULL | Recommended (uniqueness unresolved) |
| email | String/VARCHAR | NULLABLE | Recommended |
| loyalty_class | String/VARCHAR | NULLABLE | Recommended |
| notes | Text | NULLABLE | Recommended |

#### drivers
| Column | SQLAlchemy Type | Constraints | Notes |
|--------|-----------------|-------------|-------|
| id | UUID | PK | Confirmed |
| user_id | UUID | FK(users.id), UNIQUE, NOT NULL | Confirmed |
| license_number | String/VARCHAR | NOT NULL, UNIQUE? | Confirmed |
| license_class | String/VARCHAR | NOT NULL | Confirmed |
| license_expiry | Date | NOT NULL | Confirmed |
| status | Enum/VARCHAR | NOT NULL | **UNRESOLVED values** |

#### bookings
| Column | SQLAlchemy Type | Constraints | Notes |
|--------|-----------------|-------------|-------|
| id | UUID | PK | Confirmed |
| customer_id | UUID | FK(customers.id), NOT NULL | Confirmed |
| pickup_address | Text | NOT NULL | Confirmed |
| destination | Text | NOT NULL | Confirmed |
| departure_time | DateTime(timezone=True) | NOT NULL | Confirmed |
| return_time | DateTime(timezone=True) | NULLABLE | Confirmed |
| passenger_count | Integer | NOT NULL | Confirmed |
| requested_seat_capacity | Integer | NOT NULL | Confirmed |
| quoted_price | Numeric(12,0) or appropriate | NULLABLE? | Confirmed - separate from confirmed |
| confirmed_price | Numeric(12,0) | NULLABLE | Confirmed - separate from quoted |
| status | Enum/VARCHAR | NOT NULL | **UNRESOLVED full set** |
| notes | Text | NULLABLE | Confirmed |

#### trips
| Column | SQLAlchemy Type | Constraints | Notes |
|--------|-----------------|-------------|-------|
| id | UUID | PK | Confirmed |
| booking_id | UUID | FK(bookings.id), NOT NULL | Confirmed |
| vehicle_id | UUID | FK(vehicles.id), NOT NULL | Confirmed |
| driver_id | UUID | FK(drivers.id), NOT NULL | Confirmed |
| actual_start | DateTime(timezone=True) | NULLABLE | Confirmed |
| actual_end | DateTime(timezone=True) | NULLABLE | Confirmed |
| distance_km | Numeric | NULLABLE | Confirmed |
| status | Enum/VARCHAR | NOT NULL | **UNRESOLVED** |

#### payments
| Column | SQLAlchemy Type | Constraints | Notes |
|--------|-----------------|-------------|-------|
| id | UUID | PK | Confirmed |
| booking_id | UUID | FK(bookings.id), NOT NULL | Confirmed |
| amount | Numeric(12,0) | NOT NULL | Confirmed |
| payment_method | String/VARCHAR | NOT NULL | Cash/transfer per API_SPEC |
| payment_type | String/VARCHAR | NOT NULL | Deposit/payment |
| payment_date | DateTime(timezone=True) | NOT NULL | Confirmed |
| status | Enum/VARCHAR | NOT NULL | **UNRESOLVED** |

#### expenses
| Column | SQLAlchemy Type | Constraints | Notes |
|--------|-----------------|-------------|-------|
| id | UUID | PK | Confirmed |
| trip_id | UUID | FK(trips.id), NOT NULL | Confirmed |
| category | String/VARCHAR | NOT NULL | fuel, driver wage, tolls, meals/lodging, parking, maintenance/depreciation, incidentals |
| amount | Numeric(12,0) | NOT NULL | Confirmed |
| description | Text | NULLABLE | Confirmed |
| expense_date | Date | NOT NULL | Confirmed |

### 3.3 Recommended tables (need careful handling)
All per DATABASE.md §4 - include only if necessary, mark as recommended:

- **trip_stops** (FK to trips, stop_order, stop_type, address, lat/lng nullable, planned_time nullable)
- **schedules** (critical for conflict detection - vehicle_id, driver_id, trip_id nullable, booking_id nullable, start_time, end_time, status, include_deadhead). Needs exclusion constraints for confirmed overlaps.
- **price_rules** (vehicle_type/seat_capacity, rule_payload JSONB or columns, is_active, effective_from/to) - formula Q5 unresolved
- **maintenance** (vehicle_id FK, maintenance_type, start/end dates, odometer, cost Numeric, description, next_due_date)
- **notifications** (user_id nullable, channel, event_type, payload JSONB, scheduled_at, sent_at nullable, status)
- **reviews** (booking_id FK, customer_id FK, driver_id nullable FK, rating int, comment text, created_at)
- **ai_interactions** (user_id FK, channel, input_ref, parsed_payload JSONB, intent, result_summary, created_draft_booking_id nullable, created_at)

## 4) Unresolved Business Decisions (DO NOT INVENT)
From docs/DATABASE.md §9 and others:

| ID | Item | Status | Impact |
|---|------|--------|--------|
| Q2 | Guest identity/booking lookup (phone+code vs account) | Unresolved | customers.user_id nullable is recommended but lookup mechanism unclear |
| Q3 | Round-trip structure (one trips row vs separate) | Unresolved | Affects trip_stops/schedules relationship |
| Q4/Q9 | Status enumerations (bookings/trips/payments/drivers) | Unresolved | Cannot create enums yet - use VARCHAR with CHECK constraints or defer |
| Q5 | Price rule formula | Unresolved | price_rules structure unclear - keep flexible (JSONB recommended) |
| Q6 | Rest/buffer minutes between trips | Unresolved | Affects schedule conflict logic |
| Q8 | Deposit policy/percentages | Unresolved | payments.payment_type exists but policy unclear |
| Q10 | Map provider | Unresolved | No schema impact now |
| Q11 | Notification channels | Unresolved | notifications.channel flexible |
| Q12 | Hard delete vs Inactive for vehicles/finance | Unresolved | Finance deletion rules - use soft deletes/reversals |
| Q19 | Incident storage | Unresolved (P2) | Defer to later phase |

**Critical:** Do not create enums with assumed values. Consider using `sa.Enum()` only where values are confirmed (users.role confirmed; vehicles.status confirmed). For others, use VARCHAR with application-level validation until approved.

## 5) SQLAlchemy Model Dependencies & Circular Relationships
Analysis of relationships:

- users ←→ drivers (1:0..1) - need careful FK direction
- users ←→ customers (1:0..1, customer.user_id nullable for guests)
- customers → bookings (1:N)
- bookings → trips (1:N per BA)
- bookings → payments (1:N), → reviews (1:N recommended)
- trips → trip_stops (1:N), → expenses (1:N)
- trips ←→ schedules (0..1:0..1 noted as unresolved in §5)
- vehicles/drivers → trips and → schedules
- users → notifications, → ai_interactions

**Potential circular issues:**
- If using backrefs without careful configuration, need to ensure foreign keys don't create cycles
- schedules can reference both booking_id and trip_id (nullable) - be careful with relationships
- Recommend using `lazy='selectin'` or explicit joins, avoid bidirectional circular dependencies
- Use `ForeignKey` with `ondelete` considerations per business rules

## 6) Alembic Model Import Strategy
Current alembic/env.py:
```python
from app.db.base import Base
# import models here when created
target_metadata = Base.metadata
```

**Recommended approach:**
1. Create `backend/app/models/__init__.py` that imports all model classes
2. Import `app.models` in `alembic/env.py` before using `Base.metadata`
3. Each model file should import Base from `app.db.base`
4. Use absolute imports

Example pattern:
```python
# app/models/__init__.py
from app.models.user import User
from app.models.vehicle import Vehicle
# ... all models

# alembic/env.py
from app.db.base import Base
import app.models  # ensures all models registered
target_metadata = Base.metadata
```

This ensures Alembic's autogenerate sees all tables.

## 7) Required Dependencies & Configuration
**Current dependencies (requirements.txt):** Look adequate (SQLAlchemy 2.0.36, Alembic 1.14.0, psycopg 3.2.3, pydantic-settings)

**Potential additions to consider (NOT required for foundation):**
- `uuid` extensions in PostgreSQL (gen_random_uuid() available in pgcrypto or built-in in PG13+)
- For exclusion constraints on schedules: need `btree_gist` extension - but this is advanced, not needed for initial model creation

**Configuration:** DATABASE_URL already configured. No changes needed now.

## 8) Proposed Implementation Order (for future approval)
Based on dependencies:

1. **users** (base auth, no deps)
2. **customers** (depends on users)
3. **vehicles** (standalone)
4. **drivers** (depends on users)
5. **bookings** (depends on customers)
6. **trips** (depends on bookings, vehicles, drivers)
7. **payments** (depends on bookings)
8. **expenses** (depends on trips)
9. **trip_stops** (depends on trips) - recommended
10. **schedules** (depends on vehicles, drivers, trips, bookings) - critical
11. **price_rules** (standalone) - recommended
12. **maintenance** (depends on vehicles) - recommended
13. **notifications** (depends on users) - recommended
14. **reviews** (depends on bookings, customers, drivers) - recommended
15. **ai_interactions** (depends on users) - confirmed

## 9) Migration Preparation Checklist
- [ ] Create all model files with Base inheritance
- [ ] Create app/models/__init__.py importing all models
- [ ] Update alembic/env.py to import app.models
- [ ] Decide enum strategy (use only confirmed enums, VARCHAR for others)
- [ ] Add proper indexes (license_plate unique, foreign keys, common lookups)
- [ ] Add timestamps (created_at/updated_at) where appropriate per §4.9
- [ ] Use Numeric for all money fields
- [ ] Use UUID with as_uuid=True, consider server_default=func.gen_random_uuid()
- [ ] Configure relationships with proper back_populates
- [ ] Test autogenerate before applying

## 10) Risks & Recommendations
**Risks:**
- Creating enums prematurely for unresolved statuses could lock schema
- Circular relationships between trips/schedules need careful handling
- Money precision - must use Numeric, not Float
- Guest customers (user_id nullable) complicate relationships

**Recommendations:**
- Start with confirmed core models first (users, vehicles, drivers, customers, bookings)
- Use VARCHAR for unresolved enum fields with comments, or sa.Enum with create_type=False initially
- Add `__tablename__` explicitly
- Use `ondelete` appropriately
- Don't add exclusion constraints in first migration - complex, can add later
- Follow exact table/column names from docs where specified

## Files Read/Modified
**Read:** docs/DATABASE.md, docs/ARCHITECTURE.md, docs/REQUIREMENTS.md, docs/API_SPEC.md, docs/DEVELOPMENT_ROADMAP.md, backend/app/db/base.py, backend/app/db/session.py, backend/alembic/env.py, backend/app/models/ (empty listing), backend/alembic/versions/ (empty listing)
**Created:** docs/audit/PHASE1_DATABASE_FOUNDATION_AUDIT.md
**Modified:** None

## Confirmation
- No database changes made
- No migrations created/run
- No commits/pushes
- No frontend modifications
- Analysis only as requested
- Branch unchanged (feature/backend-foundation)
