# AI Smart Bus — Software Requirements Specification

**Status:** Draft for approval  
**Git home:** `analysis` (Q18 decided — analysis documents do not belong on `develop`)  
**Source of truth:** `docs/BUSINESS_ANALYSIS.md`  
**Related:** `AGENTS.md`  
**Scope of this document:** Confirmed requirements, technical recommendations, and unresolved questions. This document does not authorize implementation.

**Requirement classification**

| Label | Meaning |
| --- | --- |
| **Confirmed** | Stated in `BUSINESS_ANALYSIS.md` or in the critical business rules in `AGENTS.md` |
| **Recommended** | Technical or delivery suggestion derived from confirmed needs; not a new business rule |
| **Unresolved** | Present in the BA as incomplete, implicit, or conflicting; needs owner approval |

This document does **not** invent business rules that are absent from the BA.

---

## 1. Project objectives

### 1.1 Product statement (Confirmed)

Build an **AI-powered Bus Booking and Fleet Management Platform**: one system for booking, schedule operations, vehicles, drivers, customers, costs, and an AI assistant.

### 1.2 Problems the product must solve (Confirmed)

1. Customers can request a vehicle online, 24/7.
2. The owner can manage the full schedule of **1–3 vehicles**.
3. AI supports intake from **text, voice, photo, and messages**.
4. The system calculates rental price, costs, and profit per trip.
5. The system reminds schedules, prevents vehicle conflicts, and helps drivers complete trips.

### 1.3 First commercial context (Confirmed)

The first version is for a small family/operator fleet (1–3 buses). Later, the BA describes a possible SaaS expansion to multiple operators. Multi-tenant SaaS is **out of first-version scope** (priority P3).

---

## 2. Scope

### 2.1 In scope — first product (Confirmed, prioritized)

Ten functional modules are proposed:

| ID | Module | First-version priority (BA §7.1) |
| --- | --- | --- |
| M01 | Vehicle management | P0 |
| M02 | Online customer booking | P0 |
| M03 | Scheduling and dispatch | P0 (conflict check and pricing also P0) |
| M04 | AI Assistant | P1 for text intake and reminders; P2 for OCR and voice |
| M05 | Maps and routing | P1; live GPS is P2 |
| M06 | Finance | P1 |
| M07 | Driver management | P0 (core driver records with vehicles/schedules) |
| M08 | Notifications / reminders | P1 — **OPEN Q1:** BA converted text has no Module 08 heading; reminder events still appear. Treating this as “Module 08” is a **RECOMMENDATION – PENDING APPROVAL**, not a new module. |
| M09 | Customer CRM | P1 |
| M10 | Dashboard and reports | P1 (basic operational views needed earlier as **Recommended**) |

Vehicle types in scope (Confirmed):

- 29-seat
- 35-seat
- 45-seat
- Other types may be added later (Confirmed as future, not first-type lock-in)

Vehicle master data also includes license plate, driver assignment context, inspection, insurance, and maintenance (Confirmed).

### 2.2 Three UI areas (Confirmed)

1. **Admin dashboard** — fleet operations.
2. **Customer booking website** — public request and order lookup.
3. **Driver app** — essential trip actions only. BA places **Driver PWA** at P2.

### 2.3 Explicitly out of first-version scope (Confirmed)

| Item | BA position |
| --- | --- |
| Dedicated GPS hardware | Not required for MVP; budget note says do not invest yet |
| Multi-operator SaaS / `organizations` | P3 commercial direction |
| Predictive maintenance | P3 |
| Revenue forecasting | P2 |
| Complex dispatch optimization | Not required for 1–3 vehicles; design should remain extensible |

### 2.4 Technology direction (Confirmed as architecture proposal, pending implementation approval)

| Layer | Direction |
| --- | --- |
| Frontend | React + TypeScript |
| UI | Tailwind CSS + shadcn/ui |
| Backend | Python + FastAPI |
| Database | PostgreSQL |
| ORM | SQLAlchemy |
| Migrations | Alembic |
| AI | LLM API |
| OCR | Vision API / OCR |
| Speech | Speech-to-Text |
| Maps | Google Maps / VietMap (choice unresolved) |
| Deployment | Docker |
| CI/CD | GitHub Actions |
| Architecture style | Modular monolith for v1; not microservices |

