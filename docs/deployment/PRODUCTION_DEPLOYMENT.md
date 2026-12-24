# Triển khai production, cập nhật và rollback (TASK 27)

Tài liệu cho người quản trị triển khai và vận hành AI Smart Bus bằng `docker-compose.prod.yml`. Làm theo từng mục là đủ, không cần đọc mã nguồn.

> **Trạng thái kiểm chứng: Docker, Compose, Nginx, HTTPS, chứng chỉ và rollback đều NOT TESTED.** Tài liệu được viết và đối chiếu với cấu hình trong repo trên một máy không có Docker. Mọi lệnh `docker` / `docker compose` / `certbot` / `curl https://…` trong tài liệu **chưa từng được chạy**. Những phần đã chạy thật được đánh dấu **[ĐÃ KIỂM]**; danh sách đầy đủ ở mục 12. Lần triển khai đầu tiên chính là lần kiểm thử đầu tiên, nên hãy làm trên máy chủ thử (staging) trước khi làm trên máy chủ thật.

## 0. Tài liệu liên quan và quy ước

| Tài liệu | Nội dung |
|---|---|
| `PRODUCTION_CONFIGURATION.md` | Phân loại biến, sinh và đổi bí mật, xử lý khi lộ |
| `HTTPS_TLS.md` | Chứng chỉ, gia hạn, HSTS, header bảo mật, CSP |
| `DATABASE_BACKUP_RESTORE.md` | Script sao lưu/khôi phục PowerShell (PostgreSQL chạy ngoài Docker) |
| `PRODUCTION_DEPLOYMENT.md` (tệp này) | Chuẩn bị máy chủ, triển khai, cập nhật, sao lưu trong Docker, rollback, vận hành, sự cố |

**Quy ước trong tài liệu**

- Ví dụ dùng tên miền `bus.example.vn` và các thư mục dưới `/srv/bus/` (giống `HTTPS_TLS.md`). Đây là **giá trị minh hoạ**, thay bằng giá trị thật của anh/chị.
- Mọi lệnh chạy trên máy chủ Linux bằng bash, trong thư mục triển khai `/srv/bus/app`, bằng tài khoản vận hành (xem mục 1.4).
- Để lệnh ngắn hơn, định nghĩa hàm `dc` một lần mỗi phiên shell:

  ```bash
  cd /srv/bus/app
  dc() { docker compose -f docker-compose.prod.yml --env-file .env "$@"; }
  ```

  Khi tài liệu viết `dc ps`, lệnh thực sự là `docker compose -f docker-compose.prod.yml --env-file .env ps`.
- `<...>` là chỗ phải điền. Không dán bí mật vào lệnh: bí mật chỉ nằm trong `.env`.

**Thành phần của hệ thống**

| Service | Image | Việc | Mạng |
|---|---|---|---|
| `db` | `postgres:18-bookworm` | PostgreSQL, dữ liệu trong volume ngoài `ai_smart_bus_pgdata` | `backplane` (nội bộ, không ra Internet) |
| `backend` | `ai-smart-bus-backend:<APP_VERSION>` (build từ `backend/`) | FastAPI, **1 worker**, không tự chạy migration | `backplane`, `egress` (gọi Gemini) |
| `frontend` | `ai-smart-bus-frontend:<APP_VERSION>` (build từ `frontend/`) | Tệp tĩnh của giao diện | `backplane` |
| `proxy` | `nginxinc/nginx-unprivileged:stable-alpine` | HTTPS, chuyển hướng HTTP, chặn Host lạ, `/api` → backend, `/` → frontend | `backplane`, `edge` (cổng 80/443) |

Chỉ `proxy` mở cổng ra ngoài. PostgreSQL không mở cổng nào.

---

## 1. Chuẩn bị máy chủ

### 1.1 Hệ điều hành và phần mềm

| Hạng mục | Yêu cầu | Ghi chú |
|---|---|---|
| Hệ điều hành | Linux 64-bit được Docker Engine hỗ trợ chính thức | Cấu hình viết cho Linux. Các image dùng Debian bookworm và Alpine. Chưa chạy thử trên bản phân phối cụ thể nào |
| Docker Engine | Bản ổn định hiện hành, cài theo hướng dẫn chính thức `https://docs.docker.com/engine/install/` | Dùng kho của Docker, không dùng gói `docker.io` cũ của bản phân phối |
| Docker Compose | Plugin **v2** (lệnh `docker compose`, có dấu cách) | Tệp compose dùng `name:`, `depends_on.condition`, `${VAR:?}`, anchor YAML. Lệnh cũ `docker-compose` (v1) không được hỗ trợ |
| Python 3 | Có sẵn trên đa số bản phân phối | Chỉ để chạy `scripts/check_prod_env.py` (thư viện chuẩn, không cần cài gói) |
| Git | Bất kỳ bản hiện hành | Lấy mã nguồn đúng commit |
| certbot | Nếu dùng Let's Encrypt | Xem `HTTPS_TLS.md` |
| PostgreSQL client | **Không cần** trên máy chủ | Sao lưu và khôi phục chạy bên trong container `db` (mục 6) |

Kiểm tra sau khi cài:

```bash
docker version            # có cả phần Client và Server
docker compose version    # phải là v2.x
sudo systemctl enable --now docker   # Docker tự chạy lại sau khi máy khởi động lại
```

Không cần Node.js hay Python của dự án trên máy chủ: chúng nằm trong image lúc build.

### 1.2 Tài nguyên

**Chưa đo.** TASK 27 không có Docker nên chưa đo được RAM, CPU hay dung lượng thực tế. Tài liệu không đặt con số tối thiểu. Những gì đã biết:

- Có 4 container chạy thường trực. Ngoài ra build frontend (Node, `npm ci` + `vite build`) chạy trên chính máy chủ và tốn tài nguyên nhất **lúc build**.
- Backend giữ tài liệu AI đã tải lên trong RAM, tối đa 5 tệp × 5 MB mỗi người dùng, trong 30 phút (`AI_DOC_*` trong `backend/app/core/config.py`).
- Log Docker được giới hạn 10 MB × 5 tệp cho mỗi service, tức tối đa khoảng 200 MB cho 4 service.
- Dung lượng đĩa còn phải tính cho: các image (giữ cả bản trước để rollback, mục 7), volume database, và thư mục sao lưu nếu đặt trên cùng máy.

Cách đo trên máy chủ thử, rồi ghi lại để chủ hệ thống chọn cấu hình máy:

```bash
dc build            # theo dõi bằng "free -m" và "top" ở cửa sổ khác trong lúc build
docker stats --no-stream
docker system df
df -h /var/lib/docker /srv/bus
```

### 1.3 Tên miền, DNS, tường lửa và cổng

| Việc | Chi tiết |
|---|---|
| Bản ghi DNS | `A` (và `AAAA` nếu có IPv6) của tên miền trỏ về IP công khai của máy chủ. Phải có hiệu lực **trước** khi xin chứng chỉ |
| Cổng vào | `80/tcp` (chuyển hướng và xác minh chứng chỉ), `443/tcp` (HTTPS). Đổi được bằng `HTTP_PORT` và `HTTPS_PORT`; Let's Encrypt HTTP-01 bắt buộc dùng cổng 80 |
| Quản trị | SSH, giới hạn theo IP quản trị nếu có thể |
| **Không mở** | `5432` (PostgreSQL) và mọi cổng khác. Compose không mở cổng database; đừng thêm `ports:` cho `db` |
| Cổng ra | Backend cần ra Internet qua HTTPS để gọi Gemini (`generativelanguage.googleapis.com`). Máy chủ cần ra Internet khi build (Docker Hub, PyPI, npm) và khi certbot gia hạn |

**Lưu ý về tường lửa:** Docker tự thêm luật iptables cho các cổng được publish, nên `ufw`/`firewalld` có thể **không chặn được** cổng của container. Đây là hành vi đã biết của Docker. Vì vậy cấu hình này chỉ publish 80/443, và không có cổng nào khác để lộ ra. Nếu cần chặn thêm, dùng tường lửa của nhà cung cấp máy chủ (security group) hoặc chuỗi `DOCKER-USER`.

Nếu subnet `172.30.0.0/24` trùng với mạng có sẵn trên máy chủ, đổi **cùng lúc** `BACKPLANE_SUBNET` và `PROXY_IP` trong `.env` (mục 2).

### 1.4 Thư mục và quyền truy cập

```bash
sudo install -d -m 750 -o <tài-khoản-vận-hành> -g <tài-khoản-vận-hành> /srv/bus /srv/bus/app /srv/bus/backups
sudo install -d -m 750 -o root -g 101 /srv/bus/certs     # chứng chỉ, proxy (uid/gid 101) chỉ đọc
sudo install -d -m 755 /srv/bus/acme                     # thư mục xác minh của certbot
```

