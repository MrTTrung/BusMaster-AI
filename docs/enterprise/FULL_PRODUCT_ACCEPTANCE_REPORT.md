# Báo cáo nghiệm thu sản phẩm (Staging)

Ngày 2026-12-25.

**Phiên bản kiểm:** nhánh `integration/full-product`.
- Code chạy trên staging: `2495434`, image build từ nhánh này lúc kiểm.
- Commit cuối `863317e` chỉ xoá hai trường kiểu TypeScript không dùng tới, không đổi hành vi.

**Môi trường:** staging cục bộ `ai-smart-bus-staging`.
- Nginx HTTPS → FastAPI (`APP_ENV=production`, `DEPLOYMENT_ENVIRONMENT=staging`, role runtime `bus_app_staging`) → PostgreSQL 18 với FORCE RLS.
- AI tắt (`AI_PROVIDER=disabled`).
- Trang công khai phục vụ tổ chức demo `demo-busmaster`.

**Kết luận: STAGING ACCEPTANCE ĐẠT CÓ ĐIỀU KIỆN.**

Các chức năng đã có quy tắc được duyệt đều hoạt động đúng xuyên suốt. Không phát hiện rò rỉ dữ liệu giữa công ty hay chi nhánh, không overbooking. Phần phụ thuộc quyết định nghiệp vụ còn mở bị khoá đúng chỗ (mục 4).

**Đây không phải PRODUCTION READY.** Chưa có máy chủ thật, chưa migrate database thật, chưa có giám sát (`PRODUCTION_READINESS_GAP.md`).

Phân loại: **PASS** · **BLOCKED-BD** (chờ quyết định nghiệp vụ) · **BLOCKED-INFRA** (chờ hạ tầng) · **NEEDS APPROVAL** · **FAILED**.

## 1. Kết quả kiểm thử

| Bộ | Kết quả | Chạy ở đâu |
|---|---|---|
| Backend pytest | **817 passed**, 0 failed | Container PostgreSQL cô lập, role runtime `bus_app_test` (không superuser, không BYPASSRLS) |
| Frontend vitest | **65 passed** (17 tệp) | Máy phát triển |
| TypeScript `tsc --noEmit` | Sạch | |
| `vite build` | Đạt | |
| `check_deploy_config.py` | **63 PASS**, 0 FAIL | Tĩnh |
| `check_prod_env.py` | Đạt; báo lỗi đúng khi `PUBLIC_ORGANIZATION_CODE` khác `default` ngoài staging | Tĩnh |
| Migration | 1 head `d3e5f7a9b1c4`; trống → head; head → base → head (không còn enum sót); từng bước 21/21; `schema_audit` 0 lỗi, 24 cảnh báo index | Database tạm trong container cô lập (đã xoá) |
| `schema_audit` trên staging | 0 lỗi, 24 cảnh báo (cùng danh sách) | Staging |
| Smoke proxy/HTTPS/bảo mật | **36/36** | Staging |
| E2E API nghiệp vụ | **61/61** | Staging, công ty thật thử nghiệm (`default`, `stgb`) |
| E2E trình duyệt | **52/52** | Staging, Chrome headless, desktop 1440 và mobile 390 |
| Kiểm DEMO theo vai trò | **46/46** | Staging, tổ chức `demo-busmaster` |
| Sao lưu và khôi phục | Đạt: 35 bảng, số dòng khớp, revision khớp; database tạm đã xoá | Staging |

Hai bộ E2E API và trình duyệt cần trang công khai là công ty `default` (khách đăng ký công khai rồi đặt vé). Khi chạy, đặt tạm `PUBLIC_ORGANIZATION_CODE=default`, chạy xong đặt lại `demo-busmaster` (đúng quy trình `STAGING.md`). Dữ liệu DEMO không đổi: lệnh `report` trước và sau cho cùng số liệu.

## 2. Nghiệm thu theo module

