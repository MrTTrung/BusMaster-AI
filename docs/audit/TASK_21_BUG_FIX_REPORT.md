# TASK 21 – Bug Fix Report

**Date:** 2026-12-22 · Severity: P0 security/data/unauthorised access/incorrect booking · P1 core booking broken · P2 functional/UI · P3 minor

| Bug ID | Severity | Description | Root cause | Fix | Test evidence |
| --- | --- | --- | --- | --- | --- |
| BUG-01 | **P0 (process)** | During TASK 21 live testing, **2 real Gemini calls were made without authorisation**: 1 customer draft and 1 analytics question, model `gemini-3.5-flash-lite`, **2,484 tokens** (prompt 2,183 / output 301), read from the usage tracker. The data sent was T21 test text and aggregated test-DB metrics, with no personal data. | Test-launcher error, not application code. The launcher set `$env:AI_API_KEY = ''` to disable AI; in PowerShell that **deletes** the variable, so the backend fell back to the key in `backend/.env`. | Launchers now set `AI_PROVIDER=disabled`, which the app rejects before building a client (503, no network call). The fake-LLM harness sets it too, as a second safeguard. Backend restarted. | After restart: customer draft → 503; `GET /ai/usage` → 0 rows. The fake-AI run reports model `e2e-fake-llm` only. Automated tests were never affected (fake providers). |
| BUG-02 | P2 (information disclosure) | A customer whose AI request failed saw operator details: "AI chưa được cấu hình: thiếu AI_API_KEY trong backend/.env", "AI_PROVIDER 'disabled' chưa được hỗ trợ (chỉ có 'gemini')", or the provider's own error text. | The customer endpoint passed `AINotConfiguredError` / `AIProviderError` details through unchanged. | `backend/app/api/v1/endpoints/ai.py`: the customer endpoint resolves the client through `customer_llm_client` (honours test overrides) and maps 5xx to "Trợ lý AI tạm thời không khả dụng…" and 429 to "Trợ lý AI đang bận…". The status code and `Retry-After` are kept; the original detail is logged server-side. Staff and admin endpoints keep the actionable text. 4xx validation errors are unchanged. | New `test_customer_ai_errors_hide_provider_and_configuration_details` covers missing key, disabled provider, provider 502/429/504, staff still detailed, 422 untouched. Live: customer 503 generic, staff 503 detailed; browser check "customer AI error reveals no configuration details". |
| BUG-03 | P2 (UI, mobile booking) | On mobile `/book`, the fixed "Chat Zalo" / "Gọi" buttons sat on top of the chat **send button**. | `PublicLayout` floating contact widget is fixed bottom-right on every public page. | `frontend/src/components/layout/PublicLayout.tsx`: on `/book`, hide the widget below `sm` (640 px). The same hotline and Zalo links remain in the top bar. Other pages and larger screens are unchanged. | Before: element on top of the send button was "Chat Zalo" (390 px). After: "send button not covered" passes at 390 and 820 px; widget measured 0×0 at 390 px; no overflow regressions. |
| BUG-04 | P2 – **BLOCKED (decision T21-1)** | `POST /bookings` accepts `requested_seat_capacity < passenger_count` and a departure in the past (customer role included). | The schema checks counts ≥ 1 and return ≥ departure only. No approved rule exists for these two checks. | Not changed (new business rules need approval). The `/book` UI already blocks both. Proposal: 422 when seats < passengers; for CUSTOMER, departure must be in the future (staff may need back-entry; owner to decide). | API smoke: both return 201 (the 2 failing smoke checks). |
| BUG-05 | P3 | `GET /vehicles` returns `fuel_consumption` / `current_odometer` = `null` when the stored value is exactly 0. | `float(x) if x else None` treats `Decimal("0")` as missing. | Not fixed (vehicle module outside TASK 21 changes; cosmetic). Use `is not None`. | Code review (`backend/app/api/v1/endpoints/vehicles.py:37,41`). |
| BUG-06 | P3 | `pages/admin/ReportsPage.tsx` (hardcoded revenue and utilisation) and `pages/admin/RoutesPage.tsx` + `lib/mock-data.ts` (fixed route prices) contain invented figures. | TASK 16 prototypes kept in the tree. | Not routed (`/admin/reports` and `/admin/routes` render `DeferredPage`), so users never see them. Recommend deleting with owner approval. | Routes file and live check: both URLs show the deferred page. |
| BUG-07 | P3 | Opening another customer's booking at `/my-bookings/:id` shows "Không tải được dữ liệu" instead of "not found / no permission". | Generic error state for any failed load. | Not fixed (no data leak; wording only). | Browser note in the live run. |

## Not bugs (checked)
- "Dùng khung này" does not refresh candidates automatically. This is by design: it edits the form, marks the result stale and asks for "Kiểm tra lại".
- `test_ai.py:308` skips when other eligible vehicles exist in the test database (written to avoid touching real data). 0 skips on a clean test DB.
- The Vite proxy target `localhost:8000` resolves correctly on this machine (proxy health check OK).

## Known issues carried over from TASK 20 (unchanged)
- `Button asChild` wraps children in a Fragment, so `Slot` cannot pass classes. The new pages use `buttonVariants` on `Link`.
- AI rate limit and usage counters are in process memory (reset on restart; single worker).

## Files changed in TASK 21
- `backend/app/api/v1/endpoints/ai.py` (BUG-02)
- `backend/tests/api/test_ai_smart_booking.py` (BUG-02 regression test)
- `frontend/src/components/layout/PublicLayout.tsx` (BUG-03)
- `docs/audit/TASK_21_*.md` (4 reports)

Regression after fixes: backend 361 passed (working tree) and 346 passed (clean HEAD + TASK 21 files); frontend build OK; browser 84/84 + 20/20.
