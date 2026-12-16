# TASK 17 – End-to-End Product Acceptance (AI Smart Bus)

- Ngày chạy: 2026-12-17. Commit được nghiệm thu: `4102913`, branch `feature/frontend-integration`.
- Phạm vi: chỉ audit, kiểm thử và nghiệm thu. Không sửa code, không chạy migration, không commit.
- Môi trường kiểm thử ghi dữ liệu: backend riêng `127.0.0.1:8001` nối `ai_smart_bus_test` (đã xác minh `current_database()`), frontend thật chạy trên `127.0.0.1:3100` và proxy `/api` sang 8001.
- DB dev `ai_smart_bus` chỉ được đọc: kiểm tra GET/HTTP, kiểm tra tài khoản demo, và chụp snapshot trước/sau.
- Snapshot trước/sau: DB test trở về đúng trạng thái ban đầu, DB dev không đổi.

Ký hiệu trạng thái: **PASS** (có bằng chứng), **PARTIAL**, **FAIL**, **BLOCKED**, **NOT IMPLEMENTED**.

---

## A. Executive Summary

**Kết luận: READY FOR CONTROLLED DEMO.** Chưa sẵn sàng cho vận hành thật.

Hoạt động tốt, có bằng chứng end-to-end (frontend → API → DB):
- Quản lý xe, tài xế, khách hàng, đơn đặt xe, chuyến, lịch.
- Chống trùng lịch xe/tài xế (409).
- Thanh toán với tiền Decimal chính xác.
- Quy trình hoàn tiền nhiều bước, đúng phân quyền ADMIN/STAFF.
- Sự cố và bảo dưỡng.
- Khách hàng đặt xe trực tuyến, lưu đúng múi giờ VN.
- Đăng nhập, khôi phục phiên, đăng xuất, xử lý token sai hoặc hết hạn.
- RBAC ở cả backend lẫn route frontend.
- Kiểm thử tự động: backend 298/298, browser crawl 38/38 không lỗi, auth/public 11/11, refund 33/33.

Vấn đề nghiêm trọng nhất:
1. **BUG-01 (High):** có thể đặt thủ công trạng thái thanh toán `REFUNDED` dù không có bản ghi hoàn tiền nào, gây lệch dữ liệu tài chính.
2. **Thiếu chức năng lõi để vận hành thật:**
   - quản lý tài khoản và người dùng, đăng ký khách hàng;
   - tra cứu đơn và mã đơn;
   - công thức tính giá;
   - báo cáo;
   - nhật ký audit;
   - cổng thanh toán.

   Phần lớn đang chờ quyết định nghiệp vụ (D-04, D-06, D-14, D-16).
3. **Chưa kiểm được đăng nhập bằng 3 tài khoản demo** (BLOCKED – không có mật khẩu). Tài khoản tồn tại, đang hoạt động và đã được reset lúc 2026-12-16 21:41–21:42.
4. **Chưa gọi thử AI thật (Gemini).** Gọi API có phí cần chủ dự án cho phép.

## B. Git & Environment

| Mục | Kết quả |
|---|---|
| Branch / HEAD | `feature/frontend-integration` / `41029135` (chứa `4102913`) |
| Remote | `origin` = `https://github.com/MrTTrung/BusMaster-AI.git`. Ahead/behind `0/0` sau `git fetch` |
| Thay đổi chưa commit | `M AGENTS.md`. Untracked: `.agent/`, `.agents/`, `skills-lock.json`, `AI_Smart_Bus_Claude_Code_Spec.md`, `docs/graphify/`, 20 ảnh `docs/audit/task16-screenshots/`. Tất cả là file được bảo vệ, không đụng tới |
| Frontend dev | `localhost:3000` → 200 (node PID 37300, Vite của AI Smart Bus) |
| Backend dev | `127.0.0.1:8000`: `/health` 200, `/api/v1/health` 200 (`database: connected`), `/api/v1/docs` 200, `/api/v1/openapi.json` 200 (title "AI Smart Bus", 40 path, 60 operation) |
| Proxy frontend → backend | `localhost:3000/api/v1/health` → 200, `service: ai-smart-bus-backend` |
| AURA | Backend `127.0.0.1:8010`, frontend `[::1]:5173`, tách biệt khỏi AI Smart Bus. **Không có xung đột cổng** |
| Database | Dev `ai_smart_bus` (chỉ đọc), test `ai_smart_bus_test` (Alembic head `a7c4d2f6b8e1`, 14 bảng) |
| AI | `backend/.env` có `AI_API_KEY` (giá trị không in ra), `AI_MODEL=gemini-3.5-flash-lite`, `APP_ENV=development` |