| # | Module | Chức năng | Kết quả | Bằng chứng |
|---|---|---|---|---|
| 1 | Enterprise Core | Cách ly công ty (API và RLS) | PASS | E2E API: công ty B đọc/sửa dữ liệu công ty A → 404 cả 7 trường hợp; pytest RLS bằng role runtime; runtime không tắt được FORCE RLS |
| | | ADMIN toàn công ty, STAFF chỉ chi nhánh mình | PASS | E2E API; DEMO: STAFF Hà Nội không thấy tuyến TP.HCM và ngược lại |
| | | DRIVER chỉ chuyến của mình, CUSTOMER chỉ dữ liệu của mình | PASS | E2E API, trình duyệt, DEMO |
| 2 | Transportation (Charter) | Đơn thuê nguyên xe, chuyến, lịch, chống trùng xe/tài xế | PASS | pytest (xung đột lịch), E2E API Charter |
| | | Giá: nhân viên nhập giá chốt từng đơn | PASS | Không có công thức tự động |
| | | Công thức giá Charter | BLOCKED-BD (D-06) | Không tự đặt |
| 3 | Shared Ride | Chỉ đón/trả ở điểm đã duyệt; điểm bị thu hồi thì chặn | PASS | E2E API (điểm thu hồi, `STOP_NOT_APPROVED`) |
| | | Đặt ghế, chống overbooking, không trùng ghế | PASS | E2E API: đặt song song vượt số ghế bị từ chối; pytest SM-I đồng thời |
| | | Giá theo chặng (nhập từng cặp điểm) | PASS | E2E API, DEMO |
| | | Lên/xuống xe, tài xế điều khiển trạng thái, vị trí thật | PASS | E2E API (GPS cũ/trực tiếp), trình duyệt ("Đã xuống xe") |
| | | Thanh toán vé đi chung, cổng thanh toán | BLOCKED-BD (SM-Q3, P-05) | Không giả lập thanh toán |
| | | Charter và Shared Ride song song | PASS | pytest `test_charter_and_shared_ride_block_each_other`: xe/tài xế bận ở loại này thì không xếp được ở loại kia; dashboard đếm riêng hai loại |
| 4 | Fleet | Xe, tài xế, hồ sơ | PASS | E2E, DEMO |
| | | Giấy tờ xe, cảnh báo 30/15/7/1 ngày và quá hạn, xác minh bởi ADMIN | PASS | pytest SM-D1; DEMO (5 giấy tờ chờ xác minh) |
| | | File scan giấy tờ, ảnh xe | BLOCKED-BD (Q-04) | Không tự chọn nơi lưu |
| | | Bảo dưỡng, sự cố, lịch sử, nhật ký | PASS | pytest; DEMO (1 lịch bảo dưỡng) |
| 5 | Booking và khách hàng | Tìm chuyến, xem tuyến/điểm, số ghế còn, đặt, theo dõi, lịch sử, hồ sơ | PASS | Trình duyệt: khách đặt ghế, "Vé của tôi"; DEMO: hồ sơ khách |
| | | Huỷ vé | PASS một phần: nhân viên huỷ; khách tự huỷ theo hạn do ADMIN đặt (mặc định tắt) | Hạn mặc định chờ D-11 |
| | | Chính sách huỷ/hoàn tiền, đặt cọc | BLOCKED-BD (D-11, SM-Q2, P-06/07) | Không tự hoàn tiền |
| | | Mã đặt chỗ cho khách | BLOCKED-BD (SM-Q7, D-05) | Dùng mã định danh |
| | | Thông báo SMS/email/push | BLOCKED-BD (Q-05) | Trạng thái xem trong ứng dụng |
| 6 | Payment, Refund (Charter) | Ghi nhận thanh toán, yêu cầu hoàn tiền (không vượt số còn được hoàn) | PASS (ghi nhận thủ công) | pytest |
| | | Thanh toán trực tuyến | BLOCKED-BD (P-05) và BLOCKED-INFRA | |
| 7 | ERP | Chi phí xe (nhiên liệu, cầu đường, khác), huỷ có lý do, tổng hợp theo xe | PASS | E2E API, DEMO |
| | | Chi phí theo chuyến | PASS | ERP-1 |
| | | Doanh thu, lợi nhuận chuyến | BLOCKED-BD (ERP-Q5) | Dashboard ghi rõ "chưa hiển thị doanh thu" |
| | | Quyền tài chính | PASS | STAFF không vào được màn hình chỉ dành cho ADMIN (E2E trình duyệt) |
| 8 | BusMaster Journal | Viết, gửi duyệt, duyệt, công khai, danh mục, đánh dấu | PASS | E2E API, DEMO (6 bài công khai, hàng chờ duyệt trống) |
| 9 | Showcase, đánh giá | Hồ sơ xe/tài xế qua duyệt; không lộ biển số, GPLX, liên hệ | PASS | Trình duyệt, DEMO |
| | | Đánh giá chỉ sau chuyến hoàn thành có vé; chống đánh giá trùng | PASS | pytest SM-E2 (`REVIEW_EXISTS`) |
| | | Ảnh | BLOCKED-BD (Q-04) | |
| 10 | AI | Trợ lý đặt xe, copilot vận hành, phân tích (phần quy tắc chạy không cần LLM) | PASS | pytest; staging chạy với AI tắt, trang vẫn dùng được |
| | | Gọi LLM trả phí | NEEDS APPROVAL | Không gọi khi chưa duyệt |
| | | AI chỉ đề xuất, không tự sửa lịch, huỷ đơn hay duyệt thanh toán | PASS | pytest (thao tác ghi cần xác nhận) |
| 11 | SM-K | Seed Journal, import CSV, tổ chức demo bị chặn giao dịch, biểu ngữ DEMO | PASS | E2E; đặt vé trong `demo-busmaster` → 409 `DEMO_NOT_BOOKABLE` |
| 12 | Staging, triển khai | Stack staging, kiểm cấu hình, sao lưu/khôi phục, rollback image | PASS (cục bộ) | Mục 1; image cũ giữ ở tag `staging-prev` |
| | | Máy chủ thật, tên miền, chứng chỉ | BLOCKED-INFRA | |

