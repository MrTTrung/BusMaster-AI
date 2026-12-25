# Khoảng cách tới Production

Ngày 2026-12-25, cập nhật sau đợt tích hợp toàn bộ sản phẩm. Bằng chứng hiện có: `STAGING_VALIDATION_REPORT.md`, `FULL_PRODUCT_ACCEPTANCE_REPORT.md`, `FINAL_INTEGRATION_REPORT.md`. Tài liệu này liệt kê những gì **chưa có bằng chứng** hoặc **chưa có quyết định**. Không mục nào ở đây được coi là xong khi chưa có bằng chứng thật.

## 1. Chặn Production (bắt buộc trước khi chạy thật)

| # | Khoảng cách | Cần gì | Ai |
|---|---|---|---|
| G1 | Chưa có máy chủ, tên miền, chứng chỉ thật; staging chỉ chạy trên máy phát triển | Máy chủ (staging và production), DNS, chứng chỉ, tường lửa (`PRODUCTION_DEPLOYMENT.md` §1) | Chủ dự án (phát sinh chi phí: cần duyệt) |
| G2 | **XONG 2026-12-25** (`G2_PRODUCTION_MIGRATION_REPORT.md`). `ai_smart_bus` thật đã lên `d3e5f7a9b1c4` bằng `bus_migrator` (không superuser); dữ liệu cũ không đổi (md5 15 bảng); backend chạy bằng `bus_app` (không SUPERUSER/BYPASSRLS, không sở hữu đối tượng); RLS và API 22/22 kiểm bằng role runtime. Mật khẩu `postgres` giữ nguyên theo quyết định chủ dự án. Diễn tập: `G2_MIGRATION_REHEARSAL_REPORT.md` | Còn lại: xoá `POSTGRES_USER`/`POSTGRES_PASSWORD` khỏi `backend/.env` (cần duyệt); sao lưu ngoài máy (G4) | Chủ dự án |
| G3 | Đã push `feature/sm-k-seed-data`, `integration/staging-validation`, `feature/staging-demo-data`. Chưa push `integration/full-product` (4 commit). `develop` chưa có trên remote; `main` chưa có lịch sử dự án | Duyệt push nhánh tích hợp; `develop` fast-forward tới nhánh tích hợp; chọn phương án `main` (`FULL_PRODUCT_INTEGRATION_PLAN.md` §4, khuyến nghị A) | Chủ dự án |
| G4 | Sao lưu định kỳ, chép ra ngoài máy, thời gian lưu giữ, khôi phục thử hằng tháng | Quyết định tần suất, nơi lưu (có thể tốn phí) | Chủ dự án |
| G5 | Giám sát và cảnh báo (uptime, lỗi 5xx, dung lượng đĩa, chứng chỉ sắp hết hạn) | Chọn công cụ | Chủ dự án |
| G6 | Rollback image chưa chạy thử trên máy chủ | Chạy thử `PRODUCTION_DEPLOYMENT.md` §7 trên staging thật | Kỹ thuật |
| G7 | Chưa có dữ liệu doanh nghiệp thật | Mục 3 | Doanh nghiệp |

## 2. Rủi ro kỹ thuật đã biết (không chặn, nên xử lý)

| # | Mục | Ghi chú |
|---|---|---|
| T1 | 24 khoá ngoại chưa có index (`schema_audit`) | Thứ tự đề xuất ở mục 2.1. Không thêm migration trong đợt này: dữ liệu còn nhỏ, và mọi migration lên database thật phải đi theo G2 |
| T2 | Một worker; giới hạn tần suất, hội thoại AI, tài liệu AI nằm trong bộ nhớ | Khởi động lại thì mất; không tăng `WEB_CONCURRENCY` (TASK 26 ISSUE-04) |
| T3 | ~~Lỗi 401/403/404 vẫn tiếng Anh~~ **Đã xử lý** (`a25cc36`): 401/403/404/429 có `code` + `message` tiếng Việt như 409/422 | Còn 400/413/5xx giữ `{"detail"}`; giao diện hiện câu chung tiếng Việt |
| T4 | E2E trình duyệt mới chạy trên Chrome | Kiểm thêm Safari/iOS, Android thật |
| T5 | GPS chưa thử trên điện thoại thật | Cần HTTPS thật (G1) |
| T6 | Chưa kiểm tải | Chạy thử tải trên staging thật |

### 2.1 Thứ tự đề xuất cho 24 khoá ngoại chưa có index

