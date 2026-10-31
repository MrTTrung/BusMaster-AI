# AI Smart Bus — Development Roadmap

**Status:** Draft for approval — no implementation until the owner accepts this plan and the companion docs.  
**Sources:** `docs/BUSINESS_ANALYSIS.md` §7.1, §9–§11; `AGENTS.md`; this analysis set.

BA guidance: with only 1–3 vehicles, do not spend excessive time on complex AI before the core system works.

---

## 1. Current project inspection (updated after Git correction)

| Item | Finding |
| --- | --- |
| Branch (this review) | **`analysis`** created from `develop` at `7c7da3a`; HEAD of both branches is the same commit until a docs commit is approved |
| Latest commits | `e7bd551` docs: initialize AI Smart Bus project; `7c7da3a` docs: add project agent instructions |
| The six analysis docs | Untracked (`??`) under `docs/`; contents preserved; **not committed** (awaiting approval) |
| Other untracked docs (not this package) | `DESIGN_SYSTEM.md`, `UI_GUIDELINES.md`, `COMPONENT_LIBRARY.md`, `FRONTEND_ROADMAP.md` — do not modify |
| Tracked BA | `docs/BUSINESS_ANALYSIS.md` — must not be modified |
| Empty directories | `backend/`, `frontend/`, `tests/`, `design-references/`, `references/` |
| Application code | None — correctly absent |
| Q18 | **Decided:** analysis docs belong on `analysis`, not `develop` |

This roadmap does not start coding. Exclusive Git ownership of the six files requires a commit **on `analysis` only** after explicit approval.

---

## 2. Document set produced

| File | Purpose |
| --- | --- |
| `docs/REQUIREMENTS.md` | Objectives, scope, roles, FR/NFR, rules |
| `docs/USE_CASES.md` | Workflows and use cases |
| `docs/DATABASE.md` | 15 tables, ER, integrity |
| `docs/API_SPEC.md` | Confirmed and recommended endpoints |
| `docs/ARCHITECTURE.md` | Modular monolith, AI tools, security |
| `docs/DEVELOPMENT_ROADMAP.md` | This file |

Unchanged: `docs/BUSINESS_ANALYSIS.md` (must not be modified).

---

## 3. Priority model (Confirmed)

| Level | Features |
| --- | --- |
| **P0** | Vehicles, drivers, booking, schedule |
| **P0** | Conflict detection, pricing |
| **P0** | Customer online booking request |
| **P1** | Maps, AI text intake, reminders |
| **P1** | Finance reports, CRM |
| **P2** | OCR, voice, Driver PWA |
| **P2** | GPS tracking, revenue forecast |
| **P3** | Predictive maintenance, multi-operator SaaS |

BA §9 acceptance table includes several P1/P2 items as “first usable version” criteria. That is a **tension**: §7.1 says core first; §9 lists AI parse, maps, finance, reminders, Driver PWA. See **Phase 0 decisions**.

---

## 4. Phases

### Phase 0 — Approval gate (current)

**Work:** review analysis docs; answer remaining OPEN questions; freeze P0 scope. Git branch policy is decided (Q18).

**Exit criteria**

- Owner accepts REQUIREMENTS, USE_CASES, DATABASE, API_SPEC, ARCHITECTURE, ROADMAP, or returns marked changes.
- No application code, no packages, no frontend components.

### Phase 1 — P0 foundation (after architecture approval)

**Goal:** an operator can register 1–3 buses and drivers; a customer can submit a request 24/7; staff can see requests, estimate price from a configured table, detect conflicts, assign vehicle/driver, lock price; customer can confirm.

**Includes (Confirmed P0)**

- Auth + RBAC skeleton
- Vehicle CRUD + statuses
- Driver master + license fields
- Booking request (guest allowed)
- Availability/capacity/time check (non-binding)
- Price estimate from `price_rules`
- Calendar views day/week/month; filter plate/driver
- Conflict engine + transactional assignment
- Human confirm / lock price / customer confirm
- Audit of schedule and price changes

**Explicitly deferred:** OCR, STT, live GPS, Driver PWA, SaaS orgs, revenue forecast, predictive maintenance.

