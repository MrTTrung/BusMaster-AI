# Phase 2.5 – Kiểm chứng tích hợp frontend với backend thật

Ngày kiểm thử: 2026-12-29. Commit được kiểm thử: `2da35c1` trên `feature/social-mobility-expansion`.

## 1. Kết luận

**READY WITH WARNINGS.** Frontend Phase 2 chạy đúng với backend thật ở mọi luồng đã kiểm tra. Không phát hiện lỗi P0 và không phát hiện lỗi do Phase 2 gây ra.

Có một lỗi P1 ở backend, tồn tại từ trước Phase 2: đơn thuê xe **không có giờ về** gần như không được chặn trùng xe và tài xế (F-01). Lỗi này cần chủ dự án quyết định quy tắc nghiệp vụ. Nó không cản trở việc làm giao diện ở Phase 3, nhưng nên được xử lý trước khi vận hành thật.

## 2. Môi trường

| Thành phần | Chi tiết |
|---|---|
| Git | HEAD `2da35c1`, hơn remote (`9d756af`) 9 commit chưa push. Không có tệp theo dõi nào bị sửa |
| Database ghi thử | Container tạm `bus-rls-pg`, PostgreSQL chỉ nằm trong RAM, không volume, cổng 55433, chỉ có dữ liệu giả. Revision `c4e6a8b0d2f4`, 41 policy RLS |
| Quyền database | Backend chạy bằng role runtime: không phải superuser, không bỏ qua được RLS |
| Database thật `ai_smart_bus` | Chỉ đọc: PostgreSQL từ chối mọi lệnh ghi của backend kiểm thử |
| Backend | FastAPI từ mã nguồn hiện tại, `127.0.0.1:8011`, AI tắt |
| Frontend | Bản build production, `127.0.0.1:8012`, có Content-Security-Policy như khi triển khai |
| Trình duyệt | Chrome headless; điều khiển qua DevTools |

Migration chỉ chạy trong container tạm, theo phê duyệt của chủ dự án. Sau kiểm thử, container đã bị xoá, hai tiến trình kiểm thử và Docker Desktop đã tắt như ban đầu.

**Hai điểm cần biết về môi trường**

- Khi thử đăng nhập sai trên database thật (tài khoản không tồn tại), backend định ghi một dòng `audit_logs`. PostgreSQL đã từ chối, nên **không có dòng nào được ghi**. Backend trả 500 trong trường hợp này chỉ vì đang ở chế độ chỉ đọc.
- Bật Docker Desktop làm bốn container staging tự khởi động. Chúng không được truy cập hay thay đổi, và đã dừng khi tắt Docker. `bus-g2-pg` không chạy trong suốt quá trình.

## 3. Danh sách kiểm thử

### A. Đăng nhập và phiên

| Kiểm tra | Kết quả |
|---|---|
| Đăng nhập bằng form: ADMIN, STAFF, DRIVER, CUSTOMER | PASS |
| Tải lại trang khôi phục đúng phiên và đúng công ty | PASS |
| Đăng xuất từ menu tài khoản, token bị xoá | PASS |
| Đổi tài khoản trong cùng tab: ADMIN công ty A → ADMIN công ty B → CUSTOMER | PASS |
| Phiên tự kết thúc khi hết hạn, giữ đường dẫn để quay lại | PASS |
| Token thật đã hết hạn: 401 → trang đăng nhập, chỉ một yêu cầu | PASS |
| 403 do thiếu quyền (STAFF chưa có chi nhánh): giữ phiên, nêu lý do | PASS |
| 403 do tài khoản bị khoá khi đang làm việc: kết thúc phiên; đăng nhập lại thấy lý do | PASS |
| 500 khi database từ chối kết nối: giữ phiên, có "Thử lại", không tự gửi lại | PASS |
| Tải lại trang trong lúc database hỏng, rồi khôi phục: không phải đăng nhập lại | PASS |
| Backend tắt hẳn: giữ phiên, có màn hình thử lại | PASS |
| Máy chủ treo không trả lời: dừng chờ sau khoảng 15 giây, giữ phiên | PASS |
| 503 từ backend thật | BLOCKED: xem mục 7 |

### B. Kết nối API và phân quyền

| Kiểm tra | Kết quả |
|---|---|
| 232 thao tác API; 208 thao tác cần đăng nhập đều trả 401 khi thiếu token hoặc token sai (416 lượt) | PASS |
| 14 API công khai trả 200 trên database thật | PASS |
| Bộ kiểm thử nghiệp vụ qua API: phân quyền, chi nhánh, cách ly công ty, tranh chấp ghế | PASS 61/61 |
| Toàn bộ test backend trên database tạm | PASS 935/935 |
| Giá trị snake_case/camelCase, giờ, số lượng, ghi chú tiếng Việt giữ nguyên khi ghi rồi đọc lại | PASS |
| Trang bị cấm theo vai trò: hiện "Không có quyền truy cập", không đọc dữ liệu | PASS |
| Trạng thái đang tải, trống, lỗi | PASS ở các trang đã mở |

