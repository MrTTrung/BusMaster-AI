# AI Smart Bus — Frontend Inventory

**Date:** 2026-11-05  
**Branch:** `feature/backend-foundation`  
**Task:** TASK 13 — read-only frontend/backend integration audit  
**Scope:** Existing React frontend only. No frontend, backend, database, or environment file was modified.

---

## 1. Purpose and method

This document records what the current frontend actually contains and does, so that API integration work can be planned against evidence instead of assumptions.

Method:

- Read the real route tree, layouts, all 18 page components, shared components, types, utilities, API client, build config, and environment sample.
- Cross-checked every visible action against the backend OpenAPI document and endpoint source.
- Distinguished **rendered UI** from **wired behaviour**. A button that exists but has no handler is recorded as non-functional.

The companion documents are:

- `docs/API_INTEGRATION_CONTRACT.md` — the backend contract and the feature-by-feature mapping.
- `docs/INTEGRATION_GAP_ANALYSIS.md` — classification and gap counts.
- `docs/FRONTEND_INTEGRATION_PLAN.md` — recommended delivery order.

---

## 2. Executive summary

| Item | Count / finding |
| --- | --- |
| Rendered screens | **21** |
| Unique page components | **18** |
| Layout shells | **3** (`PublicLayout`, `AdminLayout`, `DriverLayout`) |
| Public screens | 3 |
| Admin screens | 12 |
| Driver screens | 4 tabs, all rendering the same component |
| Auth screens | 1 |
| Fallback screens | 1 |
| Screens with any real API call | **1** (`DashboardPage`, through `BackendHealthCheck`) |
| Backend endpoints called by the frontend | **1** (`GET /api/v1/health`) |
| Auth token storage | **None** |
| Auth context / route guard | **None** |
| Data-fetching library / cache | **None** |
| Screens using hardcoded data | **20 of 21** (only the health widget is live) |
| Dead data file | `src/lib/mock-data.ts` — no imports |
| Unused declared dependencies | `recharts`, `motion` — no imports in `src` |

**Bottom line:** the frontend is a complete-looking UI prototype. It is not yet an API client. Only the backend health check is genuinely connected. Every business screen still renders local arrays or hardcoded values.

---

## 3. Technology stack as built

| Area | Choice | Evidence |
| --- | --- | --- |
| Framework | React 18.3.1 + TypeScript 5.6 | `frontend/package.json`, `tsconfig.json` |
| Build tool | Vite 5.4 | `vite.config.ts` |
| Routing | `react-router-dom` 6.28, `createBrowserRouter` | `src/routes/index.tsx` |
| Styling | Tailwind CSS 3.4 + local shadcn-style primitives | `tailwind.config`, `src/components/ui/*` |
| Icons | `lucide-react` | all pages |
| Charts | `recharts` declared but unused | `package.json`; no import in `src` |
| Motion | `motion` declared but unused | `package.json`; no import in `src` |
| HTTP | Native `fetch`, wrapped in a 27-line `ApiClient` | `src/lib/api-client.ts` |
| State management | Local `useState` only | page components |
| Forms | Uncontrolled/controlled native inputs; no form library | page components |
| Validation | HTML `required` attributes only; no schema validation | page components |

No OpenAPI generator, no shared generated types, no Axios instance, no React Query, no Zustand/Redux, no token persistence.

---

## 4. Route map

The canonical tree is `frontend/src/routes/index.tsx`.

