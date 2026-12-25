# G2: Migration database thật `ai_smart_bus`

Ngày 2026-12-25. Chủ dự án duyệt migration `ai_smart_bus` (`localhost:5432`) từ `c5e7a9d1f3b4` lên `d3e5f7a9b1c4`. Diễn tập trước đó: `G2_MIGRATION_REHEARSAL_REPORT.md`.

**Kết luận: PASS.** Mọi kiểm tra bắt buộc đều đạt:
- database ở `d3e5f7a9b1c4`;
- dữ liệu cũ không đổi;
- backend chạy bằng role runtime `bus_app`;
- RLS và API kiểm bằng chính role đó.

Mật khẩu `postgres` giữ nguyên theo quyết định của chủ dự án.

## 1. Trình tự đã chạy

| # | Bước | Kết quả |
|---|---|---|
| 1 | Audit | Nhánh `integration/full-product` (`4332c9a`), working tree sạch. `backend/.env` trỏ `ai_smart_bus` bằng `postgres` |
| 2 | Bản sao lưu G2 | Còn nguyên, SHA-256 khớp |
| 3 | Tìm và dừng client | `ai_smart_bus` chỉ có 1 phiên, khớp cổng TCP với backend dự án (uvicorn `:8000`, PID 19628/26032). Đã dừng đúng hai tiến trình này; ứng dụng khác (Car Assistant, database `aura`) không bị đụng tới. Sau đó: **0 phiên** |
| 4 | Sao lưu cuối, khi không còn client | Mục 2; khôi phục thử đạt |
| 5 | Alembic trước migration | `c5e7a9d1f3b4` |
| 6 | Diễn tập lại đúng mô hình role mới trên bản sao cô lập | Migrate bằng `bus_migrator` (không superuser), `verify`, `schema_audit` 0 lỗi, API 24/24 (có đăng nhập bằng mật khẩu) |
| 7 | Chuẩn bị role trên database thật (bằng `postgres`) | Mục 3 |
| 8 | `alembic upgrade head` bằng `bus_migrator` | 12/12 revision, exit 0, không lỗi |
| 9 | Tạo login runtime `bus_app`, `verify`, `schema_audit` | Đạt; 0 lỗi |
| 10 | Đổi backend sang `bus_app`, khởi động lại | Mục 6 |
| 11 | Kiểm RLS và API bằng role runtime | Mục 5 và 6 |

## 2. Sao lưu

| Tệp | SHA-256 | Ghi chú |
|---|---|---|
| `C:\Users\ASUS\BusMasterBackups\g2\ai_smart_bus_20261225-045717Z_c5e7a9d1f3b4.dump` | `6038de29493879155b2475cec0fa98f0204efbc986932c4c853960a5ffef6528` | Bản G2 diễn tập; kiểm lại khớp |
| `C:\Users\ASUS\BusMasterBackups\g2\ai_smart_bus_20261225-054547Z_pre-golive_c5e7a9d1f3b4.dump` | `e8dafee6f017f864117b396b91f139c29af1e65853b20e105faaa58d7f9de303` | **Bản cuối trước migration**, chụp khi không còn client |

Bản cuối:
- `pg_dump -Fc --serializable-deferrable`, phiên chỉ đọc, 47 731 byte;
- `pg_restore --list` đọc được 16 bảng;
- khôi phục thử vào database riêng `ai_smart_bus_g2_final` trên container cô lập: số dòng 16 bảng khớp, md5 nội dung 15 bảng (cột gốc) khớp database thật.

Thư mục sao lưu nằm ngoài repo và ngoài OneDrive, chỉ chủ tài khoản đọc được.

## 3. Role và quyền

| Role | Thuộc tính | Vai trò |
|---|---|---|
| `postgres` | Superuser (giữ nguyên, mật khẩu không đổi) | Chỉ dùng cho bước quản trị role. **Backend không còn dùng** |
| `bus_migrator` | `LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOINHERIT BYPASSRLS` | Sở hữu schema ứng dụng (16 bảng cũ, 2 enum, mọi bảng/hàm mới); chạy Alembic và CLI quản trị |
| `bus_app_runtime` | `NOLOGIN NOSUPERUSER NOBYPASSRLS NOCREATEDB NOCREATEROLE NOREPLICATION` | Nhóm nắm quyền DML theo `app/db/rls.py` |
| `bus_app` | `LOGIN NOSUPERUSER NOBYPASSRLS NOCREATEDB NOCREATEROLE NOREPLICATION INHERIT`, chỉ là thành viên `bus_app_runtime` | Backend đăng nhập bằng role này |

