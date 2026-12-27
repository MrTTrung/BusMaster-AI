# SM-PR: Báo cáo review Pull Request Social Mobility

Ngày: 28/12/2026. **Kết luận: READY WITH WARNINGS.** SMV-7 đã sửa (RESOLVED). Còn mở: SMV-8 (P3) và SMV-9, một lỗi tải cao có sẵn trên nhánh target, không do PR này gây ra.

Mục 1 đến 5, và các lượt chạy ghi `48cccd3`, mô tả nhánh trước bản sửa SMV-7. Bản sửa là commit kế tiếp, `fix(social): resolve demo network concurrency bottleneck`; kết quả của nó nằm ở mục SMV-7 và mục 11.

**Pull Request chưa được tạo:** máy không có GitHub CLI và không có công cụ GitHub nào được kết nối. Mục 13 có liên kết và nội dung để mở thủ công.

Cách ghi bằng chứng: **[Chạy]** đã kiểm tra thực tế ngày 28/12; **[Đọc mã]** suy luận từ code; **[Chưa xác minh]** chưa thể kiểm tra.

## 1. Git audit [Chạy]

| Mục | Kết quả |
|---|---|
| Nhánh hiện tại, HEAD | `feature/social-mobility-expansion`, `48cccd349b4928d0bb18d7d78e1be4f9b9d9a7de` |
| Remote source | Trùng local HEAD |
| Remote target | `a43c4dc1e42f9c1124ecb6257af0308f7f8e3c5d`, trùng nhánh local |
| Working tree | Không có thay đổi trên file đã theo dõi. `.agent/`, `.agents/`, ảnh trong `docs/audit/` vẫn untracked, không nằm trong PR |
| Lịch sử | Không rewrite, không commit mới, không push |

## 2. Source và target

`feature/social-mobility-expansion` → `integration/full-product`.

## 3. Merge base [Chạy]

`a43c4dc`, chính là HEAD của target. Source hơn 14 commit, kém 0. Vì vậy không thể có xung đột, và kết quả merge có nội dung đúng bằng source đã được kiểm thử.

## 4. Danh sách commit

| Commit | Nội dung |
|---|---|
| `35ad4a2` | Backend Social Mobility |
| `352a193` | Giao diện: bảng tin, trang chuyến, bình luận, theo dõi, thông báo, kiểm duyệt |
| `f9f8653` | Hợp đồng API mục 19, giả định, backlog, release notes |
| `6945515` | CLI seed demo, mạng demo chỉ đọc (local/staging) |
| `67678b2` | Giao diện demo, nhãn DEMO SIMULATION |
| `6df9b08` | Hướng dẫn demo, cấu hình staging |
| `3c1dde6` | Báo rõ khi thiếu migration thay vì lỗi 500 khó hiểu |
| `69f651b` | Trang tài xế, hình vẽ xe, liên kết sang đi chung |
| `6c2df8b` | Tài liệu demo-busmaster |
| `da6a31a` | Dữ liệu demo-busmaster, reset có phạm vi |
| `3310af1` | Hoạt động demo chỉ thêm lịch sử |
| `4391877` | Dịch vụ `demo-activity`, chỉ staging, mặc định tắt |
| `89e9342` | Tài liệu lịch sử demo và vòng đời chuyến |
| `48cccd3` | Sửa lỗi Unicode, giới hạn báo cáo SOC-A5, báo cáo SM-VERIFY |

## 5. File thay đổi

119 file: 77 thêm, 42 sửa, **0 xóa**. +7.478 / −58 dòng.

| Khu vực | File | Thêm / xóa |
|---|---|---|
| `backend/app` | 27 | +3.286 / −13 |
| `backend/alembic` | 1 | +156 |
| `backend/tests` | 9 | +1.155 / −4 |
| `frontend/src` | 25 | +1.870 / −38 |
| `frontend/public` (hình vẽ demo) | 42 | +42 |
| `docs` | 8 | +585 |
| `scripts`, `tests/e2e`, cấu hình | 7 | phần còn lại |

