# AI Voice & Multimodal Test Report (TASK 24)

- Ngày: 2026-12-23 · nhánh `feature/frontend-integration`
- DB kiểm thử: `ai_smart_bus_test`. Không ghi vào DB dev.
- AI: **mọi test dùng fake provider**. Pytest chạy với `AI_PROVIDER=disabled` cùng fixture `_isolate_ai`. E2E dùng backend thật với `dependency_overrides[get_llm_client]` là fake cố định. Không có lời gọi Gemini thật, không dùng API key thật.

## 1. Backend (pytest)

### Toàn bộ suite

| Thời điểm | Pass | Skip | Fail |
|---|---|---|---|
| Trước TASK 24 (`570f547`) | 465 | 2 | 0 |
| Sau Giai đoạn 9 (`05cfba9`) | **535** | 2 | **0** |

Hai test skip có từ trước, không thuộc TASK 24.

### Test mới (70)

| File | Số test | Nội dung chính |
|---|---|---|
| `test_ai_voice.py` | 16 | WAV mono 16-bit 8–48 kHz; header không giấu được âm thanh thừa; > 60 s → 413 trước khi gọi provider; < 0,3 s → 400; STT máy chủ mặc định tắt (503) và không gọi provider; văn bản trả về để sửa, không gửi tiếp; provider không hỗ trợ âm thanh → 501; capabilities theo vai trò; request Gemini đặt âm thanh inline, văn bản cuối |
| `test_ai_documents.py` | 18 | TXT/CSV/XLSX/DOCX/PDF đọc cục bộ có vị trí (dòng, sheet, đoạn, trang); thống kê CSV tính cục bộ; ảnh mất metadata; file sai định dạng, macro, ENTITY, PDF mã hoá, zip bomb bị từ chối; giới hạn trang; PDF scan; riêng tư theo người và vai trò; giới hạn 5 file và hết hạn; **không có đồng ý thì không gọi AI**; che dữ liệu cá nhân; trích dẫn được kiểm; chèn lệnh trong file nằm trong `<document>`; tài liệu lớn chỉ gửi đoạn liên quan; so sánh 2 file; timeout và JSON hỏng; chỉ staff |
| `test_ai_writing.py` | 7 | Đổi tên giả và khôi phục; provider không thấy email/số điện thoại; cảnh báo chính sách và số bịa; dịch và giọng văn; văn bản không thoát khỏi thẻ; RBAC; bản nháp hỏng → 502 |
| `test_ai_copilot.py` | 15 | Registry không có công cụ cấm; mô hình chỉ thấy mã; lượt sau hiểu mã lượt trước; công cụ lạ, sai vai trò, sai tham số bị loại; khách chỉ thấy đơn của mình; tài xế chỉ thấy chuyến của mình; clarify chỉ 1 lời gọi; yêu cầu cấm bị từ chối; chèn lệnh; lỗi an toàn cho khách; 409 khi gửi chồng; rate limit trước mọi lời gọi AI |
| `test_ai_copilot_actions.py` | 7 | WRITE chỉ chuẩn bị, xác nhận ghi đúng 1 lần kèm audit; chỉ chủ sở hữu; huỷ hoặc hết hạn không ghi; tài xế không chuẩn bị được cho chuyến người khác; kiểm tra lại dữ liệu khi xác nhận; cảnh báo trùng chuyến khi bảo dưỡng, kiểm tra lại vai trò; khách không có công cụ WRITE |
| `test_ai_copilot_conversation.py` | 7 | Khôi phục nhiều lượt; cách ly giữa tài khoản và vai trò; xoá và hết hạn; giới hạn lượt và cửa sổ ngữ cảnh; giới hạn 5 cuộc; ngữ cảnh trang chỉ là gợi ý; lịch sử chỉ lưu văn bản |

Lệnh: `python -m pytest tests -q` (DATABASE_URL trỏ tới `ai_smart_bus_test`, `AI_PROVIDER=disabled`). Kết quả: `535 passed, 2 skipped in 34.74s`.

## 2. Frontend

| Kiểm tra | Kết quả |
|---|---|
| `npx tsc --noEmit` | pass (sau Giai đoạn 2, 3, 9 và sửa CSS cuối) |
| `npm run build` | pass (`CopilotPage` 61,7 kB, gzip 19,5 kB, tải lười theo route) |
| Hàm thuần `tts.ts` / `stt.ts` (biên dịch riêng, chạy bằng Node) | pass: lọc văn bản trước khi đọc (bỏ JSON, code, UUID, URL, mã HTTP, định danh `snake_case`, markdown), chia câu ≤ 200 ký tự, nhận diện ngôn ngữ vi/en/ko, mã hoá WAV 16 kHz, giảm tần số lấy mẫu |
| ESLint | dự án không có cấu hình ESLint, nên không chạy |

## 3. E2E trên trình duyệt (Chrome headless, giao thức DevTools)

