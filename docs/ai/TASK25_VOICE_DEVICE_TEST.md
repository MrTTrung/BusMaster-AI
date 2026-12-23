# TASK 25: Kiểm thử giọng nói trên thiết bị thật

Ngày: 2026-12-23. Nhánh `feature/frontend-integration`.

## Trạng thái chung: NOT TESTED (thiết bị thật)

Người kiểm thử tự động (Claude) không nói được vào micro và không nghe được loa. Vì vậy chưa có mục nào trên thiết bị thật được báo PASS.

Chủ dự án quyết định (2026-12-23): **tự kiểm thử theo checklist bên dưới**. Mỗi mục giữ trạng thái NOT TESTED cho đến khi chủ dự án điền kết quả.

Những gì đã kiểm chứng, nhưng **chỉ bằng mock** (micro và loa giả trong Chrome headless), gồm 50/50 E2E TASK 24 và 38/38 E2E UI TASK 25:

| Mục | Cách kiểm chứng | Kết quả |
|---|---|---|
| Micro chỉ bật khi bấm "Nói" | mock | PASS (chỉ mock) |
| Lời nói không tự gửi, chỉ chép vào ô nhập | mock | PASS (chỉ mock) |
| Từ chối quyền micro: có thông báo, ô nhập rỗng | mock | PASS (chỉ mock) |
| Trình duyệt không hỗ trợ: có thông báo khi bấm "Nói" | mock | PASS (chỉ mock) |
| Không có giọng đọc: ẩn nút Đọc, có thông báo | mock | PASS (chỉ mock) |
| Đọc, tạm dừng, dừng giữa chừng | mock | PASS (chỉ mock) |
| Không đọc JSON, UUID, URL | mock | PASS (chỉ mock) |
| Chuyển trang khi đang nghe: nhận diện bị huỷ | mock (TASK 25) | PASS (chỉ mock) |
| Chuyển trang khi đang đọc: giọng đọc dừng | mock (TASK 25) | PASS (chỉ mock) |
| Reduced motion: không có hiệu ứng chạy | Chrome giả lập media (TASK 25) | PASS (chỉ giả lập) |

Nhận diện giọng nói phía máy chủ (Gemini) **đang tắt** (`AI_VOICE_SERVER_STT_ENABLED=false`). Nó không thuộc phạm vi ngân sách Gemini đã duyệt cho TASK 25, nên ở trạng thái **BLOCKED**.

## Chuẩn bị

1. Chạy ứng dụng bằng `start.ps1`, hoặc chạy backend và frontend như thường lệ.
2. Đăng nhập tài khoản ADMIN hoặc STAFF, mở **Trợ lý đa năng** (`/admin/copilot`).
3. Trình duyệt chỉ cho dùng micro trên `localhost` / `127.0.0.1` hoặc HTTPS. Điện thoại truy cập qua IP LAN là **không an toàn** (HTTP), nên trình duyệt sẽ chặn micro. Khi thử trên điện thoại, cần HTTPS hoặc một đường hầm HTTPS do chủ dự án tự chọn. TASK 25 không cài thêm gì cho việc này.
4. Không có dữ liệu âm thanh nào được lưu. Có thể kiểm tra bằng DevTools → Network khi nói: không có request tải âm thanh lên, vì server STT đang tắt.

## Checklist

Điền: PASS / FAIL / PARTIAL / NOT TESTED, kèm ghi chú. Thời gian đo bằng đồng hồ: từ lúc ngừng nói đến lúc chữ xuất hiện đầy đủ.

### A. Quyền micro

| # | Bước | Kỳ vọng | Chrome | Edge | Safari | Android | iOS |
|---|---|---|---|---|---|---|---|
| A1 | Mở trang, chưa bấm gì | Không có biểu tượng micro đang ghi trên tab hoặc thanh địa chỉ | NOT TESTED | NOT TESTED | NOT TESTED | NOT TESTED | NOT TESTED |
| A2 | Bấm "Nói" lần đầu → Cho phép | Trạng thái "Đang nghe", bộ đếm giây chạy | NOT TESTED | NOT TESTED | NOT TESTED | NOT TESTED | NOT TESTED |
| A3 | Xoá quyền site → bấm "Nói" → Chặn | Thông báo về quyền micro; ô nhập không đổi | NOT TESTED | NOT TESTED | NOT TESTED | NOT TESTED | NOT TESTED |
| A4 | Rút hoặc tắt micro (không có thiết bị) → bấm "Nói" | Thông báo không tìm thấy micro, không treo | NOT TESTED | NOT TESTED | NOT TESTED | NOT TESTED | NOT TESTED |
| A5 | Firefox → bấm "Nói" | Thông báo "Trình duyệt này không hỗ trợ nhận diện giọng nói" | NOT TESTED (Firefox) | – | – | – | – |

### B. Nhận diện

