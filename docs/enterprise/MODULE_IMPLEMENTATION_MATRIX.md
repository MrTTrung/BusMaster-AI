# Ma trận triển khai phân hệ

Cập nhật: 2026-12-24 (lần 2, sau workstream Enterprise Core / đa công ty). Nhánh `feature/frontend-integration`.

Bảng này đối chiếu 15 phân hệ trong yêu cầu Enterprise với code thực tế. Mỗi dòng ghi trạng thái và bằng chứng; không dòng nào được nâng trạng thái dựa trên báo cáo cũ mà không có code.

**Nhãn trạng thái**

| Nhãn | Nghĩa |
|---|---|
| `VERIFIED` | Có code backend và frontend dùng API thật, có test tự động và đã chạy lại trong phiên này |
| `TESTED` | Có code và test tự động đạt, nhưng chưa có tích hợp đầy đủ hoặc E2E chưa chạy lại |
| `IMPLEMENTED` | Có code, chưa có test đủ |
| `PARTIAL` | Có một phần nghiệp vụ |
| `NOT STARTED` | Chưa có code |
| `BLOCKED` | Không thể làm tiếp nếu chưa có quyết định của chủ dự án (ghi rõ quyết định nào, mã `Q-` ở `DEVELOPMENT_PROGRESS.md`; mã `D-` ở `docs/BUSINESS_DECISION_MATRIX.md`) |

Bằng chứng chạy lại trong phiên này: backend pytest **667 passed, 2 skipped** (database `ai_smart_bus_test`, AI tắt); frontend `tsc` + `vite build` đạt, vitest **11/11**; kiểm tĩnh triển khai 50/50; test chính sách log Nginx 43/43; Docker cục bộ (stack TASK 28): migration trên database có dữ liệu, smoke **35/35**, kiểm cách ly qua proxy. Bộ E2E giao diện (`tests/e2e/`) **không** chạy lại trong phiên này; kết quả gần nhất ở `docs/deployment/PRODUCTION_VALIDATION_CHECKLIST.md`.

## 1. Enterprise Core

| Chức năng | Trạng thái | Bằng chứng / ghi chú |
|---|---|---|
| Company, multi-company | `VERIFIED` (Docker cục bộ) | Q-01 đã duyệt. `models/organization.py`, migration `e1a2b3c4d5f6`, `core/tenancy.py`, `endpoints/organizations.py`, CLI `create_organization`; `pages/admin/OrganizationPage.tsx`; `test_tenant_isolation.py` (11), `test_organizations.py` (5), `tests/cli/test_create_organization.py` (8), vitest 11 |
| Branch | `VERIFIED` (Docker cục bộ) | CRUD không xoá (D-12), mã duy nhất trong công ty, audit. Dữ liệu nghiệp vụ chưa gắn chi nhánh (cần quy tắc phạm vi theo chi nhánh) |
| Department, cơ cấu tổ chức | `NOT STARTED` | |
| Tài khoản người dùng | `VERIFIED` | `models/user.py`, `endpoints/users.py`, `endpoints/auth.py`, `pages/admin/UsersPage.tsx`, `test_users.py`, `test_auth.py`, `test_registration.py` |
| RBAC | `VERIFIED` (4 vai trò cố định) | `ADMIN`, `STAFF`, `DRIVER`, `CUSTOMER`; `api/deps/auth.py::require_roles`, vai trò đọc lại từ DB mỗi request; `test_role_change.py` |
| Permission chi tiết (quyền theo hành động, cấu hình được) | `NOT STARTED` | Quyền đang gắn cứng theo vai trò trong từng endpoint |
| Data scope / tenant isolation | `VERIFIED` (lớp ứng dụng + khoá ngoại kép) · RLS `VERIFIED` (database test cô lập + Docker cục bộ) | Lọc mọi truy vấn ORM theo công ty, đóng khi thiếu ngữ cảnh; khoá ngoại `(organization_id, id)` chặn tham chiếu chéo ở DB; 4 đột biến đều bị test bắt. RLS: `FORCE` + policy trên 17 bảng, test chạy bằng role runtime, ma trận đột biến (`DATABASE_ROLES_RLS.md` mục 8). Chưa kiểm trên máy chủ thật |
| Cấu hình hệ thống | `PARTIAL` | Cấu hình qua biến môi trường (`core/config.py`); không có cấu hình nghiệp vụ trong DB |
| Audit log | `TESTED` | `models/audit_log.py`, `endpoints/audit_logs.py`, `test_audit_logs.py`; chưa có trang xem riêng ở frontend. Thời hạn lưu: D-16 còn mở |

