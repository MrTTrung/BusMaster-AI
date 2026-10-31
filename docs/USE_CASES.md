# AI Smart Bus — Use Cases and Business Workflows

**Status:** Draft for approval  
**Git home:** `analysis` (Q18 decided)  
**Source:** `docs/BUSINESS_ANALYSIS.md`  
**Companion:** `docs/REQUIREMENTS.md`

**Classification:** **Confirmed** = stated in the BA; **Recommended** = derived sequence that does not add rules; **Unresolved** = needs approval.

Actors: Guest, Customer, Admin, Operations Staff, Driver, AI Assistant (tool user, not an autonomous actor), System.

The AI Assistant is never an independent authority. Every write that affects confirmed schedule, cancellation, or payment stops for a human.

---

## 1. Use-case catalog

| ID | Name | Primary actor | Priority | Source |
| --- | --- | --- | --- | --- |
| UC-01 | Submit booking request (no account) | Guest | P0 | M02 |
| UC-02 | Submit booking request (logged in) | Customer | P0 | M02 |
| UC-03 | Look up booking status | Guest / Customer | P0 | M02 |
| UC-04 | Check vehicle/time/capacity | System | P0 | M02, M03 |
| UC-05 | Estimate price | System / AI | P0 | M02, M06 |
| UC-06 | Admin/staff review request, calendar, lock price | Admin / Staff | P0 | M02, M03 |
| UC-07 | Customer confirm booking after quote | Customer | P0 | M02 |
| UC-08 | Assign vehicle and driver | Admin / Staff | P0 | M03 |
| UC-09 | Detect schedule conflict | System | P0 | M03 |
| UC-10 | Suggest suitable vehicle | System / AI | P0 / P1 | M03, M04 |
| UC-11 | Cancel or reschedule | Admin / Staff | P0 | M03 |
| UC-12 | Manage vehicles | Admin / Staff | P0 | M01 |
| UC-13 | Manage drivers | Admin / Staff | P0 | M07 |
| UC-14 | View calendar (day/week/month) | Admin / Staff | P0 | M03 |
| UC-15 | Filter calendar by plate or driver | Admin / Staff | P0 | M03 |
| UC-16 | View running trips | Admin / Staff | P0 | M03 |
| UC-17 | AI parse booking from text | Admin / Staff | P1 | M04 |
| UC-18 | AI parse booking from message | Admin / Staff | P1 | M04 |
| UC-19 | AI Q&A on operations data | Admin / Staff | P1 | M04 |
| UC-20 | Admin approve AI draft | Admin | P1 | M04 |
| UC-21 | Plan route, distance, time, fuel | Admin / Staff | P1 | M05 |
| UC-22 | Record quotation, payment, deposit, debt | Admin / Staff | P1 | M06 |
| UC-23 | Record trip expenses | Admin / Staff | P1 | M06 |
| UC-24 | View profit / revenue / cost reports | Admin | P1 | M06, M10 |
| UC-25 | CRM view customer history | Admin / Staff | P1 | M09 |
| UC-26 | AI suggest customers to care for | Admin | P1 | M09 |
| UC-27 | Send configured reminders | System | P1 | Notifications |
| UC-28 | Operational dashboard | Admin / Staff | P1 | M10 |
| UC-29 | Customer review after trip | Customer | P1 | M02, M09 |
| UC-30 | AI parse paper booking (OCR) | Admin / Staff | P2 | M04 |
| UC-31 | AI parse voice | Admin / Staff | P2 | M04 |
| UC-32 | Driver login and view upcoming trips | Driver | P2 | M07 / Driver PWA |
| UC-33 | Driver start / arrive / complete trip | Driver | P2 | Driver app |
| UC-34 | Driver report incident | Driver | P2 | Driver app |
| UC-35 | Driver share GPS during trip | Driver | P2 | M05 |
| UC-36 | Owner view live trip position | Admin | P2 | M05 |
| UC-37 | Call or Zalo from customer site | Guest | P0 (channel) | M02 |
| UC-38 | Manage inspection, insurance, maintenance | Admin / Staff | P0 / P1 | M01 |
| UC-39 | Warn inspection / maintenance due | System | P1 | Notifications, M10 |

Use cases **not** in the BA (must not be built as if required): payment-gateway checkout, multi-tenant org switcher, predictive maintenance, SaaS billing.

---

## 2. Main business workflows

### 2.1 Online booking to completed trip (Confirmed)

