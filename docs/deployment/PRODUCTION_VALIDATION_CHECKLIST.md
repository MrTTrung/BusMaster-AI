# Checklist nghiệm thu trước khi triển khai production (TASK 27)

Tài liệu cho người nghiệm thu và người vận hành AI Smart Bus. Dùng trước **mỗi** lần triển khai production, kể cả lần cập nhật. Tài liệu này không thay thế các hướng dẫn chi tiết: nó chỉ ra cần kiểm gì, kiểm thế nào, cần giữ bằng chứng gì, và khi nào được triển khai.

| Tài liệu chi tiết | Dùng cho |
|---|---|
| `PRODUCTION_DEPLOYMENT.md` | Chuẩn bị máy chủ, triển khai, smoke test, sao lưu trong Docker, rollback, vận hành |
| `PRODUCTION_CONFIGURATION.md` | Biến môi trường, bí mật, luân chuyển bí mật |
| `HTTPS_TLS.md` | Chứng chỉ, gia hạn, HSTS, header bảo mật, CSP |
| `DATABASE_BACKUP_RESTORE.md` | Script sao lưu/khôi phục PowerShell (PostgreSQL ngoài Docker) |

> **Tóm tắt trạng thái lúc viết (TASK 27, 2026-12-23):** mã nguồn, database cục bộ, frontend và các bộ E2E đã được kiểm thật trên máy phát triển Windows. **Docker, Compose, Nginx, HTTPS, chứng chỉ, sao lưu/khôi phục trong Docker và rollback chưa từng chạy**, vì máy kiểm thử không có Docker. Kết luận hiện tại ở cuối tài liệu: **NO-GO cho production**. Hệ thống đủ điều kiện để bắt đầu nghiệm thu trên một máy chủ thử (staging).

> **Cập nhật TASK 28 (2026-12-24):** Docker build và runtime đã chạy thật trên Docker Desktop (WSL 2) của máy phát triển, với database PostgreSQL cô lập trong container, chứng chỉ tự ký và cổng chỉ mở trên `127.0.0.1`. Các mục có bằng chứng mới được ghi ở phần "Cập nhật TASK 28" của nhóm B–F và H.5, nhãn `PASS (Docker cục bộ)`. HTTPS bằng chứng chỉ thật, máy chủ Linux, sao lưu/khôi phục trong Docker và rollback **vẫn chưa chạy**. Kết luận vẫn là **NO-GO cho production**. Báo cáo: `TASK_28_DOCKER_RUNTIME_REPORT.md`.

---

## 0. Cách dùng tài liệu

### 0.1 Nhãn trạng thái

| Nhãn | Ý nghĩa |
|---|---|
| `PASS` | Đã **chạy thực tế** và có bằng chứng. Đọc code hoặc suy luận không được ghi `PASS` |
| `FAIL` | Đã chạy và kết quả không đạt |
| `NOT TESTED` | Chưa chạy. Nếu cấu hình đã được kiểm tĩnh (đọc tệp, so khớp tự động), ghi kèm `(tĩnh: PASS)`. Kiểm tĩnh **không** thay được kiểm runtime |
| `PENDING` | Chưa làm được vì còn thiếu điều kiện (máy chủ, domain, chứng chỉ) hoặc quyết định của chủ hệ thống |
| `PASS (Docker cục bộ)` | TASK 28: đã chạy trên Docker Desktop (WSL 2) của máy phát triển Windows, database cô lập, chứng chỉ tự ký, cổng chỉ trên `127.0.0.1`. **Chưa phải** máy chủ Linux, tên miền hay chứng chỉ thật |

Mỗi nhóm A–H có hai lớp trạng thái:

1. **Cột "TASK 27"**: kết quả đã có, lấy từ các phase 0–7 của TASK 27. `PASS` ở cột này là PASS **trên máy phát triển**, chưa phải trên máy chủ production.
2. **Ô `- [ ]` và dòng "Kết quả lần này"**: người nghiệm thu điền khi chạy lại trên môi trường đích. Chỉ đánh dấu `- [x]` khi đã có bằng chứng.

### 0.2 Thông tin lần nghiệm thu (người thực hiện điền)

```text
Ngày giờ bắt đầu (UTC)     :
Ngày giờ kết thúc (UTC)    :
Người thực hiện            :
Người phê duyệt Go/No-Go   :
Môi trường                 : [ ] staging   [ ] production
Máy chủ (tên / nhà cung cấp, KHÔNG ghi IP công khai vào tệp dùng chung):
Hệ điều hành / Docker / Compose:
Branch / commit triển khai :
APP_VERSION                :
Commit / APP_VERSION trước đó (để rollback):
Thư mục lưu bằng chứng     : (ngoài repo, ví dụ /srv/bus/evidence/<ngày>/)
```

### 0.3 Quy tắc ghi bằng chứng

- Lưu bằng chứng **ngoài repo**, ví dụ `/srv/bus/evidence/<ngày>/`, quyền `700`. Ghi tên tệp bằng chứng vào cột "Bằng chứng" của từng nhóm.
- **Không** đưa vào bằng chứng: giá trị trong `.env`, mật khẩu, access/refresh token, khoá AI, khoá riêng TLS, nội dung bản sao lưu, dữ liệu cá nhân của khách hàng. Che (`<redacted>`) trước khi lưu.
- **Không** lưu kết quả của `docker compose config` (không có `--quiet`) hay `docker inspect` toàn bộ: hai lệnh này in bí mật.
- Ảnh chụp màn hình chỉ chụp phần cần thiết; che email, số điện thoại, họ tên khách thật.

### 0.4 Hai loại môi trường lệnh

- Khối ` ```powershell ` chạy trên **máy phát triển Windows** (Windows PowerShell 5.1), trong thư mục repo.
- Khối ` ```bash ` chạy trên **máy chủ Linux**, trong `/srv/bus/app`, sau khi đã định nghĩa hàm `dc` một lần mỗi phiên:

  ```bash
  cd /srv/bus/app
  dc() { docker compose -f docker-compose.prod.yml --env-file .env "$@"; }
  ```

- `bus.example.vn` là **tên miền minh hoạ**; thay bằng `DOMAIN` thật. `<...>` là chỗ phải điền.

### 0.5 Điều kiện dừng ngay (áp dụng cho mọi nhóm)

Dừng nghiệm thu, không triển khai tiếp, và ghi lại lý do nếu:

- một lệnh sắp chạy trỏ vào database đang phục vụ người dùng mà bước đó **không** yêu cầu;
- cần xoá volume, xoá database, `alembic downgrade`, `docker system prune -a` hoặc `dc down -v` mà chưa có phê duyệt bằng văn bản;
- phát hiện bí mật thật trong Git, image, bundle frontend hoặc log;
- bản sao lưu trước cập nhật chưa đạt `BACKUP OK` và `sha256sum -c` OK.

---

## A. Repository và cấu hình

**Mục đích.** Đảm bảo triển khai đúng mã nguồn đã duyệt, cấu hình đầy đủ và hợp lệ, và không có bí mật nào nằm trong Git hay trong bundle công khai.

### Trạng thái đến TASK 27

| ID | Hạng mục | TASK 27 | Bằng chứng / ghi chú |
|---|---|---|---|
| A1 | Commit triển khai đã được duyệt, đã push, local trùng remote | `PENDING` | Lúc viết, HEAD = origin = `5a27810` (branch `feature/frontend-integration`). Toàn bộ thay đổi của TASK 27 **chưa commit** (để dành cho Phase 9). Chưa có commit nào được duyệt cho production |
| A2 | `.env.example` đủ mọi biến compose dùng | `PASS` (tĩnh) | Kiểm tĩnh Phase 7: 19/19 biến `${VAR}` trong compose có trong `.env.example`. Biến bắt buộc (`:?`) để trống. Không có giá trị bí mật thật |
| A3 | `check_prod_env.py` phát hiện cấu hình sai | `PASS` | Bản sao nguyên `.env.example`: 6 lỗi. Bản điền đúng (giá trị giả): `OK: 0 error(s)`. 12 kiểu cấu hình sai đều bị bắt. Không in giá trị nào |
| A4 | Backend từ chối khởi động khi cấu hình sai (`APP_ENV`, `SECRET_KEY`, CORS, mật khẩu DB) | `PASS` | `test_config_secrets` 21, `test_config_security` 9 (pytest Phase 7). Uvicorn thật ở chế độ production (Phase 3–4) |
| A5 | Không có `.env`, khoá riêng, chứng chỉ, dump, bí mật thật trong Git | `PASS` (có giới hạn) | Phase 4 quét toàn bộ 103 commit: so khớp chính xác giá trị đang dùng, cộng regex cho các dạng khoá phổ biến. **Chưa dùng gitleaks/trufflehog**, nên không chứng minh tuyệt đối |
| A6 | Bundle frontend chỉ có `VITE_*` công khai | `PASS` | Phase 7: bundle mới (90 tệp) không chứa giá trị bí mật nào đang dùng, và không có tên biến chỉ ở server. Docker build chỉ truyền 3 biến `VITE_*` công khai (tĩnh: PASS) |
| A7 | `.env` trên máy chủ quyền `600`, `APP_VERSION` đúng commit | `NOT TESTED` | Chưa có máy chủ |

### Các bước

```powershell
# Máy phát triển, trong thư mục repo
git branch --show-current
git fetch origin
git rev-parse HEAD
git rev-parse "origin/$(git branch --show-current)"      # phải trùng dòng trên
git status --porcelain                                    # trên máy build/triển khai phải trống
```

