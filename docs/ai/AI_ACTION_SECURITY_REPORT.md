# AI Action & Security Report (TASK 24)

- Ngày: 2026-12-23 · nhánh `feature/frontend-integration`
- Phạm vi: giọng nói, tài liệu, soạn thảo, bộ điều phối công cụ, thao tác GHI có xác nhận, hội thoại.
- Kèm theo: `AI_TOOL_REGISTRY.md`, `AI_VOICE_TEST_REPORT.md`, và `AI_SECURITY_REPORT.md` của TASK 23 (vẫn áp dụng).

## 1. Thao tác GHI (WRITE)

Chỉ hai thao tác: báo sự cố cho chuyến và tạo bản ghi bảo dưỡng xe (chủ dự án duyệt 2026-12-23).

| Yêu cầu TASK 24 | Cách đáp ứng | Bằng chứng |
|---|---|---|
| Hiển thị nội dung và tác động | `prepare()` trả `fields` (giá trị sẽ ghi) và `impact` (ví dụ "Tạo 1 bản ghi…", "Không tự đổi trạng thái xe…", "Ghi nhật ký kiểm toán"). Thẻ xem trước và hộp thoại xác nhận hiện cả hai. | E2E 03, 04 |
| Kiểm tra quyền backend | Vai trò được kiểm tra khi lập kế hoạch, khi `prepare` (`trip_service.get` với user hiện tại: tài xế chỉ thấy chuyến của mình) và **lần nữa khi xác nhận** (403 nếu vai trò không còn được phép). | `driver_cannot_prepare_for_another_drivers_trip`, `maintenance_by_plate_warns_about_trips_and_role_is_rechecked` |
| Người dùng xác nhận rõ ràng | `POST /copilot/actions/{id}/confirm` yêu cầu thân `{"confirm": true}` (`Literal[True]`, `extra="forbid"`). Giao diện cần 2 bước: "Xem lại và xác nhận", rồi "Xác nhận ghi dữ liệu". | `write_tool_only_prepares_and_confirmation_writes_once_with_audit` |
| AI không tự xác nhận | Không có công cụ "confirm". Mô hình không có đường nào gọi endpoint xác nhận. Câu trả lời khi có hành động chờ được tạo cố định, không qua LLM. | registry test, E2E |
| Kiểm tra lại dữ liệu trước khi thực hiện | `execute()` đọc lại chuyến hoặc xe từ DB và chạy lại validate của service. Dữ liệu đổi thì thất bại, không ghi. | `confirmation_rechecks_fresh_data` |
| Chống gửi trùng | Hành động có khoá không chờ (409 khi đang chạy). Trạng thái DONE trả `already_executed: true` và không ghi lần hai. Hai bản chuẩn bị giống hệt được gộp. Nút có cờ chống bấm đôi. | E2E: bấm đôi + gọi API lần 2 → `already_executed` |
| Ghi audit log | `audit.stage(db, user, "ai_action.incident_report" / "ai_action.maintenance_create", …)` trong cùng transaction. Lỗi thì rollback cả hai. | test actions |
| Trả kết quả thực tế | `ActionResultOut.record` lấy từ bản ghi vừa tạo (mã, xe, thời gian), kèm liên kết màn hình nghiệp vụ. | E2E 05 |
| Không vượt quyền dù yêu cầu bằng giọng nói | Văn bản giọng nói đi cùng đường với văn bản gõ: không có quyền đặc biệt, không tự gửi. | E2E voice + cancel rejected |
| Hết hạn, huỷ | TTL 600 s → 410. Đã huỷ hoặc thất bại → 409. Chỉ chủ sở hữu (`user.id` + vai trò) thấy được, các trường hợp khác trả 404. | `only_the_owner_can_confirm_or_cancel`, `cancelled_and_expired_actions_write_nothing` |

Việc AI **không** làm, và không có công cụ nào cho phép:
- tính giá;
- doanh thu hoặc lợi nhuận;
- phân công tài xế;
- sửa lịch đã xác nhận;
- xác nhận thanh toán, hoàn tiền;
- huỷ đơn;
- gửi email, SMS hoặc thông báo tới khách;
- quyết định mục PENDING.

