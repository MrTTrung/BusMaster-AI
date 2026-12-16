# TASK 18 – Đồng bộ dự án, sửa lỗi và tăng cường sản phẩm

**Ngày:** 2026-12-17
**Nhánh:** `feature/frontend-integration` (remote `origin`, GitHub `MrTTrung/BusMaster-AI`)
**Đầu vào:** `docs/audit/TASK_17_END_TO_END_ACCEPTANCE.md` (BUG-01 … BUG-08)
**Môi trường kiểm thử:** chỉ dùng DB `ai_smart_bus_test`. Không ghi vào DB dev `ai_smart_bus`, không chạm DB `aura*`, không thanh toán thật, không gọi Gemini có phí. Không có migration hay thay đổi schema.

Ký hiệu: **PASS** (có bằng chứng), **PARTIAL**, **FAIL**, **BLOCKED**, **NOT FIXED (theo yêu cầu)**.

---

## 1. Đồng bộ Git

| Mục | Kết quả |
| --- | --- |
| Baseline (Phase 0) | HEAD `4102913`, ahead/behind 0/0. compileall 0, pytest 298 passed, tsc 0, build 0 |
| HEAD cuối | `427a31fec020266704fee108bd03c7f2a89442e5` |
| Remote cuối (`git ls-remote origin refs/heads/feature/frontend-integration`) | `427a31fec020266704fee108bd03c7f2a89442e5`, **trùng local** |
| Force push, amend, rewrite history, merge vào main/develop, xóa nhánh | Không có |
| Lệnh bị cấm (`git add .`, `-A`, `stash`, `reset --hard`, `clean`, `restore .`) | Không dùng. Mỗi commit chỉ stage đúng danh sách file. Script tự dừng nếu thấy file staged ngoài danh sách, hoặc remote đi trước |

### Các commit của TASK 18 (theo thứ tự, đều đã push)

| Commit | Nội dung |
| --- | --- |
| `1063b54` | docs(audit): add task 17 end-to-end acceptance report |
| `9f5feab` | docs(project): add Graphify navigation guide and agent rules (`AGENTS.md` §8 và `docs/graphify/`) |
| `085a384` | docs(project): add the Claude Code implementation specification |
| `32a1b00` | chore(project): add the agent skills lock manifest (`skills-lock.json`) |
| `eecd262` | fix(payment): enforce refund-backed payment status (BUG-01) |
| `e8737fc` | fix(auth): validate AI access before provider configuration (BUG-03) |
| `4945e6a` | fix(vehicle): return conflict for duplicate license plates (BUG-04) |
| `1726e23` | fix(booking): serialize monetary values as decimal strings (BUG-05) |
| `1e94fd5` | docs(project): update D-08 business documentation (BUG-06) |
| `70e9bbd` | docs(project): correct the D-08 AI confirm evidence (BUG-06, sửa bằng chứng) |
| `e3ac72e` | refactor(frontend): remove verified unused mock code (BUG-07) |
| `427a31f` | perf(frontend): optimize route-based code splitting (BUG-08) |

Commit `70e9bbd` sửa một câu sai trong `1e94fd5`. Sau khi push, tôi kiểm tra lại code và thấy hai điểm chưa đúng:

- AI confirm không gọi `ensure_no_conflict`. Luồng này dùng khóa của `trip_guard` rồi chạy lại quy tắc availability.
- Luồng AI confirm **có** kiểm tra trạng thái xe và bằng lái tài xế. Bản trước ghi là không có.

Tôi sửa bằng một commit mới, không amend.

### Không đưa lên GitHub (có chủ đích)

| Đường dẫn | Lý do |
| --- | --- |
| `.agent/` (khoảng 22 MB) | Chứa `impeccable.exe` 20 MB của bên thứ ba. Không thuộc mã nguồn dự án |
| `.agents/` | Skill của bên thứ ba, giấy phép lẫn lộn hoặc không rõ. Spec dòng 32 yêu cầu không commit |
| `docs/audit/task16-screenshots/**/*.jpg` (20 file chưa track) | Theo quy tắc trước đó: không commit ảnh audit |
| `.claude/settings.local.json` | Cấu hình IDE cục bộ, đã loại qua `.git/info/exclude` |
| `backend/.env`, `.venv/`, `node_modules/`, `frontend/dist/` | Secret, môi trường, artefact. Đã xác nhận không được track |

---