**Phạm vi:** ngoài Social Mobility, PR còn có công cụ demo và hai thay đổi dùng chung: xử lý lỗi trong `core/errors.py`, và kiểm tra schema lúc khởi động trong `core/startup.py`. Cả hai thuộc các commit đã được duyệt.

**Secret [Chạy]:** quét từng commit, không chỉ trạng thái cuối. Không khớp secret nào trong 14 giá trị đang dùng; không có mẫu khóa API, `.env`, dump, backup hay ảnh audit; không có email ngoài `example.com`. Hai số điện thoại tìm thấy là số giả bắt đầu bằng `0000`.

## 6. Backend review

| Hạng mục | Kết quả | Bằng chứng |
|---|---|---|
| Hợp đồng API | 194 thao tác cũ còn đủ. 35 thao tác mới đều nằm dưới `/social/` | [Chạy] so OpenAPI hai nhánh |
| Trường mới ở API cũ | Chỉ thêm: `operator` (Journal); `is_demo`, `avatar` (trang đội xe) | [Chạy] |
| Feed, trang chuyến, thích, bình luận, trả lời, lưu, theo dõi, thông báo, kiểm duyệt | Đạt | [Chạy] test và API trên bản sao staging |
| Chia sẻ | Chức năng phía trình duyệt, không có endpoint riêng | [Đọc mã] |
| Vai trò | ADMIN xử lý báo cáo; STAFF chỉ đọc hàng chờ của chi nhánh mình, chưa gán chi nhánh thì không thấy gì | [Chạy] |
| Bảng tin của STAFF, DRIVER | Thấy mọi chuyến của công ty, đúng bằng phần công khai, không có dữ liệu nội bộ | [Đọc mã] |
| Thông báo | Ghi cùng transaction với sự kiện thật | [Đọc mã] |
| Gửi trùng đồng thời | 8 lượt thích hoặc theo dõi cùng lúc: đều 200. 8 bình luận giống nhau: 1 được nhận, 7 bị từ chối 409 | [Chạy] |

Kiểm tra bình luận trùng dùng truy vấn, không có khóa trong database, nên về lý thuyết hai yêu cầu sát nhau vẫn có thể lọt. Phép thử không gặp trường hợp này.

### SOC-A5 [Chạy]

Đúng quyết định đã duyệt: 10 báo cáo / 10 phút / tài khoản, cả bốn vai trò, đếm riêng với bình luận. Báo cáo trùng, không hợp lệ hoặc bình luận không tồn tại không tính. Vượt giới hạn trả 429 kèm `Retry-After`, không lưu báo cáo, không khóa tài khoản.

### SMV-7 (P2): mạng DEMO làm backend treo. **RESOLVED**

**Nguyên nhân gốc [Chạy]:** deadlock do giữ rồi chờ, trong `backend/app/services/social/network.py`. Mỗi request giữ kết nối thứ nhất (tra công ty, đăng nhập), rồi `companies()` mở session thứ hai cho từng công ty demo. Khi 15 request giữ hết 15 kết nối của pool, tất cả chờ kết nối thứ hai mà không ai trả. Sau 30 giây pool hết hạn chờ và một phần request trả 500.

| Khả năng đã kiểm tra | Bằng chứng lúc treo |
|---|---|
| Pool, vòng đời request | 15/15 kết nối đang bị giữ; 15 luồng cùng đứng ở `companies()` chờ kết nối |
| Khóa hoặc transaction trong database | 0 khóa đang chờ. 15 phiên `idle in transaction`: database rảnh, ứng dụng không dùng |
| Event loop bị chặn, I/O đồng bộ trong hàm async | Không. Request không cần database vẫn được trả lời trong 2 ms; các endpoint này là hàm đồng bộ, chạy trên luồng riêng |
| Bộ mô phỏng, retry, tác vụ nền | Không liên quan. Bộ mô phỏng DEMO chỉ chạy trong trình duyệt; mã này không có retry hay tác vụ nền |
| Pool quá nhỏ | Không phải gốc. **Một** request với pool **một** kết nối tự khóa chính nó khi mạng DEMO bật, và đạt khi tắt |