## 2. Transportation Management

Mô hình hiện tại là **thuê nguyên xe theo chuyến** (BA §1.1: 1–3 xe 29/35 chỗ), không phải bán vé theo ghế.

| Chức năng | Trạng thái | Bằng chứng / ghi chú |
|---|---|---|
| Booking | `VERIFIED` | `endpoints/bookings.py`, `pages/admin/BookingsPage.tsx`, `pages/public/BookingRequestPage.tsx`, `MyBookingsPage.tsx`, `test_bookings.py` |
| Trip | `VERIFIED` | `endpoints/trips.py`, `TripsPage.tsx`, `DriverTripsPage.tsx`, `test_trips.py` |
| Schedule | `VERIFIED` | `endpoints/schedules.py`, `SchedulePage.tsx`, `test_schedules.py` |
| Gán xe, gán tài xế, chống trùng lịch | `VERIFIED` (trùng thời gian) | `services/trip_guard.py`, advisory lock; `test_trip_guard.py`, `test_schedule_conflicts.py`. Thời gian nghỉ, buffer, chặn bảo dưỡng: D-08 còn mở |
| Route Management (tuyến) | `NOT STARTED` | Trang `/routes` là `DeferredPage` |
| Seat Management, Ticket Management | `NOT STARTED` · `BLOCKED` (Q-02) | Không có khái niệm ghế/vé; cần quyết định mô hình kinh doanh |
| Huỷ và hoàn tiền | `TESTED` (hoàn tiền) · `BLOCKED` (chính sách huỷ, D-11) | `endpoints/refunds.py`, `test_refunds.py`: khoá dòng, trần hoàn tiền, chuyển trạng thái. Chưa có chính sách đặt cọc/huỷ |
| Pricing, Dynamic Pricing | `PARTIAL` · `BLOCKED` (D-06) | `price_rules` lưu `rule_payload` dạng JSON không diễn giải; giá do người dùng nhập |
| Dispatch, Trip Operations | `PARTIAL` | `OperationsPage.tsx` (sự cố, bảo dưỡng), `AIOperationsPage.tsx`; chưa có bảng điều phối riêng |
| Incident | `TESTED` | `endpoints/incidents.py`, `test_incidents.py` |

## 3. Fleet Management

| Chức năng | Trạng thái | Bằng chứng / ghi chú |
|---|---|---|
| Hồ sơ xe | `VERIFIED` | `endpoints/vehicles.py`, `VehiclesPage.tsx`, `test_vehicles.py`. Chưa có xoá/ngừng dùng qua API (D-12) |
| Bảo dưỡng | `TESTED` | `endpoints/maintenance.py`, `test_maintenance.py` |
| Giấy tờ xe, đăng kiểm, bảo hiểm hết hạn | `NOT STARTED` | BA P1 có "nhắc nhở" |
| Kiểm tra xe, sửa chữa, phụ tùng, nhiên liệu, chi phí xe, hiệu suất xe | `NOT STARTED` | Trang "Tuyến đường và nhiên liệu" là `DeferredPage` |

## 4. Human Resource Management

