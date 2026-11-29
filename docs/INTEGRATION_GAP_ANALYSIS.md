# AI Smart Bus — Integration Gap Analysis

**Date:** 2026-11-05  
**Branch:** `feature/backend-foundation`  
**Task:** TASK 13 — read-only frontend/backend integration audit  
**Companion documents:** `docs/FRONTEND_INVENTORY.md`, `docs/API_INTEGRATION_CONTRACT.md`, `docs/FRONTEND_INTEGRATION_PLAN.md`

---

## 1. Purpose and method

This document answers three questions with evidence:

1. How much of the existing frontend can be connected to the existing backend **today**?
2. What is missing, mismatched, or blocked by an undecided business rule?
3. Which module can be integrated first without inventing contracts?

Method:

- Compared all 21 rendered screens and 69 identified user-facing capabilities against the 56 implemented `/api/v1` operations.
- Read endpoint guards, Pydantic schemas, service rules, and repository filters.
- Treated only implemented behaviour as real; planned endpoints in `docs/API_SPEC.md` were not assumed to exist.
- Classified each capability and each screen; counts are reconciled in §3 and §4.

No application code, database, environment file, or configuration was changed.

---

## 2. Classification model

| Status | Definition | Integration consequence |
| --- | --- | --- |
| **READY** | The endpoint exists and the core contract is usable with routine adapters (snake_case→camelCase, null handling, formatting). | Can be integrated without a backend change or a business decision. |
| **PARTIAL** | An endpoint exists, but a required sub-operation, field, aggregate, or rule is missing. | Core flow can ship; the missing part needs a follow-up. |
| **MISSING API** | No backend endpoint exists for the capability. | Cannot integrate until backend work is approved and delivered. |
| **CONTRACT MISMATCH** | An endpoint exists, but the response shape or semantics differ materially from what the screen requires. | Requires a contract change or a UI redesign before it can be called correct. |
| **OPEN** | The capability is blocked by an unresolved business decision, not merely by missing code. | Must not be invented by the frontend or backend team. Needs a product decision. |

A feature is not "READY" merely because a similar endpoint exists. It must supply the fields and semantics the screen actually needs.

---

## 3. Headline results

### 3.1 Feature register

| Status | Count | Share |
| --- | --- | --- |
| READY | 26 | 37.7% |
| PARTIAL | 10 | 14.5% |
| MISSING API | 23 | 33.3% |
| CONTRACT MISMATCH | 1 | 1.4% |
| OPEN | 9 | 13.0% |
| **Total** | **69** | **100%** |

### 3.2 Screen register

| Status | Count | Screens |
| --- | --- | --- |
| READY | 0 | — |
| PARTIAL | 8 | Dashboard, Trips, Vehicles, Drivers, Customers, Finance, Driver trips, Driver incident |
| MISSING API | 4 | AI Assistant, Reports, Users, Routes |
| CONTRACT MISMATCH | 4 | Bookings, Login, Driver schedule, Driver profile |
| OPEN | 4 | Home, BookingRequest, BookingLookup, Schedule |
| Static | 1 | NotFound |
| **Total** | **21** | — |

**No screen is fully READY end-to-end**, because every private screen also needs the auth/session foundation, and every screen still renders local data.

### 3.3 Backend surface

| Item | Count |
| --- | --- |
| Paths in OpenAPI | 37 |
| Operations in OpenAPI | 57 |
| Operations under `/api/v1` | 56 |
| Root operations outside the prefix | 1 (`GET /health`) |
| Schemas | 55 |
| Modules with complete CRUD-ish coverage | Vehicles, Drivers, Customers, Bookings, Trips, Schedules, Price rules, Payments, Refunds, Incidents, Maintenance |
| Modules with no implemented API | AI, Reports/Dashboard aggregates, Users, Routes/Maps/Fuel, Notifications, Expenses, Debt, GPS, Exports |
| Vehicle operations returning untyped `dict` | 5 of 5 |

### 3.4 Frontend surface

| Item | Count |
| --- | --- |
| Screens | 21 |
| Screens with a real API call | 1 |
| Real endpoints called | 1 (`GET /api/v1/health`) |
| Auth/session implementation | 0 |
| Data-fetching/cache layer | 0 |
| Route guards | 0 |
| Frontend tests | 0 |
| Dead data modules | 1 (`mock-data.ts`) |
| Declared-but-unused libraries | 2 (`recharts`, `motion`) |

