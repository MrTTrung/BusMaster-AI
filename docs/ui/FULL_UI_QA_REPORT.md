# AI SMART BUS – Full UI Redesign: QA Report

Date: 2026-12-22. Environment:
- Vite dev server on port 3000.
- FastAPI on port 8000 against `ai_smart_bus_test`, with `AI_PROVIDER=disabled` (no paid AI call was made).

## 1. Automated checks (final run, HEAD `29a2e66`)

| Check | Result |
|---|---|
| `tsc --noEmit` | PASS (0 errors) |
| `npm run build` | PASS; main chunk 344.44 kB (gzip 111.84 kB) |
| Browser suite `live` (routes, RBAC guards, booking/AI flows, responsive, token handling) | **84/84 PASS**. 6 failed requests, all expected: 503 from disabled AI, 403 when reading another customer's booking, 401 with a corrupted token |
| Browser suite `accounts` (register, login, logout, driver application, role change) | **56/56 PASS**. 3 expected failed requests. The 2 test accounts it creates were removed afterwards |
| Responsive sweep: 231 screenshots | 0 overflow, 0 console errors (see the responsive report) |

## 2. Functional checks on the real API (per module)
| Module | Check | Result |
|---|---|---|
| C1 Layouts | Account menu opens by pointer and keyboard; logout works from the menu; sidebar collapse persists | PASS |
| C2 Driver | Incident reported from `/driver/trips`; read back through the admin API (VEHICLE / BREAKDOWN, linked to the trip) | PASS |
| C3 Dashboard | KPI values match API totals; 7/30-day toggle; staff sees the same dashboard | PASS |
| C4 Fleet | Status changed AVAILABLE → MAINTENANCE → AVAILABLE from the list; a non-standard seat value is kept in the edit form | PASS |
| C12 Operations | Incident created (SEVERE_TRAFFIC), listed with its label and time | PASS |
| C12 Operations | Maintenance with end before start: blocked inline, no request sent | PASS |
| C12 Operations | Maintenance created with a vehicle picked from the list and cost 1 500 000; the list shows the plate and "1.500.000 ₫" | PASS |
| C12 Operations | Empty submit shows field errors (vehicle, type, dates; description for incidents) | PASS |
| C11 Finance | Rules tab: ADMIN sees the form; STAFF sees read-only text | PASS |
| C11 Finance | Payments and refunds tabs render; a refund still refreshes payments (sections stay mounted) | PASS (render). Refund flow logic unchanged from TASK 18.2 |
| RBAC | STAFF opening `/admin/users` gets the access-denied screen; the Quản trị group is hidden for STAFF | PASS |

## 3. Accessibility
| Check | Result |
|---|---|
| First Tab on public, admin and driver pages | Focuses the visible "Bỏ qua tới nội dung chính" skip link |
| Focus ring | Visible on controls (checked on the admin account trigger) |
| `prefers-reduced-motion: reduce` | 0 running animations on home, dashboard and driver trips |
| Zoom | Not locked |
| Landmarks and labels | One `h1` per page via PageHeader; breadcrumb `nav` with `aria-current`; KPI strips are `role=group` with a label; icon-only buttons have `aria-label`; the chart has a table alternative |

**Not done:** no screen-reader walkthrough (NVDA or VoiceOver) and no automated contrast audit (axe). Colours follow the token contrast documented in the design system, but only spot checks were made.

## 4. Data written during QA
All writes went to `ai_smart_bus_test` only:
- 1 incident (driver UI).
- 1 incident and 1 maintenance record (operations UI).
- 1 vehicle status round-trip.
- 2 temporary accounts, removed by the cleanup script.

The dev DB `ai_smart_bus` was not touched by QA.

## 5. Remaining bugs and risks
- None open from this task's checks.
- The risks and leftovers listed in the implementation report §7 still apply: unrouted mock pages, the AI card gradient, and the AuditLog index drift.
