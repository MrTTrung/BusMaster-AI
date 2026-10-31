# AI Smart Bus — Frontend Architecture & Implementation Roadmap

**Status:** Draft for Architecture & UI/UX Approval  
**Role:** Senior UI/UX Designer & Frontend Architect  
**Source Documents:** `AGENTS.md`, `docs/BUSINESS_ANALYSIS.md`, `docs/REQUIREMENTS.md`, `docs/USE_CASES.md`  
**Execution Constraint:** Planning and specification only. No code or package installations until architecture approval.

---

## 1. Executive Summary & Phased Strategy

The frontend architecture for the **AI Smart Bus** platform is structured into four sequential phases strictly mapped to the business priorities established in `BUSINESS_ANALYSIS.md` (§7.1) and critical safety rules in `AGENTS.md`.

```
+-------------------------------------------------------------------------------------------------+
| FRONTEND DELIVERY TIMELINE & PHASE HIERARCHY                                                    |
|                                                                                                 |
| [ PHASE 0: FOUNDATION ]                                                                         |
| Design tokens, Tailwind CSS, shadcn/ui primitives, RBAC router shell, Mock API Layer            |
|                                                                                                 |
| [ PHASE 1: CORE OPERATIONS (P0) ]                                                               |
| M01 Vehicle Mgmt | M07 Driver Mgmt | M02 Customer Booking Portal | M03 Schedule & Conflict Engine|
|                                                                                                 |
| [ PHASE 2: AI INTAKE, MAPS, FINANCE & CRM (P1) ]                                                |
| M04 AI Text Intake & Q&A | M05 Route Planning | M06 Finance & Profit | M09 CRM | M10 Dashboard |
|                                                                                                 |
| [ PHASE 3: DRIVER PWA & MULTIMODAL AI (P2) ]                                                    |
| Driver Mobile PWA | Voice Intake | OCR Paper Booking | Live GPS Fleet Tracking                   |
|                                                                                                 |
| [ PHASE 4: SAAS MULTI-TENANCY (P3 - FUTURE) ]                                                   |
| Multi-operator switcher | Organization isolation | SaaS subscription tiers                      |
+-------------------------------------------------------------------------------------------------+
```

---

## 2. Detailed Specifications for 12 Frontend Modules

Only modules confirmed by `docs/BUSINESS_ANALYSIS.md` and `docs/REQUIREMENTS.md` are specified below.

### Module 01: Authentication & Access Control (RBAC)
- **Routes:** `/login`, `/forgot-password`, `/reset-password`
- **User Roles:** `ADMIN`, `STAFF`, `DRIVER`, `CUSTOMER` (plus unauthenticated `GUEST`).
- **Key UI Screens:**
  1. **Login Screen:** Clean split-screen layout (Brand illustration / bus photo on left, login form on right). Support for email/phone + password.
  2. **Role-Based Redirection:**
     - `ADMIN` & `STAFF` $\rightarrow$ `/admin/dashboard`
     - `DRIVER` $\rightarrow$ `/driver/trips`
     - `CUSTOMER` $\rightarrow$ `/customer/my-bookings`
  3. **Permission-Based UI Filtering:** Navigation links and mutating action buttons are hidden or disabled if user role lacks permissions (e.g. Drivers cannot see financial profit reports).

---

### Module 02: Operational Dashboard
- **Route:** `/admin/dashboard`
- **Target Roles:** `ADMIN`, `STAFF`
- **Key UI Screens & Widgets:**
  1. **Top KPI Ribbon:**
     - Total Vehicles (Xe trong đội xe: 1–3 xe)
     - Vehicles Idle (Xe đang rảnh)
     - Vehicles Running (Xe đang chạy trên đường)
     - Today's Trips (Số chuyến trong ngày)
     - Pending Booking Requests (Đơn chờ xác nhận — high-contrast badge)
     - Today's Revenue & Month-to-date Profit (Doanh thu & Lợi nhuận)
     - Outstanding Receivables (Tổng công nợ khách hàng)
     - Vehicle Utilization Rate (% thời gian lăn bánh)
  2. **Quick AI Prompt Bar:** Single-line conversational bar at top (*"Hôm nay xe 45 chỗ về lúc mấy giờ?", "Nhập nhanh đơn mới từ tin nhắn..."*).
  3. **Today's Dispatch Timeline:** Compact horizontal view of today's vehicle assignments.
  4. **Urgent Action Center:** Alerts for maintenance due within 7 days, inspections expiring, and unconfirmed bookings.

---