```bash
# Máy chủ
git rev-parse HEAD                     # = commit đã duyệt
git status --porcelain                 # phải trống
stat -c '%a %U' .env                   # 600 <tài-khoản-vận-hành>
grep '^APP_VERSION=' .env              # = git rev-parse --short=12 HEAD; không trống, không 'local'/'latest'
sudo python3 scripts/check_prod_env.py .env --check-files

# Không có tệp nhạy cảm nào được Git theo dõi (kết quả phải trống)
git ls-files | grep -Ei '(^|/)\.env($|\.)|\.pem$|\.key$|\.p12$|\.pfx$|\.dump($|\.)|(^|/)backups/' | grep -v '\.env\.example$'
# Lịch sử: tệp nhạy cảm từng được thêm vào (kết quả phải trống)
git log --all --diff-filter=A --name-only --format= | sort -u \
  | grep -Ei '(^|/)\.env($|\.)|\.pem$|\.key$|\.dump($|\.)' | grep -v '\.env\.example$'
```

- [ ] A1. Ghi commit, branch và `APP_VERSION` vào mục 0.2. Commit đã được duyệt và có trên remote.
- [ ] A2. `git status --porcelain` trống trên máy chủ.
- [ ] A3. `.env` quyền `600`, chủ sở hữu là tài khoản vận hành.
- [ ] A4. `check_prod_env.py --check-files`: `OK: 0 error(s)`. Đã đọc và ghi lại lý do chấp nhận từng `WARNING`.
- [ ] A5. `BACKEND_CORS_ORIGINS` đúng **một** nguồn `https://<DOMAIN>`, không có `*` hay `http://`.
- [ ] A6. `SECRET_KEY`, `POSTGRES_PASSWORD` được sinh trên chính máy chủ, khác nhau, không dùng lại từ môi trường khác.
- [ ] A7. `AI_API_KEY`: hoặc để trống (AI tắt, trả 503), hoặc có phê duyệt ngân sách (xem C8).
- [ ] A8. Hai lệnh `git ls-files` / `git log` ở trên đều không trả kết quả.
- [ ] A9. Shell dùng để build không có biến `VITE_*` lạ: `env | grep '^VITE_'` trống, hoặc chỉ có `VITE_SUPPORT_PHONE`, `VITE_SUPPORT_ZALO_URL`.

**Kết quả mong đợi.** Đúng commit; `.env` đầy đủ, quyền `600`; công cụ kiểm tra OK; không có tệp nhạy cảm trong Git.

**Bằng chứng cần lưu.** Commit hash, `APP_VERSION`, dòng cuối của `check_prod_env.py` (không có giá trị), kết quả rỗng của hai lệnh quét Git, quyền tệp `.env`.

**PASS/FAIL.** PASS khi A1–A9 đều đạt. FAIL nếu có lỗi từ `check_prod_env.py`, `.env` cho người khác đọc được, hoặc có tệp nhạy cảm trong Git (dừng ngay, xem `PRODUCTION_CONFIGURATION.md` mục 7).

Kết quả lần này: `____` (PASS / FAIL / NOT TESTED / PENDING) — Bằng chứng: `____`

---

## B. Database và sao lưu

**Mục đích.** Database đúng phiên bản và đúng revision. Có bản sao lưu đã kiểm, khôi phục được vào database **mới** mà không ghi đè database đang chạy. Có đường lui khi migration lỗi.

### Trạng thái đến TASK 27

| ID | Hạng mục | TASK 27 | Bằng chứng / ghi chú |
|---|---|---|---|
| B1 | PostgreSQL kết nối được, phiên bản | `PASS` (cục bộ) | PostgreSQL 18.6 trên Windows. Image production `postgres:18-bookworm`: `NOT TESTED` |
| B2 | Alembic head | `PASS` | `alembic heads` = `c5e7a9d1f3b4`, chạy không cần database. `alembic upgrade --sql` **lỗi** ở revision này: không dùng |
| B3 | Sao lưu + checksum + manifest (`db-backup.ps1`) | `PASS` (cục bộ) | Phase 1: 16 bảng / 430 dòng. Phase 7: `BACKUP OK` trên `ai_smart_bus_test`, `sha256sum -c` OK |
| B4 | Khôi phục vào database mới (`db-restore.ps1`) | `PASS` (cục bộ) | Phase 1: 16/16 bảng, 430/430 dòng, md5 mọi dòng trùng, Alembic trùng |
| B5 | Từ chối khôi phục không an toàn | `PASS` (cục bộ) | Phase 1: 10 ca. Phase 7: 6 ca (database được bảo vệ, đích có dữ liệu, thiếu `-CreateDatabase`, xác nhận sai, tên không hợp lệ, SHA-256 lệch), không database nào được tạo |
| B6 | API chạy trên bản khôi phục | `PASS` (cục bộ) | Phase 1: health `connected`; đăng nhập 200/401/403; số xe, tài xế, khách, đặt chỗ, chuyến đúng như nguồn |
| B7 | Sao lưu/khôi phục **trong Docker** (`bus_backup`, `bus_restore`, `bus_verify_restore`) | `NOT TESTED` | Hàm được chạy với công cụ PostgreSQL cục bộ thay cho `dc exec`: sao lưu và đối chiếu PASS. 18/18 ca lỗi giả lập đúng. `bus_restore` chưa chạy với database thật. Qua `docker compose exec -T`: chưa chạy |
| B8 | Rollback khi migration lỗi | `NOT TESTED` | Quy trình viết ở `PRODUCTION_DEPLOYMENT.md` mục 5.6 và 7, chưa chạy |
| B9 | Lịch sao lưu, thời gian giữ, nơi lưu ngoài máy, RPO/RTO | `PENDING` | Chờ chủ hệ thống quyết định |

**Cập nhật TASK 28.** B1: image `postgres:18-bookworm` (PostgreSQL 18.7) chạy trong Docker cục bộ, database cô lập `ai_smart_bus_docker_test` trên volume riêng; `alembic upgrade head` chạy bằng `run --rm backend` lên `c5e7a9d1f3b4` (16 bảng): `PASS (Docker cục bộ)`. B7 (sao lưu/khôi phục trong Docker) và B8: **vẫn `NOT TESTED`**, TASK 28 không chạy.

### Các bước (máy chủ, database trong Docker)

```bash
dc ps db                                                     # healthy
dc exec -T db sh -c 'psql -X -At -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "SHOW server_version"'
dc run --rm migrate alembic heads                            # migrate = owner (DATABASE_ROLES_RLS.md)
dc run --rm migrate alembic current                          # = heads (sau khi migrate)
```

- [ ] B1. `dc ps db` là `healthy`. Ghi phiên bản PostgreSQL.
- [ ] B2. Ghi `alembic current` **trước** khi cập nhật (revision cũ) và `alembic heads` của bản mới.
- [ ] B3. Bản mới có migration không: `git diff --stat <commit-cũ> <commit-mới> -- backend/alembic/versions`. Nếu có, đọc `upgrade()`/`downgrade()` và ghi kết luận "rollback cần 7.2 hay 7.3" (`PRODUCTION_DEPLOYMENT.md` mục 7.1).
- [ ] B4. Trước migration: `dc stop backend`, rồi sao lưu theo `PRODUCTION_DEPLOYMENT.md` mục 6.2 (`bus_backup`). Chỉ đi tiếp khi in `BACKUP OK`.
- [ ] B5. Tệp sao lưu có đủ 4 tệp: `.dump`, `.dump.sha256`, `.dump.rowcounts`, `.dump.alembic`. Chạy `sha256sum -c` → `OK`.
- [ ] B6. **Khôi phục thử** bản sao lưu đó vào một database **mới** theo mục 6.4 (`bus_restore`), ví dụ `ai_smart_bus_restorecheck_<ngày>`. Tên đích không được trùng `POSTGRES_DB`. Hàm bắt gõ lại tên để xác nhận.
- [ ] B7. `bus_verify_restore`: in `SỐ BẢNG VÀ SỐ DÒNG KHỚP`, revision Alembic trùng `.alembic`.
- [ ] B8. (Staging) Trỏ một backend thử vào database đã khôi phục, kiểm `/api/v1/health` = `connected`, đăng nhập, mở danh sách xe/chuyến/đặt chỗ. **Không** làm bước này bằng backend production.
- [ ] B9. Xoá database khôi phục thử theo mục 6.6, **chỉ** sau khi đã kiểm tên hai lần. Không bao giờ xoá `POSTGRES_DB`.
- [ ] B10. Chép bản sao lưu ra ngoài máy chủ (nơi do chủ hệ thống chỉ định). Ghi nơi lưu, không ghi thông tin đăng nhập.
- [ ] B11. Migration: `dc run --rm migrate alembic upgrade head`, rồi `alembic current` = `heads`. Lỗi thì **dừng**, không chạy lại, và làm theo B12.
- [ ] B11a. Role runtime: `dc run --rm migrate python -m app.cli.db_roles ensure-runtime-login --name <APP_DB_USER>`, rồi `... db_roles verify --name <APP_DB_USER>` thoát mã 0 (17 bảng `rls=True force=True policies=1`; role không superuser, không bypassrls). Sau khi khôi phục (B6), chạy `db_roles apply-grants` trên database khôi phục trước B8.
- [ ] B11b. Backend chạy bằng role runtime: `dc exec -T backend python -c "from app.db.session import engine; from sqlalchemy import text; print(engine.connect().execute(text('select current_user')).scalar())"` in ra `APP_DB_USER`, không phải `POSTGRES_USER`. Log khởi động không có `not restricted by row-level security`.
- [ ] B12. Khi migration lỗi hoặc bản mới phải lùi: dùng `PRODUCTION_DEPLOYMENT.md` mục 7.3 (khôi phục bản sao lưu vào database mới, rồi chuyển). **Không dùng `alembic downgrade` làm phương án mặc định**: mọi `downgrade()` trong repo xoá bảng và dữ liệu (mục 7.4). Chỉ dùng khi đủ ba điều kiện: chủ hệ thống duyệt bằng văn bản, có bản sao lưu ngay trước đó, và đã thử đúng lệnh đó trên một bản khôi phục.