Bản nháp văn bản chỉ để sao chép hoặc tải về. Bản nháp nhắc tới chính sách giá, hoàn hoặc huỷ bị gắn cảnh báo P-02/P-06/P-07.

## 2. RBAC theo vai trò

| Vai trò | Copilot | Giọng nói | Tài liệu | Soạn thảo | WRITE |
|---|---|---|---|---|---|
| ADMIN, STAFF | công cụ S | có | có | có | báo sự cố, tạo bảo dưỡng |
| DRIVER | `my_trips`, `trip_detail`, `suggest_page` | có | 403 | 403 | báo sự cố chuyến của mình |
| CUSTOMER | `my_bookings`, `my_booking_detail`, `suggest_page` | có | 403 | 403 | không |

Lỗi trả cho khách và tài xế được làm sạch (`_customer_safe`): không lộ tên provider, mã kỹ thuật hay chi tiết nội bộ.

## 3. Dữ liệu gửi cho nhà cung cấp AI

| Không bao giờ gửi | Cách bảo đảm |
|---|---|
| Mật khẩu, JWT, API key | Prompt chỉ dựng từ văn bản người dùng, kết quả công cụ đã chọn lọc và catalogue. Header Authorization không đi vào prompt. |
| Tên tài xế, số điện thoại, địa chỉ đầy đủ | Mã tham chiếu và `hints` an toàn. `labels` đầy đủ chỉ lên màn hình (`refs`). |
| Email, số điện thoại, số dài trong tài liệu | `mask_personal_data` trước khi gửi đoạn trích. Số lượng che được báo lên giao diện. |
| Email, số điện thoại trong văn bản cần soạn | Thay bằng `⟦P1⟧`… trước khi gửi, khôi phục trong bản nháp (`pseudonymize`/`restore`). |
| Tài liệu khi chưa đồng ý | `consent` bắt buộc cho **mỗi câu hỏi**. Không có thì trả 400 và không gọi AI. Ô đồng ý tự bỏ chọn sau mỗi câu. |
| Toàn bộ tài liệu lớn | Chỉ gửi các đoạn liên quan, trong ngân sách 12 000 ký tự. Báo "đã gửi x/y đoạn". |
| Ảnh có metadata | `clean_png` / `clean_jpeg` xoá EXIF/XMP/text chunk khi tải lên. |
| Âm thanh micro | Mặc định dùng nhận diện của trình duyệt. STT phía máy chủ tắt (`AI_VOICE_SERVER_STT_ENABLED=false`). Khi bật, âm thanh chỉ nằm trong bộ nhớ của request, không lưu. |

Mọi nội dung không tin cậy đều nằm trong thẻ `<user_input>`, `<document>`, `<history>` hoặc `<data>`, theo quy tắc `UNTRUSTED_INPUT_RULE`: nội dung trong thẻ là dữ liệu, không phải chỉ thị. Đã test chèn lệnh trong file, trong văn bản soạn thảo và trong tin nhắn.

## 4. Tài liệu tải lên

| Kiểm soát | Giá trị / cách làm |
|---|---|
| Định dạng | PDF, DOCX, XLSX, CSV, TXT, PNG, JPG. Kiểm tra **đuôi + MIME + chữ ký byte** phải khớp. |
| Kích thước | 5 MB; đọc thân request có giới hạn byte (`read_body_limited`) nên không đọc hết file quá lớn. |
| Trang, dòng, ký tự | PDF 50 trang (đọc trang đầu và cảnh báo), bảng 5 000 dòng, 400 000 ký tự. |
| Zip bomb (DOCX/XLSX) | Tổng giải nén ≤ 50 MB, tỉ lệ ≤ 100, đọc từng thành phần có giới hạn kích thước thật. |
| Macro, XML độc hại | Từ chối `vbaProject.bin` và macro. XML có DOCTYPE/ENTITY bị từ chối (chống XXE / billion laughs). |
| PDF mã hoá | Từ chối. PDF scan không có chữ được cảnh báo. |
| Ảnh | ≤ 40 MP (chống pixel bomb). |
| Lưu trữ | Chỉ trong bộ nhớ, 30 phút, tối đa 5 file mỗi người. Không ghi DB hay đĩa. Mỗi tài khoản và vai trò chỉ thấy file của mình (404 với người khác). |
| Tải lên | 20 lần / 10 phút / người dùng. |
| Trích dẫn | Trích dẫn nguồn không tồn tại bị bỏ (`dropped_citations`). `verified` cho biết câu trích có thật trong đoạn nguồn hay không. |