## 2. Xử lý lỗi BUG-01 … BUG-08

### BUG-01 (High) – Trạng thái thanh toán REFUNDED khi không có hoàn tiền → **PASS**

- **Trước:** STAFF `PATCH /payments/{id}/status {"status":"REFUNDED"}` → 200. Thanh toán bị đánh dấu đã hoàn tiền dù không có bản ghi refund nào.
- **Nguyên nhân:** `PaymentStatusUpdate` không chặn các trạng thái do workflow refund sinh ra. `PaymentCreate` đã chặn từ trước.
- **File:**
  - `backend/app/schemas/payment.py`;
  - `backend/tests/api/test_payments.py`;
  - `backend/tests/api/test_refunds.py`.
- **Sửa:** thêm helper `_reject_refund_derived` dùng chung cho cả tạo và PATCH. Đặt `PARTIALLY_REFUNDED`/`REFUNDED` thủ công (mọi kiểu chữ hoa/thường, có khoảng trắng) → 422. Hai trạng thái này chỉ do workflow refund ghi (refund SUCCEEDED).
- **Cố ý không đổi:** test cũ `test_payment_status_recalculated_only_from_succeeded` cho phép PATCH trạng thái đang là REFUNDED về một trạng thái vận hành khác (ví dụ SETTLED). Đây là hành vi đã được thiết kế, nên tôi giữ nguyên và đưa vào câu hỏi cho chủ dự án (mục 5).
- **Test:**
  - Test cũ `test_create_rejects_refund_derived_status` có một bước PATCH REFUNDED → 200. Bước này được sửa thành 422, đúng theo yêu cầu đã duyệt.
  - Test mới `test_refunded_payment_status_requires_a_refund_record` kiểm tra:
    - PATCH trực tiếp → 422;
    - SETTLED vẫn được phép;
    - refund bị từ chối không làm đổi trạng thái;
    - hoàn một phần 400 → PARTIALLY_REFUNDED;
    - hoàn vượt mức → 409;
    - hoàn phần còn lại → REFUNDED (đã hoàn 1000, còn 0);
    - thêm 0.01 → 409;
    - tổng SUCCEEDED trong DB = 1000.
- **Kết quả:** test payment + refund 24 passed, toàn bộ 299 passed. E2E trên stack test: PATCH REFUNDED khi không có refund → **422**. Frontend không có thao tác PATCH status, form tạo đã chặn REFUNDED, nên không cần sửa.
- **Commit:** `eecd262`

### BUG-02 (Medium) – Hồ sơ tài xế gắn với user không phải DRIVER → **NOT FIXED (BLOCKED – chờ quyết định nghiệp vụ)**

- **Đính chính mô tả:** TASK 18 mô tả lỗi là "STAFF có thể tạo tài xế". Điều này **không đúng**:
  - STAFF gọi `POST /drivers` → **403**, vì endpoint chỉ cho ADMIN (`drivers.py`, `require_roles("ADMIN")`).
  - Lỗi thật là: **ADMIN** tạo được hồ sơ Driver cho một user có role **STAFF**. `services/driver.py` không kiểm tra `user.role`.
  - Đã kiểm lại ngày 2026-12-17: "driver profile linked to STAFF user exists: true".
- **Vì sao chưa sửa:**
  - D-14 (cấp phát user và RBAC) còn OPEN.
  - Chưa rõ một người có được vừa là nhân viên điều hành vừa lái xe hay không.
  - Theo yêu cầu, tôi không tự quyết.
- **Các phương án cần chủ dự án chọn:**
  - **A – Chỉ user role DRIVER mới có hồ sơ tài xế.** Tạo hồ sơ cho user khác role → 409/422. Muốn một nhân viên lái xe thì phải tạo tài khoản DRIVER riêng.
  - **B – Cho phép ADMIN và STAFF có hồ sơ tài xế** (nhân viên kiêm lái xe). Vẫn chặn CUSTOMER. Cần quyết thêm: user STAFF có hồ sơ tài xế thì có được vào `/driver/trips` không, vì hiện cổng tài xế chỉ cho role DRIVER.
  - Trong cả hai phương án cần quyết tiếp: xử lý thế nào các hồ sơ không hợp lệ đã có trong DB (giữ, vô hiệu, hay báo cáo).

### BUG-03 (Low, bảo mật) – AI trả 503 trước khi xác thực → **PASS**

