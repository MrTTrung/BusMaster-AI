# TASK 28: Kiểm chứng Docker runtime – Báo cáo

Báo cáo cho chủ dự án và người duyệt kỹ thuật: AI Smart Bus có build và chạy được bằng Docker một cách an toàn chưa, kiểm bằng gì, còn thiếu gì trước staging.

| | |
|---|---|
| Ngày | 2026-12-24 |
| Nhánh / HEAD | `feature/frontend-integration` / `2a985aa` (không đổi; TASK 28 **không commit, không push**) |
| Máy | Windows 11 (bản Insider), Docker Desktop, WSL 2. Không phải máy chủ Linux |
| Kết luận | **DOCKER RUNTIME PASS — READY FOR STAGING VALIDATION** (không phải production ready) |

---

## A. Tóm tắt

- Hai image (backend, frontend) build thành công ngay lần đầu. Stack 4 service (`db`, `backend`, `frontend`, `proxy`) chạy bằng chính `docker-compose.prod.yml`, với:
  - database PostgreSQL **cô lập trong container**, tên `ai_smart_bus_docker_test`, volume riêng;
  - Nginx thật với chứng chỉ **tự ký** cho tên miền thử `bus.t28.test`;
  - cổng chỉ mở trên `127.0.0.1`;
  - AI tắt (`AI_PROVIDER=disabled`).
- Ứng dụng chạy thật, không chỉ ở trạng thái `Up`:
  - smoke test qua proxy đạt 36/36 ở lần đầu, các lần sau 35/35;
  - Chrome headless đăng nhập được qua giao diện (7/7);
  - healthcheck phản ánh đúng khi database mất;
  - backend từ chối chạy khi không có database và được restart policy khởi động lại;
  - dữ liệu còn sau `down`/`up`.
- **Một lỗi bảo mật được xác nhận.** Error log của Nginx ghi nguyên query string, có thể chứa số điện thoại hoặc email, khi upstream lỗi (502/504) hoặc body quá lớn (413). TASK 28 sửa cho hai location có proxy. Review TASK 28B tái hiện thêm ở redirect HTTP và location 404. TASK 28C xử lý mọi location của proxy và cả Nginx trong container frontend, kiểm lại ở runtime (mục H và K).
- **Database phát triển `ai_smart_bus` không bị truy cập:** không có phiên mới, không có dòng nào bị ghi (mục G).
- **Đủ điều kiện bắt đầu staging validation. Chưa production ready:** chưa có máy chủ Linux, tên miền, chứng chỉ thật, sao lưu/khôi phục trong Docker, rollback, giám sát.

## B. Môi trường

| Thành phần | Giá trị |
|---|---|
| Windows | 11 Home Single Language, build 26300.10251 (Insider, ngoài danh sách Docker hỗ trợ chính thức) |
| WSL | 3.0.5.0, kernel 6.18.58.1, WSL 2 |
| Docker | Desktop 4.103.0; Engine 29.10.2, `linux/amd64`; Compose v5.8.1; Kubernetes tắt |
| Tài nguyên Docker | 12 CPU, khoảng 8 GB RAM (mặc định Docker Desktop); compose không đặt giới hạn |
| Image nền | `python:3.11-slim-bookworm`, `node:22-bookworm-slim`, `nginxinc/nginx-unprivileged:stable-alpine`, `postgres:18-bookworm` (18.7). Chưa ghim digest |

## C. An toàn Git