**Cách sửa:** `companies()` tra xong danh sách thì đóng session của request, trả kết nối về pool, rồi mới đọc lần lượt từng công ty. Mỗi request chỉ giữ tối đa một kết nối. Không đổi timeout, kích thước pool, số worker, schema, hợp đồng API, RBAC hay RLS. Khi mạng DEMO tắt hoặc ở production, hàm trả về trước đoạn được sửa.

**File:** `backend/app/services/social/network.py`, `backend/tests/mobility/test_social_demo.py`.

**Regression tests (5 test mới):**

| Test | Mã cũ | Mã mới |
|---|---|---|
| Mọi endpoint đọc mạng DEMO (22 lượt gọi) với pool 1 kết nối; câu trả lời phải giống hệt pool thường; không rò kết nối, kể cả khi 404 | Hỏng cả 22 | Đạt |
| 20 request đồng thời, mạng DEMO bật, trộn feed, Journal và `/auth/me` | Hỏng, có 500 | Đạt |
| 40 request đồng thời, mạng DEMO bật | Hỏng, có 500 | Đạt |
| 20 và 40 request đồng thời, mạng DEMO tắt | Đạt | Đạt |

Các test đồng thời còn so từng dòng của 10 bảng demo trước và sau: không mất, không trùng, không đổi trạng thái chuyến, không phát sinh vị trí GPS.

**Đo tải [Chạy]:** một worker, bản sao staging tạm, máy phát triển. Các client bắt đầu cùng lúc; trộn bảng tin, Journal, đội xe và danh sách nhà xe. "Kết nối" là số kết nối cao nhất.

| Cấu hình | Client | Tổng | Lỗi | P50 | P95 | P99 | Kết nối |
|---|---|---|---|---|---|---|---|
| **Trước**, DEMO bật | 1 | 1 | 0 | 101 ms | | | 2 |
| **Trước**, DEMO bật | 10 | 10 | 0 | 457 ms | 506 ms | 506 ms | 15 |
| **Trước**, DEMO bật | 20 | 20 | **10 (50%)** | 30.375 ms | 30.575 ms | 30.575 ms | 15 |
| **Sau**, DEMO bật | 1 | 3 | 0 | 110 ms | 133 ms | 133 ms | 1 |
| **Sau**, DEMO bật | 5 | 15 | 0 | 192 ms | 289 ms | 289 ms | 5 |
| **Sau**, DEMO bật | 10 | 30 | 0 | 429 ms | 539 ms | 554 ms | 10 |
| **Sau**, DEMO bật | 20 | 200 | **0** | 939 ms | 1.505 ms | 1.651 ms | 15 |
| **Sau**, DEMO bật | 40 | 400 | **0** | 1.471 ms | 4.063 ms | 7.214 ms | 15 |
| Trước, DEMO tắt | 40 | 120 | 0 | 342 ms | 568 ms | 642 ms | 15 |
| Sau, DEMO tắt | 40 | 120 | 0 | 349 ms | 585 ms | 754 ms | 15 |

- Sau mỗi mức trong bảng, 0 kết nối còn bị giữ. CPU khoảng một nhân (104 đến 139%), RAM khoảng 180 MB, tương đương trước khi sửa.
- 50 client, DEMO bật: 300 request, 0 lỗi, P99 tới 9,3 giây. Mạng DEMO đọc 7 công ty lần lượt nên chậm hơn một công ty; đây là giới hạn còn lại.
- **80 client: không đạt**, cả khi mạng DEMO bật lẫn tắt. Nguyên nhân khác, xem SMV-9.

