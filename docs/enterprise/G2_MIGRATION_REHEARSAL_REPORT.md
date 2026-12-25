# G2: Sao lưu và diễn tập migration `ai_smart_bus`

Ngày 2026-12-25. Phạm vi được duyệt:
- sao lưu database thật;
- khôi phục vào bản sao cô lập;
- migration `c5e7a9d1f3b4 → d3e5f7a9b1c4` **chỉ trên bản sao**.

**Kết luận: PASS.**
- Sao lưu đọc được và khôi phục đúng.
- Migration trên bản sao chạy hết 12 revision, không lỗi, không mất hay đổi dữ liệu cũ.
- RLS và API hoạt động với role runtime.
- Database thật **không** bị migrate, không bị ghi.

Migration trên database thật cần phê duyệt riêng (mục 8).

## 1. Audit trước khi thao tác

| Mục | Giá trị |
|---|---|
| Nhánh, HEAD | `integration/full-product`, `5e145a1`; working tree sạch (trừ `.agent/`, `.agents/`, `docs/audit/` được giữ nguyên) |
| Cấu hình backend | `backend/.env`: `DATABASE_URL` trỏ `ai_smart_bus` tại `localhost:5432`, user `postgres`. Không đưa mật khẩu vào báo cáo |
| Database đích | `ai_smart_bus`, `localhost:5432`, PostgreSQL **18.6** (Windows) |
| Cách kết nối database thật | Chỉ qua một script đọc thông tin kết nối từ biến môi trường, buộc `default_transaction_read_only=on`, chỉ cho phép `psql` và `pg_dump`, dừng nếu không đúng `ai_smart_bus@localhost:5432` |

## 2. Preflight (G2.1)

| Kiểm tra | Kết quả |
|---|---|
| Phiên bản server | PostgreSQL 18.6; `pg_dump`/`pg_restore` 18.6 (cùng bản) |
| Kích thước database | 10 MB |
| Quyền sao lưu | User kết nối là superuser: đọc được mọi bảng |
| Dung lượng đĩa | Ổ C còn 46 GB trống, đủ |
| Kết nối khác đang mở | 1 phiên khác (công cụ hoặc backend cục bộ) |
| Alembic hiện tại | `c5e7a9d1f3b4` (đúng) |
| Alembic đích | `d3e5f7a9b1c4`, head duy nhất; 12 revision cần chạy, nối thẳng |
| Bảng, dữ liệu | 16 bảng. Số dòng: users 6, audit_logs 6, vehicles 2, customers 2, drivers 1, bookings 1, các bảng còn lại 0 |

Rà các migration sẽ chạy:

| Revision | Nội dung | Thao tác có thể phá dữ liệu |
|---|---|---|
| `e1a2b3c4d5f6` | Công ty, chi nhánh, `organization_id` trên mọi bảng nghiệp vụ | Thêm cột `organization_id` → gán mọi dòng cho công ty `default` → `NOT NULL`, FK, index. Unique toàn cục của biển số và số GPLX đổi thành unique theo công ty (nới ra, không mất dữ liệu). **Không xoá cột, không đổi kiểu** |
| `f2b3c4d5e6a7` | Bật RLS (FORCE) | Tạo role nhóm `bus_app_runtime` nếu chưa có (**cấp cụm server**, cần CREATEROLE). Không đụng dữ liệu |
| `a2c4e6f8b0d1` | `users.branch_id` (cho phép rỗng) | Không |
| 9 revision còn lại | Bảng mới: Shared Ride, vị trí, giấy tờ xe, hồ sơ, đánh giá, blog, chi phí xe, `is_demo`, căn cứ duyệt điểm dừng | Không (`NOT NULL` chỉ trên bảng mới) |

Không có `DROP TABLE`, `DROP COLUMN`, `DELETE`, `TRUNCATE` hay đổi kiểu cột. Các `ALTER TABLE` giữ khoá độc quyền trong vài giây, nên cần dừng ứng dụng khi chạy thật.

## 3. Sao lưu (G2.2)

| Mục | Giá trị |
|---|---|
| Công cụ | `pg_dump -Fc -Z 6 --serializable-deferrable` (ảnh chụp nhất quán), phiên chỉ đọc |
| Tệp | `C:\Users\ASUS\BusMasterBackups\g2\ai_smart_bus_20261225-045717Z_c5e7a9d1f3b4.dump` |
| Vị trí | Ngoài repo và ngoài OneDrive (không đồng bộ lên đám mây); thư mục chỉ chủ tài khoản đọc được (`icacls`). Tên có dấu thời gian, không ghi đè tệp nào |
| Kích thước, thời gian | 47 731 byte, khoảng 1 giây |
| SHA-256 | `6038de29493879155b2475cec0fa98f0204efbc986932c4c853960a5ffef6528` (tệp `.sha256` đi kèm, kiểm lại đạt) |
| Đọc được | `pg_restore --list`: 16 bảng, 16 mục dữ liệu; nguồn 18.6, công cụ 18.6 |
| Tệp đi kèm | `.rowcounts` (số dòng từng bảng), `.alembic` (`c5e7a9d1f3b4`) |