Vì sao `bus_migrator` cần BYPASSRLS:
- Ba hàm tra cứu `app_org_for_email`, `app_org_for_user`, `app_org_for_code` là `SECURITY DEFINER`, chạy với quyền chủ sở hữu bảng.
- Với FORCE RLS, chủ sở hữu không phải superuser cũng bị RLS áp dụng.
- Nếu chủ sở hữu thiếu BYPASSRLS, đăng nhập và xác thực token sẽ hỏng.

Đây là quyền tối thiểu để không dùng superuser: không SUPERUSER, CREATEROLE hay CREATEDB. Hai role mới do `postgres` tạo trước, nên `bus_migrator` không cần CREATEROLE.

Quyền của `bus_app` (kiểm bằng catalog, không thử thao tác trên bảng thật):

| Quyền | Kết quả |
|---|---|
| TRUNCATE trên bảng nào | Không |
| REFERENCES, TRIGGER | Không |
| Sở hữu đối tượng | 0 |
| CREATE trên schema `public` | Không |
| Đọc `alembic_version` | Không |
| UPDATE/DELETE `audit_logs` | Không |
| SUPERUSER, BYPASSRLS | Không, không |
| `db_roles verify --name bus_app` | Exit 0 |

Thông tin đăng nhập nằm ở `C:\Users\ASUS\BusMasterBackups\credentials\`, chỉ chủ tài khoản đọc được:
- `bus_migrator.pw`;
- `bus_app.pw`;
- `postgres.pw` (bản sao dùng cho bước quản trị);
- `backend.env.pre-g2` (bản `.env` cũ).

Mật khẩu `bus_migrator` gửi lên server dưới dạng SCRAM verifier, không phải mật khẩu rõ.

## 4. Revision, schema, dữ liệu

| Kiểm tra | Trước | Sau |
|---|---|---|
| Alembic | `c5e7a9d1f3b4` | **`d3e5f7a9b1c4` (head)** |
| Số bảng | 16 | 35 |
| Số dòng 16 bảng cũ | users 6, audit_logs 6, vehicles 2, customers 2, drivers 1, bookings 1, còn lại 0 | **Không đổi** |
| md5 nội dung 15 bảng cũ, trên đúng các cột gốc | — | **Giống hệt trước migration** |
| Công ty | — | 1: `default`, `is_demo=false` |
| Dòng chưa gán công ty | — | 0 |
| Ràng buộc chưa hợp lệ, index hỏng | — | 0, 0 |
| FORCE RLS | — | 34 bảng |
| `schema_audit --runtime-role bus_app` | — | **0 lỗi**, 24 cảnh báo index (`PRODUCTION_READINESS_GAP.md` §2.1) |

## 5. Kiểm RLS bằng role runtime thật (`bus_app`)

| Kiểm tra | Kết quả |
|---|---|
| Không có ngữ cảnh công ty | Bị từ chối: `tenant context is not set` |
| Hàm tra cứu khi chưa có ngữ cảnh | Email lạ → null; mã `default` → tìm thấy |
| Ngữ cảnh `default` | users 6, vehicles 2, drivers 1, customers 2, bookings 1, audit_logs 6 (đủ dữ liệu) |
| Mọi email tài khoản tra ra đúng công ty của mình | Đúng |
| Ngữ cảnh một công ty khác | users 0, vehicles 0, bookings 0 |
| Sau COMMIT | Ngữ cảnh mất, lại bị từ chối |

## 6. Backend và API

Backend:
- khởi động lại bằng đúng lệnh cũ (`uvicorn app.main:app --host 127.0.0.1 --port 8000`);
- `/health` 200;
- log không có lỗi;
- `pg_stat_activity`: mọi kết nối của backend là `bus_app` (2 kết nối).

`backend/.env`: chỉ dòng `DATABASE_URL` đổi sang `bus_app`, các dòng khác giữ nguyên. Tệp này được git-ignore.

Smoke test API trên backend thật: **22/22 PASS**.
- **Cách xác thực:** token ngắn hạn (5 phút) ký bằng `SECRET_KEY` của backend cho tài khoản có sẵn. Token chỉ dùng ở 127.0.0.1, không in ra. Không tạo tài khoản, không đổi mật khẩu ai.
- **ADMIN:** `/auth/me` qua hàm tra cứu SECURITY DEFINER; công ty `default`, không demo; tổng số users 6, vehicles 2, drivers 1, customers 2, bookings 1, trips 0.
- **RBAC:**
  - STAFF: `/vehicles/` 200, `/users` 403 `FORBIDDEN`;
  - DRIVER: `/mobility/driver/trips` 200, `/users` 403;
  - CUSTOMER: `/mobility/bookings` 200, `/users` 403, `/bookings` chỉ thấy phần của mình.
- **Từ chối truy cập:** không token → 401; token của tài khoản không tồn tại → 401; token bị sửa → 401.
- **Khác:** 404 có thông báo tiếng Việt; `/site` `is_demo=false`.

Kiểm tra không ghi dữ liệu: `audit_logs` vẫn 6 dòng. Đăng nhập sai mật khẩu ghi một dòng audit, nên bước này **không** chạy trên dữ liệu thật. Đường đăng nhập bằng mật khẩu đã kiểm trên bản sao có cùng mô hình role (24/24).

**Cách ly giữa công ty:**
- Kiểm ở tầng RLS: ngữ cảnh công ty khác thấy 0 dòng.
- Kiểm ở tầng API: token của tài khoản lạ bị từ chối.
- Không tạo công ty thứ hai trong database thật để thử, vì làm vậy là ghi dữ liệu nghiệp vụ.
- Kiểm cách ly hai công ty qua API đã có trên staging (7/7).

## 7. Sẵn sàng rollback

| Tình huống | Cách làm |
|---|---|
| Backend cần quay về như trước | Chép lại `backend.env.pre-g2` vào `backend/.env` (kết nối `postgres`), khởi động lại. Không khuyến nghị: superuser bỏ qua RLS |
| Cần schema cũ, chưa có dữ liệu mới | `alembic downgrade c5e7a9d1f3b4` bằng `bus_migrator` (chuỗi downgrade đã kiểm 21/21), hoặc khôi phục bản sao lưu cuối vào một database **mới** rồi trỏ backend cũ về đó |
| Đã có dữ liệu mới | Không downgrade (xoá bảng mới); sửa tiến |

Downgrade không xoá `bus_migrator`, `bus_app`, `bus_app_runtime` và không trả quyền sở hữu bảng về `postgres`. Nếu cần trả lại: `ALTER TABLE ... OWNER TO postgres` bằng `postgres`.

Bản sao lưu cuối đã được chứng minh khôi phục được (mục 2).

## 8. Còn lại

| Việc | Trạng thái |
|---|---|
| Backend đang chạy từ phiên làm việc của Claude Code (nền) | Nên khởi động lại trong terminal của chủ dự án như trước. `.env` đã đúng, không cần đổi gì |
| `backend/.env` vẫn chứa `POSTGRES_USER`/`POSTGRES_PASSWORD` của superuser (không dùng khi đã có `DATABASE_URL`) | Đề xuất xoá hai dòng này khỏi `.env` của backend. Giữ mật khẩu `postgres` ở nơi quản trị. Cần chủ dự án quyết định |
| Mật khẩu `postgres` từng hiện trong đầu ra lệnh ở bước diễn tập | Chủ dự án quyết định giữ nguyên; ghi nhận rủi ro |
| Frontend dự án | Không chạy trong lúc migrate (cổng 5173 là của ứng dụng khác); không bị ảnh hưởng |
| Container `bus-g2-pg` (bản sao diễn tập, bản khôi phục thử) | Đã dừng, volume giữ lại; xoá khi được duyệt |
| Production thật (máy chủ, giám sát, sao lưu ngoài máy) | BLOCKED-INFRA, xem `PRODUCTION_READINESS_GAP.md` |
