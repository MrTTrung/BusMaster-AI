# Social Mobility: đặc tả kỹ thuật và gap analysis

Ngày: 2026-12-25. Nguồn: "Master Prompt — AI Smart Bus: Social Mobility Expansion" của chủ dự án. Nhánh: `feature/social-mobility-expansion`, tách từ `integration/full-product` tại `a43c4dc`.

Nguyên tắc: **giữ toàn bộ hệ thống, chỉ thêm**. Không đổi bảng, cột, API hay quyết định đã duyệt của Charter, Shared Ride, Live Trip, Showcase, Review, Journal. Mọi bảng mới đều có RLS FORCE, và mọi API mới đều kiểm phạm vi công ty.

## 1. Audit: những gì đã có (tái sử dụng, không xây lại)

| Cần cho Social Mobility | Đã có | Cách dùng lại |
|---|---|---|
| Chuyến xe thật để làm bài đăng | `ride_trips`, `ride_trip_stops`, trạng thái `SCHEDULED/OPEN/IN_PROGRESS/COMPLETED/CANCELLED` (SM-B4) | Bài đăng = một `ride_trip`. Không có bảng "post" riêng, không chép dữ liệu chuyến |
| Điểm đón/trả được duyệt | `stops` (`APPROVED`), `ride_trip_stops.allow_pickup/allow_dropoff` (SM-B1/B2) | Thẻ chuyến chỉ hiện điểm của chuyến; đặt chỗ vẫn qua `/rides` |
| Ghế trống | `inventory` theo chặng (SM-B5) | Bảng tin hiện "còn ít nhất N ghế trên toàn tuyến" = sức chứa − tải cao nhất của một chặng |
| GPS, freshness, ETA | `ride_trip_locations`, `live.live_view` (SM-C1/C2): `LIVE/STALE/NO_SIGNAL`, ETA theo lịch + độ trễ | Bảng tin công khai chỉ hiện **trạng thái tín hiệu** và tiến độ theo điểm. Vị trí chính xác chỉ qua API Live Trip hiện có (khách có vé hiệu lực, nhân viên trong chi nhánh) |
| Hồ sơ tài xế, xe công khai | `driver_profiles`, `vehicle_profiles` (bản đã duyệt `published`), showcase (SM-D2/E1) | Thẻ chuyến gắn bản đã duyệt và liên kết tới `/fleet/...` |
| Đánh giá | `reviews` (SM-E2), chỉ `VISIBLE`, không tên người viết | Hồ sơ nhà xe hiện điểm trung bình |
| Cộng đồng, bài viết | BusMaster Journal (SM-F1): danh mục, duyệt, bookmark | Tab "Cộng đồng" dùng bài đã xuất bản. Không tạo CMS mới |
| Tài khoản, vai trò, chi nhánh | `users`, RBAC, `branch_scope` (SM-A2), RLS (Q-01) | Giữ nguyên |
| Kiểm duyệt có lý do | Mẫu ẩn đánh giá (SM-Q10), gỡ bài (SM-Q11) | Bình luận dùng cùng mẫu: ẩn có lý do, có nhật ký |
| Giới hạn tần suất | `AIRequestLimiter` (bộ đếm cửa sổ trượt trong bộ nhớ) | Giới hạn tạo bình luận và báo cáo |

## 2. Gap: phần thêm mới

| Mã | Chức năng | Thêm |
|---|---|---|
| SOC-1 | Bảng tin chuyến xe | API `GET /social/public/feed` và `GET /social/feed` (có trạng thái của người xem); trang chủ hiện bảng tin trước, giữ các phần giới thiệu cũ bên dưới |
| SOC-2 | Chi tiết chuyến công khai, chia sẻ | `GET /social/public/trips/{id}`; trang `/trips/:id`; liên kết chia sẻ |
| SOC-3 | Theo dõi nhà xe | Bảng `operator_follows`; hồ sơ nhà xe `/operator` |
| SOC-4 | Thích, lưu chuyến | Bảng `social_trip_likes`, `social_trip_saves` (khoá chính chống trùng) |
| SOC-5 | Bình luận, trả lời, báo cáo, kiểm duyệt | Bảng `social_comments`, `social_reports`; trang `/admin/social` |
| SOC-6 | Thông báo trong ứng dụng | Bảng `notifications`, sinh từ sự kiện thật; chuông thông báo, trang `/notifications` |
| SOC-7 | Trạng thái chuyến đang chạy | Thanh "ĐANG HOẠT ĐỘNG", sơ đồ tuyến có tiến độ, mở toàn màn hình |
| SOC-8 | Hoạt động của tôi | `/me/activity`: chuyến đã lưu, nhà xe đang theo dõi, bình luận của tôi |

