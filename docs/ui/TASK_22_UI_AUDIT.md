# TASK 22 – UI/UX audit (Phase 1)

Scope: authentication, customer account and driver membership screens, plus
the two ADMIN screens that decide on them. Audit done on branch
`feature/frontend-integration` at commit `0ed9377`, before any TASK 22 change.

## 1. Stack found

| Item | State |
|---|---|
| Framework | React 18.3, Vite 6, TypeScript 5.6, react-router 7 |
| Styling | Tailwind 3.4 + tailwindcss-animate, shadcn-style components in `src/components/ui` |
| Radix | dialog, dropdown, popover, slot, tabs, tooltip |
| Motion | `motion` 14.9 **installed but unused** |
| Font | Inter + JetBrains Mono (Google Fonts link in `index.html`) |
| Tokens | HSL CSS variables in `src/index.css` (primary 224 76% 40%), class-based dark mode, global `prefers-reduced-motion` CSS rule |
| Images | only `public/bus-icon.svg`; no photography in the repo |
| 3D | none |

## 2. Screens before the redesign

| Screen | Findings |
|---|---|
| `/login` | Plain centred card; no brand context; no show/hide password. Logic sound (role redirect, safe `redirect`, ref guard). |
| `/register` | Same card; errors only on submit; no password visibility toggle or strength hint. Logic sound (409 mapped to fields, 429 message, auto-login). |
| `/profile` | One long page (info form + password form + membership link); no sections; no identity header. |
| `/driver-application` | Single form with all fields at once; no review step before sending. |
| `/my-driver-application` | Card list per application; no timeline or next-step guidance. |
| `/admin/driver-applications` | Card per application with inline buttons; no counts; no detail view; prev/next buttons instead of the shared `Pagination`. |
| `/admin/users` | Table with search/filters and role-change confirmation (TASK 21). Table scrolls sideways on phones; no detail view; ADMIN badge violet. |

## 3. Cross-cutting issues

1. `index.html` viewport had `maximum-scale=1.0, user-scalable=no`: blocks pinch-zoom (WCAG 1.4.4).
2. Public header at 375 px: the two-line logo text wrapped into the top bar.
3. Floating Zalo / call buttons covered form controls on phones on the account pages.
4. No shared field component: every page wired label/error/ARIA by hand.
5. Motion library present but unused; the app relied on CSS only.

## 4. Backend facts that limit the UI (not changed)

- Login is by **email** only. No refresh token, no "remember me", no password reset (T21-O3) → no such controls are shown.
- No terms / privacy content exists → no terms checkbox.
- Registration always creates CUSTOMER; there is no role input anywhere for customers.
- Driver application fields are exactly: licence number (≤50), class (≤10, free text), expiry (> today), experience 0–60, note (≤2000). Name/phone come from the account. No uploads.
- Admin list: `GET /admin/driver-applications?status&search&skip&limit` → `{items,total}`; counts per status are read from `total` with `limit=1`.

## 5. Decisions

- Keep the global `--primary` token (no system-wide redesign this turn); add `brand.*` colours for the redesigned screens.
- Hero visual: an original SVG coach (no stock photo licensing, no network). Real licensed photography is an owner-supplied item.
- No 3D runtime: nothing on these screens would gain business value from it.
- Motion only inside the lazily loaded account pages (`LazyMotion`).