## C. Backend Results

Bằng chứng gồm:
- pytest 298/298 trên DB test;
- ma trận RBAC (6 loại người gọi × 25 thao tác) và các workflow chạy qua API trên DB test;
- đọc router, service và schema.

| Module | Endpoint thực tế | Trạng thái | Bằng chứng / ghi chú |
|---|---|---|---|
| Authentication | `POST /auth/login`, `GET /auth/me` | **PASS** | Sai mật khẩu → 401, thiếu body → 422, token sai/thiếu → 401. Role đọc lại từ DB. Không có refresh token và không có logout phía server |
| Users | – | **NOT IMPLEMENTED** | Không có router users. Tạo tài khoản và đặt lại mật khẩu chỉ qua CLI (`app.cli.create_user`, `app.cli.reset_password`) |
| Vehicles | 7 endpoint (CRUD, trạng thái, bảo dưỡng) | **PASS** | Tạo 201, đọc lại khớp, cập nhật lưu được, đổi trạng thái, `seat_capacity=0` → 422, UUID sai → 422, không tồn tại → 404. Biển số trùng → **400** (xem BUG-04) |
| Drivers | 5 endpoint | **PARTIAL** | Đọc kèm `user_id`, không lộ `password`. Đổi trạng thái OFF_DUTY 200. Tạo hồ sơ tài xế cho user có role **STAFF** vẫn được chấp nhận (BUG-02) |
| Customers | 4 endpoint | **PASS** | Tạo 201, tìm kiếm thấy. SĐT trùng được chấp nhận (chưa có quy tắc – quan sát) |
| Bookings | 5 endpoint | **PASS** | Tạo 201 (PENDING), khách > ghế → 422, ngày về trước ngày đi → 422, PENDING → CONFIRMED 200. CUSTOMER chỉ thấy đơn của mình, đơn người khác → 403/404. Giá trả về dạng số thực (BUG-05). Không có mã đơn |
| Trips | 7 endpoint | **PASS** | Tạo 201, trùng tài xế/xe → 409 kèm mô tả, PLANNED → STARTED 200. DRIVER chỉ thấy chuyến của mình (2) |
| Schedules | 5 endpoint | **PASS** | Trùng với chuyến → 409, end ≤ start → 422. Lịch trùng thời gian bảo dưỡng vẫn được chấp nhận (D-08 chưa quyết định – quan sát) |
| Pricing Rules | 5 endpoint | **PARTIAL** | ADMIN tạo/vô hiệu hóa được, STAFF chỉ đọc (PUT → 403, POST → 403). `rule_payload` là JSON tự do. **Không có cơ chế tính giá** (D-06) |
| Payments | 4 endpoint | **PARTIAL** | Tạo 201, `1234567.89` trả về đúng chuỗi Decimal, 3 chữ số thập phân → 422. PATCH thủ công sang `REFUNDED` được chấp nhận (BUG-01) |
| Refunds | 4 endpoint | **PASS** | STAFF tạo được (PENDING), STAFF duyệt → 403, vượt số tiền đã thanh toán → 409. E2E 33/33 |
| Incidents | 4 + `POST /trips/{id}/incidents` | **PASS** | DRIVER báo sự cố trên chuyến 201, STAFF ghi nhận 201, DRIVER xem danh sách → 403 |
| Maintenance | 3 + 2 dưới `/vehicles/{id}/maintenance` | **PASS** | Tạo 201, hiển thị dưới xe tương ứng |
| AI | `parse-booking`, `availability`, `confirm` | **PARTIAL** | `availability` 200 (dữ liệu DB, không gọi LLM). Thiếu key → `parse-booking` 503, không trả kết quả giả. LLM thật: **BLOCKED** (cần cho phép gọi API có phí). BUG-03 |