`AGENTS.md` forbids installing packages or implementing technologies **before architecture approval**.

---

## 3. User roles and permissions

### 3.1 Roles (Confirmed)

| Role | BA name | Duties |
| --- | --- | --- |
| Admin | Admin | Full management |
| Customer | Khách hàng | Find vehicles, send requests, book, track orders |
| Operations staff | Nhân viên điều hành | Manage orders, vehicle calendar, quotations |
| Driver | Tài xế | View schedule, receive trips, update status |

BA note: at current scale, one person may act as both Admin and operations staff. The system **should still implement role-based access from the start** (Confirmed).

User account `role` enum in the BA data model: `ADMIN`, `STAFF`, `DRIVER`, `CUSTOMER` (Confirmed).

Guests: customers **do not need an account** to submit a booking request (Confirmed).

### 3.2 Permission matrix (Confirmed where marked; remaining cells Recommended)

| Capability | Guest | Customer | Driver | Staff | Admin |
| --- | --- | --- | --- | --- | --- |
| Submit booking request | Yes (Confirmed) | Yes (Confirmed) | No (Recommended) | Yes for assisted entry (Recommended) | Yes (Confirmed) |
| View own bookings only | Lookup by order (Confirmed need) | Yes (Confirmed) | No | No | No |
| View assigned trips only | No | No | Yes (Confirmed) | No | No |
| View all bookings / trips / vehicles | No | No | No | Yes (Confirmed operations) | Yes (Confirmed) |
| Confirm / reject booking, lock price | No | Confirm after owner quote (Confirmed) | No | Yes (Confirmed) | Yes (Confirmed) |
| Assign vehicle / driver, change schedule | No | No | No | Yes (Confirmed) | Yes (Confirmed) |
| Record payment / deposit / debt | No | No | No | Yes (Recommended for staff) | Yes (Confirmed finance) |
| AI create draft booking / schedule | No | Unresolved | No | Yes with approval (Confirmed) | Yes with approval (Confirmed) |
| AI auto-confirm schedule, cancel booking, or take payment | Forbidden for all AI paths (Confirmed) | Forbidden | Forbidden | Forbidden | Forbidden |
| Manage users and roles | No | No | No | Unresolved | Yes (Confirmed full control) |
| View customer phone / address | No public display (Confirmed) | Own data | Need-to-operate for assigned trip (Confirmed “view customer info”) | Internal operations | Internal operations |
| Delete financial records already posted | No | No | No | No without control process (Confirmed) | Only with control process (Confirmed) |

### 3.3 Critical access rules (Confirmed)

- Passwords hashed with Argon2 or bcrypt.
- Role-based permissions for Admin, staff, driver, and customer.
- Customers see only their own orders.
- Drivers see only assigned trips.
- Customer phone numbers and addresses must not be published publicly.
- AI may only read and perform actions it is authorized for.

---

## 4. Functional requirements

IDs use `FR-Mx-nn`. All items below are **Confirmed** unless labeled otherwise.

### 4.1 M01 — Vehicle management

- FR-M01-01 Add, edit, delete, and view vehicle information.
- FR-M01-02 Manage license plate and seat count.
- FR-M01-03 Manage vehicle images.
- FR-M01-04 Manage operating status.
- FR-M01-05 Track repair history.
- FR-M01-06 Track inspection (đăng kiểm) and insurance.
- FR-M01-07 Track odometer / operating kilometers.

**Vehicle status (Confirmed)**

| Status | Meaning |
| --- | --- |
| Available | Ready |
| Reserved | Already scheduled |
| In Trip | Currently on a trip |
| Maintenance | In maintenance |
| Inactive | Out of service |

**Unresolved:** whether “delete” is a hard delete or a transition to Inactive; BA lists both delete and Inactive.

### 4.2 M02 — Online customer booking

Required request fields (Confirmed):

- Full name
- Phone
- Email (optional)
- Pickup point
- Destination
- Departure date/time
- End date/time
- Passenger count
- Desired vehicle type
- Number of stops
- Special requests

Booking process (Confirmed):

