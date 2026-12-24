# TASK 28B: Review trước khi commit các thay đổi TASK 28

> **Trạng thái sau review:** chủ dự án chọn phương án (c) cho R1 và yêu cầu siết R2, R3. Đã xử lý trong TASK 28C (`TASK_28C_FIX_REPORT.md`). Nội dung dưới đây giữ nguyên như lúc review.

Báo cáo cho chủ dự án, để quyết định có commit thay đổi của TASK 28 hay không. Review không sửa tệp nào của TASK 28, không stage, commit hay push. Tệp duy nhất được tạo là báo cáo này.

| | |
|---|---|
| Ngày | 2026-12-24 |
| Đề xuất | **REQUEST CHANGES (nhỏ)**. Thay đổi cấu hình đúng và an toàn. Cần sửa câu chữ ở báo cáo và checklist vì đang **ghi thiếu một đường lộ query còn lại** (mục 4, R1), và chủ dự án cần quyết định có xử lý đường lộ này không |

---

## 1. Trạng thái Git

| Mục | Giá trị |
|---|---|
| Nhánh | `feature/frontend-integration` |
| HEAD | `2a985aa3812493bd63ceb8032f62dfc0df6f45fd`, đúng baseline `2a985aa` |
| So với `origin/feature/frontend-integration` | 0 trước / 0 sau |
| Đã stage | Không có |

## 2. Danh sách tệp

**Modified (9), đều thuộc TASK 28:**

| Tệp | Loại thay đổi |
|---|---|
| `deploy/nginx/templates/default.conf.template` | Cấu hình: `error_log /dev/stderr crit;` ở `location /api/` và `location /`; chú thích |
| `deploy/nginx/nginx.conf` | Cấu hình: format access log thêm 4 trường upstream; chú thích |
| `scripts/check_deploy_config.py` | Thêm 2 kiểm tra tĩnh |
| `docker-compose.prod.yml` | Chỉ chú thích |
| `backend/Dockerfile` | Chỉ chú thích |
| `frontend/Dockerfile` | Chỉ chú thích |
| `deploy/nginx/snippets/tls.conf` | Chỉ chú thích |
| `docs/deployment/PRODUCTION_VALIDATION_CHECKLIST.md` | Tài liệu: phần "Cập nhật TASK 28" |
| `docs/deployment/PRODUCTION_CONFIGURATION.md` | Tài liệu: dòng "Log proxy" |

**Untracked:**

| Tệp | Thuộc |
|---|---|
| `docs/deployment/TASK_28_DOCKER_RUNTIME_REPORT.md` | TASK 28 |
| `docs/deployment/TASK_28B_PRE_COMMIT_REVIEW.md` | TASK 28B (báo cáo này) |
| `.agent/` (59 tệp), `.agents/` (179 tệp), `docs/audit/` (20 ảnh) | **Không thuộc TASK 28**; của phiên khác; giữ nguyên, không stage |

**Bị ignore, không phải ứng viên commit:** `backend/.env`, `tests/e2e/out/`, `logs/`, `frontend/dist/`, `.claude/` (đã xác minh bằng `git check-ignore`).

**Không thuộc TASK 28 nhưng đang bị sửa:** không có.

## 3. Review từng nhóm

### 3.1 Nginx

| Tiêu chí | Kết quả | Bằng chứng |
|---|---|---|
| Error log không lộ query ở location có proxy | **Đạt** | TASK 28: backend dừng (502), frontend dừng (502), 413 vào `/api/` → 0 lần lộ. Review chạy lại 413 vào `/api/` có query: 0 lần lộ |
| Error log không lộ query ở **mọi** location | **Chưa đạt, xem R1** | Review tái hiện: POST > 12 MB có query tới HTTP `location /` (redirect) và tới location 404 của tài liệu API → error log ghi `request: "POST /api/v1/customers?search=…"` |
| Access log vẫn đủ để chẩn đoán upstream | **Đạt** | `us=502 ua=172.30.0.4:8000 uct=- urt=3.080` cho biết upstream nào, có kết nối được không, mất bao lâu. 413 ghi `us=- ua=-` (không tới upstream). Không có biến mang query |
| Không vô tình mất log cần thiết | **Đạt, có đánh đổi** | Ở hai location có proxy mất các thông báo mức `error`/`warn` (lý do upstream từ chối hay quá giờ, `upstream sent too big header`, cảnh báo buffer ra tệp tạm). Mã 502/504, `uct`/`urt` và log backend thay thế phần lớn. Các server và location khác giữ `warn` |
| Không đổi routing hay proxy | **Đạt** | `error_log` không ảnh hưởng chọn location hay proxy. Diff không đụng `proxy_pass`, header, timeout, `location`. Smoke test TASK 28 sau khi sửa: 35/35 (×3), UI 7/7 |
| `nginx -t` | Đạt | Chạy trong container với tệp cuối cùng |

### 3.2 Hai kiểm tra mới trong `check_deploy_config.py`

Review chạy ma trận đối chứng trên bản sao tạm của repo (`git archive HEAD` cộng tệp đang sửa; repo không đổi).
- Kiểm tra 1: mọi location có proxy phải có `error_log … crit`.
- Kiểm tra 2: format access log không có biến mang query và phải có `$upstream_status`.

