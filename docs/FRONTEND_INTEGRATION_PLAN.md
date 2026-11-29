# AI Smart Bus — Frontend Integration Plan

**Date:** 2026-11-05  
**Branch:** `feature/backend-foundation`  
**Task:** TASK 13 — read-only frontend/backend integration audit  
**Status:** Proposal for review. No code, dependency, configuration, database, or environment change was made.

**Inputs:** `docs/FRONTEND_INVENTORY.md`, `docs/API_INTEGRATION_CONTRACT.md`, `docs/INTEGRATION_GAP_ANALYSIS.md`.

---

## 1. Objective

Connect the existing React frontend to the implemented FastAPI backend in small, reviewable phases, without:

- Rebuilding the Antigravity UI.
- Inventing endpoints or business rules.
- Treating the frontend as an authorization boundary.
- Hiding missing backend work behind mock data.

The first goal is a trustworthy internal-operations client for the capabilities that are already READY. The public portal, AI, reporting, user administration, and route/fuel planning wait for decisions and backend delivery.

---

## 2. Starting point

| Fact | Implication |
| --- | --- |
| 21 screens, 18 page components, 3 shells | Reuse the existing UI; add data and state, do not redesign |
| 1 of 56 API operations used | Integration is a build-out, not a rewire |
| No auth/session/guard | Foundation work must come first |
| No API client for CRUD | Build one shared client, not per-page fetch calls |
| UI types are camelCase and incomplete | Add a wire-type + mapper layer |
| Money is `number`; API mixes number/string | Add a decimal-safe money module |
| Dates are browser-local; backend has no business timezone | Decide timezone before schedule integration |
| CORS allows `5173`; Vite runs `3000` | Resolve before the first live test |
| 26 READY / 10 PARTIAL / 23 MISSING / 1 MISMATCH / 9 OPEN | Only READY work can proceed without new decisions |

---

## 3. Principles

1. **Backend is authoritative.** The frontend may hide actions by role, but must handle `403`.
2. **No invented contract.** If a field or endpoint is missing, stop and raise it; do not fabricate it from local data.
3. **One adapter layer.** All snake_case→camelCase, money, date, and null conversion happens in one place.
4. **Empty is not fake.** Replace demo arrays with loading, empty, error, and unauthorized states.
5. **Small vertical slices.** Each phase ends with a working screen against the real API.
6. **No parallel edits to the same files.** Backend and frontend work is coordinated by contract, per project rules.
7. **Decisions are explicit.** OPEN items are gated, not silently implemented.

---

## 4. Recommended module order

The order follows real data dependencies, not screen prominence.

| Order | Module | Depends on | Why here | Status mix | Relative size |
| --- | --- | --- | --- | --- | --- |
| 0 | Integration foundation | — | Every private call needs auth, client, types, states | — | M |
| 1 | Auth + role-aware shell | Foundation | Unlocks every private endpoint and prevents hardcoded identity | 2 READY, 1 PARTIAL, 2 MISSING, 1 OPEN | S–M |
| 2 | Vehicles + maintenance | Auth | Most complete independent CRUD; proves the whole stack | 6 READY, 1 MISSING, 1 OPEN | M |
| 3 | Drivers + Customers | Auth | Bookings/trips depend on their ids; low contract risk | 6 READY, 1 PARTIAL, 3 MISSING/OPEN | M |
| 4 | Bookings | Customers, Vehicles, Drivers (for display) | Core revenue flow; unlocks trips and finance | 3 READY, 1 PARTIAL, 2 MISSING, 1 MISMATCH, 1 OPEN | M–L |
| 5 | Trips + Driver trips | Bookings, Vehicles, Drivers | Execution flow; depends on booking ids | 3 READY, 1 PARTIAL, 2 MISSING | M–L |
| 6 | Schedule | Vehicles, Drivers, Trips, Bookings | Highest business-rule risk; must not claim conflict safety | 2 READY, 2 PARTIAL, 3 MISSING, 1 OPEN | L |
| 7 | Finance | Bookings | Payments/refunds need bookings; price rules independent | 2 READY, 2 MISSING | M |
| 8 | Deferred modules | Decisions + new APIs | Cannot start honestly | 0 READY | — |

**Why Auth first:** every private endpoint requires a bearer token, and the shell needs a real role to avoid showing admin navigation to drivers.