| # | Path | Component | Shell | Visible access | Notes |
| --- | --- | --- | --- | --- | --- |
| 1 | `/` | `HomePage` | Public | Anyone | Marketing page |
| 2 | `/book` | `BookingRequestPage` | Public | Anyone | Booking request form |
| 3 | `/lookup` | `BookingLookupPage` | Public | Anyone | Booking lookup form |
| 4 | `/login` | `LoginPage` | None | Anyone | Prefilled demo credentials |
| 5 | `/admin` | redirect → `/admin/dashboard` | Admin | Anyone who knows URL | No guard |
| 6 | `/admin/dashboard` | `DashboardPage` | Admin | Anyone who knows URL | Only live API call on page |
| 7 | `/admin/vehicles` | `VehiclesPage` | Admin | Anyone who knows URL | Hardcoded fleet |
| 8 | `/admin/drivers` | `DriversPage` | Admin | Anyone who knows URL | Hardcoded drivers |
| 9 | `/admin/bookings` | `BookingsPage` | Admin | Anyone who knows URL | Hardcoded bookings |
| 10 | `/admin/schedule` | `SchedulePage` | Admin | Anyone who knows URL | Hardcoded Gantt |
| 11 | `/admin/routes` | `RoutesPage` | Admin | Anyone who knows URL | Static route/fuel estimate |
| 12 | `/admin/trips` | `TripsPage` | Admin | Anyone who knows URL | Hardcoded active trips |
| 13 | `/admin/finance` | `FinancePage` | Admin | Anyone who knows URL | Hardcoded ledger |
| 14 | `/admin/customers` | `CustomersPage` | Admin | Anyone who knows URL | Hardcoded CRM |
| 15 | `/admin/ai-assistant` | `AIAssistantPage` | Admin | Anyone who knows URL | Static AI draft |
| 16 | `/admin/reports` | `ReportsPage` | Admin | Anyone who knows URL | Hardcoded charts |
| 17 | `/admin/users` | `UsersPage` | Admin | Anyone who knows URL | Hardcoded users |
| 18 | `/driver` | redirect → `/driver/trips` | Driver | Anyone who knows URL | No guard |
| 19 | `/driver/trips` | `DriverTripsPage` | Driver | Anyone who knows URL | Hardcoded trip |
| 20 | `/driver/schedule` | `DriverTripsPage` | Driver | Anyone who knows URL | Wrong screen for route |
| 21 | `/driver/incident` | `DriverTripsPage` | Driver | Anyone who knows URL | Wrong screen for route |
| 22 | `/driver/profile` | `DriverTripsPage` | Driver | Anyone who knows URL | Wrong screen for route |
| 23 | `*` | `NotFoundPage` | None | Anyone | 404 |

Screen count reconciliation: the 23 route rows include 2 redirects. The rendered screens are 21: 3 public + 1 auth + 12 admin + 4 driver + 1 fallback.

---

## 5. Screen inventory (21 rendered screens)

Legend for **Integration readiness**:

- **Wired** — calls a real endpoint today.
- **Presentational** — no API call; data is local.
- **Partial wiring** — some pieces could map to existing endpoints, but the screen itself is not connected.

### 5.1 Public portal

#### 1. HomePage — `/`

| Aspect | Detail |
| --- | --- |
| Purpose | Marketing landing page for the bus rental service |
| Main sections | Hero with CTAs, fleet-type cards (29/35/45 seats), trust/benefit blocks, CTA bands |
| Data | `fleetTypes` local array; no backend data |
| Actions | `Đặt xe` → `/book`; `Tra cứu` → `/lookup`; hotline and Zalo links |
| API calls | None |
| Integration readiness | Presentational. A public fleet showcase has no public backend endpoint (`/api/v1/vehicles` is ADMIN/STAFF only). |
| Key gap | Public vehicle catalogue is an unresolved business decision. |

#### 2. BookingRequestPage — `/book`

| Aspect | Detail |
| --- | --- |
| Purpose | Public customer booking request form |
| Fields | Customer name, phone, email, pickup address, destination, departure date/time, return date/time, passenger count, seat class (29/35/45), notes |
| Derived UI | Fixed estimate `6,800,000 ₫`; vehicle image/description change with seat class |
| Actions | Submit → sets local `submitted=true`; success panel shows hardcoded code `#BK-202611-99`; "create another" resets the form |
| API calls | None |
| Integration readiness | Partial wiring possible. `POST /api/v1/bookings` exists, but it does not accept a guest, does not accept customer name/phone/email, and does not return a booking code. A CUSTOMER caller must already have a linked customer profile and may not set prices. |
| Key gaps | Guest access, price estimate, booking code, file/attachment handling. |

#### 3. BookingLookupPage — `/lookup`

| Aspect | Detail |
| --- | --- |
| Purpose | Public booking lookup by phone + booking code |
| Fields | Phone, booking code |
| Actions | Submit → sets local `hasSearched=true` |
| Result | Static card: "Thái Nguyên → Hà Nội", `CONFIRMED`, 7,000,000 ₫ total, 2,000,000 ₫ paid, 5,000,000 ₫ remaining |
| API calls | None |
| Integration readiness | Presentational. No guest lookup endpoint exists, and bookings have no public booking code. |
| Key gap | Guest lookup contract is OPEN. |

### 5.2 Authentication

#### 4. LoginPage — `/login`

| Aspect | Detail |
| --- | --- |
| Purpose | Staff/admin login |
| Fields | Email (label says "email or phone"), password, show/hide password |
| Defaults | `admin@aismartbus.vn` / `password123` are prefilled |
| Actions | Submit → `navigate('/admin/dashboard')` without an API call; "forgot password" link has no destination |
| API calls | None |
| Integration readiness | Partial wiring. `POST /api/v1/auth/login` exists and accepts email + password only. |
| Key gaps | Email-only login vs "email or phone" label; no token storage; no role-based redirect; no error state; no logout; no refresh; no forgot-password endpoint. |

