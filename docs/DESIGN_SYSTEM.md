# AI Smart Bus — Design System Specification

**Status:** Draft for Architecture & UI/UX Approval  
**Target Platform:** AI-powered Bus Booking & Fleet Management Platform  
**Frontend Framework:** React 18+ / 19, TypeScript, Tailwind CSS, shadcn/ui, Lucide React  
**Source Documents:** `AGENTS.md`, `docs/BUSINESS_ANALYSIS.md`, `docs/REQUIREMENTS.md`, `docs/USE_CASES.md`

---

## 1. Design Philosophy & Visual Principles

The AI Smart Bus platform is a mission-critical transportation operating system designed for bus owners, dispatchers, drivers, and traveling customers. The design language must balance dense, real-time fleet operations with effortless clarity, error prevention, and trustworthy AI interaction.

### 1.1 Core Principles

1. **High Visual Hierarchy & Fast Scanning:** Fleet operators make time-sensitive decisions. Dispatch boards, calendars, and tables must highlight urgent conflicts, vehicle statuses, and pending customer quotes with zero visual ambiguity.
2. **Predictable & Guarded AI UX:** AI assistance is a core differentiator, but AI is strictly an advisor, never an autonomous authority. All AI-suggested schedules, pricing calculations, and draft intakes must be visually demarcated (distinct purple/violet hue) with explicit human approval checkpoints.
3. **Multi-Portal Context Adaptation:**
   - **Admin/Staff Operations Portal:** High information density, keyboard navigable, optimized for desktop displays (1280px+).
   - **Customer Booking Portal:** Welcoming, accessible, clean, transparent pricing preview, mobile-optimized, high legibility for all age demographics with prominent direct hotline/Zalo assistance.
   - **Driver Portal:** Mobile-first (PWA), high-contrast touch targets ($\ge 48\text{px}$), minimal distraction while on the road, single-click progression actions.
4. **Resilient Data States:** Every view must gracefully handle loading skeletons, empty states with clear calls-to-action, network reconnectivity banners, and inline validation warnings.

---

## 2. Color System & Semantic Tokens

The color palette is built using modern HSL/OKLCH color spaces mapped to CSS custom properties compatible with Tailwind CSS and `shadcn/ui`.

### 2.1 Base & Brand Color Palette

| Token Name | Light Value (Hex / HSL) | Dark Value (Hex / HSL) | Usage |
|---|---|---|---|
| `--background` | `#FFFFFF` / `0 0% 100%` | `#0B0F17` / `222 47% 7%` | Main canvas background |
| `--foreground` | `#0F172A` / `222 47% 11%` | `#F8FAFC` / `210 40% 98%` | Primary text and headings |
| `--card` | `#FFFFFF` / `0 0% 100%` | `#111827` / `222 36% 11%` | Card & panel surface |
| `--card-foreground` | `#0F172A` / `222 47% 11%` | `#F8FAFC` / `210 40% 98%` | Text on card surfaces |
| `--popover` | `#FFFFFF` / `0 0% 100%` | `#111827` / `222 36% 11%` | Popovers, dropdowns, menus |
| `--popover-foreground` | `#0F172A` / `222 47% 11%` | `#F8FAFC` / `210 40% 98%` | Popover text |
| `--primary` | `#1E40AF` / `224 76% 40%` | `#3B82F6` / `217 91% 60%` | Primary brand blue (Transportation Blue) |
| `--primary-foreground` | `#FFFFFF` / `0 0% 100%` | `#FFFFFF` / `0 0% 100%` | Text on primary brand blue |
| `--secondary` | `#F1F5F9` / `210 40% 96%` | `#1E293B` / `217 33% 18%` | Secondary buttons & surface fills |
| `--secondary-foreground`| `#1E293B` / `222 47% 11%` | `#F8FAFC` / `210 40% 98%` | Secondary button labels |
| `--muted` | `#F8FAFC` / `210 40% 98%` | `#1E293B` / `217 33% 18%` | Muted backgrounds, table headers |
| `--muted-foreground` | `#64748B` / `215 16% 47%` | `#94A3B8` / `215 20% 65%` | Subtitles, helper text, placeholders |
| `--accent` | `#EFF6FF` / `214 100% 97%`| `#1E293B` / `217 33% 18%` | Interactive hover highlights |
| `--accent-foreground` | `#1D4ED8` / `224 76% 48%` | `#60A5FA` / `217 91% 68%` | Highlighted text |
| `--border` | `#E2E8F0` / `214 32% 91%` | `#283548` / `217 28% 22%` | Element borders & dividers |
| `--input` | `#E2E8F0` / `214 32% 91%` | `#283548` / `217 28% 22%` | Form field borders |
| `--ring` | `#1E40AF` / `224 76% 40%` | `#3B82F6` / `217 91% 60%` | Focus ring indicator |