1. Customer opens the website.
2. Selects vehicle type and enters itinerary.
3. System checks vehicle, time, and capacity.
4. Estimate a quote and create the request (BA: “AI hỗ trợ báo giá”).
5. Admin confirms: checks calendar and locks price.
6. Customer confirms the booking and receives status.
7. Trip completion: payment update and review.

**Hard rule (Confirmed):** the first online booking flow is a **pending request**. The system must **not** auto-commit vehicle availability or a final price before the owner/admin approves.

**Priority tension (Confirmed in BA, not invented):** M02 step 4 mentions AI-supported quoting, while §7.1 places AI intake at P1 and “tính giá” at P0. **RECOMMENDATION – PENDING APPROVAL:** Phase 1 (P0) uses `POST /api/pricing/estimate` from `price_rules` without requiring the LLM; Phase 2 (P1) adds AI-assisted extract-and-reprice. The public request remains pending in both phases.

Customer site pages (Confirmed): home, service intro, vehicle list, booking, order lookup, policy, contact. Prominent call and Zalo buttons are required so older customers can still book easily.

### 4.3 M03 — Scheduling and dispatch

- Calendar by day, week, month.
- Filter by license plate.
- Filter by driver.
- Show trips currently running.
- Warn on schedule conflicts.
- Check rest time between trips.
- Auto-suggest a suitable vehicle.
- Assign a driver to a trip.
- Cancel or reschedule.

Dispatch rules (Confirmed):

1. Vehicle must have enough capacity.
2. Vehicle must not overlap another trip in time.
3. Vehicle must not be in maintenance.
4. Driver must have a valid, unexpired license of a suitable class.
5. Driver must not have an overlapping assignment.
6. Planning must include travel time to the pickup point and return if needed.

**Hard rules (Confirmed / AGENTS.md):**

- Prevent vehicle scheduling conflicts.
- Prevent driver scheduling conflicts.
- Vehicle assignment conflict checks must run inside a database transaction so two operators cannot book the same vehicle at the same time.
- AI-generated schedules are suggestions and require human approval.
- AI must not autonomously modify confirmed schedules.

Algorithm complexity: not required to be sophisticated for 1–3 vehicles; the design should remain extensible (Confirmed).

**OPEN Q6:** numeric rest-time minimum between trips is not specified. **RECOMMENDATION – PENDING APPROVAL:** store a configurable gap (minutes); do not hard-code a business duration.

### 4.4 M04 — AI Assistant

Four intake channels (Confirmed):

| Channel | Technology |
| --- | --- |
| Text | LLM |
| Voice | Speech-to-Text |
| Photo of a paper booking | OCR + Vision |
| Message content | LLM + field extraction |

After extraction, AI must (Confirmed):

- Check missing fields.
- Check vehicle calendar.
- Suggest a vehicle.
- Recalculate quote from the price table.
- Show a preview.
- Wait for Admin confirmation.

Example Q&A the AI may answer (Confirmed):

- Which vehicles run today?
- Is the 45-seat bus free tomorrow?
- What is this month’s revenue?
- Which trips are unpaid?
- Which vehicles are due for maintenance?

**Hard AI rules (Confirmed):**

- AI must not access the database directly.
- AI only uses authorized business tools.
- AI must not autonomously edit confirmed schedules.
- AI must not autonomously cancel bookings.
- AI must not collect payment or mark payment successful merely because it was told the customer paid.
- Creating a trip via AI produces a **draft** pending confirmation.

Priority: text intake P1; OCR and voice P2 (Confirmed).

### 4.5 M05 — Maps and routing

- Place search.
- Pick pickup/drop-off points.
- Display route.
- Distance calculation.
- Travel-time estimate.
- Add stops.
- Account for outbound and return.
- Fuel estimate.

Two modes (Confirmed):

1. **Planning:** Admin sees route, distance, and estimated time.
2. **Tracking:** driver shares GPS from the phone so the owner can see position while the trip is running.

BA warning (Confirmed): live GPS needs location permission, background handling, and a privacy policy. Map integration alone does **not** equal live tracking. GPS tracking is P2; dedicated GPS devices are not in MVP.

### 4.6 M06 — Finance

- Trip quotation.
- Revenue management.
- Cost management.
- Accounts receivable / debt.
- Deposit management.
- Payment management.
- Profit reporting.

