# TASK 28D: Review cuối trước commit (TASK 28, 28B, 28C)

Báo cáo cho chủ dự án: thay đổi của TASK 28, 28B, 28C đã sẵn sàng để commit chưa. Trong task này không sửa tệp nào của repo, không stage, không commit, không push; tệp duy nhất được tạo là báo cáo này.

| | |
|---|---|
| Ngày | 2026-12-24 |
| Kết luận | **REQUEST CHANGES**: 1 lỗi cần sửa (D1), sửa nhỏ. Không có vấn đề nào khác chặn commit |
| Cập nhật sau review | **D1 đã sửa** (mục 10). Kết luận cuối: **APPROVE** |

---

## 1. Git

| | Giá trị |
|---|---|
| Nhánh | `feature/frontend-integration` |
| HEAD | `2a985aa` (= `origin/feature/frontend-integration`, 0 trước / 0 sau) |
| Đã stage | 0 tệp |
| Đang sửa | 10 tệp (danh sách ở mục 7) |
| Untracked của task | 5 tệp: 3 báo cáo TASK 28/28B/28C, `scripts/nginx_log_policy.py`, `scripts/tests/test_nginx_log_policy.py`; cộng thêm báo cáo này |
| Không thuộc task, không đụng | `.agent/`, `.agents/`, `docs/audit/` |
| Bị `.gitignore` chặn | `scripts/__pycache__/`, `scripts/tests/__pycache__/`, `backend/.env` |

Git cảnh báo "LF will be replaced by CRLF" cho các tệp đang sửa. Cảnh báo này do `core.autocrlf` trên máy Windows; nội dung lưu vào repo vẫn là LF, không phải thay đổi của task.

## 2. Đã kiểm gì

| Hạng mục | Kết quả |
|---|---|
| Diff đầy đủ 10 tệp đang sửa (+134 / −10) | Đọc hết. Chỉ thêm `error_log … crit`, format log, kiểm tra tĩnh, chú thích và tài liệu. Không đổi routing, proxy, TLS hay header |
| Đọc đầy đủ `nginx_log_policy.py` (225 dòng), `test_nginx_log_policy.py` (242 dòng), `TASK_28C_FIX_REPORT.md` (146 dòng) | Xong; nhận xét ở mục 3–5 |
| Unit test `scripts/tests` (chạy lại) | 41/41 OK |
| `scripts/check_deploy_config.py` (chạy lại) | 50 PASS, 0 FAIL |
| Thử thêm trường hợp biên cho bộ phân tích cú pháp | Mục 3 |
| Runtime: Nginx có phân biệt hoa/thường tên biến không (container `nginx-unprivileged`, `--network none`) | **Không phân biệt** → lỗi D1 |
| Runtime: health server trước/sau khi thêm `location / {}` | Mục 5 |
| Quét bí mật và PII | Mục 8 |

Container thử nghiệm của 28D chạy với `--rm`, không có mạng, không đụng database; đã dừng hết (0 container `t28d`). Không xoá volume hay image nào.

## 3. Bộ phân tích cú pháp và các quy tắc