**The frontend currently uses 1 of 56 available API operations (1.8%).**

---

## 4. Screen-level analysis

| # | Screen | Status | What works today | Primary blocking gap |
| --- | --- | --- | --- | --- |
| 1 | Home | OPEN | Static marketing UI | No public fleet endpoint; public catalogue policy undecided |
| 2 | BookingRequest | OPEN | Full form and success panel | No guest booking, no pricing estimate, no booking code |
| 3 | BookingLookup | OPEN | Form and static result | No guest lookup, no booking code |
| 4 | Login | CONTRACT MISMATCH | Form and redirect | API is email-only; no token/session; label says email or phone |
| 5 | Dashboard | PARTIAL | Health check is live | KPIs/debt/profit have no endpoint and cannot be derived completely |
| 6 | Vehicles | PARTIAL | Static table | Core CRUD ready; images/documents and delete policy missing |
| 7 | Drivers | PARTIAL | Static roster | Core CRUD ready; create needs a user; stats/rating missing |
| 8 | Bookings | CONTRACT MISMATCH | Tabs and table | API lacks booking code, vehicle, driver, paid amount; status workflow open |
| 9 | Schedule | OPEN | Gantt-like static view | Conflict prevention/availability rules undecided and unenforced |
| 10 | Routes | MISSING API | Static calculator | No maps/route/fuel endpoint; pricing formula open |
| 11 | Trips | PARTIAL | Static list | Lifecycle commands and stop writes missing |
| 12 | Finance | PARTIAL | Static ledger | Payments/refunds/price rules exist; expenses/debt missing |
| 13 | Customers | PARTIAL | Static CRM | Core CRUD ready; 360 metrics/history missing |
| 14 | AI Assistant | MISSING API | Static chat/draft | No AI chat/parse/approve endpoints |
| 15 | Reports | MISSING API | Static charts | No report/aggregation/export endpoints |
| 16 | Users | MISSING API | Static table | No user-management endpoint; policy open |
| 17 | Driver trips | PARTIAL | Static trip execution | Status/stops/incident read-report exist; commands/GPS missing |
| 18 | Driver schedule | CONTRACT MISMATCH | Renders trip screen | No driver schedule screen or scoped schedule endpoint |
| 19 | Driver incident | PARTIAL | Button | Incident API exists; UI is an `alert()` with no form/trip id |
| 20 | Driver profile | CONTRACT MISMATCH | Renders trip screen | No profile screen; `me` is account-only, not driver profile |
| 21 | NotFound | Static | 404 UI | No integration needed |

### 4.1 Screen classification counts

- **READY:** 0
- **PARTIAL:** 8
- **MISSING API:** 4
- **CONTRACT MISMATCH:** 4
- **OPEN:** 4
- **Static:** 1
- **Total:** 21

---

## 5. Foundations gaps (block all or most integration)

### G1. CORS origin mismatch — blocker

| Side | Value |
| --- | --- |
| Vite dev server | `http://localhost:3000` (`server.port: 3000`, `host: true`) |
| Backend allow-list | `http://localhost:5173`, `http://127.0.0.1:5173` |

Browser calls will fail preflight. This is an operational blocker, not a product decision. It must be resolved before any live test. Options include changing the Vite port, adding a Vite proxy, or extending backend CORS. This audit recommends none of them; it records the conflict.

### G2. No auth/session layer

The frontend has:

- No token storage.
- No Authorization header.
- No current-user call.
- No auth context.
- No route guard.
- No logout.
- No `401` handling.

Every private endpoint is therefore unusable from the UI today, even where the endpoint is READY.

### G3. No API client for CRUD

`ApiClient` only exposes two health methods. It does not support:

- Bearer tokens.
- Query parameters.
- JSON request bodies.
- Typed responses.
- Timeouts.
- Error normalisation.
- `401` refresh/redirect.

### G4. No wire types or mapper layer

`src/types/index.ts` is a UI model:

- camelCase vs API snake_case.
- `bookingCode` and `completedTripsCount` have no backend source.
- Status unions are narrower than the backend.
- Money is `number`, while several API money fields are strings.
- Nullability is under-modelled.

Without a mapper layer, every component will accumulate ad-hoc field conversions.

### G5. No data-fetching, loading, empty, or error states

Pages render arrays synchronously. There is no pattern for:

