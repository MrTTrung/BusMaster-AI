# AI Test Report (TASK 23)

- Ngày: 2026-12-23 · nhánh `feature/frontend-integration`
- DB: `ai_smart_bus_test` (kiểm thử không ghi vào DB dev).
- AI: mọi test dùng fake LLM hoặc `httpx.MockTransport`. Fixture `_isolate_ai` trong `tests/conftest.py` đặt provider `gemini` **không có khoá** cho mọi test, nên không test nào có thể gọi Gemini thật, kể cả khi `backend/.env` có khoá thật.

## 1. Backend (pytest)

### Toàn bộ suite

| Thời điểm | Pass | Skip | Fail |
|---|---|---|---|
| Baseline `4059297` | 422 | 2 | 3 |
| Sau Phase 4 `99e8eda` (Phase 6 không đổi backend) | **465** | 2 | **0** |

Ba test fail ở baseline phụ thuộc biến môi trường `AI_PROVIDER`; nhờ fixture mới, chúng pass ở mọi máy.

Hai test skip đều có từ trước, không liên quan tới AI hay TASK 23:
- `test_ai.py:316`: DB test có sẵn xe hợp lệ nên không dựng được nhánh "không có xe" mà không động vào dữ liệu thật;
- `test_users.py:286`: DB test có ADMIN khác đang hoạt động.

### Test AI theo tệp (103 test thu thập: 102 pass, 1 skip)

| Tệp | Số hàm test | Nội dung |
|---|---|---|
| `tests/test_ai_unit.py` | 20 | Adapter Gemini (mock HTTP), parser, quy tắc trùng giờ, chọn phương án (có sẵn) |
| `tests/test_ai_guard_unit.py` (mới) | 18 | Giới hạn token, `MAX_TOKENS`, JSON hỏng, retry có giới hạn, AI tắt, test không có khoá, giới hạn độ dài prompt, chống gọi trùng (theo người dùng, hết hạn, lỗi không cache, đồng thời), khoá cache không chứa văn bản, chống tiêm thẻ, bản nháp trong `<draft_context>`, không gửi tên tài xế |
| `tests/test_ai_customer_copilot_unit.py` (mới) | 5 | Giờ về không có ngày: giữ và hỏi lại; lượt sau bổ sung ngày; luồng nhân viên giữ hành vi cũ; trường thiếu được hỏi, không tự điền; không có trường danh tính hay giá |
| `tests/api/test_ai.py` | 14 | Lập chuyến, xác nhận, RBAC (có sẵn; fake đổi sang nhận tài xế theo id) |
| `tests/api/test_ai_smart_booking.py` | 16 | Hội thoại, khách hàng, rate limit, usage, chấm điểm, khung giờ, analytics (có sẵn) |
| `tests/api/test_ai_safety.py` (mới) | 5 | Giới hạn IP giữa nhiều tài khoản, yêu cầu ẩn danh không tốn lượt, yêu cầu lặp không tính hai lần (qua endpoint), bản nháp quá dài → `413` không gọi model, DRIVER bị chặn |
| `tests/api/test_ai_operations.py` (mới) | 6 | Snapshot báo đúng vấn đề thật và không ghi; RBAC và kiểm tra tham số; câu trả lời tách 4 phần, giá trị là của backend, đề xuất thiếu lý do bị loại, số bịa bị gắn cờ, không gửi tên/SĐT/mô tả sự cố, mã được đổi lại tên; rate limit và xác thực trước provider; provider lỗi; tiêm qua câu hỏi |
| `tests/api/test_ai_analytics_upgrade.py` (mới) | 3 | So sánh kỳ trước từ số đếm thật; không tính phần trăm khi kỳ trước bằng 0; doanh thu, lợi nhuận, giá vẫn PENDING |
| `tests/api/test_ai_scheduling.py` (mới) | 3 | Báo cáo liệt kê chuyến trùng và chuyến có xe/tài xế không hoạt động, mọi phương án đều được quy tắc khả dụng chấp nhận, không ghi; RBAC và tham số; không có phương án thì có giải thích |

Các tình huống bắt buộc theo Phase 5 đều có test:

| Tình huống | Test |
|---|---|
| Provider không khả dụng | `test_provider_unavailable_after_one_retry`, `test_ask_provider_failure_passes_through_and_writes_nothing` |
| Timeout | `test_mock_gemini_timeout_maps_to_504` |
| Đầu ra hỏng | `test_malformed_and_non_object_json_are_errors`, `test_truncated_output_is_an_error_not_a_partial_answer` |
| Rate limit | `test_ai_rate_limit_returns_429_without_calling_the_model`, `test_per_ip_limit_applies_across_accounts` |

## 2. Frontend

| Kiểm tra | Kết quả |
|---|---|
| `tsc --noEmit` | Pass |
| `npm run build` | Pass. Chunk mới `AIOperationsPage` 19,6 kB (gzip 6,2 kB); `index` 345 kB |

## 3. Kiểm thử trên trình duyệt (headless Chrome)

Môi trường: backend thật trên DB test với fake LLM (`:8001`), Vite (`:3001`), tài khoản E2E tạo riêng rồi xoá sau khi chạy. Script nằm trong scratchpad của phiên, không commit.

**TASK 23: 28/28 pass**
- Khách hàng: câu trả lời liệt kê giá trị đã hiểu; giữ giờ về khi chưa có ngày và hỏi ngày về; biểu mẫu yêu cầu đủ cả ngày và giờ về; bấm hai lần chỉ gửi một tin.
- Copilot: vào được trang và có mục menu; KPI hiển thị; không có nút áp dụng/xác nhận/phân công.
- Tab xung đột: có phương án xe và tài xế kèm lý do; có thẻ xe đang bảo dưỡng; chỉ có liên kết tới màn hình Chuyến đi.
- Tab xe: xe MAINTENANCE được gắn cờ; lịch bảo dưỡng đang diễn ra được liệt kê; số chuyến ghi rõ không phải hiệu suất.
- Câu trả lời AI:
  - đủ 4 phần;
  - không còn mã `TX-`/`CH-`;
  - số bịa bị gắn cờ;
  - đề xuất thiếu lý do và key không tồn tại bị loại;
  - gửi hai lần chỉ gọi nhà cung cấp một lần;
  - không ghi dữ liệu (số đơn và số chuyến không đổi).
- Mobile 390 px: không tràn ngang.
- Analytics: có khối so sánh kỳ trước, dòng phạm vi dữ liệu và cột "Dùng lại".
- Không có lỗi console.

**Hồi quy TASK 20: 24/24 pass.** Gồm đặt xe khách hàng hai lượt, chặn bấm hai lần khi xác nhận (đúng 1 đơn), chặn khách vào analytics, chấm điểm xe và lượt tiếp theo của nhân viên.

Đã xem ảnh chụp: tổng quan Copilot, câu trả lời có cấu trúc, tab xung đột, bản mobile.

## 4. Chưa kiểm thử

- **Gemini thật:** không được phép gọi trong task này. Cấu hình `thinkingConfig` / `maxOutputTokens` và chất lượng câu trả lời tiếng Việt của tính năng vận hành chỉ được kiểm bằng fake. Cần chủ dự án chạy thử một lần với khoá thật.
- **DB dev:** không đăng nhập và không chạy test trên DB dev (đăng nhập ghi audit log).
- **Bộ trình duyệt `t21_browser.mjs live` (84 kiểm tra):** không chạy lại trong task này. Các trang nó phủ không bị sửa, trừ hai trang AI đã được hai bộ E2E ở trên kiểm tra.