| Trường hợp | Kết quả | Bằng chứng |
|---|---|---|
| Location lồng nhau | Kiểm từng location, kể cả location trong location | test `nested_location`; thử thêm `location ~* … { location /x { … limit_except … } }`: 3 location, đếm đúng |
| Location có tên (`@spa`), regex | Có kiểm | `nginx-spa.conf` 5/5; thử `@n`, `~*` |
| Chú thích | `#` ở đầu token là chú thích; `#` trong chuỗi có nháy thì không | test parser; test directive bị chú thích hoá phải FAIL |
| Nhiều `error_log` trong một location | FAIL (kể cả hai dòng `crit`) | test `extra_warn`, `two_crit` |
| Thiếu mức log | Coi là `error`, FAIL | test `missing_level` |
| Mức viết hoa (`CRIT`) | FAIL. Nginx cũng không nhận `CRIT` là mức hợp lệ, nên kiểm tra không cho qua cái Nginx sẽ từ chối | thử thêm |
| `error_log` ở mức server không thay cho location | Đúng | test `server_level_error_log` |
| `access_log` thiếu format, hoặc chỉ có `buffer=` | Coi là `combined`, FAIL | test + thử thêm |
| `access_log` dùng format chưa định nghĩa hoặc format không an toàn | FAIL | test |
| Biến cấm viết thường: `$request`, `${request_uri}`, `$uri?$args`, chuỗi thứ hai của format, sau `escape=` | FAIL đúng | 17 test R3 |
| **Biến cấm viết hoa hoặc hoa/thường lẫn lộn**: `$REQUEST_URI`, `$Http_Referer`, `${ARGS}`, `$Arg_Phone` | **Không bị phát hiện** | Lỗi D1 |
| Ký tự `\` trong chuỗi có nháy | Bị bỏ (`"ok\n"` thành `okn`) | Không ảnh hưởng quy tắc; xem N1 |
| `error_log` ở mức `main`/`server` (`warn`) | Không kiểm, đúng thiết kế. Đã ghi trong giới hạn 2 của báo cáo 28C | N2 |

## 4. Phát hiện

### D1: Kiểm tra `log_format` bỏ sót biến cấm viết hoa (cần sửa)

- **Vấn đề.** Nginx không phân biệt hoa/thường trong tên biến. `nginx_log_policy.banned_in()` so sánh tên biến với danh sách cấm viết thường, có phân biệt hoa/thường.
- **Bằng chứng runtime.** Một server thử nghiệm dùng format `'UPPER=[$REQUEST_URI] MIXED=[$Http_Referer] BRACED=[${ARGS}]'`. `nginx -t` đạt. Access log ghi:

  ```text
  UPPER=[/p?q=SENT-Q] MIXED=[http://x/page?ref=SENT-REF] BRACED=[q=SENT-Q]
  ```

  Như vậy cả query lẫn Referer đều bị ghi.
- **Bằng chứng tĩnh.** `log_format_problems` không báo gì với `$REQUEST_URI`, `$Http_Referer`, `${ARGS}`, `$Arg_Phone`. `$request_uri` viết thường thì bị bắt.
- **Hậu quả.** Một format chứa biến viết hoa vẫn qua `check_deploy_config.py` (50/50) và 41 unit test, nhưng ghi query string, Referer, body hoặc cookie vào log. Cấu hình hiện tại **không** dùng biến nào như vậy, nên chưa có dữ liệu nào bị lộ. Lỗi nằm ở kiểm tra R3.
- **Ảnh hưởng tới báo cáo.** Câu "chặn `$http_referer`, `$request_body` …" ở mục 4 và mục 8 của `TASK_28C_FIX_REPORT.md` nói quá so với kiểm tra thực tế.
- **Cách sửa đề xuất.**
  1. Trong `banned_in()`, chuyển tên biến về chữ thường trước khi so (`v.lower()`), áp dụng cho cả danh sách cấm lẫn tiền tố `arg_`/`cookie_`.
  2. Kiểm `$upstream_status` theo cùng cách (`.lower()`).
  3. Thêm test cho `$REQUEST_URI`, `$Http_Referer`, `${ARGS}`, `$Arg_Phone`, `$COOKIE_x`.
  4. Thêm một đột biến "so sánh có phân biệt hoa/thường" và xác nhận nó bị bắt.
  5. Cập nhật số test và câu R3 trong báo cáo 28C, có ghi chú "sửa theo 28D".

  Không cần chạy lại runtime: cấu hình Nginx không đổi.

### Ghi chú, không chặn commit

- **N1.** Tokenizer bỏ ký tự `\` trong chuỗi có nháy. Điều này chỉ ảnh hưởng tham số như `return 200 "ok\n"`, không ảnh hưởng tên biến hay mức log. Có thể giữ nguyên.
- **N2.** `error_log /dev/stderr warn;` ở mức `main` và mức server không bị kiểm. Đây là lựa chọn của 28C: lỗi ngoài location vẫn được ghi để chẩn đoán. Báo cáo 28C đã nêu rõ trong giới hạn 2.
- **N3.** Không location nào của proxy và frontend ghi lỗi mức `error`/`warn` gắn với request. Đây là đánh đổi chủ dự án đã chấp nhận; chẩn đoán dựa vào `us=`/`ua=`/`uct=`/`urt=` và log backend.

## 5. `frontend/docker/nginx-spa.conf` và `location / {}` rỗng ở health server

**`nginx-spa.conf`**
- `log_format spa_noquery` chỉ dùng `$remote_addr`, `$time_iso8601`, `$request_method`, `$uri`, `$server_protocol`, `$status`, `$body_bytes_sent`, `$request_time`. Không có query, Referer, body hay cookie.
- Server tự đặt `access_log /dev/stdout spa_noquery;`, nên không dùng `main` mặc định của image.
- 5/5 location có đúng một `error_log /dev/stderr crit;`.
- Các directive `try_files`, `add_header`, `root`, `listen` không đổi so với HEAD. TASK 28C đã so cây directive sau khi bỏ chú thích và directive log, và hai bản trùng nhau.
- Giới hạn đã ghi trong báo cáo 28C: với route SPA, log ghi `/index.html` thay vì `/bookings`. Đường dẫn gốc vẫn có ở access log của proxy.

**`location / { error_log /dev/stderr crit; }` ở health server (`127.0.0.1:8081`)**
- **Hành vi.** Location này không có `root`, `return` hay `try_files`, nên dùng cách phục vụ tệp tĩnh mặc định, giống hệt khi chưa có location. Thử runtime trước/sau với cùng image, cùng server:

  | Đường dẫn | Trước | Sau |
  |---|---|---|
  | `/nginx-health` | 200, 3 byte, cùng nội dung | giống |
  | `/` | 404 | 404 |
  | `/index.html` | 404 | 404 |
  | `/50x.html` | 404 | 404 |
  | `/nope?search=…` | 404 | 404 |
  | Dòng error log chứa giá trị đánh dấu | **1** | **0** |

- **Tác động duy nhất.** Request tới đường dẫn không khớp trên cổng này không còn ghi lỗi `open() … failed` kèm query vào error log.
- **Phạm vi.** Cổng chỉ nghe trên loopback trong container proxy; healthcheck của compose chỉ gọi `/nginx-health`. Không ảnh hưởng gì ngoài container.
- **Rủi ro nhỏ.** Ai đó sau này có thể tưởng location rỗng là thừa rồi xoá nó. Chú thích trong template đã giải thích, và nếu xoá, kiểm tra tĩnh vẫn đạt (location không còn). Chấp nhận được.

## 6. Báo cáo có nói vượt bằng chứng không

| Báo cáo | Nhận xét |
|---|---|
| `TASK_28_DOCKER_RUNTIME_REPORT.md` | Kết luận `DOCKER RUNTIME PASS — READY FOR STAGING VALIDATION`. Ghi rõ không phải production ready, chưa có máy chủ Linux, domain hay chứng chỉ thật. Mục K ghi lại phần sửa của 28B/28C. Phù hợp bằng chứng |
| `TASK_28B_PRE_COMMIT_REVIEW.md` | Nội dung review giữ nguyên, có dòng trạng thái ở đầu và phụ lục diff. Phụ lục không chứa bí mật (mục 8) |
| `TASK_28C_FIX_REPORT.md` | Số liệu runtime (16 tình huống), 50/50, 41/41, 7/7 đột biến khớp bằng chứng; ô P14 đã sửa đúng. **Ngoại lệ D1:** câu về R3 nói quá vì biến viết hoa không bị chặn |
| `PRODUCTION_VALIDATION_CHECKLIST.md`, `PRODUCTION_CONFIGURATION.md` | Dùng nhãn `PASS (Docker cục bộ)`, vẫn ghi NO-GO cho production. Phù hợp |
| Chú thích trong Dockerfile, compose, `tls.conf`, `nginx.conf`, template | Ghi "run locally … not yet on a server / NOT TESTED with a real domain". Phù hợp |

## 7. Ba nhóm commit: phạm vi và danh sách đường dẫn

Ba nhóm phủ đủ 16 tệp: 10 tệp đang sửa, 5 tệp untracked của task và báo cáo này. Không có tệp nào thuộc `.agent/`, `.agents/`, `docs/audit/`, không có tệp bị ignore, không tệp nào nằm trong hai nhóm.

| Commit | Đường dẫn |
|---|---|
| 1. Cấu hình Nginx | `deploy/nginx/templates/default.conf.template`, `deploy/nginx/nginx.conf`, `frontend/docker/nginx-spa.conf` |
| 2. Kiểm tra tĩnh và test | `scripts/check_deploy_config.py`, `scripts/nginx_log_policy.py`, `scripts/tests/test_nginx_log_policy.py` |
| 3. Tài liệu và chú thích | `docs/deployment/TASK_28_DOCKER_RUNTIME_REPORT.md`, `docs/deployment/TASK_28B_PRE_COMMIT_REVIEW.md`, `docs/deployment/TASK_28C_FIX_REPORT.md`, `docs/deployment/TASK_28D_FINAL_REVIEW.md`, `docs/deployment/PRODUCTION_VALIDATION_CHECKLIST.md`, `docs/deployment/PRODUCTION_CONFIGURATION.md`, `docker-compose.prod.yml`, `backend/Dockerfile`, `frontend/Dockerfile`, `deploy/nginx/snippets/tls.conf` |

Thêm `scripts/tests/test_nginx_log_policy.py` bằng đường dẫn tệp, không thêm cả thư mục, để không cuốn theo `__pycache__` (dù đã bị ignore).

Vì kết luận là REQUEST CHANGES, **chưa đưa lệnh `git add` và commit message để thực hiện**. Sau khi D1 được sửa và review lại, lệnh dự kiến sẽ theo đúng danh sách trên, dạng `git add -- <đường dẫn …>` cho từng nhóm. Danh sách sẽ không đổi trừ khi bản sửa D1 thêm tệp mới.

## 8. Bí mật, PII và tệp nhạy cảm

Quét phần `+` của diff 10 tệp đang sửa và toàn văn 5 tệp mới:

| Mẫu | Số lần |
|---|---|
| Email | 0 |
| UUID | 0 |
| JWT | 0 |
| Khoá dạng `AIza…`, `sk-…`, `PRIVATE KEY` | 0 |
| Đường dẫn máy (`C:\Users\…`, `/c/Users/…`) | 0 |
| Số điện thoại Việt Nam | 0 |
| Gán mật khẩu/bí mật | 1: tên tham số Postgres `password_encryption`, không phải giá trị bí mật |
| Giá trị đầy đủ của các khoá bí mật trong `backend/.env` và env giả của TASK 28 (mật khẩu, khoá API, JWT secret) | 0 |

Có 8 giá trị env trùng với văn bản. Tất cả là cấu hình công khai: tên ứng dụng, tên môi trường, host và user database mặc định, tên database (`ai_smart_bus`, `ai_smart_bus_docker_test`), `AI_PROVIDER`, tên miền thử `bus.t28.test`. Báo cáo này chỉ ghi tên khoá, không ghi giá trị.

Không có `.env`, chứng chỉ, khoá riêng hay tệp bằng chứng (`scratchpad/t28/evidence`) nào trong danh sách commit.

## 9. Kết luận

**REQUEST CHANGES**

- **Cần sửa: D1.** Kiểm tra `log_format` phải so tên biến không phân biệt hoa/thường, có test và đột biến tương ứng. Câu R3 trong báo cáo 28C phải được cập nhật.
- **Phần còn lại sẵn sàng commit:**
  - cấu hình Nginx của proxy và frontend;
  - phân tích cú pháp cho location lồng nhau, chú thích, nhiều `error_log`, `access_log`;
  - tác động của health `location / {}` (chỉ đổi mức log);
  - phạm vi ba nhóm commit, quét bí mật, mức độ khẳng định của các báo cáo khác.
- Sau khi sửa D1, chỉ cần review lại `scripts/nginx_log_policy.py`, `scripts/tests/test_nginx_log_policy.py`, `TASK_28C_FIX_REPORT.md` và báo cáo này. Sau đó có thể đưa ba lệnh `git add` và ba commit message.

Không stage, không commit, không push. Kết luận TASK 28 (`DOCKER RUNTIME PASS — READY FOR STAGING VALIDATION`) không đổi; hệ thống vẫn **không phải production ready**.

## 10. Cập nhật: D1 đã sửa

| | |
|---|---|
| Sửa | `format_variables()` trả tên biến viết thường; `banned_in()` so sánh không phân biệt hoa/thường, áp dụng cho cả danh sách cấm và tiền tố `arg_`/`cookie_`. Việc kiểm `$upstream_status` dùng cùng danh sách tên đã viết thường |
| Test mới | `test_upper_and_mixed_case_names_fail` (`$REQUEST_URI`, `$Http_Referer`, `${ARGS}`, `$Arg_Phone`, `$COOKIE_x`, `$Request`); `test_upper_case_upstream_status_is_recognised` |
| Unit test | **43/43** OK (`-W error`) |
| Kiểm tĩnh | **50 PASS, 0 FAIL** (`-W error`) |
| Đột biến | Bỏ phần chuyển về chữ thường (trên bản sao tạm): **FAIL (2)**, tức là bị bắt |
| Runtime | Không chạy lại: cấu hình Nginx không đổi. Bằng chứng runtime của D1 ở mục 4 |
| Báo cáo 28C | Câu R3, số test và bảng đột biến đã cập nhật, có ghi rõ "sau TASK 28D" |

**Kết luận cuối: APPROVE.** Ba nhóm commit theo đúng danh sách ở mục 7.
