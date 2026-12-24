# Kế hoạch tích hợp và staging

Ngày 2026-12-25. Kết quả kiểm thử: `STAGING_VALIDATION_REPORT.md`. Khoảng cách còn lại tới Production: `PRODUCTION_READINESS_GAP.md`.

## 1. Audit Git (xác minh thực tế, không dựa trên báo cáo cũ)

| Nhánh | HEAD | Remote | Ghi chú |
|---|---|---|---|
| `main` | không có bản local | `origin/main` = `5cb9f43` "Initial commit" (chỉ `README.md`) | **Không có tổ tiên chung** với các nhánh dưới (lịch sử không liên quan) |
| `develop` | `991f92e` (3 commit, tài liệu phân tích) | không có `origin/develop` | Gốc của toàn bộ code |
| `feature/frontend-integration` | `db92670` | `origin/...` = `db92670` (0/0) | `develop` + 130 commit |
| `feature/sm-k-seed-data` | `ca6ba8e` | `origin/...` = `a1c56ef` | `feature/frontend-integration` + 11 commit; **7 commit chưa push** |
| `integration/staging-validation` | nhánh mới tạo từ `ca6ba8e` | chưa push | Nhánh của workstream này |

Quan hệ: `develop` ⊂ `feature/frontend-integration` ⊂ `feature/sm-k-seed-data`. Lịch sử là **một đường thẳng**: mỗi phase đã được làm nối tiếp trên cùng một dòng, nên không có nhánh song song nào phải merge.

| Nhóm | Commit | Đã push |
|---|---|---|
| Enterprise Core: tenancy, tổ chức/chi nhánh, RLS | `986fcff`, `2b75912`, `5711be6`, `b56c4a1`, `e22c79d`, `9c19f35` | Có |
| Smart Mobility SM-A..SM-J | `f9d11df` → `af861b3`, đính chính `47db2ce`, `db92670` | Có |
| ERP-1 chi phí xe; ERP-2 (bị chặn, chỉ tài liệu) | `5bf168e`; `ff142df` | Có |
| SM-K ban đầu (4) | `098ab23`, `92d9795`, `ff3b476`, `a1c56ef` | Có |
| SM-K bổ sung (7) | `a15dddd`, `17b04ef`, `1181803`, `c7cac13`, `3643622`, `f6a6b54`, `ca6ba8e` | **Chưa** (chưa được duyệt push) |

Working tree: chỉ có các thư mục không theo dõi `.agent/`, `.agents/`, `docs/audit/task16-screenshots/...` của agent khác; được giữ nguyên, không stage.

## 2. Sơ đồ phụ thuộc

```
Infrastructure ── Docker (prod + staging override) ── Nginx HTTPS ── PostgreSQL 18
      │              owner role: Alembic, db_roles, create_organization
      │              runtime role: backend (NOSUPERUSER, NOBYPASSRLS, FORCE RLS)
      ▼
Enterprise Core ── organizations (is_demo) ── branches ── users (role, branch_id)
      │             tenancy.py (ngữ cảnh theo transaction) + RLS policy tenant_isolation
      ▼
Fleet & Charter ── vehicles, drivers ── bookings → trips/trip_stops ── schedules
      │             trip_guard: chống trùng xe/tài xế (cả với chuyến Shared Ride)
      ├──────────► Smart Mobility
      │             stops (duyệt + căn cứ SM-K-Q1) → routes/route_stops → route_fares
      │             ride_trips → ride_bookings/ride_seat_segments (khoá chặng)
      │             ride_trip_locations (Live Trip) · vehicle_documents · profiles → showcase
      │             reviews (từ chuyến hoàn thành) · blog (Journal)
      ├──────────► ERP-1 vehicle_costs (xe, chuyến Charter hoặc Shared Ride)
      ▼
SM-K ── seed_journal, import_data (CSV) ── tổ chức demo (DEPLOYMENT_ENVIRONMENT)
        ── lỗi 409/422 tiếng Việt (errors.py) ── biểu ngữ DEMO (frontend)
```

## 3. Phân tích xung đột

| Loại | Cách kiểm | Kết quả |
|---|---|---|
| Migration | `alembic heads`; chuỗi 21 revision | 1 head (`d3e5f7a9b1c4`), chuỗi thẳng, không nhánh |
| Schema | `app.cli.schema_audit` (mới) so database với `rls.TENANT_TABLES` | 0 lỗi: 33 bảng tenant + `organizations`, khớp 34 bảng ORM |
| API | Liệt kê route FastAPI (phương thức + đường dẫn) | 219 route, 0 trùng |
| Route frontend | Đường dẫn trong `routes/index.tsx` | Tên lặp (`blog`, `trips`, `rides`, `copilot`) nằm dưới `/`, `/admin`, `/driver` khác nhau: không xung đột |
| Quyền | Test backend chạy bằng role runtime; E2E 4 vai trò | Không xung đột; chi tiết ở báo cáo |
| Model | 34 bảng ORM = 34 bảng database (trừ `alembic_version`) | Khớp |
| Nghiệp vụ | Đối chiếu Decision Matrix §14, backlog | Không có quyết định nào bị đổi; các mục BLOCKED vẫn BLOCKED |

Lỗi tìm thấy trong lúc tích hợp (đã sửa, mục 5 của báo cáo): downgrade revision đầu không xoá kiểu enum; frontend hiện "Failed to fetch" tiếng Anh; thanh bên quản trị bị biểu ngữ DEMO đẩy lệch.

## 4. Chiến lược tích hợp đã chọn

1. Vì lịch sử là một đường thẳng, nhánh tích hợp `integration/staging-validation` được tạo thẳng từ `ca6ba8e` (đã chứa Core → Smart Mobility → ERP-1 → SM-K theo đúng thứ tự phụ thuộc). Không cần merge, không rewrite lịch sử.
2. Mọi sửa lỗi và công cụ mới được commit trên nhánh này, sau khi test đạt.
3. **Chưa làm (cần duyệt):**
   - Push nhánh này và 7 commit SM-K chưa push.
   - Đưa vào `develop`: fast-forward được (`develop` là tổ tiên).
   - Đưa vào `main`: `origin/main` có lịch sử không liên quan (chỉ README). Cần chủ dự án chọn: merge với `--allow-unrelated-histories`, hoặc đặt lại nhánh mặc định trên GitHub. Không tự làm.

## 5. Staging

Thiết kế và cách chạy: `docs/deployment/STAGING.md`. Tóm tắt: staging = `docker-compose.prod.yml` + `docker-compose.staging.yml`; project, volume, mạng và cổng riêng; `DEPLOYMENT_ENVIRONMENT=staging` ghi cứng; `APP_ENV=production`; secret riêng ngoài repo; AI tắt; dữ liệu kiểm thử có nhãn, không sao chép dữ liệu thật.

Staging đã dựng **trên máy phát triển** (Docker Desktop, chi phí 0, chứng chỉ tự ký cho `bus-staging.localhost`). Chưa có máy chủ staging thật.