> **Cảnh báo.** `bus_restore`, `createdb`, `dropdb` và mọi thay đổi `POSTGRES_DB` đều tác động lên server database. Đọc lại tên database đích trước khi nhấn Enter. Không có lệnh nào trong checklist này ghi đè database đang chạy. Nếu thấy một bước yêu cầu làm vậy, dừng lại (mục 0.5).

**Kết quả mong đợi.** `BACKUP OK`; SHA-256 OK; khôi phục vào database mới khớp số bảng, số dòng và revision; API đọc được dữ liệu đã khôi phục trên staging; bản sao lưu có bản chép ngoài máy.

**Bằng chứng cần lưu.** Dòng `BACKUP OK …` (tên tệp, số bảng, revision); kết quả `sha256sum -c`; dòng `RESTORE OK` và `SỐ BẢNG VÀ SỐ DÒNG KHỚP`; revision trước/sau migration; thời gian chạy sao lưu, khôi phục, migration (dùng cho RPO/RTO). Không lưu nội dung tệp sao lưu.

**PASS/FAIL.** PASS khi B1–B11 đạt. FAIL nếu không có bản sao lưu đã kiểm trước một lần cập nhật có migration, khôi phục thử lệch, hoặc migration lỗi (khi đó chuyển sang mục H).

Kết quả lần này: `____` — Bằng chứng: `____`

---

## C. Backend

**Mục đích.** Backend chỉ chạy khi cấu hình an toàn, kết nối được database và bật được audit. Phân quyền đúng. Giới hạn tần suất và IP thật hoạt động sau proxy. Lỗi không lộ thông tin nội bộ. AI giữ đúng các giới hạn đã duyệt.

### Trạng thái đến TASK 27

| ID | Hạng mục | TASK 27 | Bằng chứng / ghi chú |
|---|---|---|---|
| C1 | Kiểm cấu hình production khi khởi động | `PASS` | pytest `test_config_secrets` 21, `test_config_security` 9; uvicorn production thật ở Phase 3–4. Giá trị bị từ chối không in ra log |
| C2 | Khởi động và khởi tạo audit (từ chối chạy khi không có audit) | `PASS` | `test_startup_audit` 10, `test_audit_logs` 15 |
| C3 | Health và kết nối database | `PASS` (cục bộ) | `test_health` 2; `/api/v1/health` = `connected` trên bản khôi phục (Phase 1). Healthcheck container: `NOT TESTED` (tĩnh: PASS, yêu cầu `connected`) |
| C4 | Xác thực, phân quyền, RBAC | `PASS` | pytest: `test_auth` 16, `test_registration` 26, `test_role_change` 15, `test_users` 9, `test_backend_integration` 52 cùng các test nghiệp vụ |
| C5 | Giới hạn tần suất | `PASS` | `test_rate_limit_unit` 4 và các test đăng nhập. Giới hạn nằm trong RAM của 1 worker |
| C6 | Trusted proxy, IP thật của client | `NOT TESTED` (tĩnh: PASS) | Nginx ghi đè `X-Forwarded-For` bằng `$remote_addr`; backend chỉ tin `FORWARDED_ALLOW_IPS = PROXY_IP`; uvicorn chạy `--proxy-headers`. Chưa chạy qua Nginx thật |
| C7 | Lỗi API không lộ stack trace; log không có bí mật/PII | `PASS` | Phase 3: 401/422 không lộ stack trace; không có header `Server`. Log không in giá trị cấu hình. Phase 9: access log của Uvicorn bỏ query string (`app/core/access_log.py`). `backend/tests/test_access_log.py` chạy uvicorn thật với cùng cờ như Docker: số điện thoại, email, từ khoá tìm kiếm, token trong query, header `Authorization`/`Cookie` và body đều không xuất hiện trong log; method, path, mã trạng thái vẫn có. Đối chứng âm: tắt bộ lọc thì 4 giá trị trong query bị lộ. Chạy trong container: `NOT TESTED` |
| C8 | AI guard, NEW-01, giới hạn dữ liệu gửi LLM | `PASS` | pytest AI 260 test, gồm 15 test NEW-01. Security probe 92/92: trong 302 prompt (6 prompt gợi ý xe), không có UUID nào ngoài `<user_input>`. Mã ứng viên `XE-xx`/`TX-xx` chỉ có giá trị trong từng lần gọi. LLM giả, **không gọi Gemini thật** |
| C9 | Gemini thật | `PENDING` | Chưa có phê duyệt ngân sách. Không thuộc checklist mặc định |

**Cập nhật TASK 28.** C3: healthcheck của container backend trả 0 khi database chạy và 1 khi database dừng (health báo `error: OperationalError`): `PASS (Docker cục bộ)`. C2 ở runtime: database không lên sau 10 lần thử thì backend ghi `StartupError … refusing to start without the audit trail` và thoát: `PASS (Docker cục bộ)`. C6: `PASS một phần (Docker cục bộ)`, xem F7.

### Các bước (máy chủ)

```bash
dc ps backend                                                       # healthy
dc exec backend python /usr/local/bin/healthcheck.py; echo "exit=$?" # 0
curl -s https://bus.example.vn/api/v1/health                        # "database":"connected"
dc logs --since 15m backend | grep -iE 'traceback|refusing|error' || echo "không có lỗi"

# RBAC từ phía API: không token -> 401
curl -s -o /dev/null -w '%{http_code}\n' https://bus.example.vn/api/v1/audit-logs     # 401

# IP thật: gọi health từ máy của người kiểm, rồi xem backend ghi IP nào
curl -s -o /dev/null https://bus.example.vn/api/v1/health
dc logs --since 2m backend | grep 'GET /api/v1/health' | grep -v '127.0.0.1' | tail -1
# phải là IP công khai của người kiểm, KHÔNG phải PROXY_IP (172.30.0.10).
# Dòng từ 127.0.0.1 là healthcheck của container (mỗi 30 giây), bỏ qua.
```

- [ ] C1. Backend `healthy`, healthcheck thoát `0`, `/api/v1/health` báo `database: connected`.
- [ ] C2. Log khởi động không có `refusing to start`, `audit trail could not be initialised` hay traceback.
- [ ] C3. Không token: `/api/v1/audit-logs` trả `401`. Với token CUSTOMER (tài khoản thử, xem G-post): trả `403`. Với token ADMIN: `200`.
- [ ] C4. Audit: đăng nhập sai một lần, rồi kiểm có dòng `auth.login_failed` mới (`PRODUCTION_DEPLOYMENT.md` mục 4.5).
- [ ] C5. IP thật: log backend ghi IP của người kiểm, không phải `PROXY_IP`. Nếu ghi `PROXY_IP`, giới hạn đăng nhập theo IP sẽ gộp mọi người dùng làm một: **FAIL**.
- [ ] C6. Giới hạn đăng nhập (chỉ trên staging hoặc tài khoản thử): sai mật khẩu liên tiếp vượt `LOGIN_MAX_FAILURES` (mặc định 5) → bị chặn tạm thời. Không thử trên tài khoản thật của người dùng.
- [ ] C7. Gửi request sai định dạng (ví dụ JSON hỏng tới `/api/v1/auth/login`): `422`, không có stack trace hay đường dẫn tệp trong phản hồi.
- [ ] C8. Log backend và proxy trong 15 phút không chứa token, mật khẩu, khoá AI. Kiểm nhanh: `dc logs --since 15m backend proxy | grep -ciE 'bearer |password=|eyJ[a-zA-Z0-9_-]{10,}\.'` → `0`.
- [ ] C9. Query string không vào access log của backend: `curl -s -o /dev/null 'https://bus.example.vn/api/v1/health?probe=chk-backend-query'`, rồi `dc logs --since 2m backend | grep -c 'chk-backend-query'` → `0`. Trong cùng log vẫn phải có dòng `"GET /api/v1/health HTTP/1.1" 200`. Trên giao diện, tìm một khách hàng thử bằng số điện thoại giả, rồi kiểm số đó không có trong `dc logs backend`.
- [ ] C10. AI: không có `AI_API_KEY` thì tính năng AI trả `503`. Đây là hành vi đúng.
- [ ] C11. (Chỉ khi chủ hệ thống duyệt ngân sách bằng văn bản) Một câu hỏi AI ngắn trả lời được. Ghi chi phí ước tính. Mặc định **bỏ qua** bước này và ghi `PENDING`.

**Kết quả mong đợi.** Backend healthy; audit hoạt động; 401/403/200 đúng vai trò; IP thật đến được backend; không lộ stack trace hay bí mật.

**Bằng chứng cần lưu.** Kết quả health (JSON), mã HTTP của C3/C7, dòng log có IP (che bớt octet cuối nếu lưu ở nơi dùng chung), kết quả đếm của C8, ghi chú C9.

**PASS/FAIL.** PASS khi C1–C10 đạt (C11 có thể `PENDING`). FAIL nếu backend không healthy, audit không ghi, RBAC sai, IP luôn là `PROXY_IP`, hoặc log có bí mật.

Kết quả lần này: `____` — Bằng chứng: `____`

---

## D. Frontend

**Mục đích.** Bản build production đúng, không dùng dữ liệu giả, gọi API cùng nguồn, phân quyền và xử lý lỗi đúng trên trình duyệt thật.

### Trạng thái đến TASK 27

