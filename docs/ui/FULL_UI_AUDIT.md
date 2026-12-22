# AI SMART BUS – Full UI Audit (Phase A)

Date: 2026-12-22 · Branch `feature/frontend-integration` · HEAD `702b5ff` (local = remote) ·
working tree clean apart from other sessions' untracked `.agent/`, `.agents/`, `docs/audit/task16-screenshots/*`.

Method: the route table was read from `frontend/src/routes/index.tsx`. Each page, the three layouts and the shared components were read in the source.
The API calls were taken from `frontend/src/services/*.ts` and checked against the backend endpoint files.
Baseline screenshots were taken of 21 route/role combinations at 375, 1024 and 1366 px, in headless Chrome against the real backend
(test DB `ai_smart_bus_test`, AI provider disabled). Result: 0 horizontal overflow, 0 console errors.

## 1. Route inventory

| # | Route | Layout | Roles (frontend guard / backend) | Page file | API used | Current UI state |
|---|---|---|---|---|---|---|
| 1 | `/` | Public | everyone | `public/HomePage.tsx` | none | Marketing hero + 3 static fleet cards. **Unverified claims** (models, amenities, "có mặt trước 30 phút", "hóa đơn VAT", "bằng D/E trên 5 năm"). |
| 2 | `/book` | Public | everyone (form) / CUSTOMER token to submit | `public/BookingRequestPage.tsx` | `/ai/customer/booking-draft`, `/bookings` | AI chat + manual form. Hardcoded hotline `tel:0912345678`. |
| 3 | `/lookup` | Public | everyone | `public/BookingLookupPage.tsx` | none (no API, D-04 open) | Form looks usable but cannot look anything up; only explains after submit. |
| 4 | `/my-bookings`, `/my-bookings/:id` | Public | CUSTOMER / backend scopes to caller | `public/MyBookingsPage.tsx` | `/bookings`, `/bookings/{id}` | Works; plain list, basic detail. |
| 5 | `/profile` | Public | all 4 roles | `public/ProfilePage.tsx` | `/customers/me`, `/auth/change-password` | **Redesigned in TASK 22.** |
| 6 | `/driver-application` | Public | CUSTOMER | `public/DriverApplicationPages.tsx` | `/driver-applications` | **Redesigned in TASK 22.** |
| 7 | `/my-driver-application` | Public | CUSTOMER, DRIVER | same | `/driver-applications/me`, `/cancel` | **Redesigned in TASK 22.** |
| 8 | `/login` | none | everyone | `auth/LoginPage.tsx` | `/auth/login` | **Redesigned in TASK 22.** |
| 9 | `/register` | none | everyone | `auth/RegisterPage.tsx` | `/auth/register` | **Redesigned in TASK 22.** |
| 10 | `/admin` → `/admin/dashboard` | Admin | ADMIN, STAFF | `admin/DashboardPage.tsx` | list totals of 5 resources + trip/booking status totals | 9 equal stat cards + recent pending list + health card. No chart, no alerts. |
| 11 | `/admin/bookings` | Admin | ADMIN, STAFF | `admin/BookingsPage.tsx` (867 l.) | `/bookings` CRUD + status | Card list, filters, detail/edit dialogs, payments/refunds sections. |
| 12 | `/admin/booking-analytics` | Admin | ADMIN, STAFF | `admin/BookingAnalyticsPage.tsx` | `/bookings/analytics`, `/ai/booking-analytics/ask` | Recharts bar charts, flags, AI Q&A. |
| 13 | `/admin/ai-assistant` | Admin | ADMIN, STAFF | `admin/AIAssistantPage.tsx` (882 l.) | `/ai/parse-booking`, `/ai/availability`, `/ai/time-slots`, `/ai/confirm`, `/ai/usage` | Draft → edit → confirm flow; 503 when AI disabled is handled. |
| 14 | `/admin/schedule` | Admin | ADMIN, STAFF | `admin/SchedulePage.tsx` (807 l.) | `/schedules` CRUD + status | List by day, conflict banner. No calendar grid. |
| 15 | `/admin/trips` | Admin | ADMIN, STAFF | `admin/TripsPage.tsx` (896 l.) | `/trips` CRUD + status + stops | Card list, create/edit dialogs. |
| 16 | `/admin/vehicles` | Admin | ADMIN, STAFF | `admin/VehiclesPage.tsx` | `/vehicles` CRUD + status, `/vehicles/{id}/maintenance` | Card grid with KPI strip (KPIs from API totals; see correction in item 5.6). |
| 17 | `/admin/drivers` | Admin | ADMIN, STAFF | `admin/DriversPage.tsx` | `/drivers` CRUD + status | Table. |
| 18 | `/admin/customers` | Admin | ADMIN, STAFF | `admin/CustomersPage.tsx` | `/customers` CRUD | Table. |
| 19 | `/admin/finance` | Admin | ADMIN, STAFF (writes ADMIN per endpoint) | `admin/FinancePage.tsx` + `domain/payments-section.tsx`, `refunds-section.tsx` | `/payments`, `/refunds`, `/price-rules` | Stacked sections, no tabs. |
| 20 | `/admin/operations` | Admin | ADMIN, STAFF | `admin/OperationsPage.tsx` | `/incidents`, `/maintenance` | Stacked sections, no tabs; incident list limited to 100. |
| 21 | `/admin/routes` | Admin | ADMIN, STAFF | `admin/DeferredPage.tsx` | none | "Deferred" notice. `RoutesPage.tsx` exists **unrouted and uses `lib/mock-data.ts`** (must stay unrouted). |
| 22 | `/admin/reports` | Admin | ADMIN, STAFF | `admin/DeferredPage.tsx` | none | "Deferred" notice; `ReportsPage.tsx` unrouted. |
| 23 | `/admin/users` | Admin | ADMIN / ADMIN | `admin/UsersPage.tsx` | `/users` | **Redesigned in TASK 22.** STAFF gets the access-denied screen (verified). |
| 24 | `/admin/driver-applications` | Admin | ADMIN / ADMIN | `admin/DriverApplicationsPage.tsx` | `/admin/driver-applications` | **Redesigned in TASK 22.** |
| 25 | `/driver` → `/driver/trips` | Driver | DRIVER / backend scopes trips to the driver | `driver/DriverTripsPage.tsx` | `/trips`, `/trips/{id}/stops`, `/trips/{id}/status`, `/trips/{id}/incidents` | Phone-frame shell on a dark slate page; one tab only. |
| 26 | `*` | none | everyone | `NotFoundPage.tsx` | none | Plain 404. |

