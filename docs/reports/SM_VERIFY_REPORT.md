# SM-VERIFY: báo cáo kiểm tra Social Mobility

Thời gian kiểm tra: 27/12 đến 28/12/2026. Commit được kiểm tra: `89e9342` cộng các sửa đổi chưa commit ở mục F.

Cập nhật 28/12: đã sửa SMV-3 và SMV-4, ghi nhận SMV-6. Bằng chứng mới ở mục H và I. Mục A đến E giữ nguyên kết quả của lần kiểm tra đầu.

**Kết luận: PASS WITH WARNINGS.** Không có lỗi P0, P1, P2. Tìm thấy 6 vấn đề P3: 4 đã sửa, 2 còn mở (SMV-5, SMV-6).

## A. Git

| Mục | Giá trị |
|---|---|
| Nhánh | `feature/social-mobility-expansion` |
| HEAD | `89e9342afbbe914190a53aa26ded531079cde681`, trùng với remote |
| Remote | `https://github.com/MrTTrung/BusMaster-AI.git` |
| So với `integration/full-product` | 117 file, +6958 / −55 dòng |
| Trước khi kiểm tra | Không có thay đổi trên file đã theo dõi. File chưa theo dõi (`.agent/`, `.agents/`, ảnh trong `docs/audit/`) được giữ nguyên |
| Sau khi kiểm tra | 5 file sửa và báo cáo này, chưa commit |

Commit gần nhất: `89e9342`, `4391877`, `3310af1`, `da6a31a`, `6c2df8b`, `69f651b`, `3c1dde6`, `6df9b08`. Không push, không PR, không merge.

## B. Backend

Toàn bộ test chạy trên database tạm, bằng role runtime (không phải superuser, không BYPASSRLS).

| Lượt | Passed | Failed | Skipped |
|---|---|---|---|
| 1. Mã gốc `89e9342` | 850 | 0 | 0 |
| 2. Sau khi sửa SMV-1, chạy lúc nửa đêm | 849 | 2 | 0 |
| 3. Cuối cùng | **851** | **0** | **0** |

- **Test lỗi trong báo cáo trước** (`test_history_only_grows_and_overdue_trips_are_completed`): khi đó sai do gọi bảng `invoices` không tồn tại. Lỗi này đã hết ở lượt 1.
- **Hai test lỗi ở lượt 2:** test phụ thuộc giờ chạy, xem SMV-2.

**Migration `b2d4f6a8c0e2`:** upgrade, downgrade về `d3e5f7a9b1c4` (6 bảng social biến mất), upgrade lại. Schema trước và sau giống hệt nhau. Chỉ có một head.

**RLS:** mọi bảng có `organization_id` đều bật RLS, FORCE RLS và có policy, gồm 6 bảng social.

**API `/api/v1/social`:**

| Nội dung | Kết quả |
|---|---|
| 401: khách chưa đăng nhập, token sai, token bị sửa | PASS |
| 403: CUSTOMER, DRIVER đọc hàng chờ; STAFF ẩn, hiện lại, bỏ qua báo cáo | PASS |
| 404: không tồn tại, hoặc thuộc công ty hay người khác | PASS |
| 409: bình luận trùng, báo cáo hai lần, ẩn hai lần, trả lời bình luận đã ẩn, đặt vé demo | PASS |
| 422: kiểu, độ dài, giới hạn trang, JSON hỏng | PASS sau khi sửa SMV-1, trừ SMV-3 |
| 400 | Không có endpoint social nào dùng mã này; dữ liệu sai trả 422 |
| 429: tối đa 10 bình luận trong 300 giây | PASS |
| Phân trang: mỗi chuyến xuất hiện đúng một lần, trang quá cuối thì rỗng | PASS |
| Bấm thích, lưu 8 lần cùng lúc | PASS, chỉ thêm một dòng |
| Gửi `company_id`, `organization_id` trong request | PASS, bị bỏ qua |
| Dữ liệu công khai không có tọa độ, biển số, email, điện thoại, ID cá nhân | PASS |

Trạng thái GPS không kèm tọa độ được kiểm chứng bằng test tự động. Không thử với GPS thật trên staging, vì staging demo không có và không được tạo GPS giả.

## C. Frontend

Không sửa file frontend nào.