| Chức năng | Trạng thái | Bằng chứng / ghi chú |
|---|---|---|
| Hồ sơ tài xế | `VERIFIED` | `endpoints/drivers.py`, `DriversPage.tsx`, `test_drivers.py` |
| Đơn ứng tuyển tài xế | `VERIFIED` | `endpoints/driver_applications.py`, `DriverApplicationsPage.tsx`, `DriverApplicationPages.tsx`, `test_driver_applications.py` |
| Hồ sơ nhân viên chung, tuyển dụng, hợp đồng lao động, chấm công, ca, nghỉ phép | `NOT STARTED` | |
| Lương, thưởng, phụ cấp | `NOT STARTED` · `BLOCKED` (Q-03) | Cần quy tắc lương, BHXH, thuế TNCN do chủ dự án cung cấp |
| KPI, đào tạo, chứng chỉ | `NOT STARTED` | Chỉ có thông tin bằng lái trên hồ sơ tài xế |

## 5. Finance & Accounting

| Chức năng | Trạng thái | Bằng chứng / ghi chú |
|---|---|---|
| Thanh toán | `TESTED` | `endpoints/payments.py`, `test_payments.py`; ghi nhận thủ công, không có cổng thanh toán |
| Hoàn tiền | `TESTED` | xem mục 2 |
| Màn hình tài chính | `PARTIAL` | `FinancePage.tsx` quản lý quy tắc giá (`services/finance.ts` → `/api/v1/price-rules`); thanh toán và hoàn tiền hiển thị trong `components/domain/payments-section.tsx`, `refunds-section.tsx` |
| Hệ thống tài khoản, sổ cái, công nợ phải thu/phải trả, quỹ/ngân hàng, ghi nhận doanh thu, ngân sách, báo cáo tài chính, đối soát | `NOT STARTED` · `BLOCKED` (Q-03) | Cần chuẩn kế toán áp dụng (ví dụ Thông tư 200 hoặc 133) và quy tắc nghiệp vụ |
| Lợi nhuận chuyến/chi nhánh | `NOT STARTED` | Cần dữ liệu chi phí (nhiên liệu, cầu đường, lương) chưa có |
| Hoá đơn điện tử | `NOT STARTED` · `BLOCKED` (Q-05) | Cần nhà cung cấp và tài khoản |

## 6–8. CRM, Sales & Distribution, Warehouse & Procurement

| Chức năng | Trạng thái | Bằng chứng / ghi chú |
|---|---|---|
| Hồ sơ khách hàng | `VERIFIED` | `endpoints/customers.py`, `CustomersPage.tsx`, `test_customers.py` |
| Customer 360, phân khúc, lịch sử | `PARTIAL` | Phân tích đặt chỗ ở `BookingAnalyticsPage.tsx` |
| Loyalty, hạng thành viên, voucher, hỗ trợ khách hàng, phản hồi, khiếu nại | `NOT STARTED` | |
| Đại lý, đối tác, kênh bán, hoa hồng, khách doanh nghiệp, hợp đồng | `NOT STARTED` · `BLOCKED` (Q-02) | Phụ thuộc mô hình bán vé |
| Kho, tồn kho, nhập/xuất, mua hàng, nhà cung cấp, định giá tồn kho | `NOT STARTED` | |

## 9. GPS & Telematics

| Chức năng | Trạng thái | Bằng chứng / ghi chú |
|---|---|---|
| Toàn bộ | `NOT STARTED` · `BLOCKED` (Q-05) | BA P2. Không có thiết bị hay nhà cung cấp. Không được giả lập dữ liệu thật |

## 10. BI & Analytics

| Chức năng | Trạng thái | Bằng chứng / ghi chú |
|---|---|---|
| Dashboard | `VERIFIED` | `DashboardPage.tsx` dùng API thật |
| Phân tích đặt chỗ | `TESTED` | `BookingAnalyticsPage.tsx`, `test_ai_analytics_upgrade.py` |
| Báo cáo (trang `/reports`) | `NOT STARTED` | `DeferredPage` |
| Phân tích chi phí, lợi nhuận, sử dụng đội xe, dự báo, xuất báo cáo | `NOT STARTED` | |