---

### 2.2 Semantic Status & Conflict Colors

These colors convey operational state across vehicles, bookings, schedules, and financial transactions.

```
+---------------------------------------------------------------------------------+
| Semantic Status Palette                                                         |
|                                                                                 |
|  [ SUCCESS ]       Emerald-600 (#059669) - Available, Completed, Paid, Valid    |
|  [ WARNING ]       Amber-500 (#D97706)   - Maintenance Due, Expiry Near, Alert  |
|  [ DANGER/CONFLICT]Rose-600 (#E11D48)    - Overlap Conflict, Cancelled, Overdue |
|  [ INFO/SCHEDULED] Blue-600 (#2563EB)    - Quoted, Reserved, Upcoming Trip      |
|  [ AI DRAFT/ASSIST]Violet-600 (#7C3AED)  - AI Suggested, Unapproved Draft       |
+---------------------------------------------------------------------------------+
```

#### Detailed Semantic Specifications

1. **Success (Available / Completed / Paid / Valid)**
   - Light: Background `#ECFDF5` (`emerald-50`), Border `#A7F3D0` (`emerald-200`), Text `#065F46` (`emerald-800`), Dot/Icon `#059669` (`emerald-600`).
   - Dark: Background `#064E3B` / 20%, Border `#059669`, Text `#6EE7B7` (`emerald-300`).
2. **Warning (Inspection Due / Maintenance Warning / Unpaid Reminder)**
   - Light: Background `#FFFBEB` (`amber-50`), Border `#FDE68A` (`amber-200`), Text `#92400E` (`amber-800`), Dot/Icon `#D97706` (`amber-600`).
   - Dark: Background `#78350F` / 20%, Border `#D97706`, Text `#FCD34D` (`amber-300`).
3. **Danger / Conflict (Schedule Overlap / Unqualified Driver / Cancelled)**
   - Light: Background `#FFF1F2` (`rose-50`), Border `#FECDD3` (`rose-200`), Text `#9F1239` (`rose-800`), Dot/Icon `#E11D48` (`rose-600`).
   - Dark: Background `#881337` / 25%, Border `#E11D48`, Text `#FDA4AF` (`rose-300`).
4. **AI Suggestion & Draft Intake (Requires Human Approval)**
   - Light: Background `#F5F3FF` (`violet-50`), Border `#DDD6FE` (`violet-200`), Text `#5B21B6` (`violet-800`), Badge `#7C3AED` (`violet-600`).
   - Dark: Background `#4C1D95` / 25%, Border `#8B5CF6`, Text `#C4B5FD` (`violet-300`).

---

### 2.3 Domain Status Color Matrix

| Domain Entity | Status Value | Badge Style (Light / Dark) | Icon Indicator |
|---|---|---|---|
| **Vehicle** | `Available` | Emerald Subtle / Emerald Dark | CheckCircle2 |
| | `Reserved` | Blue Subtle / Blue Dark | CalendarCheck |
| | `In Trip` | Violet Subtle / Violet Dark | PlayCircle / Bus |
| | `Maintenance` | Amber Subtle / Amber Dark | Wrench / AlertTriangle |
| | `Inactive` | Slate Subtle / Slate Dark | Ban / PowerOff |
| **Booking** | `Pending Request` | Amber Subtle / Amber Dark | Clock |
| | `Quoted / In Review` | Sky Subtle / Sky Dark | FileText |
| | `Confirmed` | Indigo Subtle / Indigo Dark | ShieldCheck |
| | `Completed` | Emerald Subtle / Emerald Dark | CheckCircle |
| | `Cancelled` | Rose Subtle / Rose Dark | XCircle |
| **Driver** | `Active / Ready` | Emerald Subtle / Emerald Dark | UserCheck |
| | `On Trip` | Violet Subtle / Violet Dark | Navigation |
| | `Off Duty / Rest`| Slate Subtle / Slate Dark | Coffee |
| | `License Expiring`| Amber Alert / Amber Alert | AlertCircle |
| **Finance** | `Quoted Estimate`| Sky Subtle | Calculator |
| | `Locked / Confirmed`| Indigo Subtle | Lock |
| | `Deposit Paid` | Teal Subtle | Receipt |
| | `Fully Settled` | Emerald Subtle | DollarSign / Check |
| | `Outstanding Debt`| Rose Subtle | AlertOctagon |

---

## 3. Typography & Scale

The typography is built around clean, high-legibility geometric sans-serif typefaces with open counters and tabular numerals for financial and scheduling data.

- **Primary Font Family:** `Inter`, `-apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif`
- **Monospace / Numerical Font Family:** `JetBrains Mono`, `ui-monospace`, `SFMono-Regular`, `Menlo`, monospace (used for license plates, currency amounts, timestamps, and order codes).

