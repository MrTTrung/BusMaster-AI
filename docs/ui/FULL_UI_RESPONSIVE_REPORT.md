# AI SMART BUS – Full UI Redesign: Responsive Report

Date: 2026-12-22. Tool: headless Chrome via DevTools protocol (scratchpad script `ui_shots.mjs`).
Data: test DB `ai_smart_bus_test` through the real backend on port 8000, with `AI_PROVIDER=disabled`.

## 1. Final sweep (Phase D)

**Coverage:** 33 page variants × 7 widths (375, 390, 768, 1024, 1366, 1440, 1920) = **231 screenshots**. Widths below 800 px use mobile emulation.

**Roles covered:**
- Anonymous, CUSTOMER, DRIVER, ADMIN, STAFF.
- Staff-only views: dashboard, price rules (read-only), and `/admin/users` (access-denied screen).

**Result:**

| Check | Result |
|---|---|
| Horizontal overflow (`scrollWidth − innerWidth > 0`) | **0 / 231** |
| Console errors and uncaught exceptions | **0** |
| Viewport meta | `width=device-width, initial-scale=1.0`; zoom not locked |

**Pages:**
- Public and customer: `/`, `/book`, `/lookup`, `/login`, `/register`, `/driver-application`, 404, `/my-bookings`, `/profile`, `/my-driver-application`.
- Driver: `/driver/trips`, `/profile`.
- Admin: dashboard, booking-analytics, bookings, ai-assistant, schedule, trips, vehicles, drivers, customers.
- Admin, finance and operations: finance (payments, rules), operations (incidents, maintenance).
- Admin, other: routes, reports, users, driver-applications, profile.

## 2. Layout behaviour by breakpoint

| Width | Admin shell | Tables | Forms / side panels |
|---|---|---|---|
| 375–390 | Drawer sidebar; header shows avatar only | Card lists | Single column; on operations, the create form comes first |
| 768 | Drawer | Cards, 2 columns where useful | Single column |
| 1024 | Fixed sidebar (collapsible) | Cards (vehicles), tables on list pages already built for it | KPI strips at 2–3 columns; header actions wrap under the title |
| 1366 | Fixed sidebar | Tables | Finance and operations still stacked (list above form) |
| 1440–1920 | Fixed sidebar; content capped at 1600 px | Vehicles table from 1440 px | Two-column list + form (finance rules, operations) |

## 3. Issues found and fixed during the sweep
| Issue | Fix |
|---|---|
| Vehicle table cells wrapped at 1440 and actions were cut at 1280 | `whitespace-nowrap`; table only from 1440 px, cards below |
| Dashboard chart Y-axis label clipped | Margin 0, YAxis width 32 |
| Analytics title squeezed to two lines at 1024 by the date form | PageHeader: title keeps at least 16 rem; actions wrap and align right |
| Price-rule empty state said "khung bên cạnh" on mobile, where the form sits below | Copy changed to name the form |

## 4. Screenshots
- In the repo, [screenshots/before](screenshots/before) and [screenshots/after](screenshots/after): home, lookup, dashboard, vehicles, bookings, finance, operations and driver trips, at 375 and 1366 px.
- The full sets (Phase A baseline at 21 routes × 3 widths, the 231-shot final sweep, and per-module checks) were kept in the session scratchpad only; they can be regenerated with the same configs.

## 5. Limits
- Emulated viewports in Chrome only. Safari and Firefox were not tested, and no real devices were used.
- Height was fixed at 820 / 900 px; landscape phones were not covered.
