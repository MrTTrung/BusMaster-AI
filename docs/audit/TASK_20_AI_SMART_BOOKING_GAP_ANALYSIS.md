# TASK 20 – AI Smart Booking: Gap Analysis (Phase 0, read-only)

**Date:** 2026-12-22
**Branch / HEAD:** `feature/frontend-integration` @ `45d7b0e`, equal to `origin/feature/frontend-integration` (0 ahead / 0 behind). The task brief quoted `ffd94b0`; the branch has moved on by 7 commits since then (TASK 19 work).
**Working tree:** contains uncommitted work that is **not part of TASK 20**: the D-16 audit log (`app/services/audit.py`, `models/audit_log.py`, migration `b9e3f1a7c5d2`, and edits to `booking.py`, `router.py`, `main.py`, `models/__init__.py`, `conftest.py` and others). TASK 20 does not edit, stage or commit those files.
**Baseline tests:** backend `pytest` 345 passed (working tree, `ai_smart_bus_test`); frontend `tsc --noEmit && vite build` OK.
**Sources read:** AGENTS.md, TASK 17/18/19 reports, `BUSINESS_DECISION_MATRIX.md`, and the source files named below.

Labels: **VERIFIED** (UI → API → DB, with tests) · **PARTIAL** · **UI ONLY** · **BACKEND ONLY** · **NOT IMPLEMENTED** · **BLOCKED – DECISION** · **BLOCKED – EXTERNAL**.

## 1. What already exists

| Area | Where | Status |
| --- | --- | --- |
| Booking CRUD, search, status PATCH, Decimal prices | `endpoints/bookings.py`, `services/booking.py` | VERIFIED. CUSTOMER may create and view **own** bookings only (customer profile linked to the user). Prices cannot be set by customers |
| Booking status | `models/booking.py` | Free-form string. Only `PENDING` (initial) is approved. D-10 OPEN |
| AI extraction (Vietnamese → structured draft) | `services/ai/assistant.py` `parse_booking_request` | VERIFIED for ADMIN/STAFF, fake LLM in tests. Resolves "ngày mai" etc. from the current Asia/Ho_Chi_Minh time; validates and normalises dates, clock, counts; lists missing fields and clarification questions; never writes |
| Vehicle/driver availability | `services/ai/availability.py` | VERIFIED. Real DB data: vehicle active + `AVAILABLE` + enough seats + no overlapping trip/schedule; driver `ACTIVE` + valid licence + no overlap. Expired registration/insurance is a warning |
| AI recommendation | `assistant._ai_recommendation` | VERIFIED. The model may only choose among backend-validated ids; anything else falls back to a rule (smallest adequate vehicle) |
| Human-confirmed write | `services/ai/confirm.py`, `POST /ai/confirm` | VERIFIED. Re-validates under advisory locks; Booking (PENDING) + Trip in one transaction; duplicate guard (409) |
| Conflict guard on all trip writes | `services/trip_guard.py` | VERIFIED |
| Gemini adapter | `services/ai/llm.py` | VERIFIED (code). Key server-side in a header, timeout, one retry on 500/503, JSON schema output, safe error mapping, 503 when the key is missing. Real call BLOCKED – EXTERNAL (not authorised) |
| Admin AI page | `pages/admin/AIAssistantPage.tsx` | VERIFIED. Single request → editable form → recheck → confirm dialog → result |
| Customer booking page | `pages/public/BookingRequestPage.tsx` | PARTIAL. Sends a real `POST /bookings`, but: name / phone / e-mail / "số điểm đón phát sinh" are collected and **discarded**; the 29/35/45 "Đời mới VIP" tiles are hardcoded; the result shows the raw UUID |
| Customer "my bookings" | – | NOT IMPLEMENTED in the UI (API `GET /bookings` is already customer-scoped) |
| Guest lookup page | `pages/public/BookingLookupPage.tsx` | UI ONLY (honest placeholder). D-04 OPEN |
| Reports / analytics | `ReportsPage.tsx` (hardcoded, not routed) | UI ONLY. No aggregation API |

## 2. TASK 20 features against the current system

