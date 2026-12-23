# TASK 27: Triển khai production và khôi phục cơ sở dữ liệu – Báo cáo cuối

Báo cáo cho chủ dự án và người duyệt kỹ thuật. Báo cáo ghi lại TASK 27 đã làm gì, cái gì đã được kiểm thật, cái gì chưa, và cần gì trước khi lên production.

| | |
|---|---|
| Nhánh | `feature/frontend-integration` (không merge vào `main`/`develop`) |
| Commit trước TASK 27 | `5a27810` (TASK 26) |
| Thời gian | 2026-12-23 – 2026-12-24 |
| Môi trường kiểm thử | Windows 11, PowerShell 5.1, PostgreSQL 18.6 cục bộ, Python 3.11, Node 26, Chrome headless. **Không có Docker, WSL2, domain hay chứng chỉ** |
| Kết luận | **READY FOR STAGING VALIDATION** · **NOT READY FOR PRODUCTION** |

---

## A. Tổng kết

### Mục tiêu

Chuẩn bị đưa AI Smart Bus lên production:
- sao lưu và khôi phục database an toàn;
- đóng gói bằng Docker, có reverse proxy HTTPS;
- cấu hình và quản lý bí mật cho production;
- tài liệu triển khai, cập nhật, rollback;
- sửa lỗ hổng NEW-01;
- kiểm thử hồi quy toàn bộ, checklist nghiệm thu;
- audit cuối.

### Kết quả tổng thể

- **Phần chạy được trên máy phát triển đều đã chạy thật và đạt:**
  - backend pytest, TypeScript, build frontend;
  - 4 bộ E2E giao diện, security probe;
  - sao lưu/khôi phục trên PostgreSQL cục bộ;
  - kiểm tĩnh cấu hình triển khai.
- **Phần cần Docker hoặc máy chủ thật chưa chạy lần nào:** Docker, Compose, Nginx, HTTPS, chứng chỉ, sao lưu/khôi phục trong Docker, rollback. Các phần này được viết và đối chiếu tĩnh với nhau, nhưng là `NOT TESTED`.

### Đã hoàn thành

1. Script sao lưu/khôi phục có checksum, manifest và nhiều chốt chặn. Chỉ khôi phục vào database mới; database đang chạy không bao giờ bị ghi đè.
2. Dockerfile backend/frontend, `docker-compose.prod.yml`, cấu hình Nginx (TLS 1.2/1.3, HSTS, CSP, chặn tài liệu API).
3. Backend production tự kiểm cấu hình khi khởi động:
   - `APP_ENV` hợp lệ;
   - `SECRET_KEY` đủ mạnh;
   - CORS không dùng `*`;
   - mật khẩu database không phải mặc định;
   - chờ database sẵn sàng;
   - từ chối chạy nếu không bật được audit.
4. Công cụ `scripts/check_prod_env.py` kiểm `.env` (không in giá trị) và `scripts/check_deploy_config.py` kiểm tĩnh cấu hình.
5. Tài liệu trong `docs/deployment/`: triển khai và rollback, cấu hình và bí mật, HTTPS/TLS, sao lưu/khôi phục, checklist nghiệm thu, và báo cáo này.
6. **NEW-01:** prompt gợi ý xe/tài xế không còn chứa UUID thật.
7. Sửa test chập chờn `test_ai_scheduling` (chỉ sửa test).
8. **Phase 9:**
   - access log của Uvicorn không còn ghi query string, nơi có thể chứa số điện thoại hoặc email;
   - đưa bộ E2E và security probe vào `tests/e2e/`, kèm chốt chặn database.

### Commit và trạng thái push

| Commit | Nội dung |
|---|---|
| `ae27d6c` | `feat(backend)`: kiểm cấu hình khi khởi động, bí mật không lộ qua `repr`/lỗi, access log không có query string |
| `4e5256b` | `fix(ai)`: mã ứng viên ẩn danh cho LLM (NEW-01) |
| `df73f90` | `test(ai)`: test rò rỉ id của lịch chạy ổn định |
| `a88f5bb` | `chore(deploy)`: hạ tầng triển khai, script sao lưu/khôi phục, công cụ kiểm tra, tài liệu |
| `2ab45be` | `test(e2e)`: bộ E2E TASK 20–25 và security probe, có chốt chặn database test |
| (commit chứa tệp này) | `docs(deploy)`: báo cáo cuối TASK 27 |