## 3. Quyết định

### 3.1 Theo chỉ đạo trong prompt (chủ dự án yêu cầu trực tiếp)

| Mã | Nội dung |
|---|---|
| SOC-01 | Bảng tin công khai gồm chuyến `SCHEDULED`, `OPEN`, `IN_PROGRESS`, `COMPLETED` của nhà xe trang công khai. Trước đây chỉ chuyến đang mở bán được công khai (SM-B8); prompt yêu cầu bộ lọc "Đang hoạt động / Sắp khởi hành / Đã hoàn thành". Chuyến `CANCELLED` không vào bảng tin, nhưng trang chi tiết vẫn hiện trạng thái "Đã hủy" khi mở bằng liên kết |
| SOC-02 | Thẻ chuyến hiện hồ sơ tài xế **đã duyệt** (tên hiển thị) và hồ sơ xe đã duyệt. Không số điện thoại, không biển số (D-13), không giấy tờ, không id người dùng |
| SOC-03 | Like, comment, share, bookmark, báo cáo, theo dõi nhà xe, thông báo trong ứng dụng. Không SMS, email hay push trả phí (Q-05) |

### 3.2 Giả định có kiểm soát (theo tiền lệ đã có, chủ dự án có thể đổi)

| Mã | Giả định | Tiền lệ |
|---|---|---|
| SOC-A1 | Bình luận hiện ngay (kiểm duyệt sau). Người dùng báo cáo; **chỉ ADMIN** ẩn hoặc hiện lại, bắt buộc có lý do, ghi audit. STAFF xem hàng chờ của chi nhánh mình, không ẩn được | SM-Q10 (đánh giá) |
| SOC-A2 | Không công khai danh tính người bình luận. Khách hàng hiện là "Khách hàng" kèm mã ẩn danh 6 ký tự (HMAC của id người dùng, không suy ngược được). ADMIN/STAFF hiện là "Nhà xe · <tên công ty>". Tài xế hiện tên trong hồ sơ đã duyệt, chưa có thì "Tài xế". Nhãn do server gán theo vai trò, nên người dùng không giả danh được | Đánh giá và blog không công khai tên người viết (SM-E2, SM-Q11) |
| SOC-A3 | Chỉ trả lời một cấp: trả lời một bình luận gốc, không trả lời một câu trả lời | Thiết kế giao diện, không phải quy tắc nghiệp vụ |
| SOC-A4 | Tác giả sửa hoặc xoá bình luận của mình khi bình luận còn hiện. Xoá là xoá mềm (`DELETED`): nội dung không còn hiện, nhưng được giữ lại làm bằng chứng nếu đã bị báo cáo | BR-14 (không xoá cứng dữ liệu nghiệp vụ) |
| SOC-A5 | Chống spam là cấu hình kỹ thuật, không phải quy tắc nghiệp vụ: tối đa `SOCIAL_COMMENT_MAX_PER_WINDOW` bình luận / `SOCIAL_COMMENT_WINDOW_SECONDS` mỗi người (mặc định 10 / 300 giây); bình luận trùng nội dung trên cùng chuyến trong 60 giây → 409; tối đa 1000 ký tự; mỗi người báo cáo một bình luận một lần. **Đã duyệt 28/12/2026:** tối đa `SOCIAL_REPORT_MAX_PER_WINDOW` báo cáo / `SOCIAL_REPORT_WINDOW_SECONDS` mỗi tài khoản (10 / 600 giây), áp dụng cho cả bốn vai trò, đếm riêng với bình luận; báo cáo trùng hoặc không hợp lệ không tính; vượt giới hạn → 429 kèm thời gian chờ, không lưu báo cáo, không khóa tài khoản | `AIRequestLimiter`, `LOCATION_STALE_SECONDS` |
| SOC-A6 | Không gửi thông báo khi có lượt thích (tránh nhiễu) | Prompt: "Like nếu phù hợp" |

### 3.3 BLOCKED (không tự đặt chính sách)

