# Role database và Row-Level Security (RLS)

Quyết định Q-01 (`docs/enterprise/DECISIONS.md`): nhiều công ty dùng chung một schema, mỗi bảng nghiệp vụ có `organization_id`, và PostgreSQL Row-Level Security là lớp cách ly thứ hai. Tài liệu này mô tả các role, cách đặt ngữ cảnh công ty, cách vận hành và giới hạn của cơ chế.

Mã nguồn liên quan:
- `backend/app/db/rls.py`: danh sách bảng, policy, hàm và quyền.
- `backend/alembic/versions/f2b3c4d5e6a7_add_row_level_security.py`: migration.
- `backend/app/core/tenancy.py`: đặt ngữ cảnh theo từng transaction.
- `backend/app/cli/db_roles.py`: tạo role runtime, cấp lại quyền, kiểm tra.
- `backend/app/core/startup.py`: backend production từ chối khởi động nếu role không bị RLS giới hạn.
- Test: `backend/tests/integration/test_rls.py`, `backend/tests/integration/test_startup_rls.py`.

## 1. Hai lớp cách ly

| Lớp | Ở đâu | Bắt được gì |
|---|---|---|
| 1. Ứng dụng | `tenancy.py`: mọi truy vấn ORM được thêm điều kiện `organization_id = <công ty của phiên>`; hàng mới được đóng dấu công ty; không có ngữ cảnh thì báo lỗi | Lỗi lập trình thông thường, trả 404 thay vì lộ dữ liệu |
| 2. Database | `FORCE ROW LEVEL SECURITY` và policy `tenant_isolation` trên 16 bảng nghiệp vụ, cùng bảng `organizations` | Truy vấn SQL thô, truy vấn quên bộ lọc, lỗi ở lớp 1 |

Test đột biến (mục 8) cho thấy mỗi lớp tự đứng được: tắt lớp 1 thì RLS vẫn chặn; tắt RLS thì lớp 1 vẫn chặn; tắt cả hai thì test cách ly báo lỗi.

## 2. Các role

| Role | Thuộc tính | Dùng cho |
|---|---|---|
| `POSTGRES_USER` (owner/migration) | Superuser của cluster, sở hữu mọi bảng. **Bỏ qua RLS** (superuser luôn bỏ qua) | Chỉ dịch vụ `db` và dịch vụ một lần `migrate`: Alembic, `db_roles`, `create_organization`, sao lưu/khôi phục |
| `bus_app_runtime` (nhóm) | `NOLOGIN NOSUPERUSER NOBYPASSRLS NOCREATEDB NOCREATEROLE NOREPLICATION`; do migration tạo | Nắm các quyền DML; không đăng nhập được |
| `APP_DB_USER`, ví dụ `bus_app` (runtime) | `LOGIN NOSUPERUSER NOBYPASSRLS NOCREATEDB NOCREATEROLE NOREPLICATION INHERIT`, thành viên `bus_app_runtime`, không sở hữu đối tượng nào | Backend khi chạy |

Quyền của nhóm runtime:
- `SELECT, INSERT, UPDATE, DELETE` trên 15 bảng nghiệp vụ, trong đó có `branches`.
- `audit_logs`: chỉ `SELECT, INSERT`. Nhật ký chỉ ghi thêm; runtime không sửa hay xoá được.
- `organizations`: `SELECT` và `UPDATE (name, updated_at)`. Không tạo, không xoá, không đổi `code`/`is_active`.
- Không có quyền nào trên `alembic_version`. Không có `TRUNCATE` (TRUNCATE bỏ qua RLS), DDL, `REFERENCES` hay `TRIGGER`.
- `EXECUTE` trên 4 hàm của mục 3.

Không có quyền nào được cấp cho `PUBLIC`.

## 3. Ngữ cảnh công ty