| Đường dẫn | Nội dung | Quyền |
|---|---|---|
| `/srv/bus/app` | Mã nguồn (git clone) và `.env` | Tài khoản vận hành. `.env` là `600` |
| `/srv/bus/certs` | `fullchain.pem`, `privkey.pem` | `root:101`, thư mục `750`, tệp `640` (xem `HTTPS_TLS.md`) |
| `/srv/bus/acme` | Tệp xác minh HTTP-01 | `755` |
| `/srv/bus/backups` | Tệp sao lưu database (chứa dữ liệu khách hàng) | Tài khoản vận hành, `750`, chép thêm ra ngoài máy (mục 6.5) |
| Volume `ai_smart_bus_pgdata` | Dữ liệu PostgreSQL (do Docker quản lý) | Không sửa tay |

**Quyền Docker ngang quyền root.** Người trong nhóm `docker` xem được mọi bí mật (`docker inspect`, `docker compose config`) và đọc được mọi dữ liệu. Chỉ cấp cho người vận hành được chủ hệ thống chỉ định:

```bash
sudo usermod -aG docker <tài-khoản-vận-hành>   # đăng xuất rồi đăng nhập lại để có hiệu lực
```

### 1.5 Những thứ chủ hệ thống phải cung cấp

Tài liệu không tự đặt các giá trị sau. Thiếu mục nào thì chưa triển khai được (xem GO/NO-GO, mục 11):