```mermaid
flowchart TD
  A[Customer opens website] --> B[Select vehicle type and enter itinerary]
  B --> C[System checks vehicle, time, capacity]
  C --> D[Estimated quote and request created - P0 rules engine; P1 may add AI]
  D --> E[Request stored as pending - no vehicle or price commitment]
  E --> F[Admin checks calendar and locks price]
  F --> G{Admin decision}
  G -->|Reject or need change| H[Customer notified - OPEN notification channel]
  G -->|Quote ready| I[Customer confirms booking]
  I --> J[Staff assign vehicle and driver with conflict checks]
  J --> K[Reminders fire per schedule]
  K --> L[Driver executes trip and updates status]
  L --> M[Update payment and customer review]
```

**Confirmed constraints**

- Step D/E must not auto-commit a vehicle or a final price.
- Step F is human. AI may prepare a draft only.
- Payment at M is recorded by authorized humans/system payment APIs, never by AI assertion.

### 2.2 Assisted / AI intake (Confirmed)

Example input from BA:  
“Ngày 5/11 có khách thuê xe 45 chỗ đi Hà Nội, đón ở Thái Nguyên lúc 6 giờ sáng, về lúc 18 giờ, giá dự kiến 7 triệu.”

```mermaid
flowchart TD
  A[Text, message, later voice or photo] --> B[AI extracts fields]
  B --> C[Check missing information]
  C --> D[Check vehicle calendar]
  D --> E[Suggest vehicle]
  E --> F[Recalculate quote from price table]
  F --> G[Show preview draft]
  G --> H[Wait for Admin confirmation]
  H --> I{Admin confirms?}
  I -->|No| J[Draft remains unconfirmed]
  I -->|Yes| K[Booking / schedule records updated by backend]
```

AI must call backend tools; it must not write PostgreSQL itself.

### 2.3 Dispatch and conflict prevention (Confirmed)

```mermaid
flowchart TD
  A[Assign or suggest vehicle and driver] --> B{Capacity enough?}
  B -->|No| X[Reject assignment]
  B -->|Yes| C{Vehicle in maintenance?}
  C -->|Yes| X
  C -->|No| D{Vehicle time overlap?}
  D -->|Yes| X
  D -->|No| E{Driver license valid and suitable?}
  E -->|No| X
  E -->|Yes| F{Driver time overlap?}
  F -->|Yes| X
  F -->|No| G[Include travel to pickup and return if needed]
  G --> H[Commit inside DB transaction]
```

Rest time between trips must be considered (Confirmed). Duration is **OPEN Q6**. **RECOMMENDATION – PENDING APPROVAL:** configurable minutes.

### 2.4 Finance close of a trip (Confirmed)

```mermaid
flowchart LR
  Q[Quoted price] --> C[Confirmed / locked price]
  C --> P[Payments: deposit and/or settlement]
  E[Expenses by category] --> PR[Profit = collected revenue - costs]
  P --> PR
  P --> D[Debt if collected less than locked price]
```

The three price/money layers must remain distinct. Using **collected** revenue minus costs for profit is a **RECOMMENDATION – PENDING APPROVAL** (BA requires a profit report and the three money layers; it does not define the exact profit formula).

### 2.5 Driver trip execution (Confirmed for P2 app; status updates may be needed earlier as Recommended operations fallback)

1. Driver logs in.
2. Views upcoming assigned trips and customer info needed for the trip.
3. Opens map.
4. Confirms trip start.
5. Updates arrived at pickup.
6. Ends trip.
7. Reports incident if needed.
8. Optionally shares GPS while running (P2, with consent).

### 2.6 Reminder timeline (Confirmed)

```mermaid
sequenceDiagram
  participant S as System
  participant A as Admin
  participant D as Driver
  participant C as Customer
  S->>A: New booking request
  S->>D: Reminder 1 day before trip
  S->>D: Vehicle check reminder 2 hours before
  S->>A: Debt reminder if unpaid
  S->>A: Maintenance due
  S->>A: Inspection nearly expired
```

Channel per event is **Unresolved** (in-app / email / Zalo / SMS).

---

## 3. Detailed use cases (P0 and critical P1)

### UC-01 Submit booking request without account

**Actor:** Guest  
**Precondition:** Public booking page available 24/7.  
**Trigger:** Guest submits the booking form.

**Main flow (Confirmed)**

1. Guest enters required fields (email optional).
2. System validates inputs.
3. System checks vehicle, time, and capacity (availability is informational; it is not a commitment).
4. System/AI produces an **estimated** quote.
5. System stores a booking request with pending status.
6. System notifies Admin of a new request.
7. Guest can later look up the order. **OPEN:** guest identity and lookup key. **RECOMMENDATION – PENDING APPROVAL:** phone + booking code; `customers` row may exist without `users`.

**Postcondition:** A booking exists as a request. No vehicle is exclusively reserved as a commercial commitment. No confirmed price.

**Exceptions**

- Missing required fields → reject with validation errors.
- No plausible vehicle type for passenger count → return check result; still a request unless product owner forbids it (**Unresolved**).