- **Trước:** khi server thiếu `AI_API_KEY`, gọi `POST /ai/parse-booking` không cần token vẫn nhận 503 kèm thông tin cấu hình. Như vậy người chưa đăng nhập biết được tình trạng cấu hình nội bộ.
- **Nguyên nhân:** FastAPI giải quyết dependency theo thứ tự tham số. `llm: LLMClient = Depends(get_llm_client)` đứng trước `require_roles`.
- **File:**
  - `backend/app/api/v1/endpoints/ai.py`;
  - `backend/tests/api/test_ai.py`.
- **Sửa:** đặt `require_roles(*AI_ROLES)` trước `get_llm_client`, kèm chú thích lý do.
- **Test:** `test_ai_auth_is_checked_before_provider_configuration`, với key = None:
  - không token / token sai / body sai mà không có token → 401;
  - DRIVER, CUSTOMER → 403;
  - STAFF, ADMIN → 503;
  - chuỗi `AI_API_KEY` không xuất hiện trong phản hồi 401/403.
  - Test này fail trên code cũ (503 != 401).
- **Kết quả:** toàn bộ 300 passed. Ma trận E2E: ANON, BAD và DRIVER chuyển từ FAIL sang **PASS**.
- **Commit:** `e8737fc`

### BUG-04 (Low) – Biển số trùng trả 400 → **PASS**

- **Trước:**
  - Tạo hoặc đổi xe sang biển số đã tồn tại → 400.
  - Hai request đồng thời có thể cùng vượt qua bước kiểm tra trước, rồi rơi vào `IntegrityError` không được xử lý (500).
- **File:**
  - `backend/app/services/vehicle.py`;
  - `backend/tests/api/test_vehicles.py`;
  - `backend/tests/integration/test_backend_integration.py`;
  - `docs/API_INTEGRATION_CONTRACT.md`.
- **Sửa:**
  - Trùng biển → **409** với nội dung lỗi giữ nguyên ("License plate already exists").
  - Ghi DB được bọc trong `_save`: unique index `ix_vehicles_license_plate` là lớp chặn cuối (`IntegrityError` → rollback → 409).
  - Các lỗi 400 khác (số ghế, trạng thái không hợp lệ) giữ nguyên.
- **Test mới:**
  - trùng biển với biến thể chữ thường hoặc có khoảng trắng → 409;
  - cập nhật xe mà giữ nguyên biển của chính nó → 200;
  - đổi biển sang biển của xe khác → 409;
  - bỏ qua bước kiểm tra trước (monkeypatch) → 409 nhờ unique index;
  - **2 request tạo đồng thời** (Barrier + ThreadPool) → `[201, 409]`, đúng 1 dòng trong DB.
  - Cả 3 test mới fail trên code cũ.
  - Test integration cũ mong đợi 400 cho biển trùng: đổi thành 409 theo yêu cầu đã duyệt. Dòng kiểm tra trạng thái không hợp lệ → 400 vẫn giữ nguyên.
- **Kết quả:** toàn bộ 303 passed. Frontend đã hiển thị 409 là "Dữ liệu bị xung đột hoặc đã tồn tại", không cần sửa.
- **Commit:** `4945e6a`

### BUG-05 (Low) – Giá booking trả về dạng số thực → **PASS**

- **Trước:** `BookingResponse.quoted_price/confirmed_price: Optional[float]`, endpoint ép kiểu `float(...)`. Trong khi đó payments/refunds trả chuỗi Decimal.
- **File:**
  - `backend/app/schemas/booking.py`;
  - `backend/app/api/v1/endpoints/bookings.py`;
  - `backend/tests/api/test_bookings.py`;
  - `frontend/src/services/bookings.ts`;
  - `frontend/src/types/index.ts`;
  - `frontend/src/pages/admin/BookingsPage.tsx`;
  - `frontend/src/lib/mock-data.ts`;
  - `docs/API_INTEGRATION_CONTRACT.md`.
- **Sửa backend:** trả giá trị `numeric(12,2)` dưới dạng chuỗi Decimal (`"1234567.89"`). Request vẫn nhận chuỗi hoặc số. Không đổi schema, không đổi dữ liệu có sẵn.
- **Sửa frontend:**
  - Giá là chuỗi xuyên suốt: wire → model → form → payload.
  - Không còn `Number(...)` trên giá.
  - Hiển thị bằng `formatMoney`, hàm định dạng trực tiếp trên chuỗi, không qua float.
  - Phát hiện thay đổi trong form bằng so sánh chuỗi đã chuẩn hóa (`"5"`, `"5.0"` và `"5.00"` được coi là bằng nhau).
  - Literal trong `mockBookings` (không ai dùng) được đổi sang chuỗi, chỉ để giữ type hợp lệ.