Năm commit đầu đã push lên `origin/feature/frontend-integration`. Sau khi push, local và remote cùng là `2ab45be`. Không force push, không amend, không merge.

---

## B. Kết quả từng phase

| Phase | Mục tiêu | Kết quả | Tệp chính | Bằng chứng | Giới hạn |
|---|---|---|---|---|---|
| 0 | Audit hiện trạng | PASS | (báo cáo trong phiên làm việc) | Danh sách rủi ro và việc cần làm, gồm NEW-01 | Chỉ đọc mã và tài liệu |
| 1 | Sao lưu/khôi phục | PASS (cục bộ) | `scripts/db-*.ps1`, `DATABASE_BACKUP_RESTORE.md` | Database nguồn tạm 16 bảng / 430 dòng, khôi phục 16/16 bảng, md5 mọi dòng trùng, API chạy trên bản khôi phục; 3 + 10 ca âm bị từ chối | Chỉ Windows PowerShell 5.1; dữ liệu giả 68 KB; có một sự cố (mục D.7) |
| 2 | Đóng gói container | PARTIAL | `backend/Dockerfile`, `frontend/Dockerfile`, `.dockerignore`, `docker-compose.prod.yml` | Kiểm tĩnh; mô phỏng quy tắc `.dockerignore`; build frontend cục bộ | **Chưa `docker build` hay chạy container** |
| 3 | HTTPS và bảo mật | PARTIAL | `deploy/nginx/**`, `app/core/startup.py`, `HTTPS_TLS.md` | CORS và backend production chạy thật; CSP/header PASS 40/40 qua máy chủ thay thế (không phải Nginx), 0 vi phạm CSP | **Nginx, HTTPS, chứng chỉ: NOT TESTED** |
| 4 | Cấu hình và bí mật | PASS | `app/core/config.py`, `scripts/check_prod_env.py`, `.env.example`, `PRODUCTION_CONFIGURATION.md` | `check_prod_env`: mẫu thô 6 lỗi, mẫu điền đúng OK, 12 kiểu sai bị bắt; quét 103 commit không có bí mật thật; bundle sạch | Chưa dùng gitleaks/trufflehog; bí mật vẫn là văn bản trong `.env` |
| 5 | Tài liệu triển khai | PASS (tài liệu) | `PRODUCTION_DEPLOYMENT.md` | 30/30 khối bash qua `bash -n`; hàm sao lưu/đối chiếu chạy thật với công cụ cục bộ; 18/18 ca lỗi giả lập đúng | Mọi lệnh `docker`/`certbot` chưa chạy |
| 6 | Sửa NEW-01 | PASS | `app/services/ai/assistant.py`, `test_ai_candidate_refs.py` | 15 test mới (9 trong số đó FAIL trên mã cũ); probe: 0 UUID ngoài `<user_input>` | Có một sự cố đọc nhầm database dev (mục D.7) |
| 7 | Hồi quy toàn bộ | PASS | `test_ai_scheduling.py` | pytest 637/0/2; tsc, build; E2E 24/28/55/38; probe 92/92 | Probe phụ thuộc trạng thái sạch |
| 8 | Checklist nghiệm thu | PASS | `PRODUCTION_VALIDATION_CHECKLIST.md` | Kiểm tĩnh tài liệu 41/41 | Checklist chưa được dùng trên máy chủ thật |
| 9 | Audit cuối, commit, push | PASS | `app/core/access_log.py`, `test_access_log.py`, `tests/e2e/**`, `scripts/check_deploy_config.py` | Mục C; 5 commit đã push, local = remote | E2E TASK 24 có 1 lần FAIL chập chờn (mục C.3) |

---

## C. Kiểm thử

Các bộ dưới đây chồng lấn nhau, ví dụ pytest và probe cùng kiểm API AI. Vì vậy báo cáo **không cộng** chúng thành một con số tổng.

### C.1 Backend pytest (database `ai_smart_bus_test`)