### 5.3 Admin shell

#### 5. AdminLayout — layout for all `/admin/*`

| Aspect | Detail |
| --- | --- |
| Nav items | Dashboard, Đơn đặt xe (badge `3`), Lịch điều hành, Chuyến đang chạy, Quản lý đội xe, Đội ngũ tài xế, Khách hàng CRM, Tài chính & Giá, Trợ lý AI, Báo cáo & Thống kê, Tài khoản & Phân quyền |
| Header | Brand, global search trigger (non-functional), hardcoded "Lịch an toàn" badge, AI intake shortcut, dark-mode toggle, notification bell (non-functional), hardcoded Admin profile |
| Footer links | Public site (new tab), driver portal |
| State | Sidebar collapse, mobile drawer, dark-mode class toggle |
| API calls | None |
| Integration readiness | Partial. Shell can be driven by `GET /api/v1/auth/me` for identity/role. |
| Key gaps | No role filtering; no route guard; no real search; no notifications; hardcoded identity; badge count is fake. |

#### 6. DashboardPage — `/admin/dashboard`

| Aspect | Detail |
| --- | --- |
| Purpose | Operations overview |
| KPI cards | Total fleet, available vehicles, pending bookings, monthly revenue, vehicles on tour, estimated profit, total customer debt, utilization |
| Lists | Active vehicles (3 rows), latest booking queue (3 rows) |
| Live element | `BackendHealthCheck` calls `GET /api/v1/health` |
| Actions | "AI điều hành" → `/admin/ai-assistant`; "Xem tất cả" → `/admin/bookings` / `/admin/vehicles` |
| Integration readiness | Partial. Health is READY. KPIs would require client-side composition of several list endpoints, or dedicated report endpoints that do not exist. |
| Key gaps | No dashboard/report endpoint; no aggregate metrics; no debt or profit data source. |

#### 7. VehiclesPage — `/admin/vehicles`

| Aspect | Detail |
| --- | --- |
| Purpose | Fleet list |
| Summary | 4 stat cards: total, operating, maintenance, expiring documents |
| Table | Plate, type/seats, brand/year, odometer/fuel, status, registration/insurance expiry, actions |
| Data | 3 hardcoded vehicles |
| Actions | "Thêm xe" button (no handler); per-row detail button (no handler) |
| API calls | None |
| Integration readiness | High. All core read/write endpoints exist (`GET/POST/PUT /vehicles`, `PATCH /status`, maintenance read/write). |
| Key gaps | No detail drawer/form; no image/document endpoint; delete/deactivate is only `is_active` via PUT; response models are untyped `dict`. |

#### 8. DriversPage — `/admin/drivers`

| Aspect | Detail |
| --- | --- |
| Purpose | Driver roster |
| Summary | Total, active, on trip, expiring licences |
| Table | Name, phone, licence number/class, licence expiry, status, completed trips, rating |
| Data | 3 hardcoded drivers |
| Actions | "Thêm tài xế" button (no handler); row action (no handler) |
| API calls | None |
| Integration readiness | High for read/update/status. Create requires an existing `user_id`. |
| Key gaps | No user-creation flow; no completed-trip or rating aggregate; no driver detail screen. |

#### 9. BookingsPage — `/admin/bookings`

| Aspect | Detail |
| --- | --- |
| Purpose | Booking inbox and status review |
| Tabs | All, Pending, Quoted, Confirmed, Completed (client-side filtering) |
| Table | Booking code, customer + phone, route, departure/return, plate + driver, confirmed price, status badge, detail action |
| Data | 3 hardcoded bookings |
| Actions | "Tạo đơn thủ công" (no handler); tabs work locally; "Chi tiết" (no handler) |
| API calls | None |
| Integration readiness | High for list/get/create/update. Row shape does not match: backend has no booking code, no vehicle/driver/paid amount on the booking. |
| Key gaps | No assignment endpoint; no quote/confirm semantics; status transitions are undefined; no booking detail UI. |

#### 10. SchedulePage — `/admin/schedule`

| Aspect | Detail |
| --- | --- |
| Purpose | Dispatch calendar (day/week/month) |
| Views | Day, week, month toggle |
| Content | Vehicle lanes, time blocks, driver/vehicle labels, conflict warning banner, legend, pending trip card |
| Data | Hardcoded schedules and one conflict example |
| Actions | View toggle; "Xử lý ngay" (alert) |
| API calls | None |
| Integration readiness | Partial. List/detail/status/create/update exist. |
| Key gaps | No conflict check endpoint, no vehicle suggestion, no cancel command, and the backend enforces no overlap rules. Gantt needs scheduling fields and conflict data that are not exposed. |

