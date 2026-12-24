# Backlog Enterprise còn lại (ERP)

Các nhóm công việc ERP được giữ nguyên, **hạ ưu tiên** xuống sau workstream Smart Mobility (`PRIORITY_SMART_MOBILITY_WORKSTREAM.md`), theo quyết định của chủ dự án ngày 2026-12-24. Không xoá mục nào của backlog cũ; hiện trạng chi tiết ở `MODULE_IMPLEMENTATION_MATRIX.md`, lịch sử quyết định ở `DEVELOPMENT_PROGRESS.md`.

Thứ tự dưới đây là thứ tự sẽ làm sau khi Smart Mobility hoàn thành.

| # | Nhóm | Hiện trạng | Quyết định cần có | Ghi chú |
|---|---|---|---|---|
| 1 | Fleet: nhiên liệu, chi phí xe, chi phí bảo dưỡng | DONE phần ghi nhận (`ERP_FLEET_COSTS_WORKSTREAM.md`); hoá đơn BLOCKED (Q-04) | Đủ để làm ghi nhận (Q-03 cho phép theo dõi chi phí) | Giấy tờ xe đã chuyển vào Smart Mobility (SM-D1) |
| 2 | Lợi nhuận chuyến | Chưa làm | Q-03 (chỉ từ dữ liệu ghi nhận, không sổ cái) | Cần doanh thu cả Charter và Shared Ride |
| 3 | HRM: hồ sơ nhân viên, hợp đồng, ca, chấm công, nghỉ phép | Chưa làm | Q-03 cho lương; BHXH/thuế TNCN | Lương **BLOCKED** |
| 4 | Finance & Accounting: hệ thống tài khoản, sổ cái kép, công nợ, đối soát | Chưa làm | Q-03 | **BLOCKED** |
| 5 | CRM nâng cao: phân khúc, chăm sóc, chương trình thân thiết | Chưa làm | Quy tắc thân thiết, giảm giá (D-06) | |
| 6 | Sales & Distribution: đại lý, hoa hồng | Chưa làm | Q-02 đã đổi (Shared Ride được duyệt) nhưng đại lý/hoa hồng chưa có quy tắc | **BLOCKED** |
| 7 | Warehouse & Procurement: phụ tùng, kho, mua hàng | Chưa làm | Quy trình duyệt mua | |
| 8 | GPS & Telematics nâng cao: thiết bị, lịch sử hành trình, cảnh báo tốc độ | Chưa làm | Q-05 (thiết bị, nhà cung cấp, chi phí) | Smart Mobility chỉ làm vị trí do ứng dụng tài xế gửi |
| 9 | BI & Analytics: báo cáo đa phân hệ | Một phần (thống kê booking) | Theo dữ liệu các nhóm trên | |
| 10 | AI Enterprise Assistant cho phân hệ mới | Một phần (AI copilot Charter) | BR-11 giữ nguyên; không gọi API trả phí khi chưa duyệt | |
| 11 | Workflow & Automation: job nền, nhắc lịch, thông báo | Chưa làm | Q-04 (job nền), Q-05 (SMS/email) | **BLOCKED** |
| 12 | Document Management: lưu trữ tệp, phiên bản | Chưa làm | Q-04 (lưu trữ tệp) | Dùng chung với ảnh xe (SM-Q4) |
| 13 | Mobile portals: PWA khách, tài xế | Chưa làm | Q-05 cho push notification | Smart Mobility làm giao diện responsive trước |
| 14 | Production readiness và release packaging | Một phần (TASK 27–28, RLS) | Máy chủ thật, tên miền, chứng chỉ, giám sát | Chưa kiểm trên máy chủ thật |

## Quy tắc

- Mục **BLOCKED** không được bắt đầu cho tới khi có quyết định bằng văn bản của chủ dự án.
- Mỗi nhóm khi bắt đầu sẽ có sheet riêng như `PRIORITY_SMART_MOBILITY_WORKSTREAM.md`.