| Lần | Kết quả |
|---|---|
| Phase 7 | 637 passed, 0 failed, 2 skipped |
| **Phase 9 (cuối)** | **643 passed, 0 failed, 2 skipped** (thêm 6 test access log) |

- Trước khi chạy test nào, plugin in ra `engine url database=ai_smart_bus_test current_database()=ai_smart_bus_test`.
- 2 skip có từ trước TASK 27, đều có lý do rõ ràng:
  - `test_ai.py:342`: database test có sẵn xe phù hợp;
  - `test_users.py:286`: có admin khác.
- Test chập chờn `test_ai_scheduling` (Phase 7):

  | Bản test | Token ngẫu nhiên | Token toàn chữ số |
  |---|---|---|
  | Cũ | 13/300 FAIL | 20/20 FAIL |
  | Mới | 300/300 PASS | 100/100 PASS |

  Mã bị sửa cố ý để làm lộ mảnh id vẫn bị bắt, kể cả mảnh vắt qua dấu gạch (bản cũ không bắt được trường hợp này).

### C.2 Frontend

| Kiểm tra | Kết quả |
|---|---|
| `tsc --noEmit` | 0 lỗi (Phase 7, Phase 9) |
| `vite build` | Đạt, 2762 module (Phase 7, Phase 9) |
| Bundle | 90 tệp: 0 giá trị bí mật đang dùng, 0 tên biến chỉ ở server |
| Mock data | Không có trong `src` hay `dist` |

### C.3 E2E giao diện và security probe

Môi trường: Chrome headless, backend thật kèm LLM giả, database `ai_smart_bus_test`.

| Bộ | Loại | Phase 7 (bản ngoài repo) | Phase 9 (bản trong `tests/e2e/`) |
|---|---|---|---|
| TASK 20 | Giao diện | 24/24 (2 lần) | 24/24 (4 lần) |
| TASK 23 | Giao diện | 28/28 | 28/28 (2 lần) |
| TASK 24 | Giao diện | 55/55 | 55/55 (2 lần), **1 lần 30 PASS / 8 FAIL** |
| TASK 25 | Giao diện | 38/38 | 38/38 (2 lần) |
| Security probe TASK 25 | **API** | 92/92 (trạng thái sạch) | 92/92 (trạng thái sạch) |
| Khởi động lại backend | API | hội thoại 404, xác nhận 404, 0 bản ghi | giống Phase 7 |

- **TASK 24 chập chờn.** Trong lần chạy liền đầu tiên của Phase 9, tệp tải lên đầu tiên không hiện trong danh sách, và các bước hỏi tài liệu sau đó hỏng theo. Cùng lần đó, tệp thứ hai vẫn tải được, và tải qua API vẫn trả 201.
  - Chạy riêng t24 trên backend mới, và chạy lại cả chuỗi: đều 55/55. Không tái hiện được.
  - Phân loại: **chập chờn, nguyên nhân chưa xác định.** Nghi do tranh chấp trạng thái giao diện ngay sau bước huỷ yêu cầu AI.
  - Thay đổi của Phase 9 không chạm vào luồng tải tệp.
  - Không sửa assertion. Đề xuất điều tra ở một task riêng.
- **Probe:** Phase 9 ghi được 72 prompt, gồm 2 prompt gợi ý xe; Phase 7 ghi được 302 prompt, gồm 6 prompt gợi ý xe. Cả hai lần đều **0 UUID ngoài `<user_input>`**.
- **Các lần probe chưa đạt và nguyên nhân:**
  - Phase 7: 85/89, do tài liệu còn trong RAM từ các bộ E2E chạy trước; 91/92, do bản ghi sót của lần chạy trước;
  - Phase 9: một lần dừng vì `UnicodeEncodeError` khi in tiếng Việt ra tệp. Đã sửa bằng `PYTHONIOENCODING` trong launcher.

  Các trường hợp trên đều do môi trường hoặc thứ tự chạy, không phải lỗi backend.
- **Không** có E2E giao diện nào cho các luồng 401/403/409/422, khôi phục phiên hay hết hạn phiên.

### C.4 Sao lưu/khôi phục (PostgreSQL cục bộ)

