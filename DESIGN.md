---
version: alpha
name: AI Smart Bus
description: "Design system of the AI Smart Bus booking and fleet operations platform. Transportation Blue primary on neutral slate surfaces, Inter for UI text and JetBrains Mono for plates, codes, money and times, semantic status colours for fleet, booking, driver and finance states, and a violet frame reserved for AI suggestions that always need human approval. Converted from docs/DESIGN_SYSTEM.md (authoritative), docs/UI_GUIDELINES.md and docs/COMPONENT_LIBRARY.md; token values match frontend/src/index.css and frontend/tailwind.config.ts."

colors:
  primary: "#1E40AF"
  on-primary: "#FFFFFF"
  background: "#FFFFFF"
  foreground: "#0F172A"
  card: "#FFFFFF"
  card-foreground: "#0F172A"
  popover: "#FFFFFF"
  popover-foreground: "#0F172A"
  secondary: "#F1F5F9"
  secondary-foreground: "#1E293B"
  muted: "#F8FAFC"
  muted-foreground: "#64748B"
  accent: "#EFF6FF"
  accent-foreground: "#1D4ED8"
  border: "#E2E8F0"
  input: "#E2E8F0"
  ring: "#1E40AF"
  dark:
    primary: "#3B82F6"
    on-primary: "#FFFFFF"
    background: "#0B0F17"
    foreground: "#F8FAFC"
    card: "#111827"
    card-foreground: "#F8FAFC"
    secondary: "#1E293B"
    secondary-foreground: "#F8FAFC"
    muted: "#1E293B"
    muted-foreground: "#94A3B8"
    accent: "#1E293B"
    accent-foreground: "#60A5FA"
    border: "#283548"
    input: "#283548"
    ring: "#3B82F6"
  success:
    icon: "#059669"
    background: "#ECFDF5"
    border: "#A7F3D0"
    text: "#065F46"
  warning:
    icon: "#D97706"
    background: "#FFFBEB"
    border: "#FDE68A"
    text: "#92400E"
  danger:
    icon: "#E11D48"
    background: "#FFF1F2"
    border: "#FECDD3"
    text: "#9F1239"
  info:
    icon: "#2563EB"
    background: "#EFF6FF"
    border: "#BFDBFE"
    text: "#1E40AF"
  ai:
    icon: "#7C3AED"
    background: "#F5F3FF"
    border: "#DDD6FE"
    text: "#5B21B6"
  inactive:
    icon: "#64748B"
    background: "#F1F5F9"
    border: "#E2E8F0"
    text: "#334155"

typography:
  text-xs:
    fontFamily: Inter
    fontSize: 12px
    lineHeight: 16px
    fontWeight: 400
  text-sm:
    fontFamily: Inter
    fontSize: 14px
    lineHeight: 20px
    fontWeight: 400
  text-base:
    fontFamily: Inter
    fontSize: 16px
    lineHeight: 24px
    fontWeight: 400
  text-lg:
    fontFamily: Inter
    fontSize: 18px
    lineHeight: 28px
    fontWeight: 600
  text-xl:
    fontFamily: Inter
    fontSize: 20px
    lineHeight: 28px
    fontWeight: 600
  text-2xl:
    fontFamily: Inter
    fontSize: 24px
    lineHeight: 32px
    fontWeight: 700
  text-3xl:
    fontFamily: Inter
    fontSize: 30px
    lineHeight: 36px
    fontWeight: 700
  text-4xl:
    fontFamily: Inter
    fontSize: 36px
    lineHeight: 40px
    fontWeight: 800
  mono-sm:
    fontFamily: JetBrains Mono
    fontSize: 14px
    lineHeight: 20px
    fontWeight: 500
    fontFeature: "'tnum' 1"

rounded:
  sm: 4px
  md: 6px
  lg: 8px
  xl: 12px
  2xl: 16px
  full: 9999px

spacing:
  "1": 4px
  "2": 8px
  "3": 12px
  "4": 16px
  "5": 20px
  "6": 24px
  "8": 32px
  "12": 48px

motion:
  input-focus:
    duration: 150ms
    timingFunction: ease-in-out
  accordion:
    duration: 200ms
    timingFunction: ease-out

