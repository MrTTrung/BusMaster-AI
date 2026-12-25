# Backlog Enterprise còn lại (ERP)

Các nhóm công việc ERP được giữ nguyên, **hạ ưu tiên** xuống sau workstream Smart Mobility (`PRIORITY_SMART_MOBILITY_WORKSTREAM.md`), theo quyết định của chủ dự án ngày 2026-12-24. Không xoá mục nào của backlog cũ; hiện trạng chi tiết ở `MODULE_IMPLEMENTATION_MATRIX.md`, lịch sử quyết định ở `DEVELOPMENT_PROGRESS.md`.

Thứ tự dưới đây là thứ tự sẽ làm sau khi Smart Mobility hoàn thành.

| # | Nhóm | Hiện trạng | Quyết định cần có | Ghi chú |
|---|---|---|---|---|
| 1 | Fleet: nhiên liệu, chi phí xe, chi phí bảo dưỡng | DONE phần ghi nhận (`ERP_FLEET_COSTS_WORKSTREAM.md`); hoá đơn BLOCKED (Q-04) | Đủ để làm ghi nhận (Q-03 cho phép theo dõi chi phí) | Giấy tờ xe đã chuyển vào Smart Mobility (SM-D1) |
| 2 | Lợi nhuận chuyến | **BLOCKED** (ERP-Q5) | Q-03 (chỉ từ dữ liệu ghi nhận, không sổ cái) | Chi phí theo chuyến đã có (ERP-1). Thiếu định nghĩa doanh thu của một chuyến, xem ERP-Q5 |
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
| 14 | Production readiness và release packaging | Một phần (TASK 27–28, RLS; staging cục bộ và E2E toàn hệ thống 2026-12-25) | Máy chủ thật, tên miền, chứng chỉ, giám sát | Chưa kiểm trên máy chủ thật. Tích hợp toàn bộ và nghiệm thu staging 2026-12-25: `FULL_PRODUCT_ACCEPTANCE_REPORT.md`, `FINAL_INTEGRATION_REPORT.md`. Xem thêm `STAGING_VALIDATION_REPORT.md`, `PRODUCTION_READINESS_GAP.md` |

## Quyết định cần có để làm tiếp (2026-12-24)

Sau ERP-1, mọi mục còn lại đều cần ít nhất một trong các thứ sau: quyết định nghiệp vụ, duyệt cài thêm gói (AGENTS.md), hoặc máy chủ thật.

| Mã | Câu hỏi | Mở khoá |
|---|---|---|
| ERP-Q5 | Doanh thu của một chuyến tính thế nào? Charter: giá trên đơn, hay tổng thanh toán đã nhận (`payments.status` hiện là chuỗi tự do, chưa có giá trị chuẩn), có trừ hoàn tiền không? Shared Ride: tổng vé `COMPLETED`, có tính vé `NO_SHOW` hay vé huỷ sau hạn không? | Mục 2, và một phần mục 9 |
| D-06 | Quy tắc thân thiết, giảm giá | Mục 5 |
| ERP-Q6 | Quy trình duyệt mua phụ tùng (ai đề nghị, ai duyệt, hạn mức) | Mục 7 |
| Q-05 | Thiết bị GPS, SMS/email, push notification | Mục 8, 11, 13 |
| Q-04 | Lưu trữ tệp, job nền | Mục 11, 12; ảnh xe, hoá đơn |
| PWA | Duyệt dùng service worker (có thể cần gói như `vite-plugin-pwa`) | Mục 13 phần không cần push |
| Máy chủ | Máy chủ, tên miền, chứng chỉ, giám sát | Mục 14 |
| SM-K-Q1 | ~~Có cần ghi căn cứ duyệt cho từng điểm dừng không?~~ **ĐÃ DUYỆT, ĐÃ LÀM (2026-12-25)** | SM-K §6 |
| SM-K-Q3 | ~~Staging có được chứa tổ chức demo không?~~ **ĐÃ DUYỆT, ĐÃ LÀM (2026-12-25)**: `DEPLOYMENT_ENVIRONMENT` | SM-K §3 |

## SM-K — Dữ liệu khởi tạo (2026-12-24)

Công cụ đã xong, nhưng dữ liệu thật **đang chờ doanh nghiệp cung cấp**. Các công cụ gồm: seed BusMaster Journal (bài nháp), import CSV cho xe, điểm dừng, tuyến, giá và chuyến, và tổ chức demo không đặt được vé. Xem `docs/enterprise/SM_K_SEED_DATA_CONTENT_PLAN.md` (danh mục dữ liệu D1–D13, việc quản trị viên phải làm thủ công). Migration `c1d3e5f7a9b2` và `d3e5f7a9b1c4` mới chạy trên database test cô lập. Đã làm thêm SM-K-Q1 (căn cứ duyệt điểm dừng), SM-K-Q3 (`DEPLOYMENT_ENVIRONMENT`), biểu ngữ DEMO và lỗi 409/422 tiếng Việt.

## Social Mobility (2026-12-25)

Đã làm trên nhánh `feature/social-mobility-expansion`: bảng tin chuyến thật, theo dõi nhà xe, thích, lưu, bình luận, báo cáo, kiểm duyệt, thông báo trong ứng dụng. Migration `b2d4f6a8c0e2` mới chạy trên database test cô lập. Còn **BLOCKED**: SOC-Q1 đến SOC-Q7 (`SOCIAL_MOBILITY_SPEC.md` mục 3). Các giả định SOC-A1 đến SOC-A6 chờ chủ dự án duyệt.

## Quy tắc

- Mục **BLOCKED** không được bắt đầu cho tới khi có quyết định bằng văn bản của chủ dự án.
- Mỗi nhóm khi bắt đầu sẽ có sheet riêng như `PRIORITY_SMART_MOBILITY_WORKSTREAM.md`.