- Loading skeletons.
- Empty results.
- Paginated results.
- Request failure.
- Retry.
- Stale data.

This must be standardised before screens are wired, or each screen will invent its own pattern.

### G6. No test harness

`package.json` has no test script and no test dependencies. Integration acceptance needs at least component/contract tests and an end-to-end smoke path.

### G7. Frontend build/config hygiene

- `recharts` is installed but unused; the Reports page draws bars with CSS.
- `motion` is installed but unused.
- `mock-data.ts` is dead code.
- No ESLint configuration is present in the inspected frontend.
- The app has no environment validation for `VITE_API_BASE_URL`.

These do not block integration but increase ambiguity.

---

## 6. Contract gaps (fields, formats, semantics)

### G8. Naming and shape mismatch

Every entity differs in naming (`license_plate` vs `licensePlate`, `departure_time` vs `departureTime`, etc.). This is routine but must be centralised.

### G9. UUID vs human-readable codes

- API ids are UUIDs.
- UI uses `BK-202611-01`, plate strings as ids, and numeric ids.
- There is no booking code anywhere in the backend.
- Booking lookup is designed around a code that does not exist.

**Impact:** Bookings, BookingRequest, BookingLookup, detail routes, and any URL that embeds an id.

### G10. Missing booking row fields

The bookings table displays:

- Booking code → absent.
- Vehicle plate → absent from booking; requires a trip/assignment join.
- Driver name → absent from booking; requires a trip/assignment join.
- Paid amount → absent; requires payment aggregation.

The API does return `customer_name` and `customer_phone`, which the UI currently gets from local data.

**Impact:** the screen cannot be made truthful without either a new composed response or client-side joins plus assignment data.

### G11. Money representation

| Source | Type |
| --- | --- |
| Booking prices | JSON number |
| Payment/refund/maintenance | Decimal string |
| Vehicle fuel/odometer | float |

`formatVND` accepts only `number`. Naive `Number(...)` parsing is acceptable for display but not for refund arithmetic. A decimal-safe money module is required.

### G12. Date/time/timezone

- Backend stores timezone-aware timestamps.
- No business timezone is defined.
- Schedule `date` uses UTC day boundaries.
- `formatDateTime` uses the browser’s local timezone.
- The frontend forms submit naive local strings.

**Impact:** a schedule at 06:00 Vietnam time can appear on the previous UTC day in filters; users in different timezones see different days. This needs a product decision and a shared conversion policy.

### G13. Status semantics

- Vehicle status is enforced.
- Booking, driver, trip, schedule, and payment statuses are free-form strings.
- Refund status is the only enforced state machine.
- The frontend has narrow unions that can break rendering on unknown values.
- Booking transitions are explicitly not enforced in code, with a comment saying the business has not finalized them.

**Impact:** the UI cannot know which actions are valid, and the backend will accept almost any status string.

### G14. Pagination and sorting

- Offset pagination only; default `limit=100`, max `1000`.
- No sort/order parameters.
- Vehicles have no deterministic `order_by`.
- Dashboard/KPI aggregates would need multiple paginated calls or new endpoints.

**Impact:** any screen assuming it has "all" data is wrong at scale; vehicles may reorder between requests.

### G15. Search/filter scope

- Search is module-specific.
- There is no global search endpoint.
- Customers cannot be filtered by booking history.
- Schedules have no time-range query, only a single `date`.
- Vehicles have no availability-by-time filter.

**Impact:** Admin global search, customer history, Gantt week/month, and vehicle suggestion cannot be implemented faithfully.

### G16. Error contract

- Errors are `{detail: string}` or `{detail: array}`.
- No machine-readable code.
- Status codes vary between `400`, `409`, and `422` for business rules.

**Impact:** the frontend cannot reliably distinguish "duplicate plate" from "invalid status" without parsing English text, which is brittle.

### G17. Validation asymmetry

- Phone is validated on customers, but the public booking form collects a phone that the API does not accept.
- Login accepts email only, but the UI label says email or phone.
- Booking create requires a linked customer profile for CUSTOMER callers, which the public form cannot provide.
- Driver create requires a user id that the UI cannot create.

**Impact:** forms must be redesigned around the real contract, not merely wired.

---

## 7. Missing API surface

### 7.1 Missing by capability