- **Trước:** `feature/frontend-integration`, HEAD = `origin` = `2a985aa`, không lệch. Untracked: `.agent/`, `.agents/`, 20 ảnh trong `docs/audit/` (của phiên khác).
- **Sau:** HEAD vẫn `2a985aa`. Không commit, push, reset, stash hay checkout.
- **Tệp TASK 28 sửa (chưa stage):**

  | Tệp | Thay đổi |
  |---|---|
  | `deploy/nginx/templates/default.conf.template` | `error_log /dev/stderr crit;` trong hai `location` có proxy, kèm chú thích; sửa dòng chú thích đầu tệp |
  | `deploy/nginx/nginx.conf` | Access log thêm `us=$upstream_status ua=$upstream_addr uct=$upstream_connect_time urt=$upstream_response_time`; sửa chú thích |
  | `scripts/check_deploy_config.py` | 2 kiểm tra mới: location có proxy phải ghi error log mức `crit`; format access log không có biến mang query và phải có `$upstream_status` |
  | `docker-compose.prod.yml`, `backend/Dockerfile`, `frontend/Dockerfile`, `deploy/nginx/snippets/tls.conf` | Chỉ sửa dòng chú thích "NOT TESTED" cho đúng với kết quả TASK 28 |
  | `docs/deployment/PRODUCTION_VALIDATION_CHECKLIST.md` | Thêm phần "Cập nhật TASK 28" ở nhóm B–F, H.5, tổng kết; nhãn `PASS (Docker cục bộ)` |
  | `docs/deployment/PRODUCTION_CONFIGURATION.md` | Dòng "Log proxy" mô tả bản sửa |
  | `docs/deployment/TASK_28_DOCKER_RUNTIME_REPORT.md` | Mới: báo cáo này |

- **Không sửa trong repo:** mã backend/frontend, `.env.example`, tests.
- **Ngoài repo** (thư mục tạm của phiên, không commit): file env giả, override, chứng chỉ tự ký, script smoke test, log bằng chứng.

## D. Docker build

| Image | Kết quả | Thời gian | Kích thước | Kiến trúc | User |
|---|---|---|---|---|---|
| `ai-smart-bus-backend:t28` | PASS | 53 s (lần đầu, tải image nền) | 389 MB | linux/amd64 | `app` (uid 10001) |
| `ai-smart-bus-frontend:t28` | PASS | 30 s | 92,3 MB | linux/amd64 | uid 101 |

Kiểm nội dung image bằng container tạm, chạy `--network none`:
- **Backend:**
  - `/app` chỉ có `app`, `alembic`, `alembic.ini`;
  - không có `tests`, `.env`, `*.pem`, `*.key`, `*.dump`, không có tệp `.pyc`;
  - user `app` không ghi được vào mã nguồn;
  - có đủ fastapi 0.168.1, uvicorn 0.32.0, sqlalchemy 2.0.36, alembic 1.14.0, psycopg 3.2.3;
  - Python 3.11.18, `APP_ENV=production`.
- **Frontend:** 91 tệp tĩnh, không có Node, không có source map, không có tên biến chỉ ở server, không có `localhost:8000`.
- **Log build:** 0 giá trị bí mật. So khớp 2 bí mật giả của TASK 28 và 3 giá trị của `backend/.env`.
- **Cảnh báo duy nhất trong log build:** `useradd: uid 10001 > SYS_UID_MAX`. Vô hại, uid được chọn có chủ đích.

Các tệp TASK 28 sửa sau khi build chỉ đổi chú thích trong Dockerfile. Stack được chạy lại lần cuối bằng đúng các tệp cuối cùng (mục E).

## E. Runtime

**Cách chạy.** Compose project riêng `ai-smart-bus-t28`, gồm:
- `docker-compose.prod.yml` không đổi;
- một override cục bộ ngoài repo, chỉ đổi hai thứ: volume `pgdata` sang `ai_smart_bus_t28_pgdata`, và cổng proxy sang `127.0.0.1:18080/18443`;
- một file env giả.

Migration chạy riêng bằng `run --rm backend alembic upgrade head`, đúng quy trình trong `PRODUCTION_DEPLOYMENT.md`.