| Ưu tiên | Khoá ngoại | Lý do |
|---|---|---|
| 1 | `route_stops(organization_id, stop_id)`, `route_fares(organization_id, from_stop_id)`, `route_fares(organization_id, to_stop_id)` | Thu hồi hoặc sửa điểm dừng phải tìm mọi tuyến và giá dùng điểm đó (kiểm `STOP_IN_USE`) |
| 1 | `ride_trips(organization_id, route_id)` | Lọc chuyến theo tuyến (màn hình vận hành, seed, import); tăng theo số chuyến |
| 2 | `reviews(organization_id, customer_id)`, `blog_posts(organization_id, category_id)`, `blog_bookmarks(organization_id, post_id)` | Lọc theo khách, danh mục; xoá bài kéo theo đánh dấu |
| 2 | `driver_applications(driver_id)` và `(driver_id, organization_id)` | Tra đơn ứng tuyển theo tài xế |
| 3 | `ride_bookings(organization_id, booked_by)`, `ride_bookings(organization_id, cancelled_by)` | Chỉ tra cứu theo người thao tác |
| 4 | 13 cột "ai làm" trỏ tới `users`: `reviewed_by`, `updated_by`, `verified_by`, `created_by`, `recorded_by`, `voided_by`, `hidden_by`, `approved_by`, `reported_by` | Chỉ cần khi xoá tài khoản; ứng dụng vô hiệu hoá chứ không xoá. Có thể bỏ qua |

Cách làm: một migration chỉ thêm index (`CREATE INDEX CONCURRENTLY` cho bảng lớn), kiểm trên bản sao theo G2 rồi mới chạy trên database thật.

## 3. Dữ liệu doanh nghiệp cần cung cấp

Cột "Nhập bằng" là công cụ đã có và đã kiểm trên staging. Dữ liệu cá nhân (tài xế, giấy tờ) **không** nhập bằng file demo hay file import; ADMIN tạo và duyệt trong ứng dụng. Số mục D1–D13 dưới đây theo yêu cầu của workstream này. Danh mục chi tiết theo cột dữ liệu nằm ở `SM_K_SEED_DATA_CONTENT_PLAN.md` §8, với cách đánh số khác.

| Mục | Nội dung | Nhập bằng | Tình trạng |
|---|---|---|---|
| D1 | Thông tin công ty (tên, mã) | `create_organization` (owner), sửa tên trên màn hình Công ty | Chờ doanh nghiệp |
| D2 | Chi nhánh (mã, tên, địa chỉ) | Màn hình Công ty & chi nhánh | Chờ |
| D3 | Danh sách xe | `import_data vehicles` | Công cụ đã kiểm (staging, tổ chức demo) |
| D4 | Hồ sơ tài xế (họ tên, GPLX, hạng, hạn, liên hệ) | Tài khoản tài xế + đơn ứng tuyển, ADMIN duyệt; hồ sơ công khai qua duyệt | Chờ. **Phải xác minh giấy tờ gốc**; không công khai GPLX/liên hệ (đã kiểm showcase) |
| D5 | Giấy tờ xe (loại, số, ngày cấp/hết hạn) | Màn hình Giấy tờ xe, ADMIN xác minh | Chờ. File scan **bị chặn bởi Q-04** |
| D6 | Ảnh ngoại thất, nội thất | — | **Bị chặn bởi Q-04** (nơi lưu tệp). Không tự chọn dịch vụ trả phí |
| D7 | Tuyến (mã, tên, thứ tự điểm, phút từ điểm đầu) | `import_data routes` | Công cụ đã kiểm; cần điểm đã duyệt trước |
| D8 | Điểm đón/trả và **căn cứ phê duyệt** (đơn vị/cơ quan, số văn bản, ngày) | `import_data stops`, rồi ADMIN duyệt kèm căn cứ (SM-K-Q1) | Công cụ đã kiểm; căn cứ do doanh nghiệp cung cấp |
| D9 | Lịch chạy | `import_data trips` (tạo ở trạng thái chưa mở bán; mở bán thủ công) | Công cụ có; chờ dữ liệu |
| D10 | Giá vé Shared Ride theo cặp điểm | `import_data fares` | Công cụ đã kiểm. Chưa có công thức giá (SM-Q1/D-06): nhập từng cặp |
| D11 | Giá thuê Charter | Nhân viên nhập giá chốt cho từng đơn | **Chưa có quy tắc giá** (D-06, P-02): không tự đặt công thức |
| D12 | Nội dung BusMaster Journal | `seed_journal` (bài nháp) + biên tập, duyệt | Bài nháp có; cần số liệu thật thay chỗ `[[BIÊN TẬP]]` |
| D13 | Chính sách vận hành, kinh doanh | Cấu hình hoặc quyết định | Mục 4 |

## 4. Quyết định nghiệp vụ còn mở (ảnh hưởng vận hành thật)