| Capability | Needed for | Why it is missing |
| --- | --- | --- |
| Public fleet list | Home | `/vehicles` is internal-only |
| Guest booking create | BookingRequest | Bookings require auth + customer profile |
| Price estimate | BookingRequest | No pricing endpoint; formula open |
| Guest booking lookup | BookingLookup | No guest lookup and no booking code |
| Booking code generation | Bookings/Lookup | No code column/model |
| Customer quote confirmation | Bookings | No customer transition endpoint |
| Booking assignment | Bookings | Only indirect via trip creation, no conflict check |
| Booking status workflow | Bookings | Allowed statuses/transitions undecided |
| Schedule conflict preview | Schedule | No endpoint |
| Vehicle/driver availability suggestion | Schedule | No endpoint |
| Schedule cancel command | Schedule | Only generic status PATCH |
| Trip lifecycle commands | Trips/Driver | No start/arrive/complete commands |
| Trip stop writes | Trips | Read-only stops |
| Vehicle images/documents | Vehicles | No upload/document model |
| Driver aggregates (trips, rating) | Drivers | No aggregate endpoint |
| Customer 360 metrics | Customers | No aggregate endpoint |
| Customer booking/trip history | Customers | No customer filter/endpoint |
| Expenses | Finance | No model/endpoint |
| Customer debt | Finance | No receivable model/endpoint |
| AI chat/parse/approve | AI Assistant | No AI endpoints |
| Revenue/profit reports | Reports/Dashboard | No report endpoint |
| Excel export | Reports | No export endpoint |
| User management/RBAC | Users | No user CRUD endpoint |
| Notifications | Admin shell | No notification model/endpoint |
| Global search | Admin shell | No cross-entity endpoint |
| Logout | Auth | No endpoint; client discard only |
| Password reset/registration | Login | No endpoint; policy open |
| GPS location sharing | Driver | No location model/endpoint |
| Maps/route/fuel | Routes | No maps integration |
| Reviews/ratings | Drivers/Customers | No model/endpoint |

### 7.2 Missing by planned module

`docs/API_SPEC.md` contains many planned endpoints. The following planned groups are **not implemented** and must not be assumed:

- Pricing/estimate and price calculation.
- Maps, route, distance, fuel.
- AI chat, parse booking, approval.
- Reports/revenue/profit/export.
- Notifications.
- User management.
- Expenses/debt.
- Public vehicles, guest booking lookup.
- Customer self-service.
- Driver profile/GPS.
- Trip lifecycle commands and stop writes.
- Schedule conflicts/suggestions/cancel.
- Vehicle images/documents.
- Reviews.

---

## 8. Open business decisions

These cannot be resolved by engineering without product approval. Each is a real blocker, not a backlog preference.

| ID | Decision needed | Why it blocks | Affected features |
| --- | --- | --- | --- |
| OPEN-1 | Booking status set and allowed transitions | Backend accepts free-form statuses; UI cannot choose valid actions | F21, Bookings screen |
| OPEN-2 | Guest booking identity and lookup mechanism | Public portal is anonymous; API requires a customer profile | F08, F10, public screens |
| OPEN-3 | Pricing formula and quote/lock rules | No estimate endpoint; prices are free numbers | F09, F19, F22 |
| OPEN-4 | Public fleet visibility | Internal vehicle endpoint only | F07, Home |
| OPEN-5 | Customer self-service scope | No customer self-profile endpoint | F56 |
| OPEN-6 | Vehicle/driver conflict and rest rules | No overlap enforcement; schedules/trips can double-book | F28, F31, Schedule/Trips |
| OPEN-7 | Business timezone and day boundary | UTC storage/filter vs Vietnam operations | All date-bearing screens |
| OPEN-8 | AI human-approval and audit rules | AI must not autonomously change schedules/bookings/payments | F61–F63, F31 |
| OPEN-9 | User administration policy | No user CRUD; role assignment/reset policy undefined | F66, Users |
| OPEN-10 | Vehicle deletion vs deactivation | No delete endpoint; `is_active` only | F45 |
| OPEN-11 | Driver user provisioning | Driver create needs an existing `user_id` | F49, Users |
| OPEN-12 | Booking code policy | Human-readable code and lookup are assumed by UI | F10, F20 |

The BA already states hard constraints: AI suggestions require human approval; AI must not autonomously modify confirmed schedules, cancel bookings, or authorize payments. The missing AI APIs must be designed around those constraints, not around the current mock UI.

---

## 9. Security and RBAC gaps

