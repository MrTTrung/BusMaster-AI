# AI SMART BUS – Full UI Redesign: Implementation Report

Branch: `feature/frontend-integration`. Date: 2026-12-22.
Inputs: [FULL_UI_AUDIT.md](FULL_UI_AUDIT.md) (Phase A) and [FULL_DESIGN_SYSTEM.md](FULL_DESIGN_SYSTEM.md) (Phase B).

Scope rules followed: frontend only. No backend change, no new endpoint, no API contract or role change, no new package, no mock data, no invented business rule.

## 1. Commits

| Commit | Module | Content |
|---|---|---|
| `faa4e84` | Phase A/B | Audit and design system documents |
| `5831f0c` | C1 Global layouts | Admin, public and driver shells, account menus, support contact from env |
| `89b33d7` | C2 Customer + driver | Home, lookup, my bookings, 404, driver trips, incident report |
| `0c327f9` | C3 Dashboard | KPI strip, booking trend chart, alerts, PageHeader |
| `21ae9bd` | C4 Fleet | Vehicles table (≥1440 px) / cards, status switch, actions |
| `2903b62` | C5–C13 Modules | Drivers, customers, bookings, trips, schedule, finance, operations, analytics, AI assistant, deferred |
| `29a2e66` | C5 follow-up | PageHeader on users and driver applications |

## 2. Routes

### Redesigned in this task
| Route | Change |
|---|---|
| Admin shell (all `/admin/*`) | Grouped, collapsible sidebar (state kept in localStorage), active indicator, mobile drawer, role-based groups (Quản trị only for ADMIN), lazy account menu |
| Public shell | Honest nav and footer; fake hotline, Zalo and office details removed; contact shown only when `VITE_SUPPORT_PHONE` / `VITE_SUPPORT_ZALO_URL` are set |
| Driver shell | Full-width header, profile and sign out with 44 px targets; no phone frame |
| `/` | Navy hero, real booking steps, 29/35/45-seat cards, principles that match the actual system (conflict guard, AI drafts only) |
| `/lookup` | Says plainly that lookup without an account is not supported yet (D-04/D-05), and offers links instead of a form that does nothing |
| `/my-bookings` | Status hint under each badge and on the detail page |
| `*` (404) | Restyled |
| `/driver/trips` | Status labels, stops timeline, incident dialog with validation, refresh |
| `/admin/dashboard` | KPI strip (operational counts linking to lists), 7/30-day trend chart with a table view, attention list, pending list. No revenue |
| `/admin/vehicles` | Table at ≥1440 px, cards below; inline status switch |
| `/admin/drivers`, `/customers`, `/bookings`, `/trips`, `/schedule` | PageHeader with breadcrumb; KpiStrip fed by API totals |
| `/admin/finance` | Tabs: payments / refunds / price rules (`?tab=`). Price rule payload shown as stored JSON, never interpreted. Create and toggle remain ADMIN only |
| `/admin/operations` | Tabs: incidents / maintenance (`?tab=`). Vietnamese labels, vehicle picker instead of a raw UUID, `end ≥ start` validation, plate and formatted dates in lists |
| `/admin/booking-analytics` | PageHeader; date form in the header actions |
| `/admin/ai-assistant` | PageHeader; AI accent changed from violet to teal. Draft → edit → confirm flow unchanged |
| `/admin/routes`, `/admin/reports` | DeferredPage: "not available yet", no demo data |
| `/admin/users`, `/admin/driver-applications` | PageHeader only |

### Not redesigned (kept from TASK 22 Phase 1, which already meets the design system)
`/login`, `/register`, `/driver-application`, `/my-driver-application`, `/profile` (all roles), `/my-bookings/:bookingId` layout, `/book`. Their content and validation were finished in TASK 22 and only inherit the new shells.

### Not built, because there is no API (documented, not faked)
- Public trip search and online payment.
- A customer refund page.
- A driver schedule or calendar view, and a week view in the schedule.
- Notifications.
- Route and fuel management, and reports (`/admin/routes`, `/admin/reports`).
- Departure, route and customer details on the driver screen: DRIVER has no read access to bookings (`VIEW_ROLES` = ADMIN, STAFF, CUSTOMER).

## 3. Files

**New components**
- `components/ui/dropdown-menu.tsx`
- `components/layout/account-trigger.tsx` and `account-menus.tsx` (lazy)
- `components/layout/PageHeader.tsx`
- `components/domain/kpi-strip.tsx`
- `lib/support-contact.ts`

**Changed shared pieces**
- `components/ui/button.tsx`: `asChild` fixed.
- `components/ui/badge.tsx`: `ai` variant is now teal.
- `components/domain/booking-status-badge.tsx`: adds `BOOKING_STATUS_HINT`.
- `lib/status-labels.ts`: incident, category and stop labels.
- `components/domain/ai-draft-preview-card.tsx` and `vehicle-status-badge.tsx`: teal instead of violet.

**Pages:** every route listed in §2. Config: `vite-env.d.ts` and `.env.example` (two optional, empty support-contact variables).

No component was duplicated. Existing `FormField`, `EmptyState`, `ErrorState`, `Skeleton`, `Tabs`, `Badge` and `Select` were reused.

## 4. APIs used (unchanged contract)
- `/api/v1/bookings` (+ `/analytics`), `/trips` (+ `/stops`, `/incidents`), `/vehicles`, `/drivers`, `/customers`, `/schedules`.
- `/payments`, `/refunds`, `/price-rules`, `/incidents`, `/vehicles/{id}/maintenance`, `/maintenance`.
- `/users`, `/driver-applications`, `/auth/*`, `/ai/*`.

All errors surface through `ErrorState`, `FormAlert` or a toast; none are swallowed.

## 5. Business rules not invented (Business Decision Matrix, still open)
- Price formula (D-06): rule payload stays opaque.
- Revenue definition: the dashboard shows none. Analytics shows "Tổng giá chốt" labelled "không phải doanh thu".
- Booking code format; route, distance and ETA; cancellation and refund policy.
- AI weights and forecasting; INACTIVE-driver policy; duplicate-booking policy.
- Support phone and Zalo (provided by env, otherwise hidden).
- Home page claims (only system facts used).
- Lookup without an account (D-04/D-05).
- Payment gateway (none).

## 6. Performance
- Main bundle: 342.70 kB baseline → **344.44 kB** (+1.7 kB, gzip 111.84 kB).
- The account menus (Radix dropdown) are lazy, at 5.5 kB gzip. recharts, motion and all pages stay in lazy route chunks.
- No new dependency.

## 7. Known leftovers
- `pages/admin/RoutesPage.tsx`, `ReportsPage.tsx` and `lib/mock-data.ts` contain mock data and fabricated figures. **They are not routed** (the router serves DeferredPage), so users never see them. Deleting them is a cleanup outside this task's file scope and is left for approval.
- The AI draft card keeps a faint teal-to-white background gradient that marks AI content. It is not purple and not neon; review if even that is unwanted.
- Backend drift (outside this task): the `AuditLog` model does not declare the 4 indexes created by migration D-16 (`alembic check` reports it). It is waiting for a decision.
