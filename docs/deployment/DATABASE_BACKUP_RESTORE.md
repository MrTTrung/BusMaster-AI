# Sao lưu và khôi phục cơ sở dữ liệu (TASK 27)

Tài liệu cho người vận hành AI Smart Bus. Công cụ nằm trong `scripts/`:

| Tệp | Việc làm |
|---|---|
| `scripts/db-backup.ps1` | Sao lưu một database ra tệp `pg_dump -Fc` có dấu thời gian, kiểm tra rồi ghi `.sha256` và `.manifest.json` |
| `scripts/db-restore.ps1` | Khôi phục tệp sao lưu vào một database **mới hoặc trống**, rồi đối chiếu bảng và số dòng |
| `scripts/db-common.ps1` | Hàm dùng chung (không chạy trực tiếp) |

Đã chạy thực tế trên Windows PowerShell 5.1 với PostgreSQL 18.6. Chưa chạy trên PowerShell 7 (Linux). Khi database chạy trong Docker, xem mục 9.

## 1. Điều kiện trước khi sao lưu

- Có công cụ client PostgreSQL **cùng hoặc mới hơn phiên bản server** (`pg_dump`, `pg_restore`, `psql`, `pg_isready`, `createdb`). Script tự tìm trong `-PgBin`, biến `PG_BIN`, `PATH`, rồi `C:\Program Files\PostgreSQL\<số lớn nhất>\bin`. Nếu `pg_dump` cũ hơn server, script dừng.
- Thông tin kết nối lấy từ biến chuẩn của PostgreSQL (`PGHOST`, `PGPORT`, `PGUSER`, `PGPASSWORD` hoặc tệp pgpass), hoặc đọc từ `backend\.env` bằng `-EnvFile`. **Mật khẩu không bao giờ là tham số dòng lệnh**, không được in ra, và được trả lại trạng thái cũ khi script kết thúc.
- Thư mục lưu trữ **nằm ngoài repo và ngoài thư mục đồng bộ đám mây** (OneDrive, Dropbox). Tệp sao lưu chứa dữ liệu khách hàng. Script cảnh báo nếu thư mục nằm trong repo Git hoặc thư mục đồng bộ.
- Tài khoản database chỉ cần quyền đọc toàn bộ bảng để sao lưu. Để khôi phục cần thêm quyền `CREATEDB`.

## 2. Sao lưu

```powershell
# Dùng thông tin kết nối trong backend\.env, database mặc định là POSTGRES_DB trong tệp đó
.\scripts\db-backup.ps1 -EnvFile backend\.env -OutputDir D:\bus-backups

# Hoặc chỉ định database và dùng biến môi trường có sẵn
$env:PGHOST = 'localhost'; $env:PGUSER = 'postgres'   # mật khẩu: PGPASSWORD hoặc pgpass
.\scripts\db-backup.ps1 -Database ai_smart_bus -OutputDir D:\bus-backups
```

Script làm theo thứ tự:
1. Kiểm tra kết nối (`pg_isready`, rồi `SELECT 1`) và phiên bản `pg_dump` so với server.
2. Ghi `ten_db_YYYYMMDD-HHMMSSZ.dump.partial` (giờ UTC).
3. Kiểm tra mã thoát của `pg_dump`.
4. Kiểm tra tệp: kích thước > 0, có header `PGDMP`, đọc được mục lục, và đọc lại **toàn bộ** phần dữ liệu để đếm số dòng từng bảng. Mọi bảng trong database phải có trong tệp.
5. Đổi tên sang `.dump`. **Không bao giờ ghi đè**: nếu đã có tệp trùng tên, script dừng.
6. Ghi `.dump.sha256` và `.dump.manifest.json`. Manifest gồm tên database, thời điểm, kích thước, SHA-256, phiên bản server và `pg_dump`, revision Alembic, số bảng, số dòng từng bảng. Manifest không chứa host, user hay mật khẩu.

Mã thoát 0 là `BACKUP OK`; mã 1 là lỗi. Khi lỗi, script chỉ xoá tệp `.partial` do chính lần chạy đó tạo ra.

## 3. Khôi phục vào database kiểm thử

```powershell
.\scripts\db-restore.ps1 -BackupFile D:\bus-backups\ai_smart_bus_20261223-081829Z.dump `
    -TargetDatabase ai_smart_bus_restore_check -CreateDatabase -EnvFile backend\.env