components:
  button-primary:
    backgroundColor: "{colors.primary}"
    textColor: "{colors.on-primary}"
    rounded: "{rounded.md}"
    height: 36px
    padding: 16px
  button-destructive:
    backgroundColor: "{colors.danger.icon}"
    textColor: "#FFFFFF"
    rounded: "{rounded.md}"
    height: 36px
  button-outline:
    backgroundColor: "{colors.background}"
    textColor: "{colors.foreground}"
    rounded: "{rounded.md}"
    height: 36px
  input:
    backgroundColor: "{colors.background}"
    textColor: "{colors.foreground}"
    rounded: "{rounded.md}"
    height: 36px
  card:
    backgroundColor: "{colors.card}"
    textColor: "{colors.card-foreground}"
    rounded: "{rounded.lg}"
    padding: 16px
  badge-success:
    backgroundColor: "{colors.success.background}"
    textColor: "{colors.success.text}"
    rounded: "{rounded.full}"
  badge-warning:
    backgroundColor: "{colors.warning.background}"
    textColor: "{colors.warning.text}"
    rounded: "{rounded.full}"
  badge-danger:
    backgroundColor: "{colors.danger.background}"
    textColor: "{colors.danger.text}"
    rounded: "{rounded.full}"
  badge-ai:
    backgroundColor: "{colors.ai.background}"
    textColor: "{colors.ai.text}"
    rounded: "{rounded.full}"
  dialog:
    backgroundColor: "{colors.background}"
    textColor: "{colors.foreground}"
    rounded: "{rounded.xl}"
---

> **Source of truth.** `docs/DESIGN_SYSTEM.md` is the authoritative AI Smart Bus design
> system. This file restates it in the DESIGN.md format so design agents read the
> correct system. If the two ever disagree, `docs/DESIGN_SYSTEM.md` wins and this file
> must be updated. The previous root `DESIGN.md` was a third-party brand analysis
> (Linear) and is archived at `docs/design-references/DESIGN.linear-reference.backup.md`
> for reference only; it is not this product's identity.

## Overview

AI Smart Bus is a mission-critical transportation operating system for bus owners,
dispatchers, drivers and travelling customers. The interface balances dense, real-time
operational data with clarity:

1. **High visual hierarchy and fast scanning.** Dispatch boards, calendars and tables
   highlight urgent conflicts, vehicle statuses and pending requests first.
2. **Predictable, guarded AI.** AI is an advisor, never an authority. Every AI schedule,
   price or intake draft is shown as a suggestion that a human must approve.
3. **Three portals, three densities.**
   - Admin/Staff operations: high density, keyboard navigable, desktop first (1280px+).
   - Customer booking: welcoming, mobile optimised, large legible text, prominent
     hotline and Zalo contact.
   - Driver PWA: mobile first, touch targets at least 48px, one clear next action.
4. **Resilient data states.** Every view handles loading, empty, error and validation
   states explicitly. A failed request is never shown as "no data".

## Colors

