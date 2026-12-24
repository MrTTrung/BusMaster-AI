# TASK 28C: Xử lý các phát hiện R1, R2, R3 của review TASK 28B

Báo cáo cho chủ dự án và người duyệt kỹ thuật: đã sửa gì theo quyết định sau review 28B, kiểm bằng gì, còn giới hạn gì. Chưa stage, commit hay push.

| | |
|---|---|
| Ngày | 2026-12-24 |
| Quyết định áp dụng | R1: phương án (c), thêm `error_log … crit` vào từng location. R2, R3: siết kiểm tra tĩnh. Sửa tài liệu cho đúng phạm vi |
| Kết luận | **ALL FINDINGS RESOLVED**. R1 được xác nhận bằng runtime trên Docker Desktop cục bộ, chưa trên máy chủ Linux |

---

## 1. Git

| | Trước | Sau |
|---|---|---|
| Nhánh | `feature/frontend-integration` | không đổi |
| HEAD | `2a985aa` (= `origin`, 0/0) | `2a985aa`; **không commit, không push** |
| Đã stage | 0 tệp | 0 tệp |
| Đang sửa | 9 tệp của TASK 28 | 10 tệp (thêm `frontend/docker/nginx-spa.conf`) |
| Untracked của task | 2 báo cáo (TASK 28, 28B) | thêm `scripts/nginx_log_policy.py`, `scripts/tests/test_nginx_log_policy.py`, báo cáo này |
| Không thuộc task | `.agent/`, `.agents/`, `docs/audit/` | giữ nguyên, không đụng |

`scripts/__pycache__/` và `scripts/tests/__pycache__/` sinh ra khi chạy test và đã bị `.gitignore` chặn.

## 2. Nguyên nhân

| # | Phát hiện | Nguyên nhân |
|---|---|---|
| R1 | Query string vẫn lọt vào error log ở các location không có proxy | Mọi thông báo lỗi của Nginx (ví dụ "client intended to send too large body") trích nguyên dòng request, kèm query. TASK 28 chỉ hạ mức log ở hai location có proxy; các location khác vẫn thừa hưởng mức `warn` của server |
| R1 mở rộng (tìm thấy trong 28C) | Nginx **trong container frontend** cũng lộ query | (1) Access log dùng format `main` mặc định của image, có `"$request"` (kèm query) và `"$http_referer"` (URL trang trước, kèm query). (2) Giới hạn body mặc định ở đây là 1 MB trong khi proxy cho tới 12 MB, nên body 1–12 MB đi qua proxy tới frontend; frontend trả 413 và ghi query vào error log |
| R2 | Kiểm tra error log bỏ sót directive bị biến thành chú thích, và bỏ sót `error_log` thêm vào ở mức khác | Kiểm tra dùng regex trên văn bản thô: không phân biệt chú thích với directive, chỉ tìm "có một dòng `crit`" chứ không đếm |
| R3 | Kiểm tra `log_format` không chặn `$http_referer`, `$request_body` | Danh sách biến cấm chỉ có các biến mang query; không kiểm `access_log` thiếu format (khi đó dùng `combined`) |

## 3. Tệp thay đổi trong TASK 28C

