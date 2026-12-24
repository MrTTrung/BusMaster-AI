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

Trạng thái lúc đó: dừng chờ quyết định Q-01, Q-02, Q-03 (đã được trả lời, xem mục dưới).

## 2026-12-24 (tiếp): quyết định của chủ dự án và workstream Enterprise Core

### Quyết định

| Mã | Quyết định |
|---|---|
| Q-01 | Đa công ty, một schema chung: `organization_id` trên mọi bảng nghiệp vụ, Row-Level Security PostgreSQL làm lớp thứ hai; dữ liệu cũ vào công ty `default`; chạy trên database test trước |
| Q-02 | Chỉ thuê nguyên xe. Ghế, vé, đại lý, hoa hồng nằm ngoài phạm vi |
| Q-03 | Hoãn sổ cái, công nợ phải thu/phải trả và lương cho tới khi có quy tắc. Làm trước: theo dõi chi phí (nhiên liệu, cầu đường, chi phí xe) và lợi nhuận chuyến từ dữ liệu ghi nhận |
| Q-04 | Chỉ duyệt vitest + `@testing-library/react` (dev). Kèm 2 gói bắt buộc để chạy: `@testing-library/dom` (peer dependency), `jsdom` (môi trường). Job nền chưa duyệt |
| Q-05, Q-06, Q-07 | Chưa trả lời. Chưa push |

### Đã làm: Row-Level Security PostgreSQL (lớp thứ hai của Q-01), 2026-12-24

| Phần | Nội dung |
|---|---|
| Database | Migration `f2b3c4d5e6a7`: `ENABLE` + `FORCE ROW LEVEL SECURITY` và policy `tenant_isolation` trên 16 bảng nghiệp vụ và `organizations`; hàm `app_current_org()` báo lỗi khi thiếu ngữ cảnh; 3 hàm tra cứu `SECURITY DEFINER` trả một UUID; nhóm `bus_app_runtime` với quyền tối thiểu (`audit_logs` chỉ ghi thêm, không TRUNCATE/DDL) |
| Ngữ cảnh | `tenancy.py` đặt `app.organization_id` bằng `set_config(..., true)` ở đầu mỗi transaction, từ công ty của tài khoản; hết transaction thì mất |
| Vận hành | `app.cli.db_roles` (`ensure-runtime-login`, `apply-grants`, `verify`); dịch vụ `migrate` (owner) trong compose; backend dùng `APP_DB_USER`/`APP_DB_PASSWORD`; backend production từ chối khởi động nếu role bỏ qua được RLS |
| Sửa lỗi phát hiện được | Đăng ký bằng email đã dùng ở công ty khác trả 500 → nay 409 |
| Tài liệu | `docs/deployment/DATABASE_ROLES_RLS.md`; cập nhật `PRODUCTION_DEPLOYMENT.md`, `PRODUCTION_VALIDATION_CHECKLIST.md`, `DATABASE_BACKUP_RESTORE.md`, `.env.example` |

| Kiểm tra (database cô lập) | Kết quả |
|---|---|
| Migration trên PostgreSQL 18 tạm (tmpfs) | `upgrade → downgrade → upgrade` đạt |
| Toàn bộ backend pytest **bằng role runtime** (không superuser, không BYPASSRLS, không sở hữu bảng) | **708 passed** |
| Test RLS (`test_rls.py` 35, `test_startup_rls.py` 3) | Đạt |
| Ma trận đột biến | Tắt lọc ORM: RLS vẫn chặn. Tắt RLS: 12 test RLS hỏng. Tắt cả hai: test cách ly API hỏng. Không đặt ngữ cảnh: 17 test hỏng |
| Docker (stack TASK 28) | Migrate qua `migrate` trên dữ liệu có sẵn (số dòng không đổi); 4 container healthy, backend là `bus_app`; smoke 35/35 ×2; thăm dò chéo công ty 18/18; log không chứa mật khẩu |
| Static checks | `check_deploy_config.py` 54/54; `check_prod_env.py` bắt thiếu/yếu/trùng role |

Giới hạn còn lại (`DATABASE_ROLES_RLS.md` mục 4): SQL tuỳ ý chạy bằng role runtime có thể tự đặt ngữ cảnh; owner/superuser bỏ qua RLS; khôi phục phải chạy `apply-grants`. Test trên máy phát triển cần container PostgreSQL tạm; `ai_smart_bus_test` cũ (superuser) bị conftest từ chối.