#### 11. RoutesPage — `/admin/routes`

| Aspect | Detail |
| --- | --- |
| Purpose | Route and fuel estimation |
| Form | Pickup, destination, vehicle, road type |
| Result | Static distance, duration, fuel litres, fuel cost, toll estimate, suggested price |
| Actions | "Tính toán" updates local display; save button has no handler |
| API calls | None |
| Integration readiness | No backend support. Maps/route/fuel endpoints do not exist. |
| Key gap | Whole module is missing; pricing formula is OPEN. |

#### 12. TripsPage — `/admin/trips`

| Aspect | Detail |
| --- | --- |
| Purpose | Active trip monitoring |
| Cards | Trip code, route, vehicle/plate, driver, progress, passenger count, status, ETA |
| Data | 2 hardcoded active trips |
| Actions | Row buttons (no handlers) |
| API calls | None |
| Integration readiness | Partial. List/detail/status/stops read exist. |
| Key gaps | No lifecycle command endpoints (`start`, `arrive-pickup`, `complete`), no stop writes, no live position, no progress metrics. |

#### 13. FinancePage — `/admin/finance`

| Aspect | Detail |
| --- | --- |
| Purpose | Revenue, expense and receivables overview |
| Sections | Revenue/expense/profit cards, cost-structure breakdown, cash-flow chart, debt note |
| Data | Hardcoded amounts and percentages |
| Actions | Buttons for ledger/price rules (no handlers) |
| API calls | None |
| Integration readiness | Partial. Price-rule CRUD and payment/refund ledger exist. |
| Key gaps | No expenses, no debt, no profit calculation, no cash-flow/report endpoint. |

#### 14. CustomersPage — `/admin/customers`

| Aspect | Detail |
| --- | --- |
| Purpose | Customer CRM list |
| Summary | Total customers, new this month, total debt, loyal customers |
| Table | Name/type, phone/email, total spend, debt, trips, loyalty class, actions |
| Data | 3 hardcoded customers |
| Actions | "Thêm khách hàng" (no handler); row action (no handler) |
| API calls | None |
| Integration readiness | High for list/get/create/update. |
| Key gaps | No 360 metrics, no booking/trip history endpoint, no debt aggregate, no customer self-profile route. |

#### 15. AIAssistantPage — `/admin/ai-assistant`

| Aspect | Detail |
| --- | --- |
| Purpose | AI booking-intake assistant concept |
| Content | Chat transcript, quick questions, draft booking preview card with parsed fields and price, approve/edit buttons |
| Data | Static transcript and static draft |
| Actions | Quick question → `alert`; approve → `alert`; edit → `alert`; send button has no handler |
| API calls | None |
| Integration readiness | No backend support. No AI chat, parse, or approval endpoint exists. |
| Key gap | Whole module is missing; AI approval guardrails are OPEN. |

#### 16. ReportsPage — `/admin/reports`

| Aspect | Detail |
| --- | --- |
| Purpose | Revenue/profit and utilization reporting |
| Content | Monthly revenue/profit bars (CSS, not a chart library), 3-vehicle utilization bars, export button |
| Data | Hardcoded values |
| Actions | "Xuất Excel" button (no handler) |
| API calls | None |
| Integration readiness | No backend support. |
| Key gaps | No report endpoint, no aggregation, no export endpoint; `recharts` is installed but unused. |

#### 17. UsersPage — `/admin/users`

| Aspect | Detail |
| --- | --- |
| Purpose | Account and role administration |
| Summary | Total accounts, active, locked, admin count |
| Table | User, email/phone, role, status, last login, actions |
| Data | 3 hardcoded users |
| Actions | "Thêm tài khoản" (no handler); row action (no handler) |
| API calls | None |
| Integration readiness | No backend support. |
| Key gap | No user CRUD/role-management endpoint; RBAC policy for user administration is OPEN. |

### 5.4 Driver portal

#### 18. DriverLayout — layout for all `/driver/*`

| Aspect | Detail |
| --- | --- |
| Header | Hardcoded driver "Trần Văn Bình", plate `29B-123.45`, "Sẵn sàng" badge, hotline link, "Về Admin" → `/admin/dashboard` |
| Tabs | Chuyến đi, Lịch chạy, Báo sự cố, Cá nhân |
| Data | Hardcoded identity and vehicle |
| API calls | None |
| Integration readiness | Partial. `GET /api/v1/auth/me` and driver-scoped `GET /api/v1/trips` exist. |
| Key gaps | Identity comes from a hardcoded value; all four tabs render the same page; no role guard; "Về Admin" is visible to drivers. |

