# Báo cáo kiểm thử staging

Ngày 2026-12-25. Nhánh `integration/staging-validation`. Kế hoạch: `INTEGRATION_AND_STAGING_PLAN.md`. Khoảng cách tới Production: `PRODUCTION_READINESS_GAP.md`.

> **Kết luận: CHƯA sẵn sàng Production.** Bản tích hợp chạy được trên staging cục bộ và đạt toàn bộ kiểm thử dưới đây. Nhưng chưa chạy trên máy chủ thật, tên miền và chứng chỉ thật; chưa migrate bản sao của dữ liệu thật; và còn các quyết định nghiệp vụ đang chờ.

## 1. Git

| Mục | Giá trị |
|---|---|
| Nhánh | `integration/staging-validation`, tạo từ `ca6ba8e` (`feature/sm-k-seed-data`) |
| Phạm vi code | `991f92e..HEAD` (`develop` → Core → Smart Mobility → ERP-1 → SM-K → workstream này) |
| Commit của workstream này | `e8a4c2f` migration; `676d873` schema audit; `58aeed1` staging; `cfcb84e` sửa giao diện; `006af73` E2E staging; commit tài liệu này |
| Chưa push | 7 commit SM-K (`a15dddd..ca6ba8e`) và toàn bộ nhánh tích hợp |
| Merge | Không merge vào `develop` hay `main` |

## 2. Migration

Chạy trên container PostgreSQL 18 cô lập (tmpfs) và trên staging. **Không chạy trên `ai_smart_bus`.**

| Kiểm tra | Kết quả |
|---|---|
| Head | Một head `d3e5f7a9b1c4`, 21 revision nối thẳng |
| Database trống → head | Đạt |
| Hạ toàn bộ về base → head | Lần đầu **lỗi**: `type user_role already exists` (downgrade revision đầu không xoá enum). Đã sửa (`e8a4c2f`). Sau khi sửa: về base chỉ còn `alembic_version`, 0 enum, 0 hàm; nâng lại đạt |
| Từng bước: hạ, nâng, hạ lại cho cả 21 revision | Đạt (21/21) |
| Từ schema nền `c5e7a9d1f3b4` (trước tenancy) có dữ liệu cũ tổng hợp ở 15 bảng → head | Đạt; số dòng 15 bảng giữ nguyên; mọi dòng thuộc công ty `default` |
| Ràng buộc, khoá ngoại, `organization_id`, `branch_id` | `schema_audit`: 0 lỗi (tenant đủ, `organization_id` NOT NULL + FK, `branch_id` FK) |
| Index | 24 cảnh báo khoá ngoại chưa có index, chủ yếu cột "người duyệt/người ghi" (hiệu năng, không phải đúng sai) |
| Owner tách runtime | Migration chạy bằng owner; backend bằng role runtime; runtime không có quyền trên `alembic_version` |

## 3. Kết quả test

| Bộ | Kết quả | Môi trường |
|---|---|---|
| Backend pytest | **816 passed** | Container cô lập, role runtime `bus_app_test` (không superuser, không BYPASSRLS) |
| Frontend vitest | **63 passed** (17 tệp); `tsc` sạch; `vite build` đạt | Máy phát triển |
| `check_deploy_config.py` | **62 PASS**, 0 FAIL (thêm 7 kiểm tra staging) | Tĩnh |
| `check_prod_env.py` với env staging | OK, 2 cảnh báo có chủ đích (staging; cổng trong CORS) | Tĩnh |
| Smoke proxy/HTTPS/bảo mật | **37/37**; các lần sau 36/36 (tài khoản smoke đã có) | Staging |
| E2E API nghiệp vụ | **61/61** | Staging, qua Nginx HTTPS |
| E2E trình duyệt | **52/52** | Staging, Chrome headless qua HTTPS |

Bộ E2E trình duyệt dùng lại cách của các bộ E2E sẵn có (Chrome qua DevTools protocol, không cài thêm gói). Không cài Playwright vì repository đã có công cụ E2E, và AGENTS.md yêu cầu duyệt trước khi cài gói.

## 4. Staging