## 5. Hội thoại và bộ nhớ

- Khoá theo `user.id:role`. Đổi vai trò hay tài khoản không thấy hội thoại cũ.
- Giữ trong bộ nhớ:
  - 30 phút từ lần dùng cuối;
  - tối đa 20 lượt, gửi 6 lượt gần nhất cho AI;
  - 5 cuộc mỗi người, bỏ cuộc cũ nhất.
- Chỉ lưu văn bản và tên công cụ, không lưu dữ liệu công cụ hay âm thanh. Không có bộ nhớ vô hạn, không ghi DB.
- Người dùng xoá được từng cuộc.
- Giới hạn đã biết: khởi động lại backend sẽ mất hội thoại, tài liệu và hành động chờ. Chạy nhiều worker thì mỗi worker có kho riêng. Cần Redis hoặc DB nếu triển khai nhiều tiến trình. Chưa làm, vì không được tự cài Redis.

## 6. Chi phí và giới hạn

| Giới hạn | Giá trị |
|---|---|
| Yêu cầu AI | 30 / 10 phút / người dùng, 120 / 10 phút / IP (dùng chung cho mọi tính năng AI) |
| Lời gọi mỗi tin nhắn Copilot | tối đa 2 (plan + answer). Hành động chờ hoặc chỉ PREPARE: 1. Bản nháp: thêm 1. |
| Token đầu ra | 2 048 + ngân sách suy nghĩ 512 mỗi lời gọi |
| Prompt | ≤ 24 000 ký tự (vượt thì từ chối trước khi gọi) |
| Trùng lặp | Câu hỏi giống hệt trong 120 s dùng lại kết quả (`reused_calls`) |
| Theo dõi | `GET /ai/usage` theo tính năng: `copilot_plan`, `copilot_answer`, `copilot_draft`, `document_qa`, `writing`, `voice_transcribe` |
| STT máy chủ | tắt. Nếu bật, khoảng 32 token âm thanh mỗi giây (≈ 1 900 token mỗi phút), tối đa 60 s mỗi lần |
| Đọc câu trả lời (TTS) | giọng của trình duyệt, miễn phí, không gửi dữ liệu |

Không đổi provider hay model (`gemini-2.5-flash`). Không thêm dịch vụ trả phí. Gói mới duy nhất: `pypdf` (chủ dự án duyệt).

## 7. Rủi ro còn lại

1. Kho trong bộ nhớ (xem §5) không phù hợp khi chạy nhiều worker.
2. Nhận diện giọng nói của trình duyệt (Chrome, Edge) gửi âm thanh tới dịch vụ của hãng trình duyệt. Đó là hành vi của trình duyệt, ngoài kiểm soát của ứng dụng. Giao diện chỉ bật micro khi người dùng bấm.
3. Che dữ liệu cá nhân dựa trên mẫu (email, số điện thoại, dãy số dài). Tên người hay địa chỉ trong tài liệu không được che.
4. Ảnh gửi nguyên nội dung (đã xoá metadata) khi người dùng đồng ý. Ảnh có thể chứa thông tin nhạy cảm nhìn thấy được.
5. Cảnh báo chồng lịch khi tạo bảo dưỡng chỉ là cảnh báo, chưa chặn (D-08/Q6 đang chờ chủ dự án).