### SMV-9 (có từ trước, chưa sửa): backend treo khi khoảng 80 request đến cùng lúc

- **Không do PR này:** nhánh target `a43c4dc`, chưa có Social, cũng gặp khi gọi Journal và đội xe. Trong ba lượt đo, hai lượt có request trả 500 hoặc bị ngắt (80 client: 60/240; 120 client: 82/360), một lượt 80 client đạt hết.
- **Nguyên nhân [Chạy]:** backend có 40 luồng xử lý nhưng chỉ 15 kết nối database. Cả 40 luồng cùng chờ kết nối, trong khi 15 request đang giữ kết nối lại chờ luồng để chạy tiếp. Hệ thống tự hồi phục khi pool hết hạn chờ sau 30 giây.
- **Phạm vi:** `get_db` dùng chung cho toàn bộ API, kể cả production. Theo tính toán cần từ khoảng 55 request đồng thời (40 + 15); các mức 40 và 50 không gặp lỗi.
- **Mức độ:** đề nghị P1 trước khi mở production, vì khách chưa đăng nhập cũng gây ra được.
- **Đính chính:** bản trước của báo cáo ghi production và nhánh target chịu được 80 request. Phép đo đó gửi request lệch nhau nên không lộ lỗi; kết luận đó không còn đúng.
- **Hướng sửa cần duyệt riêng:** cho pool ít nhất bằng số luồng, hoặc giảm số luồng xuống bằng pool, kèm test. Chưa thử.

### SMV-8 (P3, mới, chưa sửa): sửa bình luận sau khi bị báo cáo

- **Vị trí:** `backend/app/services/social/interactions.py` dòng 204 và 249.
- **Vấn đề [Chạy]:** tác giả sửa bình luận đã bị báo cáo thì người kiểm duyệt chỉ thấy nội dung mới, không có dấu hiệu đã sửa. Nội dung vi phạm có thể được giấu đi. Việc sửa cũng không bị giới hạn tần suất (30 lần liên tiếp đều được nhận).
- **Cần quyết định:** liên quan SOC-A4 còn `PENDING APPROVAL`. Có thể lưu nội dung lúc bị báo cáo (cần migration), khóa sửa khi có báo cáo đang mở, hoặc hiện nhãn "đã sửa" cho người kiểm duyệt.

## 7. Frontend review

| Hạng mục | Kết quả | Bằng chứng |
|---|---|---|
| Route | Không bỏ route nào. Thêm 7 trang công khai hoặc cá nhân và `/admin/social` | [Đọc mã] |
| Menu quản trị | Giữ nguyên, thêm "Kiểm duyệt bình luận" | [Đọc mã] |
| Menu khách hàng | Các liên kết riêng chuyển xuống hàng thứ hai, không mất mục nào | [Đọc mã] |
| Trang chủ | Bảng tin nằm trên, phần giới thiệu cũ còn nguyên bên dưới | [Đọc mã] |
| Desktop, tablet, mobile | Không tràn ngang ở 1440, 768 và 390 px | [Chạy] |
| Trạng thái tải, rỗng, lỗi, chưa đăng nhập | Đạt | [Chạy] |
| Dữ liệu | Lấy từ API thật, không dùng mock ngoài test | [Đọc mã] |
| Hiển thị bình luận | Dạng văn bản, không chèn HTML | [Đọc mã] |

Trình duyệt: 73/73 mục đạt trên bản sao staging (34 khách, 24 theo vai trò, 15 thao tác ghi). Diễn biến cần biết khi đọc con số này:

- Lượt đầu hỏng do khởi động dev server sai thư mục.
- Lượt hai chạy ba trình duyệt cùng lúc và gặp SMV-7. Sau khi sửa SMV-7, chạy lại ba trình duyệt cùng lúc: 73/73 đạt, không có 5xx.
- Mục "đang tải" hỏng khi phép thử làm chậm toàn bộ file của dev server. Tôi đổi phép thử để chỉ làm chậm API, đúng thứ cần đo, và nó đạt. Mã ứng dụng không đổi.