## 3. Nghiệm thu theo vai trò (giao diện)

| Vai trò | Kiểm | Kết quả |
|---|---|---|
| Khách vãng lai | Trang chủ, đội xe, tài xế, Journal, tìm chuyến; biểu ngữ DEMO; mobile không cuộn ngang | PASS |
| CUSTOMER | Đăng ký, đăng nhập, hồ sơ, đặt ghế, "Vé của tôi", đơn thuê xe | PASS (công ty thật thử nghiệm); trong demo chỉ xem được, đặt vé bị chặn đúng |
| DRIVER | Chuyến được giao, danh sách khách, lên/xuống xe; không thấy chuyến hay GPLX của tài xế khác | PASS |
| STAFF | Chỉ chi nhánh mình; không vào màn hình người dùng | PASS |
| ADMIN | 17 màn hình quản trị không lỗi; dashboard đúng số liệu (Charter và Shared Ride riêng); loading/empty/error; lỗi tiếng Việt | PASS |

Chung: không có lỗi 5xx, lỗi JavaScript hay vi phạm CSP trong các lần chạy. Lỗi 401/403/404/409/422/429 hiển thị tiếng Việt. Không có dữ liệu mock trong luồng đã có API (đã xoá hai trường cũ cuối cùng).

## 4. Quyết định còn thiếu: phần bị khoá và phần vẫn chạy