### Đã làm: đa công ty (lớp ứng dụng + khoá ngoại kép) và Công ty & chi nhánh

| Phần | Nội dung |
|---|---|
| Database | Migration `e1a2b3c4d5f6`: bảng `organizations`, `branches`; `organization_id` trên 15 bảng; 20 khoá ngoại kép; biển số và số bằng lái duy nhất trong công ty |
| Cách ly | `backend/app/core/tenancy.py`: lọc mọi truy vấn ORM theo công ty của session, báo lỗi khi thiếu ngữ cảnh, gán công ty cho dòng mới, cấm đổi công ty. Công ty lấy từ tài khoản (`api/deps/auth.py`), đăng ký công khai dùng `PUBLIC_ORGANIZATION_CODE` |
| API | `GET/PATCH /organizations/current`, `GET/POST /branches`, `GET/PATCH /branches/{id}` (contract §15) |
| CLI | `app.cli.create_organization`; `create_user --organization`; `reset_password` tìm theo e-mail không lọc công ty |
| Frontend | Trang `/admin/organization` (Công ty & chi nhánh): xem cho ADMIN/STAFF, sửa cho ADMIN; vitest + Testing Library |

| Kiểm tra | Kết quả |
|---|---|
| Backend pytest (`ai_smart_bus_test`) | **667 passed, 2 skipped**, gồm 24 test mới (cách ly 11, API 5, CLI 8) |
| Đột biến trên `tenancy.py` (bỏ lọc đọc, bỏ kiểm dòng mới, bỏ kiểm đổi công ty, bỏ fail-closed) | 4/4 bị test bắt. Khi bỏ lọc đọc, đặt chỗ chéo công ty vẫn bị khoá ngoại kép chặn |
| Migration trên `ai_smart_bus_test` | `upgrade → downgrade → upgrade` đạt |
| Frontend | `tsc` đạt, `vite build` đạt, vitest 11/11; đột biến "STAFF thành ADMIN" bị bắt |
| `npm audit` | Bản đầu vitest 3/jsdom 26 có 2 lỗ hổng critical, 2 high (dev). Đã chuyển vitest 5.1.2, jsdom 31.3.0: còn 1 moderate có sẵn từ trước (`postcss-selector-parser` qua Tailwind) |
| Docker cục bộ (stack TASK 28, `APP_ENV=production`) | Gate 0 lỗi; build 2 image; migration trên database có dữ liệu (0 dòng thiếu công ty); 4 container healthy; smoke **35/35**; tạo công ty B bằng CLI trong container: admin B thấy 0 xe, chỉ 2 user của B, user của `default` → 404 |

**Chưa làm và chưa xác minh**
- Gắn dữ liệu nghiệp vụ vào chi nhánh; phạm vi theo chi nhánh (cần quy tắc).
- Phòng ban.
- E2E giao diện và UI smoke sau thay đổi.
- **Database phát triển `ai_smart_bus` chưa được migrate.** Backend trên máy phát triển sẽ lỗi cho tới khi chủ dự án sao lưu rồi chạy `alembic upgrade head`.

### Tiếp theo

1. ~~Row-Level Security~~ (đã làm, xem trên).
2. Thay bằng workstream Smart Mobility (mục dưới).

## 2026-12-24 (tiếp): quyết định Smart Mobility

Chủ dự án duyệt định hướng Smart Mobility (`BUSINESS_DECISION_MATRIX.md` §14, SM-01..SM-07):
- Shared Ride song song với Charter, thay cho Q-02 "chỉ Charter" trong phạm vi tương lai.
- Phạm vi chi nhánh theo vai trò.
- Hồ sơ tài xế/xe có duyệt, showcase, blog.
- Live trip.
- Giấy tờ xe với mốc cảnh báo 30/15/7/1 ngày.

Tổ chức công việc:
- `PRIORITY_SMART_MOBILITY_WORKSTREAM.md`: sheet theo dõi Phase A–J.
- `ENTERPRISE_REMAINING_BACKLOG.md`: ERP còn lại, hạ ưu tiên, không xoá.
- `SMART_MOBILITY_ARCHITECTURE.md`: thiết kế dữ liệu, quyền, trạng thái.

Tiến độ từng TASK ghi ở sheet workstream; mục này chỉ ghi mốc lớn.
