# TASK 19 – System Gap Analysis (Phase 0, read-only)

**Date:** 2026-12-17
**Baseline:** `ffd94b0` on `feature/frontend-integration`. Local and `origin` are in sync (ahead/behind 0/0).
**Method:** source inspection of the current code, not of older reports. Sources: AGENTS.md, the TASK 17 and TASK 18 reports, `docs/BUSINESS_DECISION_MATRIX.md`, `npm audit`, and the OSV database for the pinned Python packages.

Status labels used below:

| Label | Meaning |
| --- | --- |
| **VERIFIED** | Implemented end to end (UI → API → DB) and covered by tests or E2E evidence |
| **PARTIAL** | Works, but part of the expected capability is missing |
| **UI PROTOTYPE** | Screen exists with static data, no API |
| **BACKEND ONLY** | API exists, no screen uses it |
| **NOT IMPLEMENTED** | Neither API nor screen |
| **BLOCKED – DECISION** | Cannot be built without a business decision |
| **BLOCKED – EXTERNAL** | Needs credentials, a paid API or an external service |

## 1. Git and repository

| Item | Finding |
| --- | --- |
| Branch / HEAD | `feature/frontend-integration` @ `ffd94b0`, equal to `origin` |
| Local changes | None tracked. Untracked: `.agent/`, `.agents/` (third-party tooling, excluded on purpose), and 20 TASK 16 audit screenshots |
| Ignored | `backend/.env`, `.venv/`, `node_modules/`, `frontend/dist/`; `.claude/settings.local.json` excluded through `.git/info/exclude` |
| CI/CD | **NOT IMPLEMENTED**: there is no `.github/` directory |
| Migrations | 7 Alembic revisions, head `a7c4d2f6b8e1`, 14 tables |

## 2. Feature status by domain

| Domain | Status | Evidence / gap |
| --- | --- | --- |
| Authentication | **PARTIAL** | `POST /auth/login`, `GET /auth/me`, bcrypt hashing, HS256 JWT valid for 30 minutes, role re-read from the DB on every request. Token is kept in `sessionStorage`. **Missing:** refresh tokens (`REFRESH_TOKEN_EXPIRE_DAYS` is configured but not used), server-side logout or revocation, login rate limiting |
| RBAC | **VERIFIED** with one gap | Each endpoint enforces its role set; the TASK 17/18 matrix passes. **Gap (approved fix):** a Driver profile can be linked to a non-DRIVER user (BUG-02) |
| User management | **UI PROTOTYPE** | No users router. `UsersPage.tsx` has hardcoded data and is not routed. D-14 is APPROVED: ADMIN creates staff and driver accounts and assigns roles |
| Vehicles | **VERIFIED** | CRUD, status, maintenance, 409 on a duplicate plate |
| Drivers | **VERIFIED** with the gap above | ADMIN creates, ADMIN/STAFF read and update |
| Customers | **VERIFIED** | CRUD for ADMIN/STAFF. Duplicate phone numbers are allowed (no rule exists) |
| Bookings | **PARTIAL** | CRUD, status PATCH, search, Decimal prices. **Missing:** booking code (D-05 PROPOSED), cancellation flow and status transitions (D-10/D-11 OPEN), status history (needs D-16 audit log), guest lookup (D-04 OPEN) |
| Trips | **VERIFIED** | CRUD, stops, conflict guard (409), allowed status set. Transitions are not enforced (D-10 OPEN) |
| Schedules | **VERIFIED** | CRUD with the conflict guard |
| Routes | **UI PROTOTYPE** | `RoutesPage.tsx` uses static `mockRoutes`; no table or API. A route entity and its link to trips need a data-model decision (D-07 / F09) |
| Pricing | **PARTIAL / BLOCKED – DECISION** | Price-rule CRUD works, but `rule_payload` is opaque. No calculation engine because the formula is not approved (D-06) |
| Payments and refunds | **VERIFIED** with one gap | Refund workflow with caps and row locks; refund-derived statuses cannot be set by hand (TASK 18). **Gap (approved fix):** a REFUNDED / PARTIALLY_REFUNDED payment can still be PATCHed back to an operator status such as SETTLED. No payment gateway (BLOCKED – EXTERNAL) |
| Incidents | **VERIFIED** | DRIVER, STAFF and ADMIN report; ADMIN/STAFF manage. DRIVER cannot list incidents |
| Maintenance | **VERIFIED** | CRUD under a vehicle. Not linked to schedule blocking (D-08 OPEN) |
| Driver portal | **PARTIAL** | `/driver/trips` lists the driver's own trips. **Missing:** trip status updates by the driver (D-10 OPEN), incident reporting from the driver UI, vehicle details |
| Reports / analytics | **UI PROTOTYPE** | `ReportsPage.tsx` is hardcoded and not routed. The Dashboard shows real counts only. There is no aggregation API |
| Notifications | **NOT IMPLEMENTED** | No model, no channel. SMS/e-mail providers: BLOCKED – EXTERNAL |
| Audit log | **NOT IMPLEMENTED** | D-16 is APPROVED in principle; retention and access are OPEN |
| Health and monitoring | **PARTIAL** | `/health` and `/api/v1/health` check the DB. No structured logging, request metrics or error monitoring |
| Backup / restore | **NOT IMPLEMENTED** | No documented procedure |

## 3. AI