**Recommended technical slice (not extra business):** Docker compose with PostgreSQL, Alembic, FastAPI OpenAPI, React shells for admin + public booking (Antigravity on `frontend/`).

**Phase 1 acceptance (subset of BA §9)**

| Criterion | Expected result |
| --- | --- |
| Vehicle management | Add and manage 1–3 vehicles |
| Booking | Customer submits a request successfully |
| Dispatch | Overlap detected accurately |
| Pricing | Estimate follows configured price table |
| Security | Roles enforced; guest cannot list others’ bookings |

### Phase 2 — P1 operations (maps, AI text, finance, CRM, reminders)

**Includes (Confirmed P1)**

- Map planning: places, route, distance, duration, stops, outbound/return, fuel estimate
- AI text and message parse → missing fields, calendar check, vehicle suggest, reprice, preview, **wait for Admin**
- AI Q&A via authorized tools
- Reminders for the six BA events (channel per Q11)
- Finance: quote vs locked vs collected; deposits; payments; expenses; debt; profit
- CRM: history, spend, debt, reviews, loyalty class; AI care **suggestions** only
- Dashboard KPIs from BA M10
- Payment/schedule/price audit complete

**Phase 2 acceptance (BA §9 items that match P1)**

| Criterion | Expected result |
| --- | --- |
| AI text intake | Extracts required fields correctly |
| Maps | Shows route and distance |
| Finance | Tracks receipts, costs, debt |
| Reminders | Sent according to configured schedule |
| Security | Still role-correct; AI cannot confirm/cancel/pay |

### Phase 3 — P2 field operations

**Includes (Confirmed P2)**

- OCR of paper booking
- Voice intake
- Driver PWA: login, upcoming trips, customer info, map, start, arrive, complete, incident
- GPS share during trip with consent
- Revenue forecast (BA lists at P2; formula **Unresolved** — do not invent; wait for rules)

**Phase 3 acceptance (BA §9)**

| Criterion | Expected result |
| --- | --- |
| Driver PWA | Driver views and updates trips |
| GPS | Owner can view position **only** with consent and running trip |
| OCR/voice | Same draft-and-approve path as text |

### Phase 4 — P3 commercial platform (future)

- `organizations` / `organization_id`
- Packages Basic / Pro / Business as BA examples
- Predictive maintenance

Not in family MVP.

---

## 5. BA §9 acceptance criteria vs priority (traceability)

| BA acceptance item | Earliest honest phase |
| --- | --- |
| Manage 1–3 vehicles | Phase 1 / P0 |
| Customer request succeeds | Phase 1 / P0 |
| Conflict detection accurate | Phase 1 / P0 |
| Quote from price table | Phase 1 / P0 |
| AI extracts required fields | Phase 2 / P1 (text); Phase 3 / P2 (OCR/voice) |
| Map route and distance | Phase 2 / P1 |
| Finance collect/cost/debt | Phase 2 / P1 |
| Reminders on schedule | Phase 2 / P1 |
| Driver PWA | Phase 3 / P2 |
| RBAC | Phase 1, regression every phase |

**Unresolved:** whether the owner wants a single “first version” that waits for Driver PWA, or a usable P0 internal tool first. BA §7.1 supports the latter.

---

## 6. Team / IDE split per phase

| Phase | Cursor | Antigravity |
| --- | --- | --- |
| 0 | Analysis only | Design references only if requested |
| 1 | DB, API, conflict/pricing logic, tests | Admin + public booking UI against frozen API |
| 2 | AI tools, maps facade, finance, jobs | AI assistant UI, map views, CRM, reports |
| 3 | OCR/STT adapters, GPS ingest | Driver PWA |

Do not implement on `analysis`. Do not edit the same files in both IDEs.

---

## 7. Testing expectations (`AGENTS.md`)

When implementation starts:

- Tests for important business logic: conflicts, license checks, booking non-auto-confirm, payment not set by AI, RBAC.
- Keep API documentation updated.
- Backend tests are Cursor’s responsibility.

No test code in this analysis phase.

---

## 8. Budget checkpoint (Confirmed planning figures)

Trial envelope about **1–3 million VND**, free tiers, AI usage caps.