#### 19. DriverTripsPage — rendered for `/driver/trips`, `/driver/schedule`, `/driver/incident`, `/driver/profile`

| Aspect | Detail |
| --- | --- |
| Purpose (actual) | Single trip-execution screen |
| Content | Trip route/time, vehicle, passenger count, 4-step progress, next stop, GPS toggle, "Báo sự cố" button |
| State | `tripStep` 1–4 advanced by a local button; `gpsActive` toggled locally |
| Actions | "Cập nhật trạng thái" advances local step; incident button → `alert`; GPS toggle is local only; map area is static |
| API calls | None |
| Integration readiness | Partial. Trip status `PATCH`, trip stops read, and trip incident `POST` exist. |
| Key gaps | No lifecycle commands, no GPS endpoint, no stop check-in write, no schedule/profile screens, no driver scoping in the UI. |

#### 20. LoginPage (already covered as #4)

#### 21. NotFoundPage — `*`

| Aspect | Detail |
| --- | --- |
| Purpose | Fallback for unknown routes |
| Content | 404 message and "Về trang chủ" button |
| API calls | None |
| Integration readiness | Static; no integration needed. |

---

## 6. Layout shells

| Shell | Used by | Role awareness | Auth awareness | Notes |
| --- | --- | --- | --- | --- |
| `PublicLayout` | `/`, `/book`, `/lookup` | None | None | Hotline/Zalo, public nav, floating CTA, footer |
| `AdminLayout` | 12 admin screens | None | None | All 11 nav items always visible; hardcoded Admin identity; fake badge/search/notifications |
| `DriverLayout` | 4 driver tabs | None | None | Mobile-width shell; hardcoded driver/vehicle; "Về Admin" escape hatch |

There is no shared `ProtectedRoute`, no role check, and no redirect-to-login logic. Any visitor can open `/admin/*` or `/driver/*` directly.

---

## 7. Shared component inventory

### 7.1 UI primitives (`src/components/ui/`)

`badge`, `button`, `card`, `dialog`, `input`, `label`, `select`, `tabs`, `textarea`.

These are local shadcn-style wrappers over Radix/Tailwind. They are presentation-only. `dialog`, `tabs`, `select`, and `textarea` are available for future forms.

### 7.2 Domain components (`src/components/domain/`)

| Component | Used by | Behaviour |
| --- | --- | --- |
| `StatCard` | Dashboard | KPI tile with title/value/change/subtitle/variant |
| `BookingStatusBadge` | Bookings, Dashboard, BookingLookup | Maps status string to colour/icon |
| `VehicleStatusBadge` | Vehicles, Dashboard | Maps vehicle status to colour/icon |
| `ConflictAlertBanner` | Schedule | Static conflict warning banner |
| `AIDraftPreviewCard` | AIAssistant | Renders parsed booking draft and price, approve/edit callbacks |

### 7.3 Health component

`BackendHealthCheck` is the only component that performs a network request. It calls `apiClient.getApiHealth()` on mount and on refresh, with loading/error states. It is rendered on `DashboardPage`.

---

## 8. Data and API layer

### 8.1 `src/lib/api-client.ts`

| Item | Finding |
| --- | --- |
| Base URL | `import.meta.env.VITE_API_BASE_URL` or `http://localhost:8000` |
| Methods | `getHealth()` → `GET /health`; `getApiHealth()` → `GET /api/v1/health` |
| Auth header | None |
| Token store | None |
| Response typing | `any` (implicit JSON) |
| Error handling | Throws generic `Error` with HTTP status text |
| Timeout / abort | None |
| Retry / refresh | None |
| Query serialization | None |

This client cannot yet support authenticated CRUD. It must be extended or replaced during integration.

### 8.2 `src/types/index.ts`

Contains frontend-facing camelCase types: `Vehicle`, `Driver`, `Booking`, `BookingStatus`, `TripStatus`, `UserRole`, `StatMetric`, `NavItem`.

Important divergences from the backend:

- `Booking.bookingCode` exists in the frontend but not in the backend.
- `Vehicle.licensePlate`, `seatCapacity`, `manufactureYear`, `fuelConsumption`, `registrationExpiry`, `insuranceExpiry`, `currentOdometer` are camelCase; the API is snake_case.
- `Driver.completedTripsCount` has no backend source.
- `Booking` has no `vehicleId`, `driverId`, or paid amount, while the UI table shows plate/driver/paid amount.
- Status unions are narrower than the backend’s free-form strings.

These types describe the UI model, not the wire contract.

### 8.3 `src/lib/mock-data.ts`

