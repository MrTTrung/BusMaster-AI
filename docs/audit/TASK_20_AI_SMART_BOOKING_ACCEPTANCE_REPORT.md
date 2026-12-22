# TASK 20 – AI Smart Booking: Acceptance Report

**Date:** 2026-12-22 · **Branch:** `feature/frontend-integration`
**Release status: READY FOR CONTROLLED DEMO**, with pricing, route/ETA and booking code **BLOCKED – BUSINESS DECISIONS** and live Gemini **BLOCKED – EXTERNAL** (no authorised call).

## 1. Evidence

| Check | Result |
| --- | --- |
| Backend `pytest` (working tree, `ai_smart_bus_test`) | **360 passed**, 0 failed (baseline before TASK 20: 345) |
| Backend `pytest` on HEAD + TASK 20 files only (isolated worktree) | **345 passed** |
| Frontend `tsc --noEmit` + `vite build` | Pass. Entry chunk 339 kB (was 336 kB); recharts only in the lazy analytics chunk |
| Headless-Chrome E2E (test DB, fake LLM, accounts removed afterwards) | **24/24 checks** |
| Paid AI calls | **None** (all AI paths ran against fakes) |

E2E checks: customer login returns to `/book`; AI fills pickup, destination, passengers, seats and resolves "ngày mai"; asks for the missing time; no fleet data on the customer page; follow-up "7h sáng" fills the time and keeps earlier fields; seats < passengers blocked; confirm disabled before acknowledgement; result shows PENDING; a double click creates exactly one booking; booking detail; My bookings lists exactly the customer's bookings; customer blocked from admin analytics (UI) and gets 403 (API); no horizontal overflow at 390 px; analytics charts render; AI analytics answer cites backend metrics; ADMIN sees AI usage; admin vehicle options show the score and breakdown; admin follow-up "đổi sang 9h30" changes only the time.

## 2. Evaluation

| # | Area | Verdict | Notes |
| --- | --- | --- | --- |
| 1 | Customer Booking | **Accepted (demo)** | Chat + editable form + confirmation + result + My bookings. Manual path works without AI |
| 2 | Admin Booking | **Accepted (demo)** | Existing management page unchanged; analytics page and AI assistant upgraded. Status workflow still free-form (D-10) |
| 3 | Conversational Booking | **Accepted (mock-verified)** | Multi-turn with backend-side merge; Vietnamese prompts; live model quality unverified |
| 4 | Vehicle Recommendation | **Accepted (mock-verified)** | Real candidates, transparent score; weights PROPOSED (T20-2) |
| 5 | Route & Schedule Assistant | **Partial** | Schedule: alternative slots with real availability. Route/distance/ETA **BLOCKED** (D-07, paid API) |
| 6 | Smart Form | **Accepted** | Autofill, AI badges, validation, never locked |
| 7 | Price Assistant | **BLOCKED – DECISION** | D-06: no formula; the UI says so and invents nothing |
| 8 | Booking Analytics | **Accepted** | Real aggregates, grounded AI answers; "revenue" and forecast BLOCKED (T20-5, T20-6) |
| 9 | AI Security | **Accepted** | Auth-before-config, rate limit, delimited input, whitelisted ids/keys, no identifiers sent for analytics, key server-side |
| 10 | RBAC | **Accepted** | Tested: anonymous 401; customer/driver 403 on staff AI and analytics; staff/driver 403 on the customer endpoint; usage ADMIN-only |
| 11 | Data integrity | **Accepted** | AI never writes; booking created only by an explicit `POST /bookings` with full re-validation. Customer backend duplicate guard missing (T20-7) |
| 12 | Performance | **Acceptable for demo** | Slot search runs ≤ 8 availability checks; analytics are aggregate SQL. No load test performed |
| 13 | Responsive UI | **Accepted** | 390 px checked for `/book`; desktop screenshots reviewed |
| 14 | Automated testing | **Accepted (backend)** | Frontend has no unit-test runner (needs approval to install) |
| 15 | GitHub synchronisation | See §4 | |

## 3. Not ready for release because

1. No authorised real Gemini call: extraction quality, latency and token cost are unmeasured.
2. Pricing, route/ETA and booking code are blocked by open decisions (D-06, D-07, D-05).
3. Rate limit and usage are in process memory (single worker only).
4. No backend duplicate guard on customer `POST /bookings`.

## 4. Commits

| Commit | Content |
| --- | --- |
| `0678537` | docs(audit): gap analysis |
| `7587ec9` | feat(analytics): booking analytics API |
| `4071368` | feat(ai): conversational booking, scoring, slots, AI analytics, rate limit, usage |
| `99ca68e` | feat(ui): customer smart booking and admin analytics |
| (this commit) | docs: implementation and acceptance reports, API contract, decision matrix, env example |

Pushed to `origin/feature/frontend-integration`. Local and remote HEAD were compared after the push.