| Mã | Câu hỏi | Ảnh hưởng | Làm tạm |
|---|---|---|---|
| SOC-Q1 | **Sàn nhiều nhà xe**: khách theo dõi và xem chuyến của nhiều công ty trên cùng một trang? Mô hình hiện tại (SM-02, BR-18) là một trang công khai ứng với một công ty, và tài khoản khách thuộc một công ty. Muốn làm sàn phải có tài khoản khách dùng chung giữa các công ty, tức là đổi mô hình cách ly | Bảng tin nhiều nhà xe, ưu tiên nhà xe đang theo dõi, bộ lọc "Nhà xe" | Làm trong phạm vi nhà xe của trang công khai. `operator_follows` khoá theo công ty, sẵn để mở rộng khi có quyết định |
| SOC-Q2 | Bản đồ nền (dịch vụ bản đồ, Q-05). Gọi máy chủ bản đồ bên ngoài sẽ gửi toạ độ ra ngoài; prompt cấm làm vậy khi chưa được phép | Bản đồ có nền | Sơ đồ tuyến tự vẽ (các điểm theo thứ tự, tiến độ thật), mở toàn màn hình. Không gọi dịch vụ ngoài |
| SOC-Q3 | Ảnh xe (lưu trữ tệp, Q-04 / SM-D3) | Ảnh trên thẻ chuyến | Thẻ chuyến không có vùng ảnh. Không dùng ảnh minh hoạ thay ảnh thật (SM-04) |
| SOC-Q4 | Thông báo "chuyến sắp khởi hành" cần job nền (Q-04) và mốc thời gian (bao nhiêu phút trước) | SOC-6 | Chưa làm. Thông báo hiện có đều sinh từ sự kiện, không cần job |
| SOC-Q5 | Khách đăng bài cộng đồng (hỏi đáp, kinh nghiệm). SM-05 hiện chỉ cho khách đọc, lưu, chia sẻ | Community | Khối "Từ Journal" trên trang chủ và trang Journal có sẵn; khách bình luận trên chuyến |
| SOC-Q6 | Hồ sơ công khai của khách hàng | Public profiles | Không công khai. Mỗi người chỉ xem trang "Hoạt động của tôi" |
| SOC-Q7 | "Xe sắp đến điểm đón" theo khoảng cách hoặc thời gian cần ngưỡng và dịch vụ bản đồ | SOC-6 | Thông báo theo sự kiện thật: xe đã rời điểm ngay trước điểm đón của khách |

## 4. Mô hình dữ liệu (migration `b2d4f6a8c0e2`)

Mọi bảng: `organization_id NOT NULL`, khoá ngoại kép `(organization_id, x) → bảng.(organization_id, id)`, RLS `FORCE` + policy `tenant_isolation`, quyền DML cho `bus_app_runtime` (không TRUNCATE), index `organization_id`.

```
operator_follows    (organization_id, user_id) PK                       theo dõi nhà xe (= công ty)
social_trip_likes   (organization_id, ride_trip_id, user_id) PK(trip,user) thích, không trùng
social_trip_saves   (organization_id, ride_trip_id, user_id) PK(trip,user) lưu chuyến, không trùng
social_comments     id, ride_trip_id, author_id, parent_id?, body(1..1000), status VISIBLE|HIDDEN|DELETED,
                    moderation_reason, moderated_by, moderated_at, created_at, updated_at, edited_at
social_reports      id, comment_id, reporter_id, reason SPAM|ABUSE|PRIVACY|IMPERSONATION|OTHER, note,
                    status OPEN|ACTIONED|DISMISSED, handled_by, handled_at, created_at; UNIQUE(comment, reporter)
notifications       id, user_id, kind, title, body, link, ride_trip_id?, comment_id?, created_at, read_at
```

Index: bình luận theo `(ride_trip_id, created_at)`; trả lời theo `parent_id`; báo cáo theo `status`; thông báo theo `(user_id, created_at)` và chỉ mục một phần `read_at IS NULL`.

## 5. API (`/api/v1/social`)