| Kiểm tra | Kết quả |
|---|---|
| Test | 20 file, 86/86 PASS |
| TypeScript | Không lỗi |
| Production build | Thành công |
| Lint | Dự án không có cấu hình lint |
| Dữ liệu giả trong mã social | Không có; thẻ trên bảng tin khớp câu trả lời của API theo từng bộ lọc |

**Responsive** (1440, 768, 390 px, không tràn ngang): bảng tin, chi tiết chuyến, trang nhà xe, danh sách nhà xe, thành viên, thông báo, hoạt động của tôi, kiểm duyệt, chuyến của tài xế.

**Trạng thái:** đang tải, trống, lỗi và thử lại, không tìm thấy, chưa đăng nhập, không có quyền: PASS.

Chỉ thử trên Chrome headless; chưa thử Firefox, Safari hay điện thoại thật.

## D. Staging E2E

Script `tests/e2e/staging/social_demo_api.py` có thao tác bỏ thích, bỏ lưu, bỏ theo dõi trên dữ liệu có sẵn, nên **không chạy trên staging**. Thay vào đó:

- **Staging thật** (`ai_smart_bus_staging`, công ty `demo-busmaster`): chỉ các bước không đổi dữ liệu.
- **Bản sao tạm của staging:** các luồng ghi và xóa. Bản sao đã bị xóa sau khi kiểm tra.

| Bộ kiểm tra | Nơi chạy | Kết quả |
|---|---|---|
| API | Staging (image cũ) | 83/86; 3 mục lỗi là SMV-1 |
| API, sau khi sửa | Bản sao | 112/113; mục lỗi là SMV-3 |
| Trình duyệt, khách | Staging | 33/33 |
| Trình duyệt, bốn vai trò | Staging | 24/24 |
| Trình duyệt, tương tác | Bản sao | 15/15 |

| Luồng | Kết quả |
|---|---|
| Đăng nhập ADMIN, STAFF, DRIVER, CUSTOMER | PASS |
| Bảng tin; bộ lọc Tất cả, Đang hoạt động, Sắp khởi hành, Đã hoàn thành; chi tiết chuyến | PASS |
| Thích, lưu, chia sẻ, bình luận, trả lời, báo cáo, theo dõi | PASS (bản sao) |
| Thông báo khi có trả lời, mở liên kết, đánh dấu đã đọc | PASS (bản sao) |
| ADMIN ẩn bình luận kèm lý do, tác giả thấy lý do | PASS (bản sao) |
| STAFF chỉ thấy báo cáo và chuyến của chi nhánh mình | PASS |
| DRIVER chỉ thấy chuyến được phân công | PASS |
| Không ghi được vào công ty khác; không đọc được công ty ngoài mạng demo | PASS |
| GPS thật của tài xế | BLOCKED: không có thiết bị, không được giả lập |

Các công ty trong mạng demo được đọc chéo nội dung công khai của nhau. Đây là thiết kế đã ghi trong `SOCIAL_DEMO.md` §6, không phải rò rỉ.

## E. Toàn vẹn dữ liệu

So từng dòng trên staging trước và sau: **0 dòng mất, 0 dòng đổi**. Phần thêm duy nhất là 11 dòng nhật ký đăng nhập.

| Bảng (các công ty demo) | Trước | Sau |
|---|---|---|
| Chuyến / điểm dừng / vé | 125 / 416 / 215 | 125 / 416 / 215 |
| Thích / lưu / bình luận | 287 / 61 / 143 | 287 / 61 / 143 |
| Báo cáo / theo dõi / bookmark | 16 / 52 / 7 | 16 / 52 / 7 |
| Thông báo / đánh giá / bài viết | 209 / 144 / 41 | 209 / 144 / 41 |
| Người dùng / xe / tài xế | 127 / 49 / 40 | 127 / 49 / 40 |

- Công ty `default`: số dòng của mọi bảng không đổi.
- Không có GPS demo. Staging có 9 dòng GPS, đều thuộc `default`, nhận ngày 25/12.
- Không chạy `activity`, `seed`, `reset`. `demo-activity` vẫn tắt.
- Không kết nối database thật `ai_smart_bus`.
- Container G2 vẫn dừng; mã kiểm tra của hai backup G2 vẫn khớp; ba backup staging còn nguyên.

## F. Vấn đề

