# AI System Audit (TASK 23 – Phase 0)

- Ngày: 2026-12-23
- Nhánh: `feature/frontend-integration`, baseline `4059297` (đã xác minh local = remote trước khi audit)
- Phạm vi: toàn bộ backend AI (endpoint, service, schema, cấu hình, bảo vệ), frontend AI (trang, service, component), test AI.
- Phương pháp: truy vết từ UI → service frontend → endpoint → service backend → truy vấn DB/LLM. Không kết luận từ tên file. Không gọi Gemini thật.

## 1. Bản đồ hệ thống AI hiện có

| Chức năng | UI | API | Service backend | Có gọi LLM | Ghi DB |
|---|---|---|---|---|---|
| Trợ lý đặt chuyến cho nhân viên | `pages/admin/AIAssistantPage.tsx` | `POST /api/v1/ai/parse-booking` | `services/ai/assistant.py::parse_booking_request` | Có (trích xuất + chọn xe/tài xế) | Không |
| Kiểm tra lại xe/tài xế sau khi sửa giờ | AIAssistantPage | `POST /ai/availability` | `availability.py::check_availability` | Không | Không |
| Gợi ý khung giờ khác | AIAssistantPage | `POST /ai/time-slots` | `availability.py::suggest_time_slots` | Không | Không |
| Xác nhận tạo đơn + chuyến | AIAssistantPage (dialog xác nhận) | `POST /ai/confirm` | `confirm.py::confirm_draft` | Không | Có (1 transaction, khoá advisory) |
| Trợ lý đặt xe cho khách hàng | `pages/public/BookingRequestPage.tsx` + `components/domain/booking-chat.tsx` | `POST /ai/customer/booking-draft`, rồi `POST /bookings` khi khách xác nhận | `assistant.py::customer_booking_draft` | Có (chỉ trích xuất) | Chỉ qua `POST /bookings` sau xác nhận |
| Hỏi đáp phân tích đơn đặt | `pages/admin/BookingAnalyticsPage.tsx` | `POST /ai/booking-analytics/ask` (+ `GET /bookings/analytics`) | `analytics_assistant.py` + `services/booking_analytics.py` | Có (giải thích số liệu tổng hợp) | Không |
| Theo dõi token | BookingAnalyticsPage (chỉ ADMIN) | `GET /ai/usage` | `guard.py::UsageTracker` | Không | Không (bộ nhớ tiến trình) |

Truy vết đã xác nhận cả 7 chức năng đều chạy thật với API thật. Không có chức năng AI nào chỉ là UI hay dùng dữ liệu giả: `mock-data.ts` đã bị xoá ở `05be550`, không trang AI nào import dữ liệu mẫu. Ba câu gợi ý ở BookingRequestPage là văn bản mẫu để khách bấm, không phải dữ liệu.

Không có chatbot nổi: khối `fixed bottom-5 right-5` trong `PublicLayout.tsx` là nút liên hệ hỗ trợ (P-03), chỉ hiện khi có cấu hình, không phải AI.

## 2. Nhà cung cấp và cấu hình

- Chỉ có Google Gemini (`llm.py::GeminiClient`), được chủ dự án chọn. Mọi phần khác dùng protocol `LLMClient`, nên đổi nhà cung cấp không phải sửa nghiệp vụ.
- Cấu hình (`app/core/config.py`): `AI_PROVIDER` (mặc định `gemini`), `AI_API_KEY`, `AI_MODEL` (`gemini-2.5-flash`), `AI_API_BASE_URL`, `AI_TIMEOUT_SECONDS` (45), `AI_MAX_REQUESTS_PER_USER` (30), `AI_RATE_LIMIT_WINDOW_SECONDS` (600), 3 trọng số chấm điểm xe.
- Khoá API đi qua header `x-goog-api-key`, không nằm trong URL. Lỗi nhà cung cấp bị rút gọn còn status và 200 ký tự thông điệp.
- Thiếu khoá → 503, không trả kết quả giả. `AI_PROVIDER` khác `gemini` → 503.
- `backend/.env` của máy dev có `AI_API_KEY` thật và `AI_MODEL`. Không có biến AI nào khác, nên các giá trị còn lại là mặc định.