- **Test:**
  - 3 assertion cũ mong đợi float (`5000000.0`, …) được đổi sang chuỗi Decimal theo hợp đồng mới.
  - Test mới `test_booking_prices_are_exact_decimal_strings`: `1234567.89` đi qua create, detail, list, update (`9999999999.99` – giá trị lớn nhất của cột), patch status, và đối chiếu giá trị lưu trong DB.
  - Cả 3 test liên quan fail trên code cũ.
- **E2E UI trên bản production (`t18_ui.mjs`), 9/9 PASS:**
  - danh sách hiển thị chính xác `1.234.567,89 ₫`;
  - form sửa giữ đúng `"1234567.89"`;
  - lưu khi không đổi gì → **không gửi PUT** ("Không có thay đổi nào để lưu");
  - sửa giá → PUT chỉ gửi `{"quoted_price":"7654321.01"}`;
  - đọc lại từ DB khớp chính xác.
- **Kết quả:** toàn bộ 304 passed, tsc 0, build 0.
- **Commit:** `1726e23`

### BUG-06 (Low, tài liệu) – D-08 lỗi thời → **PASS**

- **Trước:** `BUSINESS_DECISION_MATRIX.md` D-08 và mục §2 "Conflict prevention" ghi rằng không có kiểm tra trùng xe/tài xế. Thực tế `trip_guard` đã chặn bằng 409.
- **Sửa (ghi ngày 2026-12-17):**
  - D-08 hiển thị hai trạng thái: `EXISTING IMPLEMENTATION – VERIFIED` cho guard chống trùng, và `OPEN – BUSINESS DECISION REQUIRED` cho buffer, thời gian nghỉ, chặn khi bảo dưỡng, điều kiện bằng lái.
  - Ghi rõ quy tắc chồng lấn, khóa advisory, các file test, và những gì **chưa có**:
    - thời gian đệm/nghỉ;
    - chặn lịch khi xe đang bảo dưỡng;
    - kiểm tra trạng thái xe và bằng lái ở luồng thủ công (chỉ luồng AI confirm có);
    - exclusion constraint trong DB.
  - Không nâng quyết định nào lên `APPROVED`. Có thêm dòng change log.
- **Commit:** `1e94fd5`, sửa bằng chứng ở `70e9bbd`.
- **Chưa xử lý (ngoài phạm vi BUG-06):** cũng trong tài liệu này, §2 "Status validation" vẫn ghi trạng thái trip/schedule là chuỗi tự do. Thực tế `trip_guard.TRIP_STATUSES` đã giới hạn tập giá trị của trip. D-15 ghi schema AI là PROPOSED, trong khi AI confirm đã được làm ở TASK 17. Đề xuất cập nhật ở TASK 19.

### BUG-07 (Low) – Mock/dead code → **PARTIAL (phần chứng minh được đã xóa; phần có rủi ro UI giữ lại và báo cáo)**

- **Bằng chứng:**
  - Chỉ 5 dòng import `@/lib/mock-data`: `TRIP_STATUS_LABELS` (AIAssistantPage, TripsPage), `VEHICLE_STATUS_LABELS` (VehiclesPage), và `mockRoutes` cùng type `Route` (RoutesPage).
  - Không có `import()` động hay `import.meta.glob`.
  - Các tên trùng như `Customer`, `Trip`, `Payment` là type cùng tên trong `types/` hoặc `services/`, không lấy từ mock-data.
- **Đã làm:**
  - Chuyển 2 bảng nhãn thật sang `frontend/src/lib/status-labels.ts`; nội dung giống hệt từng byte (đã so bằng diff).
  - Xóa 12 mảng `mock*`, các interface đi kèm và 4 bảng nhãn không ai dùng.
  - `mock-data.ts` từ 814 dòng còn 90 dòng (chỉ giữ dữ liệu route cho prototype RoutesPage).
