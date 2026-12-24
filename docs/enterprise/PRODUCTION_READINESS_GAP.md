# Khoảng cách tới Production

Ngày 2026-12-25. Bằng chứng hiện có: `STAGING_VALIDATION_REPORT.md`. Tài liệu này liệt kê những gì **chưa có bằng chứng** hoặc **chưa có quyết định**. Không mục nào ở đây được coi là xong khi chưa có bằng chứng thật.

## 1. Chặn Production (bắt buộc trước khi chạy thật)

| # | Khoảng cách | Cần gì | Ai |
|---|---|---|---|
| G1 | Chưa có máy chủ, tên miền, chứng chỉ thật; staging chỉ chạy trên máy phát triển | Máy chủ (staging và production), DNS, chứng chỉ, tường lửa (`PRODUCTION_DEPLOYMENT.md` §1) | Chủ dự án (phát sinh chi phí: cần duyệt) |
| G2 | `ai_smart_bus` thật ở revision cũ (trước tenancy); chưa migrate | Sao lưu → khôi phục vào bản sao → `alembic upgrade head` trên bản sao → so số dòng → `schema_audit` → duyệt → mới làm trên thật | Chủ dự án duyệt; kỹ thuật thực hiện |
| G3 | Chưa push/merge | Duyệt push 7 commit SM-K và nhánh `integration/staging-validation`; chọn cách đưa vào `develop` (fast-forward được) và `main` (`origin/main` có lịch sử không liên quan) | Chủ dự án |
| G4 | Sao lưu định kỳ, chép ra ngoài máy, thời gian lưu giữ, khôi phục thử hằng tháng | Quyết định tần suất, nơi lưu (có thể tốn phí) | Chủ dự án |
| G5 | Giám sát và cảnh báo (uptime, lỗi 5xx, dung lượng đĩa, chứng chỉ sắp hết hạn) | Chọn công cụ | Chủ dự án |
| G6 | Rollback image chưa chạy thử trên máy chủ | Chạy thử `PRODUCTION_DEPLOYMENT.md` §7 trên staging thật | Kỹ thuật |
| G7 | Chưa có dữ liệu doanh nghiệp thật | Mục 3 | Doanh nghiệp |

## 2. Rủi ro kỹ thuật đã biết (không chặn, nên xử lý)

| # | Mục | Ghi chú |
|---|---|---|
| T1 | 24 khoá ngoại chưa có index (`schema_audit`) | Chủ yếu cột "người duyệt/người ghi"; nên thêm index cho `route_stops.stop_id`, `route_fares` (điểm), `ride_trips.route_id` khi dữ liệu lớn |
| T2 | Một worker; giới hạn tần suất, hội thoại AI, tài liệu AI nằm trong bộ nhớ | Khởi động lại thì mất; không tăng `WEB_CONCURRENCY` (TASK 26 ISSUE-04) |
| T3 | Lỗi 401/403/404 vẫn tiếng Anh (chỉ 409/422 và lỗi mạng đã tiếng Việt) | Ngoài phạm vi SM-K; cần quyết định nếu muốn dịch hết |
| T4 | E2E trình duyệt mới chạy trên Chrome | Kiểm thêm Safari/iOS, Android thật |
| T5 | GPS chưa thử trên điện thoại thật | Cần HTTPS thật (G1) |
| T6 | Chưa kiểm tải | Chạy thử tải trên staging thật |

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

1. Duyệt G3 (push, merge) và G2 (migrate bản sao rồi bản thật, có sao lưu).
2. Chạy lại `schema_audit` và bộ E2E staging trên đúng phiên bản sẽ triển khai.
3. Có ít nhất D1, D2, D3, D7, D8 (kèm căn cứ), D9, D10 và quyết định về huỷ vé (D-11).
4. Dữ liệu cá nhân (D4, D5) chỉ do ADMIN nhập và xác minh trong ứng dụng.