**Why Vehicles second:** it is the only module with a complete, independent, enforced-enum CRUD surface. It exercises list, detail, create, update, patch, pagination, search, nullables, and errors without waiting on customers or bookings.

**Why Schedule later:** the backend does not enforce overlap, rest gaps, maintenance conflicts, or capacity. Integrating a Gantt too early would visually imply a safety guarantee that does not exist.

**Why Finance after Bookings:** payments and refunds reference `booking_id`; the ledger is not useful before bookings exist.

---

## 5. Phase 0 — Integration foundation

**Goal:** make one authenticated request from the real UI and have a reusable, testable path for all later modules.

### Work items

1. **Resolve CORS** (owner decision, not a silent frontend workaround):
   - Align Vite dev port with the backend allow-list, or
   - Add a Vite dev proxy, or
   - Extend backend `BACKEND_CORS_ORIGINS`.
   Pick one; document it; do not leave two incompatible defaults.
2. **Extend the API client:**
   - Base URL + `/api/v1` composition.
   - JSON request helper with method, query, body, headers.
   - Bearer token injection.
   - Timeout/abort.
   - Normalised error object: HTTP status + `detail` (string or array).
   - Central `401` handling hook.
3. **Session layer:**
   - Token storage decision (memory + `sessionStorage`/`localStorage`; document the trade-off).
   - Absolute expiry derived from `expires_in`.
   - `AuthProvider` exposing `user`, `role`, `isAuthenticated`, `login`, `logout`, `isLoading`.
   - Bootstrap from stored token via `GET /auth/me`.
   - On `401`: clear session, redirect to `/login` with a return path.
4. **Route protection:**
   - `ProtectedRoute` with allowed roles.
   - `/admin/*` requires ADMIN or STAFF.
   - `/driver/*` requires DRIVER (decide whether ADMIN/STAFF may preview).
   - Redirect unauthenticated users to `/login`; redirect wrong-role users to a safe page.
5. **Role-aware shell:**
   - Replace hardcoded "Admin Quản Trị" and driver identity with `me`.
   - Filter admin navigation by role.
   - Remove or gate "Về Admin" for drivers.
6. **Wire types and mappers:**
   - `types/api.ts` mirrors the OpenAPI schemas.
   - `types/ui.ts` keeps the screen model.
   - One mapper per entity; no field conversion inside JSX.
   - Handle nullable fields and unknown status strings.
7. **Formatting utilities:**
   - Decimal-safe money parse/format (accept number or string).
   - ISO date/time parse with an explicit timezone policy placeholder.
   - `formatVND` accepts the normalised money type, not raw `number`.
8. **Data-fetching pattern:**
   - Choose the smallest approach consistent with project approval (hook-based fetch wrapper or an approved query library).
   - Standard `{data, loading, error, refetch}` contract.
   - Loading skeleton, empty state, error state, unauthorized state.
9. **Test harness:**
   - Add a runner and a first test for mappers/money/date.
   - Add a contract smoke test for health and login.
10. **Demo cleanup:**
    - Remove prefilled credentials from `LoginPage`.
    - Remove or isolate the dead `mock-data.ts`.
    - Do not delete page-local demo arrays until their screen is integrated; deleting early removes the visual reference the UI team owns.

### Acceptance criteria

- [ ] A browser on the chosen dev origin can call `GET /api/v1/health` without CORS errors.
- [ ] Login stores a token only after a successful API response.
- [ ] Reloading the app restores the session from `GET /auth/me`.
- [ ] An expired/invalid token produces one redirect to `/login`, not a redirect loop.
- [ ] An ADMIN sees admin navigation; a DRIVER does not.
- [ ] A DRIVER opening `/admin/vehicles` is redirected, and the backend would still reject the call if attempted.
- [ ] Mapper tests cover snake_case, nulls, money strings, and unknown statuses.
- [ ] The client never logs tokens or full customer PII.

### Explicitly not in this phase

- No business screen is declared integrated.
- No new backend endpoint is assumed.
- No design-system change.

---

## 6. Phase 1 — Auth and role-aware shell

**Endpoints:** `POST /api/v1/auth/login`, `GET /api/v1/auth/me`.

### Work items