| Ca | Thay đổi trên bản sao | KT 1 | KT 2 | Đánh giá |
|---|---|---|---|---|
| c0 | Không đổi | PASS | PASS | Đối chứng dương đúng |
| c1 | Bỏ `crit` ở `location /` | **FAIL** | PASS | Bắt đúng |
| c2 | Bỏ 4 trường upstream | PASS | **FAIL** | Bắt đúng |
| c3 | Thêm `$args` | PASS | **FAIL** | Bắt đúng |
| c9 | Thêm location có proxy mới, thiếu `crit` | **FAIL** | PASS | Bắt đúng |
| c10 | Dùng `$request` (cả dòng request) | PASS | **FAIL** | Bắt đúng |
| c7 | `crit` → `alert` (vẫn an toàn) | FAIL | PASS | Dương tính giả, chấp nhận được: kiểm tra chặt hơn cần |
| c6 | Dòng `crit` bị biến thành chú thích `# error_log … crit;` | PASS | PASS | **Âm tính giả**: regex không loại chú thích |
| c8 | Thêm `error_log … warn;` cạnh dòng `crit` | PASS | PASS | **Âm tính giả**: Nginx ghi ra cả hai đích, query lại lộ |
| c4 | Thêm `$request_body` vào access log | PASS | PASS | Ngoài phạm vi tên kiểm tra (body, không phải query), nhưng trái với chú thích "không ghi body" |
| c5 | Thêm `$http_referer` vào access log | PASS | PASS | **Âm tính giả có ý nghĩa**: Referer cùng origin mang cả URL trang trước, kèm query (`Referrer-Policy: strict-origin-when-cross-origin`) |

Kết luận:
- Hai kiểm tra bắt đúng các lỗi chính, kể cả lỗi TASK 28 sửa.
- Đối chứng âm của TASK 28 thật sự bắt được lỗi. Ở review, ca c2 lần đầu không có giá trị (lệnh sửa không khớp dòng); đã chạy lại với thay đổi được xác minh và FAIL đúng.
- Có 3 âm tính giả (c5, c6, c8) và 1 khoảng trống phạm vi (c4). Không chặn commit; đề xuất cải thiện ở mục 5.

### 3.3 Chú thích `NOT TESTED` đã cập nhật

| Tệp | Nội dung mới | Đánh giá |
|---|---|---|
| `docker-compose.prod.yml` | Đã build và chạy cục bộ trên Docker Desktop với database cô lập; NOT TESTED trên Linux, tên miền/chứng chỉ thật, rollback | Đúng. Thiếu hai ý nhỏ: chạy kèm override cục bộ (cổng, volume), và sao lưu/khôi phục trong Docker chưa chạy. Không vượt bằng chứng |
| `backend/Dockerfile`, `frontend/Dockerfile` | Đã build và chạy cục bộ trên Docker Desktop; chưa trên Linux | Đúng |
| `deploy/nginx/nginx.conf` | Chạy cục bộ trong Docker; chưa trên máy chủ | Đúng |
| `deploy/nginx/templates/default.conf.template` | Chạy cục bộ với chứng chỉ tự ký; NOT TESTED với tên miền và chứng chỉ thật | Đúng |
| `deploy/nginx/snippets/tls.conf` | TLS 1.2/1.3 được nhận, TLS 1.1 bị từ chối, cục bộ, chứng chỉ tự ký | Đúng. Review xác minh thêm: `openssl s_client -tls1_1` (client cho phép TLS 1.1) nhận **alert 70 "protocol version" từ server**. Bằng chứng TASK 28 dùng client Python nên chưa loại được khả năng client tự từ chối; giờ đã loại được |

### 3.4 Báo cáo TASK 28 và checklist

- **Ghi thiếu:**
  - **Báo cáo, mục A và mục H lỗi 1; checklist H.5.** Hai nơi ghi "Đã sửa", và phần "còn lại" chỉ nhắc location ACME. Thực tế còn HTTP `location /` và các location 404 của tài liệu API (R1).
  - **Báo cáo, mục I.** Ghi "đối chứng âm: 2 FAIL đúng chỗ" mà không nhắc âm tính giả (R3).
- **Không phát hiện mục nào chưa kiểm thử mà bị ghi là đã kiểm.** Đã đối chiếu từng dòng `PASS (Docker cục bộ)` ở B1, C2, C3, D2, E1–E9, E12, F1–F9 với bằng chứng:
  - E10 giữ `NOT TESTED`; E11, E13 `PENDING`;
  - B7, B8, D6, D7 và nhóm H vẫn chưa kiểm;
  - F3, F7 ghi `PASS một phần`, đúng.
- **Tài nguyên Docker.** Báo cáo ghi "Không còn container hay network nào của TASK 28". Review đã bật stack để kiểm, rồi tắt lại; trạng thái cuối khớp báo cáo (0 container, 0 network, volume `ai_smart_bus_t28_pgdata` giữ lại).
- **Kiểm tài liệu checklist** (công cụ từ TASK 27): 39/41. Hai FAIL không phải lỗi tài liệu:
  - *"Không có IP public"*: thêm `172.19.0.1`, một địa chỉ **riêng tư** (cổng NAT của Docker Desktop). Danh sách cho phép của công cụ quá hẹp.
  - *`bash -n`*: từ khi cài WSL, Python chọn `C:\Windows\System32\bash.exe` (trình khởi chạy WSL, chưa có distro). Chạy lại bằng Git Bash: 8/8 khối, 0 lỗi.

### 3.5 Bí mật và tệp nhạy cảm

| Kiểm tra | Kết quả |
|---|---|
| So khớp chính xác 8 giá trị (2 bí mật giả TASK 28; mật khẩu, email, số điện thoại của tài khoản giả; 3 giá trị trong `backend/.env`) trên toàn bộ diff và báo cáo TASK 28 | 0 lần xuất hiện |
| Mẫu: UUID, email, khoá API, khối PEM, JWT, đường dẫn thư mục người dùng | 0 |
| Tệp nhạy cảm | `backend/.env`, `tests/e2e/out/`, `logs/`, `frontend/dist/` đều bị ignore. File env giả, chứng chỉ tự ký, log bằng chứng nằm ngoài repo |
| `ai_smart_bus` sau review (đọc qua database `postgres`) | `sessions` = 10, `tup_inserted/updated/deleted` = 0/0/0 |