P0, P1, P2: không có.

### SMV-1 (P3, đã sửa): đầu vào bất thường trả 500

- **Tái hiện:** gửi bình luận, lý do ẩn, ghi chú báo cáo hoặc `vehicle_type` có ký tự NUL; hoặc `skip=10^30`. Khách chưa đăng nhập cũng gây ra được.
- **Nguyên nhân:** API không chặn trước khi chuyển xuống PostgreSQL. Không lộ dữ liệu, không ghi sai.
- **Sửa:** trả 422; `skip` tối đa 1.000.000. File: `schemas/social.py`, `endpoints/social.py`, hợp đồng API §19, thêm một test.
- **Còn lại:** staging vẫn chạy image cũ nên vẫn còn lỗi này cho đến khi build lại.

### SMV-2 (P3, đã sửa): hai test `demo_activity` phụ thuộc giờ chạy

- **Tái hiện:** chạy `test_demo_activity.py` quanh nửa đêm.
- **Nguyên nhân:** seed đặt chuyến theo giờ hiện tại, nên chuyến mà test cần có thể chưa tới giờ hoặc đã mở bán sẵn.
- **Ứng dụng không sai:** đã chạy ở 8 mốc giờ (0, 3, 6, 9, 12, 15, 18, 23 giờ), mỗi mốc 48 giờ mô phỏng, mọi ràng buộc đều đạt.
- **Sửa:** cố định giờ seed của test vào 12 giờ trưa kế tiếp. Không đổi khẳng định nào.

### SMV-3 (P3, đã sửa ngày 28/12): Unicode hỏng trả 500 trên toàn hệ thống

- **Tái hiện:** gửi JSON có `"\ud800"`, ví dụ tới `/auth/login` hoặc bình luận.
- **Nguyên nhân:** bộ xử lý lỗi 422 trong `core/errors.py` trả lại nguyên giá trị sai và không mã hóa được UTF-8.
- **Phạm vi thật rộng hơn ghi nhận ban đầu:** quét 88 endpoint nhận JSON, từ 78 đến 82 endpoint trả 500 tùy kiểu dữ liệu hỏng (Unicode hỏng, `NaN`, body nhị phân). Ký tự NUL cũng gây 500 ở 27 trên 152 lượt thử tham số tìm kiếm, và ở đăng ký.
- **Sửa ở `core/errors.py`:**
  - Phản hồi 422 thay phần không ghi được bằng ký tự thay thế; giá trị hợp lệ vẫn trả lại nguyên vẹn. JSON lồng quá sâu thì bỏ phần `input`.
  - Khi database từ chối ký tự NUL hoặc Unicode hỏng: trả `422 INVALID_TEXT`. Không trả và không ghi log nội dung người dùng gửi hay câu SQL.
  - Lỗi dữ liệu khác vẫn là 500 như trước, để không che lỗi thật.
- **Test:** 13 test mới cho đăng nhập, đăng ký, người dùng, chi nhánh, xe, booking, điểm dừng và social, gồm cả thứ tự kiểm tra quyền. Chạy trên `errors.py` cũ thì 10 test hỏng.

### SMV-4 (P3, đã xử lý ngày 28/12): báo cáo bình luận chưa có giới hạn tần suất

- **Vấn đề:** đặc tả yêu cầu giới hạn cho báo cáo, nhưng mã chỉ giới hạn bình luận. Hàng chờ kiểm duyệt chỉ tải 200 báo cáo mới nhất, nên một tài khoản báo cáo hàng loạt có thể đẩy báo cáo thật ra khỏi màn hình.
- **Quyết định:** chủ dự án duyệt phương án A ngày 28/12/2026. SOC-A5 trong `BUSINESS_DECISION_MATRIX.md` chuyển sang `APPROVED`.

| Mục | Đã triển khai |
|---|---|
| Giới hạn | 10 báo cáo trong 10 phút (cửa sổ trượt), theo tài khoản, đếm riêng với bình luận |
| Áp dụng | ADMIN, STAFF, DRIVER, CUSTOMER như nhau |
| Không tính | Báo cáo trùng (409), không hợp lệ (422), bình luận không tồn tại (404) |
| Khi vượt | `429 COMMENT_REPORT_RATE_LIMITED` kèm `Retry-After`; không lưu báo cáo; không khóa tài khoản |
| Đồng thời | Bộ đếm có khóa; khóa duy nhất trong database chặn báo cáo trùng trước khi tính hạn mức |
| Cấu hình | `SOCIAL_REPORT_MAX_PER_WINDOW=10`, `SOCIAL_REPORT_WINDOW_SECONDS=600` |

