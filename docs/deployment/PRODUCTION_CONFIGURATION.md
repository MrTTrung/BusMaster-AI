# Cấu hình production và quản lý bí mật (TASK 27)

Tài liệu cho người vận hành. Áp dụng cho `docker-compose.prod.yml`. Môi trường phát triển vẫn dùng `backend/.env` và (tuỳ chọn) `frontend/.env`. Hai tệp này chỉ có trên máy phát triển, không commit, và được tạo từ `backend/.env.example` và `frontend/.env.example`.

## 1. Ba loại biến

| Loại | Ý nghĩa | Quy tắc |
|---|---|---|
| **BÍ MẬT** | Lộ ra là mất an toàn | Chỉ nằm trong `.env` trên máy chủ (quyền `600`). Không commit, không chụp màn hình, không gửi qua chat. Không đưa vào image hay `VITE_*` |
| **Chỉ server** | Không bí mật nhưng chỉ backend, proxy hoặc database dùng | Không đưa vào `VITE_*` |
| **CÔNG KHAI** | Được biên dịch vào JavaScript, ai cũng đọc được | Mọi `VITE_*` thuộc loại này |

## 2. Danh sách biến của `docker-compose.prod.yml` (tệp `.env` gốc)

| Biến | Loại | Bắt buộc | Dùng ở | Ghi chú |
|---|---|---|---|---|
| `SECRET_KEY` | BÍ MẬT | Có | backend | Ký JWT. Ít nhất 32 ký tự ngẫu nhiên. Backend từ chối giá trị ngắn hoặc giá trị mẫu |
| `POSTGRES_PASSWORD` | BÍ MẬT | Có | db, backend | Ít nhất 24 ký tự, chỉ gồm `A-Z a-z 0-9 - _`. Backend production từ chối mật khẩu trống hoặc mặc định (`postgres`, ...) |
| `AI_API_KEY` | BÍ MẬT | Không | backend | Để trống thì AI tắt (trả 503, không tốn phí). Chỉ backend dùng; trình duyệt không bao giờ thấy |
| `POSTGRES_USER`, `POSTGRES_DB` | Chỉ server | Có | db, backend | Chữ, số, `_` |
| `DOMAIN` | Chỉ server | Có | proxy | Tên miền thuần, không kèm `https://`, cổng hay đường dẫn |
| `BACKEND_CORS_ORIGINS` | Chỉ server | Có | backend | JSON, ví dụ `["https://<DOMAIN>"]`. Không được dùng `*` |
| `TLS_CERT_DIR`, `ACME_WEBROOT` | Chỉ server | Có | proxy | Thư mục chứng chỉ và thư mục ACME (xem `HTTPS_TLS.md`) |
| `HTTP_PORT`, `HTTPS_PORT`, `HSTS_MAX_AGE` | Chỉ server | Không | proxy | Mặc định 80 / 443 / 300 |
| `BACKPLANE_SUBNET`, `PROXY_IP` | Chỉ server | Không | compose, backend | Backend chỉ tin header chuyển tiếp từ `PROXY_IP` |
| `APP_VERSION` | Chỉ server | Không | compose | Nhãn image, dùng khi rollback |
| `AI_PROVIDER`, `AI_MODEL` | Chỉ server | Không | backend | `gemini` hoặc `disabled`; model mặc định `gemini-3.5-flash-lite` |
| `VITE_SUPPORT_PHONE`, `VITE_SUPPORT_ZALO_URL` | CÔNG KHAI | Không | build frontend | Hiển thị cho khách hàng |
| `DEPLOYMENT_ENVIRONMENT` | Chỉ server | Không (mặc định `production`) | compose, backend | SM-K-Q3: `production` = kinh doanh thật, tổ chức demo không được tạo và không đăng nhập được; `staging` = cho phép tổ chức demo (vẫn không đặt vé được) dù `APP_ENV=production` |

Compose tự đặt cho backend: `APP_ENV=production`, `POSTGRES_SERVER=db`, `POSTGRES_PORT=5432`, `WEB_CONCURRENCY=1`, `FORWARDED_ALLOW_IPS=<PROXY_IP>`. Frontend luôn được build với `VITE_API_BASE_URL=""`, tức gọi `/api` cùng tên miền.

Các thiết lập khác của backend dùng giá trị mặc định trong `backend/app/core/config.py`, vì chúng là giới hạn kỹ thuật, không phải bí mật. Gồm các nhóm `LOGIN_*`, `REGISTER_*`, `AI_*` (giới hạn, TTL, token), `ACCESS_TOKEN_EXPIRE_MINUTES`, `REFRESH_TOKEN_EXPIRE_DAYS`, `DB_STARTUP_*`. Muốn đổi thì thêm dòng tương ứng vào phần `environment` của service `backend`; thay đổi đó cần được duyệt như một thay đổi cấu hình.

