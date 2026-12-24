# Tiến độ phát triển

Nhật ký theo thứ tự thời gian. Mỗi mục ghi việc đã làm, bằng chứng và trạng thái thực tế.

## 2026-12-24: tiếp nhận yêu cầu Enterprise

### Repository discovery

| | |
|---|---|
| Repo | `C:\Users\ASUS\OneDrive\Desktop\AI FOR BUS`, remote `MrTTrung/BusMaster-AI` |
| Nhánh | `feature/frontend-integration`. Các nhánh khác: `main`, `develop`, `analysis`, `feature/backend-foundation`, `feature/frontend-dashboard` |
| HEAD lúc bắt đầu | `2a985aa` (= origin) |
| Không thuộc phiên này, giữ nguyên | `.agent/`, `.agents/`, `docs/audit/` (untracked); 3 thư mục rỗng tên dạng hash ở gốc repo |
| Backend | FastAPI, 15 bảng nghiệp vụ, 9 migration (head `c5e7a9d1f3b4`), 18 module endpoint, 119 route, 4 vai trò cố định |
| Frontend | React 18 + Vite + TS + Tailwind + Radix/shadcn + Motion + Recharts; 26 trang, trong đó 2 trang `DeferredPage` (`/routes`, `/reports`) |
| Graphify | Đồ thị build từ `2a985aa`, khớp HEAD lúc bắt đầu |

### TASK 28: đóng lại

- **Phát hiện D1** (`docs/deployment/TASK_28D_FINAL_REVIEW.md`): kiểm tra `log_format` phân biệt hoa/thường, trong khi Nginx thì không. Đã sửa ở `scripts/nginx_log_policy.py` và thêm 2 test.
- **Kết quả kiểm:** 43/43 test, kiểm tĩnh 50/50. Đột biến "so sánh phân biệt hoa/thường" bị bắt.
- **Báo cáo:** 28C và 28D đã cập nhật; 28D kết luận APPROVE.
- **Commit** (chưa push):
  - `2534f6f` fix(deploy): log Nginx;
  - `b71e529` test(deploy): kiểm tra chính sách log;
  - `224d4e2` docs(deploy): báo cáo TASK 28–28D.

### Kiểm lại nền tảng hiện tại

| Kiểm tra | Kết quả |
|---|---|
| Backend pytest, database `ai_smart_bus_test`, `AI_PROVIDER=disabled` | **643 passed, 2 skipped**, 3 cảnh báo (FastAPI `on_event` đã cũ) |
| Frontend `tsc --noEmit` | Đạt |
| Frontend `vite build` | Đạt |
| Kiểm tĩnh cấu hình triển khai | 50/50 |
| Test chính sách log Nginx | 43/43 |
| E2E giao diện `tests/e2e/` | **Không chạy lại** trong phiên này |
| Component test frontend | **Không có** khung test (không có vitest/testing-library); cần duyệt gói (AGENTS.md §2) |

Database phát triển `ai_smart_bus` không bị dùng làm mục tiêu kiểm thử.

### Đối chiếu yêu cầu Enterprise với phạm vi đã duyệt

Yêu cầu Enterprise mở rộng sản phẩm vượt xa phạm vi đã được duyệt trong `docs/BUSINESS_ANALYSIS.md`:

| Khía cạnh | Phạm vi đã duyệt (BA, Decision Matrix) | Yêu cầu Enterprise |
|---|---|---|
| Quy mô | Một nhà xe, 1–3 xe 29/35 chỗ | Nhiều công ty, chi nhánh, hàng trăm xe |
| Mô hình bán | Thuê nguyên xe theo chuyến | Bán vé, ghế, đại lý, hoa hồng |
| Đa nhà xe | P3: "SaaS nhiều nhà xe", cần `organization_id` trên mọi bảng | Bắt buộc ngay (Enterprise Core) |
| Tài chính | Thanh toán, hoàn tiền, báo cáo lợi nhuận đơn giản (P1) | Kế toán đầy đủ: sổ cái, công nợ, ngân sách, hoá đơn điện tử |
| Nhân sự | Tài xế | HRM đầy đủ, lương |

Ngay trong phạm vi hiện tại, nhiều quyết định nghiệp vụ vẫn **mở**: công thức giá (D-06), số chuyến trên một booking (D-07), buffer/nghỉ tài xế/chặn bảo dưỡng (D-08), trạng thái và chuyển trạng thái (D-10), đặt cọc/huỷ/hoàn tiền (D-11), chính sách xoá (D-12).

### Quyết định cần chủ dự án

Theo mục XI của yêu cầu Enterprise và AGENTS.md ("Do not invent business rules"; "Do not install packages or implement technologies before architecture approval"), các việc dưới đây phải có quyết định trước khi viết code:

| Mã | Quyết định | Vì sao chặn | Phân hệ bị chặn |
|---|---|---|---|
| Q-01 | Có chuyển sang đa công ty / chi nhánh không. Nếu có, chọn mô hình cách ly (đề xuất: một schema chung, cột `organization_id` trên mọi bảng nghiệp vụ, thêm Row-Level Security của PostgreSQL) | Migration thêm khoá tổ chức vào cả 15 bảng có dữ liệu, đổi mọi truy vấn và mọi test. Khó đảo ngược; thay đổi phạm vi đã duyệt | Enterprise Core và mọi phân hệ mới |
| Q-02 | Mô hình kinh doanh: chỉ thuê nguyên xe, chỉ bán vé theo ghế, hay cả hai | Bán vé cần quy tắc mới: sơ đồ ghế, giữ chỗ, giá vé, đại lý, hoa hồng | Seat, Ticket, Sales & Distribution, Dynamic Pricing |
| Q-03 | Chuẩn kế toán và quy tắc lương: chế độ kế toán áp dụng, hệ thống tài khoản, quy tắc ghi nhận doanh thu; cách tính lương, BHXH, thuế TNCN, phụ cấp | Nghiệp vụ có hệ quả pháp lý; không được tự đặt ra | Finance & Accounting, Payroll |
| Q-04 | Duyệt gói/công nghệ mới: khung test frontend (vitest + Testing Library), hàng đợi job nền, lưu trữ tệp | AGENTS.md §2 | Component test, Workflow, Document Management |
| Q-05 | Dịch vụ bên ngoài (có thể trả phí): cổng thanh toán, hoá đơn điện tử, SMS, email, bản đồ, GPS | Cần tài khoản/credential và chi phí | Tích hợp tương ứng; trước đó chỉ làm interface, mock chỉ trong test |
| Q-06 | Cho phép push 3 commit TASK 28 lên `origin/feature/frontend-integration` | Yêu cầu Enterprise: không push nếu chưa được duyệt | Không chặn code |
| Q-07 | Các quyết định D-06, D-07, D-08, D-10, D-11, D-12 còn mở | Đã ghi trong Decision Matrix | Giá, huỷ/hoàn tiền, chống trùng mở rộng |

Trạng thái: **dừng chờ quyết định Q-01, Q-02, Q-03** trước khi thêm bảng hoặc phân hệ mới.