## D. Frontend Results

Bằng chứng: crawl bằng Chrome headless qua `:3100`, 38 lượt truy cập trên 5 vai trò. Kết quả: 0 exception JS, 0 lỗi console, 0 API trả ≥400. Ngoài ra có `tsc` và rà mã nguồn (service nào được gọi, có dùng `mock-data` không).

| Route | Trạng thái | Bằng chứng / ghi chú |
|---|---|---|
| `/` Trang chủ | **PASS** | Render cho ANON và CUSTOMER |
| `/book` Đặt xe | **PASS** | CUSTOMER tạo đơn thật (giờ 08:30 VN lưu thành 01:30Z). Khách chưa đăng nhập: đơn không được gửi đi mà hiện nút Đăng nhập |
| `/lookup` Tra cứu | **NOT IMPLEMENTED** | Trang ghi rõ backend chưa có API tra cứu, không dùng dữ liệu giả |
| `/login` | **PASS** | Đăng nhập, chuyển hướng về `redirect` |
| `/admin/dashboard` | **PASS** | Dữ liệu từ vehicles, drivers, customers, bookings, trips |
| `/admin/vehicles` | **PASS** | CRUD và đổi trạng thái qua API (`vehicles.ts`). Nhãn trạng thái import từ `lib/mock-data.ts` (chỉ là hằng số) |
| `/admin/drivers` | **PASS** | API `drivers.ts` |
| `/admin/customers` | **PASS** | API `customers.ts` |
| `/admin/bookings` | **PASS** | API bookings, customers, trips |
| `/admin/trips` | **PASS** | API trips, bookings, vehicles, drivers |
| `/admin/schedule` | **PASS** | API schedules và dữ liệu liên quan |
| `/admin/finance` | **PASS** | Payments, refunds (E2E 33/33) và price rules qua API |
| `/admin/operations` | **PASS** | Incidents và maintenance qua API |
| `/admin/ai-assistant` | **PARTIAL** | Gọi thật `ai/parse-booking`, `availability`, `confirm`. Phần LLM thật chưa kiểm (BLOCKED) |
| `/admin/routes`, `/admin/reports`, `/admin/users` | **NOT IMPLEMENTED** | Hiển thị `DeferredPage`. Các file `RoutesPage`, `ReportsPage`, `UsersPage` (RoutesPage dùng `mockRoutes`) không được route tới, là dead code |
| `/driver/trips` | **PARTIAL** | Xem chuyến của mình, điểm dừng, báo sự cố. Tài xế không có thao tác đổi trạng thái chuyến (backend chỉ cho ADMIN/STAFF) |
| `*` 404 | **PASS** | Trang 404 |

Trạng thái giao diện:
- Có xử lý loading (61 chỗ trong các trang admin) và empty state (10 trang).
- Lỗi API hiển thị qua `role="alert"`. Khi gặp 401, phiên bị xóa và chuyển về `/login` (E2E auth). Khi gặp 403, hiện thông báo "Không có quyền truy cập".

## E. Authentication & RBAC