### 9.1 Backend posture (good)

- JWT bearer authentication is implemented.
- Role is re-read from the database, not trusted from the token.
- Inactive users are rejected.
- Per-module role guards are implemented.
- Customers are scoped to their own bookings.
- Drivers are scoped to their own trips.
- Passwords are hashed (verified by TASK 12 hardening report).

### 9.2 Frontend posture (not a control)

- No login is required to open `/admin/*` or `/driver/*`.
- Admin shell shows all navigation to everyone.
- Driver shell exposes "Về Admin".
- No 401/403 handling.
- No session expiry UX.
- Demo credentials are prefilled in source.

**Important:** route guards improve usability and reduce accidental data exposure, but they are not authorization. The backend must continue to reject unauthorized calls. Integration must not "fix" RBAC by hiding buttons.

### 9.3 PII handling

- The public Home page contains hotline/Zalo links only; no PII.
- Booking/customer responses include phone/email/address.
- The frontend must not log full responses or cache them insecurely.
- Guest lookup, if approved, must not expose a searchable list of bookings.

---

## 10. Business-rule gaps

| Rule | Backend status | Frontend implication |
| --- | --- | --- |
| Prevent vehicle scheduling conflicts | **Not enforced** | Schedule/Trips cannot claim conflict safety; the UI's "Lịch an toàn" badge is false |
| Prevent driver scheduling conflicts | **Not enforced** | Same |
| Vehicle maintenance availability | Not enforced in scheduling | A vehicle in maintenance can still be scheduled |
| Seat capacity vs booking | Not enforced in assignment | Over-capacity assignment is possible |
| Driver licence validity | Not enforced on assignment | Expired licence can be assigned |
| Booking status workflow | Not enforced | UI cannot know valid next actions |
| Payment authorization | No gateway; status is manual | Finance screen cannot imply real payments |
| Refund state machine | **Enforced** | UI must follow `PENDING→APPROVED→SUCCEEDED` |
| AI autonomy limits | No AI implementation | Must be designed before AI work starts |
| Role permissions | Enforced | UI should reflect role, backend enforces |

The conflict and capacity gaps are the most consequential. They mean schedule/trip integration can display data but must not present itself as a safety control until the rules are implemented.

---

## 11. What is actually READY

These capabilities can be integrated after the auth/session and API-client foundation exists, without new backend endpoints or product decisions:

| Area | READY capabilities |
| --- | --- |
| Auth | Login, current user |
| Dashboard | Health check |
| Vehicles | List/detail, create, update, status, maintenance read/write |
| Drivers | List/detail, update, status |
| Customers | List/detail, create, update |
| Bookings | List/detail, create (internal), update |
| Trips | List/detail, status, stops read |
| Schedules | List/detail, status |
| Price rules | List/detail, create/update/status (admin) |
| Payments/refunds | List/detail, create, status/transition |
| Incidents | List/detail/create/update, driver trip report |

This is a substantial internal-operations core. It is enough to begin real integration.

---

## 12. Integration readiness verdict

### Can integration start?

**Yes, in a limited and properly sequenced way.** The backend offers a coherent authenticated core for internal operations. The frontend can be connected to it incrementally.

**No, it cannot be completed end-to-end yet.** The public portal, AI, reports, users, routes, expenses/debt, GPS, images, and several workflow commands have no API. Several screens depend on undecided business rules.

### What must be true before the first live screen?

1. CORS is resolved (port/proxy/allow-list).
2. A real API client with bearer auth and error handling exists.
3. Login stores a token and `GET /auth/me` drives the shell.
4. A route guard and a role-aware navigation model exist.
5. Wire types and mappers exist for the first module.

### Which module first?

**Auth + role-aware shell, then Vehicles.**

Why:

- Every private endpoint depends on a valid token and role.
- Vehicles is the most complete independent CRUD module.
- Vehicles has enforced status validation and maintenance sub-resources.
- It has no dependency on bookings, customers, or schedules.
- It exercises list, detail, create, update, patch, pagination, search, nullables, and error handling — enough to prove the whole integration stack.

Drivers/Customers follow because bookings and trips depend on their ids. Bookings follow because trips and schedules depend on bookings. Schedule comes last among core dispatch modules because its safety contract is OPEN.

A detailed phase plan is in `docs/FRONTEND_INTEGRATION_PLAN.md`.

---

## 13. Risk ranking