## 4. Khôi phục vào database cô lập (G2.3)

| Mục | Giá trị |
|---|---|
| Môi trường | Container Docker `bus-g2-pg` (PostgreSQL 18.7, cùng major 18), chỉ mở ở `127.0.0.1:55434`, volume riêng `ai_smart_bus_g2_rehearsal_pgdata`, nhãn `purpose=g2-migration-rehearsal` |
| Database | `ai_smart_bus_g2_rehearsal` |
| Mật khẩu | Sinh ngẫu nhiên, lưu ở tệp chỉ chủ tài khoản đọc được (ngoài repo) |
| Cách khôi phục | Kiểm SHA-256 → `pg_restore --no-owner --no-acl --single-transaction --exit-on-error`. Không giữ role và quyền của server thật |
| Kết quả | **RESTORE OK** |
| Số bảng, số dòng | 16 bảng, số dòng khớp từng bảng |
| Nội dung | md5 nội dung users, vehicles, bookings, customers, drivers, audit_logs (UTC) **khớp** với database thật |
| Alembic | `c5e7a9d1f3b4` |
| Ứng dụng | Không ứng dụng thật nào kết nối tới bản sao |

## 5. Diễn tập migration (G2.4)

Lệnh `alembic upgrade head` chạy qua một script kiểm tra: dừng nếu đích không phải `127.0.0.1:55434/ai_smart_bus_g2_rehearsal`.

| Kiểm tra | Kết quả |
|---|---|
| Migration | 12/12 revision, exit 0, **1,6 giây**, không lỗi SQL |
| Revision sau | `d3e5f7a9b1c4 (head)` |
| Dữ liệu cũ | md5 của **15 bảng cũ, tính trên đúng các cột gốc**: giống hệt trước migration |
| Số dòng bảng cũ | Không đổi |
| Gán công ty | 1 công ty `default`, `is_demo=false`, `is_active=true`; mọi dòng của mọi bảng cũ có `organization_id` = `default` (0 dòng thiếu) |
| Chi nhánh | `users.branch_id` đều rỗng (đúng: chưa gán) |
| Ràng buộc, index | 0 ràng buộc chưa hợp lệ, 0 index hỏng; tổng 35 bảng |
| Enum | `user_role`, `vehicle_status` (không đổi) |
| RLS | FORCE RLS trên 34 bảng |
| Role runtime | `db_roles ensure-runtime-login --name bus_g2_app` → `apply-grants` → `verify`: đạt |
| `schema_audit --runtime-role bus_g2_app` | **0 lỗi**, 24 cảnh báo index (cùng danh sách staging, `PRODUCTION_READINESS_GAP.md` §2.1) |

RLS với role runtime (`bus_g2_app`: không superuser, không BYPASSRLS):

| Kiểm tra | Kết quả |
|---|---|
| Không có ngữ cảnh công ty | Bị từ chối: `tenant context is not set` |
| Ngữ cảnh `default` | Thấy users 6, vehicles 2, bookings 1, customers 2 (đủ dữ liệu cũ) |
| Ngữ cảnh công ty khác | 0 dòng |
| Sau khi transaction kết thúc | Ngữ cảnh mất, lại bị từ chối |
| `TRUNCATE`, tắt FORCE RLS, đọc `alembic_version` | Đều bị từ chối |

API, chạy backend của nhánh tích hợp trên bản sao bằng role runtime:
- chỉ mở `127.0.0.1:8899`;
- `SECRET_KEY` dùng một lần, AI tắt;
- tạo một ADMIN tạm `g2.rehearsal.admin@example.com` **chỉ trong bản sao**.

Kết quả **17/17 PASS**:
- health;
- đăng nhập ADMIN;
- `/auth/me`: công ty `default`, không demo;
- tổng số qua API khớp dữ liệu cũ: users 7 (6 cũ + ADMIN tạm), vehicles 2, drivers 1, customers 2, bookings 1;
- đọc được đơn và xe cũ;
- branches và stops rỗng;
- `/site` `is_demo=false`;
- 404 có thông báo tiếng Việt; không token → 401.