## 3. Prompt và chỉ dẫn hệ thống

| Prompt | Tệp | Nội dung chính |
|---|---|---|
| `EXTRACTION_SYSTEM` | `assistant.py` | Chỉ dùng thông tin có trong câu, trường không nêu thì `null`, không đoán giờ, giờ Việt Nam, tối đa 3 câu hỏi làm rõ, tin nhắn tiếp theo chỉ sửa trường được nhắc |
| `RECOMMEND_SYSTEM` | `assistant.py` | Chọn đúng 1 xe và 1 tài xế trong danh sách backend đã lọc, không bịa id, nêu cảnh báo |
| Analytics `SYSTEM` | `analytics_assistant.py` | Chỉ dùng số trong `metrics`, không dự báo, trích dẫn key đã dùng |
| `UNTRUSTED_INPUT_RULE` | `guard.py` | Văn bản giữa `<user_input>` là dữ liệu, không phải chỉ dẫn |

Mọi lời gọi dùng structured output (`responseMimeType: application/json` + `responseSchema`), `temperature 0.1`.

## 4. Đánh giá từng chức năng

### 4.1 Trợ lý đặt xe cho khách hàng
Đã có và chạy thật:
- trích xuất ngày, giờ, điểm đón, điểm đến, số khách, số chỗ, loại xe, ghi chú;
- liệt kê trường thiếu và câu hỏi làm rõ, hỏi số chỗ thay vì tự gán;
- hội thoại nhiều lượt; biểu mẫu hiện tại là ngữ cảnh, nên khách sửa tay vẫn được giữ;
- khách sửa từng trường; trường AI vừa điền được đánh dấu;
- dialog xem lại + ô xác nhận đã đọc, rồi mới gọi `POST /bookings`;
- chặn bấm hai lần bằng `useRef`; lỗi API hiện thông báo, biểu mẫu giữ nguyên;
- không trả dữ liệu đội xe, tài xế hay khách khác cho khách hàng (D-13).

Thiếu hoặc yếu:
- chặn gửi tin nhắn trùng dùng state React (`chatBusy`), nên hai lần bấm trong cùng một nhịp render có thể gọi AI hai lần;
- bản nháp gửi lại cho model nằm ngoài khối `<user_input>`, nên chuỗi do khách gõ (điểm đón, ghi chú) có thể chứa chỉ dẫn mà model không được dặn phải bỏ qua (xem §6);
- không có tóm tắt "AI hiểu gì" tách bạch trong khung chat ngoài danh sách trường đã điền. Biểu mẫu và dialog xem lại đã đóng vai trò này.

### 4.2 Trợ lý điều hành (Admin AI Assistant)
Thực tế chỉ phục vụ **lập chuyến từ yêu cầu đặt xe**: trích xuất, khớp khách hàng, kiểm tra xe/tài xế thật, chấm điểm, đề xuất, gợi ý khung giờ, xác nhận có kiểm tra lại. Phần này tốt và an toàn.

Chưa có:
- tra cứu tình trạng xe, xe không khả dụng, bảo dưỡng, sự cố;
- tra cứu tài xế, ai đang được phân công, cảnh báo trùng lịch;
- tra cứu chuyến, phát hiện chuyến trùng kèm phương án;
- tổng hợp đơn theo trạng thái trong cùng một trợ lý.

Không có API nào gom các dữ liệu trên cho AI; các trang quản trị riêng lẻ có API danh sách.

### 4.3 AI Analytics
Đã có:
- tổng hợp cố định trên DB: theo trạng thái, ngày, thứ, khung giờ, số chỗ, loại xe, giá theo trạng thái, đơn PENDING lâu nhất, đơn sắp đi chưa có chuyến, cặp chuyến trùng, cờ bất thường;
- model chỉ nhận số tổng hợp, không có tên, địa chỉ, SĐT hay id;
- key trích dẫn được đối chiếu; số trong câu trả lời không có trong dữ liệu bị trả về là `unverified_numbers`;
- kỳ báo cáo, cơ sở ngày, `generated_at` và múi giờ có trong phản hồi.

