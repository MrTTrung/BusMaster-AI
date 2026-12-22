# TASK 20 – AI Smart Booking: Implementation Report

**Date:** 2026-12-22 · **Branch:** `feature/frontend-integration` · **Start:** `45d7b0e`
Gap analysis: [TASK_20_AI_SMART_BOOKING_GAP_ANALYSIS.md](TASK_20_AI_SMART_BOOKING_GAP_ANALYSIS.md) · Acceptance: [TASK_20_AI_SMART_BOOKING_ACCEPTANCE_REPORT.md](TASK_20_AI_SMART_BOOKING_ACCEPTANCE_REPORT.md)

## 1. Principle

AI proposes → backend validates → user confirms → backend executes. The model has no tools, no database access and no write path. Every AI output is parsed into Pydantic models, normalised, and checked against real data. Existing booking rules (initial status `PENDING`, customer scoping, no customer-set prices, trip conflict guard) are unchanged and remain the only write path.

## 2. Architecture

```
Customer /book ─┐                      ┌─ POST /ai/customer/booking-draft ─┐
Admin AI page ──┼─ React services ─────┼─ POST /ai/parse-booking ──────────┼─ assistant.py ── TrackedLLM ── Gemini (or fake in tests)
Admin analytics ┘  (ai.ts,             ├─ POST /ai/booking-analytics/ask ──┼─ analytics_assistant.py ─┘
                    booking-analytics) ├─ POST /ai/availability, /time-slots ─ availability.py (no LLM)
                                       ├─ GET  /bookings/analytics ──────────── booking_analytics.py (no LLM)
                                       └─ POST /bookings (existing) ─────────── booking service (unchanged)
guard.py: per-user rate limit (before the provider is built) · token usage tracker · untrusted-input delimiters
```

## 3. Backend changes

| File | Change |
| --- | --- |
| `app/services/ai/guard.py` (new) | `AIRequestLimiter` (per user, sliding window, 429 + `Retry-After`), `UsageTracker` (tokens/calls/failures per feature and model), `TrackedLLM` wrapper, `<user_input>` delimiting that strips look-alike tags |
| `app/services/ai/assistant.py` | Shared `_extract`: the previous draft is merged **in the backend** (model nulls never erase earlier values); off-topic messages during a conversation keep the draft. `customer_booking_draft` (no DB reads, customer fields blanked, seat count asked for). Score-aware rule fallback. Alternative slots when no vehicle or driver is free |
| `app/services/ai/availability.py` | `score_vehicle` (0–100, breakdown), maintenance records on the trip dates as warnings, preference inputs, `suggest_time_slots` using the identical overlap rule |
| `app/services/ai/analytics_assistant.py` (new) | Builds flat aggregated metrics (no ids, names, phones or addresses), asks the model, keeps only cited keys that exist, lists numbers in the answer that are absent from the data |
| `app/services/booking_analytics.py` (new) | Fixed ORM aggregations in Asia/Ho_Chi_Minh dates: totals, status, day, weekday, departure hour, requested seats, assigned vehicle types, Decimal price sums by status, pending and upcoming-without-trip lists, overlapping trip pairs, data flags |
| `app/schemas/ai.py`, `app/schemas/booking_analytics.py` | New DTOs; all additive. `AIDraftContext` uses `extra="forbid"` and length/range limits |
| `app/api/v1/endpoints/ai.py` | New endpoints, `rate_limited()` dependency (role check first) |
| `app/api/v1/endpoints/bookings.py` | `GET /bookings/analytics`, declared before `/{booking_id}` |
| `app/core/config.py`, `.env.example` | `AI_MAX_REQUESTS_PER_USER`, `AI_RATE_LIMIT_WINDOW_SECONDS`, `AI_SCORE_WEIGHT_*` |

`router.py`, `booking.py`, `main.py` and the models were **not** modified: they carry uncommitted D-16 audit-log work from another session, which TASK 20 left untouched. No migration was added.

### Vehicle scoring (proposed, configurable)

`score = Σ(weight × value) / Σ(weight) × 100`, computed only for vehicles that already pass status, seat and overlap rules.

| Criterion | Default weight | Value |
| --- | --- | --- |
| Capacity fit | 50 | required seats / vehicle seats |
| Documents & maintenance | 30 | 1 − 0.5 × number of warnings (expired registration/insurance, maintenance record on trip dates), floor 0 |
| Customer preference | 20 | share of stated preferences matched (class text in `vehicle_type`, exact seat count); 1 when none stated |