| Rank | Risk | Likelihood | Impact | Mitigation |
| --- | --- | --- | --- | --- |
| 1 | Teams wire UI to assumed contracts (booking code, statuses, price) | High | High | Use this contract; gate work on READY rows |
| 2 | Conflict rules remain undecided while schedule UI ships | High | High | Do not present schedule as conflict-safe; block safety claims |
| 3 | Timezone bugs in day filters and displays | High | Medium | Decide business timezone; centralise conversion; test around midnight |
| 4 | Money precision bugs mixing number/string | Medium | High | Decimal-safe money module; no float arithmetic |
| 5 | RBAC bypass assumed because UI hides buttons | Medium | High | Keep backend guards; test 403 paths; never rely on UI |
| 6 | CORS blocks first integration attempt | High | Medium | Resolve before Phase 0 exit |
| 7 | Driver/public routes ship with hardcoded identity | High | Medium | Derive from `me`; add guards; remove demo credentials |
| 8 | Pagination ignored, screens show partial data | Medium | Medium | Always use `total`/`skip`/`limit`; test >100 rows |
| 9 | Missing APIs underestimated | High | Medium | Treat 23 MISSING API features as separate approved work |
| 10 | Frontend accumulates ad-hoc mappers | High | Medium | One typed adapter layer per module |

---

## 14. Conclusion

- The backend is materially ahead of the frontend contract.
- The frontend is a high-fidelity prototype with one live health call.
- The internal operations core (vehicles, drivers, customers, bookings, trips, schedules, finance, incidents) is largely present, with specific gaps.
- The public portal, AI, reporting, users, routes, and several workflow features are not implementable from the current API.
- Integration should begin with auth/session and vehicles, then expand along real data dependencies.
- Nine features and at least twelve decisions are OPEN and must not be resolved by implementation guesswork.

**No code or configuration was changed by this analysis.**

---

## 15. Re-verification addendum — 2026-11-29

**Scope:** read-only. Backend `.py` sources were last modified 2026-11-04; seven frontend pages were modified 2026-11-09, after the original 2026-11-05 analysis. No Git diff exists for those pages because `frontend/` is untracked.

### 15.1 What did not change

- The 56 implemented `/api/v1` operations and their guards, schemas and filters are unchanged (backend sources untouched).
- The headline register counts — **26 READY / 10 PARTIAL / 23 MISSING API / 1 CONTRACT MISMATCH / 9 OPEN (69 features)** — remain valid as a backend-capability assessment.
- The frontend still calls exactly one endpoint (`GET /api/v1/health`); no screen is end-to-end READY.
- No auth/session/guard, no CRUD API client, no wire-type layer, no tests.

### 15.2 Corrections and new evidence

| Original item | Re-verified status |
| --- | --- |
| G4 "no mapper layer; mock-data.ts dead" | Mapper-layer gap stands; **"dead" is superseded** — `mock-data.ts` is now imported by 7 pages (`VehiclesPage:15`, `DriversPage:13`, `BookingsPage:14`, `CustomersPage:13-14`, `RoutesPage:12-13`, `SchedulePage:10-11`, `TripsPage:11-12`). |
| G1 CORS blocker | **Needs investigation, not a confirmed blocker.** `config.py:21` defaults to `5173` only; `backend/.env.example` also includes `http://localhost:3000`. Effective origins depended on the unread `backend/.env` at the time of that audit. Vite uses port `3000` with no proxy. A later read-only inspection recorded in §16 confirmed `.env` origin entries; this does not change the approved decision status. |
| F45 vehicle delete | Still **OPEN** (Q12). New local-only delete action exists at `VehiclesPage.tsx:150-154`; it has no API and must be hidden/gated in integration. |
| F28 schedule conflict preview | Still **MISSING API / OPEN** (Q6). `SchedulePage.tsx:14-28,62-77` now performs client-side overlap detection with a hard-coded 60-minute buffer against mock arrays. This is prototype logic, not an approved rule and not backend enforcement. |
| F19 quote / lock price | Still **PARTIAL**. `BookingsPage.tsx:135-157` writes local `quotedPrice`/`confirmedPrice` and status; the backend has no dedicated quote/lock action and no approved transition set (OPEN-1/OPEN-3). |
| F21 booking status workflow | Still **OPEN**. The UI now offers local quote/confirm/cancel dialogs (`BookingsPage.tsx:135-166`) and a `CANCELLED` tab (`20-27`); backend status remains free-form. |
| F49 driver creation | Still **PARTIAL / OPEN-11**. `DriversPage.tsx:111` invents `userId = u-${Date.now()}`; there is no user-provisioning API. |
| F68 driver incident report | Still **PARTIAL**. A real local incident dialog now exists (`TripsPage.tsx:196-216`, logic `71-79`) but still calls `alert()`-equivalent local state, not `POST /trips/{trip_id}/incidents`. |