### Module 03: Vehicle Management (Fleet)
- **Routes:** `/admin/vehicles`, `/admin/vehicles/:id`, `/admin/vehicles/new`
- **Target Roles:** `ADMIN`, `STAFF`
- **Key UI Screens:**
  1. **Vehicle Catalog Table:** Columns for License Plate (Biển số), Vehicle Type & Seat Capacity (29, 35, 45 chỗ), Brand & Model Year, Current Odometer, Status (Available, Reserved, In Trip, Maintenance, Inactive), Registration Expiry (Hạn đăng kiểm), Insurance Expiry (Hạn bảo hiểm).
  2. **Add / Edit Vehicle Modal:** Form with plate validation, seat capacity dropdown (29, 35, 45), vehicle photo upload preview, fuel consumption baseline (Lít/100 km).
  3. **Vehicle Profile & History Tab:**
     - Operational Statistics (Total km, Total trips completed).
     - Maintenance Log Tab (Lịch sử bảo dưỡng, thay dầu, phụ tùng thay thế).
     - Assigned Trips History.

---

### Module 04: Driver Management
- **Routes:** `/admin/drivers`, `/admin/drivers/:id`, `/admin/drivers/new`
- **Target Roles:** `ADMIN`, `STAFF`
- **Key UI Screens:**
  1. **Driver Roster Table:** Full Name, Phone, Driver License Number, License Class (Hạng D, E), License Expiry Date (with warning if expiring $\le 30$ days), Current Status (Ready, On Trip, Off Duty), Completed Trips Count, Rating average.
  2. **Add / Edit Driver Form:** User linkage (`user_id`), emergency contacts, license details, daily wage rate.
  3. **Driver Detail View:** Work calendar, assigned upcoming trips, compensation balance, customer reviews, incident log.

---

### Module 05: Route Management & Planning
- **Routes:** `/admin/routes`, `/admin/routes/planner`
- **Target Roles:** `ADMIN`, `STAFF`
- **Key UI Screens:**
  1. **Interactive Route Planner:**
     - Pickup address input with auto-suggest.
     - Destination address input.
     - Waypoint / stopover adder (Điểm dừng chân / tham quan).
     - Outbound & Return toggle (Một chiều / Khứ hồi).
  2. **Route Summary & Estimator Widget:**
     - Visual map polyline rendering (Google Maps / VietMap abstraction).
     - Calculated total distance (km) and estimated drive time.
     - Estimated fuel consumption ($km \times \text{Lít/100km} \times \text{Giá xăng dầu}$).
     - Toll road fee checklist.

---

### Module 06: Trip Management (Trip Execution)
- **Routes:** `/admin/trips`, `/admin/trips/:id`
- **Target Roles:** `ADMIN`, `STAFF`
- **Key UI Screens:**
  1. **Active Trips Board:** Real-time operational table showing trips currently in progress: Trip Code, Booking Reference, Assigned Vehicle, Driver, Actual Start Time, Expected Arrival, Current Status (Departed, Arrived at pickup, On route, Completed).
  2. **Trip Detail & Dispatch Sheet:** Complete passenger manifest summary, driver check-in timestamps, fuel & toll expense receipts filed for this trip.

---

### Module 07: Schedule Management & Dispatch Calendar
- **Routes:** `/admin/schedule`
- **Target Roles:** `ADMIN`, `STAFF`
- **Key UI Screens:**
  1. **Dispatch Calendar Board:**
     - Views: Day view, Week view, Month view.
     - Lanes: Grouped by Vehicle (29B-xxx, 35B-xxx, 45B-xxx) or by Driver.
     - Drag-and-drop or click-to-assign slot.
  2. **Hard Conflict Engine UI:**
     - Red diagonal collision banners over overlapping time slots.
     - Overlap modal preventing assignment confirmation until conflicting times or assigned vehicles are modified.
     - Turnaround buffer check (minimum 60 minutes rest / cleaning between trips).

---

### Module 08: Ticket Booking & Customer Request Management
- **Routes:** `/admin/bookings`, `/admin/bookings/:id`, `/book` (Public), `/lookup` (Public)
- **Target Roles:** `ADMIN`, `STAFF`, `CUSTOMER`, `GUEST`
- **Key UI Screens:**
  1. **Public Customer Booking Request Form (`/book`):**
     - Mobile-friendly multi-step or single-page high-converting form.
     - Fields: Full name, Phone number (mandatory), Email (optional), Pickup point, Destination, Departure date/time, Return date/time, Passenger count, Preferred seat capacity, Intermediate stops, Notes.
     - Live pricing estimator with explicit disclaimer (*"Báo giá ước tính — chờ nhà xe xác nhận"*).
     - Prominent hotline and Zalo call button.
  2. **Public Booking Lookup (`/lookup`):**
     - Lookup by Phone Number + Booking Code.
     - Displays current status, locked price, assigned vehicle plate, driver name and phone.
  3. **Admin Booking Review Inbox (`/admin/bookings`):**
     - Tabbed filters: `Pending Review` (Đơn mới), `Quoted` (Đã báo giá), `Confirmed` (Đã chốt), `Completed` (Hoàn thành), `Cancelled` (Đã hủy).
     - Quotation & Confirmation Modal: Admin reviews route, checks vehicle availability, locks `confirmed_price`, and generates confirmation notification.