- Wire the login form to the API (email only).
- Correct the label from "email or phone" to "email".
- Show field-level `422` errors and a generic `401` message.
- Store user + role; redirect by role:
  - ADMIN/STAFF → `/admin/dashboard`
  - DRIVER → `/driver/trips`
  - CUSTOMER → a customer-appropriate destination (pending OPEN-5; until then show a clear "portal not available" state, not the admin shell).
- Implement client-side logout (discard token) and label it accurately; there is no server logout endpoint.
- Hide the "forgot password" link until F05 exists, or show a "contact administrator" message.
- Remove the demo credential defaults.

### Acceptance criteria

- [ ] Valid credentials produce a token and a real `me` identity.
- [ ] Invalid credentials show a safe error; no token is stored.
- [ ] Inactive user is rejected.
- [ ] Role-based redirect works for all four roles.
- [ ] Logout clears the session and protected routes become inaccessible.
- [ ] No admin nav or admin route is rendered for a DRIVER.
- [ ] `401` on any later request returns the user to login once.

### Known limitations

- No refresh endpoint; the session simply expires after 30 minutes.
- No server logout; token invalidation is not possible until an endpoint or denylist exists.
- No password reset/registration (F05/F06).
- CUSTOMER landing is blocked by OPEN-5.

---

## 7. Phase 2 — Vehicles and maintenance

**Endpoints:**

- `GET /api/v1/vehicles/`, `GET /api/v1/vehicles/{id}`
- `POST /api/v1/vehicles/`, `PUT /api/v1/vehicles/{id}`, `PATCH /api/v1/vehicles/{id}/status`
- `GET /api/v1/vehicles/{id}/maintenance`, `POST /api/v1/vehicles/{id}/maintenance`
- `GET /api/v1/maintenance`, `GET /api/v1/maintenance/{id}`, `PUT /api/v1/maintenance/{id}`

### Work items

- Replace the static table with paginated server data.
- Server-side `search` and `status`.
- Detail drawer/page with the real fields, including nullables.
- Create/edit forms with required-field validation and plate normalization feedback.
- Status actions restricted to `AVAILABLE/RESERVED/IN_TRIP/MAINTENANCE/INACTIVE`; show `400` on invalid transitions.
- Maintenance tab: list, create, update; money fields as strings.
- Explicitly omit images/documents and delete (F44/F45 missing/open).

### Acceptance criteria

- [ ] List uses `skip`/`limit` and displays `total`; a 100+ row dataset pages correctly.
- [ ] Search and status filters are sent to the API, not applied only to the current page.
- [ ] Detail shows every returned field with correct null handling.
- [ ] Create normalizes/uppercases the plate and surfaces duplicate-plate `400`.
- [ ] Update sends only changed fields (`exclude_unset` semantics).
- [ ] Invalid status is rejected by the backend and shown to the user.
- [ ] Maintenance create/update works and decimal strings render correctly.
- [ ] No image, document, or delete action is presented as functional.
- [ ] The table does not assume a stable order.

### Known limitations

- Vehicle responses are untyped in OpenAPI; maintain a local schema/snapshot test until typed responses exist.
- No vehicle delete; use `is_active=false` only if the product approves deactivation as the delete semantic (OPEN-10).

---

## 8. Phase 3 — Drivers and Customers

**Endpoints:**

- Drivers: `GET /drivers`, `GET /drivers/{id}`, `PUT /drivers/{id}`, `PATCH /drivers/{id}/status`
- Customers: `GET /customers`, `GET /customers/{id}`, `POST /customers`, `PUT /customers/{id}`

### Work items

- Drivers: list, search/status, detail, update, status.
- Customers: list, search, detail, create, update.
- Field mapping for joined driver `full_name`/`phone`/`email`.
- Customer phone normalization/validation before submit.
- Status strings rendered safely; driver status is not an enum.
- Defer driver create until `user_id` provisioning is decided (OPEN-11); if a user must be created first, that is a separate backend/contract item.
- Defer completed-trip/rating aggregates and customer 360/history (F50/F54/F55).

### Acceptance criteria

- [ ] Driver list/detail/update/status work against real roles (create hidden for STAFF).
- [ ] STAFF attempting driver create receives `403` and the UI never offers it.
- [ ] Customer create validates phone and surfaces `422` detail array.
- [ ] Customer update is partial and preserves omitted fields.
- [ ] No fake trip count, rating, spend, debt, or loyalty metric is shown as real.
- [ ] Empty search results show an empty state, not demo rows.