| Tệp | Thay đổi |
|---|---|
| `deploy/nginx/templates/default.conf.template` | Thêm `error_log /dev/stderr crit;` vào ACME, redirect HTTP `location /`, location 404 dạng regex của tài liệu API, `location = /docs`, `location = /nginx-health`. Thêm `location / { error_log … crit; }` rỗng ở health server (giữ nguyên cách xử lý tĩnh mặc định). Không đổi mức log của server |
| `frontend/docker/nginx-spa.conf` | Thêm `log_format spa_noquery` (không có `$request`, `$http_referer`) và `access_log /dev/stdout spa_noquery;` trong server; `error_log /dev/stderr crit;` ở cả 5 location |
| `deploy/nginx/nginx.conf` | Chỉ sửa chú thích ("every location", trỏ tới bộ kiểm tra) |
| `scripts/nginx_log_policy.py` (mới) | Bộ phân tích cú pháp Nginx nhỏ, chỉ dùng thư viện chuẩn: bỏ chú thích (không coi `#` trong chuỗi có nháy là chú thích), hiểu `${VAR}` của template, directive viết trên nhiều dòng, location lồng nhau. Ba quy tắc ở mục 4 |
| `scripts/tests/test_nginx_log_policy.py` (mới) | 41 test `unittest` (43 sau khi sửa D1 của TASK 28D) |
| `scripts/check_deploy_config.py` | Thay 2 kiểm tra regex của TASK 28 bằng 6 kiểm tra dùng bộ phân tích cú pháp |
| `docs/deployment/TASK_28_DOCKER_RUNTIME_REPORT.md` | Sửa mục A, F và lỗi 1 ở mục H cho đúng phạm vi; số liệu kiểm tĩnh; thêm mục K (28B/28C) |
| `docs/deployment/PRODUCTION_VALIDATION_CHECKLIST.md` | Dòng H.5 (ghi rõ bản trước sai), F9, câu tổng kết |
| `docs/deployment/PRODUCTION_CONFIGURATION.md` | Dòng "Log proxy": mọi location, frontend, quy tắc khi thêm location mới |
| `docs/deployment/TASK_28B_PRE_COMMIT_REVIEW.md` | Thêm một dòng trạng thái ở đầu; nội dung review giữ nguyên |
| `docs/deployment/TASK_28C_FIX_REPORT.md` (mới) | Báo cáo này |

## 4. Quy tắc kiểm tra mới (`nginx_log_policy.py`)

1. **Error log:** mỗi `location` (kể cả lồng nhau, location có tên) có **đúng một** `error_log` ở mức `crit`, `alert` hoặc `emerg`. Không ghi mức nghĩa là `error`, sẽ FAIL. Hai directive trở lên trong một location sẽ FAIL, vì Nginx ghi ra tất cả.
2. **`log_format`:** cấm `$request`, `$request_uri`, `$args`, `$query_string`, `$is_args`, `$arg_*`, `$http_referer`, `$request_body`, `$http_cookie`, `$cookie_*`, `$http_authorization`.
   - Nhận cả dạng `${var}`, biến viết sát chữ khác (`$uri?$args`) và biến nằm ở chuỗi thứ hai trở đi của format nhiều dòng.
   - Không phân biệt hoa/thường (`$REQUEST_URI`, `$Http_Referer`), như Nginx. **Bổ sung sau TASK 28D (phát hiện D1):** bản đầu của 28C so sánh có phân biệt hoa/thường nên bỏ sót các dạng này.
   - Bỏ qua tham số `escape=`.
3. **`access_log`:** mọi `access_log` (trừ `off`) phải dùng format được định nghĩa trong các tệp được kiểm và format đó qua quy tắc 2. Thiếu tên format nghĩa là `combined`, sẽ FAIL.
   - Server của frontend phải tự đặt `access_log`, vì image mặc định dùng `main`.
   - Format access log của proxy phải có `$upstream_status`.

## 5. Kiểm thử

Các bộ dưới đây chồng lấn nhau, không cộng thành tổng.

| Kiểm thử | Kết quả |
|---|---|
| `scripts/check_deploy_config.py` | **50/50** (44 cũ + 6 mới), chạy với `-W error` |
| Unit test `scripts/tests` | **41/41** trong 28C: parser 5; R2 19 (dương, âm, đối chứng trên tệp thật); R3 17. Sau khi sửa D1 (TASK 28D): **43/43** (R3 thêm 2 test hoa/thường) |
| Kiểm chính bộ test bằng đột biến (bản sao tạm của module, repo không đổi) | **7/7 đột biến bị bắt** (xem bảng dưới); thêm 1 đột biến sau D1, cũng bị bắt |
| `nginx -t` trong container proxy và frontend | Đạt |
| Audit cấu hình đã render (`nginx -T`) bằng bộ phân tích cú pháp | Proxy: 8 location, 0 vấn đề. Frontend: 5 location, 0 vấn đề. `main` của image vẫn được định nghĩa ở mức `http` nhưng không server nào dùng; runtime xác nhận log frontend theo format `spa_noquery` |
| Routing không đổi, kiểm tĩnh | Cây directive sau khi bỏ chú thích và các directive log: `nginx.conf` và `nginx-spa.conf` **trùng** HEAD. Template chỉ khác ở `location / { }` rỗng thêm vào health server |
| Cấu hình cuối cùng so với cấu hình đã chạy runtime | 5 tệp Nginx trùng về directive với `nginx -T` lúc chạy runtime. `nginx.conf` sửa chú thích sau runtime |
| Leak probe runtime (16 tình huống) | Trước 28C: **9 đường lộ**. Sau 28C: **0** (bảng dưới) |
| Smoke test qua proxy | 35/35 |
| UI Chrome headless | 7/7 |
| Kiểm tài liệu checklist (công cụ TASK 27) | 39/41. Hai FAIL do môi trường, giống ở 28B: IP riêng tư `172.19.0.1`; `bash` của WSL. Chạy lại `bash -n` bằng Git Bash: 8/8 |
| Quét bí mật trên diff và các tệp mới | 0/8 giá trị; 0 UUID, email, khoá, JWT, đường dẫn máy |

