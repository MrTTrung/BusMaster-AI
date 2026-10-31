# AI Smart Bus — System Architecture

**Status:** Draft for approval  
**Git home:** `analysis` (Q18 decided)  
**Source:** `docs/BUSINESS_ANALYSIS.md` §4–§6, `AGENTS.md`  
**Implementation:** not authorized until this architecture is approved. Do not install packages or create application modules yet.

---

## 1. Architecture style (Confirmed)

**Modular monolith** for version 1. Not microservices.

Reason from BA: the fleet is 1–3 vehicles. Microservices would add deploy complexity without matching benefit.

Logical modules still match the ten business areas so the system can grow (including a later P3 multi-operator SaaS). Labeling the reminder block as **M08** is a **RECOMMENDATION – PENDING APPROVAL** (**OPEN Q1**).

```mermaid
flowchart TB
  subgraph clients [Clients]
    WEB_ADMIN[Admin dashboard - React]
    WEB_CUST[Customer booking website - React]
    DRV[Driver PWA - P2]
  end

  subgraph edge [Edge]
    HTTPS[HTTPS / reverse proxy]
  end

  subgraph app [Modular monolith - FastAPI]
    AUTH[Auth and RBAC]
    M01[Vehicles]
    M02[Bookings]
    M03[Schedules and trips]
    M04[AI application layer]
    M05[Maps facade]
    M06[Finance]
    M07[Drivers]
    M08[Notifications - OPEN Q1]
    M09[CRM]
    M10[Reports]
    AUDIT[Audit log]
  end

  subgraph data [Data]
    PG[(PostgreSQL)]
  end

  subgraph ext [External services]
    LLM[LLM API]
    OCR[Vision / OCR]
    STT[Speech-to-Text]
    MAP[Google Maps or VietMap]
    NTF[Email / Zalo / SMS]
  end

  WEB_ADMIN --> HTTPS
  WEB_CUST --> HTTPS
  DRV --> HTTPS
  HTTPS --> AUTH
  AUTH --> M01
  AUTH --> M02
  AUTH --> M03
  AUTH --> M04
  AUTH --> M05
  AUTH --> M06
  AUTH --> M07
  AUTH --> M08
  AUTH --> M09
  AUTH --> M10
  M01 --> PG
  M02 --> PG
  M03 --> PG
  M06 --> PG
  M07 --> PG
  M09 --> PG
  M04 --> LLM
  M04 --> OCR
  M04 --> STT
  M04 -.->|tools only| M03
  M04 -.->|tools only| M02
  M04 -.->|tools only| M06
  M04 -.->|tools only| M01
  M05 --> MAP
  M08 --> NTF
  M03 --> AUDIT
  M06 --> AUDIT
```

---

## 2. Confirmed technology stack

| Component | Technology | BA rationale |
| --- | --- | --- |
| Frontend | React + TypeScript | Modern UI |
| UI kit | Tailwind CSS + shadcn/ui | Dashboard-friendly |
| Backend | Python FastAPI | Fits AI tooling |
| Database | PostgreSQL | Relational domain |
| ORM | SQLAlchemy | DB access |
| Migrations | Alembic | Schema change control |
| AI | LLM API | Vietnamese assistant |
| OCR | Vision API / OCR | Paper bookings (P2) |
| Speech | Speech-to-Text | Voice intake (P2) |
| Maps | Google Maps / VietMap | Routing (**OPEN Q10**) |
| Deploy | Docker | Packaging |
| CI/CD | GitHub Actions | Test and deploy |

`AGENTS.md` repeats this stack and assigns Cursor to backend/architecture and Google Antigravity to `frontend/`.

---

## 3. Application surfaces (Confirmed)

### 3.1 Admin dashboard

Left menu: Dashboard, Vehicles, Drivers, Bookings, Schedule, Map, Customers, Finance, AI Assistant, Reports, Settings.

Used by Admin and, for operations functions, Staff. One person may hold both roles at current scale; RBAC still exists.

### 3.2 Customer booking website

Pages: Home, service intro, vehicle list, booking, order lookup, policy, contact.

Must remain usable without an account. Must show **call** and **Zalo** actions for older customers.

Must not present an instant guaranteed reservation.

### 3.3 Driver app (P2 PWA)

Login, upcoming trips, customer info, map, start, arrive pickup, complete, incident. No admin features.

Live GPS share is a second map mode (P2) with consent, background location, and privacy policy. Map tiles ≠ tracking.

---

## 4. Backend modular monolith (Recommended structure)

Single FastAPI process, single PostgreSQL. Internal packages aligned to modules (names illustrative):

- `auth` — login, password hash, RBAC
- `vehicles`
- `drivers`
- `bookings`
- `trips` + `schedules` (dispatch)
- `pricing`
- `finance` — payments, expenses, debt
- `maps`
- `ai` — orchestration only
- `notifications`
- `crm`
- `reports`
- `audit`

Shared rules live in dispatch and finance services so AI tools and HTTP controllers cannot diverge.

Folder layout already present (empty): `backend/`, `frontend/`, `tests/`. Implementation must wait for approval.

---

## 5. Data architecture

See `docs/DATABASE.md`.

- One schema, UUID keys, NUMERIC money.
- Bookings ≠ trips.
- Occupancy for vehicles and drivers is the source of conflict detection.
- Recommended exclusion constraints for confirmed time ranges.
- AI drafts do not take exclusive occupancy until approval.