**Biến cho script sao lưu/khôi phục** (máy vận hành, không thuộc compose):
- `PGHOST`, `PGPORT`, `PGUSER`, `PGPASSWORD` (BÍ MẬT), `PGPASSFILE`;
- `PG_BIN`, `DB_BACKUP_DIR`, `DB_RESTORE_PROTECTED`.

Xem `DATABASE_BACKUP_RESTORE.md`.

**Logging:** không có biến cấu hình. Mọi service ghi ra stdout/stderr, Docker giữ log theo cấu hình 10 MB × 5 tệp.

## 3. Tạo cấu hình production lần đầu

```bash
cp .env.example .env
chmod 600 .env
python3 -c "import secrets; print(secrets.token_urlsafe(48))"   # dán vào SECRET_KEY
python3 -c "import secrets; print(secrets.token_urlsafe(32))"   # dán vào POSTGRES_PASSWORD
# điền DOMAIN, BACKEND_CORS_ORIGINS, TLS_CERT_DIR, ACME_WEBROOT, APP_VERSION
python3 scripts/check_prod_env.py .env                 # không in ra giá trị nào
python3 scripts/check_prod_env.py .env --check-files   # trên máy chủ: kiểm thêm tệp chứng chỉ
```

Sinh giá trị **ngay trên máy chủ** và dán thẳng vào `.env`. Không gửi giá trị qua email hay chat. Mỗi bí mật phải khác nhau; công cụ kiểm tra sẽ báo lỗi nếu hai bí mật trùng nhau.

`check_prod_env.py` báo lỗi khi:
- thiếu biến bắt buộc;
- `SECRET_KEY` ngắn hoặc là giá trị mẫu;
- mật khẩu database yếu, chứa ký tự không an toàn trong URL, hoặc trùng với bí mật khác;
- CORS dùng `*` hoặc `http://`;
- `DOMAIN` sai định dạng;
- `PROXY_IP` nằm ngoài subnet;
- `AI_PROVIDER` không được hỗ trợ;
- một biến `VITE_*` chứa bí mật.

Công cụ cũng cảnh báo khi tệp `.env` cho người khác đọc được, hoặc khi có biến lạ (có thể gõ sai tên).

## 4. Backend tự kiểm tra khi khởi động

Backend **từ chối khởi động** và in thông báo **không kèm giá trị** khi:
- `APP_ENV` không phải `development`, `test` hoặc `production` (ví dụ gõ nhầm `prod`);
- `DEPLOYMENT_ENVIRONMENT` không phải `local`, `staging` hoặc `production`, hoặc mâu thuẫn với `APP_ENV` (`production` cần `APP_ENV=production`; `APP_ENV=production` không chạy được với `local`);
- thiếu `SECRET_KEY`, hoặc khoá ngắn hơn 32 ký tự, hoặc là giá trị mẫu;
- ở production:
  - thiếu `BACKEND_CORS_ORIGINS`, hoặc có `*`;
  - không cấu hình mật khẩu database, hoặc dùng mật khẩu mặc định;
  - không kết nối được database sau `DB_STARTUP_MAX_ATTEMPTS` lần;
  - không bật được audit log.

Ngoài ra, các giá trị bí mật không xuất hiện trong `repr(settings)`.

## 5. Bí mật đi đâu và không đi đâu

| Nơi | Tình trạng (đã kiểm ở TASK 27) |
|---|---|
| Git | `.env`, `.env.*` (trừ `.env.example`), `*.dump` và `backups/` đều bị `.gitignore` chặn. Quét toàn bộ 103 commit: không có giá trị bí mật thật nào |
| Docker image | `.dockerignore` loại `.env*`, `.venv`, `tests`, dump, log. Image không chứa bí mật nào; bí mật được truyền vào lúc chạy qua biến môi trường |
| Bundle frontend | Chỉ có các `VITE_*` công khai. **Lưu ý:** mã đọc nguyên đối tượng `import.meta.env`, nên Vite đưa **mọi** biến `VITE_*` có trên máy build vào bundle. Build bằng Docker chỉ có 3 biến đã khai báo. Nếu build ở nơi khác, đảm bảo shell không có biến `VITE_*` nào khác |
| Log backend | Không in giá trị cấu hình bị từ chối. Lỗi database chỉ ghi tên loại lỗi. Access log của Uvicorn **không ghi query string** (bộ lọc `app/core/access_log.py`, TASK 27 Phase 9), vì `?search=` có thể chứa số điện thoại hoặc email. Vẫn ghi IP client, method, đường dẫn, mã trạng thái. Uvicorn không ghi header hay body. Kiểm bằng `backend/tests/test_access_log.py` (chạy uvicorn thật) |
| Log proxy | Access log không ghi query string, body hay header; có thêm kết quả upstream (`us=` mã trạng thái, `ua=` địa chỉ, `uct=`/`urt=` thời gian kết nối/trả lời) để chẩn đoán 502/504. Error log của Nginx trích **cả dòng request kèm query string** (TASK 28 xác nhận ở runtime), nên **mọi** `location` của proxy và của Nginx trong container frontend ghi error log mức `crit`; mức log của server giữ `warn` (TASK 28C). Nginx frontend dùng access log riêng `spa_noquery`, không ghi query và Referer. Kiểm bằng `scripts/check_deploy_config.py` (bộ phân tích `scripts/nginx_log_policy.py`, test `scripts/tests/`) và runtime (`TASK_28C_FIX_REPORT.md`). Khi thêm `location` mới phải thêm `error_log /dev/stderr crit;`, nếu không kiểm tĩnh sẽ FAIL. Vẫn xử lý log như dữ liệu có thể chứa thông tin cá nhân |
| `docker inspect`, `docker compose config` | **Có hiện bí mật** cho người có quyền dùng Docker trên máy chủ. Coi quyền Docker ngang quyền root; không dán kết quả của hai lệnh này ra ngoài |

