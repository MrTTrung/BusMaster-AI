# Ghi chú phát hành — Smart Mobility (SM-A..SM-I)

> **Trạng thái: CHƯA sẵn sàng Production.** Bản này đã kiểm trên database test cô lập (PostgreSQL trong Docker, role runtime thật, RLS bật). Chưa kiểm trên staging hay Production, chưa kiểm giao diện trên trình duyệt thật. Không đưa lên Production trước khi làm xong mục 5.

Nhánh `feature/frontend-integration`. Ngày 2026-12-24. Smart Mobility gồm các commit từ `f9d11df` đến `f49ef99`, cộng commit đính chính `47db2ce`; đã được duyệt đẩy lên `origin`. Chưa merge vào `main`/`develop`.

## 1. Có gì mới

| Mã | Chức năng | Nơi dùng |
|---|---|---|
| SM-A2 | STAFF được gán chi nhánh; STAFF chỉ làm việc trong chi nhánh của mình (dữ liệu Shared Ride) | `/admin/users` |
| SM-B1..B9 | Đi chung theo tuyến: điểm dừng có duyệt, tuyến, giá theo chặng, chuyến bán từng ghế, đặt và huỷ vé, tài xế ghi lên/xuống xe | `/admin/shared-ride`, `/rides`, `/my-rides`, `/driver/rides` |
| SM-C1..C3 | Theo dõi chuyến: vị trí thật do tài xế bật chia sẻ, trạng thái tín hiệu (trực tiếp, cũ, mất), giờ đến dự kiến chỉ khi đủ tin cậy | `/my-rides`, `/driver/rides` |
| SM-D1 | Giấy tờ xe, cảnh báo trước 30/15/7/1 ngày và khi quá hạn (chỉ trong ứng dụng) | `/admin/vehicle-documents` |
| SM-D2 | Hồ sơ công khai của xe và tài xế, ADMIN duyệt, sửa thì phải duyệt lại | `/admin/profiles`, `/driver/my-profile` |
| SM-E1 | Giới thiệu đội xe và tài xế: chỉ hồ sơ đã duyệt, không biển số, không thông tin liên lạc | `/fleet` |
| SM-E2 | Đánh giá xe và tài xế: chỉ sau chuyến hoàn thành, mỗi chuyến một lần; ADMIN ẩn đánh giá kèm lý do | `/my-reviews`, `/admin/reviews` |
| SM-F1 | Blog: danh mục, duyệt bài, lưu bài | `/blog`, `/admin/blog`, `/driver/blog` |
| SM-G1 | Trang chủ giới thiệu cả hai dịch vụ; tách rõ "Đơn thuê xe" và "Vé đi chung" | `/`, `/book?seats=N` |
| SM-H2 | Tab "Vé" cho bộ phận vận hành Shared Ride | `/admin/shared-ride` |

Charter (thuê nguyên xe) giữ nguyên API và dữ liệu. Thay đổi phía Charter chỉ là nhãn và liên kết trên giao diện, cùng việc điền sẵn số chỗ trên trang đặt xe.

## 2. Thay đổi database

Có 7 migration mới. Chạy theo thứ tự bằng `alembic upgrade head`, dưới role chủ sở hữu (owner):

| Revision | Nội dung |
|---|---|
| `a2c4e6f8b0d1` | `users.branch_id` |
| `b5c7d9e1f3a5` | Bảng Shared Ride (điểm dừng, tuyến, giá, chuyến, vé, ghế theo chặng) |
| `c9d1e3f5a7b9` | `ride_trip_locations` (chỉ thêm, không sửa) |
| `d1e3f5a7b9c1` | `vehicle_documents` |
| `e3f5a7b9c1d3` | `vehicle_profiles`, `driver_profiles` |
| `f5a7b9c1d3e5` | `reviews` |
| `a7b9c1d3e5f7` | `blog_categories`, `blog_posts`, `blog_bookmarks` |

- Mọi bảng mới đều bật RLS và FORCE RLS, có khoá ngoại kèm `organization_id`. Quyền cho role runtime được cấp ngay trong migration.
- Các migration chỉ **thêm** bảng hoặc cột, không sửa hay xoá dữ liệu cũ.
- Đã kiểm: chạy từ database trống tới head; downgrade một bước rồi upgrade lại cho từng migration mới.

**Database `ai_smart_bus` trên máy của chủ dự án đang ở phiên bản cũ hơn code và chứa dữ liệu thật.** Chưa có migration nào chạy trên database đó. Chủ dự án quyết định khi nào chạy. Trước đó phải sao lưu theo `docs/deployment/DATABASE_BACKUP_RESTORE.md` và chạy thử trên một bản sao.

