# Kiến trúc Smart Mobility: Charter và Shared Ride

Trạng thái: **Phase A, thiết kế đã chốt để triển khai** (2026-12-24). Theo dõi tiến độ ở `PRIORITY_SMART_MOBILITY_WORKSTREAM.md`. Quyết định sản phẩm nguồn: "Master Execution Prompt — Smart Mobility Platform" của chủ dự án, ghi lại ở `BUSINESS_DECISION_MATRIX.md` §14.

## 1. Hai mô hình kinh doanh song song

| | Charter (thuê nguyên xe) | Shared Ride (đi chung theo tuyến) |
|---|---|---|
| Khách | Gia đình, nhóm, đoàn, doanh nghiệp thuê cả xe | Từng hành khách mua chỗ trên một chuyến |
| Đơn vị bán | Cả xe cho một yêu cầu | Số ghế trên một chặng (điểm đón → điểm xuống) |
| Hành trình | Do khách đề nghị (điểm đón, điểm đến tự do) | Theo tuyến cố định, chỉ các điểm dừng đã duyệt |
| Bảng | `bookings`, `trips`, `trip_stops`, `schedules` (giữ nguyên) | Bảng mới tiền tố `ride_`, cùng `stops`, `routes`, `route_stops`, `route_fares` |
| API | `/bookings`, `/trips`, `/schedules` (giữ nguyên, không đổi hợp đồng) | `/mobility/...` (mới) |
| Giá | Nhập tay `quoted_price`/`confirmed_price` (D-06 vẫn mở) | Bảng giá theo chặng do ADMIN cấu hình (mục 6) |

Không đổi bảng, cột hay hợp đồng API của Charter. Hai mô hình chỉ gặp nhau ở **tài nguyên**: một xe hoặc một tài xế không được ở hai chuyến chồng giờ, dù là chuyến Charter hay chuyến Shared Ride (`services/trip_guard.py` được mở rộng).

## 2. Phạm vi dữ liệu: công ty và chi nhánh (đã duyệt)

| Vai trò | Phạm vi |
|---|---|
| ADMIN | Mọi chi nhánh của công ty mình |
| STAFF | Chỉ chi nhánh được phân công (`users.branch_id`). STAFF chưa được phân công không thấy dữ liệu theo chi nhánh: **đóng an toàn** |
| DRIVER | Chỉ dữ liệu của mình, xe và chuyến được giao |
| CUSTOMER | Chỉ dữ liệu cá nhân và booking của mình; ngoài ra là dữ liệu công khai đã duyệt (tuyến, điểm dừng, chuyến đang mở bán) |

- Lớp 1, công ty: ORM (`core/tenancy.py`) và lớp 2 RLS PostgreSQL, giữ nguyên, không nới lỏng.
- Lớp chi nhánh: kiểm ở service (`core/branch_scope.py`), dựa trên `users.branch_id` đọc lại từ DB mỗi request. Không lấy chi nhánh từ request để mở rộng quyền: STAFF gửi `branch_id` khác chi nhánh của mình → 404/403.
- Mọi bảng mới của Shared Ride có `branch_id NOT NULL`, khoá ngoại kép `(organization_id, branch_id) → branches`.
- Bảng Charter hiện chưa có `branch_id`. Gắn chi nhánh cho chúng là TASK riêng (SM-H1). Migration sẽ đưa dữ liệu cũ vào chi nhánh chính của từng công ty, để STAFF hiện có không mất dữ liệu. Cho tới lúc đó, phạm vi chi nhánh **chỉ áp dụng cho dữ liệu Shared Ride**; ghi rõ trong workstream.

## 3. Mô hình dữ liệu Shared Ride

Mọi bảng: `TenantScoped` (có `organization_id`), RLS `FORCE` và policy `tenant_isolation` như 16 bảng hiện có, quyền cho `bus_app_runtime`, khoá ngoại kép theo công ty.

```
stops            điểm dừng được duyệt      (branch, code, name, address, lat, lng, status)
routes           tuyến                      (branch, code, name, is_active)
route_stops      thứ tự điểm trên tuyến     (route, stop, stop_order, minutes_from_start, allow_pickup, allow_dropoff)
route_fares      giá theo chặng             (route, from_stop, to_stop, amount_per_seat, is_active)
ride_trips       chuyến theo tuyến          (branch, route, vehicle, driver, departure_time, seat_capacity, status)
ride_trip_stops  điểm dừng của chuyến       (ride_trip, stop, stop_order, planned_time, arrived_at, departed_at)
ride_bookings    đặt chỗ theo chặng         (ride_trip, customer, pickup_order, dropoff_order, seats, giá chụp lại, status)
ride_seat_segments  ghế × chặng đã bán      (ride_trip, booking, seat_no, segment_order)   UNIQUE(ride_trip, seat_no, segment_order)
ride_trip_locations vị trí GPS do tài xế gửi (ride_trip, lat, lng, accuracy_m, recorded_at, received_at)   [Phase C]
```