```

Script hiện kế hoạch khôi phục (server, database đích, tệp, số bảng và số dòng) rồi **yêu cầu gõ lại đúng tên database đích**. Khi chạy tự động thì dùng `-ConfirmTarget <cùng tên>`. Không có xác nhận thì không làm gì.

Các quy tắc an toàn được cài cứng, không có tuỳ chọn tắt:

| Quy tắc | Kết quả |
|---|---|
| Đích đã tồn tại và có bất kỳ đối tượng nào | Từ chối. Script không bao giờ xoá, làm sạch hay ghi đè database có dữ liệu |
| `-CreateDatabase` mà đích đã tồn tại | Từ chối |
| Đích không tồn tại và không có `-CreateDatabase` | Từ chối |
| Đích là `postgres`, `template0`, `template1`, database cấu hình trong `-EnvFile` (database của ứng dụng), `PGDATABASE`, `DB_RESTORE_PROTECTED` (danh sách cách nhau bằng dấu phẩy) hoặc `-ProtectedDatabases` | Từ chối |
| Tên database có ký tự ngoài chữ, số và `_` | Từ chối |
| SHA-256 không khớp tệp `.sha256` | Từ chối. Nếu thiếu `.sha256` thì cảnh báo và chỉ kiểm bằng cách đọc tệp |
| Tệp hỏng hoặc bị cắt cụt | Từ chối trước khi đụng tới server |

`pg_restore` chạy với `--exit-on-error --single-transaction`: hoặc khôi phục toàn bộ, hoặc không ghi gì. Mặc định thêm `--no-owner --no-privileges`, nên đối tượng thuộc về user đang khôi phục. Dùng `-KeepOwnership` nếu server đích có đủ các role như server nguồn.

Sau khi khôi phục, script so tập bảng và số dòng từng bảng với tệp sao lưu, và so revision Alembic với manifest. Lệch bất kỳ điểm nào thì báo `RESTORE FAILED` với mã thoát 1. Nếu script đã tạo database đích, database đó **được giữ lại để kiểm tra**, không bị xoá tự động.

## 4. Xác minh sau khi khôi phục

Script đã kiểm bảng, số dòng và Alembic. Nên kiểm thêm bằng tay:

```powershell
$psql = 'C:\Program Files\PostgreSQL\18\bin\psql.exe'
# Số bảng
& $psql -w -d ai_smart_bus_restore_check -Atc "SELECT count(*) FROM pg_tables WHERE schemaname='public'"
# Số dòng từng bảng (so với row_counts trong manifest)
& $psql -w -d ai_smart_bus_restore_check -Atc "SELECT relname, n_live_tup FROM pg_stat_user_tables ORDER BY 1"
# Revision Alembic (phải trùng alembic_revision trong manifest)
& $psql -w -d ai_smart_bus_restore_check -Atc "SELECT version_num FROM alembic_version"
```

Muốn so **nội dung** giữa database nguồn và bản khôi phục (chỉ làm khi nguồn không có ghi mới), so md5 của từng bảng trên cả hai phía:

```sql
SELECT count(*), md5(string_agg(t::text, E'\n' ORDER BY t::text)) FROM public.bookings t;
```

Kiểm Alembic bằng ứng dụng, đặt `DATABASE_URL` trỏ tới database vừa khôi phục **chỉ trong phiên PowerShell này**:

```powershell
cd backend
.\.venv\Scripts\python.exe -m alembic current     # phải là <revision> (head)
```

Rồi chạy thử backend trên database đó (cổng khác cổng thật), gọi `/api/v1/health`, đăng nhập và mở danh sách xe, đặt chỗ. Phải dừng backend thử trước khi chuyển hệ thống.

**Lưu ý khi so schema bằng `pg_dump --schema-only`:** bốn ràng buộc CHECK dạng `cột = ANY (ARRAY[...])`, gồm `ck_driver_applications_status`, `ck_incidents_category_allowed`, `ck_incidents_type_allowed` và `ck_refunds_status_allowed`, sẽ khác nhau về **chuỗi hiển thị** sau khi khôi phục. PostgreSQL phân tích lại biểu thức và đặt phép ép kiểu vào từng phần tử. Giá trị được phép không đổi. TASK 27 đã kiểm bằng cách ghi thử giá trị sai và giá trị đúng: cả hai database đều từ chối và chấp nhận giống hệt nhau.

## 5. Khôi phục hệ thống thật (production)

Script **không khôi phục đè lên database đang dùng**. Quy trình:

1. Thông báo bảo trì. Dừng backend để không còn ghi mới.
2. Sao lưu database hiện tại, kể cả khi nó đang lỗi: `db-backup.ps1 -Database <db hiện tại>`. Đây là đường lui.
3. Khôi phục bản cần dùng vào database **mới**, ví dụ `ai_smart_bus_restored_20261223`, bằng `db-restore.ps1 -CreateDatabase`.
4. Xác minh theo mục 4. Đối chiếu revision Alembic với phiên bản ứng dụng sẽ chạy.
5. Đổi `POSTGRES_DB`/`DATABASE_URL` của backend sang database mới, khởi động backend, kiểm `/api/v1/health` và chạy smoke test.
6. Giữ nguyên database cũ cho tới khi chủ hệ thống xác nhận. Việc xoá hoặc đổi tên database cũ do người vận hành quyết định và làm bằng tay, sau khi đã có bản sao lưu ở bước 2.

Dữ liệu ghi sau thời điểm của bản sao lưu sẽ không có trong bản khôi phục. Phải chấp nhận rõ khoảng mất mát này trước bước 5.

## 6. Khi khôi phục thất bại

| Tình huống | Cách xử lý |
|---|---|
| `SHA-256 mismatch` hoặc lỗi đọc tệp | Tệp bị hỏng hoặc bị sửa. Lấy bản sao khác (ngoại vi). Không dùng tệp này |
| `pg_restore failed ... rolled back` | Không có gì được ghi (single transaction). Database đích (nếu do script tạo) vẫn trống, đọc lỗi rồi xử lý. Lỗi thường gặp: thiếu role khi dùng `-KeepOwnership`, `pg_restore` cũ hơn bản dump, thiếu extension |
| `Verification failed` | Không chuyển hệ thống sang database này. Giữ nguyên để điều tra |
| Database tạm còn lại sau lỗi | Xoá bằng tay sau khi đã chắc đó là database tạm: `psql -w -d postgres -c "DROP DATABASE ten_db_tam"`. Trên máy dùng Windows Application Control, `dropdb.exe` có thể bị chặn; `psql` thì không |

## 7. Lưu trữ và bảo vệ tệp sao lưu

- Mỗi bản sao lưu gồm **ba tệp** (`.dump`, `.dump.sha256`, `.dump.manifest.json`) và phải giữ chúng cùng nhau.
- Chép ra **ít nhất một nơi khác máy chủ database**: ổ ngoài hoặc kho lưu trữ có kiểm soát truy cập. Một bản sao lưu nằm cùng máy với database không bảo vệ được khi máy hỏng.
- Giới hạn quyền đọc thư mục sao lưu, chỉ cho tài khoản vận hành. Ví dụ trên Windows (chạy bằng tài khoản quản trị, kiểm tra kỹ trước khi áp dụng):
  `icacls D:\bus-backups /inheritance:r /grant:r "<tài khoản vận hành>:(OI)(CI)F"`
- Nếu lưu ngoài máy, nên mã hoá tệp (BitLocker cho ổ ngoài, hoặc mã hoá ở kho lưu trữ).
- **Chính sách giữ bản sao lưu là quyết định của chủ hệ thống.** Đề xuất để cân nhắc, chưa được duyệt: 7 bản hằng ngày, 4 bản hằng tuần, 12 bản hằng tháng. Script không tự xoá bản cũ; việc xoá làm bằng tay hoặc bằng công cụ được duyệt sau này.
- Định kỳ, ví dụ mỗi tháng, **khôi phục thử** một bản vào database tạm theo mục 3–4. Sao lưu chưa từng khôi phục thử thì chưa được tính là sao lưu hợp lệ.
- `.gitignore` đã chặn `*.dump`, `*.dump.partial` và `backups/`. Không bao giờ commit tệp sao lưu.

## 8. Rủi ro và giới hạn

- Sao lưu là ảnh chụp tại một thời điểm (`pg_dump` dùng một snapshot nhất quán). Không có sao lưu liên tục (WAL/PITR), nên mất dữ liệu tối đa bằng khoảng cách giữa hai lần sao lưu.
- Chưa có lịch chạy tự động. Lên lịch (Task Scheduler/cron) là việc của người vận hành, sau khi chủ hệ thống quyết định tần suất.
- Chỉ sao lưu một database. Role và cấu hình server (`pg_hba.conf`, `postgresql.conf`) không nằm trong tệp. Muốn sao lưu role thì dùng `pg_dumpall --roles-only` riêng.
- Manifest đếm số dòng từ chính tệp sao lưu, nên luôn nhất quán với tệp. So với database đang chạy thì có thể lệch vì có ghi mới sau khi sao lưu.
- Chưa kiểm thử với dữ liệu lớn. Bước đọc lại toàn bộ tệp để đếm dòng làm thời gian chạy tăng tuyến tính theo dung lượng.
- `db-backup.ps1`/`db-restore.ps1` chỉ mới chạy thực tế trên Windows PowerShell 5.1.

## 9. Database chạy trong Docker

Hai script trong tài liệu này kết nối PostgreSQL qua mạng (`PGHOST`/`PGPORT`). Trong `docker-compose.prod.yml`, database không mở cổng nào và chỉ nằm trên mạng nội bộ, nên script **không với tới được**.

Khi database chạy trong Docker, làm theo `PRODUCTION_DEPLOYMENT.md` mục 6. Mục đó dùng `pg_dump`/`pg_restore`/`psql` bên trong container `db` và giữ cùng các nguyên tắc của tài liệu này:
- định dạng `-Fc`;
- không ghi đè tệp;
- kiểm header, mục lục và đọc lại toàn bộ dữ liệu;
- tệp `.sha256` cùng định dạng;
- chỉ khôi phục vào database mới, có xác nhận tên;
- `--single-transaction --exit-on-error --no-owner --no-privileges`;
- so số dòng sau khi khôi phục.

**Row-Level Security (từ migration `f2b3c4d5e6a7`).** Sao lưu luôn chạy bằng owner (`POSTGRES_USER`), vì owner thấy mọi công ty. Bản sao lưu chứa policy và trạng thái RLS, nhưng không chứa role (role thuộc cluster). Vì `--no-privileges`, sau khi khôi phục phải chạy `python -m app.cli.db_roles apply-grants` bằng owner trên database vừa khôi phục. Trên cluster mới, chạy thêm `ensure-runtime-login`. Chi tiết: `docs/deployment/DATABASE_ROLES_RLS.md` mục 6. Với script PowerShell của Phase 1 trên máy phát triển, chạy lệnh đó với `DATABASE_URL` trỏ tới database khôi phục.

Các lệnh Docker đó **chưa chạy thử** (máy kiểm thử của TASK 27 không có Docker).

## 10. Bằng chứng kiểm chứng (TASK 27, 2026-12-23)

Chạy thực tế trên PostgreSQL 18.6 cục bộ, chỉ với hai database tạm `ai_smart_bus_t27_src` và `ai_smart_bus_t27_restore`, dùng dữ liệu giả. Database phát triển `ai_smart_bus` không bị đụng tới.

| Bước | Kết quả |
|---|---|
| Tạo database nguồn tạm, `alembic upgrade head` | 9 migration, `c5e7a9d1f3b4 (head)` |
| Dữ liệu giả | 16 bảng, 430 dòng. Có tiếng Việt có dấu, emoji, xuống dòng, tab, `\`, dấu nháy, NULL, JSONB, số thập phân, thời gian có múi giờ |
| `db-backup.ps1` | `BACKUP OK`, 68 KB, đọc lại đủ 16 bảng / 430 dòng, ghi SHA-256 và manifest |
| Sao lưu, 3 ca âm | Trùng tên tệp: từ chối, 40 tệp có sẵn không đổi. Database không tồn tại: từ chối. Sai cổng: từ chối. Không tạo tệp nào |
| Khôi phục, 10 ca âm | Thiếu xác nhận, xác nhận sai, database được bảo vệ (tham số và `-EnvFile`), đích có dữ liệu, `-CreateDatabase` trên database có sẵn, SHA-256 lệch, tệp cắt cụt, thiếu tệp, tên không hợp lệ: đều từ chối với mã 1, "Nothing was changed". Danh sách database và dấu vân tay dữ liệu nguồn không đổi |
| `db-restore.ps1` vào database mới | `RESTORE OK`: 16/16 bảng, 430/430 dòng, 0 bảng lệch, Alembic `c5e7a9d1f3b4` |
| So nội dung nguồn và bản khôi phục | md5 của mọi dòng ở cả 16 bảng trùng khớp. Cột, index, enum trùng khớp. 160/160 ràng buộc, trong đó 4 CHECK khác chuỗi hiển thị (xem mục 4); ghi thử cho thấy hành vi giống hệt |
| Ứng dụng trên bản khôi phục | `alembic current` = head. `/api/v1/health` báo database `connected`. Đăng nhập ADMIN giả: 200; sai mật khẩu: 401; tài khoản bị khoá: 403. API trả 8 xe, 5 tài xế, 30 khách, 60 đặt chỗ, 40 chuyến, đúng như nguồn. Ghi chú có ký tự đặc biệt giữ nguyên từng ký tự |
| Rò rỉ bí mật | Mật khẩu database không xuất hiện trong bất kỳ log hay tệp kết quả nào |