Dead code. No file imports it. It duplicates the hardcoded data that already lives inside page components. It can be ignored during integration and should not be treated as a data source.

### 8.4 `src/lib/utils.ts`

Reusable helpers:

- `cn` — Tailwind class merge.
- `formatVND` — `Intl.NumberFormat('vi-VN')` + `₫`; accepts `number`.
- `formatPlate`, `formatPhone`.
- `formatDateTime`, `formatDate` — use the browser’s local timezone.
- `formatRelativeTime`, `isExpiringSoon`, `isExpired`, `truncate`.

`formatVND` accepts a JavaScript `number`. The API returns booking prices as JSON numbers and payment/refund/maintenance amounts as decimal **strings**, so a single formatter cannot safely consume both without normalisation.

`formatDateTime` uses local browser time. Backend timestamps are timezone-aware UTC (`DateTime(timezone=True)`); naive strings from forms must be interpreted explicitly.

---

## 9. Current authentication and session behaviour

| Control | Status |
| --- | --- |
| Login form | Present, but submit only navigates |
| Credential check | None |
| Token storage | None |
| Authorization header | Never sent |
| Current-user fetch | Never called |
| Role-based menu | No |
| Route protection | No |
| Session expiry handling | No |
| Logout | No UI control |
| Refresh token | Not implemented in frontend or backend |
| Forgot password | Link exists, no destination |

`AdminLayout` always shows "Admin Quản Trị". `DriverLayout` always shows "Trần Văn Bình". Neither is derived from `GET /api/v1/auth/me`.

**Security note:** hiding UI is not authorization. Backend RBAC is the only control. The frontend must still guard routes for usability, but the backend remains authoritative.

---

## 10. Configuration and build

| Item | Value | Implication |
| --- | --- | --- |
| `VITE_API_BASE_URL` | `http://localhost:8000` | Correct backend origin |
| Vite dev port | `3000` (`server.port`) with `host: true` | **CORS conflict**: backend allows only `http://localhost:5173` and `http://127.0.0.1:5173` |
| API prefix | `/api/v1` | Client must append it explicitly |
| Proxy | None | Browser calls backend directly, so CORS applies |
| Build | `tsc --noEmit && vite build` | Strict type-check gate for integration work |

**Integration blocker B1:** with the current config, browser requests from `http://localhost:3000` will fail CORS preflight. Either the Vite port, a Vite proxy, or the backend CORS allow-list must change. This audit does not change any of them.

---

## 11. API touchpoints in the current frontend

| Frontend location | Call | Trigger | Real? |
| --- | --- | --- | --- |
| `DashboardPage` → `BackendHealthCheck` | `GET /api/v1/health` | Mount + refresh button | Yes |
| `DashboardPage` → `BackendHealthCheck` | `GET /health` | Exposed by `ApiClient` but not used | No |
| Everywhere else | None | — | No |

No page calls auth, vehicles, drivers, customers, bookings, trips, schedules, price rules, payments, refunds, incidents, or maintenance.

---

## 12. Interaction debt found in the UI

| UI element | Screen | Current behaviour |
| --- | --- | --- |
| "Thêm xe" | Vehicles | No handler |
| Row "Chi tiết" | Vehicles | No handler |
| "Thêm tài xế" | Drivers | No handler |
| Row action | Drivers | No handler |
| "Tạo đơn thủ công" | Bookings | No handler |
| Row "Chi tiết" | Bookings | No handler |
| "Xử lý ngay" | Schedule | `alert()` |
| Trip row actions | Trips | No handler |
| "Thêm khách hàng" | Customers | No handler |
| Row action | Customers | No handler |
| Ledger / price-rule buttons | Finance | No handler |
| "Xuất Excel" | Reports | No handler |
| "Thêm tài khoản" | Users | No handler |
| Row action | Users | No handler |
| Quick questions | AI Assistant | `alert()` |
| Approve / edit draft | AI Assistant | `alert()` |
| Send chat | AI Assistant | No handler |
| "Báo sự cố" | Driver | `alert()` |
| "Cập nhật trạng thái" | Driver | Advances local step only |
| GPS toggle | Driver | Local state only |
| Global search | Admin shell | No handler |
| Notification bell | Admin shell | No handler |
| "Quên mật khẩu" | Login | No destination |
| "Đăng xuất" | — | Does not exist |
| Dark mode | Admin shell | Local class toggle only, not persisted |

Only five `alert()` placeholders exist: Driver incident, AI quick question, AI approve, AI edit, Schedule resolve.

---

## 13. Findings that affect integration