### 3.1 Type Scale

| Scale | Size | Line Height | Font Weight | Typical Application |
|---|---|---|---|---|
| `text-xs` | `12px` (`0.75rem`) | `16px` | Regular (400) / Medium (500) | Badges, table metadata, helper labels, timestamps |
| `text-sm` | `14px` (`0.875rem`) | `20px` | Regular (400) / Medium (500) | Default body, table cells, form inputs, button labels |
| `text-base` | `16px` (`1.00rem`) | `24px` | Regular (400) / SemiBold (600) | Lead body, dialog descriptions, modal inputs |
| `text-lg` | `18px` (`1.125rem`) | `28px` | SemiBold (600) | Card titles, section headers, summary metrics |
| `text-xl` | `20px` (`1.25rem`) | `28px` | SemiBold (600) / Bold (700) | Modal titles, drawer headers, KPI stat values |
| `text-2xl` | `24px` (`1.50rem`) | `32px` | Bold (700) | Primary view headings, dashboard section titles |
| `text-3xl` | `30px` (`1.875rem`) | `36px` | Bold (700) / ExtraBold (800) | Main dashboard KPI summary numbers |
| `text-4xl` | `36px` (`2.25rem`) | `40px` | ExtraBold (800) | Public customer marketing hero headline |

### 3.2 Numerical Display Rules
- All currency values must use tabular numerals (`font-feature-settings: 'tnum' 1;`) to ensure column alignment in data tables.
- Standard Vietnamese currency formatting: `7.500.000 ₫` (period thousand-separators, space, Vietnamese đồng symbol).

---

## 4. Spacing, Sizing, Elevation & Grid System

### 4.1 Spacing Scale (8pt Baseline with 4pt Micro-adjustments)

```
0   = 0px
1   = 4px   (micro padding, gap between icon & text)
2   = 8px   (standard chip/badge padding, compact form gaps)
3   = 12px  (compact card padding, button padding-x)
4   = 16px  (standard card padding, form group gap)
5   = 20px  (modal inner spacing)
6   = 24px  (table container padding, page section gap)
8   = 32px  (dashboard grid gap, public landing section padding)
12  = 48px  (large section separators)
```

### 4.2 Border Radius

- `rounded-sm`: `4px` — Table cells, nested badges, tags.
- `rounded-md`: `6px` — Form inputs, standard buttons, dropdown menus.
- `rounded-lg`: `8px` — Cards, table containers, popovers, tabs.
- `rounded-xl`: `12px` — Modals, interactive drawers, floating AI widgets.
- `rounded-2xl`: `16px` — Customer landing cards, promo containers.
- `rounded-full`: `9999px` — Avatars, pill badges, floating action buttons.

### 4.3 Elevation & Shadows

| Level | CSS Box Shadow | Intended Usage |
|---|---|---|
| `shadow-none` | `none` | Flat containers, bordered table rows |
| `shadow-xs` | `0 1px 2px 0 rgb(0 0 0 / 0.05)` | Buttons, light input focus |
| `shadow-sm` | `0 1px 3px 0 rgb(0 0 0 / 0.1), 0 1px 2px -1px rgb(0 0 0 / 0.1)` | Surface cards, stat widgets |
| `shadow-md` | `0 4px 6px -1px rgb(0 0 0 / 0.1), 0 2px 4px -2px rgb(0 0 0 / 0.1)`| Dropdowns, popovers, calendar flyouts |
| `shadow-lg` | `0 10px 15px -3px rgb(0 0 0 / 0.1), 0 4px 6px -4px rgb(0 0 0 / 0.1)`| Modals, side drawers, command search |
| `shadow-xl` | `0 20px 25px -5px rgb(0 0 0 / 0.1), 0 8px 10px -6px rgb(0 0 0 / 0.1)`| AI Assistant drawer, sticky floating dock |

---

## 5. Layout Shells & Navigation Architecture

The platform is structured into three dedicated layout shells:

```
+---------------------------------------------------------------------------------------+
| 1. ADMIN & OPERATIONS SHELL                                                           |
| +-----------------------------------------------------------------------------------+ |
| | TOP HEADER: Brand | Search (Cmd+K) | Conflict Alert Pill | AI Trigger | Notif | Profile| |
| +------------+----------------------------------------------------------------------+ |
| | SIDEBAR    | MAIN VIEWPORT                                                        | |
| | - Dashboard| +------------------------------------------------------------------+ | |
| | - Bookings | | BREADCRUMBS & ACTION HEADER (Title, Filter Pills, Primary Action)| | |
| | - Schedule | +------------------------------------------------------------------+ | |
| | - Fleet    | |                                                                  | | |
| | - Drivers  | | CONTENT AREA (Cards / Data Table / Calendar / Route Canvas)      | | |
| | - Customers| |                                                                  | | |
| | - Finance  | |                                                                  | | |
| | - Reports  | +------------------------------------------------------------------+ | |
| | - Settings | (Collapsible AI Draft Assistant Drawer on right side)                | |
| +------------+----------------------------------------------------------------------+ |
+---------------------------------------------------------------------------------------+
```