| # | Bước | Kỳ vọng | Chrome | Edge | Safari | Android | iOS |
|---|---|---|---|---|---|---|---|
| B1 | Phòng yên tĩnh, tiếng Việt: "Có bao nhiêu đơn đang chờ xử lý" | Chữ đúng, có dấu, nằm trong ô nhập, **không tự gửi** | NOT TESTED | NOT TESTED | NOT TESTED | NOT TESTED | NOT TESTED |
| B2 | Có tiếng ồn (nhạc hoặc quạt), cùng câu | Ghi số từ sai; không gửi tự động | NOT TESTED | NOT TESTED | NOT TESTED | NOT TESTED | NOT TESTED |
| B3 | Chọn English: "Show pending bookings for tomorrow" | Chữ tiếng Anh đúng | NOT TESTED | NOT TESTED | NOT TESTED | NOT TESTED | NOT TESTED |
| B4 | Chọn 한국어: "오늘 운행 일정 보여줘" | Chữ tiếng Hàn đúng | NOT TESTED | NOT TESTED | NOT TESTED | NOT TESTED | NOT TESTED |
| B5 | Biển số và mã: "xe năm mươi mốt bê một hai ba bốn năm" | Ghi lại cách hiển thị; người dùng sửa được trước khi gửi | NOT TESTED | NOT TESTED | NOT TESTED | NOT TESTED | NOT TESTED |
| B6 | Thời gian nhận diện (giây) | Ghi số đo | NOT TESTED | NOT TESTED | NOT TESTED | NOT TESTED | NOT TESTED |

### C. Điều khiển ghi âm

| # | Bước | Kỳ vọng | Chrome | Edge | Safari | Android | iOS |
|---|---|---|---|---|---|---|---|
| C1 | Đang nói → "Tạm dừng" → "Nghe tiếp" | Văn bản trước được giữ, nghe tiếp nối vào | NOT TESTED | NOT TESTED | NOT TESTED | NOT TESTED | NOT TESTED |
| C2 | Đang nghe → "Dừng nghe" | Micro tắt (biểu tượng trình duyệt biến mất) | NOT TESTED | NOT TESTED | NOT TESTED | NOT TESTED | NOT TESTED |
| C3 | Đang nghe → nút "Dừng" chung | Micro tắt, không gửi gì | NOT TESTED | NOT TESTED | NOT TESTED | NOT TESTED | NOT TESTED |
| C4 | Nói liên tục quá 60 giây | Tự dừng ở 60 giây, có thông báo giới hạn | NOT TESTED | NOT TESTED | NOT TESTED | NOT TESTED | NOT TESTED |
| C5 | Đang nghe → bấm menu sang Dashboard | Micro tắt ngay (biểu tượng ghi biến mất) | NOT TESTED | NOT TESTED | NOT TESTED | NOT TESTED | NOT TESTED |
| C6 | Đang nghe → chuyển sang tab khác hoặc khoá màn hình điện thoại | Ghi lại hành vi; không được ghi âm nền | NOT TESTED | NOT TESTED | NOT TESTED | NOT TESTED | NOT TESTED |

### D. Đọc câu trả lời (TTS)

| # | Bước | Kỳ vọng | Chrome | Edge | Safari | Android | iOS |
|---|---|---|---|---|---|---|---|
| D1 | Hỏi "Cho xem đơn chờ xử lý" → bấm "Đọc" | Giọng tiếng Việt; đọc câu trả lời, không đọc mã UUID, JSON hay URL | NOT TESTED | NOT TESTED | NOT TESTED | NOT TESTED | NOT TESTED |
| D2 | Đổi tốc độ 0.8× và 1.5×, đổi giọng | Có hiệu lực ở lần đọc kế tiếp; được giữ sau khi tải lại trang | NOT TESTED | NOT TESTED | NOT TESTED | NOT TESTED | NOT TESTED |
| D3 | Đang đọc → "Tạm dừng" → "Tiếp tục" | Đọc tiếp từ chỗ dừng (Chrome có lỗi đã biết với câu dài) | NOT TESTED | NOT TESTED | NOT TESTED | NOT TESTED | NOT TESTED |
| D4 | Đang đọc → "Dừng" | Im lặng ngay | NOT TESTED | NOT TESTED | NOT TESTED | NOT TESTED | NOT TESTED |
| D5 | Đang đọc → chuyển trang | Im lặng ngay | NOT TESTED | NOT TESTED | NOT TESTED | NOT TESTED | NOT TESTED |
| D6 | Máy không có giọng tiếng Việt | Ghi lại giọng được dùng và có thông báo hay không | NOT TESTED | NOT TESTED | NOT TESTED | NOT TESTED | NOT TESTED |
| D7 | "Tự đọc khi tôi hỏi bằng giọng nói" tắt (mặc định) → hỏi bằng giọng nói | Không tự đọc | NOT TESTED | NOT TESTED | NOT TESTED | NOT TESTED | NOT TESTED |
| D8 | Thời gian từ bấm "Đọc" đến khi có tiếng (giây) | Ghi số đo | NOT TESTED | NOT TESTED | NOT TESTED | NOT TESTED | NOT TESTED |

### E. Trợ năng

| # | Bước | Kỳ vọng | Kết quả |
|---|---|---|---|
| E1 | Windows: bật "Hiệu ứng hoạt ảnh" = tắt → mở trang khi đang xử lý | Biểu tượng không quay hay nhấp nháy | NOT TESTED (thật); PASS bằng giả lập |
| E2 | Trình đọc màn hình (NVDA / VoiceOver) đọc nút "Bật micro để nói" và trạng thái | Có nhãn rõ ràng | NOT TESTED |

## Cách báo kết quả

Ghi trực tiếp vào bảng trên, hoặc gửi lại kết quả để cập nhật vào `TASK25_ACCEPTANCE_REPORT.md`.

Lỗi P0/P1 (ví dụ: micro bật khi chưa bấm, lời nói tự gửi, vẫn ghi âm sau khi chuyển trang) phải được sửa trước khi nghiệm thu.