## 8. Migration và RLS review

Migration `b2d4f6a8c0e2`, sau `d3e5f7a9b1c4`. Một head duy nhất, 21 migration cũ không bị sửa.

| Hạng mục | Kết quả [Chạy] |
|---|---|
| Upgrade / downgrade / upgrade, database test | Schema giống hệt |
| Upgrade / downgrade / upgrade, bản sao staging | 34 bảng ngoài Social: dữ liệu giống hệt từng dòng. Schema chỉ khác cách PostgreSQL viết lại 3 ràng buộc CHECK sau dump/restore, cùng ý nghĩa |
| Bảng mới | `operator_follows`, `social_trip_likes`, `social_trip_saves`, `social_comments`, `social_reports`, `notifications` |
| RLS | Cả 6 bảng bật FORCE RLS; đọc và ghi đều theo công ty hiện tại |
| Khóa ngoại | Khóa ghép theo công ty tới người dùng, chuyến và bình luận, nên không thể trỏ sang công ty khác |
| Khóa duy nhất | Một lượt thích, lưu, theo dõi hoặc báo cáo cho mỗi người và đối tượng |
| Cascade | Không có. ERP không xóa cứng người dùng hay chuyến, nên khóa ngoại mới không chặn thao tác cũ nào [Đọc mã] |

- **Phạm vi chi nhánh** được kiểm soát ở tầng ứng dụng, không phải trong chính sách RLS. Đây là thiết kế chung của hệ thống.
- **Downgrade xóa toàn bộ dữ liệu Social.** Sau khi có dữ liệu thật, phải backup trước khi hạ cấp.
- **Thứ tự triển khai:** migration trước, image mới sau. Production từ chối khởi động nếu database còn thiếu bảng.

## 9. Security review

| Hạng mục | Kết quả |
|---|---|
| IDOR, công ty khác | Trả 404 hoặc danh sách rỗng [Chạy] |
| Mass assignment | Gửi kèm `status`, `author_id`, `organization_id` đều bị bỏ qua [Chạy] |
| GPS | Bảng tin chỉ có trạng thái tín hiệu và thời điểm. Tọa độ vẫn nằm sau API theo dõi chuyến, cần có vé [Đọc mã + test] |
| Dữ liệu cá nhân | Không trả biển số, số điện thoại, email hay mã người dùng [Chạy] |
| Danh tính người bình luận | Nhãn do server đặt, không dùng tên thật [Chạy] |
| Lỗi | Không lộ stack trace hoặc SQL. Văn bản hỏng trả 422 [Chạy] |
| Phân trang | `limit` tối đa 50 hoặc 100, `skip` tối đa 1.000.000 |
| Chuyển hướng sau đăng nhập | Chỉ nhận đúng các đường dẫn đã liệt kê [Đọc mã] |
| Từ chối dịch vụ | SMV-7 đã sửa. **SMV-9** còn mở, có từ trước, áp dụng cho toàn API |

## 10. ERP regression review [Chạy]

Bộ test gốc của `integration/full-product` (817 test) chạy trên mã của source, chỉ thay `conftest.py` để dọn bảng mới:

- **812 đạt ngay.**
- **4 test** khác đúng như dự kiến: chúng liệt kê cố định các trường hoặc bảng, và PR thêm trường, bảng mới. Bản cập nhật trong PR vẫn kiểm tra chặt danh sách đó.
- **1 test** thiếu file mẫu do cách tôi dựng thư mục tạm. Bổ sung file rồi chạy lại cả tệp test đó: 7/7 đạt.

Các module được giữ nguyên: đa công ty, chi nhánh, RBAC/RLS, đội xe, tài xế, khách hàng, đơn thuê, chuyến, lịch, đi chung, giá, thanh toán, hoàn tiền, chi phí xe, bảo dưỡng, sự cố, giấy tờ, Journal, đánh giá, đăng nhập và tài khoản. Không phát hiện regression.