| ID | Hạng mục | TASK 27 | Bằng chứng / ghi chú |
|---|---|---|---|
| D1 | TypeScript check | `PASS` | `tsc --noEmit`: 0 lỗi (Phase 7) |
| D2 | Production build | `PASS` (cục bộ) | `vite build`: 2762 module. Build trong Docker: `NOT TESTED` |
| D3 | Không có mock data trong mã nguồn và bundle | `PASS` | Phase 7: quét `src` và `dist`, không có mock/faker/dummy data trong các luồng đã tích hợp |
| D4 | API base URL | `PASS` (tĩnh) | Docker build cố định `VITE_API_BASE_URL=""` → gọi `/api` cùng tên miền |
| D5 | Đăng nhập và RBAC trên giao diện | `PASS` (E2E) | E2E: khách hàng vào `/book`, admin vào Copilot vận hành; API trả 403 cho khách hàng (analytics), tài xế (tài liệu AI), khách hàng (viết văn bản). Route dùng `ProtectedRoute allowedRoles` |
| D6 | Luồng 401 / 403 / 409 / 422 trên giao diện | `NOT TESTED` | **Chưa có E2E riêng.** Chỉ mới đọc mã: `api-client.ts` chỉ huỷ phiên khi 401, giữ phiên khi 403/409/422; `services/ai.ts` ánh xạ 401/403/409/422/429. Phía API đã có test backend |
| D7 | Khôi phục phiên (tải lại trang) và hết hạn phiên | `NOT TESTED` | **Chưa có E2E riêng.** Đọc mã: khôi phục qua `/api/v1/auth/me` với sessionStorage |
| D8 | Responsive | `PASS` (headless Chrome) | E2E TASK 25: 1920/1440/1366/390 px không tràn ngang, bảng có khung cuộn riêng. TASK 16 có ảnh trước/sau trong `docs/audit/` |
| D9 | Trình duyệt thật: Chrome/Edge, Safari, Android, iOS; micro; TTS | `NOT TESTED` | Chỉ mới chạy Chrome headless trên Windows |

**Cập nhật TASK 28.** D2: build trong Docker (`npm ci` + `npm run build`) thành công, image không có Node, không có source map, không có tên biến chỉ ở server: `PASS (Docker cục bộ)`. Chrome headless qua Nginx: trang đăng nhập hiển thị, đăng nhập bằng tài khoản giả gọi `POST /api/v1/auth/login` → 200, 0 vi phạm CSP. D6, D7: **vẫn `NOT TESTED`** (khách hàng về trang công khai `/` sau đăng nhập, nên lần tải lại trong TASK 28 không chứng minh khôi phục phiên).

### Các bước

```powershell
# Máy phát triển (hoặc máy build), thư mục frontend
cd frontend
npm ci
Get-ChildItem Env: | Where-Object Name -like 'VITE_*'     # chỉ được có các biến công khai
npm run build                                              # = tsc --noEmit && vite build
```

- [ ] D1. `npm run build` thoát mã 0, không có lỗi TypeScript.
- [ ] D2. Trên máy chủ, image frontend build thành công (nhóm E). Trong DevTools → Network, mọi request API đi tới `https://<DOMAIN>/api/...`, không có `localhost` hay `127.0.0.1`.
- [ ] D3. Trang không hiện dữ liệu mẫu: danh sách xe/chuyến/đặt chỗ trống hoặc đúng dữ liệu thật trong database.
- [ ] D4. Đăng nhập lần lượt ADMIN, STAFF, DRIVER, CUSTOMER (tài khoản thử). Mỗi vai trò chỉ thấy menu và trang của mình. Gõ thẳng URL trang quản trị khi là CUSTOMER → bị chuyển hướng hoặc báo không có quyền.
- [ ] D5. **401**: đăng nhập, sau đó làm token mất hiệu lực (trên staging: đổi `SECRET_KEY` rồi `dc up -d backend`; hoặc chờ hết hạn). Thao tác tiếp → về trang đăng nhập, có thông báo.
- [ ] D6. **403**: CUSTOMER gọi một chức năng chỉ dành cho ADMIN → thông báo không có quyền, phiên vẫn còn.
- [ ] D7. **409**: tạo xung đột thật trên staging (ví dụ gán cùng một tài xế vào hai chuyến trùng giờ) → thông báo xung đột, không mất dữ liệu đã nhập, phiên vẫn còn.
- [ ] D8. **422**: gửi biểu mẫu thiếu trường bắt buộc → thông báo lỗi theo từng trường, phiên vẫn còn.
- [ ] D9. **Khôi phục phiên**: đăng nhập, tải lại trang ở một đường dẫn con (`/vehicles`) → vẫn đăng nhập, trang hiện đúng, không 404. **Hết phiên**: đóng tab rồi mở lại (sessionStorage), ghi lại hành vi thực tế.
- [ ] D10. Responsive: kiểm ở 1920, 1366, 390 px trên trình duyệt thật.
- [ ] D11. Trình duyệt: ghi kết quả từng trình duyệt vào bảng dưới. Micro và TTS chỉ kiểm qua HTTPS.

| Trình duyệt / thiết bị | Đăng nhập | Trang chính | Tải tài liệu (~5 MB) | Micro | TTS | Console không lỗi CSP | Kết quả |
|---|---|---|---|---|---|---|---|
| Chrome (Windows) | | | | | | | |
| Edge (Windows) | | | | | | | |
| Safari (macOS) | | | | | | | |
| Chrome (Android) | | | | | | | |
| Safari (iOS) | | | | | | | |

Kết quả E2E tự động ở mục G **không** thay cho D5–D9: các luồng đó chưa có kịch bản E2E riêng. Chỉ ghi `PASS` cho D5–D9 khi đã làm tay hoặc có kịch bản mới chạy thật.

**Kết quả mong đợi.** Build sạch; không có dữ liệu giả; mỗi vai trò thấy đúng phần của mình; 401 đưa về đăng nhập, còn 403/409/422 giữ phiên và hiện thông báo; tải lại trang không mất phiên.

**Bằng chứng cần lưu.** Log build (dòng cuối), ảnh chụp từng vai trò (che dữ liệu cá nhân), ảnh/ghi chú từng mã lỗi, bảng trình duyệt đã điền.

**PASS/FAIL.** PASS khi D1–D10 đạt và ít nhất Chrome hoặc Edge trên máy tính đạt ở D11. Các trình duyệt chưa kiểm ghi `NOT TESTED`, và chủ hệ thống quyết định có chấp nhận không. FAIL nếu một vai trò truy cập được trang không thuộc quyền, hoặc 403/409/422 làm mất phiên.

Kết quả lần này: `____` — Bằng chứng: `____`

---

## E. Docker và Compose

**Mục đích.** Image build được; stack chạy đúng thiết kế: chỉ proxy mở cổng, database không ra Internet, container được làm cứng, dữ liệu bền qua khởi động lại.

### Trạng thái đến TASK 27

Toàn bộ nhóm E là **`NOT TESTED`** ở runtime: máy kiểm thử không có Docker, và TASK 27 không được cài Docker/WSL2. Kiểm tĩnh Phase 7 (44/44, đọc tệp bằng Python + PyYAML, không build hay chạy gì):

| ID | Hạng mục | TASK 27 | Kiểm tĩnh đã có |
|---|---|---|---|
| E1 | Build image backend/frontend | `NOT TESTED` (tĩnh: PASS) | Mọi nguồn `COPY` tồn tại; `.dockerignore` loại `.env`, `.venv`, `tests`, `node_modules`, `dist` |
| E2 | `docker compose config` hợp lệ | `NOT TESTED` (tĩnh: PASS) | YAML hợp lệ; 4 service `db`, `backend`, `frontend`, `proxy`; biến bắt buộc dùng `:?` |
| E3 | Database không mở cổng | `NOT TESTED` (tĩnh: PASS) | `db` chỉ ở mạng `backplane` (`internal: true`), không có `ports` |
| E4 | Chỉ proxy mở cổng ra ngoài | `NOT TESTED` (tĩnh: PASS) | Chỉ `proxy` có `ports` (80→8080, 443→8443) |
| E5 | Non-root | `NOT TESTED` (tĩnh: PASS) | Backend `USER app` (uid 10001). Frontend và proxy dùng `nginx-unprivileged` (uid 101). `db` dùng image `postgres` chính thức |
| E6 | Filesystem chỉ đọc, giảm quyền | `NOT TESTED` (tĩnh: PASS) | Backend `read_only: true` + `tmpfs /tmp`. Backend, frontend, proxy: `cap_drop: ALL`, `no-new-privileges`. Frontend, proxy **không** đặt `read_only`; `db` không áp `cap_drop` (image postgres cần đổi quyền khi khởi tạo) |
| E7 | Healthcheck | `NOT TESTED` (tĩnh: PASS) | `db`: `pg_isready`. Backend: health phải `connected`. Frontend: `HEALTHCHECK` trong Dockerfile. Proxy: `/nginx-health` cổng 8081. Proxy chờ backend và frontend `healthy`; backend chờ `db` `healthy` |
| E8 | Restart policy | `NOT TESTED` (tĩnh: PASS) | Cả 4 service `restart: unless-stopped`. Docker **không** tự khởi động lại container `unhealthy` |
| E9 | Volume bền | `NOT TESTED` (tĩnh: PASS) | `ai_smart_bus_pgdata` khai báo `external`; Compose không tự tạo và không xoá |
| E10 | Logging | `NOT TESTED` (tĩnh: PASS) | `json-file`, 10 MB × 5 tệp mỗi service |
| E11 | Giới hạn tài nguyên (CPU/RAM) | `PENDING` | Compose **chưa đặt** giới hạn nào. Chưa đo tài nguyên thực tế. Chủ hệ thống quyết định sau khi đo trên staging |
| E12 | Không tự chạy migration khi khởi động | `NOT TESTED` (tĩnh: PASS) | Không service nào gọi `alembic` khi khởi động |
| E13 | Image nền ghim digest, lock file dependency | `PENDING` | Chưa làm (theo chỉ đạo). Build lại cùng commit có thể ra image khác |