### Known limitations

- No driver create end-to-end without a user (OPEN-11).
- No customer self-profile (OPEN-5).
- No customer history/360 (F54/F55).

---

## 9. Phase 4 — Bookings

**Endpoints:**

- `GET /bookings`, `GET /bookings/{id}`, `POST /bookings`, `PUT /bookings/{id}`, `PATCH /bookings/{id}/status`

### Work items

- List with server-side status filter and search; remove the four hardcoded tab counts.
- Detail view with real fields and nullable return time.
- Internal create for ADMIN/STAFF: select a real customer, pickup, destination, times, passenger count, requested capacity, notes.
- Update prices through PUT only if the product approves that as the quote mechanism (OPEN-3).
- Customer-scoped behaviour: a CUSTOMER sees only their bookings; never render another customer's data.
- Remove the fake booking code column or replace it with the UUID until OPEN-12 decides a code.
- Do not build status-transition actions until OPEN-1 defines the workflow.
- Do not fake vehicle/driver/paid amount. Either:
  - Request a composed booking response (proposed contract change), or
  - Join trips/payments explicitly, with pagination and loading states. Do not hide N+1 calls behind a table row.
- Customer quote confirmation (F22) and assignment (F23) stay disabled/hidden.

### Acceptance criteria

- [ ] ADMIN/STAFF list and detail show real data; CUSTOMER list is scoped to their own profile.
- [ ] A CUSTOMER without a linked profile receives a clear error, not an empty table.
- [ ] Internal create requires `customer_id` and succeeds with valid data.
- [ ] New bookings appear as `PENDING` regardless of UI input.
- [ ] CUSTOMER cannot set prices; attempts do not change server data.
- [ ] `return_time < departure_time` produces a readable `422`.
- [ ] No booking code, plate, driver, or paid amount is fabricated.
- [ ] Status actions are absent until the workflow is approved.

### Decision gate

Before this phase completes, the product owner must decide:

- OPEN-1 booking statuses/transitions.
- OPEN-3 quote/lock and pricing rules.
- OPEN-12 booking code policy.
- Whether the booking list gets a composed response or the UI performs explicit joins.

---

## 10. Phase 5 — Trips and driver execution

**Endpoints:**

- `GET /trips`, `GET /trips/{id}`, `GET /trips/{id}/stops`
- `PATCH /trips/{id}/status`
- `POST /trips`, `PUT /trips/{id}`
- `POST /trips/{id}/incidents` (driver report)

### Work items

- Admin trip list/detail with booking/vehicle/driver filters.
- Trip create/update with a clear warning that conflict/capacity checks are not enforced.
- Status update via generic PATCH; do not imply a validated lifecycle.
- Trip stops read-only display; no check-in/write UI.
- Driver portal:
  - Scope trips to the logged-in driver.
  - Replace hardcoded identity/vehicle with `me` + trip data.
  - Remove or rename the four identical tabs. Build a real schedule/profile later; do not render the trip screen under false labels.
  - Incident form: trip id, `incident_type`, `category`, `description`, optional `occurred_at`; call the real endpoint.
  - Remove the fake GPS toggle or label it "not available".
- Remove the fake "Lịch an toàn" badge and the static conflict banner unless backed by a real endpoint.

### Acceptance criteria

- [ ] A DRIVER sees only their own trips; direct access to another trip returns `403`/`404` and is shown safely.
- [ ] Admin trip list filters by booking/vehicle/driver.
- [ ] Trip detail shows joined plate/driver and nullable actual times.
- [ ] Stops display in `stop_order`.
- [ ] Driver incident report creates a real incident linked to the trip.
- [ ] No UI claims conflict safety, live GPS, or lifecycle enforcement.
- [ ] Driver schedule/profile routes no longer show the trip screen; they show an honest "not available yet" state or are removed from navigation.

### Known limitations

- Lifecycle commands (`start`, `arrive-pickup`, `complete`) are missing (F36).
- Stop writes are missing (F37).
- GPS is missing (F69).
- Conflict/capacity enforcement is OPEN (OPEN-6).

---

## 11. Phase 6 — Schedule

**Endpoints:** `GET /schedules`, `GET /schedules/{id}`, `POST /schedules`, `PUT /schedules/{id}`, `PATCH /schedules/{id}/status`.

### Preconditions