Backup of PostgreSQL is periodic (Confirmed). Connectivity loss needs a recovery path (Confirmed; technique **Recommended:** retry-safe writes, driver status queue for P2 GPS).

---

## 6. AI integration (Confirmed pattern)

AI **must not** access the database directly.

```mermaid
sequenceDiagram
  participant U as User
  participant API as FastAPI AI module
  participant LLM as LLM API
  participant T as Authorized business tools
  participant DB as PostgreSQL

  U->>API: Chat or parse request
  API->>API: Auth + role + log ai_interactions
  API->>LLM: Prompt + tool definitions
  LLM->>API: Tool call e.g. check_availability
  API->>T: Invoke service
  T->>DB: Query or draft write
  DB-->>T: Result
  T-->>API: Validated result
  API->>LLM: Tool result
  LLM-->>API: Natural language
  API-->>U: Answer and/or draft preview

  Note over T,DB: Confirmed schedule change, cancel, payment: tools absent or no-op pending human approve endpoint
```

Steps from BA:

1. User sends a request.
2. AI analyzes intent.
3. AI calls authorized business tools.
4. Backend validates.
5. Backend returns results to AI.
6. AI explains to the user.

When creating a trip: AI creates a **draft** and waits.

Example: “Ngày mai xe nào trống?” → tool `check_schedule` → PostgreSQL via backend → answer.

Providers (LLM, OCR, STT) are interchangeable behind the AI module. Keys live in environment/secrets, never in source (Confirmed).

### 6.1 Authorization of tools (Confirmed)

| Tool class | Allowed | Forbidden |
| --- | --- | --- |
| Read calendar, vehicles, unpaid trips, maintenance due, revenue aggregates | If role may see that data | Customer must not receive other customers’ data |
| Parse intake, fill draft booking, estimate via price_rules | Yes, preview | Auto-confirm |
| Suggest vehicle | Yes | Write confirmed schedule |
| Modify confirmed schedule | No | — |
| Cancel booking | No | — |
| Authorize or mark payment | No | — |

OCR and STT are P2 input adapters that feed the same parse pipeline as text.

---

## 7. Maps integration (Confirmed)

Two modes:

1. **Planning:** route, distance, duration, stops, outbound and return, fuel estimate. Used when building quotes and schedules.
2. **Tracking (P2):** driver device GPS → backend → owner view.

Provider choice Google vs VietMap is **OPEN Q10**. Architecture treats maps as a facade so the rest of the monolith does not depend on one SDK. **RECOMMENDATION – PENDING APPROVAL:** pick vendor before Phase 2.

---

## 8. Notifications (Confirmed events, OPEN channels)

In-app inbox is implied by `GET /api/notifications`. Email, Zalo, SMS depend on integration capability. **OPEN Q11.** **RECOMMENDATION – PENDING APPROVAL:** in-app + email first.

Jobs (Recommended): scheduler in the monolith or a simple worker in the same Docker compose later. Not a microservice.

Events: new request; driver T-1 day; vehicle check T-2 hours; unpaid debt; maintenance due; inspection near expiry.

---

## 9. Security architecture (Confirmed)

| Control | Implementation intent |
| --- | --- |
| Password | Argon2 or bcrypt |
| RBAC | Four roles from day one |
| Row scope | Customer own bookings; driver own trips |
| Public site | No public phone/address of customers |
| Secrets | Env / secret manager, not repo |
| Audit | Schedule, price, payment mutations |
| GPS | Consent and privacy policy |
| AI | Tool firewall; no raw SQL |

---

## 10. Deployment (Confirmed direction)

Docker packaging. GitHub Actions for test and deploy.

**Recommended v1 topology (approval):** one web container (or separate static frontend + API), one PostgreSQL, optional worker for reminders. Hosting budget 100–300 thousand VND/month; DB may start on a free tier; AI 100–500 thousand VND/month for trials; maps billed per call.

No dedicated GPS hardware in MVP.

---

## 11. IDE and repository split (`AGENTS.md`)

| Cursor | Antigravity |
| --- | --- |
| Business analysis, architecture, database, backend, REST, business logic, AI, backend tests, integration | UI/UX, design system, frontend, responsive layouts, components |

Antigravity works mainly in `frontend/`. Do not edit the same files in both IDEs at once.

Git process in `AGENTS.md` (**Q18 decided**):

- `analysis` — analysis, planning, documentation only; **no application code**. This package lives here.
- `develop` — application implementation, backend, frontend, AI integration, database implementation, testing.

Until these files are **committed on `analysis`**, they remain untracked in the working tree and would still appear after a checkout of `develop`. A commit is required to attach them to `analysis` only; that commit awaits explicit approval.

---

## 12. Extensibility (Confirmed P3 direction)

Later SaaS: `organizations` + `organization_id` on business tables, isolated data per operator, packages Basic / Pro / Business.

V1 must not implement multi-tenancy, but should avoid hard-coding a single operator into every table in a way that cannot be migrated (**Recommended**).

---

## 13. What architecture does not include yet

- Kubernetes or service mesh
- Event-sourcing
- Direct LLM-to-database plugins
- Device GPS fleet hardware
- Shared frontend/backend implementation work before contract approval
