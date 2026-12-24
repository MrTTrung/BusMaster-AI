# Bản thiết kế sản phẩm Enterprise

Trạng thái: Q-01, Q-03, Q-04 đã chốt; Q-02 được thay bằng quyết định Smart Mobility (2026-12-24). Hiện trạng từng phân hệ ở `MODULE_IMPLEMENTATION_MATRIX.md`.

## 0. Định hướng từ 2026-12-24: nền tảng Smart Mobility

AI Smart Bus là nền tảng Smart Mobility cho doanh nghiệp vận tải, với hai mô hình song song:
- **Charter:** thuê nguyên xe, giữ nguyên.
- **Shared Ride:** đi chung theo tuyến, đặt chỗ theo chặng, điểm đón/trả đã duyệt, theo dõi chuyến.

Kèm theo: hồ sơ tài xế/xe được xác minh, showcase xe, blog, giấy tờ xe.

Phạm vi bổ sung do SM-K (đã duyệt 2026-12-25, Decision Matrix §14):
- **SM-K-Q1:** điểm dừng Shared Ride chỉ được duyệt khi có căn cứ phê duyệt (đơn vị/cơ quan, số văn bản hoặc căn cứ, ngày văn bản và ghi chú nếu có). Hệ thống tự ghi người duyệt và thời điểm duyệt.
- **SM-K-Q3:** dữ liệu demo nằm trong tổ chức demo, không giao dịch được. Tổ chức demo được phép trên môi trường dev/test và staging (staging nhận diện bằng `DEPLOYMENT_ENVIRONMENT=staging`, kể cả khi `APP_ENV=production`). Trên môi trường production kinh doanh thật, tổ chức demo không được tạo và không hoạt động.
- Giao diện hiển thị biểu ngữ DEMO cho tổ chức demo. Lỗi 409/422 của API trả thông báo tiếng Việt, kèm mã lỗi và thông tin gốc để debug.

Thiết kế: `SMART_MOBILITY_ARCHITECTURE.md`. Thứ tự làm: `PRIORITY_SMART_MOBILITY_WORKSTREAM.md` (Phase A–J) trước, sau đó `ENTERPRISE_REMAINING_BACKLOG.md`. Bảng thứ tự bên dưới là kế hoạch ERP ban đầu, nay thuộc backlog.

## 1. Từ MVP hiện tại tới Enterprise

| | Hiện tại (code) | Đích Enterprise (yêu cầu) |
|---|---|---|
| Khách hàng mục tiêu | Một nhà xe nhỏ, thuê nguyên xe | Doanh nghiệp vận tải nhiều công ty, chi nhánh |
| Phân hệ | Đặt chỗ, chuyến, lịch, xe, tài xế, khách hàng, thanh toán, hoàn tiền, sự cố, bảo dưỡng, audit, AI | Thêm ERP, HRM, kế toán, CRM, bán hàng, kho, GPS, BI, workflow, tài liệu, ứng dụng ngoài |
| Vai trò | 4 vai trò cố định | Vai trò và quyền theo tổ chức, phạm vi dữ liệu theo công ty/chi nhánh |

## 2. Thứ tự phụ thuộc đề xuất

Mỗi bước chỉ bắt đầu khi các quyết định ghi bên cạnh đã có.

| Bước | Nội dung | Cần quyết định |
|---|---|---|
| 0 | Củng cố nền tảng: múi giờ (D-09), cảnh báo FastAPI `on_event`, khung test frontend | Q-04 (gói test) |
| 1 | Enterprise Core: tổ chức, chi nhánh, phòng ban, phạm vi dữ liệu, quyền chi tiết, cấu hình | Q-01 |
| 2 | Fleet mở rộng: giấy tờ xe, đăng kiểm/bảo hiểm hết hạn, kiểm tra xe, nhiên liệu, chi phí xe | Q-01 (khoá tổ chức) |
| 3 | Transportation mở rộng: tuyến, điều phối; ghế/vé nếu chọn | Q-02, D-06, D-07, D-08, D-10, D-11 |
| 4 | HRM: hồ sơ nhân viên, hợp đồng, chấm công, ca, nghỉ phép; lương | Q-01; Q-03 cho lương |
| 5 | Finance & Accounting: hệ thống tài khoản, sổ cái kép, công nợ, đối soát, lợi nhuận | Q-03 |
| 6 | CRM, Sales, Warehouse & Procurement | Q-02 cho đại lý, hoa hồng |
| 7 | Workflow, thông báo, tài liệu | Q-04 (job nền, lưu tệp); Q-05 (email/SMS) |
| 8 | GPS & Telematics, cổng thanh toán, hoá đơn điện tử | Q-05 |
| 9 | BI nâng cao, mở rộng AI cho các phân hệ mới | Theo dữ liệu các bước trên |
| 10 | Ứng dụng khách hàng/tài xế (PWA trước), cổng đại lý, API đối tác | Q-02, Q-05 |

## 3. Nguyên tắc giữ nguyên

- Modular monolith, giữ công nghệ hiện tại (`ENTERPRISE_ARCHITECTURE.md`).
- Không thay đổi quy tắc ở `BUSINESS_RULES.md` khi chưa được duyệt.
- Mỗi phân hệ đạt Definition of Done (yêu cầu Enterprise, mục X) mới được đánh dấu xong.