Mật khẩu tài khoản cũ vẫn dùng được: mọi tài khoản cũ dùng bcrypt (`$2b$`), cùng cơ chế với mã hiện tại. Đã so tiền tố, không đọc giá trị hash.

Database thật sau toàn bộ quá trình:
- vẫn `c5e7a9d1f3b4`;
- 16 bảng, số dòng không đổi;
- không có bảng `organizations`;
- không có role `bus_app_runtime`.

## 6. Rủi ro và lưu ý cho lần chạy thật

| # | Rủi ro | Xử lý đề xuất |
|---|---|---|
| R1 | **Backend hiện kết nối bằng superuser `postgres`.** Superuser bỏ qua RLS, kể cả FORCE RLS, nên lớp cách ly thứ hai không có tác dụng | Sau migration: tạo login runtime (`db_roles ensure-runtime-login`), `apply-grants`, đổi `DATABASE_URL` của backend sang role đó. Chỉ dùng `postgres` để migrate |
| R2 | Migration tạo role cấp cụm `bus_app_runtime` trên server thật | Chấp nhận (đã thiết kế như vậy), ghi vào biên bản; role được giữ khi downgrade |
| R3 | `ALTER TABLE` cần khoá độc quyền; đang có một phiên khác kết nối | Dừng backend và công cụ đang kết nối trước khi chạy |
| R4 | **Mật khẩu `postgres` đã lộ** trong đầu ra lệnh của phiên làm việc này (lỗi phân tích chuỗi kết nối, chỉ trên màn hình; không vào tệp, commit hay báo cáo) | **Đổi mật khẩu `postgres`** và cập nhật `backend/.env` trước khi chạy thật |
| R5 | Bản sao chạy PostgreSQL 18.7, server thật 18.6 | Khác bản vá, cùng major; cú pháp migration không phụ thuộc bản vá |
| R6 | Dữ liệu có thể thay đổi giữa lúc diễn tập và lúc chạy thật | Sao lưu lại ngay trước khi chạy và so số dòng |
| R7 | Code hiện tại cần schema mới; database thật cũ hơn code | Chỉ chạy backend mới sau khi migrate xong |

## 7. Thời gian dừng dự kiến và rollback

**Thời gian dừng dự kiến: khoảng 10–15 phút.** Phần lớn là kiểm tra; migration chỉ khoảng 2 giây với dữ liệu hiện tại.

Trình tự:
1. Dừng backend.
2. Sao lưu mới, kèm kiểm SHA-256.
3. `alembic upgrade head`.
4. Tạo role runtime và `apply-grants`, rồi `verify` và `schema_audit`.
5. Đổi `DATABASE_URL` sang role runtime.
6. Khởi động backend, kiểm như mục 5.

**Rollback, theo thứ tự ưu tiên:**

1. **Lỗi trong lúc migrate.** Cả 12 revision chạy trong **một** transaction (`alembic/env.py` không bật `transaction_per_migration`; DDL của PostgreSQL có transaction). Lỗi ở bất kỳ đâu thì toàn bộ tự huỷ, database ở nguyên `c5e7a9d1f3b4`, không cần làm gì thêm.
2. **Lỗi phát hiện ngay sau migrate.** `alembic downgrade c5e7a9d1f3b4`. Chuỗi downgrade đã kiểm từng bước 21/21 trên database thử.
3. **Lỗi sau migrate, chưa có dữ liệu mới.** Khôi phục bản sao lưu ngay trước khi chạy vào một database **mới**, rồi trỏ backend cũ về database đó. Không xoá database thật khi chưa có phê duyệt riêng.
4. **Đã có dữ liệu mới sau go-live.** Không downgrade, vì downgrade xoá các bảng và cột mới. Sửa tiến (migration mới) hoặc khôi phục có chọn lọc.

Cả hai cách rollback để lại role `bus_app_runtime` trên server (vô hại, xoá tay nếu cần).

## 8. Kết luận và việc tiếp theo

**G2 PASS.** Đủ điều kiện xin phê duyệt migration database thật.

Chưa thao tác gì trên database thật ngoài đọc và sao lưu. Trước khi chạy thật cần:
1. Phê duyệt riêng cho migration `ai_smart_bus`.
2. Đổi mật khẩu `postgres` (R4).
3. Chọn thời điểm dừng ứng dụng.
4. Đồng ý đổi backend sang role runtime (R1).

Hiện trạng các tài nguyên của G2:

| Tài nguyên | Trạng thái |
|---|---|
| Container `bus-g2-pg` | Đã dừng, chưa xoá |
| Volume `ai_smart_bus_g2_rehearsal_pgdata` | Giữ lại để đối chiếu; xoá khi được duyệt |
| Bản sao lưu | Giữ nguyên |
