# TASK 22 – Implementation report

Premium UI/UX redesign, phase 1: authentication, customer account, driver
membership and the ADMIN screens that decide on them. Frontend only: no
backend file, API contract, route or auth logic was changed.

## 1. Screens

| Route | What changed | Logic kept |
|---|---|---|
| `/register` | `AuthShell` two-column layout; `FormField` with blur-then-live validation; show/hide password; advisory strength meter; focus moves to the first error on submit | Same API call, ref guard, 409 → field error, 429 message, auto-login, redirect to `/profile` |
| `/login` | Same shell; show/hide password; "Quên mật khẩu? Vui lòng liên hệ nhà xe" hint (no reset feature exists) | Same `routeForRole`, `safeDestination`, ref guard |
| `/profile` | Identity header (initials, role read-only, status, member since); Radix tabs (vertical ≥1024 px, scrollable bar below) synced to `?tab=`: Thông tin cá nhân / Thông tin liên hệ / Bảo mật / Gia nhập nhà xe | Same `PATCH /customers/me`, `POST /auth/change-password`, `refresh()` |
| `/driver-application` | 3-step stepper: 1 account info (read-only, link to edit; phone required), 2 licence & experience, 3 review and confirm. Focus moves to each step heading | Same fields and validation; only one `POST` (ref guard); pending check; redirect to status page |
| `/my-driver-application` | Status card for the latest application (title, guidance, badge, timeline, licence, reason/note), history list, cancel confirmation | Status, dates and reason only from the API; role refresh after approval |
| `/admin/driver-applications` | Count strip (total / pending / approved / rejected, also filters); search + status filter; table ≥1280 px, list below; shared `Pagination`; side panel with all fields, timeline, reviewer; approve dialog shows current role → Tài xế and the INACTIVE driver profile; reject needs ≥5 chars | Panel and list update from the API response; the frontend never sets a role |
| `/admin/users` | Detail side panel (role, status, phone, linked profiles, dates); card list below 768 px; role-change confirmation shows current → new role badges, an "Ảnh hưởng" warning list and the reason; lock/unlock guarded against double clicks | Same `PUT /users/{id}` with `role_change_reason`; self role change and self lock stay blocked |
| Public header (all public pages) | Logo text hidden below `sm`, tagline from `xl`; floating Zalo/call buttons hidden on phones on account pages | Same links |
| `index.html` | Pinch-zoom allowed again | — |

## 2. Files

Changed:
`frontend/index.html`, `frontend/tailwind.config.ts`, `frontend/vite.config.ts`,
`frontend/src/components/layout/PublicLayout.tsx`,
`frontend/src/pages/auth/LoginPage.tsx`, `frontend/src/pages/auth/RegisterPage.tsx`,
`frontend/src/pages/public/ProfilePage.tsx`, `frontend/src/pages/public/DriverApplicationPages.tsx`,
`frontend/src/pages/admin/DriverApplicationsPage.tsx`, `frontend/src/pages/admin/UsersPage.tsx`,
`frontend/src/services/driver-applications.ts` (maps the existing `updated_at` field).

New:
`frontend/src/components/auth/AuthShell.tsx`, `frontend/src/components/brand/coach-illustration.tsx`,
`frontend/src/components/domain/driver-application.tsx`, `frontend/src/components/motion/motion.tsx`,
`frontend/src/components/ui/form-field.tsx`, `frontend/src/components/ui/password-input.tsx`,
`frontend/src/components/ui/sheet.tsx`, `frontend/src/components/ui/stepper.tsx`,
`frontend/src/lib/use-media-query.ts`, `docs/ui/TASK_22_*.md`.

`vite.config.ts` adds `optimizeDeps.include: ['motion/react', '@radix-ui/react-tabs']`:
without it the dev server re-optimised these on first navigation and briefly
loaded two React copies ("Invalid hook call"). Dev-only; the build is unaffected.

No package was installed (`motion` and `@radix-ui/react-tabs` were already dependencies).

## 3. Not done (by rule or missing backend support)

- No "remember me", no password reset link: not supported by the backend.
- No terms/privacy checkbox: no official content exists.
- No Google/Facebook login, no role field at registration.
- No document upload on the driver application: not approved.
- No 3D, robots, mascots or AI avatars.
- Coach visual is an original SVG. Licensed photography can replace it in `AuthShell` when the owner supplies it.

## 4. Build and type check

| Check | Result |
|---|---|
| `npx tsc --noEmit -p .` | exit 0 |
| `npm run build` | exit 0, built in ~5 s |
| Main bundle `index-*.js` | 342.70 kB (111.12 kB gzip), no Motion runtime inside (checked) |
| Motion chunk (lazy) | 94.95 kB (34.29 kB gzip), loaded by the auth, profile and application pages only |
| CSS | 57.29 kB (10.46 kB gzip) |

See `TASK_22_RESPONSIVE_REPORT.md` and `TASK_22_ACCEPTANCE_REPORT.md` for the browser results.