1. **One live endpoint.** The integration surface is effectively zero. This is a build-out, not a re-wiring.
2. **No session model.** Auth must be designed before any private screen can load data.
3. **Demo data is embedded in pages.** It must be removed or hidden behind loading/empty/error states during integration; it is not in a central fixture.
4. **Types are UI-first.** A wire-type layer and mappers are required.
5. **Driver portal is one screen behind four routes.** Schedule, incident, and profile need real screens or the routes must be reduced.
6. **Admin shell shows everything to everyone.** Role filtering and route guards are required for usability, but are not security.
7. **CORS port mismatch blocks local browser integration.** This is the first thing to resolve operationally.
8. **Unused dependencies** (`recharts`, `motion`) do not block anything; they are simply not evidence of implemented charts or animation.
9. **No tests.** There is no frontend test runner configured. Integration acceptance will need a test approach.

---

## 14. Files reviewed

Frontend source:

- `frontend/package.json`, `tsconfig.json`, `vite.config.ts`, `.env.example`, `index.html`
- `frontend/src/main.tsx`, `App.tsx`, `index.css`
- `frontend/src/routes/index.tsx`
- `frontend/src/components/layout/{PublicLayout,AdminLayout,DriverLayout}.tsx`
- `frontend/src/components/health/BackendHealthCheck.tsx`
- `frontend/src/components/domain/*.tsx`
- `frontend/src/components/ui/*.tsx`
- `frontend/src/pages/public/{HomePage,BookingRequestPage,BookingLookupPage}.tsx`
- `frontend/src/pages/auth/LoginPage.tsx`
- `frontend/src/pages/admin/*.tsx` (12 files)
- `frontend/src/pages/driver/DriverTripsPage.tsx`
- `frontend/src/pages/NotFoundPage.tsx`
- `frontend/src/lib/{api-client,utils,mock-data}.ts`
- `frontend/src/types/index.ts`

Backend evidence used for comparison:

- Generated OpenAPI (57 operations across 37 paths; 56 under `/api/v1`)
- `backend/app/api/v1/endpoints/*.py`
- `backend/app/api/deps/auth.py`
- `backend/app/schemas/*.py`
- `backend/app/services/{auth,booking,trip,schedule,payment,refund}.py`
- `backend/app/core/config.py`
- `docs/API_SPEC.md`, `docs/DATABASE.md`, `docs/INTEGRATION_TEST_REPORT.md`, `docs/SECURITY_HARDENING_REPORT.md`

---

## 15. Re-verification addendum — 2026-11-29 (supersedes stale statements above)

**Scope:** read-only re-check of the existing frontend against this document. No frontend, backend, environment, database, or Git state was changed.

**Why:** seven frontend page files were modified on **2026-11-09 13:32–13:37**, after this inventory was written on 2026-11-05. Backend source files were last modified 2026-11-04. Because the whole `frontend/` tree is untracked, there is no Git diff for the 2026-11-09 edits; findings below come from current file contents and modification times.

### 15.1 Corrections to earlier sections

| Earlier statement | Current verified state |
| --- | --- |
| §2 / §8.3: `src/lib/mock-data.ts` is dead code, no imports | **Superseded.** It is imported by 7 pages: `VehiclesPage.tsx:15`, `DriversPage.tsx:13`, `BookingsPage.tsx:14`, `CustomersPage.tsx:13-14`, `RoutesPage.tsx:12-13`, `SchedulePage.tsx:10-11`, `TripsPage.tsx:11-12`. |
| §7.2: `ConflictAlertBanner` is used by Schedule | **Superseded.** The component is defined (`components/domain/conflict-alert-banner.tsx:6-70`) but has no importer. `SchedulePage` renders inline conflict text instead. |
| §12: many buttons have no handler | **Superseded for admin CRUD screens.** Handlers now exist, but they mutate local/mock state only; no domain API is called. |
| §10 / contract docs: CORS is a definite blocker | At the time of that audit this was **needs runtime verification**: `backend/app/core/config.py:21` defaults to ports `5173` only, while `backend/.env.example` also lists `http://localhost:3000`. A later read-only inspection in §16 confirmed `.env` origin entries. The approved approach is backend allowlist plus frontend proxy, JWT Bearer, and `allow_credentials=false`; implementation is not authorized. Vite still uses port `3000` (`vite.config.ts:13-16`) with no proxy. |

### 15.2 Newly confirmed local (mock-only) interactions