- **Chặng (segment):** chuyến có các điểm theo thứ tự `0..n`. Chặng `k` là đoạn từ điểm `k` tới điểm `k+1`. Booking đón ở điểm `p`, xuống ở `d` (`p < d`) chiếm các chặng `p..d-1`.
- **Không bán vượt số ghế, không trùng ghế:**
  - Mỗi ghế của booking được ghi một dòng `ride_seat_segments` cho từng chặng.
  - `UNIQUE (ride_trip_id, seat_no, segment_order)` làm **database** từ chối hai booking giữ cùng một ghế trên cùng một chặng.
  - `CHECK seat_no >= 1`. Service khoá dòng chuyến (`SELECT ... FOR UPDATE`) và chỉ cấp ghế trong `1..seat_capacity`.
  - Hai yêu cầu đồng thời được tuần tự hoá. Nếu một đường ghi nào đó bỏ qua service, ràng buộc unique vẫn chặn trùng ghế.
- **Huỷ:** booking chuyển `CANCELLED`, các dòng `ride_seat_segments` của nó bị xoá trong cùng transaction, nên ghế được trả lại. Bản thân booking không bị xoá (BR-14).
- `seat_capacity` của chuyến được chụp lại lúc tạo và không vượt `vehicles.seat_capacity`. Đổi xe chỉ được khi số ghế đã bán vẫn vừa.
- Không cho chọn điểm đón tuỳ ý: điểm đón/xuống phải là `ride_trip_stops` của chuyến, thuộc `stops` ở trạng thái `APPROVED`, với cờ `allow_pickup` / `allow_dropoff` tương ứng.

## 4. Trạng thái

Chỉ áp dụng cho bảng mới. Không đổi trạng thái của Charter (D-10 vẫn mở cho Charter).

| Đối tượng | Trạng thái | Chuyển hợp lệ | Ai |
|---|---|---|---|
| Điểm dừng `stops` | `PENDING_APPROVAL` → `APPROVED` → `INACTIVE` (và `INACTIVE` → `APPROVED`) | Tạo: ADMIN, STAFF (chi nhánh). Duyệt/ngừng: ADMIN | |
| Chuyến `ride_trips` | `SCHEDULED` → `OPEN` (mở bán) → `IN_PROGRESS` → `COMPLETED`; `SCHEDULED`/`OPEN` → `CANCELLED` | Lên lịch, mở bán, huỷ: ADMIN, STAFF (chi nhánh). Bắt đầu/kết thúc: tài xế được giao | |
| Booking `ride_bookings` | `BOOKED` → `BOARDED` → `COMPLETED`; `BOOKED` → `NO_SHOW`; `BOOKED` → `CANCELLED` | Lên/xuống xe, vắng mặt: tài xế của chuyến (khi `IN_PROGRESS`). Huỷ: xem mục 7 | |

- Huỷ chuyến có booking `BOOKED` bị từ chối (409). Nhân viên phải xử lý từng booking trước, vì không có quy tắc tự huỷ hay hoàn tiền (AGENTS.md: AI và hệ thống không tự huỷ booking).
- Kết thúc chuyến khi còn khách `BOARDED`: từ chối (409). Tài xế phải xác nhận xuống xe trước.

## 5. Live Trip (Phase C)

- Vị trí do **ứng dụng của tài xế** gửi lên (`POST /mobility/driver/trips/{id}/locations`), chỉ khi chuyến `IN_PROGRESS` và người gửi là tài xế được giao. Không có GPS giả, không giả lập. Chưa có thiết bị telematics (Q-05).
- Khách chỉ thấy vị trí của chuyến mình có booking còn hiệu lực (`BOOKED`/`BOARDED`), và chỉ khi chuyến `IN_PROGRESS`. Ngoài thời gian đó không trả vị trí (quyền riêng tư tài xế).
- Dữ liệu cũ: phản hồi luôn kèm `recorded_at` và `freshness` (`LIVE` / `STALE` / `NO_SIGNAL`). Ngưỡng là cấu hình kỹ thuật `LOCATION_STALE_SECONDS`, mặc định 120 giây, ghi rõ là cấu hình chứ không phải quy tắc nghiệp vụ.
- ETA: chưa có dịch vụ bản đồ (Q-05), nên không tính ETA theo đường đi. ETA = giờ dự kiến của điểm, cộng độ trễ đã đo ở điểm gần nhất đã rời (`departed_at - planned_time`). Gắn nhãn `estimate_basis = "schedule_with_observed_delay"`. Chưa rời điểm nào thì là giờ dự kiến.