### UC-06 Admin confirms calendar and locks price

**Actor:** Admin or Staff  
**Precondition:** Pending booking exists.

**Main flow (Confirmed)**

1. Actor opens the request.
2. Actor inspects calendar (day/week/month, plate, driver).
3. Actor uses conflict checks and optional vehicle suggestion.
4. Actor sets **confirmed_price** (locked).
5. Customer is asked to confirm.

**AI:** may show a draft quote recalculated from `price_rules`. Actor may override. AI cannot lock the price alone (**Recommended** interpretation of “Admin xác nhận / chốt giá”).

### UC-08 / UC-09 Assign resources with conflict detection

**Actor:** Admin or Staff  
**Precondition:** Booking is in a state that allows assignment (**Unresolved** exact state name).

**Business rules (Confirmed)**

- Capacity, maintenance, vehicle overlap, driver license, driver overlap, travel-to-pickup/return.
- Check inside a database transaction.

**Failure:** assignment is refused; overlapping booking is not silently overwritten.

### UC-11 Cancel or change schedule

**Actor:** Admin or Staff (**OPEN Q9:** customer-initiated cancel is unspecified)  
**Rule:** AI must not autonomously cancel bookings or change confirmed schedules. A human uses the backend operation.  
**RECOMMENDATION – PENDING APPROVAL:** Staff/Admin cancel in P0; no customer self-cancel until Q9 is decided.

### UC-17 AI parse booking from text

**Actor:** Admin or Staff using AI Assistant  
**Main flow:** extract → missing fields → calendar check → suggest vehicle → reprice from table → preview → **wait**.  
**Postcondition:** `ai_interactions` history stored (**Confirmed** table). Draft only.

### UC-20 Approve AI draft

**Actor:** Admin  
**Rule:** Backend reapplies validation and conflict rules. Confirmation is a human authorization, not an LLM decision.

### UC-22 Record payment

**Actor:** Admin or Staff  
**Input:** amount, method (cash/transfer), type (deposit/payment), date.  
**Forbidden:** AI marking payment success from chat.  
**Audit:** payment changes are logged (Confirmed).

---

## 4. Role × workflow participation

| Workflow step | Guest | Customer | Driver | Staff | Admin | AI |
| --- | --- | --- | --- | --- | --- | --- |
| Create request | Yes | Yes | No | Assisted | Assisted | Draft only |
| Estimate price | Receives | Receives | No | Uses | Uses | Suggests |
| Lock price | No | No | No | Yes | Yes | No |
| Customer confirm | Yes | Yes | No | No | No | No |
| Assign vehicle/driver | No | No | No | Yes | Yes | Suggest only |
| Execute trip | No | Passenger | Yes | Monitor | Monitor | No |
| Record payment | No | Pays offline | No | Yes | Yes | No |
| Review | Yes after trip | Yes | No | No | No | No |

---

## 5. Out-of-scope behaviors (must not be implemented as if required)

- AI auto-dispatch of a confirmed trip.
- AI auto-cancel for weather, overlap, or “customer said cancel in chat”.
- AI auto-receipt of money.
- Instant guaranteed online booking (BA forbids auto-commit).
- Full admin console inside the driver app.
- Live tracking assumed from map tiles alone.

---

## 6. Unresolved workflow questions (OPEN)

| ID | Topic | Impact | RECOMMENDATION – PENDING APPROVAL |
| --- | --- | --- | --- |
| Q1 | Module 08 numbering | UC-27 source module name | Treat reminder table as that module’s content |
| Q2 | Guest identity and booking lookup | UC-01, UC-03, CRM | Phone + booking code; customer without user |
| Q3 | Round-trip as one or two `trips` | UC-08, expenses, GPS | One trip row covering departure→return |
| Q5 | Pricing formula | UC-05 | Owner supplies `price_rules`; no invented tariff |
| Q6 | Rest buffer | UC-09 | Configurable minutes |
| Q8 | Deposit policy | UC-07, UC-22 | Record deposit type; no percentage |
| Q9 | Cancellation policy | UC-11 | Staff/Admin only until specified |
| Q10 | Map provider | UC-21, UC-35 | Facade; choose before Phase 2 |
| Q11 | Notification channel | UC-27 | In-app + email first |
| Q4 | Official status names | All workflows | Names in `DATABASE.md` §9 are not BA law |
| Q14 | Driver accept vs acknowledge | UC-32 | Acknowledge in P2 |

**Also OPEN:** when assignment (UC-08) runs relative to customer confirm (UC-07). BA order is admin lock price, then customer confirm, then trip execution. **RECOMMENDATION – PENDING APPROVAL:** exclusive vehicle occupancy only after human assignment on a confirmed booking; pending requests never hold the vehicle as a commercial commitment.