- Ngữ cảnh là biến `app.organization_id`, **chỉ trong transaction**. `tenancy.py` đặt nó bằng `set_config('app.organization_id', :id, true)`; tham số `true` nghĩa là "local". `tenancy.py` là nơi duy nhất trong `app/` làm việc này, có test kiểm tĩnh.
- Biến được đặt ở đầu **mỗi** transaction (sự kiện `after_begin` của Session) từ công ty đã gắn vào phiên. Kết thúc transaction (commit hoặc rollback), PostgreSQL tự xoá giá trị. Connection trả về pool không mang ngữ cảnh cũ.
- Công ty luôn lấy từ **tài khoản đã xác thực**, tức là token, rồi đọc `users.organization_id` qua `app_org_for_user`. Không bao giờ lấy từ body, query hay header. Không có endpoint nào đổi công ty của phiên.
- Giá trị là UUID truyền như tham số, không ghép chuỗi SQL. `set_organization` từ chối giá trị không phải `uuid.UUID`.
- **Thiếu ngữ cảnh thì bị từ chối, không trả rỗng:** policy gọi `app_current_org()`, hàm này báo lỗi `42501 tenant context is not set` khi biến trống. Giá trị không phải UUID cũng báo lỗi.
- Ba hàm `SECURITY DEFINER` (chủ sở hữu là owner, `search_path` cố định, không cấp cho `PUBLIC`) chỉ trả **một UUID** để tìm công ty trước khi có ngữ cảnh:
  - `app_org_for_email(text)`: đăng nhập, kiểm email trùng;
  - `app_org_for_user(uuid)`: xác thực token;
  - `app_org_for_code(text)`: công ty `default` cho đăng ký công khai; chỉ công ty đang hoạt động.

  Các hàm không trả dữ liệu nghiệp vụ nào.
- Đăng ký công khai tạo tài khoản `CUSTOMER` trong công ty `default` (không đổi so với trước).
- CLI và tác vụ nền: phải gọi `set_organization` với công ty rõ ràng. Hiện chưa có tác vụ nền nào dùng database (Q-04: background jobs chưa được duyệt). Một phiên không có công ty bị cả hai lớp từ chối (test `test_a_job_session_without_organization_reads_nothing`).

## 4. Giới hạn: RLS không bảo vệ khỏi điều gì

- **SQL tuỳ ý chạy bằng role runtime** (ví dụ SQL injection) có thể tự gọi `set_config` và chọn công ty khác. RLS không chặn được trường hợp này; có test ghi nhận rõ (`test_documented_limit_sql_as_the_runtime_role_can_choose_its_context`). Biện pháp giảm thiểu: mọi truy vấn dùng tham số (SQLAlchemy), không có SQL do người dùng gửi, role runtime có quyền tối thiểu (không DDL, không TRUNCATE, không xoá audit, không tạo công ty).
- **Owner/superuser bỏ qua RLS.** Vì vậy backend **không bao giờ** được chạy bằng `POSTGRES_USER`. Ở production, backend kiểm khi khởi động (`check_database_role`) và **từ chối khởi động** nếu role kết nối:
  - là superuser;
  - có `BYPASSRLS`;
  - sở hữu bảng;
  - hoặc nếu chưa bật `FORCE ROW LEVEL SECURITY` trên đủ 17 bảng.

  Ở môi trường development chỉ ghi cảnh báo.
- Chỉ đặt một biến session **không** phải là bảo đảm. Bảo đảm đến từ việc kết hợp: policy dùng biến chỉ có trong transaction, hàm báo lỗi khi thiếu, role không bypass được, và các test chạy bằng chính role đó.
- Email và số điện thoại tài khoản là duy nhất **trên toàn hệ thống**, không theo công ty. Vì RLS, bước kiểm trùng chỉ thấy công ty của mình; giá trị đã dùng ở công ty khác bị ràng buộc unique bắt lại và trả `409`, không trả `500`. Phản hồi không chứa thông tin công ty khác.
- Phân quyền theo chi nhánh **chưa có**: quy tắc hiển thị theo chi nhánh chưa được quyết định (BLOCKED, `docs/enterprise/DECISIONS.md`).

## 5. Triển khai (Docker Compose)

Trong `.env` (xem `.env.example`):

```bash
APP_DB_USER=bus_app                 # khác POSTGRES_USER và khác bus_app_runtime
APP_DB_PASSWORD=<sinh ngẫu nhiên>   # python3 -c "import secrets; print(secrets.token_urlsafe(32))"
```