- **Không xóa (rủi ro UI/sản phẩm):**
  - `RoutesPage`, `ReportsPage`, `UsersPage`: chưa được gắn route (`/admin/routes`, `/admin/reports`, `/admin/users` hiển thị `DeferredPage`), nhưng là prototype của các màn hình tương lai F09, F64–F66 đã ghi trong `API_INTEGRATION_CONTRACT.md`.
  - `ai-draft-preview-card.tsx`: không được dùng, nhưng được mô tả trong `COMPONENT_LIBRARY.md` §3.5.
  - Xóa các file này là quyết định sản phẩm, cần chủ dự án hoặc bên frontend (Antigravity) đồng ý. Các file này không vào bundle production, nên giữ lại không ảnh hưởng hiệu năng.
- **Kết quả:** tsc 0, build 0. Bundle không đổi (627.12 kB, cùng hash), vì code mock vốn đã bị tree-shake.
- **Commit:** `e3ac72e`

### BUG-08 (Low) – Bundle 627 kB → **PASS**

- **Sửa:**
  - `frontend/src/routes/index.tsx`: 15 trang được tải bằng `React.lazy`, mỗi route có `Suspense` với fallback "Đang tải trang…" hiển thị bên trong layout.
  - Layout, `ProtectedRoute`, `NotFoundPage` vẫn tải ngay.
  - Không thêm dependency.

| Chỉ số | Trước | Sau |
| --- | --- | --- |
| Chunk entry | 627.12 kB (gzip 177.28 kB) | **336.18 kB (gzip 109.58 kB)**, giảm 46% |
| Cảnh báo > 500 kB | Có | **Không** |
| Chunk trang lớn nhất | – | FinancePage 45.07 kB |
| Số module | 1704 | 1705 |

- **Smoke test trên bản production** (vite preview `dist/` → backend test 8001):
  - crawl 38/38 route × role sạch, không trang nào kẹt ở fallback;
  - bấm link sidebar tải chunk `BookingsPage-*.js` (200) mà không reload trang, không có lỗi JS;
  - chunk BookingsPage chưa được tải trước khi điều hướng.
- **Giới hạn đã biết:** router chưa có `errorElement`. Nếu tải chunk thất bại (ví dụ người dùng giữ tab cũ sau khi deploy bản mới), trang lỗi mặc định của react-router sẽ hiện ra. Đề xuất xử lý ở TASK 19 (P2).
- **Commit:** `427a31f`

---

## 3. Kiểm thử hồi quy (Phase D, trên HEAD `427a31f`)

| Hạng mục | Kết quả | Bằng chứng |
| --- | --- | --- |
| Backend `compileall app` | **PASS** | exit 0 |
| Backend pytest (DB test) | **PASS** – 304 passed, 0 failed | 298 ở baseline, +6 test mới. Guard: chạy không có URL hoặc dùng URL dev → exit 4 (từ chối) |
| Frontend `tsc --noEmit` | **PASS** | exit 0 |
| Frontend `npm run build` | **PASS** | 1705 module, entry 336.18 kB |
| Crawl route × role trên bản production | **PASS** – 38/38 sạch | ADMIN 14, STAFF 10, DRIVER 2, CUSTOMER 5, ANON 7. Không có exception, console error, lỗi API ngoài mong đợi, hay alert |
| Auth + public (`auth_public_e2e.mjs`) | **PASS** – 11/11 | |
| Thanh toán và hoàn tiền (`refund_e2e.mjs`) | **PASS** – 33/33 | |
| Ma trận RBAC + workflow (`t17_api.mjs`) | **PARTIAL** – 35 PASS, 5 FAIL (TASK 17: 31 PASS / 9 FAIL) | 4 mục FAIL→PASS nhờ BUG-03/BUG-04. 5 FAIL còn lại giống TASK 17, xem bên dưới |
| Lượt bổ sung (payload hợp lệ) | **PASS** | price rule 201 / vô hiệu 200 / STAFF sửa 403; incident (DRIVER, STAFF) 201; BUG-01 → 422; BUG-03 → 401; BUG-04 → 409; BUG-05 → `"1234567.89"` |
| UI TASK 18 (`t18_ui.mjs`) | **PASS** – 9/9 | Mục BUG-05 và BUG-08 |
| Gemini thật (`parse-booking`) | **BLOCKED** | Chưa được phép gọi API có phí. Thiếu key → 503, không trả kết quả giả |
| Đăng nhập 3 tài khoản demo (DB dev) | **BLOCKED** | Không có mật khẩu, không đoán. Chủ dự án cần tự đăng nhập |