| Vai trò | Kết quả | Bằng chứng |
|---|---|---|
| ANON / token sai | **PASS** (ngoại lệ BUG-03) | 24/25 thao tác → 401. `POST /ai/parse-booking` → 503 khi máy chủ thiếu AI key. Trên dev (có key): 401 |
| ADMIN | **PASS** | Đọc 12/12 danh sách. Mọi thao tác ghi đều tới bước validation (422) |
| STAFF | **PASS** | Bị chặn đúng: tạo tài xế 403, ghi price rule 403, duyệt hoàn tiền 403 |
| DRIVER | **PASS** | Chỉ đọc `/auth/me` và `/trips` (chuyến của mình). Mọi endpoint admin → 403. UI admin → "Không có quyền truy cập" |
| CUSTOMER | **PASS** | Chỉ đọc và tạo bookings (của mình). Đơn người khác → 403/404. UI admin/driver → bị chặn |
| Phiên | **PASS** | Khôi phục phiên sau reload, đăng xuất xóa phiên, token sai hoặc hết hạn → `/login`, không lặp chuyển hướng |
| Tài khoản demo (dev) | **BLOCKED** | Cả 3 tồn tại và hoạt động (ADMIN, STAFF, STAFF), reset 2026-12-16 21:41–21:42. Cần chủ dự án tự đăng nhập, vì không có mật khẩu và không được đoán |

## F. End-to-End Workflows

| # | Workflow | Kết quả | Điểm nghẽn |
|---|---|---|---|
| 1 | Phương tiện | **PASS** | Mã lỗi biển trùng là 400 thay vì 409 (BUG-04) |
| 2 | Tài xế | **PARTIAL** | Hồ sơ tài xế gắn được với user không phải DRIVER (BUG-02) |
| 3 | Khách hàng | **PASS** | Chưa có quy tắc chống trùng SĐT |
| 4 | Đặt xe | **PASS** (staff và khách đã đăng nhập) | Không có mã đơn, không tra cứu cho khách vãng lai (D-04), không đăng ký khách hàng (D-14) |
| 5 | Chuyến và lịch | **PASS** | Quy tắc nghỉ, khoảng đệm và chặn khi bảo dưỡng chưa có (D-08) |
| 6 | Giá | **PARTIAL / BLOCKED** | Không có công thức giá (D-06). Frontend không tự tính giá (`AIDraftPreviewCard.calculatedPrice` không được dùng) |
| 7 | Thanh toán và hoàn tiền | **PARTIAL** | BUG-01. Không có cổng thanh toán |
| 8 | Sự cố và bảo dưỡng | **PASS** | Bảo dưỡng không chặn lịch (D-08) |
| 9 | AI | **PARTIAL** | Xem mục G |

## G. AI Acceptance

| Tính năng | Phân loại | Bằng chứng |
|---|---|---|
| `parse-booking` (đọc yêu cầu bằng ngôn ngữ tự nhiên) | **AI thật, đã nối Gemini**, chưa kiểm thực tế | `services/ai/llm.py`, provider `gemini`, key có trong `.env`. Không có key → 503 (không giả lập). Gọi thật: BLOCKED |
| `availability` (gợi ý xe/tài xế) | **Thuật toán trên DB, không dùng LLM** | 200, trả về ứng viên và danh sách loại trừ |
| `confirm` (tạo đơn/chuyến từ gợi ý) | **Ghi thật, cần người xác nhận** | Theo AGENTS.md: chỉ ghi khi có xác nhận. Có test pytest |
| Trang AI Assistant | **Đã nối API thật** | Gọi cả 3 endpoint |
| `AIDraftPreviewCard` | **Chỉ có giao diện, không được dùng** | Không trang nào import |

## H. Data & Security

- **Schema:** 14 bảng, 18 khóa ngoại, 9 ràng buộc CHECK.
  - Unique: `users.email`, `vehicles.license_plate`, `drivers.license_number`, `drivers.user_id`, `customers.user_id`.
  - Cột tiền đều là `numeric(12,2)`: `payments.amount`, `refunds.amount`, `bookings.quoted_price/confirmed_price`, `maintenance.cost`.