Do not start the interactive Gantt until:

- OPEN-6 (conflict/rest/maintenance/capacity rules) is decided.
- The business timezone is decided (OPEN-7).
- Either a range query or an agreed N-day fetch strategy exists.

### Work items

- Read-only day view using `date` and `vehicle_id`/`driver_id`.
- Detail panel with real fields.
- Status update.
- Create/update only after conflict rules are approved; otherwise hide the action.
- Remove the conflict banner, "safe schedule" indicator, and suggestion/availability UI until a real endpoint exists.
- Week/month view: either wait for a range endpoint or explicitly fetch each day with a visible limitation. Do not silently show partial data.

### Acceptance criteria

- [ ] Day view matches API schedules for the selected date and resource.
- [ ] The UTC-day limitation is documented in the UI or eliminated by a timezone fix.
- [ ] No conflict count, suggestion, or "safe" claim is fabricated.
- [ ] Status updates persist.
- [ ] Create/update is unavailable until the conflict contract is approved.
- [ ] Cancel is unavailable until a command/semantics exist.

---

## 12. Phase 7 — Finance

**Endpoints:**

- Price rules: `GET/POST/PUT /price-rules`, `PATCH /price-rules/{id}/status`
- Payments: `GET/POST /payments`, `PATCH /payments/{id}/status`
- Refunds: `GET/POST /refunds`, `PATCH /refunds/{id}/status`

### Work items

- Price-rule list/detail; create/update/status for ADMIN only; STAFF read-only.
- Explain `rule_payload` only as far as the approved pricing contract allows.
- Payment ledger with decimal strings and computed refund fields.
- Refund creation and the enforced transitions `PENDING→APPROVED/REJECTED`, `APPROVED→SUCCEEDED/FAILED`.
- Show `refunded_amount`, `committed_refund_amount`, `remaining_refundable_amount` from the API; do not recompute client-side as the source of truth.
- Do not present payment status as gateway authorization.
- Defer expenses and debt (F59/F60).

### Acceptance criteria

- [ ] STAFF can read price rules but receives `403` on write; the UI reflects that.
- [ ] Money fields parse from strings and format correctly.
- [ ] Invalid refund transitions are rejected and shown without corrupting the row.
- [ ] Successful refund updates the payment's refunded/remaining amounts.
- [ ] No expense, debt, profit, or cash-flow figure is fabricated.
- [ ] No real payment is implied; status remains manual.

---

## 13. Phase 8 — Deferred modules

These start only after explicit product decisions and backend delivery. They must not be built against mocks.

| Module | Blocking decision / missing API | Entry condition |
| --- | --- | --- |
| Public fleet on Home | OPEN-4; public vehicle endpoint | Approved public catalogue contract |
| Public booking | OPEN-2; guest create | Approved guest identity/anti-abuse rules |
| Public lookup | OPEN-2/OPEN-12; guest lookup + code | Approved lookup mechanism |
| Customer portal | OPEN-5; self-profile | Approved customer scope |
| AI Assistant | OPEN-8; chat/parse/approve APIs | Approved human-approval and audit design |
| Reports/Dashboard | report/aggregate APIs | Approved KPI definitions |
| Excel export | export API | Approved report contract |
| Users/RBAC admin | OPEN-9/OPEN-11; user CRUD | Approved admin policy |
| Routes/Maps/Fuel | maps/fuel APIs | Approved provider and pricing formula |
| Notifications | notification API | Approved channel/consent policy |
| Expenses/Debt | finance APIs | Approved accounting model |
| Vehicle images | upload/document API | Approved storage/security policy |
| GPS sharing | location API | Approved privacy/retention policy |
| Trip lifecycle | command APIs | Approved state machine |
| Schedule conflict safety | OPEN-6 + enforcement | Approved conflict rules |

---

## 14. Dependency graph

```text
Phase 0 Foundation
   │
   ├── Phase 1 Auth + Shell
   │        │
   │        ├── Phase 2 Vehicles ──────────────┐
   │        │                                  │
   │        ├── Phase 3 Drivers + Customers ───┤
   │        │                                  │
   │        └── Phase 7 Finance (price rules)  │
   │                                           │
   └───────────────────────────────────────────┴── Phase 4 Bookings
                                                        │
                                                        ├── Phase 5 Trips / Driver
                                                        │        │
                                                        │        └── Phase 6 Schedule
                                                        │
                                                        └── Phase 7 Finance (payments/refunds)
```