| Mã | Câu hỏi |
|---|---|
| Q-04 | Lưu trữ tệp (ảnh xe, file giấy tờ, ảnh blog), job nền |
| Q-05 | GPS thiết bị, SMS/email, push notification |
| D-06 / SM-Q1 / P-02 | Công thức giá Charter và Shared Ride |
| D-11 / SM-Q2 / P-06 / P-07 | Huỷ, hoàn tiền, đặt cọc; thời hạn khách tự huỷ vé đi chung |
| SM-Q3 / P-05 | Thanh toán Shared Ride, cổng thanh toán |
| SM-Q7 / D-05 | Mã đặt chỗ cho khách |
| SM-Q12 | Chi nhánh cho dữ liệu Charter (SM-H1) |
| ERP-Q5 | Định nghĩa doanh thu chuyến (lợi nhuận chuyến) |
| P-03 | Hotline/Zalo chính thức |
| SM-Q9, SM-Q10, SM-Q11 | Đang dùng giả định (ADMIN xác minh giấy tờ; ADMIN ẩn đánh giá; quy tắc blog). Cần xác nhận |
| T21-O2, O3, O4 | Xác minh email/điện thoại, quên mật khẩu, thu hồi phiên khi đổi mật khẩu |

## 5. Điều kiện để nhập dữ liệu thật

1. Duyệt G3 (push, merge). G2 đã xong 2026-12-25.
2. Chạy lại `schema_audit` và bộ E2E staging trên đúng phiên bản sẽ triển khai.
3. Có ít nhất D1, D2, D3, D7, D8 (kèm căn cứ), D9, D10 và quyết định về huỷ vé (D-11).
4. Dữ liệu cá nhân (D4, D5) chỉ do ADMIN nhập và xác minh trong ứng dụng.

## 6. Đánh giá sẵn sàng Production (sau khi staging đạt)

Staging đạt **không** có nghĩa Production sẵn sàng. Trạng thái từng mục:

| # | Mục | Hiện có | Còn thiếu | Trạng thái |
|---|---|---|---|---|
| 1 | Máy chủ | Compose production, kiểm cấu hình 63 mục | Máy chủ staging và production thật | BLOCKED-INFRA (G1, cần duyệt chi phí) |
| 2 | Tên miền, HTTPS | Nginx TLS 1.2/1.3, HSTS, chặn SNI lạ (kiểm trên staging với chứng chỉ tự ký) | Tên miền, chứng chỉ thật, gia hạn tự động | BLOCKED-INFRA |
| 3 | Reverse proxy | Nginx đã kiểm: 444/301, header bảo mật, 413, ẩn tài liệu API | Chạy trên máy chủ thật | PASS (staging) |
| 4 | Database production | Owner tách runtime, FORCE RLS, `schema_audit` 0 lỗi | Database production trên máy chủ thật (G1). `ai_smart_bus` cục bộ đã migrate, chạy bằng role runtime | PASS (cục bộ, G2) |
| 5 | Sao lưu ngoài máy chủ | Hàm sao lưu có SHA-256, đếm dòng, revision | Nơi lưu ngoài máy, lịch, thời hạn giữ (G4) | BLOCKED-BD/INFRA |
| 6 | Khôi phục thử | Đạt trên staging (35 bảng khớp, database tạm) | Lịch khôi phục thử hằng tháng trên máy chủ thật | PASS (staging) |
| 7 | Giám sát | Healthcheck container, `/health` | Uptime, lỗi 5xx, đĩa, chứng chỉ (G5) | BLOCKED-INFRA |
| 8 | Logging | Log JSON không chứa token/query/secret (smoke) | Thu gom tập trung, thời hạn giữ | BLOCKED-INFRA |
| 9 | Tăng cứng bảo mật | RBAC, RLS, CSP, CORS, giới hạn đăng nhập/đăng ký, secret ngoài repo | Kiểm thâm nhập độc lập; tường lửa máy chủ | Một phần |
| 10 | Giới hạn tần suất phân tán | Giới hạn trong bộ nhớ, một worker | Redis hoặc tương đương khi chạy nhiều worker (T2) | NEEDS APPROVAL (thêm thành phần) |
| 11 | Tải đồng thời | Test đặt ghế song song (không overbooking) | Kiểm tải trên máy chủ thật (T6) | BLOCKED-INFRA |
| 12 | Rollback | Image có tag phiên bản; đã giữ `staging-prev` khi cập nhật staging | Chạy thử rollback trên máy chủ (G6) | Một phần |
| 13 | CI/CD | Bộ kiểm thử chạy được bằng lệnh | Pipeline tự động (GitHub Actions hoặc khác) | NEEDS APPROVAL |
| 14 | Quản lý secret | File env ngoài repo, quyền 600, sinh ngẫu nhiên, kiểm không lọt vào commit | Kho secret trên máy chủ, quy trình xoay vòng | Một phần |
| 15 | GPS trên thiết bị thật | Vị trí từ ứng dụng tài xế, chống vị trí cũ (đã kiểm API) | Thử trên điện thoại thật qua HTTPS thật (T5) | BLOCKED-INFRA |