1. Máy chủ: nhà cung cấp, cấu hình, vị trí (xem mục 1.2 về việc chưa đo tài nguyên).
2. Tên miền và quyền sửa DNS.
3. Nhà cấp chứng chỉ (Let's Encrypt là gợi ý, chưa phải quyết định) và email nhận cảnh báo hết hạn.
4. Khoá Gemini (`AI_API_KEY`) và ngân sách. Có thể để trống để tắt AI.
5. Danh sách người được quyền SSH và quyền Docker.
6. Nơi lưu bản sao lưu **ngoài máy chủ**, tần suất sao lưu, thời gian giữ.
7. Thông tin hỗ trợ khách hàng công khai (`VITE_SUPPORT_PHONE`, `VITE_SUPPORT_ZALO_URL`) nếu muốn hiển thị.
8. Người và email của ADMIN đầu tiên.
9. Mức mất dữ liệu và thời gian gián đoạn chấp nhận được khi rollback (mục 7.5).

---

## 2. Cấu hình bí mật

Chi tiết đầy đủ ở `PRODUCTION_CONFIGURATION.md`. Tóm tắt các bước bắt buộc:

```bash
cd /srv/bus/app
cp .env.example .env
chmod 600 .env
python3 -c "import secrets; print(secrets.token_urlsafe(48))"   # dán vào SECRET_KEY
python3 -c "import secrets; print(secrets.token_urlsafe(32))"   # dán vào POSTGRES_PASSWORD
python3 -c "import secrets; print(secrets.token_urlsafe(32))"   # dán vào APP_DB_PASSWORD (giá trị khác)
nano .env    # hoặc trình soạn thảo khác; điền các mục bên dưới
python3 scripts/check_prod_env.py .env
```

| Phải điền | Giá trị |
|---|---|
| `DOMAIN` | Tên miền thuần, ví dụ `bus.example.vn` |
| `BACKEND_CORS_ORIGINS` | `["https://bus.example.vn"]` |
| `TLS_CERT_DIR`, `ACME_WEBROOT` | `/srv/bus/certs`, `/srv/bus/acme` |
| `SECRET_KEY`, `POSTGRES_PASSWORD`, `APP_DB_PASSWORD` | Sinh bằng các lệnh ở trên, **trên chính máy chủ**; mỗi biến một giá trị khác nhau |
| `APP_DB_USER` | Role runtime của backend, mặc định `bus_app`; phải khác `POSTGRES_USER` (`DATABASE_ROLES_RLS.md`) |
| `APP_VERSION` | Commit đang triển khai: `git rev-parse --short=12 HEAD`. **Không để trống**: để trống thì mọi bản build dùng chung nhãn `local` và không rollback được (mục 7.2) |
| `AI_API_KEY` | Khoá Gemini, hoặc để trống để tắt AI |

`check_prod_env.py` không in giá trị nào. Kết quả phải là `OK: 0 error(s)`; đọc kỹ từng `WARNING`. **[ĐÃ KIỂM]** trên Windows: bản sao nguyên `.env.example` bị báo 6 lỗi; bản điền đúng thì OK; 12 kiểu cấu hình sai đều bị bắt; `APP_VERSION` trống hoặc `local` bị cảnh báo, nhãn sai định dạng bị báo lỗi.

Quy tắc:

- **Biến công khai và biến chỉ ở server.** Mọi biến `VITE_*` được biên dịch vào JavaScript, ai cũng đọc được. Không bao giờ đặt bí mật vào `VITE_*`. Các biến còn lại chỉ backend, proxy hoặc database đọc.
- `.env` đã bị `.gitignore` chặn. Không `git add -f .env`, không chép `.env` vào ticket, chat hay ảnh chụp màn hình.
- `POSTGRES_PASSWORD` chỉ có tác dụng **khi volume được tạo lần đầu**. Đổi sau đó phải làm theo `PRODUCTION_CONFIGURATION.md` mục 6.
- Không dán kết quả của `docker compose config` hay `docker inspect` ra ngoài: hai lệnh này in bí mật.
- Sau khi sửa `.env`, phải dùng `dc up -d <service>` để áp dụng. `dc restart` **không** đọc lại `.env`.

---

## 3. Triển khai lần đầu

Thứ tự này quan trọng. Backend production **từ chối khởi động** nếu database chưa có bảng `audit_logs`, nên migration phải chạy **trước** khi khởi động toàn bộ stack.

### 3.1 Lấy mã nguồn đúng commit

```bash
umask 022    # tệp mã nguồn phải đọc được bởi proxy (uid 101) và backend (uid 10001)
cd /srv/bus
git clone <địa-chỉ-repo> app                     # trên máy phát triển: git remote get-url origin
cd app
git checkout <commit-hoặc-tag-đã-được-duyệt>   # dùng commit cụ thể, không dùng nhánh đang thay đổi
git rev-parse HEAD                             # ghi lại vào nhật ký triển khai (mục 8.4)
git status --porcelain                         # phải trống
```

Repo có thể là private: khi đó cần deploy key chỉ-đọc hoặc token chỉ-đọc, do chủ repo cấp.

### 3.2 Tạo `.env` và kiểm tra

Làm theo mục 2. Đặt `APP_VERSION=$(git rev-parse --short=12 HEAD)`.

### 3.3 Tạo volume database

Volume được khai báo `external`, nên Compose **không tự tạo** và cũng không xoá được, kể cả với `down -v`. Tạo một lần:

```bash
docker volume inspect ai_smart_bus_pgdata >/dev/null 2>&1 && echo "ĐÃ CÓ - dừng lại, kiểm tra trước khi đi tiếp" \
  || docker volume create ai_smart_bus_pgdata
```

Nếu volume đã có, nghĩa là máy chủ này đã từng chạy database. **Không xoá nó.** Đọc mục 5 (cập nhật) thay vì mục này.

### 3.4 Chứng chỉ TLS

Lấy chứng chỉ thật cho `DOMAIN` và đặt vào `TLS_CERT_DIR` theo `HTTPS_TLS.md` mục 2. Lần đầu dùng certbot chế độ standalone, vì stack chưa chạy nên cổng 80 còn trống. Proxy **không khởi động** khi thiếu chứng chỉ; không có chứng chỉ tự ký dự phòng.

```bash
sudo python3 scripts/check_prod_env.py .env --check-files   # kiểm thêm tệp chứng chỉ trong TLS_CERT_DIR
```

Cần `sudo`: thư mục chứng chỉ chỉ cho `root` và nhóm 101 vào. Chạy bằng tài khoản thường, công cụ sẽ báo nhầm là thiếu `fullchain.pem`/`privkey.pem`.

### 3.5 Build image

```bash
dc build
docker image ls 'ai-smart-bus-*'    # phải có ai-smart-bus-backend:<APP_VERSION> và ai-smart-bus-frontend:<APP_VERSION>
```

Chỉ build trên máy chủ (hoặc máy build được kiểm soát) mà shell **không có biến `VITE_*` lạ**. Lý do ở `PRODUCTION_CONFIGURATION.md` mục 5.

Lưu ý: `requirements.txt` chỉ ghim phiên bản các gói trực tiếp, và image nền chưa ghim digest. Hai lần build cùng một commit ở hai thời điểm có thể ra image khác nhau (mục 13).

### 3.6 Khởi động database

```bash
dc up -d db
dc ps db            # chờ tới khi STATUS là "healthy" (tối đa khoảng 1 phút với cấu hình healthcheck hiện tại)
dc logs --tail=50 db
```

### 3.7 Chạy migration (thủ công, có kiểm soát)

Container **không bao giờ** tự chạy migration. Migration chạy bằng dịch vụ một lần `migrate`: cùng image backend, nhưng kết nối bằng **owner** (`POSTGRES_USER`). Backend đang chạy chỉ dùng role runtime `APP_DB_USER`, không có quyền DDL (`DATABASE_ROLES_RLS.md`).

```bash
dc run --rm migrate alembic heads          # revision đích, ví dụ f2b3c4d5e6a7 (head)
dc run --rm migrate alembic current        # database mới: chưa có revision nào
dc run --rm migrate alembic upgrade head
dc run --rm migrate alembic current        # phải trùng với "heads"
# Role runtime của backend (tạo mới hoặc cập nhật mật khẩu từ APP_DB_PASSWORD; không in mật khẩu):
dc run --rm migrate python -m app.cli.db_roles ensure-runtime-login --name "$APP_DB_USER"
dc run --rm migrate python -m app.cli.db_roles verify --name "$APP_DB_USER"     # phải thoát mã 0
```

`$APP_DB_USER` là giá trị trong `.env` (ví dụ `bus_app`); gõ thẳng tên nếu shell chưa nạp `.env`. Ở production, backend từ chối khởi động nếu kết nối bằng role bỏ qua được RLS.

Lần đầu database còn trống nên chưa cần sao lưu. **Từ lần cập nhật thứ hai trở đi, luôn sao lưu trước khi migration** (mục 5).

Không dùng `alembic upgrade head --sql` để xem trước SQL: **[ĐÃ KIỂM]** lệnh này lỗi ở migration `c5e7a9d1f3b4`, vì migration đó đọc dữ liệu có sẵn. Xem trực tiếp tệp trong `backend/alembic/versions/`.

### 3.8 Tạo tài khoản ADMIN đầu tiên

Chưa có API quản lý người dùng. Tài khoản đầu tiên được tạo bằng lệnh có sẵn `app.cli.create_user`, chạy trên máy chủ. Lệnh này không thêm endpoint nào và không có cơ chế vượt đăng nhập:

```bash
dc run --rm backend python -m app.cli.create_user \
    --email <email-admin> --full-name "<Họ tên>" --role ADMIN
# hỏi mật khẩu hai lần, không hiện trên màn hình; ít nhất 8 ký tự
```

- Mật khẩu không bao giờ là tham số dòng lệnh, nên không nằm trong lịch sử shell.
- Email đã tồn tại thì lệnh từ chối và không ghi gì.
- Quên mật khẩu: `dc run --rm backend python -m app.cli.reset_password --email <email>`.
- `create_user` và `reset_password` chạy bằng role runtime. Tạo thêm công ty cần owner: `dc run --rm migrate python -m app.cli.create_organization --code <mã> --name "<Tên>"`, sau đó `create_user ... --organization <mã>`.
- Các tài khoản STAFF/DRIVER tạo sau bằng cùng lệnh với `--role STAFF` hoặc `--role DRIVER`. Khách hàng tự đăng ký trên trang web.

Nếu console báo lỗi mã hoá ký tự khi in thông báo tiếng Việt, thêm `-e PYTHONIOENCODING=utf-8` sau `run`. Phase 3 đã gặp lỗi này trên console Windows cp1252: tài khoản **vẫn được tạo**, chỉ dòng thông báo cuối bị lỗi. Kiểm lại bằng cách đăng nhập trước khi chạy lại lệnh.

### 3.9 Khởi động toàn bộ

```bash
dc up -d
dc ps        # db, backend, frontend, proxy đều "healthy"
```

Proxy chỉ khởi động sau khi backend và frontend đã `healthy`. Backend chỉ `healthy` khi `/api/v1/health` trả `database: connected`.

### 3.10 Chuyển gia hạn chứng chỉ sang webroot

Khi proxy đã giữ cổng 80, chuyển certbot sang chế độ webroot và cài deploy hook theo `HTTPS_TLS.md` mục 3. Sau đó chạy `sudo certbot renew --dry-run`.

Tiếp tục với mục 4. Chỉ mở hệ thống cho người dùng khi mục 4 đạt hết.

---

## 4. Kiểm tra sau khi triển khai (smoke test)

Chạy theo thứ tự. Một bước không đạt thì dừng, xem mục 9.

### 4.1 Trạng thái container và health

```bash
dc ps
dc exec backend python /usr/local/bin/healthcheck.py; echo "exit=$?"     # 0 = API trả lời và database connected
curl -s https://bus.example.vn/api/v1/health
# {"status":"ok","service":"ai-smart-bus-backend","timestamp":"...","database":"connected"}
```

`/api/v1/health` luôn trả `"status":"ok"` khi API còn chạy. Phải đọc trường `database`: giá trị khác `connected` (ví dụ `error: OperationalError`) là lỗi. Đường dẫn `/health` gốc của backend không kiểm database và không đi qua proxy.

### 4.2 HTTPS, chuyển hướng, Host lạ, tài liệu API

Theo `HTTPS_TLS.md` mục 7.2:

```bash
curl -sI http://bus.example.vn/vehicles        # 301, Location: https://bus.example.vn/vehicles
curl -sI https://bus.example.vn/               # 200, có Content-Security-Policy, X-Frame-Options, Strict-Transport-Security
curl -sI https://bus.example.vn/api/v1/docs    # 404
curl -sI -H 'Host: other.example' http://<IP-máy-chủ>/     # kết nối bị đóng, không có phản hồi
dc exec proxy nginx -t                         # cú pháp cấu hình OK
```

### 4.3 CORS

Cùng nguồn nên trình duyệt không cần CORS, nhưng backend phải từ chối nguồn lạ:

```bash
curl -s -o /dev/null -w '%{http_code}\n' -X OPTIONS https://bus.example.vn/api/v1/auth/login \
  -H 'Origin: https://evil.example' -H 'Access-Control-Request-Method: POST'           # 400
curl -sI -X OPTIONS https://bus.example.vn/api/v1/auth/login \
  -H 'Origin: https://bus.example.vn' -H 'Access-Control-Request-Method: POST' | grep -i access-control-allow-origin
```

### 4.4 Giao diện và đăng nhập

Trên trình duyệt:

1. Mở `https://bus.example.vn`. Trang khách hiện ra, ổ khoá hợp lệ, DevTools Console không có dòng `Refused to …` (CSP).
2. Đăng nhập bằng ADMIN vừa tạo. Mở Xe, Tài xế, Đặt chỗ, Chuyến, Lịch.
3. Tải lại trang trên một đường dẫn con, ví dụ `/vehicles`. Trang phải hiện bình thường, không lỗi 404.

### 4.5 Audit log

Mỗi lần đăng nhập sai sinh một dòng `auth.login_failed`. Dùng việc này để kiểm audit hoạt động:

1. Đăng nhập **sai mật khẩu** một lần với email ADMIN trên trang đăng nhập.
2. Đăng nhập đúng. Trong DevTools → Network, sao chép access token của request bất kỳ, chỉ trong phiên này.
3. Gọi API:

   ```bash
   curl -s 'https://bus.example.vn/api/v1/audit-logs?action=auth.login_failed&limit=1' \
     -H "Authorization: Bearer <access-token>"
   ```

   Kết quả phải có một dòng với thời điểm vừa thử. Không lưu token vào tệp hay lịch sử shell; có thể đặt dấu cách ở đầu lệnh nếu `HISTCONTROL=ignorespace`.

Hoặc kiểm trực tiếp trong database:

```bash
dc exec -T db sh -c 'psql -X -At -U "$POSTGRES_USER" -d "$POSTGRES_DB"' <<'SQL'
SELECT action, occurred_at FROM audit_logs ORDER BY occurred_at DESC LIMIT 5;
SQL
```

### 4.6 AI (chỉ khi có `AI_API_KEY`)

Mỗi câu hỏi AI **tốn phí thật**. Hỏi một câu ngắn trong trợ lý AI của trang quản trị. Không có khoá thì các tính năng AI trả 503: đó là hành vi đúng.

### 4.7 Log

```bash
dc logs --since 15m backend | grep -iE 'error|traceback|refusing' || echo "không có lỗi"
dc logs --since 15m proxy | tail -20
```

Ghi kết quả từng bước vào nhật ký triển khai (mục 8.4).

---

## 5. Cập nhật phiên bản

### 5.1 Trước khi cập nhật

```bash
cd /srv/bus/app
dc() { docker compose -f docker-compose.prod.yml --env-file .env "$@"; }
OLD_COMMIT=$(git rev-parse HEAD)
OLD_VERSION=$(grep '^APP_VERSION=' .env | cut -d= -f2)
echo "$OLD_COMMIT $OLD_VERSION"                       # ghi vào nhật ký triển khai
dc run --rm migrate alembic current                    # revision hiện tại

git fetch origin
NEW=<commit-mới-đã-được-duyệt>
git log --oneline "$OLD_COMMIT..$NEW"
git diff --stat "$OLD_COMMIT" "$NEW" -- backend/alembic/versions docker-compose.prod.yml deploy .env.example
```

Đọc kết quả `git diff`:

| Có thay đổi ở | Phải làm |
|---|---|
| `backend/alembic/versions/` | Bản mới **có migration**. Bắt buộc sao lưu (5.2) và dừng backend khi migrate (5.4). Đọc `upgrade()` và `downgrade()` của từng tệp mới để biết rollback có cần khôi phục database không (mục 7) |
| `.env.example` | Có biến mới. Thêm vào `.env`, chạy lại `check_prod_env.py` |
| `docker-compose.prod.yml`, `deploy/` | Cấu hình hạ tầng đổi. Đọc kỹ, và dự tính cần khởi động lại proxy |

Thông báo người dùng: mỗi lần backend khởi động lại sẽ **mất trạng thái AI trong RAM**, gồm tài liệu đã tải lên, ngữ cảnh hội thoại Copilot, hành động AI đang chờ xác nhận và bộ đếm giới hạn tần suất. Dữ liệu nghiệp vụ trong database không bị ảnh hưởng.

### 5.2 Sao lưu (bắt buộc)

Làm theo mục 6.2, kể cả khi bản mới không có migration. Ghi tên tệp sao lưu vào nhật ký triển khai. **Không có bản sao lưu đã kiểm (`sha256sum -c` OK, số bảng khớp) thì không cập nhật.**

### 5.3 Lấy mã mới và build

```bash
umask 022                                               # xem cảnh báo bên dưới
git checkout "$NEW"
git status --porcelain                                  # phải trống
NEW_VERSION=$(git rev-parse --short=12 HEAD)
sed -i "s/^APP_VERSION=.*/APP_VERSION=$NEW_VERSION/" .env
python3 scripts/check_prod_env.py .env
dc build backend frontend
docker image ls 'ai-smart-bus-*'                        # phải có cả OLD_VERSION và NEW_VERSION
```

Image cũ vẫn còn, dùng để rollback ứng dụng. Build xong mà chưa `up` thì hệ thống vẫn chạy bản cũ.

**Cảnh báo `umask`:** nếu phiên shell còn `umask 077` (ví dụ từ lệnh sao lưu), `git checkout` tạo tệp quyền `600`. Khi đó Nginx (uid 101) không đọc được `deploy/nginx/`, và người dùng `app` trong image backend không đọc được mã nguồn, vì `COPY` giữ nguyên quyền tệp. Luôn đặt `umask 022` trước `git checkout` và `dc build`.

### 5.4 Triển khai

**Bản có migration:**

```bash
dc stop backend                       # dừng ghi; người dùng thấy lỗi API trong lúc này
dc run --rm migrate alembic upgrade head     # dùng image NEW_VERSION, bằng owner
dc run --rm migrate alembic current          # phải là head mới
dc run --rm migrate python -m app.cli.db_roles verify --name "$APP_DB_USER"
dc up -d                                     # tạo lại backend, frontend (và proxy nếu cấu hình đổi)
```

**Bản không có migration:**

```bash
dc up -d backend frontend
```

Nếu `deploy/nginx/` có thay đổi: proxy chỉ đọc template khi khởi động, nên chạy thêm `dc restart proxy` rồi `dc exec proxy nginx -t`.

Thời gian gián đoạn **chưa đo** (mục 7.5).

### 5.5 Sau khi triển khai

1. Chạy lại toàn bộ mục 4.
2. Theo dõi log: `dc logs -f --since 5m backend`. Thời gian theo dõi tối thiểu do chủ hệ thống quy định.
3. Ghi nhật ký triển khai: commit cũ/mới, `APP_VERSION` cũ/mới, có migration không, tệp sao lưu, kết quả smoke test, người thực hiện.

### 5.6 Điều kiện dừng hoặc rollback

Rollback ngay (mục 7) nếu gặp một trong các trường hợp sau:

- `alembic upgrade` báo lỗi. Migration chạy trong transaction nên PostgreSQL thường hoàn tác được phần DDL đã làm; vẫn phải kiểm `alembic current` và **không** chạy tiếp.
- Backend không `healthy` sau khi khởi động, hoặc log có `refusing to start`.
- `/api/v1/health` không còn `database: connected`.
- Không đăng nhập được, hoặc màn hình nghiệp vụ chính lỗi.
- Log liên tục có lỗi 5xx hoặc traceback mà bản cũ không có.
- Audit log không ghi được (mục 4.5).

---

## 6. Sao lưu và khôi phục khi database chạy trong Docker

### 6.1 Vì sao không dùng thẳng script PowerShell của Phase 1

`scripts/db-backup.ps1` và `scripts/db-restore.ps1` kết nối PostgreSQL qua mạng (`PGHOST`/`PGPORT`). Trong `docker-compose.prod.yml`, database **không mở cổng nào** và chỉ nằm trên mạng nội bộ `backplane`. Vì vậy script không với tới được database, trừ khi thay đổi kiến trúc mạng, và việc đó chưa được duyệt. Ngoài ra script mới chỉ được chạy thử trên Windows PowerShell 5.1.

Hai script vẫn dùng đúng như `DATABASE_BACKUP_RESTORE.md` khi PostgreSQL chạy ngoài Docker, ví dụ máy Windows hiện tại.

Với Docker, mục này dùng chính các công cụ `pg_dump`/`pg_restore`/`psql` **bên trong container `db`** (cùng phiên bản server) và giữ **đúng các nguyên tắc** của Phase 1:

- định dạng `-Fc`;
- không ghi đè tệp;
- kiểm header, mục lục, đọc lại toàn bộ dữ liệu, so số bảng;
- tệp `.sha256` cùng định dạng;
- chỉ khôi phục vào database **mới**, có xác nhận gõ lại tên;
- `--single-transaction --exit-on-error --no-owner --no-privileges`;
- so số dòng từng bảng sau khi khôi phục.

Kết nối qua socket nội bộ của container, nên không cần đưa mật khẩu ra ngoài.

**Trạng thái:** chạy qua `docker compose exec` là **NOT TESTED**. Phần đã chạy thật trên PostgreSQL 18.6 cục bộ, thay `dc exec -T db <lệnh>` bằng chính `<lệnh>` chạy trên máy (Git Bash) **[ĐÃ KIỂM]**:

- `bus_backup` trên `ai_smart_bus_test` (chỉ đọc): `BACKUP OK`, 16 bảng, 423 dòng, SHA-256 OK, revision `c5e7a9d1f3b4`;
- `bus_verify_restore` đối chiếu tệp sao lưu đó với database: khớp. Khi sửa một số dòng trong `.rowcounts`: báo `LỆCH`, mã thoát 1;
- với một `dc` giả lập lỗi:
  - `bus_backup` dừng đúng bước ở 5 trường hợp: `pg_dump` lỗi, header sai, lệch số bảng, mục lục hỏng, và trường hợp thành công. Không tạo `.sha256` cho bản hỏng;
  - `bus_restore` từ chối 8 trường hợp mà không tạo hay ghi database nào: thiếu tham số, tên sai, trùng `POSTGRES_DB`, `postgres`, SHA-256 lệch, tệp hỏng, xác nhận sai, database đã tồn tại. Khi `pg_restore` lỗi, hàm báo `RESTORE FAILED`;
  - không còn sót `umask` hay `noclobber` trong phiên sau khi gọi hàm;
- `sha256sum -c` đọc được tệp `.sha256` do `db-backup.ps1` sinh ra (cùng định dạng), và báo `FAILED` (mã thoát 1) khi tệp bị sửa một byte.

`bus_restore` **chưa chạy với database thật**, vì Phase 5 không được duyệt tạo database mới. Phase 1 đã chạy thật cùng các tuỳ chọn `pg_restore` này, bằng `db-restore.ps1`.

Cờ `-T` của `docker compose exec` là **bắt buộc**: thiếu nó Docker cấp một terminal, và dữ liệu nhị phân của tệp sao lưu bị hỏng.

### 6.2 Sao lưu

Dán toàn bộ khối sau vào bash một lần để định nghĩa hàm, rồi gọi `bus_backup`. Hàm chạy trong subshell: `umask 077` và các tuỳ chọn shell không ảnh hưởng tới phiên làm việc. Hàm **dừng ở bước lỗi đầu tiên** và in `DỪNG: …`; chỉ khi in `BACKUP OK` thì bản sao lưu mới dùng được.

```bash
cd /srv/bus/app
dc() { docker compose -f docker-compose.prod.yml --env-file .env "$@"; }

bus_backup() (
  set -o pipefail -o noclobber
  umask 077
  B=/srv/bus/backups
  F="$B/ai_smart_bus_$(date -u +%Y%m%d-%H%M%S)Z.dump"
  [ ! -e "$F" ] || { echo "DỪNG: $F đã tồn tại"; return 1; }

  # 1. pg_dump vào .partial (noclobber: không ghi đè); chỉ đổi tên khi thành công
  dc exec -T db sh -c 'pg_dump -Fc -U "$POSTGRES_USER" -d "$POSTGRES_DB"' > "$F.partial" \
    || { echo "DỪNG: pg_dump lỗi (xem thông báo ở trên); $F.partial là bản hỏng, xoá bằng tay"; return 1; }
  [ "$(head -c 5 "$F.partial")" = "PGDMP" ] || { echo "DỪNG: $F.partial không có header PGDMP"; return 1; }
  mv -n "$F.partial" "$F" && [ -f "$F" ] || { echo "DỪNG: không đổi tên được $F.partial"; return 1; }

  # 2. Số bảng trong tệp phải bằng số bảng trong database; ghi lại revision Alembic
  n_file=$(dc exec -T db pg_restore --list < "$F" | grep -c ' TABLE DATA public ') \
    || { echo "DỪNG: không đọc được mục lục của $F"; return 1; }
  n_db=$(dc exec -T db sh -c 'psql -X -At -U "$POSTGRES_USER" -d "$POSTGRES_DB"' <<'SQL'
SELECT count(*) FROM pg_tables WHERE schemaname = 'public';
SQL
)
  [ "$n_file" = "$n_db" ] || { echo "DỪNG: tệp có $n_file bảng, database có $n_db"; return 1; }
  rev=$(dc exec -T db sh -c 'psql -X -At -U "$POSTGRES_USER" -d "$POSTGRES_DB"' <<'SQL'
SELECT version_num FROM alembic_version;
SQL
)

  # 3. Đọc lại TOÀN BỘ dữ liệu và đếm dòng từng bảng (phát hiện tệp hỏng ở giữa)
  dc exec -T db pg_restore --data-only -f - < "$F" | awk '
    /^COPY public\./ { t = $2; n = 0; inb = 1; next }
    inb && /^\\\.$/  { print t, n; inb = 0; next }
    inb              { n++ }' > "$F.rowcounts" \
    || { echo "DỪNG: đọc dữ liệu của $F lỗi"; return 1; }
  [ "$(wc -l < "$F.rowcounts")" -eq "$n_file" ] || { echo "DỪNG: số khối dữ liệu khác số bảng"; return 1; }

  # 4. SHA-256, cùng định dạng với db-backup.ps1
  ( cd "$B" && sha256sum "$(basename "$F")" > "$(basename "$F").sha256" && sha256sum -c "$(basename "$F").sha256" ) \
    || { echo "DỪNG: không ghi hoặc không kiểm được SHA-256"; return 1; }
  echo "$rev" > "$F.alembic"
  echo "BACKUP OK: $F | $n_file bảng | alembic $rev"
)

bus_backup
```

Mỗi bản sao lưu gồm 4 tệp: `.dump`, `.dump.sha256`, `.dump.rowcounts`, `.dump.alembic`. Giữ chúng cùng nhau. Tệp `.partial` còn sót là bản hỏng; xoá bằng tay sau khi đã đọc lỗi.

Sao lưu không cần dừng hệ thống, vì `pg_dump` dùng một snapshot nhất quán. Khi sao lưu **trước migration** thì dừng backend trước (`dc stop backend`), để bản sao lưu đúng là trạng thái cuối cùng trước khi đổi schema.

### 6.3 Sao lưu định kỳ và kiểm SHA-256

Chưa có lịch chạy tự động. Tần suất và thời gian giữ do chủ hệ thống quyết định; đề xuất chưa được duyệt nằm ở `DATABASE_BACKUP_RESTORE.md` mục 7. Khi đã có quyết định, có thể đưa hàm `bus_backup` vào một tệp script và chạy bằng cron/systemd timer. Việc này cần được duyệt và chạy thử như một hạng mục riêng (mục 13), kèm cảnh báo khi sao lưu thất bại.

Kiểm định kỳ, ví dụ hằng tuần:

```bash
cd /srv/bus/backups && for s in *.dump.sha256; do sha256sum -c "$s"; done
ls -lt /srv/bus/backups | head                    # bản mới nhất có đúng ngày không
```

Mỗi tháng **khôi phục thử** một bản vào database tạm theo 6.4, rồi xoá database tạm (6.6). Bản sao lưu chưa từng khôi phục thử chưa được tính là hợp lệ.

### 6.4 Khôi phục vào database mới

Quy trình này **không bao giờ đụng tới database đang chạy**:
- tên đích không được trùng `POSTGRES_DB` hay các database hệ thống;
- `createdb` từ chối nếu tên đã tồn tại, nên `pg_restore` không thể ghi vào database có sẵn;
- phải gõ lại tên đích để xác nhận.

Định nghĩa hai hàm (dán một lần), rồi gọi theo ví dụ ở cuối khối:

```bash
cd /srv/bus/app
dc() { docker compose -f docker-compose.prod.yml --env-file .env "$@"; }

bus_restore() (
  set -o pipefail
  F=$1; TARGET=$2
  [ -n "$F" ] && [ -n "$TARGET" ] || { echo "Cách dùng: bus_restore <tệp.dump> <tên_database_mới>"; return 1; }
  case "$TARGET" in
    *[!a-z0-9_]*|[0-9]*) echo "DỪNG: tên chỉ gồm chữ thường, số, '_' và không bắt đầu bằng số"; return 1 ;;
  esac
  APPDB=$(grep '^POSTGRES_DB=' .env | cut -d= -f2)
  case "$TARGET" in
    "$APPDB"|postgres|template0|template1) echo "DỪNG: $TARGET là database được bảo vệ"; return 1 ;;
  esac
  # Kiểm tệp trước khi đụng tới server
  ( cd "$(dirname "$F")" && sha256sum -c "$(basename "$F").sha256" ) \
    || { echo "DỪNG: SHA-256 không khớp hoặc thiếu tệp .sha256"; return 1; }
  dc exec -T db pg_restore --list < "$F" > /dev/null || { echo "DỪNG: tệp sao lưu hỏng"; return 1; }
  echo "Sẽ khôi phục $F vào database MỚI '$TARGET' (database đang chạy: '$APPDB', không bị đụng tới)."
  read -r -p "Gõ lại tên database đích để xác nhận: " CONFIRM
  [ "$CONFIRM" = "$TARGET" ] || { echo "DỪNG: xác nhận không khớp, không làm gì"; return 1; }
  dc exec -T -e TARGET="$TARGET" db sh -c 'createdb -U "$POSTGRES_USER" "$TARGET"' \
    || { echo "DỪNG: không tạo được '$TARGET' (đã tồn tại?), không làm gì"; return 1; }
  dc exec -T -e TARGET="$TARGET" db sh -c \
      'pg_restore -U "$POSTGRES_USER" -d "$TARGET" --single-transaction --exit-on-error --no-owner --no-privileges' < "$F" \
    || { echo "RESTORE FAILED: đã hoàn tác (single transaction); database trống '$TARGET' được giữ lại để kiểm tra"; return 1; }
  echo "RESTORE OK: $TARGET"
)

bus_verify_restore() (
  set -o pipefail
  F=$1; TARGET=$2
  got=$(dc exec -T -e TARGET="$TARGET" db sh -c 'psql -X -At -U "$POSTGRES_USER" -d "$TARGET"' <<'SQL'
SELECT table_schema || '.' || table_name || ' ' ||
       (xpath('/row/c/text()', query_to_xml(format('SELECT count(*) AS c FROM %I.%I', table_schema, table_name), false, true, '')))[1]::text
FROM information_schema.tables
WHERE table_schema = 'public' AND table_type = 'BASE TABLE'
ORDER BY 1;
SQL
) || { echo "DỪNG: không đọc được '$TARGET'"; return 1; }
  got=$(printf '%s\n' "$got" | tr -d '\r')
  if [ "$(sort "$F.rowcounts")" = "$(printf '%s\n' "$got" | sort)" ]; then
    echo "SỐ BẢNG VÀ SỐ DÒNG KHỚP ($(wc -l < "$F.rowcounts") bảng)"
  else
    echo "LỆCH - không dùng database này:"; diff <(sort "$F.rowcounts") <(printf '%s\n' "$got" | sort); return 1
  fi
  rev=$(dc exec -T -e TARGET="$TARGET" db sh -c 'psql -X -At -U "$POSTGRES_USER" -d "$TARGET" -c "SELECT version_num FROM alembic_version"' | tr -d '\r')
  echo "alembic: $rev (lúc sao lưu: $(cat "$F.alembic" 2>/dev/null || echo 'không rõ'))"
  [ ! -f "$F.alembic" ] || [ "$rev" = "$(cat "$F.alembic")" ] || { echo "LỆCH revision Alembic"; return 1; }
)

# Ví dụ:
#   bus_restore        /srv/bus/backups/ai_smart_bus_20261223-095500Z.dump ai_smart_bus_restored_20261223
#   bus_verify_restore /srv/bus/backups/ai_smart_bus_20261223-095500Z.dump ai_smart_bus_restored_20261223
```

### 6.5 Xác minh bản khôi phục

`bus_verify_restore` so tập bảng và số dòng từng bảng với tệp `.rowcounts` lúc sao lưu, và so revision Alembic với tệp `.alembic`. Chỉ dùng database đã khôi phục khi hàm in `KHỚP` và không có `LỆCH`.

Revision Alembic còn phải là revision mà phiên bản ứng dụng sẽ chạy cần tới (`dc run --rm migrate alembic heads`).

Khôi phục dùng `--no-privileges`, nên quyền của role runtime **không** được khôi phục. Trước khi cho backend dùng database đã khôi phục, cấp lại quyền trên đúng database đó (`DATABASE_ROLES_RLS.md` mục 6):

```bash
dc run --rm -e POSTGRES_DB="$TARGET" migrate python -m app.cli.db_roles apply-grants
dc run --rm -e POSTGRES_DB="$TARGET" migrate python -m app.cli.db_roles verify --name "$APP_DB_USER"
```

Chép bản sao lưu ra ngoài máy chủ (ổ ngoài, kho lưu trữ có kiểm soát truy cập, có mã hoá) theo `DATABASE_BACKUP_RESTORE.md` mục 7. Một bản sao lưu nằm cùng máy với database không bảo vệ được khi máy hỏng.

### 6.6 Xoá database tạm sau khi khôi phục thử

Chỉ xoá đúng database tạm do chính anh/chị vừa tạo, sau khi đã kiểm tên hai lần:

```bash
echo "$TARGET"     # phải là ai_smart_bus_restored_..., KHÔNG phải POSTGRES_DB
dc exec -T -e TARGET="$TARGET" db sh -c 'dropdb -U "$POSTGRES_USER" "$TARGET"'
```

---

## 7. Rollback

### 7.1 Ba việc khác nhau

| Việc | Khi nào | Mất dữ liệu | Mục |
|---|---|---|---|
| **Rollback ứng dụng**: chạy lại image của bản trước | Bản mới lỗi, và bản mới **không có migration**, hoặc migration được xác nhận tương thích ngược | Không | 7.2 |
| **Khôi phục database từ bản sao lưu** vào database mới, rồi chuyển sang | Bản mới có migration không tương thích với bản cũ, hoặc dữ liệu bị hỏng | **Có**: mọi thứ ghi sau thời điểm sao lưu | 7.3 |
| **`alembic downgrade`** | **Không dùng làm phương án mặc định** | **Có**: xoá bảng | 7.4 |

Quyết định nhanh:

1. Bản mới có migration không (mục 5.1)? **Không** → 7.2.
2. **Có** → mặc định coi là **không tương thích**, làm 7.3 rồi 7.2. Chỉ bỏ qua 7.3 khi người phát triển đã xác nhận bằng văn bản rằng bản cũ chạy đúng với schema mới, và việc đó đã được thử trên bản khôi phục.

### 7.2 Rollback ứng dụng

Điều kiện: image của bản cũ vẫn còn (`docker image ls 'ai-smart-bus-*'` có `OLD_VERSION`).

```bash
cd /srv/bus/app
dc() { docker compose -f docker-compose.prod.yml --env-file .env "$@"; }
docker image ls 'ai-smart-bus-*'
umask 022
git checkout "$OLD_COMMIT"                     # cấu hình compose và nginx cũng quay về bản cũ
sed -i "s/^APP_VERSION=.*/APP_VERSION=$OLD_VERSION/" .env
python3 scripts/check_prod_env.py .env
dc up -d --no-build backend frontend
dc restart proxy                               # nạp lại template nginx của bản cũ
dc ps
```

Sau đó chạy lại mục 4.

- `--no-build` bảo đảm Compose dùng image cũ có sẵn, không build lại.
- Nếu image cũ đã bị xoá, phải build lại từ `OLD_COMMIT`. Image build lại **có thể khác** bản cũ, vì chưa có lock file và chưa ghim digest.
- **Không chạy** `docker image prune -a` hay `docker system prune -a`: hai lệnh này xoá image cũ, tức xoá đường rollback.
- Image `postgres` và `nginx-unprivileged` không gắn với `APP_VERSION`, nên rollback ứng dụng không đưa chúng về bản cũ.

### 7.3 Khôi phục database từ bản sao lưu

Dùng bản sao lưu đã làm ở mục 5.2, ngay trước khi cập nhật.

1. Thông báo bảo trì. `dc stop backend`: dừng ghi mới.
2. **Sao lưu trạng thái hiện tại** theo 6.2, kể cả khi nó đang lỗi. Đây là đường lui, và là nguồn để đối chiếu dữ liệu phát sinh sau thời điểm sao lưu cũ.
3. Khôi phục bản sao lưu trước cập nhật vào database **mới** theo 6.4, ví dụ `ai_smart_bus_restored_20261223`.
4. Xác minh theo 6.5. Revision Alembic phải là revision của bản **cũ**.
5. Trỏ backend sang database mới: sửa `POSTGRES_DB=<TARGET>` trong `.env`, rồi rollback ứng dụng theo 7.2 (lệnh `dc up -d` tạo lại cả `db` vì biến môi trường đổi; dữ liệu vẫn nằm trong volume).
6. Chạy lại mục 4.
7. **Giữ nguyên database cũ** cho tới khi chủ hệ thống xác nhận. Chỉ xoá hoặc đổi tên bằng tay, sau khi đã có bản sao lưu ở bước 2.

Biến `POSTGRES_DB` của container `db` chỉ dùng khi khởi tạo volume và cho healthcheck. Đổi nó không tạo database mới hay xoá database cũ.

### 7.4 Vì sao không dùng `alembic downgrade`

Mọi hàm `downgrade()` trong `backend/alembic/versions/` **xoá bảng** cùng toàn bộ dữ liệu trong đó. Ví dụ hạ từ `c5e7a9d1f3b4` xoá bảng `driver_applications`; hạ qua `b9e3f1a7c5d2` xoá toàn bộ `audit_logs`. Downgrade chưa từng được chạy thử trên dữ liệu thật.

Chỉ dùng khi có cả ba điều kiện:
- chủ hệ thống duyệt bằng văn bản;
- đã có bản sao lưu ngay trước đó (6.2);
- đã chạy thử đúng lệnh downgrade trên một bản khôi phục (6.4) và chấp nhận phần dữ liệu bị mất.

### 7.5 Mất dữ liệu và thời gian gián đoạn

- **Mất dữ liệu khi khôi phục (7.3):** toàn bộ đặt chỗ, thanh toán, thay đổi lịch và audit log ghi sau thời điểm của bản sao lưu. Đây là lý do phải dừng backend trước khi sao lưu ở 5.2: khi đó khoảng mất mát gần như bằng không, nếu rollback được quyết định trước khi mở lại hệ thống. Nếu đã mở lại cho người dùng, phần dữ liệu mới chỉ còn trong bản sao lưu ở bước 2 của 7.3, và phải đối chiếu bằng tay.
- **Thời gian gián đoạn:** **chưa đo**, nên tài liệu không đưa con số. Thời gian phụ thuộc dung lượng database và máy chủ. Trên máy chủ thử, đo và ghi lại thời gian của: sao lưu (6.2), khôi phục (6.4), migration, `dc up -d`. Phase 1 chỉ có một bộ dữ liệu giả 68 KB, không đại diện cho dữ liệu thật.
- **Trạng thái AI trong RAM** luôn mất khi backend khởi động lại (mục 5.1).

---

## 8. Vận hành hằng ngày

### 8.1 Trạng thái, health và log

```bash
dc ps                                                     # trạng thái và health của 4 service
docker inspect --format '{{json .State.Health.Status}}' "$(dc ps -q backend)"
dc logs --since 1h backend
dc logs --since 1h proxy          # access log không có query string
dc logs -f backend                # theo dõi trực tiếp, Ctrl+C để thoát
docker stats --no-stream
df -h / /var/lib/docker /srv/bus
```

Log nằm trong Docker (json-file, 10 MB × 5 tệp mỗi service) và sẽ mất khi container bị xoá. Chưa có hệ thống gom log hay cảnh báo tập trung; nếu cần, chủ hệ thống quyết định (mục 13).

**Docker không tự khởi động lại container `unhealthy`.** `restart: unless-stopped` chỉ khởi động lại khi tiến trình thoát. Vì vậy phải có người hoặc công cụ giám sát kiểm `dc ps` định kỳ, hoặc giám sát `https://bus.example.vn/api/v1/health` từ bên ngoài.

### 8.2 Khởi động lại

| Lệnh | Khi nào |
|---|---|
| `dc restart backend` | Backend treo. **Không** đọc lại `.env`. Mất trạng thái AI trong RAM |
| `dc up -d backend` | Sau khi sửa `.env` |
| `dc restart proxy` | Sau khi đổi template nginx hoặc chứng chỉ (gia hạn bình thường dùng `nginx -s reload` trong deploy hook) |
| `dc stop` / `dc up -d` | Dừng / chạy toàn bộ. **Không dùng `dc down -v`**: volume database là external nên không bị xoá, nhưng thói quen này nguy hiểm |

Sau khi máy chủ khởi động lại, Docker tự chạy lại các container (`restart: unless-stopped`, cần `systemctl enable docker`). Nếu database lên chậm, backend thử kết nối 10 lần cách nhau 3 giây rồi thoát; Docker sẽ chạy lại nó. Kiểm `dc ps` sau mỗi lần khởi động lại máy.

### 8.3 Kiểm định kỳ

| Việc | Lệnh / nơi xem |
|---|---|
| Health | `curl -s https://bus.example.vn/api/v1/health` |
| Sao lưu mới nhất và SHA-256 | Mục 6.3 |
| Khôi phục thử | Mục 6.3, hằng tháng |
| Hạn chứng chỉ | `openssl x509 -enddate -noout -in /srv/bus/certs/fullchain.pem`, `systemctl list-timers \| grep certbot` |
| Dung lượng | `df -h`, `docker system df` |
| Đăng nhập thất bại bất thường | `GET /api/v1/audit-logs?action=auth.login_failed` (ADMIN) |
| Chi phí AI | Trang quản lý của Google (nếu có `AI_API_KEY`) |

### 8.4 Nhật ký triển khai

Ghi mỗi lần triển khai, cập nhật, rollback hoặc đổi bí mật, vào một tệp **ngoài repo** như `/srv/bus/DEPLOY_LOG.md`, hoặc nơi chủ hệ thống chọn. **Không ghi giá trị bí mật.**

```text
2026-12-23 10:00 UTC | <người thực hiện> | cập nhật
commit: <cũ> -> <mới> | APP_VERSION: <cũ> -> <mới> | migration: có (<revision cũ> -> <revision mới>)
sao lưu: /srv/bus/backups/ai_smart_bus_20261223-095500Z.dump (sha256 OK, 16 bảng)
smoke test mục 4: đạt | ghi chú: ...
```

Đối chiếu với lịch sử Git: `git log --oneline -5` và `docker image ls 'ai-smart-bus-*'`.

---

## 9. Xử lý sự cố

| Triệu chứng | Kiểm tra | Xử lý |
|---|---|---|
| `dc up` báo `required variable ... is missing` | Thông báo nêu tên biến | Điền biến trong `.env`, chạy `check_prod_env.py` |
| `external volume "ai_smart_bus_pgdata" not found` | `docker volume ls` | Lần đầu: tạo theo 3.3. Nếu máy chủ **đã từng có dữ liệu** thì không tạo volume mới; tìm nguyên nhân volume biến mất |
| Backend thoát ngay, log có `APP_ENV must be one of`, `SECRET_KEY`, `BACKEND_CORS_ORIGINS`, `database password` | `dc logs backend` (log không in giá trị bí mật) | Sửa `.env` theo thông báo, `dc up -d backend` |
| Backend thoát, log `database unreachable after N attempts` | `dc ps db`, `dc logs db` | Database chưa lên hoặc sai mật khẩu. Nếu vừa đổi `POSTGRES_PASSWORD` trong `.env`: biến này không đổi mật khẩu của database đã có (`PRODUCTION_CONFIGURATION.md` mục 6) |
| Backend thoát, log `audit trail could not be initialised` | `dc run --rm migrate alembic current` | Thường là chưa chạy migration (thiếu bảng `audit_logs`). Chạy 3.7 hoặc 5.4. Backend production **không chạy khi không có audit**, theo thiết kế |
| Backend thoát, log `database role is not restricted by row-level security` | `dc run --rm migrate python -m app.cli.db_roles verify --name "$APP_DB_USER"` | Backend đang dùng owner/superuser, hoặc chưa chạy migration RLS. Kiểm `APP_DB_USER`/`APP_DB_PASSWORD` trong `.env`, chạy 3.7. Theo thiết kế (`DATABASE_ROLES_RLS.md`) |
| Backend báo `permission denied for table ...` | `db_roles verify` | Sau khôi phục chưa cấp lại quyền: `db_roles apply-grants` (mục 6.5) |
| Đang chạy thì mất kết nối database | `/api/v1/health` báo `database: error: ...`, backend `unhealthy` | `dc logs db`, kiểm dung lượng đĩa. Khi database lên lại, request mới tự kết nối lại; nếu không thì `dc restart backend` |
| Thao tác nghiệp vụ báo lỗi 500 trong khi health vẫn OK | `dc logs backend` | Audit được ghi **cùng transaction** với thao tác: audit lỗi thì thao tác cũng không được lưu. Không có chế độ bỏ qua audit; xử lý nguyên nhân gốc (database, dung lượng) |
| Proxy không khởi động, log `cannot load certificate` | `ls -l /srv/bus/certs` | Thiếu chứng chỉ hoặc sai quyền (`root:101`, `640`). Xem `HTTPS_TLS.md` |
| Trình duyệt báo chứng chỉ hết hạn | `openssl x509 -enddate ...` | `sudo certbot renew`, kiểm deploy hook đã chép tệp và `nginx -s reload` (`HTTPS_TLS.md` mục 3) |
| Truy cập trả 502/504 | `dc ps backend`, `dc logs proxy` | Backend dừng hoặc treo. Timeout proxy là 120 giây |
| Kết nối bị đóng ngay, không có trang lỗi | Kiểm tên miền đang gõ | Proxy từ chối mọi Host khác `DOMAIN`. Kiểm `DOMAIN` trong `.env` và DNS |
| Tải tệp lớn báo 413 | Ai trả lỗi | Proxy giới hạn body 12 MB (trang lỗi HTML của nginx). Backend giới hạn tài liệu AI 5 MB (thông báo "Tệp lớn hơn 5 MB"). Đây là giới hạn đã duyệt, không phải lỗi |
| Tải tệp báo 429 | | Vượt giới hạn tần suất tải lên của mỗi người dùng; chờ rồi thử lại |
| Tài liệu đã tải biến mất | | Tài liệu chỉ giữ trong RAM 30 phút và mất khi backend khởi động lại. Đây là thiết kế hiện tại |
| Tính năng AI trả 503 | `AI_API_KEY`, `AI_PROVIDER` | Thiếu khoá hoặc `AI_PROVIDER=disabled`. Sửa `.env`, `dc up -d backend` |
| Đĩa đầy | `df -h`, `docker system df`, `du -sh /srv/bus/backups` | Chép bản sao lưu cũ ra ngoài rồi xoá theo chính sách giữ. **Không** xoá tệp trong volume database. **Không** chạy `docker system prune -a`, `docker volume prune -a` hay `--volumes`. Khi PostgreSQL hết chỗ, giao dịch ghi thất bại; giải phóng chỗ rồi kiểm `dc logs db` |
| Nghi bí mật bị lộ | | `PRODUCTION_CONFIGURATION.md` mục 7: đổi ngay, thu hồi khoá AI, xác định phạm vi, ghi biên bản không kèm giá trị |

---

## 10. Checklist

### 10.1 Trước khi triển khai (lần đầu hoặc cập nhật)

- [ ] Commit cần triển khai đã được duyệt; `git status --porcelain` trống.
- [ ] Các mục 1.5 đã có quyết định của chủ hệ thống.
- [ ] DNS trỏ đúng; cổng 80/443 mở; 5432 không mở.
- [ ] `.env` quyền `600`; `sudo python3 scripts/check_prod_env.py .env --check-files` là `OK: 0 error(s)`; đã đọc mọi WARNING.
- [ ] `APP_VERSION` = commit mới; image bản cũ còn trong `docker image ls`.
- [ ] Chứng chỉ thật có trong `TLS_CERT_DIR`, còn hạn.
- [ ] (Cập nhật) Đã sao lưu theo 6.2; `sha256sum -c` OK; số bảng khớp; đã ghi revision Alembic và tên tệp.
- [ ] (Cập nhật) Đã đọc migration mới và biết rollback cần 7.2 hay 7.3.
- [ ] Đã thông báo người dùng về thời gian bảo trì và việc mất trạng thái AI trong RAM.
- [ ] Có người có quyền quyết định rollback trong suốt thời gian triển khai.

### 10.2 Sau khi triển khai

- [ ] `dc ps`: 4 service `healthy`.
- [ ] `/api/v1/health` báo `database: connected`.
- [ ] `alembic current` = `alembic heads`.
- [ ] HTTP chuyển 301 sang HTTPS; đủ header bảo mật; `/api/v1/docs` trả 404; Host lạ bị từ chối.
- [ ] CORS từ chối nguồn lạ.
- [ ] Đăng nhập ADMIN; các màn hình chính mở được; tải lại đường dẫn con không lỗi.
- [ ] Audit có dòng `auth.login_failed` mới.
- [ ] Console trình duyệt không có lỗi CSP.
- [ ] Log backend không có traceback hay `refusing`.
- [ ] (Nếu có khoá AI) Một câu hỏi AI trả lời được.
- [ ] Đã ghi nhật ký triển khai.

### 10.3 Trước khi rollback

- [ ] Xác định rõ triệu chứng; đã lưu log: `dc logs --since 1h backend > /srv/bus/incident-<ngày>.log`.
- [ ] Biết `OLD_COMMIT`, `OLD_VERSION`; image cũ còn.
- [ ] Biết bản mới có migration không, và đã chọn 7.2 hay 7.3 (mục 7.1).
- [ ] (7.3) Đã dừng backend và đã sao lưu trạng thái hiện tại.
- [ ] (7.3) Có bản sao lưu trước cập nhật, `sha256sum -c` OK.
- [ ] (7.3) Chủ hệ thống đã chấp nhận phần dữ liệu sẽ mất (mục 7.5).
- [ ] Không dùng `alembic downgrade` nếu chưa đủ điều kiện ở 7.4.
- [ ] Đã thông báo người dùng.

---

## 11. Điều kiện GO / NO-GO

**GO** chỉ khi **tất cả** điều kiện sau đúng:

1. Toàn bộ mục 10.1 đã đánh dấu.
2. Lần triển khai này (hoặc một lần trước, cùng cấu hình) đã chạy đủ mục 4 trên **máy chủ thử**, vì Docker/HTTPS chưa từng được kiểm (mục 12).
3. Đã chạy thử quy trình sao lưu 6.2 và khôi phục 6.4–6.5 bằng Docker ít nhất một lần, có kết quả khớp.
4. Đã chạy thử rollback ứng dụng 7.2 ít nhất một lần trên máy chủ thử.
5. Chứng chỉ thật hợp lệ; `certbot renew --dry-run` thành công.
6. Bản sao lưu được chép ra ngoài máy chủ.

**NO-GO** nếu có **bất kỳ** điều nào sau:

- `check_prod_env.py` báo lỗi, hoặc `.env` chưa có quyền `600`.
- Chưa có bản sao lưu đã kiểm trước một lần cập nhật có migration.
- Backend không `healthy`, health không `connected`, hoặc audit không ghi.
- HTTPS chưa hoạt động bằng chứng chỉ thật.
- Image bản trước không còn (không rollback được), trừ lần triển khai đầu tiên.
- Còn thiếu quyết định ở mục 1.5 ảnh hưởng tới vận hành: chưa có nơi lưu bản sao lưu ngoài máy, hoặc chưa có người được quyền rollback.

---

## 12. Lệnh đã kiểm chứng và chưa kiểm chứng

### 12.1 Đã chạy thật (TASK 27, Windows, PostgreSQL 18.6 cục bộ, không có Docker)

| Lệnh / quy trình | Kết quả |
|---|---|
| `scripts/db-backup.ps1`, `scripts/db-restore.ps1` (PostgreSQL ngoài Docker) | PASS, chi tiết ở `DATABASE_BACKUP_RESTORE.md` mục 10 |
| `scripts/check_prod_env.py` | PASS: mẫu chưa điền bị báo lỗi, mẫu điền đúng OK, 12 kiểu sai đều bị bắt; `APP_VERSION` trống, `local`, `bad/tag`, `.x` bị cảnh báo hoặc báo lỗi đúng; không in giá trị |
| `alembic heads`, `alembic history` | Chạy được mà không cần kết nối database; head là `c5e7a9d1f3b4` |
| `alembic upgrade <rev>:head --sql` | **Lỗi** ở `c5e7a9d1f3b4` (migration đọc dữ liệu). Đã ghi vào 3.7: không dùng |
| `pg_dump -Fc` ghi stdout vào tệp; `pg_restore --list` và `--data-only -f -` đọc từ stdin | PASS trên `ai_smart_bus_test` (chỉ đọc): 16 mục dữ liệu, 16 khối COPY |
| `bus_backup`, `bus_verify_restore` (6.2, 6.5), công cụ PostgreSQL chạy trực tiếp thay cho `dc exec` | PASS trên `ai_smart_bus_test` (chỉ đọc): 16 bảng, 423 dòng khớp; sửa `.rowcounts` thì báo lệch |
| `bus_backup`, `bus_restore`, `bus_verify_restore` với `dc` giả lập lỗi | 18/18 trường hợp đúng như mô tả ở 6.1 |
| Cú pháp của 30 khối lệnh bash trong tài liệu (`bash -n`, sau khi thay chỗ `<...>`) | 30/30 OK |
| `sha256sum -c` với tệp `.sha256` định dạng của `db-backup.ps1` | `OK`; sửa một byte thì `FAILED`, mã thoát 1 |
| Backend production: từ chối cấu hình sai, chờ database, từ chối khi không có audit | PASS (Phase 3–4: pytest và uvicorn thật) |
| CORS, CSP, header bảo mật, chặn tài liệu API | PASS qua máy chủ thay thế, **không phải Nginx** (`HTTPS_TLS.md` mục 7.1) |
| `app.cli.create_user` | Đã dùng ở Phase 3 trên database test. Tài khoản được tạo; dòng thông báo cuối lỗi mã hoá trên console cp1252 |
| Build frontend production, quét bundle | PASS (Phase 2, 4, 7, 9), bằng `npm run build` cục bộ, **không phải** `docker build` |
| Access log của backend không ghi query string (Phase 9) | PASS: `backend/tests/test_access_log.py` chạy uvicorn thật với cùng cờ như `CMD` của image, và chạy thử cả `uvicorn --reload`. Không lộ số điện thoại, email, từ khoá, token, header hay body. Đối chứng âm: tắt bộ lọc thì giá trị trong query bị lộ |
| `scripts/check_deploy_config.py` (kiểm tĩnh compose, Dockerfile, Nginx, `.env.example`, tài liệu) | 44/44 PASS. Chỉ đọc tệp, **không** thay kiểm runtime |

### 12.2 NOT TESTED: phải kiểm trên máy chủ thử

- Mọi lệnh `docker`, `docker compose` (`dc …`): build, `up`, `run`, `exec`, healthcheck, mạng, volume external, `read_only`, `cap_drop`.
- `alembic` và `create_user` chạy trong container.
- Nginx: template, chuyển hướng, `ssl_reject_handshake`, HSTS, chứng chỉ, `nginx -s reload`.
- certbot: lấy chứng chỉ, chuyển webroot, `renew --dry-run`, deploy hook.
- Sao lưu và khôi phục qua `docker compose exec -T` (mục 6); `bus_restore` với database thật; xác thực `local trust` qua socket trong image `postgres` (nếu bị hỏi mật khẩu thì lệnh sẽ dừng); xoá database tạm (6.6).
- Rollback ứng dụng (7.2), khôi phục database và chuyển `POSTGRES_DB` (7.3), `alembic downgrade` (7.4).
- Hành vi khi khởi động lại máy chủ, khi đĩa đầy, khi database mất kết nối lúc đang chạy.
- Thời gian gián đoạn, tài nguyên thực tế.
- Trình duyệt thật qua HTTPS: Chrome/Edge, Safari, Android, iOS; micro; tải tài liệu.

---

## 13. Giới hạn và việc cần chủ hệ thống quyết định

| Hạng mục | Tình trạng | Cần quyết định |
|---|---|---|
| Docker/HTTPS/rollback chưa chạy thật | NOT TESTED | Có máy chủ thử để chạy mục 3–7 trước production |
| Sao lưu trong Docker bằng hàm bash trong tài liệu | Script Phase 1 không với tới database trong Docker (mục 6.1) | Có chuyển `bus_backup`/`bus_restore` thành tệp script trong `scripts/` (để chạy theo lịch, có test) không; hay mở cổng database chỉ trên `127.0.0.1` để dùng script PowerShell (thay đổi kiến trúc mạng) |
| Lịch sao lưu, thời gian giữ, nơi lưu ngoài máy | Chưa có | Tần suất, số bản giữ, nơi lưu, mã hoá |
| Lock file dependency, ghim digest image | Chưa làm (theo chỉ đạo) | Có làm trước production không. Không có thì build lại một commit cũ có thể ra image khác |
| Bí mật dạng văn bản trong `.env` và biến môi trường container | Như mô tả | Docker secrets hoặc kho quản lý bí mật |
| Giám sát và cảnh báo | Chưa có (chỉ có healthcheck và log Docker) | Công cụ giám sát health từ bên ngoài, gom log, cảnh báo hết hạn chứng chỉ |
| Trạng thái AI trong RAM, 1 worker | Thiết kế hiện tại (TASK 26) | Chấp nhận mất trạng thái khi khởi động lại |
| Mức mất dữ liệu và thời gian gián đoạn chấp nhận được | Chưa đo | Mục tiêu RPO/RTO sau khi đo trên máy chủ thử |
| HSTS lâu dài, `includeSubDomains`/`preload` | Mặc định 300 giây | Lịch tăng (`HTTPS_TLS.md` mục 4) |
| Thời gian theo dõi sau mỗi lần cập nhật | Chưa có | Thời lượng và người chịu trách nhiệm |