Hard dependencies:

- Everything private depends on Phase 0 + Phase 1.
- Bookings depend on Customers (create requires `customer_id` for staff).
- Trips depend on Bookings, Vehicles, Drivers.
- Schedule depends on Vehicles, Drivers, and optionally Trips/Bookings.
- Payments/refunds depend on Bookings.

Soft dependencies:

- Dashboard KPIs depend on several modules; keep health only until aggregates exist.
- Reports depend on finance and operations data; defer.

---

## 15. Cross-cutting workstreams

These run through every phase, not as a separate phase.

| Workstream | Deliverable | Done when |
| --- | --- | --- |
| Contract | Generated OpenAPI types where possible; local schemas for untyped vehicles | Every request/response has a typed boundary |
| Mapping | Entity mappers + tests | No JSX contains field renaming or `Number(...)` on money |
| Money | Decimal-safe parse/format | Booking, payment, refund, maintenance all render and compare correctly |
| Time | Single timezone policy + conversion utilities | Day filters and displays agree with the business timezone |
| Auth | Token lifecycle, 401 handling, role guards | No private screen renders without a session |
| Errors | Normalised error object + UI patterns | 400/401/403/404/409/422 are distinguishable |
| UX states | Loading, empty, error, unauthorized, disabled | Every integrated screen has all five |
| Testing | Unit + contract + smoke + negative paths | Each phase exits with tests |
| Security | No token/PII logging; least-privilege UI | Review passes |
| Accessibility | Keyboard/focus for new forms and dialogs | Existing design standards maintained |

---

## 16. Test strategy

### Unit

- Mappers: snake_case→camelCase, nulls, nested customer fields.
- Money: number vs string, zero, large values, refund arithmetic.
- Date: ISO parse, timezone display, date-only fields, UTC day boundaries.
- Status rendering: unknown values do not crash.

### Contract

- Login response shape and `expires_in`.
- Pagination envelope for each list.
- Error shape for `detail` string and array.
- Vehicle payload snapshot (because OpenAPI has no schema).
- Refund transition matrix.

### Integration smoke (per phase)

- Login as each role.
- Happy path list → detail → create → update → status.
- Negative: no token (`401`), wrong role (`403`), unknown id (`404`), invalid body (`422`), duplicate/conflict (`400`/`409`).
- Pagination: create/fetch more than one page.
- Search/filter: results match server, not the current page only.

### End-to-end core path (after Phase 7)

1. Login as ADMIN.
2. Create a customer.
3. Create a vehicle.
4. Create a booking for that customer.
5. Create a trip linking booking, vehicle, and driver.
6. Read trip stops.
7. Create a payment.
8. Create and approve a refund.
9. Verify payment refund aggregates.
10. Login as DRIVER and verify only the assigned trip is visible.
11. Report an incident from the trip.
12. Verify ADMIN sees the incident.

### Non-functional

- No token in console/localStorage logs (if storage is used, document and test the trade-off).
- Large list performance with max `limit=1000`.
- Network failure and timeout UX.
- Session expiry mid-form.

**Prerequisite:** the frontend currently has no test runner. Add one in Phase 0 after approval.

---

## 17. Contract changes to request (not implemented here)

These are proposals for the backend/product owner. They are not commitments and must go through the normal approval process.

| # | Proposal | Reason | Blocked feature |
| --- | --- | --- | --- |
| C1 | Replace vehicle `response_model=dict` with `VehicleResponse` | Generated types and stable docs | F38–F43 |
| C2 | Add `booking_code` or formally adopt UUID-only UI | UI and lookup assume a code | F10/F20/F22 |
| C3 | Add a composed booking read model (assignment + payment summary) | Table needs plate/driver/paid amount | F20 |
| C4 | Define booking status enum + transition rules | Backend accepts anything; UI cannot choose actions | F21 |
| C5 | Add schedule range query + conflict-preview endpoint | Gantt week/month and safety UX | F27/F28 |
| C6 | Enforce overlap/rest/maintenance/capacity in schedule/trip writes | Core business rule | F31/F35 |
| C7 | Add trip lifecycle command endpoints and stop writes | Driver execution | F36/F37 |
| C8 | Add customer self-profile and guest lookup | Public/customer portal | F10/F56 |
| C9 | Add user provisioning/management | Driver create and Users screen | F49/F66 |
| C10 | Add report/aggregate endpoints | Dashboard/reports | F15/F64 |
| C11 | Add typed error codes | Reliable UI branching | All screens |
| C12 | Define business timezone and schedule day semantics | Correct day filters | F27 |