| Hạng mục | Kết quả |
|---|---|
| Khởi động | `up -d`: 4 service `healthy` sau 10–20 s; proxy chờ backend và frontend `healthy` (thứ tự phụ thuộc đúng) |
| Healthcheck backend | Trả 0 khi database chạy, trả 1 khi database dừng (health báo `error: OperationalError`) |
| Mạng | `backplane` `internal: true` (172.30.0.0/24), proxy cố định 172.30.0.10; `db` và `frontend` không ra được Internet; chỉ proxy publish cổng |
| Cổng trên máy | Chỉ `127.0.0.1:18080` và `127.0.0.1:18443` (Docker). Cổng 5432 trên máy là PostgreSQL của Windows, không phải container |
| Database | Backend kết nối `host=db db=ai_smart_bus_docker_test`, `current_database()` khớp; Alembic lên `c5e7a9d1f3b4`, 16 bảng |
| Smoke test qua proxy | Lần đầu 36/36; sau khi sửa Nginx 35/35; sau `down`/`up` 35/35; lần cuối với tệp cuối cùng 35/35. Lần đầu có thêm bước đăng ký tài khoản giả, các lần sau dùng lại tài khoản đó |
| Trình duyệt (Chrome headless) | Lần đầu 7/7 và lần cuối 7/7: trang đăng nhập hiển thị, đăng nhập bằng tài khoản giả gọi `POST /api/v1/auth/login` → 200, 0 vi phạm CSP, 0 request lỗi, không có 5xx |
| Database dừng ngắn | Backend chờ (`database not reachable (attempt n/10)`), lên `healthy` khi database chạy lại, không phải restart |
| Database dừng hẳn | Sau 10 lần thử (khoảng 100 s): `StartupError … refusing to start without the audit trail`; Docker khởi động lại (`RestartCount` 1); `healthy` khi database lên lại |
| Dữ liệu bền | `down` (không `-v`) rồi `up`: số dòng `users`/`audit_logs` và revision Alembic giữ nguyên; tài khoản giả vẫn đăng nhập được |

**Các bước trong smoke test.**
- *HTTP:*
  - Host lạ → đóng kết nối (444);
  - Host đúng → 301 tới `https://DOMAIN`, giữ đường dẫn và query;
  - tệp ACME 200.
- *TLS:* SNI lạ bị từ chối bắt tay; TLS 1.2 và 1.3 được nhận; TLS 1.1 bị từ chối.
- *Frontend:*
  - `/` trả về app shell;
  - asset có cache `immutable`;
  - route SPA trả `index.html`;
  - tệp thiếu → 404.
- *API:*
  - health `ok`/`connected`;
  - 4 đường dẫn tài liệu API → 404;
  - không token → 401.
- *CORS:* origin đúng được phép; origin lạ không có `Access-Control-Allow-Origin`.
- *Xác thực:*
  - đăng ký 201, đăng nhập 200, `/auth/me` 200 với role customer;
  - customer gọi endpoint nhân viên → 403;
  - sai mật khẩu → 401;
  - thêm trường lạ → 422;
  - endpoint AI khi AI tắt → không 5xx.
- *Giới hạn body:* 13 MB → 413.
- *Log:* access log của proxy và backend không có query, token, cookie; `X-Forwarded-For` do client gửi không được tin.

## F. Bảo mật

| Hạng mục | Kết quả |
|---|---|
| Quyền container | Backend, frontend, proxy: non-root, `CapDrop [ALL]`, `no-new-privileges:true`; backend root filesystem chỉ đọc; không container nào `privileged`. Tiến trình chính của `db` chạy uid 999; `db` không `cap_drop` (thiết kế TASK 27) |
| Bí mật trong log | 4 container: 0 giá trị bí mật, 0 PII của tài khoản giả, 0 chuỗi giống JWT |
| Bí mật trong `docker inspect` | `POSTGRES_PASSWORD` (db, backend) và `SECRET_KEY` (backend) hiện ở dạng văn bản, vì bí mật đi qua biến môi trường. Giới hạn đã biết từ TASK 27; giải pháp là Docker secrets hoặc secret manager (`PENDING`) |
| Header Nginx | CSP, `X-Frame-Options DENY`, `nosniff`, `Referrer-Policy`, `Permissions-Policy`, COOP, HSTS `max-age=300`, trên cả HTML lẫn asset; header `Server` không có phiên bản |
| CORS | Chỉ origin cấu hình được phép |
| PostgreSQL | Không publish cổng; chỉ ở mạng nội bộ; `password_encryption = scram-sha-256`; kết nối mạng phải dùng scram. `trust` chỉ cho kết nối bên trong container (mặc định của image) |
| IP client | Backend ghi địa chỉ do Nginx đặt, không phải giá trị client gửi. Trên Docker Desktop địa chỉ này là cổng NAT `172.19.0.1`. IP thật trên Linux: `NOT TESTED` |
| Error log Nginx | Mục H lỗi 1 và mục K: sau TASK 28C, mọi location (proxy và frontend) ghi error log mức `crit`; runtime 16 tình huống, 0 lần lộ |