Routes the brief lists that **do not exist** (no route, and no API to build them honestly):
- **Public trip search and results, trip details, seat selection.** The product is charter rental (whole coach); there is no public trip/vehicle catalogue (D-13 pending).
- **Online payment and payment result.** There is no payment gateway. `/payments` is an ADMIN/STAFF ledger.
- **Customer refund page.** Refunds are staff-only.
- **Driver schedule and profile tabs.** The driver uses `/profile` and has no schedule endpoint.
- **Notifications.** There is no API.
- **Calendar week view.** Schedules are listed with a day filter; a week grid needs more than one request per day of the week.

These are recorded as gaps, not built.

## 2. Functional grouping

- **Customer journey:** `/`, `/book`, `/lookup`, `/my-bookings`, `/profile`, `/driver-application`, `/my-driver-application`, `/login`, `/register`.
- **Operations (ADMIN, STAFF):** dashboard, bookings, booking analytics, AI assistant, schedule, trips.
- **Resources (ADMIN, STAFF):** vehicles, drivers, customers.
- **Finance (ADMIN, STAFF; writes ADMIN):** payments, refunds, price rules.
- **Safety (ADMIN, STAFF):** incidents, maintenance.
- **Administration (ADMIN):** users, driver applications.
- **Driver (DRIVER):** assigned trips, stops, status updates, incident report.

## 3. Finished in Phase 1 (TASK 22, keep as reference)

`/login`, `/register`, `/profile`, `/driver-application`, `/my-driver-application`, `/admin/driver-applications`, `/admin/users`.
Shared pieces from Phase 1:
- Components: `AuthShell`, `FormField`, `PasswordInput`, `Sheet`, `Stepper`, `MotionScope`/`FadeIn`, `Pagination`.
- Brand tokens: `brand.*` in `tailwind.config.ts`.
- Hook: `useMediaQuery`.

## 4. Pages to redesign (priority)