### C. Cache TanStack Query

| Kiểm tra | Kết quả |
|---|---|
| Đổi công ty trong cùng tab: danh sách xe đọc lại, không còn xe của công ty trước | PASS |
| Chuyển giữa hai trang dùng chung danh sách: không gửi lại yêu cầu | PASS |
| Thêm xe trên giao diện: ô chọn xe cập nhật ngay | PASS |
| Xe do phiên khác thêm: hiện sau tối đa một phút, đúng thiết kế | PASS |
| Quay lại cửa sổ hoặc có mạng lại: không tự gửi yêu cầu | PASS |
| Tối đa 4 yêu cầu đọc cùng lúc, đo tại máy chủ (Dashboard gửi 17) | PASS 9/9 |

### D. Luồng nghiệp vụ trên trình duyệt (dữ liệu giả)

| Luồng | Kết quả |
|---|---|
| CUSTOMER gửi yêu cầu thuê xe; bấm đúp chỉ tạo một đơn | PASS |
| ADMIN xác nhận đơn với giá chính xác; thiếu thoả thuận thì bị chặn | PASS |
| ADMIN tạo chuyến; CUSTOMER thấy đơn đã xác nhận; DRIVER thấy chuyến | PASS |
| Trùng xe/tài xế khi đơn **có** giờ về: 409, form được giữ | PASS, kèm F-02 |
| Trùng xe/tài xế khi đơn **không có** giờ về | **FAIL (F-01)** |
| DRIVER báo sự cố, ADMIN đọc được | PASS |
| Ghi nhận thanh toán giả 1.500.000,50 không sai số; số tiền 0 bị từ chối; duyệt hoàn tiền | PASS |
| Khách vãng lai tìm chuyến, đặt ghế (390 px), tra cứu vé; sai số điện thoại thì không thấy vé | PASS |
| CUSTOMER đặt ghế đi chung; DRIVER xác nhận khách lên xe | PASS |
| Bảng tin: thích, bình luận (không chạy HTML), theo dõi nhà xe | PASS |
| Thêm xe | PASS |

### E. Hồi quy

| Kiểm tra | Kết quả |
|---|---|
| Test frontend | PASS 292/292 |
| TypeScript, ESLint, build production | PASS. 112 lỗi lint cũ vẫn được ghi nhận riêng |
| 11 trang công khai ở 320, 390, 768, 1366 px | PASS 44/44 |
| Mọi trang của bốn vai trò ở 320, 390, 768, 1366 px: tràn ngang, lỗi console, lỗi mạng | PASS |

**Các lần FAIL trong nhật ký không phải lỗi ứng dụng.** Một số bước lần đầu báo FAIL do kịch bản kiểm thử sai: chọn nhầm nút hoặc liên kết, chưa chọn trường bắt buộc, gọi sai API, đếm yêu cầu lẫn giữa hai trang, hoặc hộp thoại chưa đóng vì tab chạy nền. Từng bước đã được kiểm tra lại bằng kịch bản đã sửa, hoặc bằng dữ liệu máy chủ đã ghi. Riêng F-01 là lỗi thật.

## 4. Kết quả theo vai trò

| Vai trò | Kết quả | Phạm vi |
|---|---|---|
| Khách vãng lai | PASS | Trang công khai, đặt ghế, tra cứu |
| CUSTOMER | PASS | Thuê xe, đi chung, đơn của tôi, bảng tin |
| DRIVER | PASS | Chuyến, sự cố, xác nhận khách. Hạn chế: F-03 |
| STAFF | PASS | Mở mọi trang, phân quyền, chi nhánh. Thao tác ghi chỉ kiểm tra qua API |
| ADMIN | PASS, trừ F-01 | Đơn, chuyến, xe, thanh toán, hoàn tiền, khoá tài khoản |

## 5. API thật đã xác minh qua trình duyệt

- Phiên: `/auth/login`, `/auth/me`.
- Điều hành: `/bookings`, `/trips`, `/incidents`, `/vehicles`, `/drivers`, `/customers`.
- Tài chính: `/payments`, hoàn tiền.
- Đi chung: `/mobility/*`, gồm API công khai và tra cứu vé.
- Mạng xã hội: bảng tin, thích, bình luận, theo dõi.

## 6. Lỗi và hạn chế

Không có lỗi nào được sửa trong Phase 2.5.

### F-01 · P1 · Đơn không có giờ về gần như không được chặn trùng lịch

- **Hiện tượng:** cùng một xe và một tài xế được xếp vào hai chuyến khởi hành cách nhau một phút.
- **Tái hiện:**
  1. Tạo hai đơn thuê xe, bỏ trống giờ về, khởi hành lúc 10:19 và 10:20 ngày 28/01/2027 (giờ Việt Nam).
  2. ADMIN tạo chuyến `PLANNED` cho đơn thứ nhất với xe X, tài xế Y.
  3. Tạo chuyến cho đơn thứ hai, cũng với xe X, tài xế Y.