| # | Feature | Status | Gap / decision |
| --- | --- | --- | --- |
| 1 | Natural-language extraction | VERIFIED (staff) | Reuse. Not available to CUSTOMER |
| 2 | Multi-turn conversation (follow-up messages update the draft) | NOT IMPLEMENTED | Each parse starts from scratch |
| 3 | Customer AI booking assistant | NOT IMPLEMENTED | AI endpoints are ADMIN/STAFF only. Customer output must not include other customers, plates, drivers or fleet availability (D-13) |
| 4 | Smart form autofill + edit + confirm (customer) | NOT IMPLEMENTED | Admin side VERIFIED |
| 5 | Vehicle recommendation with transparent scoring | PARTIAL | Candidates are real, but the ranking is a single rule with no visible score |
| 6 | Maintenance awareness | PARTIAL | Vehicle status `MAINTENANCE` excludes the vehicle. Maintenance **records** overlapping the trip date are ignored. Blocking rule D-08 OPEN → may warn, may not exclude |
| 7 | Driver availability | VERIFIED | Rest rules D-08 OPEN |
| 8 | Alternative time slots when nothing is free | NOT IMPLEMENTED | Can be computed from the existing overlap rule |
| 9 | Route suggestions, distance, duration, ETA | BLOCKED – DECISION / EXTERNAL | No route table (D-07/F09); a maps API is paid and not authorised. Arrival time is shown only when the requester gave a return time |
| 10 | Price estimate / explanation / budget advice | BLOCKED – DECISION | D-06 OPEN: no approved formula; `rule_payload` is opaque. Only staff-entered `quoted_price` / `confirmed_price` exist |
| 11 | Booking code | BLOCKED – DECISION | D-05 PROPOSED, format not approved |
| 12 | Booking status workflow / cancel | BLOCKED – DECISION | D-10 / D-11 OPEN |
| 13 | Booking analytics API (KPIs, trends, status, demand) | NOT IMPLEMENTED | Pure aggregation of existing data; no decision needed except "revenue" (see 15) |
| 14 | AI analytics Q&A grounded in aggregates | NOT IMPLEMENTED | Needs 13 |
| 15 | "Doanh thu" (revenue) | BLOCKED – DECISION | No approved revenue definition. Can report the sum of `confirmed_price` / `quoted_price` under those exact names |
| 16 | Demand forecast | BLOCKED – DECISION | No approved forecasting method; history only |
| 17 | Anomaly / data-quality flags | NOT IMPLEMENTED | Factual checks are possible (past-departure still PENDING, seats < passengers, upcoming without trip) |
| 18 | AI rate limiting per user | NOT IMPLEMENTED | |
| 19 | Token usage tracking / admin visibility | NOT IMPLEMENTED | `LLMResult.usage` is returned by Gemini but discarded |
| 20 | Prompt-injection defence | PARTIAL | Schema-bound JSON, no tools, ids validated. User text is not explicitly marked as untrusted data |
| 21 | Notifications | BLOCKED – EXTERNAL | No SMS/e-mail provider |
| 22 | Duplicate protection on customer `POST /bookings` | NOT IMPLEMENTED (backend) | Exists for `/ai/confirm`. `services/booking.py` is currently being edited by the uncommitted D-16 work, so TASK 20 does not change it; the UI prevents double submission |
| 23 | Frontend component tests | NOT IMPLEMENTED | No test runner; installing one needs approval (AGENTS.md §2) |

## 3. Implementation plan (independent, approved, technically safe)

1. **AI foundation:** per-user AI rate limit, in-process token usage tracking with an ADMIN endpoint, untrusted-input framing in prompts.
2. **Conversational extraction:** optional previous draft on `parse-booking` (staff) and a new customer-scoped draft endpoint that returns only the customer's own draft.
3. **Vehicle scoring + maintenance warnings:** additive fields on availability candidates; configurable default weights, documented as proposals.
4. **Alternative time slots:** deterministic search with the same overlap rule.
5. **Booking analytics API + AI Q&A** (ADMIN/STAFF, aggregates only).
6. **Customer smart booking UI** (chat + editable form + confirmation + result) and **My bookings**.
7. **Admin UI:** follow-up messages, scores and alternative slots in the AI page; a booking analytics page.

Not implemented (recorded as BLOCKED): price engine and price explanation, budget advice, route/distance/ETA, booking code, status workflow, notifications, forecast, guest lookup, public vehicle catalogue.