**5 FAIL còn lại trong `t17_api.mjs`, không phải hồi quy:**

1. "ADMIN writes reach validation (422)": `parse-booking` trả 503 do server test chủ ý không có AI key. Script giả định 422; hành vi này đúng.
2. W2: hồ sơ tài xế cho user không phải DRIVER → BUG-02 (BLOCKED).
3. W3: số điện thoại khách trùng được chấp nhận → chưa có quy tắc nghiệp vụ.
4. và 5. W6 price rule 422: payload của script gửi cả `vehicle_type` lẫn `seat_capacity` (lỗi script). Với payload hợp lệ thì 201 và vô hiệu hóa được.

**Các workflow theo yêu cầu Phase D:**

| Workflow | Kết quả |
| --- | --- |
| Đăng nhập | PASS |
| Xe | PASS |
| Khách hàng | PASS |
| Đặt xe | PASS |
| Chuyến xe / lịch | PASS (409 khi trùng giờ) |
| Quy tắc giá | PASS (CRUD; công thức giá chưa có – D-06) |
| Thanh toán | PASS |
| Hoàn tiền | PASS |
| Sự cố | PASS (DRIVER và STAFF tạo được; DRIVER không xem được danh sách – 403, theo thiết kế hiện tại) |
| Bảo dưỡng | PASS (tạo và xem; xếp lịch trong thời gian bảo dưỡng vẫn được chấp nhận – D-08 OPEN) |

**Toàn vẹn môi trường:**

- Snapshot DB dev trước/sau: **giống hệt**.
- DB test sau khi dọn dữ liệu E2E: **về đúng baseline**.
- Backend 8001 và preview 3100 do tôi khởi động đã được dừng.
- Server của người dùng (backend 8000, frontend 3000) và AURA (8010) không bị đụng tới.
- Graphify graph đã làm mới, khớp commit `427a31fe`.

---

## 4. Bảo mật và toàn vẹn dữ liệu

| Hạng mục | Kết quả |
| --- | --- |
| Secret trong các commit TASK 18 | Không có. Chỉ stage đúng danh sách file. `.env` không được track |
| Quét lịch sử git (mọi nhánh) | Không có Google API key, `sk-…`, GitHub token, private key. File giống `.env` từng commit chỉ gồm `backend/.env.example` và `frontend/.env.example` |
| Chuỗi kết nối DB trong lịch sử | 2 commit (`cd70226`, `b755e82`) chỉ chứa **placeholder** (`postgres`, `USER:PASSWORD`). Đã đối chiếu tự động: **không** trùng mật khẩu thật trong `backend/.env`. `SECRET_KEY` mẫu trong `.env.example` cũng khác giá trị thật. Không giá trị nào được in ra |
| Toàn vẹn tài chính | BUG-01 đã đóng: REFUNDED/PARTIALLY_REFUNDED chỉ do workflow refund ghi. Tiền ở booking/payment/refund đều là chuỗi Decimal; frontend không dùng float |
| Toàn vẹn biển số | Unique index là lớp chặn cuối, test đồng thời đạt |
| Xác thực trước cấu hình | BUG-03 đã đóng |
| `npm audit` (chạy 2026-12-17) | **5 lỗ hổng: 1 critical, 1 high, 3 moderate**. Chi tiết bên dưới |

**Chi tiết `npm audit`:**

- **vite ≤ 6.4.5 (critical, trực tiếp):** path traversal trong dev server và lộ NTLM hash qua `launch-editor` trên Windows. Đi kèm **esbuild ≤ 0.24.2** (moderate): web khác có thể đọc response của dev server.
  - Chỉ ảnh hưởng **dev server**, không ảnh hưởng bản build tĩnh.
  - **Lưu ý:** dev server frontend hiện lắng nghe trên `0.0.0.0:3000`, tức là mở ra cả mạng LAN. Nên chạy trên `127.0.0.1` cho đến khi nâng cấp.
  - Bản sửa là vite 8.x (nâng cấp major).
- **react-router ≤ 7.18.2 (high, transitive) / react-router-dom (moderate):** open redirect qua dấu `\` trong `<Link>`/`useNavigate`.
  - Tham số `?redirect=` của trang login đã được lọc: phải bắt đầu bằng `/`, không được bắt đầu bằng `//`, và phải có tiền tố `/admin` hoặc `/driver` theo role. Vì vậy rủi ro thực tế với luồng này là thấp.
  - Bản sửa là react-router-dom 7.x (nâng cấp major).