## 6. Thay đổi và luân chuyển bí mật

Mọi lần đổi bí mật: sao lưu `.env` cũ vào nơi an toàn, đổi ngoài giờ cao điểm, chạy `check_prod_env.py` rồi mới áp dụng, ghi lại ngày đổi và người đổi (không ghi giá trị).

| Bí mật | Cách đổi | Ảnh hưởng |
|---|---|---|
| `SECRET_KEY` | Sửa `.env`, rồi `docker compose -f docker-compose.prod.yml --env-file .env up -d backend` | Mọi phiên đăng nhập mất hiệu lực, người dùng phải đăng nhập lại |
| `POSTGRES_PASSWORD` | **Đổi trong database trước**: `docker compose ... exec db psql -U <POSTGRES_USER> -d <POSTGRES_DB> -c "\password <POSTGRES_USER>"` (nhập mật khẩu mới khi được hỏi). Sau đó sửa `.env` và `up -d backend` | Đổi biến `POSTGRES_PASSWORD` trong `.env` **không** đổi mật khẩu của database đã có dữ liệu, vì biến này chỉ áp dụng khi volume được tạo lần đầu. Nếu chỉ sửa `.env`, backend sẽ không kết nối được |
| `AI_API_KEY` | Tạo khoá mới trong Google AI Studio hoặc Cloud Console, sửa `.env`, `up -d backend`, kiểm một câu hỏi AI, rồi **thu hồi khoá cũ** | Không gián đoạn nếu làm đúng thứ tự |
| Chứng chỉ TLS | Tự động qua certbot (xem `HTTPS_TLS.md`) | Không gián đoạn |

Tần suất luân chuyển định kỳ do chủ hệ thống quyết định. Đề xuất chưa được duyệt: `AI_API_KEY` và `POSTGRES_PASSWORD` mỗi 6–12 tháng; `SECRET_KEY` khi có sự cố hoặc khi người vận hành thôi việc.

## 7. Khi nghi ngờ bí mật bị lộ

1. Đổi ngay bí mật đó theo mục 6. Với `AI_API_KEY`: thu hồi khoá cũ trên Google trước, rồi kiểm tra mức sử dụng và chi phí bất thường.
2. Xác định phạm vi: lộ qua đâu (Git, log, ảnh chụp màn hình, máy cá nhân), từ khi nào, ai đã có thể xem.
3. Nếu bí mật đã bị commit, việc xoá lịch sử Git (viết lại lịch sử, force push) **cần chủ hệ thống duyệt**. Đổi bí mật vẫn là bước bắt buộc, vì bản sao cũ có thể đã bị lấy.
4. Ghi biên bản sự cố. Không ghi giá trị bí mật vào biên bản.

## 8. Giới hạn của việc kiểm tra

- Quét bí mật trong TASK 27 dùng hai cách: so khớp chính xác giá trị bí mật đang dùng, và biểu thức chính quy cho các dạng khoá phổ biến. Cách này **không chứng minh** được là không có bí mật nào khác, ví dụ bí mật không theo mẫu đã biết, hoặc nằm trong tệp nhị phân hay tệp đã nén.
- Công cụ chuyên dụng như gitleaks hay trufflehog **chưa được dùng**, vì chưa được duyệt cài đặt.
- Danh sách tệp gửi vào Docker build được tính bằng cách mô phỏng quy tắc `.dockerignore`, **chưa chạy `docker build` thật**.
- Bí mật vẫn nằm dạng văn bản trong `.env` và trong biến môi trường của container. Chuyển sang Docker secrets hoặc một kho quản lý bí mật là thay đổi kiến trúc, cần chủ hệ thống quyết định.