---

### Module 09: Customer Management (CRM)
- **Routes:** `/admin/customers`, `/admin/customers/:id`
- **Target Roles:** `ADMIN`, `STAFF`
- **Key UI Screens:**
  1. **Customer Directory Table:** Customer Name, Phone, Email, Total Bookings Count, Total Spend (VND), Current Outstanding Debt (Công nợ), Loyalty Tier (Mới, Thân thiết, VIP).
  2. **Customer Dossier Screen:** Full chronological booking history, review ratings provided by customer, internal notes (*"Khách thích tài xế lái điềm đạm, đón đúng giờ"*), payment ledger.

---

### Module 10: AI Schedule Recommendation & Smart Intake
- **Routes:** `/admin/ai-assistant`, Global AI Drawer (`Cmd+J`)
- **Target Roles:** `ADMIN`, `STAFF`
- **Key UI Screens:**
  1. **Multichannel Smart Intake Hub:**
     - Channel 1 (P1): Text & Message paste box (e.g. Zalo / SMS copy-paste).
     - Channel 2 (P2): Voice input recorder (Microphone button with real-time waveform).
     - Channel 3 (P2): Paper booking photo upload with visual OCR bounding box preview.
  2. **AI Draft Recommendation Card:**
     - Extracted entity fields with confidence badges.
     - Missing fields highlighted in amber with quick inline fill inputs.
     - System calendar validation pill (Vehicle availability check).
     - Recommended vehicle & driver suggestion.
     - Pricing calculation comparison (Customer proposed vs standard price table).
     - Explicit action buttons: `Phê duyệt & Tạo đơn nháp`, `Chỉnh sửa`, `Từ chối`.
  3. **Operational Q&A Chat:** Conversational interface with quick query chips.

---

### Module 11: Reports & Financial Analytics
- **Routes:** `/admin/reports`, `/admin/finance`
- **Target Roles:** `ADMIN` (Full), `STAFF` (Restricted)
- **Key UI Screens:**
  1. **Financial Overview Dashboard:**
     - Revenue vs Cost vs Profit bar/line charts over time.
     - Profit margin calculation per trip.
     - Trip Expense Breakdown donut chart (Nhiên liệu, Phí cầu đường, Lương tài xế, Bến bãi, Ăn nghỉ, Khấu hao & Bảo dưỡng).
  2. **Accounts Receivable & Debt Ledger (Sổ theo dõi công nợ):**
     - Unpaid customer balances, deposit collection status, payment reminder triggers.
  3. **Fleet Utilization Report:** Bar chart showing vehicle active hours vs idle hours.

---

### Module 12: User & Role Management
- **Routes:** `/admin/users`, `/admin/users/:id`
- **Target Roles:** `ADMIN`
- **Key UI Screens:**
  1. **User Accounts Table:** Full Name, Email, Phone, Role badge (`ADMIN`, `STAFF`, `DRIVER`, `CUSTOMER`), Status (Active / Disabled), Last Login.
  2. **Create / Edit User Dialog:** Role selection, password reset generator, linked Driver profile selector.
  3. **Audit Log Viewer:** Read-only chronological feed of system security events, schedule alterations, price overrides, and payment recordings.

---

## 3. Technology Stack & Directory Structure