| Phương thức | Đường dẫn | Ai | Ghi chú |
|---|---|---|---|
| GET | `/public/feed` | Công khai | `status` (lặp được), `route_id`, `vehicle_type`, `skip`, `limit` ≤ 50. Thứ tự: đang chạy → sắp chạy (giờ đi tăng dần) → đã xong (mới nhất trước) |
| GET | `/feed` | Đã đăng nhập | Như trên, kèm `viewer`: `liked`, `saved`, `my_booking_id` (vé hiệu lực của chính người xem) |
| GET | `/public/filters` | Công khai | Tuyến đang có chuyến, loại xe |
| GET | `/public/trips/{id}`, `/trips/{id}` | Công khai / đã đăng nhập | Chi tiết, kể cả `CANCELLED` |
| GET | `/public/trips/{id}/comments`, `/trips/{id}/comments` | Công khai / đã đăng nhập | Phân trang; bản đã đăng nhập có `is_mine` |
| POST | `/trips/{id}/comments` | Đã đăng nhập | `{body, parent_id?}` |
| PATCH, DELETE | `/comments/{id}` | Tác giả | Sửa / xoá mềm |
| PUT, DELETE | `/trips/{id}/like`, `/trips/{id}/save` | Đã đăng nhập | Lặp lại không tạo trùng (idempotent) |
| GET | `/me/saved`, `/me/comments` | Đã đăng nhập | |
| POST | `/comments/{id}/report` | Đã đăng nhập | Một lần mỗi người |
| GET | `/moderation/reports` | ADMIN, STAFF (chi nhánh) | |
| POST | `/moderation/comments/{id}/hide`, `/unhide`; `/moderation/reports/{id}/dismiss` | ADMIN | Lý do bắt buộc khi ẩn |
| GET | `/public/operator`, `/operator` | Công khai / đã đăng nhập | Hồ sơ nhà xe; `is_following` |
| PUT, DELETE | `/operator/follow` | Đã đăng nhập | |
| GET | `/notifications`, `/notifications/unread-count` | Đã đăng nhập | Chỉ của chính mình |
| POST | `/notifications/{id}/read`, `/notifications/read-all` | Đã đăng nhập | |

Không nhận `organization_id` hay `user_id` từ request. API công khai dùng `get_public_db`; API đã đăng nhập dùng công ty của tài khoản (tenancy + RLS). Chuyến của công ty khác trả 404.

## 6. Thông báo (chỉ sự kiện thật)

| Sự kiện | Ai nhận | Nơi phát sinh |
|---|---|---|
| Chuyến chuyển `OPEN` (đăng chuyến mới) | Người theo dõi nhà xe | `trips._set_status` |
| Chuyến bắt đầu / hoàn thành / bị huỷ | Khách có vé chưa huỷ trên chuyến + người đã lưu chuyến | `trips._set_status` |
| Xe rời điểm ngay trước điểm đón | Khách có vé `BOOKED` đón ở điểm kế tiếp | `live.stop_event` (depart) |
| Có người trả lời bình luận | Tác giả bình luận gốc (trừ khi tự trả lời) | Tạo bình luận |
| Journal có bài mới xuất bản lần đầu | Người theo dõi nhà xe | `blog.review` (approve) |

Thông báo được ghi trong cùng transaction với sự kiện: sự kiện lỗi thì không có thông báo, và ngược lại. Không gọi dịch vụ bên ngoài.

## 7. GPS và quyền riêng tư

- Bảng tin và chi tiết công khai: **không** có toạ độ. Chỉ có `gps_status` (`LIVE/STALE/NO_SIGNAL`, cùng ngưỡng `LOCATION_STALE_SECONDS`), thời điểm cập nhật cuối, và tiến độ theo điểm dừng (đã đến, đã rời) do tài xế xác nhận.
- Khi chuyến không `IN_PROGRESS` thì `gps_status` là `null`: không suy ra gì từ vị trí cũ.
- Vị trí chính xác: chỉ qua `GET /mobility/bookings/{id}/live` (chủ vé, vé hiệu lực, chuyến đang chạy) và `/mobility/trips/{id}/live` (nhân viên trong chi nhánh). Không đổi.
- Không gửi toạ độ ra dịch vụ ngoài, không giả lập, không tự bật chia sẻ.

## 8. Kiểm thử

- Backend: `tests/mobility/test_social.py` chạy bằng role runtime (RLS thật) trên PostgreSQL tạm.
- Migration: upgrade → downgrade → upgrade, `schema_audit` 0 lỗi.
- Hồi quy: toàn bộ pytest, vitest, tsc, build, các bộ E2E staging.