### 15.3 Additional integration debt

Removing demo data is now a coordinated seven-screen task, not deletion of one unused file. Each screen's dialogs, validation, filters and simulated saves must be replaced with loading/empty/error/unauthorized states against real endpoints. No new backend API may be inferred from these mock interactions.

**No code or configuration was changed by this addendum.**

---

## 16. Business decision status addendum — 2026-11-29

**Scope:** documentation/contract record only. This addendum does **not** authorize TASK 14 or any source/configuration/database change.

The project owner response of 2026-11-29 is recorded canonically in `docs/BUSINESS_DECISION_MATRIX.md` using four explicit statuses:

1. `APPROVED`
2. `PROPOSED – PENDING APPROVAL`
3. `OPEN – BUSINESS DECISION REQUIRED`
4. `EXISTING IMPLEMENTATION – VERIFIED`

Effects on the gap register:

| Blocker / gap | Updated decision status | Effect |
| --- | --- | --- |
| B1 CORS | `APPROVED` approach; exact origins still required | Both backend allowlist and frontend proxy approved. JWT Bearer and `allow_credentials=false` approved. Read-only `.env` inspection confirms 5173/3000/127.0.0.1:5173 are configured, but config defaults and middleware still conflict with the approved decision. Do not treat as implemented until config/proxy changes are authorized. |
| Production secret | `APPROVED` | Environment-only secret and fail-fast production startup approved. Current insecure fallback remains a verified gap. |
| B2 booking code | `PROPOSED – PENDING APPROVAL` | Backend-generated non-guessable code desired; exact format/display rules still open. No field or API may be added yet. |
| B3 guest booking/lookup | Guest booking `PROPOSED`; lookup `OPEN` | Do not activate or implement. Identity verification, abuse prevention, rate limiting, and minimum response DTO require approval. |
| B5 pricing | `OPEN` | Keep `rule_payload` opaque; no tariff, rate, tax, discount, rounding, or priority may be invented. |
| B6 booking status workflow | `OPEN` | Current free-form statuses and `PENDING` default must not be silently renamed or normalized. Transition matrix in the decision register is for review only. |
| B7 conflict rules | `OPEN` | No arbitrary buffer/rest/maintenance values. The local 60-minute UI buffer is not an approved rule. |
| B8 timezone | `APPROVED` | `Asia/Ho_Chi_Minh` for display/input, UTC storage, IANA database. Current UTC day filter and naive health timestamp remain verified inconsistencies. |
| B9/B10 user provisioning/RBAC | `APPROVED` general principle; details `OPEN` | ADMIN creates staff/driver accounts; customer registration remains open; backend remains authoritative. API_SPEC permission rows for guest booking, driver trip lifecycle, booking workflow endpoints, logout/registration, and missing module endpoints require formal reconciliation; see decision matrix C-15 to C-20. |
| B11 AI approval | `APPROVED` principle; `PROPOSED` schema | Human approval mandatory; no autonomous consequential action. No table/API authorized. |
| B12 public fleet | `PROPOSED – PENDING APPROVAL` | Public catalogue remains unimplemented; field allowlist and image policy require approval. |
| B13 missing modules | mixed | Reports/notifications/expenses/debt/maps remain unimplemented; AI and audit have approved principles but no implementation authorization. |
| F45 vehicle delete | `APPROVED` general principle; `OPEN` details | Prefer deactivate/archive/soft delete. Permanent deletion requires explicit authorization. |
| Audit logging | `APPROVED` principle; `OPEN` retention/access | Event categories and record fields approved as a principle; no storage/API authorized. |

The headline register counts (26 READY / 10 PARTIAL / 23 MISSING API / 1 CONTRACT MISMATCH / 9 OPEN) remain unchanged. Approved principles do not convert a `MISSING API` or `OPEN` row to `READY` without implementation authorization.

**No code, configuration, database or environment value was changed by this addendum.**