## 11. AI Enterprise Assistant

| Chức năng | Trạng thái | Bằng chứng / ghi chú |
|---|---|---|
| Trợ lý AI cho quản trị, copilot khách hàng, AI điều hành, đặt chỗ thông minh, xử lý tài liệu, giọng nói, đề xuất lịch | `TESTED` | `endpoints/ai.py`, `ai_copilot.py`; 18 tệp test `test_ai*.py`; AI chỉ đề xuất, xác nhận cần người. Không gọi LLM thật trong test |
| Truy vấn dữ liệu theo quyền | `TESTED` | `test_ai_safety.py`, `test_ai_documents_pii.py` |
| Hành động qua API có quyền, có xác nhận | `TESTED` | `test_ai_copilot_actions.py` |

## 12–15. Workflow, Document Management, Mobile/External, Security & Infrastructure

| Chức năng | Trạng thái | Bằng chứng / ghi chú |
|---|---|---|
| Phê duyệt nhiều cấp, task, thông báo, email/SMS/push, nhắc tự động, job định kỳ | `NOT STARTED` | Có worker nền cho AI (`core/workers.py`), không có lịch job nghiệp vụ |
| Quản lý tài liệu, lưu tệp, phiên bản | `NOT STARTED` | Tài liệu AI chỉ giữ trong RAM |
| Ứng dụng khách hàng | `PARTIAL` | Web responsive: trang public, đặt chỗ, tra cứu, hồ sơ |
| Ứng dụng tài xế | `PARTIAL` | `DriverTripsPage.tsx`; chưa có PWA |
| Cổng đại lý, cổng nhân viên, QR/vé điện tử, API đối tác | `NOT STARTED` | |
| Xác thực JWT, phân quyền backend, rate limit, kiểm tra đầu vào | `TESTED` | `core/security.py`, `core/rate_limit.py`, `test_config_security.py`, `test_rate_limit_unit.py` |
| Access log không ghi query, log Nginx không ghi query/Referer | `VERIFIED` | TASK 27, TASK 28C, `core/access_log.py`, `scripts/nginx_log_policy.py` |
| Docker, Nginx, HTTPS | `VERIFIED` (Docker cục bộ) | TASK 28: `DOCKER RUNTIME PASS — READY FOR STAGING VALIDATION`. Chưa có máy chủ Linux, domain hay chứng chỉ thật |
| Backup/restore | `IMPLEMENTED` | `scripts/db-backup.ps1`, `scripts/db-restore.ps1`, `docs/deployment/DATABASE_BACKUP_RESTORE.md`; chưa diễn tập khôi phục trên staging |
| Monitoring, error tracking | `NOT STARTED` | |
| Cổng thanh toán, bản đồ, đối tác | `NOT STARTED` · `BLOCKED` (Q-05) | |

## Tổng hợp

| | Số chức năng (xấp xỉ theo dòng trên) |
|---|---|
| `VERIFIED` hoặc `TESTED` | Lõi MVP: tài khoản, RBAC 4 vai trò, xe, tài xế, đơn tài xế, khách hàng, đặt chỗ, chuyến, lịch, chống trùng, thanh toán, hoàn tiền, sự cố, bảo dưỡng, audit, AI, dashboard, bảo mật, Docker cục bộ |
| `NOT STARTED` | Phần lớn các phân hệ Enterprise (mục 1 đa công ty, 4 HRM ngoài tài xế, 5 kế toán, 6–9, 12–14) |
| `BLOCKED` | Đa công ty (Q-01), bán vé/ghế/đại lý (Q-02), kế toán/lương (Q-03), dịch vụ bên ngoài (Q-05), cùng các quyết định D-06, D-08, D-11 còn mở |