```
frontend/
├── public/                     # Static assets, favicon, bus graphics
├── src/
│   ├── assets/                 # Icons, illustration SVG, fallback images
│   ├── components/
│   │   ├── ui/                 # Atomic shadcn/ui components
│   │   ├── domain/             # Reusable fleet & bus domain widgets
│   │   ├── layout/             # Header, Sidebar, BottomNav, PageContainer
│   │   └── ai/                 # AI Drawer, PromptBar, DraftPreviewCard
│   ├── config/                 # Navigation items, portal constants, route paths
│   ├── hooks/                  # Custom React hooks (useAuth, useSchedule, useConflictCheck)
│   ├── lib/                    # Utilities (currency formatters, date utils, api client)
│   ├── pages/                  # Page routes grouped by module
│   │   ├── auth/               # Login, ForgotPassword
│   │   ├── dashboard/          # Fleet overview, KPIs
│   │   ├── vehicles/           # Fleet catalog, add/edit, maintenance
│   │   ├── drivers/            # Driver roster, schedule, profile
│   │   ├── bookings/           # Booking requests inbox, quote modal
│   │   ├── schedule/           # Dispatch calendar, Gantt timeline
│   │   ├── routes/             # Map route planner, distance & fuel
│   │   ├── trips/              # Active trip execution monitor
│   │   ├── finance/            # Quotations, payments, expenses, profit
│   │   ├── customers/          # CRM directory, customer history
│   │   ├── ai/                 # AI smart intake workspace
│   │   ├── reports/            # Financial and utilization analytics
│   │   ├── users/              # User accounts & RBAC management
│   │   ├── public/             # Customer booking landing page, Order lookup
│   │   └── driver/             # Driver mobile PWA portal
│   ├── services/               # Typed API services (vehiclesApi, bookingsApi, aiApi)
│   ├── stores/                 # Client UI state (sidebar toggle, active draft state)
│   ├── types/                  # TypeScript interfaces (domain entities, API DTOs)
│   ├── App.tsx                 # App root & Router tree
│   ├── main.tsx                # Entry point
│   └── index.css               # Tailwind directives & CSS custom property tokens
├── index.html
├── package.json
├── tailwind.config.ts
├── tsconfig.json
└── vite.config.ts
```

---

## 4. Phased Execution Roadmap & Milestones

### Phase 0: Design System & Core Scaffold
- Set up Vite + React + TypeScript in `frontend/`.
- Configure Tailwind CSS with the color and typography tokens defined in `docs/DESIGN_SYSTEM.md`.
- Set up `shadcn/ui` foundational components (`Button`, `Badge`, `Input`, `Dialog`, `Table`, `Card`, `Sheet`, `Calendar`).
- Implement the three layout shells:
  1. `AdminLayout` (Collapsible sidebar, sticky top header, AI drawer).
  2. `PublicLayout` (Customer landing page header, hotline/Zalo bar, footer).
  3. `DriverLayout` (Mobile viewport, bottom navigation bar).
- Build mock data layer for rapid offline validation before backend API integration.

### Phase 1: Core Operations (P0 Requirements)
- **Module 01 (Vehicles):** Fleet list, Add/Edit vehicle form, 29/35/45 seat configuration, status updates.
- **Module 04 (Drivers):** Driver roster, license validation alerts.
- **Module 08 (Online Booking):** Public booking request form (`/book`), order lookup (`/lookup`), Admin booking inbox.
- **Module 07 (Schedule & Dispatch):** Gantt/Calendar dispatch board, hard vehicle overlap prevention check, driver overlap check.

### Phase 2: AI Intake, Maps, CRM & Finance (P1 Requirements)
- **Module 10 (AI Assistant):** Smart intake from text and message paste, AI Draft Preview Card with explicit human approval checkpoint, operational Q&A drawer.
- **Module 05 (Maps & Routing):** Route visualization, distance and travel duration estimation, fuel costing widget.
- **Module 06 (Finance):** Three-tier pricing display (Quoted, Locked, Collected), payment logging, trip expense receipts, profit report.
- **Module 09 (Customer CRM):** Customer directory, trip history, loyalty tags.
- **Module 02 (Dashboard):** Operational KPI metrics, active trips feed, maintenance due reminders.

### Phase 3: Driver PWA & Multimodal AI (P2 Requirements)
- **Driver PWA App:** Mobile-optimized active trip execution card ("Bắt đầu", "Đến điểm đón", "Hoàn thành"), emergency incident reporter, GPS sharing toggle.
- **Multimodal AI Intake:** Speech-to-text voice booking intake, paper booking image OCR review card.
- **Live Fleet Tracking:** Map interface showing live driver GPS positions for active trips.

### Phase 4: Commercial SaaS Multi-Tenancy (P3 Future)
- Tenant organization switcher (`organization_id`).
- Subscription plan management.

---

## 5. Frontend Quality Assurance & Verification Criteria

| Verification Area | Acceptance Standard | Testing Method |
|---|---|---|
| **AI Human-in-the-Loop** | AI can never trigger an automatic booking confirmation, schedule commit, or payment authorization. A human confirmation button is mandatory. | End-to-end user journey test |
| **Conflict Blocking** | Assigning an overlapping time slot to a vehicle or driver is blocked with a red conflict modal. | Unit & integration test on dispatch validator |
| **Price State Integrity** | Quoted price, locked price, and collected payment are clearly separated and audited. | Visual regression & form assertion |
| **Responsiveness** | Public booking works seamlessly on mobile (375px+). Admin dashboard works smoothly on desktop (1280px+). Driver portal is 100% thumb-friendly. | Multi-device viewport testing |
| **Accessibility** | Minimum WCAG 2.1 AA color contrast on all badges, buttons, and alert states. | Automated Axe / Lighthouse audit |