| Phase | Kết quả |
|---|---|
| 1 | Sao lưu và khôi phục vào database mới đạt, dữ liệu khớp từng dòng. Database tạm do TASK 27 tạo đã được xoá sau đó |
| 7, 9 | Sao lưu `ai_smart_bus_test` (chỉ đọc): `BACKUP OK`, SHA-256 OK. 6 ca khôi phục bị từ chối đúng lý do: database được bảo vệ, đích có dữ liệu, thiếu `-CreateDatabase`, xác nhận sai, tên không hợp lệ, SHA-256 lệch |

- Ở Phase 9, số liệu của `ai_smart_bus` trước và sau bước này giống hệt nhau.
- Mọi tệp dump tạo ra trong lúc kiểm đều đã xoá.
- Sao lưu/khôi phục **trong Docker**: `NOT TESTED`.

### C.5 Kiểm tĩnh

| Công cụ | Kết quả |
|---|---|
| `scripts/check_deploy_config.py` (compose, Dockerfile, `.dockerignore`, Nginx, `.env.example`, tài liệu) | 44/44 |
| Kiểm tài liệu checklist (Markdown, đường dẫn, tham chiếu mục, biến, tên service, `bash -n`, parser PowerShell) | 41/41 |
| `check_prod_env.py` | Mẫu thô: 6 lỗi; mẫu điền đúng: OK |
| Parser PowerShell cho 5 script; `py_compile`; `node --check` 4 driver | Không lỗi |

### C.6 Test access log (Phase 9)

- `backend/tests/test_access_log.py` gồm 6 test, chạy lặp 5 lần, đều 6/6.
- Test runtime chạy **uvicorn thật**, với cùng cờ như `CMD` của image.
- Request mang số điện thoại, email, từ khoá và token trong query, cộng header `Authorization`/`Cookie` và body có mật khẩu:
  - không giá trị nào xuất hiện trong log;
  - method, đường dẫn và mã trạng thái vẫn được ghi.
- **Đối chứng âm:** tắt bộ lọc thì test FAIL vì 4 giá trị trong query bị lộ.
- Chạy thêm `uvicorn --reload` (cách chạy khi phát triển): không có giá trị nào lộ.

---

## D. Bảo mật

### D.1 NEW-01
- **Thay đổi:** mỗi lần gợi ý, ứng viên được đánh mã `XE-01..20` / `TX-01..20`. Bảng tra cứu chỉ nằm trong backend, cho riêng lần gọi đó.
- **Khi mô hình trả về mã không có trong bảng:** dùng gợi ý theo quy tắc. Hệ thống không bao giờ dùng id thô do mô hình trả về.
- **Văn bản giải thích:** các mã được thay bằng biển số và tên tài xế.
- **API:** vẫn trả UUID thật cho frontend.
- **Audit Phase 9:**
  - Mọi lời gọi LLM đã được rà: gợi ý xe, trích xuất đặt chỗ, phân tích, vận hành, Copilot, tài liệu, soạn thảo.
  - Trợ lý vận hành dùng mã giả cho tài xế/chuyến.
  - Copilot gửi kết quả công cụ dạng `model_data`, có mã nhưng không có id. `vehicle_id` thật chỉ nằm trong hành động chờ xác nhận, lưu ở server.
  - Bằng chứng runtime: 0 UUID trong prompt (C.3).

### D.2 Bí mật
- **Đã làm:**
  - `SECRET_KEY`, `POSTGRES_PASSWORD`, `DATABASE_URL`, `AI_API_KEY` có `repr=False`; lỗi kiểm tra cấu hình không in giá trị;
  - production từ chối khoá yếu hoặc mẫu, CORS `*` và mật khẩu database mặc định;
  - `.gitignore` chặn `.env`, `*.dump`, `backups/`;
  - `.dockerignore` loại `.env*`;
  - frontend chỉ nhận 3 biến `VITE_*` công khai.
- **Quét 52 tệp của TASK 27** (Phase 9), không có phát hiện nào:
  - so khớp chính xác 4 giá trị bí mật đang dùng;
  - các dạng khoá phổ biến;
  - email cá nhân, đường dẫn máy.
- **Giới hạn:** quét bằng so khớp và regex, chưa dùng công cụ chuyên dụng. Bí mật vẫn ở dạng văn bản trong `.env` và trong biến môi trường của container.