Kết luận dựa trên so khớp và regex; không thay được công cụ quét bí mật chuyên dụng.

## 4. Lỗi phát hiện

| # | Lỗi | Mức | Chi tiết |
|---|---|---|---|
| R1 | Còn đường lộ query vào error log Nginx mà báo cáo và checklist chưa ghi | **Medium** (độ chính xác tài liệu); rủi ro thực tế **Low** | Tái hiện: POST > 12 MB có query tới (a) HTTP `location /` (redirect) và (b) location 404 của tài liệu API (`/api/v1/docs`, …) → `[error] client intended to send too large body … request: "POST /api/v1/…?search=…"`. Chỉ xảy ra khi client cố ý gửi body > 12 MB tới các đường dẫn không phải API; trình duyệt dùng ứng dụng bình thường không đi qua đường này. Nhưng báo cáo đang khẳng định đã sửa và chỉ còn ACME |
| R2 | Kiểm tra 1 không loại chú thích và không phát hiện thêm `error_log` mức khác | Low | Ca c6, c8 |
| R3 | Kiểm tra 2 không chặn `$http_referer` (mang cả URL kèm query) và `$request_body` | Low | Ca c4, c5. Format hiện tại không dùng hai biến này |
| R4 | Công cụ kiểm tài liệu checklist (ngoài repo) báo 2 FAIL do môi trường và do danh sách cho phép | Info | Không phải lỗi của thay đổi |
| R5 | Chú thích compose không nhắc override cục bộ và sao lưu trong Docker | Info | Không vượt bằng chứng |

Không có lỗi Critical hay High. Không có lỗi trong thay đổi cấu hình.

## 5. Các điểm cần sửa trước khi commit

1. **Bắt buộc (R1, tài liệu).** Sửa câu chữ ở ba nơi cho đúng phạm vi: "đã sửa cho các location có proxy; vẫn còn ở location không có proxy khi body > 12 MB".
   - `TASK_28_DOCKER_RUNTIME_REPORT.md`, mục A;
   - cùng báo cáo, mục H lỗi 1;
   - `PRODUCTION_VALIDATION_CHECKLIST.md`, dòng H.5.
2. **Chủ dự án quyết định (R1, cấu hình).** Chọn một trong:
   - (a) Chấp nhận rủi ro thấp, chỉ sửa tài liệu.
   - (b) Đặt `error_log /dev/stderr crit;` ở mức `server` cho server HTTP của tên miền và server HTTPS chính. Hết đường lộ, nhưng mất toàn bộ thông báo `warn`/`error` của hai server này.
   - (c) Thêm `error_log … crit;` vào từng location còn lại (redirect, tài liệu API, `= /docs`, ACME). Giữ được error log ở mức server.

   Phương án nào cũng phải kiểm lại ở runtime như TASK 28.
3. **Nên làm (R2, R3).** Kiểm tra 1 bỏ qua dòng chú thích và FAIL khi có `error_log` mức khác `crit` trong location có proxy. Kiểm tra 2 chặn thêm `$http_referer`, `$request_body`, `$http_authorization`, `$http_cookie`. Có thể để sang task sau.
4. **Tuỳ chọn (R4).** Không thuộc repo.

## 6. Các điểm đã đạt

- Diff gọn; chỉ chạm Nginx, một script kiểm tra, tài liệu và các dòng chú thích. Không đụng mã backend/frontend, `.env.example`, tests hay `.agent/`, `.agents/`, `docs/audit/`.
- Bản sửa error log đúng cho cả hai location có proxy, đã kiểm ở runtime; access log vẫn đủ để chẩn đoán; routing không đổi.
- Hai kiểm tra mới bắt đúng các lỗi chính (6/6 ca chính); đối chứng âm có thật.
- Chú thích `NOT TESTED` mới không vượt bằng chứng. Riêng TLS 1.1, review đã xác minh lại ở phía server.
- Checklist và báo cáo không ghi mục chưa kiểm thành đã kiểm, ngoài phần ghi thiếu của R1.
- Không có bí mật hay PII trong các tệp sẽ commit.
- HEAD, remote và database phát triển không đổi.

## 7. Đề xuất

**REQUEST CHANGES (nhỏ):** sửa câu chữ R1 ở báo cáo và checklist, và chủ dự án chọn phương án cấu hình cho R1 ((a), (b) hoặc (c)). Sau đó có thể commit theo đường dẫn cụ thể. Ví dụ, chia hai commit:
- Commit 1, cấu hình Nginx và kiểm tra tĩnh: `deploy/nginx/nginx.conf`, `deploy/nginx/templates/default.conf.template`, `scripts/check_deploy_config.py`.
- Commit 2, tài liệu và chú thích: `docs/deployment/TASK_28_DOCKER_RUNTIME_REPORT.md`, `docs/deployment/TASK_28B_PRE_COMMIT_REVIEW.md`, `docs/deployment/PRODUCTION_VALIDATION_CHECKLIST.md`, `docs/deployment/PRODUCTION_CONFIGURATION.md`, `docker-compose.prod.yml`, `backend/Dockerfile`, `frontend/Dockerfile`, `deploy/nginx/snippets/tls.conf`.

Không stage `.agent/`, `.agents/`, `docs/audit/`.