Đây là kết quả kiểm thử trên một máy, không phải bảo đảm bảo mật tuyệt đối.

## G. An toàn database

| Kiểm tra | Kết quả |
|---|---|
| Biến môi trường của shell có thể ghi đè giá trị Compose | Không có biến nào (`POSTGRES_*`, `DATABASE_URL`, `DOCKER_HOST`, … ở mức Process/User/Machine) |
| `.env` ở thư mục gốc repo | Không tồn tại; TASK 28 dùng file env riêng ngoài repo |
| Cấu hình Compose đã gộp (12 kiểm tra tự động, 0 FAIL) | backend `POSTGRES_SERVER=db`, `POSTGRES_DB=ai_smart_bus_docker_test`; không truyền `DATABASE_URL`; không biến nào bằng `ai_smart_bus` hay trỏ `localhost`/`host.docker.internal`; volume `ai_smart_bus_t28_pgdata` (không phải `ai_smart_bus_pgdata`) |
| Image | Không có `.env`. Mặc định của mã là `localhost`/`ai_smart_bus`, nhưng trong container `localhost` là chính container đó |
| Trong container | Backend in `host=db db=ai_smart_bus_docker_test`; `current_database()` = `ai_smart_bus_docker_test`; database server trong container chỉ có `ai_smart_bus_docker_test` cùng các database hệ thống |
| Volume | Tạo mới `ai_smart_bus_t28_pgdata`, có nhãn `task=TASK28` (trước đó Docker không có volume nào); giữ lại sau TASK 28 |
| `ai_smart_bus` | Đọc `pg_stat_database` qua database `postgres` trước, sau và cuối TASK 28: `sessions` giữ **10**; `tup_inserted/updated/deleted` giữ **0/0/0**. `xact_commit` (701 → 739) và `tup_fetched` tăng mà không có phiên mới, giống hoạt động nền đã ghi nhận ở TASK 27. Danh sách database không đổi |
| `ai_smart_bus_test` | Không dùng; `sessions` giữ 579 |

## H. Các lỗi

| # | Lỗi | Mức | Nguyên nhân | Trạng thái |
|---|---|---|---|---|
| 1 | Error log Nginx ghi query string (có thể chứa số điện thoại, email) khi upstream lỗi hoặc body quá lớn | High (lộ dữ liệu cá nhân vào log) | Nginx trích nguyên dòng request trong mọi thông báo lỗi; khi upstream không trả lời, query còn xuất hiện lần nữa ở trường `upstream:`. TASK 27 chỉ suy đoán rủi ro này; TASK 28 tái hiện được (504, 413) | **TASK 28:** hai `location` có proxy chỉ ghi error log mức `crit`; access log thêm thông tin upstream; kiểm lại: backend dừng (502), frontend dừng (502), 413 vào `/api/` → 0 lần lộ. **Chưa đủ:** "đối chứng" ở location ACME thực chất cho thấy location không có proxy vẫn lộ. **TASK 28B** tái hiện thêm ở redirect HTTP và location 404. **TASK 28C** xử lý mọi location còn lại và Nginx của frontend (mục K) |
| 2 | Mất câu chữ lý do lỗi của Nginx (từ chối hay quá giờ) ở các location có proxy | Low | Hệ quả của bản sửa 1 | Chấp nhận: dùng mã 502/504, `uct=`/`urt=` và log backend thay thế |
| 3 | `docker inspect` hiện bí mật | Medium | Bí mật truyền qua biến môi trường | Chưa sửa; cần quyết định về secret manager (H.5) |
| 4 | Một lần thử kết nối database của backend mất khoảng 10 s khi host database không tồn tại, nên 10 lần thử mất khoảng 100 s chứ không phải 30 s | Low | Thời gian chờ kết nối của driver cộng 3 s nghỉ | Ghi nhận, không sửa: hành vi vẫn đúng (chờ rồi từ chối) |