### Cập nhật TASK 28 (Docker Desktop cục bộ, 2026-12-24)

Docker Desktop 4.103.0, Engine 29.10.2 (linux/amd64), Compose v5.8.1, WSL 2. Compose project riêng `ai-smart-bus-t28`, file env giả, override cục bộ ngoài repo (volume `ai_smart_bus_t28_pgdata`, cổng `127.0.0.1:18080/18443`). Chi tiết: `TASK_28_DOCKER_RUNTIME_REPORT.md`.

| ID | TASK 28 | Bằng chứng |
|---|---|---|
| E1 | `PASS (Docker cục bộ)` | Backend 53 s, 389 MB; frontend 30 s, 92,3 MB; cả hai `linux/amd64`. Trong image không có `.env`, `tests`, khoá, dump; log build không chứa bí mật |
| E2 | `PASS (Docker cục bộ)` | `docker compose config` hợp lệ với file env giả và override |
| E3 | `PASS (Docker cục bộ)` | `docker port` của db rỗng; db chỉ ở `backplane` (`internal: true`), không ra được Internet. Kiểm từ máy ngoài Internet: `NOT TESTED` |
| E4 | `PASS (Docker cục bộ)` | Chỉ proxy publish cổng. TASK 28 dùng override `127.0.0.1:18080/18443`; cổng 80/443 trên máy chủ: `NOT TESTED` |
| E5 | `PASS (Docker cục bộ)` | uid lúc chạy: backend 10001, frontend 101, proxy 101; tiến trình chính của db uid 999 |
| E6 | `PASS (Docker cục bộ)` | Backend `ReadonlyRootfs=true`; backend, frontend, proxy `CapDrop [ALL]`, `no-new-privileges:true`; không container nào `privileged` |
| E7 | `PASS (Docker cục bộ)` | 4 service `healthy`; proxy chờ backend và frontend `healthy` khi `up`; healthcheck backend trả 1 khi db dừng |
| E8 | `PASS (Docker cục bộ)` | `unless-stopped`: backend thoát vì `StartupError` được Docker khởi động lại (`RestartCount` 1) và `healthy` khi db lên lại |
| E9 | `PASS (Docker cục bộ)` | `compose down` (không `-v`) rồi `up`: số dòng, revision Alembic giữ nguyên; tài khoản giả vẫn đăng nhập được. Khởi động lại máy chủ: `NOT TESTED` |
| E10 | `NOT TESTED` (tĩnh: PASS) | TASK 28 không đọc `LogConfig` của container |
| E11 | `PENDING` | Không đặt giới hạn; Docker Desktop cấp 12 CPU, khoảng 8 GB RAM. Chưa đo trên staging |
| E12 | `PASS (Docker cục bộ)` | Migration chỉ chạy bằng lệnh riêng `run --rm backend alembic upgrade head`; log khởi động backend không có dòng Alembic |
| E13 | `PENDING` | Không đổi |

### Các bước (máy chủ)

```bash
docker version && docker compose version                    # Compose v2.x
dc config --quiet && echo "COMPOSE CONFIG OK"               # --quiet: KHÔNG in nội dung (nội dung có bí mật)
umask 022
dc build
docker image ls 'ai-smart-bus-*'                            # có tag = APP_VERSION

dc up -d
dc ps                                                       # 4 service healthy

# Cổng: chỉ proxy được publish
docker ps --format '{{.Names}}\t{{.Ports}}'
dc port db 5432 || echo "db không publish cổng (đúng)"

# Làm cứng (HostConfig không chứa biến môi trường)
for s in backend frontend proxy db; do
  c=$(dc ps -q "$s")
  echo "$s user=$(docker inspect -f '{{.Config.User}}' "$c") ro=$(docker inspect -f '{{.HostConfig.ReadonlyRootfs}}' "$c") \
capdrop=$(docker inspect -f '{{.HostConfig.CapDrop}}' "$c") secopt=$(docker inspect -f '{{.HostConfig.SecurityOpt}}' "$c") \
restart=$(docker inspect -f '{{.HostConfig.RestartPolicy.Name}}' "$c") log=$(docker inspect -f '{{.HostConfig.LogConfig.Type}} {{.HostConfig.LogConfig.Config}}' "$c")"
done
dc exec backend id -u                                       # 10001
dc exec proxy id -u                                         # 101
docker volume inspect ai_smart_bus_pgdata -f '{{.Name}} {{.Mountpoint}}'
docker stats --no-stream
```

- [ ] E1. `dc build` thành công; có image `ai-smart-bus-backend:<APP_VERSION>` và `ai-smart-bus-frontend:<APP_VERSION>`. Ghi thời gian build và RAM cao nhất (`free -m` ở cửa sổ khác).
- [ ] E2. `dc config --quiet` in `COMPOSE CONFIG OK`.
- [ ] E3. `docker ps`: chỉ proxy có `0.0.0.0:80` và `0.0.0.0:443` (hoặc `HTTP_PORT`/`HTTPS_PORT`). `db` không có cổng nào.
- [ ] E4. Từ **một máy khác** ngoài Internet: cổng 5432 của máy chủ không kết nối được (ví dụ `nc -zv -w 5 <IP-máy-chủ> 5432` thất bại).
- [ ] E5. Backend `ro=true`, chạy uid 10001; proxy uid 101; backend/frontend/proxy có `CapDrop [ALL]` và `no-new-privileges:true`.
- [ ] E6. Cả 4 service `restart=unless-stopped`, log `json-file` với `max-size:10m max-file:5`.
- [ ] E7. 4 service `healthy` trong `dc ps`.
- [ ] E8. **Khởi động lại một service:** `dc restart backend`. Trong khoảng 1 phút backend lại `healthy`. Ghi lại rằng trạng thái AI trong RAM bị mất (đúng thiết kế).
- [ ] E9. **Dữ liệu bền:** ghi số dòng một bảng (ví dụ `SELECT count(*) FROM vehicles`), `dc stop db && dc up -d db`, chờ `healthy`, số dòng không đổi.
- [ ] E10. (Staging) **Khởi động lại máy chủ:** `sudo reboot`; sau khi lên, `dc ps` có 4 service `healthy` mà không cần gõ lệnh nào.
- [ ] E11. Ghi `docker stats --no-stream` và `docker system df` để chủ hệ thống quyết định giới hạn tài nguyên (E11 trong bảng trên).

> **Cảnh báo.** Không chạy `dc down -v`, `docker volume rm`, `docker volume prune`, `docker system prune -a`. Các lệnh này xoá dữ liệu hoặc xoá image cũ (mất đường rollback).

**Kết quả mong đợi.** Như cột "Kiểm tĩnh đã có", nhưng xác nhận trên container thật.

**Bằng chứng cần lưu.** Kết quả `docker version`, `dc ps`, `docker ps --format …`, vòng lặp `docker inspect` ở trên, kết quả từ máy ngoài cho cổng 5432, thời gian build, `docker stats`.

**PASS/FAIL.** PASS khi E1–E10 đạt. FAIL nếu database mở cổng ra ngoài, container chạy root ngoài `db`, một service không `healthy`, hoặc dữ liệu mất sau khi khởi động lại.

Kết quả lần này: `____` — Bằng chứng: `____`

---

## F. Nginx và HTTPS

**Mục đích.** Mọi truy cập đi qua HTTPS bằng chứng chỉ thật; header bảo mật đúng; tài liệu API bị chặn; IP thật được chuyển tới backend; giới hạn kích thước tải lên; log không chứa dữ liệu nhạy cảm.

### Trạng thái đến TASK 27

| ID | Hạng mục | TASK 27 | Bằng chứng / ghi chú |
|---|---|---|---|
| F1 | `nginx -t` | `NOT TESTED` (tĩnh: PASS) | Include, upstream, đường dẫn chứng chỉ, biến template (`DOMAIN`, `HSTS_MAX_AGE`) khớp compose |
| F2 | HTTP → HTTPS (301), ACME qua HTTP | `NOT TESTED` (tĩnh: PASS) | |
| F3 | TLS 1.2/1.3, chứng chỉ, gia hạn | `NOT TESTED` (tĩnh: PASS) | `ssl_protocols TLSv1.2 TLSv1.3`. Chưa có domain, chứng chỉ. Nhà cấp chứng chỉ: `PENDING` |
| F4 | HSTS, header bảo mật, CSP | `PASS` qua máy chủ thay thế, **không phải Nginx** | Phase 3: Chrome headless, 23 trang, 32 lần tải, 0 vi phạm CSP, đủ 6 header; header đọc trực tiếp từ `security-headers.conf`. HSTS qua HTTPS thật: `NOT TESTED`. CSP còn cho `style 'unsafe-inline'` |
| F5 | Chặn Swagger, ReDoc, OpenAPI | `PASS` qua máy chủ thay thế | `/api/v1/docs`, `/api/v1/redoc`, `/api/v1/openapi.json`, `/docs` → 404. Qua Nginx: `NOT TESTED` |
| F6 | Host lạ bị từ chối | `NOT TESTED` (tĩnh: PASS) | HTTP `return 444`; HTTPS `ssl_reject_handshake on` |
| F7 | Trusted proxy, IP thật | `NOT TESTED` (tĩnh: PASS) | Xem C6 |
| F8 | Giới hạn kích thước tải lên | `NOT TESTED` (tĩnh: PASS) | Proxy `client_max_body_size 12m`; backend giới hạn tài liệu AI 5 MB |
| F9 | Access log không có query/body/header nhạy cảm | `NOT TESTED` (tĩnh: PASS) | `log_format main_noquery` dùng `$uri`, không dùng `$request`; không ghi body hay header |

### Cập nhật TASK 28 (Nginx thật trong Docker cục bộ, chứng chỉ tự ký cho tên miền thử `bus.t28.test`)

