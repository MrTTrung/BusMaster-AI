# AI Security and Cost Report (TASK 23)

- Ngày: 2026-12-23 · nhánh `feature/frontend-integration`
- Phạm vi: mọi endpoint `/api/v1/ai/*`, lớp gọi nhà cung cấp, prompt, dữ liệu gửi đi, log, test.
- Không có lời gọi Gemini thật nào trong quá trình làm và kiểm thử.

## 1. Phân quyền (kiểm tra ở backend)

| Endpoint | Vai trò | Gọi LLM | Ghi dữ liệu |
|---|---|---|---|
| `POST /ai/parse-booking` | ADMIN, STAFF | có | không |
| `POST /ai/customer/booking-draft` | CUSTOMER | có | không |
| `POST /ai/availability`, `POST /ai/time-slots` | ADMIN, STAFF | không | không |
| `POST /ai/confirm` | ADMIN, STAFF | không | có, 1 transaction, khoá advisory, kiểm tra lại mọi điều kiện |
| `POST /ai/booking-analytics/ask` | ADMIN, STAFF | có | không |
| `GET /ai/operations/snapshot` (mới) | ADMIN, STAFF | không | không |
| `POST /ai/operations/ask` (mới) | ADMIN, STAFF | có | không |
| `GET /ai/scheduling/report` (mới) | ADMIN, STAFF | không | không |
| `GET /ai/usage` | ADMIN | không | không |

- Xác thực và vai trò được kiểm tra **trước** khi tạo provider, nên người gọi không có quyền không biết AI có được cấu hình hay không. Có test cho cả 3 endpoint gọi LLM của nhân viên và endpoint khách hàng.
- DRIVER không gọi được endpoint AI nào; CUSTOMER chỉ gọi được bản nháp của chính mình, không nhận dữ liệu đội xe, tài xế hay khách khác.
- AI không có công cụ ghi. Đường ghi duy nhất (`/ai/confirm`) không dùng LLM. Copilot vận hành và báo cáo lịch **không có nút áp dụng**: giao diện chỉ dẫn tới màn hình Chuyến đi, nơi `PUT /trips` kiểm tra lại RBAC và trùng giờ.
- AI không thể cấp quyền, đổi vai trò, xác nhận thanh toán, hoàn tiền, huỷ đơn hay sửa lịch: không có mã nào nối đầu ra của model tới các thao tác đó. Prompt vận hành còn cấm đề xuất các việc này; đề xuất thiếu lý do bị loại.

## 2. Prompt injection

- Mọi dữ liệu không tin cậy nằm trong khối có thẻ: `<user_input>` (câu người dùng), `<draft_context>` (bản nháp khách gửi lại, **mới**), `<data>` (dữ liệu vận hành, **mới**).
- Thẻ giả trong nội dung bị xoá, không phân biệt hoa thường hay khoảng trắng (`</ DRAFT_CONTEXT >`), nên nội dung không thể đóng khối.
- Chỉ dẫn hệ thống nói rõ nội dung trong các khối là dữ liệu, và model không có công cụ để ghi, sửa, huỷ hay xác nhận.
- Lớp bảo vệ chính không nằm ở prompt: đầu ra luôn được backend kiểm tra (kiểu, khoảng giá trị, định dạng ngày giờ; id đề xuất phải nằm trong danh sách hợp lệ; key trích dẫn phải tồn tại; số không có trong dữ liệu bị gắn cờ). Dù prompt bị tiêm thành công, model chỉ có thể trả về văn bản đã bị kiểm tra.
- Test: chuỗi tiêm qua câu hỏi vận hành và qua ghi chú bản nháp; chỉ có đúng một thẻ đóng trong prompt.

## 3. Dữ liệu cá nhân gửi tới nhà cung cấp

| Tính năng | Gửi đi | Không gửi |
|---|---|---|
| Trích xuất đặt xe | Câu người dùng gõ (có thể có tên/SĐT nếu họ gõ), bản nháp | Dữ liệu từ DB |
| Chọn xe/tài xế | Biển số, loại xe, số chỗ, cảnh báo, điểm; id, hạng và hạn bằng tài xế | **Tên tài xế (bỏ ở TASK 23)** |
| Phân tích đơn | Số liệu tổng hợp | Tên, SĐT, địa chỉ, id đơn |
| Copilot vận hành | Số liệu, biển số, lý do cảnh báo, mã `TX-xx` / `CH-xx` | Tên tài xế, SĐT, số bằng lái, dữ liệu khách, mô tả sự cố |

Backend đổi mã `TX-xx` / `CH-xx` về tên hoặc mô tả chuyến khi trả cho nhân viên, những người vốn đã được xem các thông tin này.