`scripts/check_prod_env.py` báo lỗi khi thiếu hai biến này, mật khẩu yếu, mật khẩu trùng với bí mật khác, hoặc `APP_DB_USER` trùng `POSTGRES_USER`.

Thứ tự lệnh, với `dc` là `docker compose -f docker-compose.prod.yml --env-file .env`:

```bash
dc up -d db
dc run --rm migrate alembic upgrade head          # owner; tạo policy, hàm và nhóm bus_app_runtime
dc run --rm migrate python -m app.cli.db_roles ensure-runtime-login --name "$APP_DB_USER"
dc run --rm migrate python -m app.cli.db_roles verify --name "$APP_DB_USER"   # phải thoát mã 0
dc up -d                                          # backend kết nối bằng APP_DB_USER
```

- `ensure-runtime-login` đọc mật khẩu từ biến môi trường `APP_DB_PASSWORD`, nếu không có thì từ một dòng stdin. Mật khẩu không bao giờ là tham số dòng lệnh, không được in ra, và được trích dẫn bằng `psycopg.sql.Literal`. Chạy lại lệnh thì cập nhật mật khẩu và thuộc tính (`ALTER ROLE`).
- Đổi mật khẩu runtime: sửa `APP_DB_PASSWORD` trong `.env`, chạy lại `ensure-runtime-login`, rồi `dc up -d backend` (`dc restart` không đọc lại `.env`).
- Dịch vụ `migrate` thuộc profile `tools`, nên `dc up` không khởi động nó. Nó chỉ ở mạng nội bộ, không mở cổng, và là dịch vụ duy nhất ngoài `db` nhận mật khẩu owner (`scripts/check_deploy_config.py` kiểm điều này).
- `create_user` và `reset_password` chạy được bằng role runtime (`dc run --rm backend ...`). `create_organization` cần owner: `dc run --rm migrate python -m app.cli.create_organization ...`.

## 6. Sao lưu và khôi phục

- `pg_dump` chạy bằng owner nên thấy mọi công ty (superuser bỏ qua RLS). **Không** sao lưu bằng role runtime: bản sao lưu sẽ lỗi hoặc thiếu dữ liệu.
- Bản sao lưu chứa policy, trạng thái `ENABLE/FORCE ROW LEVEL SECURITY` và các hàm. Role là đối tượng của **cluster**, nên không có trong bản sao lưu.
- Khôi phục mặc định dùng `--no-owner --no-privileges` (`scripts/db-restore.ps1` và mục 6.4 của `PRODUCTION_DEPLOYMENT.md`), nên **quyền GRANT bị bỏ**. Sau mỗi lần khôi phục:

```bash
dc run --rm migrate python -m app.cli.db_roles apply-grants        # tạo lại nhóm nếu thiếu, cấp lại quyền, cài lại policy/hàm
dc run --rm migrate python -m app.cli.db_roles ensure-runtime-login --name "$APP_DB_USER"   # cluster mới: tạo role đăng nhập
dc run --rm migrate python -m app.cli.db_roles verify --name "$APP_DB_USER"
```

Chưa chạy `apply-grants` thì role runtime không có quyền trên bảng nào: mọi truy vấn của backend báo `permission denied`. Hệ thống ở trạng thái đóng, không bao giờ mở. Trường hợp này chưa được chạy thử trên stack Docker; chỉ `apply-grants` sau khi tắt RLS đã được kiểm (mục 8).

## 7. Downgrade

`alembic downgrade e1a2b3c4d5f6` gỡ policy, tắt RLS, thu hồi quyền và xoá 4 hàm. **Không** xoá dữ liệu. Nhóm `bus_app_runtime` và role đăng nhập được giữ lại, vì role là đối tượng của cả cluster; nếu cần thì owner tự xoá. Sau khi downgrade, backend production từ chối khởi động (RLS chưa bật). Phải chạy backend phiên bản cũ bằng owner, hoặc upgrade lại. Rollback mặc định vẫn là khôi phục bản sao lưu (`PRODUCTION_DEPLOYMENT.md` mục 7).

## 8. Kiểm chứng (2026-12-24)