## 3. Cấu hình

Không có secret mới. Có hai biến kỹ thuật, đều có giá trị mặc định:

| Biến | Mặc định | Ý nghĩa |
|---|---|---|
| `LOCATION_STALE_SECONDS` | 120 | Vị trí cũ hơn số giây này hiện là "tín hiệu cũ" |
| `LOCATION_FUTURE_TOLERANCE_SECONDS` | 30 | Chấp nhận đồng hồ thiết bị nhanh hơn máy chủ tối đa bấy nhiêu giây |

Thời hạn huỷ vé đi chung do ADMIN đặt trong ứng dụng (`/admin/shared-ride`), không đặt trong biến môi trường.

## 4. Đã kiểm

| Hạng mục | Kết quả |
|---|---|
| Backend, chạy bằng role runtime (không phải superuser) | 777 passed. Có 1 test chập chờn từ trước (`test_ai_candidate_refs.py::test_codes_depend_only_on_position_not_on_the_ids`): prompt chứa thời gian hiện tại, thỉnh thoảng thất bại; chạy riêng 5/5 đạt; module AI không đổi |
| Kiểm thử đột biến trên các quy tắc chính | Sau khi sửa công cụ (xem mục Đính chính trong workstream), 32 đột biến chạy thật đều bị test bắt (A2 3, B 5, C 3, D1 4, D2 4, E 6, F1 6, I 1). Trước đó công cụ hỏng; lần chạy lại tìm ra 4 lỗ hổng test và đã bổ sung |
| Đồng thời | 6 khách tranh 3 ghế → đúng 3 vé. 4 khách cho 4 ghế → cả 4 được nhận. Đánh giá trùng gửi song song → giữ 1. Lưu bài song song → 1 |
| Frontend | 48 test vitest passed; `tsc` và `vite build` sạch |
| Docker | Image backend và frontend build lại được. Không chứa `.env` hay test; backend chạy bằng user `app` (không phải root). Chạy thử image backend với database test: health OK, API công khai trả 200, API cần đăng nhập trả 401 |

## 5. Chưa kiểm, phải làm trước Production

> Cập nhật 2026-12-25: mục 1 đã kiểm trên staging cục bộ (Chrome desktop và mobile, đủ 4 vai trò; `STAGING_VALIDATION_REPORT.md`). Mục 2 đã kiểm một phần: staging cục bộ có HTTPS và Nginx; chưa có máy chủ thật, chưa chạy thử rollback. Mục 3 và 4 chưa làm. Danh sách đầy đủ: `PRODUCTION_READINESS_GAP.md`.

1. Kiểm giao diện trên trình duyệt thật: desktop và di động, có tài khoản đủ 4 vai trò. Dự án chưa có công cụ E2E (Playwright hoặc Cypress); muốn cài cần duyệt.
2. Triển khai trên staging theo `docs/deployment/PRODUCTION_DEPLOYMENT.md`: HTTPS, Nginx, rollback. Các phần này vẫn ghi NOT TESTED.
3. Chạy migration trên một bản sao của dữ liệu thật và so số dòng trước và sau.
4. Kiểm chia sẻ vị trí trên điện thoại thật. Trình duyệt chỉ cho lấy vị trí qua HTTPS.

## 6. Bị chặn hoặc đang dùng giả định

| Mã | Tình trạng |
|---|---|
| SM-D3 (ảnh xe), ảnh trong blog | BLOCKED: chưa duyệt nơi lưu tệp (Q-04) |
| SM-H1 (chi nhánh cho dữ liệu Charter) | BLOCKED: chưa có khái niệm "chi nhánh chính" (SM-Q12) |
| SM-Q9 | Giả định: chỉ ADMIN xác minh giấy tờ xe |
| SM-Q10 | Giả định: chỉ ADMIN ẩn hoặc hiện lại đánh giá |
| SM-Q11 | Giả định về blog: chỉ tác giả sửa bài; ADMIN/STAFF duyệt; chỉ ADMIN gỡ bài; blog dùng chung toàn công ty; không công khai tên tác giả |

Chi tiết từng mục ở `docs/enterprise/PRIORITY_SMART_MOBILITY_WORKSTREAM.md`. Nếu đổi một giả định, phải sửa cả code lẫn test.

## 7. Rollback

- Code: triển khai lại image của bản trước (`docs/deployment/PRODUCTION_DEPLOYMENT.md` mục 7).
- Database: khôi phục từ bản sao lưu đã chụp ngay trước khi migrate. Không dùng `alembic downgrade` trên dữ liệu thật: downgrade sẽ xoá các bảng mới cùng dữ liệu trong đó.