## 6. Giá theo chặng

- Chính sách giá chưa được quyết định (D-06). Hệ thống **không tự tính giá**: không công thức theo km, không hệ số, không giảm giá.
- Cấu hình có kiểm soát: ADMIN nhập giá mỗi ghế cho từng cặp (điểm đón, điểm xuống) của tuyến trong `route_fares`. Có audit log.
- Booking chụp lại giá lúc đặt: `fare_per_seat` và `total_amount = fare_per_seat × seats`. Đổi bảng giá sau đó không đổi booking đã đặt.
- Chặng chưa có giá: không bán được (`409 FARE_NOT_CONFIGURED`). Không tự đặt giá 0.
- Thanh toán trực tuyến chưa có (Q-05). Booking Shared Ride chưa gắn với `payments`; ghi nhận thanh toán là TASK sau, khi có quy tắc.

## 7. Huỷ booking Shared Ride

- Quy tắc huỷ/hoàn tiền chưa được quyết định (D-11).
- ADMIN/STAFF (đúng chi nhánh) được huỷ booking `BOOKED`, bắt buộc ghi lý do, có audit.
- Khách tự huỷ: **tắt mặc định**. Bật bằng cấu hình của công ty `ride_customer_cancel_cutoff_minutes`: số phút tối thiểu trước giờ khởi hành mà khách còn được tự huỷ; trống thì không cho tự huỷ. Đây là cấu hình chờ chủ dự án đặt giá trị, không phải quy tắc tự đặt ra.
- Huỷ không tự tạo hoàn tiền.

## 8. Driver & Vehicle Profile, Showcase, Blog (Phase D–F)

- Hồ sơ công khai chỉ hiện khi ADMIN đã xác minh và duyệt. Sửa trường quan trọng hoặc ảnh đã duyệt sẽ đưa hồ sơ về `PENDING_REVIEW`, và phiên bản đã duyệt trước đó tiếp tục hiển thị cho tới khi bản mới được duyệt.
- API công khai dùng DTO allowlist riêng: không số điện thoại, email, số GPLX, giấy tờ, biển số đầy đủ (D-13 cấm biển số khi chưa duyệt riêng), id nội bộ của người dùng.
- Ảnh: cần nơi lưu tệp. Lưu trữ tệp chưa được duyệt (Q-04). Đề xuất: lưu trên volume Docker riêng qua một adapter, có kiểm tra loại tệp, kích thước, xoá EXIF/GPS. Chờ duyệt trước khi bật upload ở production; ghi ở workstream.
- Review: chỉ khi booking `COMPLETED`, mỗi booking một review cho xe và một cho tài xế (`UNIQUE`), chỉ chủ booking được viết. Không tạo review giả, không seed review.
- Blog: `DRAFT` → `PENDING_REVIEW` → `PUBLISHED` / `REJECTED`. Chỉ `PUBLISHED` hiện công khai. Tác giả DRIVER chỉ gửi duyệt; ADMIN/STAFF duyệt và xuất bản.

## 9. Giấy tờ xe (Phần 3 của quyết định)

- Loại: `REGISTRATION` (đăng ký), `INSURANCE`, `INSPECTION` (đăng kiểm), `BADGE` (phù hiệu), `TRANSPORT_LICENSE` (giấy phép kinh doanh vận tải), `OTHER`.
- Trạng thái tính từ ngày hết hạn và xác minh:
  - `PENDING_VERIFICATION`: chưa có người xác minh;
  - `EXPIRED`: quá hạn;
  - `EXPIRING`: còn ≤ 30 ngày;
  - `VALID`: còn lại.
- Mốc cảnh báo 30/15/7/1 ngày và quá hạn. Cảnh báo hiển thị trong hệ thống: danh sách, bảng điều khiển, thông báo trong ứng dụng, tính khi đọc. Chưa gửi SMS/email. Không cần job nền (Q-04 chưa duyệt).
- Lịch sử: mỗi lần cập nhật/xác minh ghi audit log (người, thời điểm, trước/sau).

## 10. Tương thích và migration

- Chỉ **thêm** bảng/cột. Không đổi hay xoá cột Charter. `users.branch_id` nullable, nên dữ liệu cũ hợp lệ.
- Mỗi migration: `upgrade → downgrade → upgrade` trên PostgreSQL tạm (tmpfs) bằng owner; toàn bộ test chạy bằng role runtime (`DATABASE_ROLES_RLS.md` mục 9).
- `rls.TENANT_TABLES` thêm các bảng mới. Test `test_every_tenant_table_has_forced_rls_and_one_policy` bắt mọi bảng thiếu RLS.
- Database thật `ai_smart_bus`: không migrate trong quá trình phát triển.