| ID | TASK 28 | Bằng chứng |
|---|---|---|
| F1 | `PASS (Docker cục bộ)` | `nginx -t` trong container proxy: `syntax is ok`; template được render với `DOMAIN`, `HSTS_MAX_AGE` |
| F2 | `PASS (Docker cục bộ)` | HTTP với Host đúng → `301 https://DOMAIN/...` (giữ đường dẫn và query, không dùng Host của client); tệp ACME trả 200 qua HTTP |
| F3 | `PASS một phần (Docker cục bộ)` | TLS 1.2 và 1.3 bắt tay được, TLS 1.1 bị từ chối, với chứng chỉ **tự ký**. Chứng chỉ thật và gia hạn: `NOT TESTED` |
| F4 | `PASS (Docker cục bộ)`, qua Nginx | CSP, `X-Frame-Options`, `nosniff`, `Referrer-Policy`, `Permissions-Policy`, COOP và HSTS `max-age=300` có trên HTML và asset; Chrome headless 0 vi phạm CSP. HSTS trên tên miền thật: `NOT TESTED` |
| F5 | `PASS (Docker cục bộ)`, qua Nginx | `/api/v1/docs`, `/api/v1/redoc`, `/api/v1/openapi.json`, `/docs` → 404 |
| F6 | `PASS (Docker cục bộ)` | HTTP Host lạ: đóng kết nối không trả lời (444). HTTPS SNI lạ: từ chối bắt tay |
| F7 | `PASS một phần (Docker cục bộ)` | `X-Forwarded-For` do client gửi bị bỏ, không xuất hiện trong log backend; backend ghi địa chỉ do Nginx đặt. Trên Docker Desktop địa chỉ đó là cổng NAT `172.19.0.1`, không phải IP thật của client. IP thật trên máy chủ Linux: `NOT TESTED` |
| F8 | `PASS (Docker cục bộ)` | Body 13 MB → 413 tại proxy |
| F9 | `PASS (Docker cục bộ)` | Access log của proxy và backend không chứa query string, token, cookie; vẫn có method, đường dẫn, mã trạng thái và (từ TASK 28) `us=`/`ua=`/`uct=`/`urt=` của upstream. TASK 28C: access log Nginx của container frontend không còn ghi query và Referer (format riêng `spa_noquery`). Error log: xem H.5 |

### Các bước (máy chủ và máy của người kiểm)

```bash
dc exec proxy nginx -t                                       # syntax is ok / test is successful
curl -sI http://bus.example.vn/vehicles                      # 301, Location: https://bus.example.vn/vehicles
curl -sI https://bus.example.vn/                              # 200 + header bảo mật + Strict-Transport-Security
curl -sI https://bus.example.vn/api/v1/docs                   # 404
curl -sI https://bus.example.vn/api/v1/redoc                  # 404
curl -sI https://bus.example.vn/api/v1/openapi.json           # 404
curl -sI https://bus.example.vn/docs                          # 404
curl -sI -H 'Host: other.example' http://<IP-máy-chủ>/        # kết nối bị đóng, không có phản hồi
openssl s_client -connect <IP-máy-chủ>:443 -servername other.example </dev/null   # handshake bị từ chối

# Phiên bản TLS
openssl s_client -connect bus.example.vn:443 -servername bus.example.vn -tls1_1 </dev/null   # phải thất bại
openssl s_client -connect bus.example.vn:443 -servername bus.example.vn -tls1_2 </dev/null   # thành công
openssl s_client -connect bus.example.vn:443 -servername bus.example.vn -tls1_3 </dev/null   # thành công
openssl x509 -enddate -noout -in /srv/bus/certs/fullchain.pem
sudo certbot renew --dry-run
systemctl list-timers | grep certbot

# Giới hạn kích thước (13 MB > 12 MB)
head -c 13000000 /dev/zero | curl -s -o /dev/null -w '%{http_code}\n' -X POST --data-binary @- \
  https://bus.example.vn/api/v1/health                        # 413

# Access log không ghi query string
curl -s -o /dev/null 'https://bus.example.vn/api/v1/health?probe=chk-querystring'
dc logs --since 2m proxy | grep -c 'chk-querystring'          # 0
```

- [ ] F1. `nginx -t` thành công.
- [ ] F2. HTTP trả `301` sang đúng `https://<DOMAIN>` (không theo `Host` của client).
- [ ] F3. Chứng chỉ do nhà cấp đã duyệt cấp, đúng tên miền, còn hạn; chuỗi đầy đủ. Quét bằng công cụ bên ngoài (ví dụ SSL Labs) nếu chủ hệ thống cho phép: chỉ TLS 1.2/1.3.
- [ ] F4. TLS 1.1 bị từ chối; TLS 1.2 và 1.3 bắt tay được.
- [ ] F5. `certbot renew --dry-run` thành công; deploy hook chép chứng chỉ và `nginx -s reload` (`HTTPS_TLS.md` mục 3); có timer gia hạn.
- [ ] F6. Header trên HTTPS có đủ: `Content-Security-Policy`, `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Permissions-Policy`, `Cross-Origin-Opener-Policy`, `Strict-Transport-Security: max-age=<HSTS_MAX_AGE>`. HTTP không có HSTS.
- [ ] F7. `HSTS_MAX_AGE` bắt đầu ở `300`. Chỉ tăng theo lịch ở `HTTPS_TLS.md` mục 4. Không bật `includeSubDomains`/`preload` khi chưa có quyết định.
- [ ] F8. DevTools Console trên các trang chính không có dòng `Refused to …` (CSP).
- [ ] F9. 4 đường dẫn tài liệu API đều `404`.
- [ ] F10. Host lạ bị đóng kết nối trên HTTP và bị từ chối bắt tay trên HTTPS.
- [ ] F11. IP thật: làm C5.
- [ ] F12. Body 13 MB → `413`. Tải tài liệu AI gần 5 MB trên giao diện → thành công; trên 5 MB → thông báo "Tệp lớn hơn 5 MB".
- [ ] F13. `grep -c` của access log trả `0`. Mở thêm `dc logs --since 5m proxy | tail` để xác nhận không có header `Authorization` hay nội dung body.

**Kết quả mong đợi.** Như các ghi chú ở từng lệnh.

**Bằng chứng cần lưu.** Kết quả `nginx -t`; header của `curl -sI` (không có cookie hay token); kết quả `openssl s_client` (chỉ dòng `Protocol` và lỗi); ngày hết hạn chứng chỉ; kết quả `certbot renew --dry-run`; mã `413`; số `0` của F13; ảnh chụp Console không lỗi CSP.

**PASS/FAIL.** PASS khi F1–F13 đạt. FAIL nếu HTTPS không dùng chứng chỉ thật, HTTP không chuyển hướng, tài liệu API truy cập được, TLS cũ được chấp nhận, hoặc log có query string/token.

Kết quả lần này: `____` — Bằng chứng: `____`

---

## G. Smoke test và E2E

**Mục đích.** Xác nhận chức năng nghiệp vụ chính sau khi triển khai, và giữ kết quả kiểm thử tự động làm mốc so sánh.

### Kết quả kiểm thử tự động (TASK 27 Phase 7 và Phase 9, máy phát triển)

Mọi lần chạy dùng database kiểm thử riêng `ai_smart_bus_test`. Bộ test xác minh `current_database()` trước khi chạy; database phát triển `ai_smart_bus` không bị đụng tới. LLM là bản giả, **không gọi Gemini thật**.

| Bộ kiểm thử | Loại | TASK 27 | Ghi chú |
|---|---|---|---|
| Backend pytest | API + unit | `PASS`: 643 passed, 0 failed, 2 skipped (Phase 9) | Phase 7: 637 passed; Phase 9 thêm 6 test access log (`test_access_log.py`, có một test chạy uvicorn thật). 2 skip có từ trước: `test_ai.py` (database có sẵn xe phù hợp) và `test_users.py` (có admin khác). Test chập chờn `test_ai_scheduling` đã sửa ở Phase 7 (chỉ sửa test): 300/300 và 100/100 lần chạy lặp PASS |
| Frontend type check | Tĩnh | `PASS` | 0 lỗi |
| Frontend production build | Build | `PASS` | `vite build` cục bộ |
| E2E TASK 20 | **Giao diện** (Chrome headless) | `PASS` 24/24 | Phase 7: 2 lần. Phase 9 (bản trong repo, `tests/e2e/`): 4 lần, đều 24/24 |
| E2E TASK 23 | **Giao diện** | `PASS` 28/28 | Phase 9: 2 lần, đều 28/28 |
| E2E TASK 24 | **Giao diện** | `PASS` 55/55 | Phase 9: 3 lần, **1 lần FAIL** (30 PASS / 8 FAIL): lần tải tệp đầu tiên không hiện trong danh sách, các bước sau hỏng theo. Hai lần sau đều 55/55. Không tái hiện được; phân loại **chập chờn**, chưa rõ nguyên nhân (nghi do tranh chấp trạng thái giao diện ngay sau bước huỷ yêu cầu AI). Chưa sửa |
| E2E TASK 25 | **Giao diện** | `PASS` 38/38 | Phase 9: 2 lần, đều 38/38. Kèm kiểm khởi động lại backend (Phase 7 và Phase 9): hội thoại 404, hành động chờ 404, 0 bản ghi |
| Security probe TASK 25 | **API** (không phải giao diện) | `PASS` 92/92 trong lần chạy sạch (Phase 7 và Phase 9) | Phải chạy trên backend **vừa khởi động** và sau khi đã **dọn dữ liệu** của lần trước. Hai lần chạy trước (85/89, 91/92) không đạt vì môi trường: còn tài liệu trong RAM từ các bộ E2E, và bản ghi sót của lần chạy trước. Không có thay đổi code giữa các lần |
| Kiểm tĩnh cấu hình triển khai | Tĩnh | `PASS` 44/44 | `scripts/check_deploy_config.py`. Không thay kiểm runtime (nhóm E, F) |