| Mục | Kết quả |
|---|---|
| Stack | `ai-smart-bus-staging`: db, backend, frontend, proxy đều `healthy` |
| Môi trường | Backend `APP_ENV=production`, `DEPLOYMENT_ENVIRONMENT=staging`, kết nối bằng `bus_app_staging` |
| Volume, mạng, cổng | `ai_smart_bus_staging_pgdata`; `172.31.0.0/24`; chỉ `127.0.0.1:28080/28443` |
| Bí mật | Sinh ngẫu nhiên, file env ngoài repo; AI tắt; 0 secret trong log 4 container |
| Chứng chỉ | Tự ký cho `bus-staging.localhost` (chỉ dùng cục bộ) |
| Cấu hình mâu thuẫn, chạy bằng image thật | Từ chối khởi động: `local` + `APP_ENV=production`; giá trị lạ; `production` + `APP_ENV=development`; chạy bằng role owner ("superuser; BYPASSRLS; owns application tables") |
| Tổ chức demo | Tạo được trên staging (`demo-staging`); mã không có tiền tố `demo-` bị từ chối; với `DEPLOYMENT_ENVIRONMENT=production` thì tạo và import demo đều bị từ chối |

## 5. Lỗi tìm thấy và đã sửa

| # | Lỗi | Phát hiện bởi | Sửa |
|---|---|---|---|
| 1 | Hạ migration về base rồi nâng lại thất bại (enum còn sót) | Kiểm migration từng bước | `e8a4c2f` |
| 2 | Trạng thái lỗi khi mất kết nối hiện "Failed to fetch" tiếng Anh | E2E trình duyệt (chặn API) | `cfcb84e`: thông báo tiếng Việt, mã `NETWORK_ERROR`, giữ lỗi gốc |
| 3 | Có biểu ngữ DEMO thì thanh bên quản trị bị lệch: trên mobile đè nút menu, trên desktop đáy (nút thu gọn) ra ngoài màn hình | Ảnh chụp E2E | `cfcb84e`: biểu ngữ và header thành một khối dính; thanh bên lấy chiều cao thực đo |

## 6. Bảo mật và RLS

| Kiểm tra | Kết quả |
|---|---|
| Role runtime, không có ngữ cảnh công ty | Bị từ chối: `tenant context is not set` (trên database nâng từ dữ liệu cũ, và trên bản khôi phục) |
| Ngữ cảnh công ty mình / công ty khác | 4 người dùng / 0; ngữ cảnh mất khi transaction kết thúc |
| Runtime: `TRUNCATE`, đọc `alembic_version`, tắt FORCE RLS, sửa `organizations.is_demo` | Đều bị từ chối; sửa `name` được (đúng quyền) |
| Chéo công ty qua API (công ty B đọc/sửa xe, tài xế, chuyến, đơn, điểm dừng của công ty A) | 404 cả 7 trường hợp; danh sách của B không chứa dữ liệu A |
| HTTPS | HTTP chuyển 301 sang `https://DOMAIN`; Host lạ bị đóng (444); SNI lạ bị từ chối; TLS 1.2/1.3 nhận, 1.1 từ chối; HSTS và header bảo mật có mặt; tài liệu API trả 404; body 13 MB trả 413 |
| Log | Không có query string, bearer token, `X-Forwarded-For` do client gửi, hay secret staging |
| RBAC | Khách gọi endpoint nhân viên → 403; STAFF không duyệt điểm dừng, không sửa giá, không quản lý người dùng; DRIVER không xem danh sách người dùng |
| Giới hạn đăng ký | 10 lần/IP/giờ hoạt động (gặp `429` khi chạy lại bộ E2E nhiều lần) |
| Secret trong commit | Quét 6 giá trị bí mật (staging, test DB, mật khẩu thử) trên diff đã stage: 0 |

## 7. Sao lưu và khôi phục (staging, theo `PRODUCTION_DEPLOYMENT.md` §6)

| Bước | Kết quả |
|---|---|
| `bus_backup` | `BACKUP OK`: 35 bảng, 715 dòng, SHA-256 đúng, Alembic `d3e5f7a9b1c4` |
| `bus_restore` vào database mới | `RESTORE OK`; database đang chạy không bị đụng tới |
| `bus_verify_restore` | Số bảng và số dòng khớp (35 bảng); revision khớp |
| `schema_audit` trước `apply-grants` | 35 lỗi (quyền bị bỏ do `--no-privileges`): hệ thống **đóng**, không mở |
| `apply-grants`, `verify`, `schema_audit` | 0 lỗi; image backend chạy bằng role runtime trên bản khôi phục, vẫn bị chặn khi thiếu ngữ cảnh |
| Dọn dẹp | Xoá đúng database tạm vừa tạo (§6.6) |