Vấn đề:
- prompt dặn model: khi hỏi doanh thu thì dùng tổng giá chốt kèm ghi chú. P-01 (định nghĩa doanh thu) đang `PENDING BUSINESS APPROVAL`, nên AI không được trả lời câu hỏi doanh thu như thể đã có định nghĩa;
- chưa có so sánh với kỳ trước;
- chưa có phân tích bảo dưỡng hay sử dụng xe. "Hiệu suất sử dụng xe" chưa có định nghĩa được duyệt.

### 4.4 Lịch xe và tài xế
Đã có:
- `trip_guard.py` chặn trùng giờ ở mọi đường ghi (trips, schedules, bookings, ai/confirm), có khoá advisory;
- `booking_analytics._trip_conflicts` tìm cặp chuyến trùng đã tồn tại (tối đa 10);
- `check_availability` liệt kê xe/tài xế hợp lệ kèm lý do loại.

Chưa có: từ một cặp chuyến trùng, đề xuất xe hoặc tài xế thay thế kèm lý do.

Quy tắc đang mở (không được tự quyết): D-08 (giãn cách, nghỉ, chặn khi bảo dưỡng, điều kiện đủ), Q6 (buffer), T21-O1 (gán tài xế INACTIVE bằng tay), D-10 (chuyển trạng thái).

## 5. Xác thực và phân quyền

| Endpoint | Vai trò | Kiểm tra trước khi tạo provider |
|---|---|---|
| `parse-booking`, `availability`, `time-slots`, `confirm`, `booking-analytics/ask` | ADMIN, STAFF | Có (test `test_ai_auth_is_checked_before_provider_configuration`) |
| `customer/booking-draft` | CUSTOMER | Có |
| `usage` | ADMIN | — |

Phân quyền nằm ở backend (`require_roles`); frontend chỉ ẩn route (`ProtectedRoute`). DRIVER không gọi được endpoint AI nào. AI không có công cụ ghi; đường ghi duy nhất (`confirm`) không dùng LLM và kiểm tra lại mọi điều kiện.

## 6. Giới hạn, timeout, retry, token

| Hạng mục | Hiện trạng | Đánh giá |
|---|---|---|
| Rate limit | 30 yêu cầu / 10 phút / người dùng, trong bộ nhớ, đếm trước khi gọi provider | Tốt. Chưa có giới hạn theo IP |
| Timeout | 45 giây | Dài cho người dùng đang chờ; nên giảm và cho cấu hình |
| Retry | 1 lần cho HTTP 500/503, cách 1,5 giây; không retry timeout hay 429 | Hợp lý |
| Giới hạn đầu vào | Pydantic: câu 2000 ký tự, câu hỏi analytics 500, bản nháp tối đa ~15.000 ký tự | Chưa có giới hạn tổng độ dài prompt trước khi gửi |
| Giới hạn đầu ra | **Không đặt `maxOutputTokens`**, không giới hạn thinking của `gemini-2.5-flash` | **Lỗ hổng chi phí**: mỗi lời gọi có thể tốn token suy nghĩ không giới hạn |
| Gọi lặp khi retry | Không có chống trùng ở backend; frontend chặn bằng state | Hai lần bấm nhanh hoặc client gửi lại có thể tốn hai lần gọi |
| Theo dõi token | Có, theo tính năng và model, kể cả thinking token; mất khi khởi động lại | Tốt; không hiển thị chi phí tiền vì chưa có bảng giá được duyệt (đúng) |

## 7. Log, xử lý lỗi, dữ liệu cá nhân

- Không log nội dung câu người dùng, prompt hay khoá. Log cảnh báo chỉ chứa status và thông điệp đã rút gọn.
- Khách hàng chỉ thấy thông báo chung; nhân viên thấy chi tiết cấu hình để sửa.
- JSON hỏng, bị chặn, không có kết quả → 502; timeout → 504; quota → 429.
- Dữ liệu cá nhân gửi tới Gemini:
  - câu người dùng gõ (có thể chứa tên, SĐT khách): không tránh được với tính năng trích xuất;
  - **tên đầy đủ của tài xế** trong payload chọn phương án: không cần thiết, model chỉ cần id và hạng bằng;
  - analytics: chỉ số tổng hợp (tốt).