| Item | Indicative |
| --- | --- |
| Hosting | 100–300 thousand VND/month |
| Database | Free tier possible at start |
| AI API | 100–500 thousand VND/month trial |
| Maps | Depends on calls and vendor |
| Domain | ~200–500 thousand VND/year |
| Email/notifications | Free tier possible |
| GPS devices | Not for MVP |

Not a vendor quote. Excludes development labor and dedicated GPS hardware.

Cap AI tokens in Phase 2–3 so parse/chat cannot run unbounded.

---

## 9. Unresolved questions requiring approval

Copied and numbered to match `REQUIREMENTS.md`.

| ID | Question | Suggested default if owner wants speed (**Recommended only**) |
| --- | --- | --- |
| Q1 | Is Module 08 Notifications? **OPEN** | Treat reminder table as that module’s content |
| Q2 | Guest identity and lookup **OPEN** | Customer row by phone; lookup via phone + booking code |
| Q3 | Round-trip trip cardinality **OPEN** | One `trips` row covering departure→return until proven insufficient |
| Q4 | Status enums **OPEN** | Approve recommended sets in DATABASE.md |
| Q5 | Price formula **OPEN** | Owner must supply table; **no invented tariff** |
| Q6 | Rest buffer minutes **OPEN** | Owner supplies minutes; engine supports a configurable gap |
| Q7 | Payment gateway vs manual **OPEN** | Manual cash/transfer recording in P0–P1 |
| Q8 | Deposit policy **OPEN** | Owner supplies; system stores type=deposit |
| Q9 | Cancellation policy **OPEN** | Staff/Admin cancel in P0; customer self-cancel later |
| Q10 | Map vendor **OPEN** | Facade now; pick before Phase 2 |
| Q11 | Notification channels **OPEN** | In-app + email in P1; Zalo/SMS when integration exists |
| Q12 | Delete vs deactivate **OPEN** | Vehicles → Inactive; finance → no DELETE |
| Q13 | Customer accounts **OPEN** | Optional; guest remains first-class |
| Q14 | Driver receive trip **OPEN** | Acknowledge in P2; no reject-marketplace unless specified |
| Q15 | Loyalty rules **OPEN** | Store class field; no AI discounts auto-applied |
| Q16 | Fuel estimate **OPEN** | `fuel_consumption` × map distance **if** owner agrees |
| Q17 | Depreciation allocation **OPEN** | Owner formula; else manual expense line |
| Q18 | Git `analysis` vs `develop` | **DECIDED:** docs on `analysis`; implementation on `develop` |
| Q19 | Incidents table **OPEN** | Trip-linked incident records in P2 |
| Q20 | Vehicle images **OPEN** | Object storage in Phase 1 |
| Q21 | Staff access to revenue reports **OPEN** | Admin only until told otherwise |
| Q22 | Customer use of AI chat **OPEN** | Admin/Staff only in P1 |
| Q23 | Forecast formula (P2) **OPEN** | Defer until specified |
| Q24 | Time zone **OPEN** | Vietnam (`Asia/Ho_Chi_Minh`) |
| Q25 | UI language **OPEN** | Vietnamese first |

Column 3 is **RECOMMENDATION – PENDING APPROVAL** except Q18.

**Blocking for honest implementation:** Q5, Q6, Q8, Q9 (and Q2/Q3 before locking schema). Q18 is closed.

---

## 10. Definition of done for this analysis task

- [x] Read `AGENTS.md`
- [x] Read `docs/BUSINESS_ANALYSIS.md`
- [x] Inspect directory structure
- [x] Verify Git branch (`develop` at first write; now `analysis`)
- [x] Identify existing vs missing docs
- [x] Produce six documents under `docs/`
- [x] Move working copy to `analysis` without commit
- [x] No application code, no package installs, no BA edits
- [ ] Owner approval of analysis package — **waiting**
- [ ] Explicit approval to **commit** the six files on `analysis` only

---

## 11. Next action after approval

Only after written approval:

1. Commit the six analysis documents **on `analysis` only** (do not add UI design extras unless asked).
2. Keep `develop` free of those commits until you choose to merge later.
3. Freeze remaining OPEN items needed for P0 (especially Q2, Q3, Q5, Q6, Q8, Q9).
4. Then, on `develop`, start Phase 1 **modules one at a time** with tests and API updates — still no AI auto-write paths.