Bốn điểm nối vào mã ERP, đều chỉ thêm thông báo hoặc dữ liệu: đổi trạng thái chuyến, rời điểm dừng, xuất bản Journal, trang đội xe. Mở bán một chuyến sẽ ghi một thông báo cho mỗi người theo dõi ngay trong request; cần theo dõi khi có rất nhiều người theo dõi.

## 11. Kết quả kiểm thử [Chạy, 28/12]

**Sau bản sửa SMV-7:**

| Kiểm tra | Kết quả |
|---|---|
| Toàn bộ backend, bằng role database của ứng dụng | 878 đạt, 0 hỏng, 0 bỏ qua (873 cũ, 5 mới) |
| API trên bản sao staging | 113/113, không có 5xx |
| Frontend | 86/86, TypeScript đạt, production build đạt |
| Trình duyệt, ba phiên cùng lúc | 73/73 |
| Tải đồng thời | 1 đến 50 client đạt; 80 client không đạt (SMV-9) |

**Trước bản sửa, trên `48cccd3`:**

| Kiểm tra | Kết quả |
|---|---|
| Toàn bộ backend, bằng role database của ứng dụng | 873 đạt, 0 hỏng, 0 bỏ qua (gồm Social, đăng nhập, RBAC/RLS, Unicode 13, giới hạn báo cáo 9) |
| Test gốc của target trên mã mới | 812/817, 5 khác biệt giải thích ở mục 10 |
| API trên bản sao staging | 113/113, không có 5xx |
| Frontend | 86/86, TypeScript đạt, production build đạt |
| Trình duyệt | 73/73, xem lưu ý ở mục 7 |
| Cấu hình triển khai | 66/66 |
| Tải đồng thời | Hỏng khi mạng DEMO bật (SMV-7, nay đã sửa) |

Mọi database dùng để ghi đều là bản tạm, đã dừng. Staging thật chỉ được đọc và không đổi dòng nào.

## 12. Hạn chế đã biết

- Bộ đếm giới hạn nằm trong bộ nhớ: chỉ đúng với một worker và về 0 khi khởi động lại.
- Staging vẫn chạy image cũ, nên không phải bằng chứng cho mã mới. 32 chuyến DEMO quá giờ, chưa chạy `activity` (SMV-5, số đếm từ SM-VERIFY).
- GPS thật chưa được xác minh bằng thiết bị vật lý [Chưa xác minh].
- `/vehicles/?status=abc` trả 500 (SMV-6), có từ trước, ngoài phạm vi.
- Chưa đo hiệu năng với lượng dữ liệu lớn [Chưa xác minh].

## 13. Pull Request

- **Số PR, URL PR:** chưa có. GitHub chưa xác nhận tạo PR nào.
- **Mở thủ công:** https://github.com/MrTTrung/BusMaster-AI/compare/integration/full-product...feature/social-mobility-expansion?expand=1&title=feat(social)%3A%20integrate%20Social%20Mobility%20platform
- **Loại:** nên chọn "Create draft pull request" vì SMV-9 và các giả định SOC-A còn chờ quyết định.
- **Label:** repository có sẵn `enhancement`, phù hợp với PR này.
- **Nội dung:** phụ lục cuối báo cáo.

## 14. Rủi ro cần xử lý trước merge hoặc triển khai

| # | Việc | Thời điểm |
|---|---|---|
| 1 | Quyết định cách sửa SMV-9 (có sẵn trên target) | Trước khi mở production |
| 2 | Quyết định cách xử lý SMV-8 | Trước khi mở cho khách thật |
| 3 | Duyệt SOC-A1, A2, A3, A4, A6. Mã đã làm theo các giả định này nhưng ma trận vẫn ghi `PENDING APPROVAL` | Trước merge |
| 4 | Backup và phê duyệt riêng cho migration database thật | Trước triển khai |