Any of these changes the backend contract and must be coordinated before frontend work depends on it.

---

## 18. Risks and mitigations

| Risk | Mitigation |
| --- | --- |
| UI ships with demo data mistaken for real data | Phase exit requires all demo arrays on that screen removed/replaced |
| Missing APIs are "filled in" with guesses | Gate on the READY register; escalate MISSING/OPEN rows |
| Conflict safety is implied | Remove safety badges; do not show conflict UI until F28/F31 exist |
| Timezone bugs | Decide policy in Phase 0/1; test 23:30–00:30 and UTC boundaries |
| Money precision | Decimal-safe module; never float arithmetic |
| Auth bypass assumed from hidden buttons | Backend tests for 401/403; route guards are UX only |
| CORS blocks day one | Make CORS resolution the first Phase 0 task |
| Per-page ad-hoc mapping | Single mapper layer + tests |
| Scope creep into public/AI/reporting | Deferred list is explicit; requires decisions |
| Frontend and backend edit same files | Separate ownership; coordinate contract changes first |

---

## 19. Indicative sizing

Relative only; not a schedule commitment.

| Phase | Size | Notes |
| --- | --- | --- |
| 0 Foundation | M | Client, auth, guards, mappers, states, tests |
| 1 Auth + shell | S–M | Small surface, high leverage |
| 2 Vehicles | M | Full CRUD + maintenance + untyped payload handling |
| 3 Drivers + Customers | M | Two CRUD modules, one blocked create |
| 4 Bookings | M–L | Contract mismatch and workflow decision |
| 5 Trips + Driver | M–L | Scoping, incident form, honest limitations |
| 6 Schedule | L | Gantt, timezone, conflict decision |
| 7 Finance | M | Decimal handling, refund state machine |
| 8 Deferred | XL | Separate approval and backend delivery |

Core Phases 0–7 are the only ones that can be planned against the current API. Phase 8 is not estimable until decisions are made.

---

## 20. Definition of done (per module)

A module is done only when:

- [ ] It uses real API data for every displayed business value.
- [ ] Demo/mock values are removed from that screen.
- [ ] All four roles are tested where relevant.
- [ ] `401`, `403`, `404`, `409`, and `422` are handled distinctly.
- [ ] Pagination, search, and filtering are server-side.
- [ ] Money and dates use the shared adapters.
- [ ] Nullable fields do not render as `"null"`/`NaN`.
- [ ] Unknown statuses render safely.
- [ ] Loading, empty, error, unauthorized, and disabled states exist.
- [ ] No UI claims a capability the backend does not have.
- [ ] No token or full PII is logged.
- [ ] Tests cover the happy path and at least one negative path.
- [ ] Contract changes, if any, are documented and approved.

---

## 21. Final recommendation

**Integration can start now, but only with Phase 0 and Phase 1.** The backend provides a real authenticated internal-operations core; the frontend provides a usable UI shell. The gap is the connecting layer.

Recommended sequence:

1. **Phase 0** — resolve CORS, build the API client, session, guards, mappers, states, and tests.
2. **Phase 1** — login, `me`, role-aware shell, logout.
3. **Phase 2** — Vehicles, as the first proof that the full stack works.
4. **Phase 3** — Drivers and Customers.
5. **Phase 4 onward** — only after the relevant OPEN decisions are made.

Do **not** start with Home, Bookings, Schedule, AI, Reports, Users, or Routes. The first three carry unresolved public/workflow/safety contracts; the last four have no API.

This plan intentionally leaves 23 features as MISSING API and 9 as OPEN. That is the honest state of the system, and it is the right baseline for the next review.

**No files outside `docs/` were created or modified by TASK 13.**

---

## 22. Re-verification addendum — 2026-11-29 (plan still valid, with corrections)

**Scope:** read-only. Backend sources unchanged since 2026-11-04; seven frontend pages modified 2026-11-09. The recommended phase order (§4) is unchanged: Foundation → Auth/shell → Vehicles → Drivers/Customers → Bookings → Trips/Driver → Schedule → Finance → deferred.