| Quyết định | Module ảnh hưởng | Vẫn hoạt động | BLOCKED | Doanh nghiệp cần cung cấp |
|---|---|---|---|---|
| Q-04 Lưu tệp | Fleet, Showcase, Journal, hoá đơn ERP | Giấy tờ dạng thông tin (số, ngày, hạn, xác minh), hồ sơ chữ, bài viết chữ | Ảnh xe, file scan giấy tờ, ảnh bài viết, hoá đơn | Nơi lưu (máy chủ, dịch vụ nào, chi phí), thời hạn giữ |
| D-06 / SM-Q1 / P-02 Giá | Charter, Shared Ride | Charter: nhân viên nhập giá chốt từng đơn. Shared Ride: bảng giá từng cặp điểm do ADMIN nhập | Công thức giá tự động, giảm giá, thân thiết | Bảng giá hoặc công thức |
| D-11 / SM-Q2 / P-06 / P-07 Huỷ, hoàn tiền, đặt cọc | Booking, Payment, ERP | Nhân viên huỷ; khách tự huỷ theo hạn ADMIN đặt; ghi nhận hoàn tiền thủ công | Hoàn tiền tự động, phí huỷ, đặt cọc | Chính sách huỷ/hoàn theo thời điểm |
| SM-Q3 / P-05 Thanh toán | Shared Ride, Charter | Ghi nhận thanh toán Charter | Thu tiền vé đi chung, cổng thanh toán | Cổng thanh toán, hợp đồng |
| ERP-Q5 Doanh thu chuyến | ERP, dashboard | Chi phí xe, chi phí chuyến, thống kê đơn | Doanh thu, lợi nhuận chuyến | Định nghĩa doanh thu (giá đơn hay tiền đã thu; vé huỷ, vắng mặt) |
| Q-05 GPS thiết bị, SMS/email/push | Smart Mobility, thông báo | Vị trí do ứng dụng tài xế gửi; trạng thái trong ứng dụng | Thiết bị GPS, tin nhắn, thông báo đẩy | Nhà cung cấp, chi phí |
| SM-Q7 / D-05 Mã đặt chỗ | Booking | Mã định danh nội bộ | Mã đặt chỗ ngắn cho khách | Định dạng mã |
| SM-Q12 Chi nhánh cho Charter | Charter, phạm vi STAFF | Charter theo công ty | Phân Charter theo chi nhánh | Quy tắc gán |
| P-03 Hotline/Zalo | Trang công khai | Ẩn khi chưa cấu hình | — | Số hotline, Zalo |
| SM-Q9/10/11 (giả định đang dùng) | Giấy tờ, đánh giá, Journal | Chạy theo giả định đã ghi | — | Xác nhận giả định |
| T21-O2/O3/O4 | Tài khoản | Đăng ký, đăng nhập, đổi mật khẩu | Xác minh email/SĐT, quên mật khẩu tự phục vụ, thu hồi phiên | Chọn kênh xác minh (gắn Q-05) |

## 5. Vấn đề phát hiện và đã sửa trong đợt này

| # | Vấn đề | Sửa |
|---|---|---|
| 1 | Lỗi 401/403/404/429 hiển thị tiếng Anh ("Vehicle not found", "Insufficient permissions") | `a25cc36`: cùng khuôn `code` + `message` tiếng Việt như 409/422; `detail` giữ nguyên |
| 2 | Dashboard chỉ đếm chuyến Charter: chuyến đi chung đang chạy hiện là 0 | `4aac5b8`: thêm hàng chỉ số Shared Ride, đếm riêng |
| 3 | Test AI so prompt chập chờn (hai mốc thời gian lệch vài micro giây) | `2495434` |
| 4 | Hai trường chỉ dữ liệu mock cũ dùng | `863317e` |

## 6. Còn lại, không chặn nghiệm thu staging

- **24 khoá ngoại chưa có index:** đề xuất thứ tự ở `PRODUCTION_READINESS_GAP.md` T1.
- **Kiểm trình duyệt:** mới kiểm trên Chrome; chưa kiểm Safari/iOS và Android thật.
- **GPS trên điện thoại thật:** chưa kiểm, cần HTTPS thật.
- **Kiểm tải:** chưa làm.