- **Giới hạn kỹ thuật:** bộ đếm nằm trong bộ nhớ như bộ đếm bình luận và đăng nhập. Khởi động lại backend thì về 0, và chỉ đúng khi chạy một worker như hiện nay. Không cần migration.
- **Test:** 9 test mới, gồm 24 báo cáo gửi đồng thời (đúng 10 được nhận).

### SMV-5 (P3, còn mở): bảng tin staging đang hiện chuyến đã quá giờ

- 32 chuyến của mạng demo đã qua giờ đến nhưng vẫn ở trạng thái chưa hoàn thành, ví dụ chuyến ngày 26/12 còn ghi "Đang hoạt động".
- **Nguyên nhân:** `demo-activity` tắt theo yêu cầu. Không phải lỗi mã.
- **Xử lý khi được phép:** chạy `activity` một lần, hoặc bật lịch.

### SMV-6 (P3, còn mở, ngoài phạm vi): lọc xe theo trạng thái sai trả 500

- **Tái hiện:** ADMIN mở `GET /vehicles/?status=abc`. Hỏng cả với chữ thường, không liên quan Unicode.
- **Nguyên nhân:** module Xe không kiểm tra giá trị `status` trước khi so với kiểu enum của database. Có từ trước nhánh Social Mobility.
- **Đề xuất:** kiểm tra theo danh sách trạng thái, trả 422. Cần phê duyệt vì thuộc module khác.

### Ghi nhận khác

- Trang web tải font từ Google Fonts. Việc này có từ trước nhánh Social Mobility.
- Database thật chưa có migration Social Mobility. Backend mới không được chạy với database đó trước khi backup và phê duyệt.

## G. Kết luận

**PASS WITH WARNINGS: đủ điều kiện đưa vào review PR**, với các sửa đổi SMV-1 đến SMV-4.

Trước khi trình diễn staging: build lại image để có SMV-1, SMV-3, SMV-4, và xử lý SMV-5. SMV-6 không chặn review.

## H. Regression ngày 28/12 (sau khi sửa SMV-3)

| Kiểm tra | Kết quả |
|---|---|
| Toàn bộ backend | **864 passed, 0 failed, 0 skipped** (851 cũ, 13 mới) |
| Frontend | 86/86; TypeScript không lỗi; production build thành công |
| API social, đăng nhập, phân quyền, cô lập, trên bản sao staging | **113/113** (trước đó 112/113); không có phản hồi 5xx |
| Quét mọi endpoint với dữ liệu hỏng | Không còn 500 do Unicode, NUL, `NaN`, nhị phân hay lồng sâu; không lộ stack trace hoặc SQL |

- Khi quét, 3 endpoint AI trả 503 vì môi trường test không có khóa AI; đó là hành vi đúng. Mục 500 duy nhất còn lại là SMV-6.
- Không chạy lại kiểm tra trình duyệt và migration, vì không có thay đổi ở frontend hay schema.
- Staging chỉ được đọc để tạo bản sao: 0 dòng mất, đổi hoặc thêm so với lần kiểm tra trước. Bản sao đã bị xóa.
- `demo-activity` vẫn tắt. Không kết nối database thật, không đụng G2 và backup.

## I. Regression sau khi thêm giới hạn báo cáo (28/12)

| Kiểm tra | Kết quả |
|---|---|
| Toàn bộ backend | **873 passed, 0 failed, 0 skipped** (864 cũ, 9 mới) |
| Test Unicode (SMV-3) | 13/13, nằm trong lượt trên |
| Test giới hạn báo cáo (SMV-4) | 9/9, nằm trong lượt trên |
| Frontend | 86/86; TypeScript không lỗi; production build thành công |
| API social, đăng nhập, phân quyền, cô lập, trên bản sao staging | 113/113; không có phản hồi 5xx |

- Không sửa khẳng định nào của test có sẵn trong lượt này.
- Staging thật không đổi dòng nào và vẫn chạy image cũ. Không migration, không deploy.