### D.3 Log và dữ liệu cá nhân
- **Access log Nginx:** dùng `$uri`, không có query string, body hay header.
- **Access log Uvicorn:** không còn query string (Phase 9, C.6).
- **Log backend:** không in giá trị cấu hình. Lỗi database chỉ ghi tên loại lỗi.
- **Giới hạn còn lại:** error log của Nginx ở mức `warn` có thể chứa dòng request kèm query khi request lỗi ở proxy (502/504). Cần quản lý error log như dữ liệu có thể chứa thông tin cá nhân.

### D.4 Xác thực và phân quyền
- **Kiểm bằng pytest:** auth, đăng ký, đổi vai trò, người dùng, integration 52 test.
- **Kiểm bằng E2E:** 403 đúng cho khách hàng và tài xế ở các API AI không thuộc quyền của họ.
- **Không đổi trong TASK 27:** RBAC và nghiệp vụ.

### D.5 Proxy và giới hạn tần suất
- **Cấu hình (tĩnh):**
  - Nginx ghi đè `X-Forwarded-For` bằng `$remote_addr`;
  - backend chỉ tin header chuyển tiếp từ `PROXY_IP` (`FORWARDED_ALLOW_IPS`), uvicorn chạy `--proxy-headers`.
- **Giới hạn tần suất:** đăng nhập theo tài khoản và IP, đăng ký theo IP, AI theo người dùng và IP. Kiểm bằng pytest.
- **NOT TESTED:** IP thật đi qua Nginx thật.

### D.6 Audit
- Backend production từ chối khởi động nếu không bật được audit.
- Audit được ghi cùng transaction với thao tác (`test_startup_audit`, `test_audit_logs`).

### D.7 An toàn sao lưu/khôi phục, và các sự cố trong TASK 27
- **Chốt chặn của script:**
  - khôi phục chỉ vào database mới hoặc trống;
  - từ chối `ai_smart_bus`, `postgres`, template, database của ứng dụng;
  - tên đích phải hợp lệ và được gõ lại để xác nhận;
  - SHA-256 phải khớp;
  - `--single-transaction --exit-on-error`;
  - đối chiếu số dòng sau khi khôi phục.

  Không có lệnh nào tự xoá database hay volume. Volume production khai báo `external`.
- **Sự cố 1 (Phase 1).** Tham số `-Db` của một script thử nghiệm trùng với `-Debug` của PowerShell. Kết quả là một lệnh `alembic upgrade head` chạy vào database phát triển `ai_smart_bus`. Database đã ở head nên lệnh **không thay đổi gì** (đã kiểm). Các lần chạy sau đó không dùng tên tham số này nữa.
- **Sự cố 2 (Phase 6).** Một script phụ của probe đọc `backend/.env`, nên chạy **một câu `SELECT`** trên bảng `users` của `ai_smart_bus`. Kết quả 0 dòng, không ghi gì. Đã sửa bằng cách dùng trực tiếp email đã seed.
- **Biện pháp sau sự cố:**
  - mọi lần chạy test/E2E của Phase 7–9 đều kiểm tên database và `current_database()`;
  - số liệu `ai_smart_bus` chỉ đọc qua database `postgres`;
  - từ Phase 9, chốt chặn nằm **trong chính mã E2E** (`tests/e2e/backend/e2e_env.py`), đã thử với 7 ca âm.
- **Bằng chứng `ai_smart_bus` không bị tác động trong Phase 7–9.** Số liệu `pg_stat_database` đọc qua database `postgres`:
  - `sessions` giữ 10 từ đầu Phase 7 tới cuối Phase 9: không có phiên client nào kết nối vào;
  - `tup_inserted/updated/deleted` = 0/0/0.

  `xact_commit` và `tup_fetched` tăng nhưng `sessions` không đổi. Theo tôi hiểu, đó là hoạt động nền của PostgreSQL, không phải từ công cụ của TASK 27.

---

## E. Những việc chưa kiểm thử