## 15. Kết luận

**READY WITH WARNINGS.** Có thể mở PR dạng Draft để review. Chưa nên merge khi các giả định SOC-A1 đến A4 và A6 chưa được duyệt. SMV-9 không do PR này gây ra, nhưng cần xử lý trước production.

Không merge, không tạo PR, không deploy, không migration database thật, không bật `demo-activity`, không đụng tài nguyên G2 hoặc backup.

---

## Phụ lục: nội dung Pull Request

~~~markdown
### Summary

Adds Social Mobility on top of the existing Shared Ride trips: a public trip feed, trip pages, comments, follow, notifications and comment moderation. A post is an existing trip, so no trip data is copied.

No ERP module is removed or replaced: all 194 existing API operations remain, and 35 new ones live under `/api/v1/social/`.

**Draft: see Known limitations for the open findings (SMV-8, SMV-9).** Full review: `docs/reports/SM_PR_REVIEW_REPORT.md`.

### Features

- Social Feed: All / Active / Upcoming / Completed, route and vehicle filters
- Trip Detail: stops, delay, seats left, link to booking
- Social Interactions: like, save, share, comment, one-level reply
- Operator Follow/Profile
- Notifications, created only by real events
- Moderation: users report, ADMIN hides or restores with an audited reason, STAFF reads its branch queue
- Demo tooling for staging, off by default and ignored on production

### Security

- RBAC on every endpoint; company and user always come from the token
- Multi-company isolation: FORCE RLS and composite foreign keys on all new tables
- GPS privacy: the feed never contains coordinates, plates, phone numbers or user ids
- SOC-A5: 10 comment reports per 10 minutes per account, then 429 with `Retry-After`
- Malformed text now returns 422 instead of 500, on the whole API

### Database

- Migration `b2d4f6a8c0e2`, additive, single head
- New tables: `operator_follows`, `social_trip_likes`, `social_trip_saves`, `social_comments`, `social_reports`, `notifications`
- One tenant policy per table, for reads and writes
- Upgrade/downgrade/upgrade verified on a test database and on a throwaway copy of staging: existing rows unchanged
- Downgrade drops all social data

### Testing

Run on 2026-12-28:

- Backend: 878 passed, 0 failed, using the runtime database role
- Target branch's own 817 tests on this code (at `48cccd3`): 812 passed; 4 differ only by the added fields and tables; 1 needed a missing template file and passed on rerun
- API and authorization on a staging copy: 113/113, no 5xx
- Frontend: 86/86, TypeScript and production build pass
- Browser: 73/73 at desktop, tablet and mobile sizes
- Concurrency, one worker: 40 simultaneous clients, 400 requests, 0 errors with the demo network on; **80 simultaneous clients can fail (SMV-9)**

### Known limitations

- **SMV-9 (already on the target branch, not caused by this PR):** when about 80 requests arrive at once, 40 worker threads wait for 15 database connections while the requests holding them wait for a thread; requests hang for 30 s and some return 500. Needs a decision before production.
- SMV-7 (demo network pool deadlock at about 20 simultaneous requests) is fixed, with regression tests.
- **SMV-8 (P3):** an author can edit a reported comment, and moderators see only the edited text.
- SOC-A1, A2, A3, A4 and A6 are implemented as documented assumptions and still `PENDING APPROVAL`.
- In-memory rate limits are correct with a single worker only and reset on restart.
- Staging still runs the previous image.
- Real GPS has not been verified with a physical device.
- SMV-6: `/vehicles/?status=abc` returns 500; existed before, out of scope.
- 32 overdue DEMO trips on staging; `activity` has not been run.

### Deployment warning

- The migration has not been run on the real database, and nothing has been deployed to production.
- A backup and a separate approval are required before migrating.
- Migrate first, then start the new image: production refuses to start when tables are missing.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
~~~