## 4. Bí mật và log

- `AI_API_KEY` chỉ đọc từ môi trường, gửi qua header `x-goog-api-key`, không nằm trong URL, prompt, phản hồi hay log.
- Lỗi nhà cung cấp chỉ còn status và tối đa 200 ký tự thông điệp; khách hàng chỉ thấy thông báo chung.
- Không log câu người dùng, prompt hay câu trả lời. Khoá cache chống trùng là SHA-256, không chứa văn bản đọc được.
- Không có thay đổi nào ghi `.env`, khoá hay log vào commit.

## 5. Độ tin cậy

| Tình huống | Xử lý |
|---|---|
| Timeout | 30 giây mỗi lần gọi (trước đây 45), trả `504`, không retry |
| HTTP 500/503 | Retry đúng 1 lần sau 1,5 giây, sau đó `503` |
| 429 từ nhà cung cấp | `429`, không retry |
| JSON hỏng, không phải object, bị chặn, rỗng | `502` |
| Câu trả lời bị cắt (`MAX_TOKENS`) | `502` (mới), không bao giờ dùng câu trả lời dở |
| AI tắt (`AI_PROVIDER=disabled`) hoặc thiếu khoá | `503`, nêu rõ lý do cho nhân viên, thông báo chung cho khách |
| Chọn xe/tài xế thất bại | Dự phòng theo quy tắc (`source: "rule"`) |
| Copilot/analytics không khả dụng | Số liệu, danh sách và báo cáo lịch vẫn tải được vì chúng không dùng AI |

## 6. Kiểm soát chi phí

| Biện pháp | Giá trị mặc định | Cấu hình |
|---|---|---|
| Giới hạn theo người dùng | 30 yêu cầu / 10 phút | `AI_MAX_REQUESTS_PER_USER`, `AI_RATE_LIMIT_WINDOW_SECONDS` |
| Giới hạn theo IP (mới) | 120 yêu cầu / 10 phút | `AI_MAX_REQUESTS_PER_IP` |
| Token trả lời (mới) | 2048 | `AI_MAX_OUTPUT_TOKENS` |
| Token suy nghĩ (mới) | 512 (`thinkingBudget`) | `AI_THINKING_BUDGET` (âm = mặc định của nhà cung cấp) |
| Độ dài prompt (mới) | 24.000 ký tự, vượt → `413` trước khi gọi | `AI_MAX_PROMPT_CHARS` |
| Chống gọi trùng (mới) | Cùng người, cùng yêu cầu trong 120 giây dùng lại câu trả lời; yêu cầu đồng thời chỉ gọi một lần | `AI_DEDUP_TTL_SECONDS` (0 = tắt) |
| Frontend | Chặn gửi lặp bằng `useRef` ở trang khách, Copilot và các nút xác nhận | — |
| Theo dõi | Số lần gọi, lỗi theo mã, token (gồm thinking), số lần dùng lại; ADMIN xem tại trang Phân tích đặt xe | `GET /ai/usage` |

Các tính năng mới chỉ gọi LLM khi người dùng bấm "Hỏi"; snapshot và báo cáo lịch không tốn token. Không hiển thị chi phí bằng tiền vì chưa có bảng giá nhà cung cấp được duyệt.

## 7. Rủi ro còn lại

1. **Bộ đếm và cache nằm trong bộ nhớ tiến trình.** Khởi động lại sẽ mất số liệu; chạy nhiều worker thì mỗi worker giữ giới hạn riêng. Cần một kho dùng chung (ví dụ Redis) trước khi mở rộng. Việc này cần duyệt kiến trúc và cài gói, nên chưa làm.
2. **`thinkingConfig` và cách tính `maxOutputTokens` chưa được thử với Gemini thật** (chỉ có test giả lập). Cần chủ dự án chạy một lần với khoá thật để xác nhận model chấp nhận cấu hình và câu trả lời không bị cắt.
3. **Giới hạn IP dùng địa chỉ kết nối trực tiếp.** Sau reverse proxy, mọi người dùng sẽ chung một IP; cần cấu hình proxy tin cậy khi triển khai.
4. **Câu người dùng gõ vẫn có thể chứa dữ liệu cá nhân** gửi tới nhà cung cấp; tính năng trích xuất không tránh được điều này. Chính sách xử lý dữ liệu với nhà cung cấp cần chủ dự án xác nhận.
5. **`backend/.env` của máy dev có khoá thật.** Khi chạy ứng dụng (không phải test), các màn hình AI gọi Gemini thật và tốn chi phí.