- **semver (moderate):** ReDoS, chỉ trong công cụ build.
- Theo quy tắc "không cài/nâng cấp package khi chưa được duyệt", **chưa sửa** các lỗ hổng này. Đề xuất ở TASK 19 P0.

**Các vấn đề còn mở từ TASK 17:**

- Không có audit log (D-16).
- Login không có rate limit.

---

## 5. Các điểm chặn còn lại

| # | Điểm chặn | Loại | Cần ai |
| --- | --- | --- | --- |
| 1 | BUG-02: chọn phương án A hoặc B cho hồ sơ tài xế (mục 2) | Quyết định nghiệp vụ (D-14) | Chủ dự án |
| 2 | Có cho phép PATCH thanh toán đang REFUNDED/PARTIALLY_REFUNDED về một trạng thái vận hành (ví dụ SETTLED) không? Hiện được phép theo test đã thiết kế | Quyết định nghiệp vụ (D-11) | Chủ dự án |
| 3 | Xóa `RoutesPage`/`ReportsPage`/`UsersPage`/`ai-draft-preview-card` hay giữ làm prototype | Quyết định sản phẩm và UI | Chủ dự án / Antigravity |
| 4 | Nâng cấp vite 8 và react-router 7 (major) | Duyệt dependency | Chủ dự án |
| 5 | Gọi thử Gemini thật | Cho phép chi phí API | Chủ dự án |
| 6 | Đăng nhập 3 tài khoản demo trên DB dev | Môi trường (mật khẩu) | Chủ dự án |
| 7 | Các quyết định nghiệp vụ OPEN ở mục 7 | Quyết định nghiệp vụ | Chủ dự án |

---

## 6. Mức sẵn sàng phát hành

**READY FOR CONTROLLED DEMO**

**Lý do giữ nguyên mức của TASK 17, không nâng lên:**

- Lỗi High duy nhất (BUG-01) đã đóng, các lỗi Low đã sửa, hồi quy sạch. Tuy vậy, quy tắc là không nâng mức chỉ vì test đạt.
- Vận hành thật vẫn bị chặn bởi:
  - quyết định nghiệp vụ chưa có: giá (D-06), luồng trạng thái (D-10), hủy và hoàn tiền (D-11), quyền tài xế và BUG-02 (D-14), audit (D-16);
  - không có cổng thanh toán thật và không có mã đơn (D-05);
  - lỗ hổng dependency cần nâng cấp major;
  - Gemini thật và đăng nhập tài khoản demo chưa được kiểm.

**Lý do không hạ xuống NOT READY:** không còn lỗi critical hay High nào trong code ứng dụng. Lỗ hổng critical nằm ở dev server của vite, không có trong bản build.

---

## 7. Cổng quyết định nghiệp vụ (Phase C)

Phần này **không** tự đặt ra quy tắc nào. Trạng thái lấy từ `docs/BUSINESS_DECISION_MATRIX.md` ngày 2026-12-17.

### 7.1 Đã quyết định

| ID | Nội dung | Ghi chú |
| --- | --- | --- |
| D-01 | CORS | APPROVED |
| D-02 | `SECRET_KEY` production từ môi trường | APPROVED |
| D-09 | Múi giờ nghiệp vụ | APPROVED |
| D-12 | Ưu tiên vô hiệu hóa hơn xóa | APPROVED nguyên tắc; chính sách cụ thể còn OPEN |
| D-14 | RBAC theo role | APPROVED nguyên tắc; đăng ký khách hàng và BUG-02 còn OPEN |
| D-15 | AI chỉ đề xuất, người duyệt mới ghi | APPROVED nguyên tắc an toàn (AGENTS.md §5); đã thực thi ở `/ai/confirm` |
| D-16 | Có audit log | APPROVED nguyên tắc; thời hạn lưu và quyền truy cập còn OPEN; chưa làm |
| D-08 (một phần) | Chặn trùng giờ xe/tài xế | Đã có code (AGENTS.md §5) |

### 7.2 Còn thiếu (không được tự quyết)