Không có lỗi nào chặn build hay runtime.

## I. Bằng chứng

**Lệnh chính** (qua wrapper `docker compose -p ai-smart-bus-t28 -f docker-compose.prod.yml -f <override> --env-file <env giả>`):
- `config`;
- `build backend`, `build frontend`;
- `up -d db`;
- `run --rm --no-deps backend alembic heads | current | upgrade head`;
- `up -d`, `ps`, `stop`/`start`;
- `up -d --force-recreate --no-deps proxy`;
- `down` (không `-v`).

Kèm theo:
- `docker exec … nginx -t`, `pg_isready`/`psql` (chỉ trong container `db` cô lập), `python /usr/local/bin/healthcheck.py`;
- `docker inspect`, `docker port`, `docker logs`;
- `scripts/check_deploy_config.py`.

**Số test** (các bộ chồng lấn nhau, không cộng thành tổng):

| Bộ | Kết quả |
|---|---|
| Safety gate cấu hình Compose | 12/12 |
| Smoke test qua proxy | 36/36; 35/35 ×3 |
| UI Chrome headless | 7/7 ×2 |
| Kiểm thử Nginx error log | Trước sửa: 1 dòng lộ query (2 lần trong dòng); sau sửa: 0 lần ở 3 tình huống, đối chứng ghi được 1 dòng |
| Độ tin cậy | 4 tình huống (healthcheck, database dừng ngắn, database dừng hẳn, `down`/`up`) đều đạt |
| `check_deploy_config.py` | TASK 28: 46/46 (44 cũ + 2 mới), đối chứng âm 2 FAIL đúng chỗ, nhưng review 28B tìm ra 3 âm tính giả. Sau TASK 28C: 50/50 (2 kiểm tra regex được thay bằng 6 kiểm tra trên cấu hình đã phân tích cú pháp), xem mục K |

**Trích log (đã loại bí mật):**
```text
# Trước sửa (giá trị giả được rút gọn bằng …):
[error] upstream timed out (110: Operation timed out) while connecting to upstream, ... request: "GET /api/v1/customers?search=t28-errlog-sentinel…&email=errlog.sentinel… HTTP/1.1", upstream: "http://172.30.0.4:8000/api/v1/customers?search=t28-errlog-sentinel…&email=errlog.sentinel…"
# Sau sửa, cùng tình huống:
172.19.0.1 [...] "GET /api/v1/customers HTTP/1.1" 502 150 3.079 "curl/8.23.0" us=502 ua=172.30.0.4:8000 uct=- urt=3.080
# Backend sau proxy:
INFO:     172.19.0.1:0 - "GET /api/v1/customers HTTP/1.1" 403 Forbidden
# Database dừng hẳn:
database not reachable (attempt 10/10): OperationalError
app.core.startup.StartupError: database unreachable after 10 attempts: refusing to start without the audit trail
```

Log đầy đủ, ảnh chụp và kết quả JSON nằm trong thư mục tạm của phiên làm việc, không đưa vào Git và có thể bị xoá khi dọn máy.

**Không chạy trong TASK 28:**
- backend pytest, `tsc`, E2E TASK 20–25: TASK 28 không sửa mã backend hay frontend; kết quả gần nhất là TASK 27 Phase 9;
- sao lưu/khôi phục trong Docker (`bus_backup`, `bus_restore`);
- rollback;
- khởi động lại máy chủ;
- `docker stats`.