**Đột biến** (mỗi đột biến làm bộ test FAIL):

| Đột biến | Kết quả |
|---|---|
| Coi chú thích là directive | FAIL (4 failures, 14 errors) |
| Bỏ `$http_referer` khỏi danh sách cấm | FAIL (4) |
| Bỏ `$request_body` khỏi danh sách cấm | FAIL (3) |
| Chấp nhận mức `warn` | FAIL (3) |
| Cho phép nhiều `error_log` | FAIL (2) |
| Bỏ quy tắc `combined` | FAIL (1) |
| Không hiểu dạng `${var}` | FAIL (1) |
| So sánh tên biến có phân biệt hoa/thường (thêm sau TASK 28D) | FAIL (2) |

## 6. Bằng chứng runtime

**Môi trường:** stack TASK 28 cô lập (project `ai-smart-bus-t28`, database `ai_smart_bus_docker_test`, cổng `127.0.0.1`, AI tắt), build lại image frontend.

**Cách đo:** mỗi request mang một giá trị đánh dấu riêng trong query, trong Referer và trong body. Sau đó đếm số lần giá trị đó xuất hiện trong log của proxy, frontend và backend.

| # | Tình huống | Mã HTTP (trước / sau) | Lộ trước 28C | Lộ sau 28C |
|---|---|---|---|---|
| P1 | `/api/` GET có query và Referer | 401 / 401 | 0 | 0 |
| P2 | `/api/` POST có giá trị đánh dấu trong body | 401 / 401 | 0 | 0 |
| P3 | `/api/` 13 MB kèm query | 413 / 413 | 0 | 0 |
| P4 | `/` 13 MB kèm query (413 ở proxy) | 413 / 413 | 0 | 0 |
| P5 | `/` 2 MB kèm query (413 ở frontend) | 413 / 413 | **frontend: 2 dòng** | 0 |
| P6 | Route SPA có query và Referer | 200 / 200 | **frontend: query và Referer** | 0 |
| P7 | Asset có query và Referer | 200 / 200 | **frontend: query và Referer** | 0 |
| P8 | Location 404 dạng regex, 13 MB kèm query | 413 / 413 | **proxy: 1** | 0 |
| P9 | `= /docs`, 13 MB kèm query | 413 / 413 | **proxy: 1** | 0 |
| P10 | Redirect HTTP, 13 MB kèm query | 413 / 413 | **proxy: 1** | 0 |
| P11 | ACME, 13 MB kèm query | 413 / 413 | **proxy: 1** | 0 |
| P12 | Host lạ (server `444`), 13 MB kèm query | đóng kết nối / đóng kết nối | 0 | 0 |
| P13 | Redirect GET (kiểm routing) | `301 https://bus.t28.test/bookings?x=1` / giống | – | – |
| P14 | Health server, đường dẫn không khớp, kèm query (trong container) | `wget` báo lỗi (exit 1) / giống | **proxy: 1** | 0 |
| P15 | `/api/` khi backend dừng | 504 / 504 | 0 | 0 |
| P16 | `/` khi frontend dừng | 504 / 502 | 0 | 0 |

