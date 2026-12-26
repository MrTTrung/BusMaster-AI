# Dữ liệu DEMO cho mạng xã hội vận tải

Dành cho người quản trị môi trường local/staging và người dùng thử. **Không chạy trên production**: lệnh seed từ chối, và backend production từ chối mọi tổ chức demo.

## 1. Có gì trong bản demo

**Nhà xe chính: `demo-busmaster`** ("[DEMO] Nhà xe BusMaster"). Tổ chức này đã có sẵn dữ liệu từ `scripts/seed_staging_demo.py`; bộ seed mạng xã hội thêm phần còn lại.

| Dữ liệu | Có sẵn | Thêm mới | Tổng |
|---|---|---|---|
| ADMIN / STAFF / DRIVER / CUSTOMER | 1 / 2 / 5 / 8 | 1 / 1 / 10 / 22 | 2 / 3 / 15 / 30 |
| Xe | 6 | 14 | 20 |
| Chuyến đi chung | 11 | 40 (10 đã lên lịch, 10 mở bán, 8 đang chạy, 8 hoàn thành, 4 hủy) | 51 |
| Bài Journal | 6 | 20 | 26 |
| Thích / bình luận / theo dõi / lưu | 0 | 144 / 65 / 30 / 30 | như bên trái |
| Thông báo / báo cáo bình luận | 0 | 20 / 7 | như bên trái |
| Vé minh họa / đánh giá | 0 | 90 / 48 | như bên trái |

Mỗi tài xế trong hệ thống bắt buộc có một tài khoản, nên 15 tài xế nghĩa là 15 tài khoản DRIVER, không phải 12.

**Sáu nhà xe đối tác** (`--company partners`), mỗi nhà xe là một tổ chức demo riêng, có 8 chuyến, 3 tài xế, 3 hoặc 4 xe:

| Mã | Nhà xe hư cấu | Khu vực | Đuôi email |
|---|---|---|---|
| `demo-may-tra` | Mây Trà Bus | Thái Nguyên | `may-tra` |
| `demo-sen-do` | Sen Đỏ Express | Hà Nội | `sen-do` |
| `demo-song-ngoc` | Sóng Ngọc Limousine | Quảng Ninh | `song-ngoc` |
| `demo-lua-vang` | Lụa Vàng Bus | Bắc Ninh | `lua-vang` |
| `demo-canh-buom` | Cánh Buồm Xanh | Hải Phòng | `canh-buom` |
| `demo-nui-cuc` | Núi Cúc Coach | Ninh Bình | `nui-cuc` |

Không có trong demo, vì quy tắc hiện tại không cho phép: vé "chờ xác nhận" (không có trạng thái này), chuyến đã hủy trên bảng tin (chỉ xem trong trang quản trị hoặc qua liên kết), bài viết do khách tự đăng (SOC-Q5; khách hỏi đáp bằng bình luận), thanh toán.

## 2. Đăng nhập

Email: `<vai trò>.<đuôi email>@demo.example.com`, nhà xe chính dùng đuôi `busmaster`. Mọi tài khoản dùng chung một mật khẩu, sinh ngẫu nhiên khi seed.

| Vai trò | Phần đầu email | Ví dụ | Vào trang |
|---|---|---|---|
| Quản trị nhà xe | `admin` | `admin.busmaster@demo.example.com` | `/admin/social` để duyệt báo cáo |
| Nhân viên | `nhanvien` | `nhanvien.busmaster@demo.example.com` | `/admin/social` (chỉ xem, trong chi nhánh mình) |
| Tài xế | `taixe1` đến `taixe10` (đối tác: đến `taixe3`) | `taixe1.busmaster@demo.example.com` | `/driver/rides` |
| Hành khách | `khach1` đến `khach22` (đối tác: đến `khach5`) | `khach1.busmaster@demo.example.com` | `/`, `/notifications`, `/me/activity` |

Mật khẩu nằm trong `tests/e2e/out/social-demo.password` trên máy đã chạy seed. Thư mục này bị Git bỏ qua, lệnh seed không in mật khẩu. Chạy lại seed không đổi mật khẩu của tài khoản đã có, vì vậy giữ tệp này cẩn thận.

Trang không cần đăng nhập: `/` (bảng tin), `/operators`, `/operators/<mã>`, `/members`, `/blog`, `/fleet`.

## 3. Lệnh

Staging, chạy trong thư mục gốc của dự án:

```bash
python -I scripts/seed_social_demo.py --env-file <staging env> seed --dry-run   # làm thử rồi hoàn tác
python -I scripts/seed_social_demo.py --env-file <staging env> seed --report    # số lượng trước và sau
python -I scripts/seed_social_demo.py --env-file <staging env> report
python -I scripts/seed_social_demo.py --env-file <staging env> activity --dry-run  # sẽ làm gì, không ghi
python -I scripts/seed_social_demo.py --env-file <staging env> activity            # đưa chuyến đi tiếp, thêm chuyến mới
python -I scripts/seed_social_demo.py --env-file <staging env> history             # lịch sử đã tích lũy
```

`seed` và `report` mặc định chỉ chạm vào `demo-busmaster`; thêm `--company partners` để làm việc với sáu nhà xe đối tác. `activity` và `history` luôn gồm cả bảy nhà xe.

Bật trang demo trong file env staging:

```
PUBLIC_ORGANIZATION_CODE=demo-busmaster
DEMO_NETWORK_ORGANIZATION_CODES=demo-busmaster,demo-may-tra,demo-sen-do,demo-song-ngoc,demo-lua-vang,demo-canh-buom,demo-nui-cuc
```

rồi `dcs up -d backend` và **`dcs restart proxy`**. Nginx giữ địa chỉ cũ của backend; thiếu bước này trang báo 502.

Local, trên database thử (role chủ sở hữu, thư mục `backend`): đặt `DEPLOYMENT_ENVIRONMENT=local` và `DATABASE_URL`, rồi `python -m app.cli.seed_social_demo seed --confirm-database <tên database> --credentials-file <tệp ngoài Git>`.

Kiểm tra theo vai trò: `python -I tests/e2e/staging/social_demo_api.py <fullchain.pem>`. Mỗi lần chạy để lại một bình luận đã ẩn và một báo cáo trong `demo-busmaster`.

## 4. Lịch sử tích lũy và chuyến mới

Dữ liệu demo được giữ lâu dài. Dùng `activity` để làm mới; không dùng `reset`.

**Vòng đời.** Hệ thống không tự đổi trạng thái chuyến. `activity` thay tài xế demo được phân công thực hiện từng bước bằng đúng các hàm nghiệp vụ mà API dùng: bắt đầu, ghi đến và rời từng điểm dừng, cho khách lên, đánh dấu không có mặt, cho khách xuống, rồi hoàn thành. Một chuyến chỉ thành COMPLETED khi:

1. đang IN_PROGRESS;
2. mọi điểm dừng đã được ghi, theo thứ tự, và giờ kế hoạch của các điểm đó đã qua;
3. không còn vé BOOKED hoặc BOARDED.

Chuyến không đủ điều kiện giữ nguyên và hiện trong mục `blocked` của kết quả. Ví dụ: chuyến có vé của người không phải khách demo phải do người xử lý vé đó trước. Chỉ chuyến có tài xế là tài khoản demo hư cấu mới được xử lý.

Giờ ghi trên chuyến và điểm dừng là giờ mô phỏng: giờ kế hoạch cộng 0 đến 4 phút. Nhật ký kiểm toán ghi giờ thật. Không ghi tọa độ GPS, thanh toán hay hóa đơn.

**Chuyến mới.** Với mỗi ngày trong khoảng cấu hình, lệnh đếm mọi chuyến đã có của ngày đó, rồi chỉ tạo phần còn thiếu qua `create_trip`: điểm dừng đã duyệt, xe và tài xế không trùng lịch. Chuyến khởi hành trong 36 giờ tới được mở bán, kèm vài vé minh họa, lượt thích và câu hỏi. Chạy hai lần liền nhau, lần hai không tạo gì.

**Không mất dữ liệu.** Lệnh không xóa chuyến, bài đăng hay tương tác, và không hủy chuyến hay vé. Chuyến đã hoàn thành vẫn ở trên bảng tin cùng bình luận và lượt thích của nó. Chạy lại `seed` cũng chỉ thêm dòng còn thiếu; lượt thích, lưu hoặc theo dõi mà người dùng đã bỏ không bị thêm lại.

**Lịch tự động.** Dịch vụ `demo-activity` chỉ có trong `docker-compose.staging.yml`, không chạy cùng `dcs up -d` và **mặc định tắt**. Để bật, đặt trong file env staging:

| Biến | Mặc định | Giới hạn | Ý nghĩa |
|---|---|---|---|
| `DEMO_ACTIVITY_ENABLED` | `false` | | Bật hoặc tắt |
| `DEMO_ACTIVITY_INTERVAL_SECONDS` | 600 | 60 đến 86400 | Khoảng cách giữa hai lần chạy |
| `DEMO_ACTIVITY_HORIZON_DAYS` | 3 | 1 đến 7 | Số ngày tới cần có chuyến |
| `DEMO_ACTIVITY_TRIPS_PER_DAY` | 6 | 1 đến 12 | Số chuyến mỗi ngày của `demo-busmaster` |
| `DEMO_ACTIVITY_PARTNER_TRIPS_PER_DAY` | 2 | 1 đến 6 | Số chuyến mỗi ngày của từng đối tác |
| `DEMO_ACTIVITY_MAX_NEW_TRIPS` | 12 | 1 đến 50 | Chuyến mới tối đa mỗi nhà xe trong một lần chạy |

```bash
dcs --profile demo-activity up -d --no-deps demo-activity   # bật, hoặc áp dụng cấu hình mới
dcs --profile demo-activity logs demo-activity              # kết quả từng lần chạy
dcs --profile demo-activity stop demo-activity              # tắt
```

Dịch vụ từ chối chạy khi môi trường không phải staging. Hai lần chạy không thể chồng lên nhau (khóa trong database).

**`reset` là lệnh phá hủy.** Lệnh bị từ chối nếu thiếu `--delete-history`; `reset --dry-run` chỉ đếm. Với `demo-busmaster`, lệnh xóa các dòng do bộ seed mạng xã hội tạo và toàn bộ tương tác, giữ dữ liệu của `seed_staging_demo.py`; nếu dữ liệu khác, gồm vé và đánh giá do `activity` thêm, đang dựa vào dòng demo thì lệnh dừng và không xóa gì. Với nhóm đối tác, lệnh xóa toàn bộ nội dung của sáu tổ chức. Lệnh `refresh` cũ đã bị bỏ.

## 5. Các lớp an toàn

- Seed, report và reset đều từ chối khi `DEPLOYMENT_ENVIRONMENT` không được đặt rõ là `local` hoặc `staging`, hoặc khi `--confirm-database` khác tên database đang nối.
- Chỉ ghi và xóa trong các tổ chức có mã trong bộ dữ liệu, mỗi tổ chức được kiểm tra `is_demo` trước. Một công ty thật trùng mã làm lệnh dừng.
- Seed dùng ID cố định: chạy lại không tạo bản ghi trùng. `activity` chạy bằng role runtime, chịu RLS như API.
- Tài khoản demo chịu RLS như mọi tài khoản: chỉ đọc và ghi trong tổ chức của mình.
- Đặt vé trong tổ chức demo vẫn bị `409 DEMO_NOT_BOOKABLE`. Vé minh họa được CLI ghi thẳng, không qua API; không có thanh toán, hóa đơn hay hoàn tiền.
- Email dùng tên miền dành riêng `example.com`, số điện thoại đầu `0000`, biển số `DEMO-...`. Tranh tự vẽ bằng `scripts/generate_demo_assets.py`, không có ảnh người thật. Tệp tĩnh trong `frontend/public/demo/`, không dùng dịch vụ lưu trữ (Q-04 vẫn mở).

## 6. Mạng demo nhiều nhà xe

`DEMO_NETWORK_ORGANIZATION_CODES` cho trang demo **đọc** gộp các tổ chức demo trong danh sách của máy chủ. Mỗi tổ chức được đọc trong phiên và ngữ cảnh RLS riêng. Backend bỏ qua tổ chức thật có trong danh sách, và tắt hẳn trên production.

Đây không phải quyết định SOC-Q1 (sàn nhiều nhà xe thật), câu hỏi đó vẫn chờ chủ dự án. Vì vậy tài khoản demo chỉ thích, bình luận, lưu, theo dõi được ở nhà xe của mình; ở nhà xe khác giao diện giải thích lý do. Trang `/members` chỉ liệt kê nhân vật hư cấu; hồ sơ công khai của khách thật (SOC-Q6) vẫn chưa làm.

## 7. DEMO SIMULATION

Chuyến demo đang chạy không có GPS và API không trả trạng thái GPS cho tổ chức demo. Trang chuyến có ô "DEMO SIMULATION", mặc định tắt. Khi bật, trình duyệt tự di chuyển biểu tượng qua các điểm dừng của sơ đồ; không ghi, không gửi gì về máy chủ, không trộn với `ride_trip_locations`.

## 8. Thử các trạng thái giao diện

- Trống: trang một nhà xe, lọc "Đang hoạt động" cùng loại xe không chạy lúc đó.
- Đang tải và lỗi: bật "Offline" hoặc "Slow 3G" trong DevTools rồi bấm "Làm mới".