Sao lưu định kỳ, chép ra ngoài máy và thời gian lưu giữ chưa được quyết định.

## 8. Nghiệp vụ (E2E trên staging)

| Yêu cầu | Kết quả |
|---|---|
| ADMIN: công ty, chi nhánh, người dùng, xe, tài xế, duyệt điểm dừng (có căn cứ), tuyến, giá, blog, chi phí xe, tổ chức demo | Đạt (API và 17 màn hình quản trị không lỗi, không 5xx) |
| STAFF chỉ thấy chi nhánh được giao | Đạt: STAFF chi nhánh B không đọc được điểm dừng/chuyến của A (404) và không thấy chúng trên giao diện |
| DRIVER: chuyến được giao, trạng thái chuyến, điểm dừng, danh sách khách, lên/xuống xe | Đạt; tài xế khác không thấy và không gửi vị trí được |
| CUSTOMER: đăng ký, đăng nhập, xem đội xe/tuyến/chuyến, đặt Charter, đặt Shared Ride trên trình duyệt, điểm đón/trả đã duyệt, ghế trống, lịch sử, trạng thái chuyến | Đạt |
| Không vượt số ghế | Đạt: còn 2 ghế mà đặt 3 → 409, kèm thông báo tiếng Việt và mã lỗi |
| Không đặt trùng | Đạt: 4 yêu cầu song song cho 2 ghế → đúng 2 được nhận |
| Điểm dừng bị thu hồi duyệt | Chốt 1: không thu hồi được khi chuyến chưa xong còn dùng (409 `STOP_IN_USE`). Chốt 2: nếu dữ liệu bị lệch (mô phỏng bằng SQL owner trên staging), đặt vé → 409. Trang tìm chuyến không hiện điểm đã thu hồi |
| Không đặt vé trong tổ chức demo | Đạt: Shared Ride 409 `DEMO_NOT_BOOKABLE`, Charter 409 |
| Không hiện blog chưa duyệt | Đạt: bản nháp và bài đã gửi nhưng chưa duyệt đều không công khai; bài đã duyệt không lộ email tác giả |
| Không sửa dữ liệu chéo công ty | Đạt (mục 6) |
| Không lộ thông tin riêng của tài xế | Đạt: showcase không có GPLX, email, số điện thoại, biển số; tìm chuyến công khai không có biển số, id tài xế/xe |
| Không coi GPS giả/cũ là trực tiếp | Đạt: chưa có vị trí → `NO_SIGNAL`; vị trí mới → `LIVE`; sau 125 giây thật → `STALE`; vị trí ở tương lai → 422; vị trí trước giờ chạy → 422 |
| Chi phí xe đúng | Đạt: 1.250.000,50 + 180.000, cộng một khoản đã huỷ không được tính → 1.430.000,50 |
| Charter không hỏng khi Shared Ride chạy | Đạt: xe đang chạy Shared Ride không gán được cho Charter cùng giờ (409); xe rảnh thì gán được (201) |
| Giao diện: desktop, mobile 390 px, loading, empty, error, lỗi tiếng Việt, biểu ngữ DEMO, điều hướng responsive, kiểm tra form | Đạt (52/52); 6 trang công khai trên mobile không cuộn ngang |
| Quy trình SM-K: import CSV | Đạt trên tổ chức demo: chạy thử không ghi; điểm dừng nhập vào ở `PENDING_APPROVAL`; tuyến bị từ chối khi điểm chưa duyệt; sau khi duyệt có căn cứ thì tuyến và giá vào được; chạy lại không tạo trùng |

## 9. Chưa kiểm (không có bằng chứng)

- Máy chủ Linux thật, tên miền và chứng chỉ thật, sao lưu ra ngoài máy, giám sát, rollback image.
- Migrate một **bản sao** của `ai_smart_bus` thật (database thật chưa được đụng tới).
- Chia sẻ vị trí trên điện thoại thật (cần HTTPS thật).
- Trình duyệt khác Chrome; thiết bị di động thật.
- Tải lớn và hiệu năng (24 cảnh báo index ở mục 2).