- **P16:** khi container vừa dừng, proxy có lúc bị từ chối kết nối ngay (502), có lúc phải chờ hết thời gian chờ (504). Đây là biến động thời gian, không phải thay đổi routing.
- **Access log của proxy vẫn đủ để chẩn đoán**, ví dụ:
  ```text
  "GET /api/v1/customers HTTP/1.1" 504 160 5.005 "curl/8.23.0" us=504 ua=172.30.0.4:8000 uct=- urt=5.005
  "POST /bookings HTTP/1.1" 413 201 0.012 "curl/8.23.0" us=413 ua=172.30.0.2:8080 uct=0.000 urt=0.000
  "POST /docs HTTP/1.1" 413 176 0.001 "curl/8.23.0" us=- ua=- uct=- urt=-
  ```
- **Access log của frontend sau 28C:** `172.30.0.10 [...] "GET /bus-icon.svg HTTP/1.1" 200 447 0.000`, không có query hay Referer. Trong toàn bộ log frontend của lần chạy smoke/UI: 0 dòng có `?`, 0 URL Referer (trước 28C: 22 dòng có Referer).
- **Database:** `ai_smart_bus` đọc qua database `postgres` sau 28C: `sessions` = 10, `tup_inserted/updated/deleted` = 0/0/0. Stack đã `down` (không `-v`): 0 container; volume `ai_smart_bus_t28_pgdata` và các image giữ lại.

## 7. Giới hạn còn lại

1. **Mất thông tin chẩn đoán.** Lỗi mức `error`/`warn` gắn với một request không còn được Nginx ghi ở **bất kỳ** location nào của proxy và frontend. Ví dụ: lý do upstream từ chối hay quá giờ, `upstream sent too big header`, cảnh báo buffer ra tệp tạm. Thay thế bằng mã trạng thái, `us=`/`ua=`/`uct=`/`urt=` và log backend. Đây là đánh đổi của phương án (c).
2. **Phạm vi kiểm thử.** Runtime chỉ bao phủ 16 tình huống ở mục 6. Báo cáo không khẳng định mọi thông báo của Nginx đều không thể chứa dữ liệu nhạy cảm: thông báo mức `crit`, `alert`, `emerg` vẫn được ghi, và các thông báo ở mức server, ngoài location, giữ `warn`. Trong các thử nghiệm, chúng không chứa dòng request.
3. **Log frontend ghi URI sau khi chuyển hướng nội bộ.** Với route SPA, log ghi `/index.html` thay vì `/bookings`. Đường dẫn gốc vẫn có ở access log của proxy.
4. **`main` của image frontend** vẫn được định nghĩa ở mức `http`. Hiện không dùng; nếu sau này thêm server mà không tự đặt `access_log`, kiểm tĩnh sẽ FAIL (quy tắc 3).
5. **Bộ phân tích cú pháp là bản tối giản.** Đủ cho các tệp của dự án (lồng khối, nháy, `${VAR}`, chú thích). Nó không xử lý `include` (từng tệp được kiểm riêng) và không xử lý `if`/`map` phức tạp. Một tệp không phân tích được sẽ làm kiểm tra FAIL, không bị bỏ qua.
6. **Môi trường.** Mới kiểm trên Docker Desktop (Windows, WSL 2), chưa trên máy chủ Linux staging.

## 8. Kết luận

**ALL FINDINGS RESOLVED**

| # | Trạng thái |
|---|---|
| R1 | Mọi location của proxy và Nginx frontend được cách ly error log; frontend không còn ghi query/Referer vào access log. Runtime: 9 đường lộ trước, 0 sau |
| R2 | Kiểm tra trên cấu hình đã phân tích cú pháp; bắt được chú thích, mức thấp hơn `crit`, nhiều directive, location thiếu, định dạng lạ |
| R3 | Chặn thêm `$http_referer`, `$request_body` (và cookie, Authorization, `$is_args`); kiểm cả `access_log`. Từ TASK 28D: không phân biệt hoa/thường (bản đầu bỏ sót `$REQUEST_URI`, xem phát hiện D1) |

Tài liệu đã sửa cho đúng phạm vi. Không commit, không push. Kết luận của TASK 28 (`DOCKER RUNTIME PASS — READY FOR STAGING VALIDATION`) không đổi. Hệ thống vẫn **không phải production ready**.