## Phụ lục: diff đầy đủ các tệp TASK 28 (so với `2a985aa`)

````diff
diff --git a/backend/Dockerfile b/backend/Dockerfile
index 5a77629..943109b 100644
--- a/backend/Dockerfile
+++ b/backend/Dockerfile
@@ -1,5 +1,5 @@
 # AI Smart Bus backend - production image (TASK 27).
-# NOT TESTED: written without a Docker engine on the development machine.
+# TASK 28: built and run locally on Docker Desktop (docs/deployment/TASK_28_DOCKER_RUNTIME_REPORT.md); not yet on a Linux server.
 #
 # - Python 3.11 (the version the project runs and tests on).
 # - Dependencies from requirements.txt only, installed in a builder stage.
diff --git a/deploy/nginx/nginx.conf b/deploy/nginx/nginx.conf
index a9e5ff3..842f542 100644
--- a/deploy/nginx/nginx.conf
+++ b/deploy/nginx/nginx.conf
@@ -1,4 +1,4 @@
-# Reverse proxy - main configuration (TASK 27). NOT TESTED: no Docker/Nginx on the dev machine.
+# Reverse proxy - main configuration (TASK 27). Run locally in Docker in TASK 28; not yet on a server.
 # Runs in nginxinc/nginx-unprivileged (non-root): pid and temp files live in /tmp.
 worker_processes auto;
 pid /tmp/nginx.pid;