- **Tiền:** payments/refunds trả chuỗi Decimal chính xác. Bookings trả số thực (BUG-05).
- **UUID:** sai định dạng → 422, không tồn tại → 404.
- **Phân quyền:** backend là nguồn quyết định, role được đọc lại từ DB mỗi request.
- **Endpoint public:** chỉ `login` và `health`.
- **Lộ thông tin:** không có `password_hash` trong response. Không thấy lỗi 500 trong log backend test (0 lần).
- **Secret:** `.env` không được git theo dõi. Rà 32 commit đã push: không có secret thật.
- **CORS:** preflight từ `localhost:3000` → 200.
- **Vấn đề:** BUG-01, BUG-02, BUG-03. Không có audit log (D-16). Không có rate limit cho login.

## I. Automated Tests

| Lệnh | Exit | Kết quả |
|---|---|---|
| `python -m compileall -q app tests` | 0 | OK |
| Guard pytest thiếu `TEST_DATABASE_URL` / trỏ vào DB dev | 4 / 4 | Chặn đúng |
| `pytest -q` (`TEST_DATABASE_URL` → `ai_smart_bus_test`) | 0 | **298 passed**, 0 failed, 0 skipped |
| `npm run` | 0 | Scripts: dev, build, preview (không có script test hay lint) |
| `npx tsc --noEmit` | 0 | Không lỗi |
| `npm run build` | 0 | OK, 1704 module. Cảnh báo chunk 627 kB > 500 kB |
| Browser crawl (38 route × vai trò) | 0 | 38/38: 0 exception, 0 lỗi console, 0 API ≥400 |
| Browser auth/public E2E | 0 | 11/11 |
| Browser refund E2E | 0 | 33/33 |
| API RBAC và workflow (`t17_api.mjs` + 3 lượt bổ sung) | 0 | 31 PASS, 9 FAIL ban đầu. Sau khi phân tích: 4 là lỗi payload của script (đã kiểm lại đạt), còn lại là BUG-02, BUG-03, BUG-04 và 1 quan sát không có quy tắc (SĐT trùng) |
| BLOCKED | – | Đăng nhập tài khoản demo, gọi LLM thật, `npm audit` (không chạy lại trong TASK 17; lần release trước: 2 high, 3 moderate ở vite và react-router) |

## J. Bug Register

| ID | Severity | Module | Mô tả | Steps | Expected | Actual | Evidence | Suggested fix | Chặn release? |
|---|---|---|---|---|---|---|---|---|---|
| BUG-01 | High | Payments | Đổi được trạng thái thanh toán sang `REFUNDED` dù không có hoàn tiền | STAFF tạo payment PAID → `PATCH /payments/{id}/status {"status":"REFUNDED"}` | Từ chối (trạng thái hoàn tiền chỉ do workflow refund cập nhật) | 200, `REFUNDED` | API trên DB test | Chặn `REFUNDED`/`PARTIALLY_REFUNDED` ở PATCH, giống như ở POST | Có, với vận hành thật. Không với demo |
| BUG-02 | Medium | Drivers | Tạo được hồ sơ tài xế cho user có role STAFF | ADMIN `POST /drivers` với `user_id` của STAFF | Từ chối, hoặc cần quy tắc rõ | Tạo thành công. Lần sau báo "Driver already exists for this user" | API trên DB test | Kiểm tra `user.role == DRIVER` (cần chủ dự án duyệt, D-14) | Không |
| BUG-03 | Low | AI / Security | Thiếu key thì `parse-booking` trả 503 trước khi xác thực | Server không có `AI_API_KEY`, gọi không token | 401 | 503 kèm thông điệp cấu hình | Matrix ANON/BAD/DRIVER/CUSTOMER. Dev có key → 401 | Đặt `require_roles` trước `get_llm_client`, hoặc kiểm cấu hình sau khi xác thực | Không |
| BUG-04 | Low | Vehicles | Biển số trùng trả 400, các xung đột khác trả 409 | Tạo xe 2 lần cùng biển | 409 (nhất quán) | 400 "License plate already exists" | API | Đổi sang 409 và cập nhật contract | Không |
| BUG-05 | Low | Bookings | `quoted_price/confirmed_price` trả số thực, payments trả Decimal | Đọc booking | Decimal dạng chuỗi | Số JSON (`1234567.89` hiện vẫn đúng) | `schemas/booking.py:155-156` | `BookingResponse` dùng Decimal, frontend đọc như payments | Không |
| BUG-06 | Low | Docs | `BUSINESS_DECISION_MATRIX.md` D-08 ghi "không có kiểm tra trùng", trong khi `trip_guard` đã chặn 409 | Đọc D-08 | Khớp với code | Lỗi thời | Doc so với W5 | Cập nhật phần evidence | Không |
| BUG-07 | Low | Frontend | Dead code và mock: `RoutesPage`/`ReportsPage`/`UsersPage`, `lib/mock-data.ts`, `AIDraftPreviewCard`. Hằng số nhãn import từ file mock | Rà mã nguồn | Không còn mock trong bundle | Mock được bundle cùng nhãn | grep | Tách nhãn sang file riêng, xóa dead code (cần duyệt) | Không |
| BUG-08 | Low | Frontend build | Bundle một chunk 627 kB | `npm run build` | Dưới 500 kB/chunk | 627 kB | Log build | Lazy load các route | Không |