Cost categories (Confirmed): fuel; driver wage; tolls; meals/lodging; parking; allocated maintenance and depreciation; incidental costs.

**Hard finance rules (Confirmed):**

- Distinguish **quoted price**, **confirmed (locked) price**, and **amount actually collected**.
- AI cannot authorize payments.
- Successful payment must not be recorded only because AI said the customer paid.
- Posted financial data must not be deleted without a control process.

Currency: store VND using exact numeric types, not floating point (Confirmed).

**OPEN:** price-table formula (**Q5**), deposit policy (**Q8**), and payment-gateway vs manual recording (**Q7**). No tariff or deposit percentage is defined in the BA — do not invent one.

### 4.7 M07 — Driver management

- Driver profile.
- Phone number.
- License class.
- License expiry.
- Work schedule.
- Trip count.
- Compensation.
- Incident history.
- Customer ratings.

Driver app essential functions (Confirmed; PWA at P2):

- Login.
- Upcoming trips.
- Customer information for the assigned trip.
- Open map.
- Confirm trip start.
- Update arrived at pickup.
- End trip.
- Report incident.

Do not put administration features in the driver app (Confirmed).

### 4.8 Notifications and reminders

The BA table of reminder events appears after Module 07 and before Module 09. Module 08 heading is missing in the converted document (**OPEN Q1**). Reminder *behavior* below is still **Confirmed**; numbering it as “M08” is a **RECOMMENDATION – PENDING APPROVAL**.

| When | What |
| --- | --- |
| New request | Notify Admin |
| 1 day before trip | Remind driver |
| 2 hours before trip | Remind vehicle check |
| Customer not yet paid | Debt reminder |
| Vehicle due for maintenance | Warn Admin |
| Inspection nearly expired | Warn Admin |

Channels (Confirmed as *options*, not all mandatory): in-app, email, Zalo, or SMS depending on integration capability. **OPEN:** which channels ship in v1. **RECOMMENDATION – PENDING APPROVAL:** in-app + email first; Zalo/SMS when integration exists. Priority P1 for reminders.

### 4.9 M09 — CRM

- Customer information.
- Booking history.
- Completed trip count.
- Total amount spent.
- Debt.
- Reviews.
- Loyalty classification.
- AI may suggest customers who need care and propose promotions (**Confirmed capability; rules Unresolved**).

### 4.10 M10 — Dashboard and reports

KPIs (Confirmed):

- Total vehicles
- Vehicles idle
- Vehicles running
- Trips today
- Orders pending confirmation
- Revenue day/month
- Total cost
- Profit
- Debt
- Vehicle utilization

Admin menu (Confirmed): Dashboard, Vehicles, Drivers, Bookings, Schedule, Map, Customers, Finance, AI Assistant, Reports, Settings.

---

## 5. Non-functional requirements

### 5.1 Security and privacy (Confirmed)

- Hash passwords with Argon2 or bcrypt.
- Authenticate mutating APIs; check permissions; write operation logs.
- Do not store API keys in source code.
- Obtain appropriate consent when collecting GPS.
- Do not publicly expose customer phone or address.

### 5.2 Reliability and operations (Confirmed)

- Periodic PostgreSQL backup.
- Recovery mechanism when connectivity is lost.
- Audit log for changes to vehicle schedule, prices, and payments.

### 5.3 Integrity / business correctness (Confirmed)

- One vehicle must not be assigned to two overlapping trips.
- A vehicle must not be given to an unqualified driver.
- Bookings must not auto-confirm without approval.
- Assignment conflict checks in a DB transaction.

### 5.4 Availability for customers (Confirmed)

- Online request 24/7.

### 5.5 Localization and money (Confirmed / Recommended)

- Vietnamese-language AI assistant is the stated AI reason in the BA (**Confirmed** intent).
- Money in VND with exact numeric storage (**Confirmed**).
- Time zone and official UI language pack are **Unresolved**.

### 5.6 Scale (Confirmed)

- Designed for 1–3 vehicles first; data model and APIs should not block later growth or multi-operator SaaS (P3).

### 5.7 Budget envelope (Confirmed as planning guidance, not a vendor quote)