## J. Kết luận

**`DOCKER RUNTIME PASS — READY FOR STAGING VALIDATION`**

Mọi tiêu chí của TASK 28 có bằng chứng:
- build hai image;
- PostgreSQL cô lập;
- backend kết nối đúng database test;
- Nginx và frontend hoạt động;
- health và reverse proxy;
- healthcheck chính xác;
- không có rò rỉ bí mật nghiêm trọng trong log;
- `ai_smart_bus` không bị truy cập;
- smoke test đạt;
- dọn dẹp an toàn.

**Không phải production ready.** Các việc còn lại trước production:

| # | Việc | Ghi chú |
|---|---|---|
| 1 | Staging trên máy chủ Linux | Tên miền, DNS, chứng chỉ thật, `certbot renew --dry-run`, cổng 80/443, IP thật qua proxy, khởi động lại máy chủ |
| 2 | Sao lưu/khôi phục bằng Docker | `bus_backup`, `bus_restore`, `bus_verify_restore` |
| 3 | Rollback ứng dụng và database | |
| 4 | Sao lưu ngoài máy; RPO/RTO, lịch sao lưu, thời gian giữ | |
| 5 | Giới hạn tài nguyên | Đo bằng `docker stats` |
| 6 | Secret manager | Thay biến môi trường |
| 7 | Ghim digest image nền, lock file | |
| 8 | Giám sát, cảnh báo | |
| 9 | Lộ trình HSTS | |
| 10 | Ngân sách Gemini | |
| 11 | E2E giao diện 401/403/409/422 và khôi phục phiên | |

## K. Cập nhật sau review (TASK 28B, TASK 28C)

- **TASK 28B (review)** tái hiện: POST > 12 MB kèm query tới redirect HTTP và location 404 của tài liệu API vẫn ghi query vào error log. Câu "đã sửa" ở bản đầu của báo cáo này vì vậy chưa chính xác.
- **TASK 28C** audit lại toàn bộ cấu hình thực tế đã render (`nginx -T`) của proxy **và** Nginx trong container frontend. Baseline trước khi sửa có 9 đường lộ:
  - proxy: 2 location 404, redirect HTTP, ACME, health server (chỉ loopback);
  - frontend: error log khi 413 (giới hạn body mặc định 1 MB); access log mặc định ghi query và Referer.

  Đã sửa:
  - mọi location của proxy (8) và frontend (5) có đúng một `error_log … crit`; mức log của server không đổi;
  - frontend có access log riêng `spa_noquery`;
  - kiểm tĩnh dùng bộ phân tích cú pháp (`scripts/nginx_log_policy.py`, 41 test, 7/7 đột biến bị bắt).
- **Runtime sau TASK 28C:** 16 tình huống (body lớn kèm query vào mọi loại location, 502/504, query và Referer vào trang SPA và asset, body có giá trị đánh dấu): **0 lần lộ** trong log proxy, frontend, backend. Smoke 35/35, UI 7/7. Chi tiết: `TASK_28C_FIX_REPORT.md`.
- **Giới hạn còn lại:** lỗi mức `error`/`warn` gắn với từng request không còn được Nginx ghi ở bất kỳ location nào; chẩn đoán dựa vào mã trạng thái, các trường upstream và log backend. Kiểm thử chỉ bao phủ các tình huống đã liệt kê; không khẳng định mọi thông báo của Nginx đều không thể chứa dữ liệu nhạy cảm (ví dụ thông báo mức `crit` vẫn được ghi).

**Tài nguyên Docker TASK 28 để lại** (bạn có thể giữ hoặc tự xoá):
- volume `ai_smart_bus_t28_pgdata`: chứa 1 tài khoản giả, `@example.com`;
- image `ai-smart-bus-backend:t28`, `ai-smart-bus-frontend:t28`, `postgres:18-bookworm`, `nginxinc/nginx-unprivileged:stable-alpine`.

Không còn container hay network nào của TASK 28.