> Từ TASK 27 Phase 9, bộ E2E TASK 20/23/24/25 và security probe nằm trong `tests/e2e/` (hướng dẫn ở `tests/e2e/README.md`). Chúng chỉ chạy trên database tên `*_test`, đã kiểm bằng `current_database()`, và không gọi LLM thật. Công cụ kiểm tĩnh nằm ở `scripts/check_deploy_config.py`. Bộ E2E chỉ mới chạy trên Windows với Chrome headless. Kết quả API (pytest, probe) **không** được ghi thành bằng chứng E2E giao diện.

### Chạy lại kiểm thử tự động trước khi phát hành (máy phát triển)

```powershell
# Backend: CHỈ dùng database kiểm thử riêng có tên kết thúc bằng _test.
# conftest.py từ chối mọi database không kết thúc bằng _test, từ chối ai_smart_bus,
# và kiểm current_database() trước khi chạy.
cd backend
$url = ((Select-String -Path .env -Pattern '^DATABASE_URL=').Line -replace '^DATABASE_URL=', '') -replace '/[^/]+$', '/ai_smart_bus_test'
$env:TEST_DATABASE_URL = $url        # không in biến này ra màn hình (chứa mật khẩu)
$env:AI_PROVIDER = 'disabled'        # bảo đảm không gọi Gemini thật
.\.venv\Scripts\python.exe -m pytest -q
Remove-Item Env:TEST_DATABASE_URL

cd ..\frontend
npm run build
```

- [ ] G1. Database kiểm thử là database **riêng**, tên kết thúc `_test`, không phải database production hay `ai_smart_bus`. Ghi tên database vào bằng chứng (không ghi URL).
- [ ] G2. pytest: 0 failed. Số skip không tăng so với mốc (2). Test FAIL thì **không** phát hành; không xoá test hay hạ assertion để làm xanh.
- [ ] G3. `npm run build` thoát mã 0.
- [ ] G4. Chạy lại bộ E2E theo `tests/e2e/README.md` trên máy phát triển với database `*_test`, ghi số PASS/FAIL từng bộ. Bộ này chưa chạy được trực tiếp trên staging Linux (launcher là PowerShell); chạy trên staging cần chuyển đổi riêng.

### Smoke test sau khi triển khai (máy chủ thật, trình duyệt thật)

> Tạo dữ liệu thử (đặt chỗ, thanh toán) trên production cần chủ hệ thống cho phép trước, và cần quy định cách đánh dấu và dọn dữ liệu đó. Chưa có quyết định thì làm đầy đủ trên **staging**, còn trên production chỉ kiểm các thao tác **chỉ đọc**.

| ID | Kiểm tra | Cách làm | Mong đợi | Kết quả |
|---|---|---|---|---|
| G-S1 | Health | `curl -s https://bus.example.vn/api/v1/health` | `database: connected` | |
| G-S2 | Đăng nhập | ADMIN đăng nhập; sai mật khẩu một lần | 200 / thông báo lỗi; có `auth.login_failed` trong audit | |
| G-S3 | RBAC | CUSTOMER mở URL trang quản trị; DRIVER mở trang khách | Bị chặn hoặc chuyển hướng | |
| G-S4 | Xe, tài xế, khách | ADMIN mở danh sách | Hiện dữ liệu thật, không lỗi | |
| G-S5 | Chuyến và lịch | Mở danh sách chuyến, lịch | Hiện đúng; (staging) tạo lịch trùng tài xế hoặc xe → bị chặn với thông báo xung đột | |
| G-S6 | Đặt chỗ | (Staging hoặc được phép) CUSTOMER đặt một chỗ | Tạo đúng 1 đặt chỗ; bấm đúp không tạo 2 | |
| G-S7 | Thanh toán / hoàn tiền | (Staging hoặc được phép) STAFF ghi nhận thanh toán cho đặt chỗ thử | Trạng thái đúng. AI **không** có chức năng xác nhận thanh toán | |
| G-S8 | AI không có khoá | Mở trợ lý AI | 503 / thông báo dịch vụ AI tắt | |
| G-S9 | AI có khoá | Chỉ khi đã duyệt ngân sách (C11) | Trả lời được; gợi ý lịch chỉ là đề xuất, cần người duyệt | |
| G-S10 | Tải lại trang | `/vehicles`, `/book` | Không 404, không mất phiên | |
| G-S11 | Log | `dc logs --since 15m backend proxy` | Không có traceback, 5xx lặp lại, token | |

**Kết quả mong đợi.** Mọi dòng G-S đạt; kiểm thử tự động không có FAIL.

**Bằng chứng cần lưu.** Số PASS/FAIL/SKIP của pytest; dòng cuối của build; bảng G-S đã điền; ảnh chụp (đã che dữ liệu cá nhân). Nếu có dữ liệu thử: danh sách mã đặt chỗ thử và cách đã dọn.

**PASS/FAIL.** PASS khi G1–G3 và G-S1–G-S8, G-S10, G-S11 đạt; G4 và G-S9 có thể `PENDING`. FAIL nếu có test FAIL, không đăng nhập được, RBAC sai, hoặc chức năng nghiệp vụ chính lỗi.

Kết quả lần này: `____` — Bằng chứng: `____`

---

## H. Rollback và vận hành

**Mục đích.** Lùi được về bản trước mà không mất dữ liệu ngoài dự kiến; biết khi nào phải dừng; theo dõi được hệ thống sau triển khai.

### Trạng thái đến TASK 27

| ID | Hạng mục | TASK 27 | Ghi chú |
|---|---|---|---|
| H1 | Rollback ứng dụng (image bản trước) | `NOT TESTED` | `PRODUCTION_DEPLOYMENT.md` mục 7.2 |
| H2 | Rollback database bằng bản sao lưu đã kiểm (vào database mới) | `NOT TESTED` trong Docker | Cơ chế khôi phục vào database mới: `PASS` cục bộ (B4). Chuyển `POSTGRES_DB` trong Docker: chưa chạy |
| H3 | Giữ database cũ tới khi xác nhận | Quy trình đã viết | Mục 7.3 bước 7 |
| H4 | Kiểm log, health, đĩa, database, sao lưu | Quy trình đã viết | Mục 8. Chưa có giám sát và cảnh báo tập trung |
| H5 | Điều kiện dừng triển khai | Quy trình đã viết | Mục 5.6 và mục 0.5 của tài liệu này |

### H.1 Trước khi triển khai: chuẩn bị đường lui

- [ ] H1. Ghi `OLD_COMMIT`, `OLD_VERSION` và revision Alembic hiện tại (mục 0.2).
- [ ] H2. `docker image ls 'ai-smart-bus-*'` còn image của `OLD_VERSION` (trừ lần triển khai đầu tiên).
- [ ] H3. Bản sao lưu trước cập nhật đạt B4–B5. Nếu có migration: đã khôi phục thử (B6–B7).
- [ ] H4. Đã xác định trước, bằng văn bản, rollback sẽ là 7.2 (chỉ ứng dụng) hay 7.3 (khôi phục database rồi lùi ứng dụng).
- [ ] H5. Có người có quyền quyết định rollback trong suốt thời gian triển khai và theo dõi.

### H.2 Điều kiện dừng triển khai và rollback

Rollback ngay (theo `PRODUCTION_DEPLOYMENT.md` mục 5.6) nếu có **một** trong các điều sau:

- `alembic upgrade` báo lỗi. Không chạy lại; kiểm `alembic current`.
- Backend không `healthy`, hoặc log có `refusing to start`.
- `/api/v1/health` không còn `database: connected`.
- Không đăng nhập được, hoặc màn hình nghiệp vụ chính lỗi.
- Log liên tục có 5xx hoặc traceback mà bản cũ không có.
- Audit log không ghi được.
- Phát hiện bí mật trong log, bundle hoặc image.

### H.3 Thực hiện rollback (staging trước, production khi cần)

**Rollback ứng dụng (7.2)**, khi bản mới không có migration, hoặc migration đã được xác nhận tương thích ngược:

```bash
docker image ls 'ai-smart-bus-*'                 # OLD_VERSION còn
umask 022
git checkout "$OLD_COMMIT"
sed -i "s/^APP_VERSION=.*/APP_VERSION=$OLD_VERSION/" .env
python3 scripts/check_prod_env.py .env
dc up -d --no-build backend frontend
dc restart proxy
dc ps
```

**Rollback database (7.3)**, khi bản mới có migration không tương thích hoặc dữ liệu hỏng. Mỗi bước đều phải xác nhận:

1. Thông báo bảo trì; `dc stop backend`.
2. Sao lưu **trạng thái hiện tại** (`bus_backup`), kể cả khi đang lỗi. Không có `BACKUP OK` thì **dừng**.
3. `bus_restore` bản sao lưu trước cập nhật vào database **mới**; `bus_verify_restore` phải `KHỚP`, revision là revision của bản **cũ**.
4. Chủ hệ thống xác nhận chấp nhận mất dữ liệu ghi sau thời điểm sao lưu (mục 7.5).
5. Sửa `POSTGRES_DB=<database-mới>` trong `.env`, rồi rollback ứng dụng như trên.
6. Chạy lại smoke test (G-S).
7. **Giữ nguyên database cũ.** Chỉ xoá hoặc đổi tên bằng tay khi chủ hệ thống xác nhận, sau khi đã có bản sao lưu ở bước 2.