## K. Missing Features

| Chức năng | Trạng thái |
|---|---|
| Quản lý người dùng (CRUD, đổi role, khóa/mở khóa) và trang `/admin/users` | NOT IMPLEMENTED (D-14) |
| Đăng ký tài khoản khách hàng | NOT IMPLEMENTED (D-14 đang mở) |
| Mã đơn và tra cứu đơn cho khách | NOT IMPLEMENTED (D-04) |
| Công thức và cơ chế tính giá | NOT IMPLEMENTED (D-06) |
| Báo cáo, tuyến đường và nhiên liệu | NOT IMPLEMENTED (DeferredPage) |
| Nhật ký audit | NOT IMPLEMENTED (D-16) |
| Refresh token, logout phía server, rate limit đăng nhập | NOT IMPLEMENTED |
| Tài xế tự cập nhật trạng thái chuyến | NOT IMPLEMENTED (backend chỉ cho ADMIN/STAFF) |
| Quy tắc nghỉ, khoảng đệm, chặn khi bảo dưỡng | Chờ quyết định (D-08) |
| Chính sách xóa/vô hiệu hóa | Chờ quyết định (D-12) |
| Danh mục xe công khai | Chờ quyết định (D-13) |
| Cổng thanh toán, email, thông báo | NOT IMPLEMENTED |

## L. Release Readiness

**READY FOR CONTROLLED DEMO.** Các luồng điều hành chính của ADMIN/STAFF, cùng luồng đặt xe của khách đã đăng nhập, đã chạy thật từ UI → API → DB. Để vận hành thật cần sửa BUG-01 và bổ sung các chức năng ở mục K. Phần lớn các chức năng đó cần quyết định nghiệp vụ trước.

## M. Next Steps (đề xuất – không triển khai trong TASK 17)

1. **P1:**
   - sửa BUG-01;
   - chủ dự án tự đăng nhập kiểm tra 3 tài khoản demo;
   - cho phép (hoặc không) một lần gọi Gemini thật để nghiệm thu `parse-booking`.
2. **P2:**
   - chốt các quyết định D-14 (users, đăng ký), D-04 (mã đơn, tra cứu), D-06 (giá), D-08 (nghỉ, bảo dưỡng), D-16 (audit);
   - sau đó triển khai theo thứ tự: Users → mã đơn và tra cứu → giá.
3. **P3:** BUG-02 (sau khi chốt quy tắc), BUG-03, BUG-04, BUG-05.
4. **P4:**
   - dọn dead code và mock (BUG-07), tách bundle (BUG-08);
   - chạy lại `npm audit` và nâng cấp vite và react-router có kiểm soát;
   - cập nhật tài liệu (BUG-06).
