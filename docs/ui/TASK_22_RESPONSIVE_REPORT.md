# TASK 22 – Responsive, motion and accessibility report

Method: headless Chrome over CDP against the dev server (port 3000) and the
backend on the **test database** with the AI provider disabled. Each page is
opened as the right role, screenshotted, and checked for horizontal overflow
(`scrollWidth − innerWidth`) and console errors. Run date 2026-12-22.

## 1. Overflow sweep (final run)

Widths 375, 390, 768, 1366, 1920 × 10 pages = **50 combinations: 0 overflow, 0 console errors.**

Pages: `/login`, `/register`, `/profile` (customer), `/profile?tab=membership`,
`/driver-application`, `/my-driver-application`, `/admin/driver-applications`,
`/admin/users`, `/` (customer), `/admin` (dashboard).

Earlier per-phase runs (also 0 overflow, 0 console errors after fixes):
register with errors (5 widths), profile tabs for customer/driver/admin (4 widths),
application steps 1–3 and status pages (375/768/1366), admin list / panel /
approve dialog / reject validation (4 widths), users list / panel / role confirmation (4 widths).

## 2. Layout behaviour by width

| Screen | < 768 px | 768–1279 px | ≥ 1280 px |
|---|---|---|---|
| Login / Register | Form only, logo above card | Form only | Hero panel + form (from 1024 px) |
| Profile | Horizontal scrollable tab bar; active tab scrolled into view | Same | Vertical tab list beside content (from 1024 px) |
| Driver application | Stepper shows only the current label; label/value review in two columns | Full labels | Full labels |
| Admin applications | List rows (tap opens full-width panel) | List rows | Table, panel 512 px |
| Admin users | Card list + row actions | Table | Table |
| Dialogs | Width = viewport − margin, buttons stacked | Side by side | Side by side |

## 3. Issues found and fixed during the checks

| Issue | Fix |
|---|---|
| "Invalid hook call" on first load of `/login` and `/profile` (dev only) | Pre-bundle `motion/react` and `@radix-ui/react-tabs` |
| Public header logo text wrapped into the top bar at 375 px | Logo text from `sm`, tagline from `xl` |
| Floating Zalo/call buttons covered form fields on phones | Hidden on phones on account pages (links stay in the top bar) |
| Stepper label truncated at 1366 px | Shorter labels |
| `<div>` inside `<p>` in the admin panel header | Badge moved out of the description |
| Steps still faded under reduced motion (Motion's `reducedMotion="user"` keeps opacity) | All Motion transitions use duration 0 when reduced motion is requested |

## 4. Motion and reduced motion (measured)

Probe: switch from step 1 to step 2 of the application and check the DOM 120 ms later.

| Emulated `prefers-reduced-motion` | Step 2 present after 120 ms |
|---|---|
| `reduce` | yes (instant) |
| `no-preference` | no (0.22 s transition still running, as designed) |

No looping or parallax animation exists on these screens.

## 5. Keyboard and focus (measured with real Tab / arrow key events)

| Check | Result |
|---|---|
| `/login`: 3 × Tab | focus on the password field, focus ring (box-shadow) present |
| `/register`: 5 × Tab | focus on the password field in document order |
| `/profile` ≥1024 px: ArrowDown on the tab list | moves to "Thông tin liên hệ" (vertical tabs) with a visible ring |
| Dialogs / panel | Radix focus trap, Escape closes, focus returns to the opener |
| Zoom | `user-scalable=no` removed |

## 6. Not tested

- Real phones / Safari / Firefox (Chrome only).
- Screen-reader output (NVDA/VoiceOver) was not run; the ARIA wiring was checked in code.
- Colour contrast was not measured with a tool; text uses the existing foreground/muted tokens and white on navy/blue.