These weights are **proposals** (decision matrix T20-2), not approved policy.

## 4. Frontend changes

| File | Change |
| --- | --- |
| `components/domain/booking-chat.tsx` (new) | Chat log (`role="log"`, `aria-live`), typing indicator, suggestions, tappable clarification questions, retry, reset |
| `pages/public/BookingRequestPage.tsx` | Rebuilt as Smart Booking: chat + the same booking fields, AI badges on filled fields, full validation, confirmation dialog with acknowledgement, result view. Removed fields that were collected and discarded and the hardcoded "29/35/45 VIP" tiles. States plainly that no price, route or ETA is computed |
| `pages/public/MyBookingsPage.tsx` (new) | List (paginated) and detail of the customer's own bookings |
| `pages/admin/BookingAnalyticsPage.tsx` (new) | Filters, KPIs, recharts bars (single hue, tooltip, table view), lists, flags, AI Q&A with cited metrics and unverified-number warning, AI usage (ADMIN) |
| `pages/admin/AIAssistantPage.tsx` | Follow-up messages, score and breakdown, alternative slots ("Dùng khung này" only edits the form) |
| `services/ai.ts`, `services/booking-analytics.ts` | Wire types and calls; 403/429 messages no longer assume staff-only or Gemini-only |
| `routes`, `PublicLayout`, `AdminLayout`, `LoginPage` | New routes, customer nav and sign-out, sidebar entry, customer post-login return to `/book` or `/my-bookings` |

## 5. Security and resilience

| Concern | Handling |
| --- | --- |
| Key exposure | Key only in backend env; header transport (unchanged) |
| Auth before config | Role check precedes rate limit and provider construction (tested for the customer and analytics endpoints) |
| Cost | Per-user limit; refused requests never reach the provider; token usage visible to ADMIN |
| Prompt injection | User text delimited and declared untrusted in every system prompt; tag look-alikes stripped; schema-bound JSON output; ids and metric keys whitelisted |
| Data isolation | Customer endpoint returns no fleet, driver or customer data; analytics send no identifiers to the model; booking briefs carry no customer identity |
| Degradation | Missing key → 503, timeout → 504, provider errors → 502/429; the manual form, analytics and availability all work without AI |
| Arbitrary SQL | None; analytics are fixed ORM queries; the only literal is a code constant time-zone name |

## 6. Tests

- New: `backend/tests/api/test_ai_smart_booking.py`, 15 tests (fake LLM): follow-up merge, short-text rule, delimiter escape, customer isolation and RBAC, auth-before-config, customer end-to-end with cross-customer 403, rate limit (429, per user, no model call), usage tracking and ADMIN-only access, scoring and maintenance warning, alternative slots (offsets and duration), analytics aggregation (counts, Decimal sums, conflicts, flags), analytics RBAC and validation, grounded answer (cited-key filter, unverified number, no identifiers in prompt), analytics degradation.
- Full suite: **360 passed** on the working tree; **345 passed** on HEAD with only TASK 20 files (isolated worktree, excludes the other session's uncommitted audit tests).
- Frontend: `tsc --noEmit` and `vite build` pass. No unit-test runner exists (installing one needs approval).
- Browser E2E (headless Chrome via DevTools protocol, `ai_smart_bus_test`, fake LLM, temporary accounts removed afterwards): **24/24 checks** (see acceptance report).

## 7. Known limitations

- Rate-limit and usage state are in process memory (reset on restart; not shared between workers).
- Gemini has **not** been called for real (no authorisation); prompts are verified only against a fake.
- No backend duplicate guard on customer `POST /bookings` (T20-7); the UI prevents double submission.
- Pricing, route/ETA, booking code, status workflow, forecast, notifications, guest lookup and public vehicle catalogue remain blocked (gap analysis §2).
- Pre-existing: `Button asChild` wraps children in a Fragment, so `Slot` cannot pass its classes to the child. The new pages use `buttonVariants` on `Link` instead; the shared component was not changed.
- Pre-existing: on the public site, the floating "Chat Zalo / Gọi" buttons cover part of the page on small screens.
- The first TASK 20 commit (`0678537`) has a UTF-8 BOM at the start of its subject line (written by PowerShell 5.1). It is cosmetic and was not amended, because amending is forbidden.