| Priority | Area | Why |
|---|---|---|
| P0 | Public contact info | Hotline `0912.345.678` and the generic `https://zalo.me` link are placeholders shown as real. TASK 16 flagged this as open. TASK 22 repeated it in `AuthShell`. It is wrong data on every public page. |
| P0 | `/` home | Unverified commercial claims presented as facts (amenities, vehicle models, service promises, VAT invoices). |
| P0 | `/lookup` | The form looks functional but cannot work (no API). It is a pretend action. |
| P1 | Admin layout | 13 flat menu items with no grouping. No page header or breadcrumb pattern. No user menu. Collapsed state is lost on reload. |
| P1 | Dashboard | 9 equal cards ("too many cards"), no trend, no alerts. The existing analytics API already provides `by_day`, `flags`, `pending_oldest`, `upcoming_without_trip` and `trip_conflicts`. |
| P1 | Page headers everywhere | `h1` styles differ (`text-xl font-bold` with icon / `text-2xl font-semibold` / `text-2xl font-bold`); each page builds its own header. |
| P2 | Vehicles | Card grid only, even on desktop where a table scans better. The KPI strip already uses API totals (corrected after review). |
| P2 | Finance, Operations | Long stacked sections. Tabs would reduce scrolling. |
| P2 | Driver layout | Phone frame on a dark page at desktop width looks like a mock-up. Header shows the raw role code. |
| P2 | My bookings | Plain list. Status needs badge + description. |
| P3 | Bookings, Trips, Schedule, Customers, Drivers, Analytics, AI assistant | Functionally complete. Need the shared page header, consistent spacing and badge usage. No workflow change. |
| P3 | 404 | Plain. |

## 5. Technical and UI/UX issues found

1. **Fake contact data.** `PublicLayout.tsx` (top bar, floating widget, footer), `AuthShell.tsx` and `BookingRequestPage.tsx` all show placeholder contact details.
2. **Orphan mock data.** `lib/mock-data.ts` is imported by unrouted `RoutesPage.tsx` and by `lib/status-labels.ts`. Not reachable in production routes; must never be routed.
3. **No shared page header or breadcrumb.** Each page builds its own header, which causes heading drift.
4. **Admin navigation is flat**, with 13–15 items and no groups. The role code `ADMIN` is shown in monospace instead of a label.
5. **Dashboard does not use available data.** It does not use the analytics API for a trend chart, alerts or attention lists.
6. **Vehicle KPIs** (corrected after review): the first draft said these were counted from the loaded page. Re-reading `VehiclesPage.tsx` showed they already use the totals returned by the API (`total` per status filter), so no change was needed.
7. **Dark-mode toggle.** It exists, but dark mode is not part of the approved palette; it must keep working.
8. **Driver shell.** Layout uses `fixed` bottom nav with a single item; a bottom nav with one tab adds no navigation value.
9. **Recharts is already a dependency.** It is only in the analytics chunk; reusing it on the dashboard puts it in that chunk too (lazy, no main-bundle growth).
10. **Status labels.** These are centralised for booking and vehicle (`domain/*-status-badge.tsx`); payments, refunds and trips use local maps.

## 6. Plan (Phase C order, each module verified before the next)

1. **Global layout:**
   - Admin sidebar groups, persisted collapse, user menu, shared `PageHeader` with breadcrumb.
   - Public header/footer with contact details from configuration (hidden when not configured).
   - Driver shell without the phone frame.
2. **Customer experience:** home (honest content + coach visual), lookup (honest unavailable state pointing to sign-in), my bookings, 404.
3. **Dashboard:** compact KPI strip plus an analytics trend chart, an alert list from `flags`/conflicts, and attention lists.
4. **Fleet:** table on desktop, cards on mobile; page header.
5. **Drivers, customers, bookings, trips, schedule:** page header and consistency pass; no workflow change.
6. **Finance, operations:** tabs.
7. **AI assistant, analytics:** page header; keep draft/confirm separation.

## 7. Risks and controls

| Risk | Control |
|---|---|
| Breaking working CRUD flows in 800-line pages | Only touch layout/header markup, keep handlers and ids; run the 84-check `live` suite and the 56-check `accounts` suite after each module. |
| Inventing business content | Remove unverified claims rather than reword them; contact details only from env config; record open decisions. |
| Bundle growth | No new packages; recharts only in lazy page chunks; verify chunk sizes after build. |
| RBAC drift | Menu hiding mirrors existing route guards; STAFF-denied checks kept in the sweep. |
| Scope too large for one pass | Commit per module, report exactly which routes are done and which are not; nothing is called COMPLETE unless verified. |

## 8. Business Decision Matrix additions (open, not decided here)

| Item | Needed from owner |
|---|---|
| Public contact details | Real hotline number and Zalo OA link (set `VITE_SUPPORT_PHONE`, `VITE_SUPPORT_ZALO_URL`). |
| Home page claims | Approved list of amenities, vehicle models and service promises. |
| Public trip search / catalogue | D-13 public vehicle catalogue endpoint. |
| Guest lookup | D-04 lookup contract. |
| Online payment | Payment gateway decision (none today). |
| Revenue KPI | Whether "confirmed price sum excluding cancelled" counts as revenue (not shown as revenue until decided). |