| Hạng mục | Trạng thái | Lý do |
|---|---|---|
| Docker build và chạy container | NOT TESTED | Máy không có Docker; không được cài |
| Nginx runtime (`nginx -t`, chuyển hướng, chặn Host lạ, giới hạn 12 MB) | NOT TESTED | Như trên |
| HTTPS/TLS, chứng chỉ, `certbot renew`, HSTS thật | NOT TESTED | Chưa có domain, chứng chỉ |
| Rollback ứng dụng và rollback database trên staging/production | NOT TESTED | Chưa có máy chủ |
| Sao lưu/khôi phục trong Docker (`bus_backup`, `bus_restore`) | NOT TESTED | Hàm chỉ chạy với công cụ cục bộ; `bus_restore` chưa chạy với database thật |
| IP thật qua proxy; giới hạn tần suất sau proxy | NOT TESTED | Cần Nginx |
| E2E giao diện cho 401/403/409/422, khôi phục phiên, hết hạn phiên | NOT TESTED | Chưa có kịch bản; mới chỉ đọc mã |
| Safari, Android, iOS, micro, TTS trên thiết bị thật | NOT TESTED | Chỉ có Chrome headless |
| Gemini thật | NOT TESTED | Chưa có phê duyệt ngân sách; mọi kiểm thử dùng LLM giả |
| Tài nguyên, thời gian gián đoạn, RPO/RTO thực tế | NOT TESTED | Cần staging |
| Bộ E2E trên Linux | NOT TESTED | Launcher là PowerShell |

---

## F. Mức sẵn sàng

**READY FOR STAGING VALIDATION.** Mã nguồn, cấu hình, tài liệu và công cụ đã đủ để bắt đầu nghiệm thu trên một máy chủ thử, theo `PRODUCTION_VALIDATION_CHECKLIST.md`.

**NOT READY FOR PRODUCTION.** Chưa có bằng chứng runtime nào cho Docker, HTTPS và rollback. Kết luận này chỉ được đổi khi đã có bằng chứng thực tế trên staging cho các nhóm E, F, H của checklist.

---

## G. Việc cần làm trước production

| # | Việc | Người quyết định/thực hiện |
|---|---|---|
| 1 | Máy chủ staging cùng cấu hình dự kiến production; chạy đủ checklist nhóm A–H | Chủ dự án, vận hành |
| 2 | Tên miền, DNS, nhà cấp chứng chỉ, email cảnh báo hết hạn | Chủ dự án |
| 3 | Nơi lưu bản sao lưu ngoài máy chủ, có mã hoá | Chủ dự án |
| 4 | RPO/RTO, lịch sao lưu tự động, thời gian giữ bản sao lưu; đưa `bus_backup` thành script có lịch chạy và cảnh báo | Chủ dự án, rồi phát triển |
| 5 | Giới hạn CPU/RAM cho container, sau khi đo trên staging | Vận hành |
| 6 | Quản lý bí mật: Docker secrets hoặc kho quản lý bí mật; lịch luân chuyển; quét bằng công cụ chuyên dụng | Chủ dự án |
| 7 | Lock file dependency, ghim digest image nền | Phát triển, cần duyệt |
| 8 | Giám sát health từ bên ngoài, gom log, cảnh báo; thời gian giữ và quyền đọc log (kể cả error log Nginx) | Vận hành |
| 9 | Lộ trình tăng HSTS (300 → 86400 → 31536000), quyết định `includeSubDomains`/`preload` | Chủ dự án |
| 10 | Ngân sách và phê duyệt nghiệm thu với Gemini thật | Chủ dự án |
| 11 | Kịch bản E2E cho 401/403/409/422, khôi phục phiên, hết hạn phiên; kiểm thử Safari, Android, iOS, micro, TTS | Phát triển, kiểm thử |
| 12 | Điều tra lỗi chập chờn của E2E TASK 24 (tải tệp đầu tiên) | Phát triển |
| 13 | Quyết định nghiệp vụ còn treo từ các task trước: P-01, P-02, D-08/Q6; NEW-02 (`thinking_level`) | Chủ dự án |
| 14 | Chạy bộ E2E trên Linux/staging (chuyển launcher sang bash nếu cần) | Phát triển |

Mỗi lần triển khai: làm theo `PRODUCTION_DEPLOYMENT.md` và điền `PRODUCTION_VALIDATION_CHECKLIST.md`. Quyết định GO/NO-GO theo phần tổng kết của checklist.