@@ -24,8 +24,13 @@ http {
     # Access log without query strings, request bodies or headers: login bodies,
     # Authorization headers and AI prompts are never written. $request_uri is not
     # used because it carries the query string.
+    # The upstream fields (status, address, connect/response time; "-" when the
+    # request never reached an upstream) explain proxy failures (502/504) without
+    # the error log, which the proxied locations keep at "crit" because its
+    # messages quote the full request line, query string included (TASK 28).
     log_format main_noquery '$remote_addr [$time_iso8601] "$request_method $uri $server_protocol" '
-                            '$status $body_bytes_sent $request_time "$http_user_agent"';
+                            '$status $body_bytes_sent $request_time "$http_user_agent" '
+                            'us=$upstream_status ua=$upstream_addr uct=$upstream_connect_time urt=$upstream_response_time';
     access_log /dev/stdout main_noquery;
 
     sendfile on;
diff --git a/deploy/nginx/snippets/tls.conf b/deploy/nginx/snippets/tls.conf
index 78a5a7c..1da338e 100644
--- a/deploy/nginx/snippets/tls.conf
+++ b/deploy/nginx/snippets/tls.conf
@@ -1,6 +1,6 @@
 # TLS settings (TASK 27), modelled on the Mozilla "intermediate" profile:
 # TLS 1.2 and 1.3 only, forward-secret AEAD ciphers for TLS 1.2.
-# NOT TESTED: no certificate or Nginx on the development machine. After deployment,
+# TASK 28: TLS 1.2/1.3 accepted and TLS 1.1 refused locally (self-signed certificate). After deployment,
 # check with an external TLS scanner (docs/deployment/HTTPS_TLS.md).
 ssl_protocols TLSv1.2 TLSv1.3;
 ssl_ciphers ECDHE-ECDSA-AES128-GCM-SHA256:ECDHE-RSA-AES128-GCM-SHA256:ECDHE-ECDSA-AES256-GCM-SHA384:ECDHE-RSA-AES256-GCM-SHA384:ECDHE-ECDSA-CHACHA20-POLY1305:ECDHE-RSA-CHACHA20-POLY1305;
diff --git a/deploy/nginx/templates/default.conf.template b/deploy/nginx/templates/default.conf.template
index 419f169..ce44e8f 100644
--- a/deploy/nginx/templates/default.conf.template
+++ b/deploy/nginx/templates/default.conf.template
@@ -1,5 +1,5 @@
-# Reverse proxy - site configuration (TASK 27). NOT TESTED: no Docker/Nginx, domain or
-# certificate on the development machine.
+# Reverse proxy - site configuration (TASK 27). Run locally in Docker in TASK 28 with a
+# self-signed certificate for a test name; NOT TESTED with a real domain or certificate.
 #
 # The nginx image renders this template at start-up into /etc/nginx/conf.d/default.conf,
 # replacing only environment variables that are set (${DOMAIN}, ${HSTS_MAX_AGE});
@@ -74,6 +74,13 @@ server {
     }
 
     location /api/ {
+        # Nginx error messages for a request (upstream refused or timed out, body
+        # too large, ...) quote the request line WITH its query string, and the
+        # API takes personal data in queries (?search= phone/e-mail). Here only
+        # "crit" is logged; the access log records the outcome instead (status,
+        # us=/ua=/uct=/urt= upstream fields), with no query. TASK 28 checked both
+        # at run time.
+        error_log /dev/stderr crit;
         proxy_pass http://backend:8000;
         proxy_http_version 1.1;
         proxy_set_header Connection "";
@@ -93,6 +100,8 @@ server {
     }
 
     location / {
+        # Same reason as /api/: client-side routes may carry queries.
+        error_log /dev/stderr crit;
         proxy_pass http://frontend:8080;
         proxy_http_version 1.1;
         proxy_set_header Connection "";
diff --git a/docker-compose.prod.yml b/docker-compose.prod.yml
index 0e09ee8..e32ea88 100644
--- a/docker-compose.prod.yml
+++ b/docker-compose.prod.yml
@@ -1,5 +1,6 @@
 # AI Smart Bus - production stack (TASK 27).
-# NOT TESTED: written without a Docker engine; build, start-up and runtime are unverified.
+# TASK 28: built and run locally on Docker Desktop (WSL 2) with an isolated database
+# (docs/deployment/TASK_28_DOCKER_RUNTIME_REPORT.md). NOT TESTED on a Linux server, with a real domain/certificate, or for rollback.
 #
 #   docker volume create ai_smart_bus_pgdata          # once, see below
 #   docker compose -f docker-compose.prod.yml --env-file .env build
diff --git a/docs/deployment/PRODUCTION_CONFIGURATION.md b/docs/deployment/PRODUCTION_CONFIGURATION.md
index dc46917..a395895 100644
--- a/docs/deployment/PRODUCTION_CONFIGURATION.md
+++ b/docs/deployment/PRODUCTION_CONFIGURATION.md
@@ -86,7 +86,7 @@ Ngoài ra, các giá trị bí mật không xuất hiện trong `repr(settings)`
 | Docker image | `.dockerignore` loại `.env*`, `.venv`, `tests`, dump, log. Image không chứa bí mật nào; bí mật được truyền vào lúc chạy qua biến môi trường |
 | Bundle frontend | Chỉ có các `VITE_*` công khai. **Lưu ý:** mã đọc nguyên đối tượng `import.meta.env`, nên Vite đưa **mọi** biến `VITE_*` có trên máy build vào bundle. Build bằng Docker chỉ có 3 biến đã khai báo. Nếu build ở nơi khác, đảm bảo shell không có biến `VITE_*` nào khác |
 | Log backend | Không in giá trị cấu hình bị từ chối. Lỗi database chỉ ghi tên loại lỗi. Access log của Uvicorn **không ghi query string** (bộ lọc `app/core/access_log.py`, TASK 27 Phase 9), vì `?search=` có thể chứa số điện thoại hoặc email. Vẫn ghi IP client, method, đường dẫn, mã trạng thái. Uvicorn không ghi header hay body. Kiểm bằng `backend/tests/test_access_log.py` (chạy uvicorn thật) |
-| Log proxy | Access log không ghi query string, body hay header. **Giới hạn:** error log của Nginx (mức `warn`) có thể chứa dòng request **kèm query string** khi request lỗi ở proxy, ví dụ 502/504 do backend không trả lời. Giữ mức `warn` để không mất thông tin sự cố; xử lý error log như dữ liệu có thể chứa thông tin cá nhân |
+| Log proxy | Access log không ghi query string, body hay header; có thêm kết quả upstream (`us=` mã trạng thái, `ua=` địa chỉ, `uct=`/`urt=` thời gian kết nối/trả lời) để chẩn đoán 502/504. Error log của Nginx trích **cả dòng request kèm query string** (TASK 28 xác nhận ở runtime), nên hai `location` có proxy chỉ ghi error log mức `crit`; phần còn lại giữ mức `warn`. Kiểm bằng `scripts/check_deploy_config.py` và runtime TASK 28 (`TASK_28_DOCKER_RUNTIME_REPORT.md`). Vẫn xử lý log như dữ liệu có thể chứa thông tin cá nhân |
 | `docker inspect`, `docker compose config` | **Có hiện bí mật** cho người có quyền dùng Docker trên máy chủ. Coi quyền Docker ngang quyền root; không dán kết quả của hai lệnh này ra ngoài |
 
 ## 6. Thay đổi và luân chuyển bí mật
diff --git a/docs/deployment/PRODUCTION_VALIDATION_CHECKLIST.md b/docs/deployment/PRODUCTION_VALIDATION_CHECKLIST.md
index 73acdcb..62cc566 100644
--- a/docs/deployment/PRODUCTION_VALIDATION_CHECKLIST.md
+++ b/docs/deployment/PRODUCTION_VALIDATION_CHECKLIST.md
@@ -11,6 +11,8 @@ Tài liệu cho người nghiệm thu và người vận hành AI Smart Bus. Dù
 
 > **Tóm tắt trạng thái lúc viết (TASK 27, 2026-12-23):** mã nguồn, database cục bộ, frontend và các bộ E2E đã được kiểm thật trên máy phát triển Windows. **Docker, Compose, Nginx, HTTPS, chứng chỉ, sao lưu/khôi phục trong Docker và rollback chưa từng chạy**, vì máy kiểm thử không có Docker. Kết luận hiện tại ở cuối tài liệu: **NO-GO cho production**. Hệ thống đủ điều kiện để bắt đầu nghiệm thu trên một máy chủ thử (staging).
 
+> **Cập nhật TASK 28 (2026-12-24):** Docker build và runtime đã chạy thật trên Docker Desktop (WSL 2) của máy phát triển, với database PostgreSQL cô lập trong container, chứng chỉ tự ký và cổng chỉ mở trên `127.0.0.1`. Các mục có bằng chứng mới được ghi ở phần "Cập nhật TASK 28" của nhóm B–F và H.5, nhãn `PASS (Docker cục bộ)`. HTTPS bằng chứng chỉ thật, máy chủ Linux, sao lưu/khôi phục trong Docker và rollback **vẫn chưa chạy**. Kết luận vẫn là **NO-GO cho production**. Báo cáo: `TASK_28_DOCKER_RUNTIME_REPORT.md`.
+
 ---
 
 ## 0. Cách dùng tài liệu
@@ -23,6 +25,7 @@ Tài liệu cho người nghiệm thu và người vận hành AI Smart Bus. Dù
 | `FAIL` | Đã chạy và kết quả không đạt |
 | `NOT TESTED` | Chưa chạy. Nếu cấu hình đã được kiểm tĩnh (đọc tệp, so khớp tự động), ghi kèm `(tĩnh: PASS)`. Kiểm tĩnh **không** thay được kiểm runtime |
 | `PENDING` | Chưa làm được vì còn thiếu điều kiện (máy chủ, domain, chứng chỉ) hoặc quyết định của chủ hệ thống |
+| `PASS (Docker cục bộ)` | TASK 28: đã chạy trên Docker Desktop (WSL 2) của máy phát triển Windows, database cô lập, chứng chỉ tự ký, cổng chỉ trên `127.0.0.1`. **Chưa phải** máy chủ Linux, tên miền hay chứng chỉ thật |
 
 Mỗi nhóm A–H có hai lớp trạng thái:
 
@@ -155,6 +158,8 @@ Kết quả lần này: `____` (PASS / FAIL / NOT TESTED / PENDING) — Bằng c
 | B8 | Rollback khi migration lỗi | `NOT TESTED` | Quy trình viết ở `PRODUCTION_DEPLOYMENT.md` mục 5.6 và 7, chưa chạy |
 | B9 | Lịch sao lưu, thời gian giữ, nơi lưu ngoài máy, RPO/RTO | `PENDING` | Chờ chủ hệ thống quyết định |
 
+**Cập nhật TASK 28.** B1: image `postgres:18-bookworm` (PostgreSQL 18.7) chạy trong Docker cục bộ, database cô lập `ai_smart_bus_docker_test` trên volume riêng; `alembic upgrade head` chạy bằng `run --rm backend` lên `c5e7a9d1f3b4` (16 bảng): `PASS (Docker cục bộ)`. B7 (sao lưu/khôi phục trong Docker) và B8: **vẫn `NOT TESTED`**, TASK 28 không chạy.
+
 ### Các bước (máy chủ, database trong Docker)
 
 ```bash
@@ -207,6 +212,8 @@ Kết quả lần này: `____` — Bằng chứng: `____`
 | C8 | AI guard, NEW-01, giới hạn dữ liệu gửi LLM | `PASS` | pytest AI 260 test, gồm 15 test NEW-01. Security probe 92/92: trong 302 prompt (6 prompt gợi ý xe), không có UUID nào ngoài `<user_input>`. Mã ứng viên `XE-xx`/`TX-xx` chỉ có giá trị trong từng lần gọi. LLM giả, **không gọi Gemini thật** |
 | C9 | Gemini thật | `PENDING` | Chưa có phê duyệt ngân sách. Không thuộc checklist mặc định |
 
+**Cập nhật TASK 28.** C3: healthcheck của container backend trả 0 khi database chạy và 1 khi database dừng (health báo `error: OperationalError`): `PASS (Docker cục bộ)`. C2 ở runtime: database không lên sau 10 lần thử thì backend ghi `StartupError … refusing to start without the audit trail` và thoát: `PASS (Docker cục bộ)`. C6: `PASS một phần (Docker cục bộ)`, xem F7.
+
 ### Các bước (máy chủ)
 
 ```bash
@@ -265,6 +272,8 @@ Kết quả lần này: `____` — Bằng chứng: `____`
 | D8 | Responsive | `PASS` (headless Chrome) | E2E TASK 25: 1920/1440/1366/390 px không tràn ngang, bảng có khung cuộn riêng. TASK 16 có ảnh trước/sau trong `docs/audit/` |
 | D9 | Trình duyệt thật: Chrome/Edge, Safari, Android, iOS; micro; TTS | `NOT TESTED` | Chỉ mới chạy Chrome headless trên Windows |
 
+**Cập nhật TASK 28.** D2: build trong Docker (`npm ci` + `npm run build`) thành công, image không có Node, không có source map, không có tên biến chỉ ở server: `PASS (Docker cục bộ)`. Chrome headless qua Nginx: trang đăng nhập hiển thị, đăng nhập bằng tài khoản giả gọi `POST /api/v1/auth/login` → 200, 0 vi phạm CSP. D6, D7: **vẫn `NOT TESTED`** (khách hàng về trang công khai `/` sau đăng nhập, nên lần tải lại trong TASK 28 không chứng minh khôi phục phiên).
+
 ### Các bước
 
 ```powershell
@@ -331,6 +340,26 @@ Toàn bộ nhóm E là **`NOT TESTED`** ở runtime: máy kiểm thử không c
 | E12 | Không tự chạy migration khi khởi động | `NOT TESTED` (tĩnh: PASS) | Không service nào gọi `alembic` khi khởi động |
 | E13 | Image nền ghim digest, lock file dependency | `PENDING` | Chưa làm (theo chỉ đạo). Build lại cùng commit có thể ra image khác |
 
+### Cập nhật TASK 28 (Docker Desktop cục bộ, 2026-12-24)
+
+Docker Desktop 4.103.0, Engine 29.10.2 (linux/amd64), Compose v5.8.1, WSL 2. Compose project riêng `ai-smart-bus-t28`, file env giả, override cục bộ ngoài repo (volume `ai_smart_bus_t28_pgdata`, cổng `127.0.0.1:18080/18443`). Chi tiết: `TASK_28_DOCKER_RUNTIME_REPORT.md`.
+
+| ID | TASK 28 | Bằng chứng |
+|---|---|---|
+| E1 | `PASS (Docker cục bộ)` | Backend 53 s, 389 MB; frontend 30 s, 92,3 MB; cả hai `linux/amd64`. Trong image không có `.env`, `tests`, khoá, dump; log build không chứa bí mật |
+| E2 | `PASS (Docker cục bộ)` | `docker compose config` hợp lệ với file env giả và override |
+| E3 | `PASS (Docker cục bộ)` | `docker port` của db rỗng; db chỉ ở `backplane` (`internal: true`), không ra được Internet. Kiểm từ máy ngoài Internet: `NOT TESTED` |
+| E4 | `PASS (Docker cục bộ)` | Chỉ proxy publish cổng. TASK 28 dùng override `127.0.0.1:18080/18443`; cổng 80/443 trên máy chủ: `NOT TESTED` |
+| E5 | `PASS (Docker cục bộ)` | uid lúc chạy: backend 10001, frontend 101, proxy 101; tiến trình chính của db uid 999 |
+| E6 | `PASS (Docker cục bộ)` | Backend `ReadonlyRootfs=true`; backend, frontend, proxy `CapDrop [ALL]`, `no-new-privileges:true`; không container nào `privileged` |
+| E7 | `PASS (Docker cục bộ)` | 4 service `healthy`; proxy chờ backend và frontend `healthy` khi `up`; healthcheck backend trả 1 khi db dừng |
+| E8 | `PASS (Docker cục bộ)` | `unless-stopped`: backend thoát vì `StartupError` được Docker khởi động lại (`RestartCount` 1) và `healthy` khi db lên lại |
+| E9 | `PASS (Docker cục bộ)` | `compose down` (không `-v`) rồi `up`: số dòng, revision Alembic giữ nguyên; tài khoản giả vẫn đăng nhập được. Khởi động lại máy chủ: `NOT TESTED` |
+| E10 | `NOT TESTED` (tĩnh: PASS) | TASK 28 không đọc `LogConfig` của container |
+| E11 | `PENDING` | Không đặt giới hạn; Docker Desktop cấp 12 CPU, khoảng 8 GB RAM. Chưa đo trên staging |
+| E12 | `PASS (Docker cục bộ)` | Migration chỉ chạy bằng lệnh riêng `run --rm backend alembic upgrade head`; log khởi động backend không có dòng Alembic |
+| E13 | `PENDING` | Không đổi |
+
 ### Các bước (máy chủ)
 
 ```bash
@@ -402,6 +431,20 @@ Kết quả lần này: `____` — Bằng chứng: `____`
 | F8 | Giới hạn kích thước tải lên | `NOT TESTED` (tĩnh: PASS) | Proxy `client_max_body_size 12m`; backend giới hạn tài liệu AI 5 MB |
 | F9 | Access log không có query/body/header nhạy cảm | `NOT TESTED` (tĩnh: PASS) | `log_format main_noquery` dùng `$uri`, không dùng `$request`; không ghi body hay header |
 
+### Cập nhật TASK 28 (Nginx thật trong Docker cục bộ, chứng chỉ tự ký cho tên miền thử `bus.t28.test`)
+
+| ID | TASK 28 | Bằng chứng |
+|---|---|---|
+| F1 | `PASS (Docker cục bộ)` | `nginx -t` trong container proxy: `syntax is ok`; template được render với `DOMAIN`, `HSTS_MAX_AGE` |
+| F2 | `PASS (Docker cục bộ)` | HTTP với Host đúng → `301 https://DOMAIN/...` (giữ đường dẫn và query, không dùng Host của client); tệp ACME trả 200 qua HTTP |
+| F3 | `PASS một phần (Docker cục bộ)` | TLS 1.2 và 1.3 bắt tay được, TLS 1.1 bị từ chối, với chứng chỉ **tự ký**. Chứng chỉ thật và gia hạn: `NOT TESTED` |
+| F4 | `PASS (Docker cục bộ)`, qua Nginx | CSP, `X-Frame-Options`, `nosniff`, `Referrer-Policy`, `Permissions-Policy`, COOP và HSTS `max-age=300` có trên HTML và asset; Chrome headless 0 vi phạm CSP. HSTS trên tên miền thật: `NOT TESTED` |
+| F5 | `PASS (Docker cục bộ)`, qua Nginx | `/api/v1/docs`, `/api/v1/redoc`, `/api/v1/openapi.json`, `/docs` → 404 |
+| F6 | `PASS (Docker cục bộ)` | HTTP Host lạ: đóng kết nối không trả lời (444). HTTPS SNI lạ: từ chối bắt tay |
+| F7 | `PASS một phần (Docker cục bộ)` | `X-Forwarded-For` do client gửi bị bỏ, không xuất hiện trong log backend; backend ghi địa chỉ do Nginx đặt. Trên Docker Desktop địa chỉ đó là cổng NAT `172.19.0.1`, không phải IP thật của client. IP thật trên máy chủ Linux: `NOT TESTED` |
+| F8 | `PASS (Docker cục bộ)` | Body 13 MB → 413 tại proxy |
+| F9 | `PASS (Docker cục bộ)` | Access log của proxy và backend không chứa query string, token, cookie; vẫn có method, đường dẫn, mã trạng thái và (từ TASK 28) `us=`/`ua=`/`uct=`/`urt=` của upstream. Error log: xem H.5 |
+
 ### Các bước (máy chủ và máy của người kiểm)
 
 ```bash
@@ -628,7 +671,7 @@ cd /srv/bus/backups && for s in *.dump.sha256; do sha256sum -c "$s"; done
 | Ngân sách và phê duyệt gọi Gemini thật | `PENDING` | AI tắt hoặc chưa được nghiệm thu với Gemini thật |
 | Chạy bộ E2E trên Linux/staging; xử lý lỗi chập chờn của E2E TASK 24 | `PENDING` | Bộ E2E đã vào repo (Phase 9) nhưng chỉ chạy được trên Windows; TASK 24 có 1/3 lần FAIL chưa rõ nguyên nhân |
 | Cho phép tạo dữ liệu thử trên production | `PENDING` | Smoke test G-S6, G-S7 chỉ làm trên staging |
-| Error log Nginx có thể chứa query string khi request lỗi ở proxy (502/504) | Giới hạn đã biết (Phase 9) | Giữ mức `warn` để không mất thông tin sự cố. Cần quy định thời gian giữ và quyền đọc log như dữ liệu cá nhân |
+| Error log Nginx chứa query string khi request lỗi ở proxy | **Đã sửa trong TASK 28** | TASK 28 xác nhận ở runtime: khi backend không trả lời (504), error log ghi query **hai lần** (`request:` và `upstream:`); lỗi 413 cũng ghi dòng request kèm query. Sửa: hai `location` có proxy chỉ ghi error log mức `crit`; access log thêm `us=`/`ua=`/`uct=`/`urt=`. Kiểm lại: backend dừng (502), frontend dừng (502), body quá lớn có query (413) → 0 lần xuất hiện query; lỗi ở location không có proxy vẫn được ghi. **Còn lại:** mất câu chữ lý do của Nginx (từ chối hay quá giờ), thay bằng mã 502/504 và thời gian upstream; error log của location ACME vẫn ghi dòng request (đường dẫn ACME không mang dữ liệu cá nhân) |
 
 **Bằng chứng cần lưu.** Nhật ký triển khai; thời gian từng bước rollback trên staging; kết quả smoke test sau rollback.
 
@@ -653,6 +696,8 @@ Kết quả lần này: `____` — Bằng chứng: `____`
 | G. Smoke test và E2E | Tự động: PASS; smoke test sau triển khai `NOT TESTED` | | |
 | H. Rollback và vận hành | `NOT TESTED`; nhiều quyết định `PENDING` | | |
 
+Sau TASK 28 (Docker Desktop cục bộ): E `PASS (Docker cục bộ)` trừ E10 `NOT TESTED`, E11/E13 `PENDING`; F1, F2, F4–F6, F8, F9 `PASS (Docker cục bộ)`, F3 và F7 `PASS một phần`; B7, B8, nhóm H và smoke test trên máy chủ thật **không đổi**.
+
 ### GO chỉ khi tất cả điều kiện sau đúng
 
 - [ ] Nhóm A–H đều `PASS` trên **staging** với cùng cấu hình sẽ dùng cho production.
@@ -681,6 +726,10 @@ Kết quả lần này: `____` — Bằng chứng: `____`
 
 Mã nguồn, database cục bộ và các bộ kiểm thử tự động đã đạt, nên hệ thống **đủ điều kiện bắt đầu nghiệm thu trên staging** theo tài liệu này.
 
+### Đánh giá sau TASK 28 (2026-12-24)
+
+**Vẫn NO-GO cho production.** Docker build và runtime đã chạy được trên máy phát triển (Docker Desktop, WSL 2) với database cô lập, Nginx thật và chứng chỉ tự ký. Lý do NO-GO còn lại: chưa có máy chủ Linux staging, tên miền, chứng chỉ thật và gia hạn; sao lưu/khôi phục trong Docker và rollback chưa chạy; IP thật qua proxy chưa kiểm; các quyết định ở H.5 còn chờ.
+
 ### Quyết định của lần nghiệm thu này
 
 ```text
diff --git a/frontend/Dockerfile b/frontend/Dockerfile
index 01cc68f..1f5d5af 100644
--- a/frontend/Dockerfile
+++ b/frontend/Dockerfile
@@ -1,5 +1,5 @@
 # AI Smart Bus frontend - production image (TASK 27).
-# NOT TESTED: written without a Docker engine on the development machine.
+# TASK 28: built and run locally on Docker Desktop (docs/deployment/TASK_28_DOCKER_RUNTIME_REPORT.md); not yet on a Linux server.
 #
 # Stage 1 builds the Vite production bundle (tsc + vite build, the same
 # "npm run build" the project uses). Stage 2 serves only the static files with
diff --git a/scripts/check_deploy_config.py b/scripts/check_deploy_config.py
index 9be9a7e..281e9fd 100644
--- a/scripts/check_deploy_config.py
+++ b/scripts/check_deploy_config.py
@@ -77,6 +77,15 @@ check("nginx: certificate paths match the compose mount", "/etc/nginx/certs/full
 check("nginx: health endpoint used by compose healthcheck exists", "8081" in tpl and "/nginx-health" in tpl)
 check("nginx: API docs blocked", re.search(r"docs\|redoc\|openapi", tpl) is not None)
 check("nginx: X-Forwarded-For overwritten with $remote_addr", "proxy_set_header X-Forwarded-For $remote_addr" in tpl)
+# TASK 28: Nginx error messages quote the request line with its query string.
+proxied = re.findall(r"location[^{]*\{[^}]*?proxy_pass[^}]*\}", tpl)
+check("nginx: every proxied location logs errors at crit only (no query string in error log)",
+      len(proxied) >= 2 and all(re.search(r"error_log\s+\S+\s+crit;", b) for b in proxied), len(proxied))
+ngx = read("deploy/nginx/nginx.conf")
+fmt = re.search(r"log_format\s+main_noquery(.*?);", ngx, re.S)
+check("nginx: access log format has no query-carrying variable and records upstream outcome",
+      fmt is not None and not re.search(r"\$(request|request_uri|args|query_string|arg_\w+)\b", fmt.group(1))
+      and "$upstream_status" in fmt.group(1))
 hc = read("backend/docker/healthcheck.py")
 check("backend healthcheck requires database connected", "connected" in hc)
 
````

Tệp mới `docs/deployment/TASK_28_DOCKER_RUNTIME_REPORT.md` (untracked, 252 dòng) không có diff; nội dung đã được đọc toàn bộ ở mục 3.4.