Trial budget on the order of 1–3 million VND, using free tiers and AI usage caps. Hosting, DB, AI API, maps, domain, and notifications have indicative monthly/yearly ranges in BA §10. Development labor is excluded.

---

## 6. Constraints and critical business rules

These rules override feature convenience:

1. AI-generated schedules are suggestions and require human approval.
2. AI must not autonomously modify confirmed schedules.
3. AI must not autonomously cancel bookings.
4. AI must not authorize payments.
5. Prevent vehicle scheduling conflicts.
6. Prevent driver scheduling conflicts.
7. Enforce role-based permissions.
8. Online booking starts as a request awaiting confirmation.
9. Quoted price, locked price, and collected amount are distinct.
10. Posted financial records are not deleted without a control process.

---

## 7. Traceability to BA sections

| Topic | BA section |
| --- | --- |
| Objectives, users, vehicle scope | §1 |
| Functional modules | §2 |
| Database | §3 |
| Architecture | §4 |
| API | §5 |
| UI areas | §6 |
| Priority | §7.1 |
| Security | §8 |
| Acceptance | §9 |
| Budget | §10 |
| SaaS direction | §11 |

---

## 8. Unresolved requirements requiring approval

Do not treat any row below as a business rule. Suggestions are **RECOMMENDATION – PENDING APPROVAL** only.

### 8.1 Decided

| ID | Decision |
| --- | --- |
| Q18 | Analysis documents live on **`analysis`**. Application implementation lives on **`develop`**. |

### 8.2 OPEN (must not be silently closed)

| ID | Question | Why it blocks or shapes design | RECOMMENDATION – PENDING APPROVAL |
| --- | --- | --- | --- |
| Q1 | Is missing “Module 08” the Notifications module? | No new module may be invented | Treat the existing reminder table as that module’s content |
| Q2 | Guest identity and booking lookup: match by phone? `customers` without `users`? | Booking and CRM model | Customer row without user; lookup via phone + booking code |
| Q3 | Round-trip: one `trips` row or separate outbound/return trips? | Trip, schedule, cost, GPS | One `trips` row covering departure→return until proven insufficient |
| Q5 | Price rule formula (per km, per day, per seat type, waiting time) | Quotation engine | **None.** Owner must supply the table; no invented tariff |
| Q6 | Minimum rest / buffer minutes between trips | Conflict engine | Configurable minutes; no hard-coded duration |
| Q8 | Deposit policy | Finance and confirmation | Persist `payment_type=deposit`; percentages wait for owner |
| Q9 | Cancellation / reschedule policy and who may cancel | Booking workflow | Staff/Admin cancel in P0; customer self-cancel unspecified |
| Q10 | Map provider: Google Maps vs VietMap | Cost and implementation | Keep a maps facade; pick vendor before Phase 2 |
| Q11 | Notification channels for v1 | P1 reminders | In-app + email first; Zalo/SMS when integrated |

### 8.3 Also OPEN (lower urgency, still not invented)

| ID | Question | RECOMMENDATION – PENDING APPROVAL |
| --- | --- | --- |
| Q4 | Booking / trip / payment / driver status enumerations | See recommended names in `DATABASE.md` §9 — not BA law |
| Q7 | Manual cash/transfer vs payment gateway in v1 | Manual recording in P0–P1 (BA lists cash/transfer) |
| Q12 | Hard delete vs Inactive for vehicles; finance deletes | Vehicles → Inactive; finance → no DELETE |
| Q13 | Customer accounts in v1 vs guest + lookup | Guest remains first-class; accounts optional |
| Q14 | Driver “receive trip” = acknowledge vs accept/reject | Acknowledge in P2; no marketplace reject unless specified |
| Q15 | Loyalty / promotion rules for CRM AI suggestions | Store class field; no auto-applied discounts |
| Q16 | Fuel estimate method | `fuel_consumption` × map distance only if owner agrees |
| Q17 | Depreciation allocation | Owner formula; else manual expense line |
| Q19 | Incident storage | Trip-linked records in P2 |
| Q20 | Vehicle images storage | Object storage + URLs in Phase 1 |

---

## 9. What this document does not do

- It does not add modules beyond the BA.
- It does not choose a vendor for LLM, OCR, STT, or maps.
- It does not authorize writing application code, installing packages, or creating frontend/backend modules.