Mọi kiểm chứng dưới đây chạy trên database cô lập, không chạy trên `ai_smart_bus` của máy phát triển:
- **Database test:** container PostgreSQL 18 tạm thời, dữ liệu trên tmpfs, không có volume, cổng `127.0.0.1` riêng.
- **Docker:** stack TASK 28, project `ai-smart-bus-t28`, volume `ai_smart_bus_t28_pgdata`.

| Kiểm tra | Kết quả |
|---|---|
| `alembic upgrade head`, `downgrade -1`, `upgrade head` trên database mới | Thành công |
| Toàn bộ test backend chạy **bằng role runtime** (`bus_app_test`: không superuser, không BYPASSRLS, không sở hữu bảng) | 708 passed (gồm 3 test khởi động) |
| `test_rls.py`: A/B chỉ đọc dữ liệu của mình; không INSERT/UPDATE/DELETE được dữ liệu công ty khác; thiếu hoặc sai ngữ cảnh thì bị từ chối; ngữ cảnh hết khi transaction kết thúc; pool và luồng song song không rò rỉ; 14 cách vượt RLS đều thất bại; thuộc tính role; mọi bảng có FORCE và policy; email trùng giữa công ty → 409 | 35 passed |
| Đột biến: tắt bộ lọc ORM | Test cách ly vẫn pass (RLS tự chặn) |
| Đột biến: tắt RLS | 12 test RLS thất bại; test khởi động phát hiện |
| Đột biến: tắt cả hai | Thêm 4 test cách ly API thất bại |
| Đột biến: không đặt ngữ cảnh database | 17 test thất bại (đóng an toàn) |
| Docker: migrate qua dịch vụ `migrate` trên dữ liệu có sẵn | Số hàng không đổi |
| Docker: `ensure-runtime-login`, `verify` | 4 container healthy; backend chạy bằng `bus_app` (không superuser) |
| Docker: smoke test qua proxy | 35/35, hai lần |
| Docker: thăm dò chéo công ty qua proxy và `psql` bằng `bus_app` | 18/18 |
| Log container có chứa mật khẩu runtime không | 0 dòng |

Lỗi tìm thấy và đã sửa trong quá trình này: đăng ký công khai bằng email đã dùng ở công ty khác trả `500` thay vì `409`. Nguyên nhân là bước kiểm trùng không thấy công ty khác; lỗi được sửa trong `services/account.py`.

## 9. Chạy test trên máy phát triển

Test **bắt buộc** chạy bằng role runtime. `tests/conftest.py` dừng ngay nếu `TEST_DATABASE_URL` là:
- superuser;
- role có `BYPASSRLS`, `CREATEROLE` hoặc `CREATEDB`;
- role sở hữu bảng.

Test cũng cần `TEST_OWNER_DATABASE_URL` trỏ tới **cùng database** bằng owner, để chuẩn bị và dọn dữ liệu nhiều công ty.

Cách đã kiểm: một container tạm, không ghi vào cluster PostgreSQL của máy.

```bash
docker run -d --rm --name bus-rls-pg -e POSTGRES_USER=bus_owner -e POSTGRES_PASSWORD=<ngẫu nhiên> \
  -e POSTGRES_DB=ai_smart_bus_rls_test -p 127.0.0.1:55433:5432 --tmpfs /var/lib/postgresql postgres:18-bookworm
# Git Bash: thêm MSYS_NO_PATHCONV=1 trước lệnh để /var/lib/postgresql không bị đổi đường dẫn
DATABASE_URL=<url owner> alembic upgrade head
DATABASE_URL=<url owner> APP_DB_PASSWORD=<ngẫu nhiên> python -m app.cli.db_roles ensure-runtime-login --name bus_app_test
TEST_DATABASE_URL=<url bus_app_test> TEST_OWNER_DATABASE_URL=<url owner> pytest
docker stop bus-rls-pg     # --rm và tmpfs: không còn gì lại
```

`ai_smart_bus_test` cũ trên PostgreSQL của máy dùng superuser `postgres`, nên conftest từ chối nó. Không tạo role trên cluster đó khi chưa có quyết định của chủ máy.