- **Request:** `POST /api/v1/trips` với `booking_id`, `vehicle_id`, `driver_id`, `status: "PLANNED"`.
- **Response:** chuyến thứ hai được tạo; mong đợi 409. Database có hai chuyến `5f8a4df4` và `583c9c56`, cùng xe `9b4689e1` và tài xế `4d17fe9d`.
- **Nguyên nhân:** `booking_window` trong `backend/app/services/trip_guard.py` coi đơn không có giờ về chỉ chiếm xe đúng tại thời điểm khởi hành. Giờ về lại không bắt buộc trong form đặt xe.
- **Đánh giá:** mã nguồn ghi rõ đây là cách tính có chủ ý, nhưng không tìm thấy tài liệu phê duyệt nó. Kết quả trái với AGENTS.md §5 (chặn trùng xe và tài xế). Trợ lý AI có cảnh báo về trường hợp này; form tạo chuyến thủ công thì không.
- **Hướng sửa cần chủ dự án chọn:**
  1. Bắt buộc có giờ về trước khi tạo chuyến (đề xuất: không phải tự đặt ra thời lượng).
  2. Quy định thời lượng mặc định.
  3. Chỉ thêm cảnh báo trong form tạo chuyến. Cách này không ngăn được trùng lịch.

### F-02 · P2 · Thông báo trùng lịch khó đọc và dễ hiểu sai giờ

- **Tái hiện:** tạo chuyến cho đơn có giờ về trùng với chuyến đã có. `POST /api/v1/trips` trả 409, đúng quy tắc.
- **Response:** "Trùng giờ: Xe STGFD80C82 và tài xế đã có chuyến e7d1bdab-… từ 2027-02-08T19:22:58.306000+00:00 đến …".
- **Vấn đề:** giờ hiển thị theo UTC, lệch 7 giờ so với giờ Việt Nam trên cùng màn hình, kèm mã chuyến dài.
- **Hướng sửa:** backend định dạng theo giờ Việt Nam và rút gọn mã chuyến (`_fmt` trong `trip_guard.py`).
- **Ảnh:** `admin-trip-conflict-409.png`.

### Hạn chế đã biết từ trước

| Mã | Mức | Nội dung |
|---|---|---|
| F-03 | P2 | DRIVER không thấy điểm đón và lịch trình nếu STAFF chưa nhập điểm dừng. Đang chờ quyết định P-08/D-14 |
| F-04 | P2 | SMV-9 (backend chịu nhiều yêu cầu đồng thời) chưa sửa; giới hạn 4 yêu cầu của frontend chỉ giảm tải |
| F-05 | P3 | Nút "Hỏi" ở Copilot thiếu tên cho trình đọc màn hình |
| F-06 | P3 | `npm audit` báo một lỗi mức trung bình ở `postcss-selector-parser` |
| F-07 | P3 | 112 lỗi lint cũ trong 53 tệp |

## 7. Phần chưa xác minh

| Nội dung | Lý do |
|---|---|
| 503 từ backend thật | Khi database hỏng, backend trả 500 chứ không phải 503; chưa tạo được 503 thật |
| Nhiều yêu cầu cùng nhận 401 một lúc | Trên trình duyệt chỉ quan sát được một 401 vì phiên được kiểm tra trước |
| Đăng nhập và ghi dữ liệu trên database thật | Không được phép ghi |
| Staging | Ngoài phạm vi; image staging chưa có mã Phase 2 |
| Câu trả lời của AI | AI tắt để tránh gọi dịch vụ trả phí |
| Chia sẻ vị trí từ trình duyệt | Không giả lập GPS; chỉ kiểm tra quy tắc vị trí qua API |
| Thao tác ghi của STAFF, chi phí xe, bài viết trên giao diện | Chỉ kiểm tra qua API |
| Firefox, Safari, điện thoại thật, trình đọc màn hình | Chỉ dùng Chrome headless |

## 8. Bằng chứng

Ảnh nằm trong `docs/frontend-redesign/phase2.5-screenshots/`. Thư mục này chỉ có trên máy, chưa commit vì phạm vi chỉ cho phép commit báo cáo.

| Ảnh | Nội dung |
|---|---|
| `ADMIN-dashboard-1366.png` | Dashboard với dữ liệu từ backend thật |
| `mobile-390.png` | Sáu màn hình ở 390 px |
| `admin-trip-conflict-409.png` | 409 thật khi trùng lịch (F-02) |
| `staff-no-branch-403.png` | 403 thật, vẫn giữ phiên |
| `login-locked.png` | Tài khoản bị khoá |
| `db-down-bookings.png` | Lỗi 500 khi database hỏng |

## 9. Điều kiện trước Phase 3

1. Chủ dự án phê duyệt bắt đầu Phase 3.
2. Chủ dự án chọn hướng xử lý F-01. Có thể làm song song với Phase 3, nhưng phải xong trước khi vận hành thật.
3. Quyết định có sửa F-02 cùng lúc hay không, vì cùng nằm trong một tệp backend.
4. Nên push các commit đang chờ để có bản sao trên remote, khi được phê duyệt.