| Chủ đề | ID | Câu hỏi cần trả lời |
| --- | --- | --- |
| Công thức giá | D-06 | Cách tính (khoảng cách, thời gian, tuyến cố định?), phụ phí, thuế, làm tròn. `rule_payload` hiện chưa có ý nghĩa xác định |
| Mã đơn | D-05 | Định dạng và cách hiển thị (nguyên tắc: không đoán được, không tuần tự) |
| Luồng hủy đơn | D-10/D-11 | Ai được hủy, đến khi nào, ảnh hưởng tới trip/lịch/thanh toán |
| Chính sách hoàn tiền / đặt cọc | D-11 | Tỷ lệ hoàn theo thời điểm hủy, có đặt cọc không; PATCH thanh toán đã hoàn (mục 5 #2) |
| Chuyển trạng thái trip | D-10 | Ma trận chuyển trạng thái, đường phục hồi từ INCIDENT; hiện chỉ giới hạn tập giá trị |
| Quyền tài xế | D-14 | BUG-02 (A/B); tài xế có được cập nhật trạng thái trip và xem danh sách sự cố không |
| Cổng thanh toán | – | Nhà cung cấp, luồng xác nhận. AI không bao giờ được phép duyệt thanh toán |
| Thời hạn lưu audit | D-16 | Thời gian lưu, ai được xem, nội dung ghi |
| Buffer, nghỉ, bảo dưỡng | D-08 | Thời gian đệm, nghỉ tài xế, chặn lịch khi bảo dưỡng, kiểm tra bằng lái và trạng thái xe ở luồng thủ công |
| SĐT khách trùng | – | Có cho phép trùng không |
| Đặt xe/tra cứu không tài khoản | D-03/D-04 | Xác minh danh tính, chống lạm dụng |
| Số trip mỗi booking | D-07 | 1 booking = 1 trip hay nhiều |

### 7.3 Thứ tự đề xuất cho TASK 19

1. **D-14 + BUG-02:** nhỏ, chặn một lỗi đã biết.
2. **D-10:** trạng thái và luồng chuyển; là nền cho hủy đơn và quyền tài xế.
3. **D-11:** hủy, đặt cọc, hoàn tiền (phụ thuộc D-10), kèm câu hỏi PATCH thanh toán đã hoàn.
4. **D-06:** công thức giá; cần trước khi tự báo giá.
5. **D-05:** mã đơn; cần trước tra cứu không tài khoản (D-04).
6. **D-08 phần còn lại:** buffer, nghỉ, bảo dưỡng, điều kiện bằng lái.
7. **D-16:** thời hạn lưu audit, để có thể làm audit log.
8. **Cổng thanh toán:** sau khi D-11 đã chốt.

---

## 8. Lộ trình TASK 19 (Phase G – chỉ đề xuất, chưa làm)

### P0 – bắt buộc trước khi vận hành thật

- Chạy dev server trên `127.0.0.1` ngay; xin duyệt và nâng cấp vite 8.x, react-router-dom 7.x (major), sau đó chạy lại toàn bộ hồi quy.
- Thực hiện BUG-02 theo phương án được chọn, kèm test và cách xử lý dữ liệu hiện có.
- Chủ dự án tự đăng nhập 3 tài khoản demo trên DB dev.
- Kiểm Gemini thật một lần với hạn mức chi phí được duyệt.
- Rate limit cho login.
- Audit log cho thao tác tiền và trạng thái (sau D-16).

### P1 – chức năng nghiệp vụ (sau từng quyết định)

- Máy trạng thái booking/trip và luồng hủy (D-10, D-11).
- Hoàn tiền và đặt cọc theo chính sách (D-11).
- Báo giá theo công thức đã duyệt (D-06), mã đơn (D-05), tra cứu không tài khoản (D-04).
- Phần còn lại của D-08: buffer, nghỉ tài xế, chặn bảo dưỡng; kiểm tra trạng thái xe và bằng lái ở luồng thủ công.
- Quyền tài xế: cập nhật trạng thái trip, xem sự cố (D-14).
- Tích hợp cổng thanh toán.

### P2 – chất lượng

- `errorElement` cho router (lỗi tải chunk sau khi deploy), cân nhắc gộp các chunk icon nhỏ.
- Cập nhật phần tài liệu còn lỗi thời: §2 "Status validation" và D-15 trong `BUSINESS_DECISION_MATRIX.md`.
- Quyết định giữ hay xóa các prototype còn lại (mục 5 #3).
- Thêm `<h1>` cho trang tài xế (a11y; đã thiếu từ trước, không phải hồi quy).
- Viết các script E2E thành bộ test có trong repo, với payload đúng cho price rule và incident.