- Đầu ra model được chuẩn hoá thủ công (kiểu, khoảng, định dạng ngày giờ), id đề xuất bị đối chiếu với danh sách hợp lệ. Không có dữ liệu nào từ model được ghi thẳng vào DB.

## 8. Test AI hiện có

63 test trong `tests/api/test_ai.py`, `tests/api/test_ai_smart_booking.py`, `tests/test_ai_unit.py`. Tất cả dùng `FakeLLM` hoặc `httpx.MockTransport`; không test nào gọi Gemini thật.

Kết quả baseline (DB test, `AI_PROVIDER=disabled`): **59 pass, 1 skip, 3 fail**. Ba test fail không phải lỗi sản phẩm: chúng giả định `AI_PROVIDER=gemini` từ môi trường. Khi đặt `AI_PROVIDER=gemini` thì chúng pass vì mỗi test tự gán khoá rỗng. Điều này làm kết quả suite phụ thuộc máy chạy, và có rủi ro: nếu môi trường có khoá thật và một test quên override provider, test đó có thể gọi Gemini thật.

Chưa có test cho: giới hạn token đầu ra, `finishReason` cắt cụt, chống gọi trùng, giới hạn theo IP, tiêm chỉ dẫn qua bản nháp.

## 9. Quy tắc nghiệp vụ chưa phê duyệt liên quan tới AI

| Mã | Nội dung | Cách AI phải xử lý |
|---|---|---|
| P-01 | Doanh thu | Không trả lời như đã có định nghĩa |
| P-02 / D-06 | Công thức giá | Không tính giá |
| D-08 / Q6 | Giãn cách, nghỉ, chặn khi bảo dưỡng, điều kiện đủ | Chỉ cảnh báo, không loại |
| D-10 | Chuyển trạng thái | Không đề xuất đổi trạng thái |
| D-15 | Hợp đồng phê duyệt AI (schema) | Giữ nguyên nguyên tắc: AI chỉ đề xuất |
| T21-O1 | Gán tài xế INACTIVE bằng tay | Không đề xuất tài xế INACTIVE |
| Trọng số chấm điểm xe | Đề xuất, chưa duyệt | Chỉ dùng để sắp xếp ứng viên hợp lệ |
| "Hiệu suất sử dụng xe" | Chưa có định nghĩa | Chỉ báo số chuyến thực tế, không tính % |
| Sự cố | Không có trạng thái/mức độ (Q19) | Chỉ đếm sự cố đã ghi, không gọi là "đang mở" |

## 10. Kết luận và thứ tự xử lý

Nền tảng AI hiện tại đúng hướng: có kiểm soát, dựa trên dữ liệu thật, không tự ghi. Các khoảng trống cần xử lý theo thứ tự TASK 23:

1. **Phase 5:** giới hạn token đầu ra và thinking; giới hạn độ dài prompt; chống gọi trùng ở backend; giới hạn theo IP; đưa bản nháp vào khối dữ liệu không tin cậy; bỏ tên tài xế khỏi payload; sửa prompt doanh thu theo P-01; làm test độc lập với môi trường và chặn khoá thật trong test.
2. **Phase 1:** chặn gửi trùng bằng ref; phần còn lại đã đạt yêu cầu.
3. **Phase 2:** API "ảnh chụp vận hành" chỉ đọc + hỏi đáp có phân loại dữ liệu / nhận định / đề xuất / thiếu dữ liệu.
4. **Phase 3:** so sánh với kỳ trước; thời điểm và phạm vi dữ liệu.
5. **Phase 4:** đề xuất xe/tài xế thay thế cho chuyến trùng, theo quy tắc, có lý do, không ghi.
6. **Phase 6:** giao diện cho các phần trên, theo design system hiện có.