- **Primary – Transportation Blue (#1E40AF; dark #3B82F6):** primary actions, active
  navigation, focus ring.
- **Neutral slate surfaces:** background, card, muted (#F8FAFC) and border (#E2E8F0).
  Muted-foreground (#64748B) is for secondary text, helper text and placeholders.
- **Semantic states** (light background / border / text / icon):
  - Success (Emerald): Available, Completed, Paid, Valid.
  - Warning (Amber): Maintenance due, Expiry near, Unpaid reminder.
  - Danger / Conflict (Rose): Schedule overlap, Unqualified driver, Cancelled, Overdue.
  - Info / Scheduled (Blue, Sky): Quoted, Reserved, Upcoming trip.
  - AI draft (Violet): AI suggested, Unapproved draft.
  - Inactive (Slate): Inactive vehicle, Off duty.
- **Domain status matrix:** follow `docs/DESIGN_SYSTEM.md` §2.3 for the badge colour
  and icon of each vehicle, booking, driver and finance status.
- **Text on colour:** use the 700/800 shade for text and the 600 shade only for icons
  and dots. On white, emerald-600 (3.77:1) and amber-600 (3.19:1) fail WCAG AA for
  normal text; emerald-700 (5.48:1) and amber-700 (5.02:1) pass.
- Status is never conveyed by colour alone: every badge carries a label or icon.

## Typography

- **Primary:** Inter, then -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto,
  sans-serif.
- **Monospace / numerical:** JetBrains Mono, then ui-monospace, SFMono-Regular, Menlo,
  monospace. Use it for licence plates, order codes, currency and timestamps.
- **Scale:** xs 12/16, sm 14/20 (default body, table cells, inputs, buttons),
  base 16/24, lg 18/28 (card titles), xl 20/28 (modal titles, KPI values),
  2xl 24/32 (view headings), 3xl 30/36 (dashboard KPI numbers),
  4xl 36/40 (public hero only).
- **Numbers:** currency, times and counts use tabular numerals (`.font-tabular`,
  `font-feature-settings: 'tnum' 1`). VND format is `7.500.000 ₫`.

## Layout

- **Spacing:** 8pt baseline with 4pt micro steps: 4, 8, 12, 16, 20, 24, 32, 48px.
  Card padding is 16px, page section gap 24px, dashboard grid gap 32px.
- **Admin shell:** sticky 64px header (`backdrop-blur-md bg-background/80`), sidebar
  256px expanded or 72px collapsed (icon only, with tooltips), and a main viewport with
  title, filters and primary action above the content.
- **Breakpoints:**

  | Breakpoint | Behaviour |
  |---|---|
  | sm 640 | Forms stack |
  | md 768 | Sidebar becomes a hamburger slide-out; tables scroll horizontally or become card lists |
  | lg 1024 | Compact sidebar |
  | xl 1280 | Full sidebar, multi-column forms |
  | 2xl 1536 | Container capped at 1440px |

- **Public container:** `max-w-7xl mx-auto px-4 sm:px-6 lg:px-8`.

## Elevation & Depth

| Level | Usage |
|---|---|
| none | Flat containers, bordered table rows |
| xs | Buttons, light input focus |
| sm | Surface cards, stat widgets |
| md | Dropdowns, popovers, calendar flyouts |
| lg | Modals, side drawers, command search |
| xl | AI assistant drawer, floating dock |

## Shapes

| Radius | Usage |
|---|---|
| sm 4px | Table cells, nested badges and tags |
| md 6px | Inputs, buttons, dropdown menus |
| lg 8px | Cards, table containers, popovers, tabs |
| xl 12px | Modals, drawers, floating AI widgets |
| 2xl 16px | Customer landing cards |
| full | Avatars, pill badges |

## Motion & Micro-interactions

- **Input focus:** 2px `--ring` highlight with a 150ms ease-in-out transition.
- **Accordion / collapse:** 200ms ease-out.
- **Reduced motion:** honour `@media (prefers-reduced-motion: reduce)`. Disable heavy
  animations such as route rendering and modal entrances. Loading spinners stay, because
  they communicate status.
- Animate only the properties that change (colour, opacity, transform). Never animate
  layout properties for decoration.

## Voice & Content Strategy

- **Language:** the UI is in Vietnamese.
- **AI content:** labelled as a suggestion ("Đề xuất của AI") and always paired with a
  human action ("Phê duyệt").
- **Never show success the system did not achieve.** Features without a backend API
  show an explicit unavailable state instead of simulated results.

## Components

- **Button** (`components/ui/button.tsx`): variants default, destructive (rose-600),
  outline, secondary, ghost, link, ai (violet to indigo gradient, AI actions only).
  Sizes are 36px default, 32px sm, 44px lg and 36px icon. Icon-only buttons require an
  accessible name.
- **Badge** (`components/ui/badge.tsx`, `vehicle-status-badge`, `booking-status-badge`):
  pill badges with a semantic background, border and text.
- **Form fields:** visible label, error text under the field with an `AlertCircle`
  icon, rose border on error, 50% opacity when disabled.
- **Data table** (`components/ui/table.tsx`): the primary working surface. Standard rows
  use `py-3.5` (about 56px) and compact rows `py-2`. Header cells use `scope="col"`.
  The header may be sticky (`sticky top-0 z-10 bg-muted/90`). Show the total count
  ("Hiển thị 1-10 của 48 …").
- **Feedback states:** `Skeleton` for loading, `EmptyState` for empty results with a
  next action, `ErrorState` (`role="alert"`) with a retry action, and `Toast`
  (`aria-live`) for the result of user actions.
- **Tooltip** (`components/ui/tooltip.tsx`): labels for icon-only controls, such as the
  collapsed sidebar and header actions.
- **Domain components:** StatCard, ConflictAlertBanner (`role="alert"`),
  AIDraftPreviewCard (violet frame plus "AI Suggestion" badge, `role="region"`), and
  PriceBreakdownCard (`role="group"`). See `docs/COMPONENT_LIBRARY.md`.

## Do's and Don'ts

**Do**

- Use semantic tokens and the status matrix for every state.
- Give every interactive element a visible focus ring
  (`ring-2 ring-ring ring-offset-2`).
- Announce dynamic alerts, conflicts and AI completions with `aria-live="polite"` or
  `role="alert"`.
- Keep text at 4.5:1 contrast (3:1 for large bold text) and icons at 3:1.
- Distinguish quoted price, confirmed price and money actually collected.

**Don't**

- Don't let AI confirm, cancel, change confirmed schedules or record payments. The UI
  only renders drafts until a human approves.
- Don't show mock data, simulated success, `alert()` placeholders or decorative
  controls that do nothing.
- Don't treat a failed request as an empty list.
- Don't adopt another brand's visual identity.