- [ ] H6. (Staging, bắt buộc trước lần production đầu tiên) Đã chạy thử rollback ứng dụng 7.2 ít nhất một lần, smoke test đạt sau rollback.
- [ ] H7. (Staging) Đã chạy thử 7.3 ít nhất một lần với bản sao lưu thật của staging. Ghi thời gian từng bước.
- [ ] H8. Không dùng `alembic downgrade` (xem B12).

### H.4 Vận hành sau triển khai

```bash
dc ps
curl -s https://bus.example.vn/api/v1/health
dc logs --since 1h backend | grep -ciE 'traceback|error'
df -h / /var/lib/docker /srv/bus
docker system df
ls -lt /srv/bus/backups | head
cd /srv/bus/backups && for s in *.dump.sha256; do sha256sum -c "$s"; done
```

- [ ] H9. Theo dõi log backend và proxy trong thời gian chủ hệ thống quy định sau triển khai.
- [ ] H10. Đĩa còn trống đủ cho ít nhất một bản sao lưu mới và một bộ image dự phòng.
- [ ] H11. Bản sao lưu mới nhất có đúng ngày, `sha256sum -c` OK, đã có bản ngoài máy.
- [ ] H12. Đã ghi nhật ký triển khai (`PRODUCTION_DEPLOYMENT.md` mục 8.4), không ghi bí mật.

### H.5 Quyết định vận hành còn chờ chủ hệ thống

| Hạng mục | Tình trạng | Ảnh hưởng nếu chưa quyết định |
|---|---|---|
| RPO/RTO (mức mất dữ liệu và thời gian gián đoạn chấp nhận được) | `PENDING`, chưa đo | Không đánh giá được rollback 7.3 có chấp nhận được không |
| Lịch sao lưu tự động | `PENDING` | Chỉ có sao lưu bằng tay |
| Thời gian giữ bản sao lưu | `PENDING` (đề xuất chưa duyệt: 7 ngày / 4 tuần / 12 tháng) | Đĩa đầy hoặc mất bản cũ |
| Nơi lưu bản sao lưu ngoài máy, mã hoá | `PENDING` | **NO-GO**: mất máy là mất dữ liệu |
| Secret manager / Docker secrets | `PENDING` | Bí mật vẫn là văn bản trong `.env` và biến môi trường container |
| Lock file dependency | `PENDING` | Build lại một commit cũ có thể ra image khác |
| Ghim digest image nền | `PENDING` | Như trên |
| Tên miền, DNS, nhà cấp chứng chỉ, email cảnh báo hết hạn | `PENDING` | **NO-GO**: không có HTTPS |
| Máy chủ staging | `PENDING` | **NO-GO**: Docker/HTTPS/rollback chưa có nơi kiểm |
| Giới hạn tài nguyên CPU/RAM | `PENDING` | Một container có thể dùng hết tài nguyên máy |
| Giám sát health từ bên ngoài, gom log, cảnh báo | `PENDING` | Docker không tự khởi động lại container `unhealthy` |
| Lịch tăng HSTS | `PENDING` | Giữ `300` giây |
| CSP `style 'unsafe-inline'` | Chấp nhận tạm | Rủi ro thấp; script vẫn bị khoá |
| Ngân sách và phê duyệt gọi Gemini thật | `PENDING` | AI tắt hoặc chưa được nghiệm thu với Gemini thật |
| Chạy bộ E2E trên Linux/staging; xử lý lỗi chập chờn của E2E TASK 24 | `PENDING` | Bộ E2E đã vào repo (Phase 9) nhưng chỉ chạy được trên Windows; TASK 24 có 1/3 lần FAIL chưa rõ nguyên nhân |
| Cho phép tạo dữ liệu thử trên production | `PENDING` | Smoke test G-S6, G-S7 chỉ làm trên staging |
| Error log Nginx chứa query string khi request lỗi | **Đã xử lý (TASK 28 → 28B → 28C), kiểm ở runtime cục bộ** | TASK 28 xác nhận lỗi (504 ghi query **hai lần**; 413 ghi dòng request) và sửa hai `location` có proxy. TASK 28B tái hiện thêm ở redirect HTTP và location 404 (bản trước của dòng này ghi sai rằng chỉ còn ACME). TASK 28C: mọi location của proxy (8) và Nginx frontend (5) có đúng một `error_log … crit`, mức log của server không đổi; frontend có access log riêng không ghi query/Referer; kiểm tĩnh trên cấu hình đã phân tích cú pháp. Runtime 16 tình huống: 0 lần lộ. **Còn lại:** lỗi mức `error`/`warn` theo từng request không còn được Nginx ghi, chẩn đoán dựa vào mã trạng thái, `us=`/`ua=`/`uct=`/`urt=` và log backend; mới kiểm trên Docker Desktop, chưa trên máy chủ Linux |

**Bằng chứng cần lưu.** Nhật ký triển khai; thời gian từng bước rollback trên staging; kết quả smoke test sau rollback.

**PASS/FAIL.** PASS khi H1–H5 và H9–H12 đạt; với lần production đầu tiên còn phải đạt H6, H7. FAIL nếu không có image hoặc bản sao lưu để lùi, hoặc rollback thử trên staging không thành công.

Kết quả lần này: `____` — Bằng chứng: `____`

---

## Tổng kết: Production Go/No-Go

### Trạng thái từng nhóm

| Nhóm | Trạng thái TASK 27 (máy phát triển) | Trạng thái lần nghiệm thu này | Người xác nhận |
|---|---|---|---|
| A. Repository và cấu hình | PASS một phần; A1 `PENDING` (thay đổi TASK 27 chưa commit) | | |
| B. Database và sao lưu | PASS cục bộ; Docker `NOT TESTED`; B9 `PENDING` | | |
| C. Backend | PASS; C6 `NOT TESTED`; C9 `PENDING` | | |
| D. Frontend | D1–D5, D8 PASS; D6, D7, D9 `NOT TESTED` | | |
| E. Docker và Compose | `NOT TESTED` (tĩnh: PASS); E11, E13 `PENDING` | | |
| F. Nginx và HTTPS | `NOT TESTED` (tĩnh: PASS; header/CSP PASS qua máy chủ thay thế) | | |
| G. Smoke test và E2E | Tự động: PASS; smoke test sau triển khai `NOT TESTED` | | |
| H. Rollback và vận hành | `NOT TESTED`; nhiều quyết định `PENDING` | | |

Sau TASK 28 (Docker Desktop cục bộ): E `PASS (Docker cục bộ)` trừ E10 `NOT TESTED`, E11/E13 `PENDING`; F1, F2, F4–F6, F8, F9 `PASS (Docker cục bộ)`, F3 và F7 `PASS một phần`; B7, B8, nhóm H và smoke test trên máy chủ thật **không đổi**. TASK 28C mở rộng cách ly error log cho mọi location (xem H.5); không đổi trạng thái nhóm.

### GO chỉ khi tất cả điều kiện sau đúng

- [ ] Nhóm A–H đều `PASS` trên **staging** với cùng cấu hình sẽ dùng cho production.
- [ ] Nhóm A, B (B1–B5, B10, B11), C, E, F và G-S đều `PASS` trên **production**.
- [ ] Đã chạy thử sao lưu, khôi phục vào database mới và rollback ứng dụng bằng Docker ít nhất một lần (H6, H7).
- [ ] Chứng chỉ thật hợp lệ; `certbot renew --dry-run` thành công.
- [ ] Bản sao lưu đã được chép ra ngoài máy chủ.
- [ ] Các mục `PENDING` đánh dấu **NO-GO** ở H.5 đã có quyết định.
- [ ] Các mục còn `NOT TESTED` (ví dụ Safari, iOS, Gemini thật) đã được chủ hệ thống chấp nhận bằng văn bản, kèm lý do.

### NO-GO nếu có bất kỳ điều nào sau

- Có test tự động FAIL, hoặc một bước trong A–H là `FAIL`.
- `check_prod_env.py` báo lỗi, hoặc `.env` không phải quyền `600`.
- Chưa có bản sao lưu đã kiểm trước một lần cập nhật có migration.
- Backend không `healthy`, health không `connected`, hoặc audit không ghi.
- HTTPS chưa chạy bằng chứng chỉ thật.
- Database mở cổng ra Internet.
- Image bản trước không còn (trừ lần triển khai đầu tiên).
- Chưa có nơi lưu bản sao lưu ngoài máy, hoặc chưa có người được quyền rollback.
- Phát hiện bí mật thật trong Git, image, bundle hoặc log.

### Đánh giá tại thời điểm viết (TASK 27, 2026-12-23)

**NO-GO cho production.** Lý do: Docker, Compose, Nginx, HTTPS, sao lưu/khôi phục trong Docker và rollback chưa từng chạy; chưa có máy chủ staging, tên miền và chứng chỉ; thay đổi của TASK 27 chưa được commit; các quyết định vận hành ở H.5 còn chờ.

Mã nguồn, database cục bộ và các bộ kiểm thử tự động đã đạt, nên hệ thống **đủ điều kiện bắt đầu nghiệm thu trên staging** theo tài liệu này.

### Đánh giá sau TASK 28 (2026-12-24)

**Vẫn NO-GO cho production.** Docker build và runtime đã chạy được trên máy phát triển (Docker Desktop, WSL 2) với database cô lập, Nginx thật và chứng chỉ tự ký. Lý do NO-GO còn lại: chưa có máy chủ Linux staging, tên miền, chứng chỉ thật và gia hạn; sao lưu/khôi phục trong Docker và rollback chưa chạy; IP thật qua proxy chưa kiểm; các quyết định ở H.5 còn chờ.

### Quyết định của lần nghiệm thu này

```text
Kết luận           : [ ] GO   [ ] GO CÓ ĐIỀU KIỆN   [ ] NO-GO
Điều kiện kèm theo :
Rủi ro được chấp nhận (ghi rõ mục và lý do):
Người quyết định   :
Ngày giờ (UTC)     :
```