### 5.1 Admin / Staff Shell Specifications
- **Sidebar Width:** `256px` (expanded), `72px` (collapsed icon-only mode with tooltips).
- **Header Height:** `64px` sticky (`top-0 z-30`) with blur effect (`backdrop-blur-md bg-background/80`).
- **Sidebar Navigation Structure:**
  1. **Overview:** Dashboard (`/admin/dashboard`)
  2. **Operations:**
     - Bookings & Requests (`/admin/bookings`) — with badge count of `Pending`
     - Schedule & Calendar (`/admin/schedule`) — Gantt & Calendar dispatch view
     - Active Trips (`/admin/trips`) — Live execution monitoring
     - Route & Maps (`/admin/routes`) — Waypoints, distance & fuel calculations
  3. **Fleet & Personnel:**
     - Fleet Vehicles (`/admin/vehicles`) — 29, 35, 45 seats, maintenance & inspection
     - Drivers (`/admin/drivers`) — License records, shifts, performance
     - Customers (`/admin/customers`) — CRM, trip history, loyalty
  4. **Commercial & Intelligence:**
     - AI Intake & Recommendations (`/admin/ai-assistant`) — Draft reviews & Q&A
     - Finance & Invoicing (`/admin/finance`) — Quotation, payments, expenses, profit
     - Reports & Analytics (`/admin/reports`) — Utilization, revenue graphs
  5. **System:**
     - Users & Roles (`/admin/users`) — RBAC (`ADMIN`, `STAFF`, `DRIVER`, `CUSTOMER`)
     - Settings (`/admin/settings`) — Pricing rules, system policies

### 5.2 Public Customer Booking Shell Specifications
- **Header:** Sticky responsive navbar with Logo, "Fleet Showcase", "Pricing Guide", "Check Order Status", Language switcher, Hotline button (`tel:09...`) and Zalo button (`https://zalo.me/...`).
- **Layout Container:** Center-constrained `max-w-7xl mx-auto px-4 sm:px-6 lg:px-8`.
- **Booking Hero Widget:** Prominent booking card at top of fold with instant trip estimator:
  - Route (Pickup, Destination, Waypoints)
  - Date & Time range (Departure & Return)
  - Passenger count / Preferred seat size (29, 35, 45)
  - Instant estimated price tag with explicit notice: *"Báo giá ước tính — Cần xác nhận của nhà xe"*

### 5.3 Driver Mobile Shell (PWA) Specifications
- **Viewport:** Mobile-optimized (`viewport-fit=cover`).
- **Bottom Navigation Bar (Height 60px):**
  - Tab 1: **Chuyến đi** (Upcoming / Active trip)
  - Tab 2: **Lịch chạy** (Weekly schedule)
  - Tab 3: **Sự cố** (Report incident)
  - Tab 4: **Cá nhân** (Profile, license expiry, earnings summary)
- **Active Trip Mode:** Full-screen card showing next waypoint, customer contact call button, GPS share toggle, and huge action button ("Bắt đầu đón", "Đã đến điểm", "Hoàn thành chuyến").

---

## 6. Iconography Standards

The icon set is standardized on `lucide-react` with strict semantic bindings:

- **Fleet / Bus:** `Bus`, `CarFront`, `Fuel`, `Wrench`, `Gauge`
- **Schedule / Time:** `Calendar`, `CalendarDays`, `Clock`, `Hourglass`, `Timer`
- **Actions / Status:** `CheckCircle2`, `AlertTriangle`, `XCircle`, `Plus`, `Edit3`, `Trash2`, `Filter`, `ArrowUpDown`
- **AI / Smart Assistant:** `Sparkles`, `Bot`, `BrainCircuit`, `Wand2`, `Lightbulb`
- **Finance / Transactions:** `Receipt`, `CreditCard`, `CircleDollarSign`, `TrendingUp`, `Wallet`
- **Navigation & Maps:** `MapPin`, `Navigation`, `Route`, `Compass`, `Crosshair`
- **Communication:** `PhoneCall`, `MessageSquare`, `Send`, `Bell`

**Size rules:**
- `w-3.5 h-3.5` (`14px`): Inside compact badges, small buttons.
- `w-4 h-4` (`16px`): Inside standard inputs, table row action buttons, default buttons.
- `w-5 h-5` (`20px`): Inside sidebar items, modal headers, navigation links.
- `w-6 h-6` (`24px`): Feature cards, stat card icon badges.
- `w-8 h-8` (`32px`): Empty state illustrations, major hero icons.
