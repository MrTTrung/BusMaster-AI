# AI SMART BUS – Full Design System (Phase B)

This extends `docs/ui/TASK_22_DESIGN_SYSTEM.md` (Phase 1) to the whole application. It keeps every existing shared component and adds only what was missing.
Source of truth:
- Colours: `frontend/src/index.css` (CSS variables) and `frontend/tailwind.config.ts` (`brand.*`).
- Components: `frontend/src/components/ui/`.

## 1. Colour

| Role | Token | Value | Use |
|---|---|---|---|
| Primary | `--primary` | `224 76% 40%` (#1E40AF, royal blue) | Primary buttons, active navigation, links, focus ring. Kept unchanged: white on it is 8.6:1. |
| Brand blue | `brand.blue` | #2563EB | Illustrations, chart series, hero accents. |
| Navigation / dark surface | `brand.navy` / `brand.navy-soft` | #102A43 / #1B3A5C | Auth hero, landing hero band, driver header. |
| Accent | `brand.teal`, `brand.sky` | #0D9488 / #38BDF8 | AI accents (badge `ai`), secondary highlights. Not for body text on white (sky fails AA). |
| Background | `--background` / `brand.mist` | #FFFFFF / #F8FAFC | Page background (`bg-muted/20` in admin) and surfaces. |
| Surface | `--card` | #FFFFFF | Cards, sheets, dialogs. |
| Border | `--border` | `214 32% 91%` | 1px hairlines everywhere. |
| Text primary | `--foreground` / `brand.ink` | `222 47% 11%` / #172B4D | Headings and body. |
| Text secondary | `--muted-foreground` | `215 16% 47%` | Captions, metadata (4.7:1 on white). |
| Success | emerald-50/200/700 | | Completed, active, approved. |
| Warning | amber-50/200/700 | | Pending, attention. |
| Danger | rose-50/200/700, `--destructive` | | Errors, cancelled, incidents. |
| Information | sky-50/200/700 | | Neutral notices. |

Rules:
- At most one accent family per screen beside status colours.
- No purple gradients, neon or glass effects. The `ai` badge moves from violet to teal in this phase.
- Status is never shown by colour alone: a badge always carries a label, and alerts carry an icon.

## 2. Typography

The font is Inter, already loaded. There is no Geist or Manrope (no new font download).

| Style | Classes |
|---|---|
| Display (landing hero) | `text-4xl sm:text-5xl font-semibold tracking-tight` |
| H1 page title | `text-2xl font-semibold tracking-tight` (via `PageHeader`) |
| H2 section | `text-base font-semibold` |
| H3 card title | `text-sm font-semibold` |
| H4–H6 | `text-sm font-medium` (rare) |
| Body | `text-sm` |
| Caption / metadata | `text-xs text-muted-foreground` |
| Label | `text-sm font-medium` (`Label`, `FormField`) |
| Button | `text-sm font-medium` (from `buttonVariants`) |
| Table | header `text-xs font-medium text-muted-foreground`, cell `text-sm`, numbers `font-tabular` |

## 3. Layout and spacing

- The spacing scale is Tailwind's 4px grid. Page sections use `space-y-6`; cards use `p-4`/`p-6`.
- Radius: `--radius` 0.5rem (inputs, buttons), `rounded-xl` cards, `rounded-2xl` hero blocks.
- Shadow: `shadow-xs`/`shadow-sm` on cards, `shadow-lg` only on overlays.
- Admin content width is fluid. Public content is limited to `max-w-6xl`/`max-w-7xl`.

## 4. Components

Existing components are kept. New ones are marked **new**.

| Component | File | Notes / states |
|---|---|---|
| Button | `ui/button.tsx` | Variants default, secondary, outline, ghost, destructive, link. States: hover, `focus-visible` ring, active, disabled, loading (`isLoading` shows a spinner and sets `aria-busy`). |
| Input / Textarea / Select | `ui/input.tsx`, `ui/textarea.tsx`, `ui/select.tsx` (native select) | Error via `aria-invalid`, plus `FormField` messages. |
| Checkbox / Radio / Switch | native inputs with `accent-primary` | No new dependency. A switch is rendered as a `role="switch"` button where needed. |
| Date picker | native `type="date"` / `datetime-local` | Consistent with the backend's ISO contract. No custom calendar. |
| Form field | `ui/form-field.tsx` | Label, hint, error and ARIA wiring (Phase 1). |
| Password | `ui/password-input.tsx` | Phase 1. |
| Dialog | `ui/dialog.tsx` | Radix. Focus trap, Escape, fade+zoom (reduced motion respected via CSS). |
| Drawer / side panel | `ui/sheet.tsx` | Phase 1. |
| Dropdown menu | **new** `ui/dropdown-menu.tsx` | Radix (already a dependency). Used for the admin user menu. |
| Tooltip | `ui/tooltip.tsx` | `SimpleTooltip`. |
| Badge | `ui/badge.tsx` | Variants default, secondary, outline, success, warning, danger, info, ai (now teal). |
| Avatar | initials circle (layouts) | No image upload API, so initials only. |
| Card | `ui/card.tsx` | |
| Table | `ui/table.tsx` | Above `lg`, otherwise a card list (pattern from Users / Driver applications). |
| Tabs | `ui/tabs.tsx` (Radix) | Used for Finance and Operations. |
| Pagination | `ui/pagination.tsx` | |
| Breadcrumb | **new** inside `layout/PageHeader.tsx` | `nav aria-label="Breadcrumb"`, last item `aria-current="page"`. |
| Page header | **new** `layout/PageHeader.tsx` | Breadcrumb, title (h1), description, actions slot. Every admin page uses it. |
| Toast | `ui/toast.tsx` | |
| Empty / Error / Loading | `ui/empty-state.tsx`, `ui/error-state.tsx`, `ui/skeleton.tsx` | All lists use these three. |
| Stat | `domain/stat-card.tsx`; **new** `domain/kpi-strip.tsx` | The KPI strip is one bordered row of compact figures, which avoids "too many cards". |
| Coach visual | `brand/coach-illustration.tsx` | SVG, no 3D library. Landing and auth only. |
| Motion | `motion/motion.tsx` | `FadeIn`, `StepTransition`, `SwapFade`. All return instantly under reduced motion. |

### Interaction states (all interactive components)

| State | Rule |
|---|---|
| Default | Visible border or fill. |
| Hover | Background shift one step (`hover:bg-muted`), with no layout change. |
| Focus | `focus-visible:ring-2 ring-ring ring-offset-2`. Never removed. |
| Active | Active navigation: `bg-primary/10 text-primary` plus `aria-current="page"`. |
| Disabled | `disabled:opacity-50 pointer-events-none`. A reason is shown where it is not obvious. |
| Loading | Button spinner + `aria-busy`; lists use skeletons; pages use `PageFallback`. |
| Error | Field: rose border + message linked by `aria-describedby`. Request: `ErrorState` with retry. |
| Success | Toast, or an inline `FormAlert tone="success"`. Never shown before the API confirms. |

## 5. Navigation architecture

- **Admin/Staff:**
  - Sidebar groups: Tổng quan · Vận hành · Tài nguyên · Tài chính & an toàn · Quản trị (ADMIN only).
  - Collapsible; the state is persisted in `localStorage` (a UI preference, not sensitive).
  - On mobile the sidebar is a drawer.
  - The header has a user menu: profile, customer site, theme, sign out.
- **Customer:** top navigation plus a profile menu. No admin sidebar.
- **Driver:** a full-width mobile-first shell. Header shows name and the label "Tài xế". The bottom nav is only rendered when there is more than one destination.

Menu visibility mirrors the route guards. The backend remains the authority.

## 6. Motion

- Library: `motion` (already installed, lazy chunk). No new animation library.
- Durations: 150–250 ms, ease-out. No looping decoration.
- Used for page fade-in (`FadeIn`), step and tab transitions, and sheets/dialogs (CSS).
- `prefers-reduced-motion`: CSS durations collapse to 0.01 ms (`index.css`), and Motion components use `useReducedMotion` → duration 0.

## 7. Charts

- Recharts is already installed and only loaded in lazy page chunks.
- Bars use one hue (`brand.blue`). The grid is recessive. There is a single axis and no dual axis.
- Tooltips are on hover. A visually hidden table summary is provided for screen readers.

## 8. Content rules

- Show only data the API returned. Show "—" when a figure failed to load.
- No invented marketing claims, contact details, prices, ETAs or statuses.
- Contact details come from `VITE_SUPPORT_PHONE` / `VITE_SUPPORT_ZALO_URL`. When they are not configured, nothing is shown.