### 22.1 Corrections to Phase 0

- §5 item 10 ("remove or isolate the dead `mock-data.ts`") is superseded: `mock-data.ts` is now imported by **7** pages (`VehiclesPage`, `DriversPage`, `BookingsPage`, `CustomersPage`, `RoutesPage`, `SchedulePage`, `TripsPage`). It must not be deleted or emptied until each importing screen has a real data source.
- §5 item 1 (CORS) is now **approved in approach but not implemented**: `config.py:21` defaults to ports `5173`; `backend/.env.example` and a later read-only `.env` inspection include `http://localhost:3000`. JWT Bearer, explicit backend allowlist, frontend dev proxy, and `allow_credentials=false` are approved. No proxy/config change is authorized until TASK 14 is explicitly approved.
- Remaining Phase 0 work (API client, session, guards, wire types/mappers, decimal money, explicit timezone placeholder, states, tests) is unchanged.

### 22.2 Phase-specific gates added by the 2026-11-09 UI changes

| Phase | New gate |
| --- | --- |
| Phase 2 — Vehicles | Add/edit dialogs and local delete (`VehiclesPage.tsx:150-154`) exist. Wire add/edit to `POST/PUT /vehicles/`; keep delete hidden until Q12 is approved. Replace simulated 800 ms saves with real loading/error states. |
| Phase 3 — Drivers/Customers | `DriversPage.tsx:111` invents `userId = u-${Date.now()}`. Do not call `POST /drivers` with such a value; driver provisioning remains OPEN-11. Customer dialogs map cleanly to `POST/PUT /customers`. |
| Phase 4 — Bookings | Local quote/confirm/cancel and generated booking codes (`BookingsPage.tsx:109,135-166`) must be disabled or replaced. The backend has no booking code, no customer confirmation endpoint and no approved status transitions (OPEN-1/OPEN-12). Create still needs a real `customer_id`. |
| Phase 5 — Trips/Driver | The local incident dialog (`TripsPage.tsx:196-216`) is the natural place to call `POST /trips/{trip_id}/incidents`; it is currently not wired. |
| Phase 6 — Schedule | `SchedulePage.tsx:14-28,62-77` implements a client-side overlap check with a hard-coded 60-minute buffer against mock data. Remove or clearly label it as non-authoritative before any real schedule screen; Q6 (rest/buffer) remains OPEN and the backend enforces no overlap. |
| Phase 7 — Finance | No change; local route-price estimator (`RoutesPage.tsx:50-57`) belongs to the deferred maps/pricing group, not to payments/refunds. |

### 22.3 Unchanged verdict

Integration can start with Phase 0 + Phase 1 only. No new backend endpoint or business decision was introduced by the 2026-11-09 UI work. The 23 MISSING API and 9 OPEN classifications stand, and the public portal, AI, reports, users, routes, expenses/debt, GPS, images and exports remain blocked.

**No code, dependency, configuration, database or environment value was changed by this addendum.**

---

## 23. Business decision status pointer — 2026-11-29

The project owner response of 2026-11-29 is recorded in `docs/BUSINESS_DECISION_MATRIX.md`. The phase plan is not changed by that response, but every gate must now respect the four explicit statuses: `APPROVED`, `PROPOSED – PENDING APPROVAL`, `OPEN – BUSINESS DECISION REQUIRED`, and `EXISTING IMPLEMENTATION – VERIFIED`.

Practical effects on this plan:

- Approved principles — CORS approach, production secret handling, business timezone, delete/deactivate general principle, ADMIN user provisioning, AI safety principle, audit logging principle — do not become implementable until TASK 14 is explicitly authorized.
- Guest booking, guest lookup, booking code, public vehicle catalogue, and detailed AI suggestion schema remain proposed/open; related screens must stay gated.
- Pricing, trip cardinality, conflict/rest rules, status transitions, financial rules, retention/access policies, and per-resource delete policies remain open; do not implement inferred values.
- The schedule screen’s 60-minute buffer and booking page’s local code/quote/confirm/cancel flows remain non-authoritative prototypes.
- CORS is approved as both backend allowlist and frontend dev proxy with JWT Bearer and `allow_credentials=false`; current middleware still allows credentials and the Vite proxy is absent.

**No source, configuration, database or environment change is authorized by this addendum.**