Môi trường:
- backend thật trên DB test với LLM giả (cổng 8001);
- Vite (cổng 3001).

Không tự động hoá được micro hay loa thật, nên `SpeechRecognition` và `speechSynthesis` được thay bằng bản giả có điều khiển, nạp trước khi trang chạy. Có các chế độ:
- cho phép;
- từ chối quyền;
- trình duyệt không hỗ trợ;
- không có TTS.

Kết quả: **50/50 pass**, chạy 2 lần (lần sau đã gồm bản sửa CSS mã tham chiếu).

| Nhóm | Kiểm tra |
|---|---|
| ADMIN | vào `/admin/copilot`, có mục menu, 3 tab, không có chatbot nổi; micro tắt cho tới khi bấm; trạng thái "Đang nghe"; hiện chữ đang nhận diện; văn bản cuối vào ô nhập; **không tự gửi** (0 lời gọi `copilot_plan`); gửi xong có bảng dữ liệu và mã DH-xx; mã được giải thích; không tự đọc khi chưa bật |
| Đọc câu trả lời | trạng thái "Đang đọc câu trả lời"; văn bản đọc không chứa JSON, UUID hay URL; tạm dừng, tiếp tục; **dừng khi đang đọc** |
| Công cụ | xung đột lịch (READ); "Hủy đơn DH-01" bị loại (`cancel_booking` không tồn tại), không có hành động chờ |
| WRITE | tạo bảo dưỡng theo biển số thành bản xem trước, kèm câu "Chưa có dữ liệu nào được ghi"; backend liệt kê 1 hành động PENDING; hộp thoại xác nhận; **bấm đôi** vẫn chỉ ghi 1 lần; kết quả là bản ghi thật; xác nhận lần 2 qua API → `already_executed: true` |
| Soạn thảo | bản nháp trong hội thoại mở sang tab Soạn thảo, sửa được; tab có micro |
| Dừng | nút Dừng huỷ request đang chạy ("Đã dừng yêu cầu") |
| Hội thoại | được giữ phía máy chủ |
| Tài liệu | tải CSV; báo có thông tin cá nhân; nút Phân tích khoá khi chưa đồng ý; có câu trả lời kèm trích dẫn; ô đồng ý tự bỏ chọn sau câu hỏi |
| Responsive | 390 px: không tràn ngang (admin, tài xế) |
| Trình duyệt | từ chối micro thì báo lỗi, ô nhập vẫn trống; không hỗ trợ nhận diện thì báo "không hỗ trợ nhận diện giọng nói"; không có TTS thì báo và ẩn nút Đọc |
| DRIVER | liên kết trên header; không có tab Tài liệu hay Soạn thảo; thấy chuyến của mình (CH-xx); báo sự cố thành bản xem trước, xác nhận thì ghi; API tài liệu → 403 |
| CUSTOMER | liên kết menu; không có tab; thấy đơn của mình; yêu cầu huỷ đơn bị loại; API soạn thảo → 403 |
| Chung | không có lỗi console |

Hồi quy E2E sau TASK 24:

| Bộ | Kết quả |
|---|---|
| TASK 20 (`drive.mjs`, đặt chuyến, trợ lý khách) | 24/24 |
| TASK 23 (`t23_drive.mjs`, Copilot vận hành, phân tích) | 28/28 |

Dữ liệu E2E đã được dọn (người dùng, đơn, xe, chuyến, bảo dưỡng, sự cố tạo trong E2E). Các tiến trình đã dừng, cổng 8001, 3001 và 9335 đã trống.

## 4. Hỗ trợ trình duyệt

| Tính năng | Chrome / Edge (desktop, Android) | Safari (macOS, iOS ≥ 14.5) | Firefox |
|---|---|---|---|
| Nói (Web Speech `SpeechRecognition`) | có | có (`webkitSpeechRecognition`) | **không**: hiện "Trình duyệt này không hỗ trợ nhận diện giọng nói. Vui lòng gõ nội dung." (STT máy chủ đang tắt) |
| Đọc (`speechSynthesis`) | có | có | có |
| Tải tài liệu, soạn thảo | có | có | có |

Bảng trên dựa trên API chuẩn của trình duyệt. Trong phiên này chỉ chạy tự động trên Chrome headless với bản giả. **Chưa thử trên thiết bị thật** (micro thật, Safari, iOS, Firefox). Đây là việc cần làm khi nghiệm thu.

## 5. Chưa kiểm được

- Chất lượng nhận diện tiếng Việt, Anh, Hàn của trình duyệt thật và giọng đọc có sẵn trên từng máy.
- STT phía máy chủ với Gemini thật (đã test bằng fake, tính năng mặc định tắt).
- Chất lượng câu trả lời của Gemini thật cho kế hoạch công cụ, tài liệu và soạn thảo. Mọi kiểm thử dùng fake cố định, theo yêu cầu không gọi Gemini thật.