| Page | Interaction (current source) | Backend reality |
| --- | --- | --- |
| `VehiclesPage.tsx` | Add/edit dialog with `validate()` at `85-94`, simulated save at `121-148`, local delete at `150-154`, local status change at `156-159`; list search/status/capacity filters at `69-78` | `POST/PUT/PATCH /vehicles` exist; no delete endpoint (Q12 OPEN). Filters must be sent server-side; local delete must not be presented as supported. |
| `DriversPage.tsx` | Add/edit dialog `269-315`; `validate()` `84-92`; save `105-129` creates a synthetic `userId = u-${Date.now()}` at `111` | `POST /drivers` requires a real existing `user_id`; there is no user-creation API. |
| `BookingsPage.tsx` | Create dialog `304-369`, `validate()` `93-103`; local booking-code generation `109`; quote `135-145`, confirm `147-157`, cancel `159-166`; 6 tabs including `CANCELLED` at `20-27` | Backend has no booking code, no dedicated quote/confirm/cancel action, and no approved status workflow (Q9/OPEN). All of these are local-only. |
| `CustomersPage.tsx` | Add/edit dialog `211-246`; `validate()` `68-74`; save `83-104` | `POST/PUT /customers` exist; aggregates shown elsewhere still have no API. |
| `RoutesPage.tsx` | Route/price form `262-316`; `validate()` `64-73`; estimate logic `50-57` | No maps/route/fuel or pricing-estimate endpoint exists. |
| `SchedulePage.tsx` | Assignment dialog `255-309`; client-side vehicle overlap check with a **hard-coded 60-minute buffer** at `14-28` and `62-77`; assignment blocked at `89-97`; remove at `129+` | No conflict-preview endpoint; no backend overlap enforcement; rest/buffer rule Q6 is still OPEN. This UI logic is a prototype, **not** an approved rule or a contract. |
| `TripsPage.tsx` | Local incident dialog `196-216`; `handleIncident()` `71-79` | `POST /api/v1/trips/{trip_id}/incidents` exists; still not called. |

### 15.3 Unchanged verified facts

- 23 route rows / 21 rendered screens; no `ProtectedRoute`, no auth context, no role gate, no token storage.
- Only one real network call in the whole app: `GET /api/v1/health` from `BackendHealthCheck.tsx:23` (rendered on `DashboardPage`).
- `api-client.ts` still exposes only `getHealth()` and `getApiHealth()`, with no auth header, body, query, timeout, or typed response.
- `src/types/index.ts` remains a camelCase UI model, not a wire contract.
- No frontend test runner, test script, or test file; `recharts` and `motion` remain declared but unused.
- No `.env` file exists under `frontend/`; only `.env.example` with `VITE_API_BASE_URL`.

### 15.4 Consequence for TASK 13

The original screen classifications are unchanged: **no screen is end-to-end READY**, because no new backend endpoint was added and no screen calls a domain API. What changed is integration debt: demo data is now centralised in `mock-data.ts` and woven into seven screens' CRUD dialogs, so replacing it requires coordinated per-screen work. The schedule buffer and booking-code generation must be removed/gated, not carried over into the integrated UI.

**No code or configuration was changed by this addendum.**

---

## 16. Business decision status pointer — 2026-11-29

Screen inventory facts are unchanged. The project owner response of 2026-11-29 is recorded in `docs/BUSINESS_DECISION_MATRIX.md` using four explicit statuses: `APPROVED`, `PROPOSED – PENDING APPROVAL`, `OPEN – BUSINESS DECISION REQUIRED`, and `EXISTING IMPLEMENTATION – VERIFIED`.

Screen-level implications without implementation:

| Screen / interaction | Decision status | Inventory effect |
| --- | --- | --- |
| Login / private shell | `APPROVED` CORS and secret principles | JWT Bearer approach approved; current frontend still has no session or auth header. |
| Booking request / lookup | Guest booking `PROPOSED`; lookup `OPEN`; booking code `PROPOSED` | Local booking-code generation must remain gated; no guest endpoint may be inferred. |
| Pricing / route estimate | `OPEN` | No estimate endpoint or formula may be assumed. |
| Schedule | Conflict rules `OPEN` | Local 60-minute buffer remains a prototype, not a policy. |
| Vehicles delete / deactivate | General principle `APPROVED`; details `OPEN` | Local delete must stay hidden/gated until policy and role approval. |
| Drivers create | User provisioning general principle `APPROVED`; details `OPEN` | Synthetic `user_id` must not be sent to backend. |
| Status tabs and transitions | `OPEN` | Existing free-form/`PENDING` values must not be silently normalized. |
| Public vehicle catalogue | `PROPOSED – PENDING APPROVAL` | No public endpoint exists; public field display remains gated. |
| AI assistant | Safety principle `APPROVED`; schema `PROPOSED` | No AI endpoint/table is authorized. |
| Audit view | Principle `APPROVED`; retention/access `OPEN` | No audit table/API exists. |

**No source, configuration, database or environment change is authorized by this addendum.**