| Capability | Status | Evidence / gap |
| --- | --- | --- |
| Gemini integration | **VERIFIED (code)**, real call **BLOCKED – EXTERNAL** (paid API, not authorized) | `services/ai/llm.py`: server-side key, timeout, one retry, JSON response schema, 503 when no key is set (never fake output) |
| AI schedule assistant | **VERIFIED (code + tests with a fake LLM)** | `parse-booking` handles Vietnamese input, extraction, clarification questions and customer matching. `availability` (DB, no LLM) checks capacity, status, licence and overlap. `confirm` writes only after human confirmation, re-validating under locks. A preview UI exists in `AIAssistantPage` |
| Fleet optimisation | **PARTIAL** | Candidate ranking by the availability rule. Rest rules and maintenance blocking are D-08 OPEN |
| AI business analyst | **NOT IMPLEMENTED** | Needs a reporting layer first |
| AI customer assistant | **NOT IMPLEMENTED** | Depends on an approved FAQ / service content and on D-04 (guest lookup) |
| Token / cost monitoring | **NOT IMPLEMENTED** | No usage logging |
| AI rate limiting | **NOT IMPLEMENTED** | |

## 4. Security

| Item | Finding |
| --- | --- |
| npm audit | 5 findings: **vite 5.4.21** (critical GHSA-p4f5-76q4-ffq7 RCE on a network-exposed dev server, plus 9 others; fixed in **6.4.6**), esbuild 0.21.5 (moderate, fixed by vite 6), **react-router 6.30.6** (high ReDoS GHSA-x8j4-g9rr-8j87 plus 3 moderate; **no 6.x fix**, fixed in **7.18.3+**), semver (moderate, transitive) |
| Dev server exposure | `vite.config.ts` sets `server.host: true`, so the dev server listens on `0.0.0.0:3000`. Together with the vite RCE advisory this is the highest practical risk |
| Python (OSV, pinned versions) | **PyJWT 2.9.0**: 32 advisories incl. critical (fixed ≥ 2.15.0). **starlette 0.41.2**: 14 (fixed ≥ 1.3.1, needs FastAPI ≥ 0.164). **python-multipart 0.0.17**: 16 (fixed ≥ 0.0.31). python-dotenv 1.0.1: 2. pytest 8.3.3: 2 (dev only). setuptools 65.5.0 in the venv: 9 (not in requirements) |
| CORS | Allowlist from the environment; production refuses a wildcard; `allow_credentials=False` |
| Secrets | `SECRET_KEY` validated (no placeholder, ≥ 32 chars). History scan in TASK 18: no real secret ever committed |
| SQL injection | ORM / bound parameters only; advisory locks use bound text parameters. No raw string SQL with user input found |
| Error leakage | 503/502 AI errors carry configuration hints only after authentication (TASK 18 BUG-03). `/health` returns the DB exception class name (minor) |
| Rate limiting | **None**, including login |
| Logging / audit | No structured application logging and no audit trail |

## 5. Frontend

| Item | Finding |
| --- | --- |
| Routes | 3 public, 11 admin (3 rendered as `DeferredPage`), 1 driver, login, 404 |
| Mock data | Only `lib/mock-data.ts` → `mockRoutes`, used by the unrouted `RoutesPage` prototype |
| Prototypes kept on purpose | `RoutesPage`, `ReportsPage`, `UsersPage`, `ai-draft-preview-card` (do not delete without approval) |
| Bundle | Route-level lazy loading; entry 336 kB (gzip 110 kB) |
| Tests | No frontend unit/component test runner. Browser E2E scripts exist only outside the repo |

## 6. Decisions that block features (detail in `BUSINESS_DECISION_MATRIX.md`)

| ID | Blocks |
| --- | --- |
| D-05 (PROPOSED) | Booking code format |
| D-06 (OPEN) | Pricing formula and quote engine |
| D-10 (OPEN) | Booking / trip status transitions, driver status updates, cancel flow |
| D-11 (OPEN) | Cancellation, deposit and refund policy |
| D-04 (OPEN) | Guest booking lookup, customer assistant for guests |
| D-08 (part OPEN) | Rest rules, maintenance blocking |
| D-16 (retention OPEN) | Audit-log retention and access, not the logging itself |
| Customer self-registration (D-14 part OPEN) | Public sign-up |

## 7. Implementation plan derived from this analysis (TASK 19)

Ordered by priority. Each item is one commit with tests.

1. **P0** Driver profile only for DRIVER users (approved decision).
2. **P0** REFUNDED / PARTIALLY_REFUNDED payments cannot be PATCHed to another status (approved decision).
3. **P0** Frontend dependency upgrades (vite 6.4.6, react-router 7) and a dev server bound to localhost.
4. **P0** Backend dependency upgrades (PyJWT, FastAPI/starlette, python-multipart, python-dotenv, pytest), verified in an isolated venv.
5. **P0** Login rate limiting.
6. **P1** User management (ADMIN, D-14) with a real `UsersPage`.
7. **P1** Audit log for security- and money-relevant events (D-16 principle; retention stays OPEN).
8. **P1** Reports API on real data, plus a real `ReportsPage`.
9. **P1** AI business analyst grounded in the reports API (fake LLM in tests).
10. **P1** CI pipeline (GitHub Actions).

Items marked BLOCKED in section 6 are recorded, not implemented.
