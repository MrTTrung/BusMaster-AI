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

Mật khẩu nằm trong `tests/e2e/out/social-demo.password` trên máy đã chạy seed. Thư mục này bị Git bỏ qua, lệnh seed không in mật khẩu. Đổi mật khẩu: xóa tệp đó rồi chạy `refresh` cho cả hai nhóm công ty.

Trang không cần đăng nhập: `/` (bảng tin), `/operators`, `/operators/<mã>`, `/members`, `/blog`, `/fleet`.

## 3. Lệnh

Staging, chạy trong thư mục gốc của dự án:

```bash
python -I scripts/seed_social_demo.py --env-file <staging env> seed --dry-run   # làm thử rồi hoàn tác
python -I scripts/seed_social_demo.py --env-file <staging env> seed --report    # số lượng trước và sau
python -I scripts/seed_social_demo.py --env-file <staging env> report
python -I scripts/seed_social_demo.py --env-file <staging env> reset [--dry-run]
python -I scripts/seed_social_demo.py --env-file <staging env> refresh          # reset rồi seed
```

Mặc định chỉ chạm vào `demo-busmaster`. Thêm `--company partners` để làm việc với sáu nhà xe đối tác.

Bật trang demo trong file env staging:

```
PUBLIC_ORGANIZATION_CODE=demo-busmaster
DEMO_NETWORK_ORGANIZATION_CODES=demo-busmaster,demo-may-tra,demo-sen-do,demo-song-ngoc,demo-lua-vang,demo-canh-buom,demo-nui-cuc
```

rồi `dcs up -d backend` và **`dcs restart proxy`**. Nginx giữ địa chỉ cũ của backend; thiếu bước này trang báo 502.

Local, trên database thử (role chủ sở hữu, thư mục `backend`): đặt `DEPLOYMENT_ENVIRONMENT=local` và `DATABASE_URL`, rồi `python -m app.cli.seed_social_demo seed --confirm-database <tên database> --credentials-file <tệp ngoài Git>`.

**Giờ chuyến được tính lúc seed.** Sau hai đến ba giờ, chuyến "đang chạy" sẽ quá giờ đến; sau vài ngày, chuyến mở bán đã qua giờ. Chạy lại `seed` không đổi bản ghi cũ. Muốn làm mới trước buổi trình diễn: `refresh`.

**`reset` xóa gì.** Với `demo-busmaster`: các dòng do bộ seed này tạo và toàn bộ tương tác mạng xã hội của tổ chức (thích, bình luận, lưu, theo dõi, báo cáo, thông báo); dữ liệu của `seed_staging_demo.py` được giữ. Nếu có dữ liệu khác đang dựa vào dòng demo, lệnh dừng và không xóa gì. Với nhóm đối tác: toàn bộ nội dung của sáu tổ chức đó.

Kiểm tra theo vai trò: `python -I tests/e2e/staging/social_demo_api.py <fullchain.pem>`, sau đó chạy `refresh`.

## 4. Các lớp an toàn

- Seed, report và reset đều từ chối khi `DEPLOYMENT_ENVIRONMENT` không được đặt rõ là `local` hoặc `staging`, hoặc khi `--confirm-database` khác tên database đang nối.
- Chỉ ghi và xóa trong các tổ chức có mã trong bộ dữ liệu, mỗi tổ chức được kiểm tra `is_demo` trước. Một công ty thật trùng mã làm lệnh dừng.
- ID cố định: chạy lại không tạo bản ghi trùng.
- Tài khoản demo chịu RLS như mọi tài khoản: chỉ đọc và ghi trong tổ chức của mình.
- Đặt vé trong tổ chức demo vẫn bị `409 DEMO_NOT_BOOKABLE`. Vé minh họa được CLI ghi thẳng, không qua API; không có thanh toán, hóa đơn hay hoàn tiền.
- Email dùng tên miền dành riêng `example.com`, số điện thoại đầu `0000`, biển số `DEMO-...`. Tranh tự vẽ bằng `scripts/generate_demo_assets.py`, không có ảnh người thật. Tệp tĩnh trong `frontend/public/demo/`, không dùng dịch vụ lưu trữ (Q-04 vẫn mở).

## 5. Mạng demo nhiều nhà xe

`DEMO_NETWORK_ORGANIZATION_CODES` cho trang demo **đọc** gộp các tổ chức demo trong danh sách của máy chủ. Mỗi tổ chức được đọc trong phiên và ngữ cảnh RLS riêng. Backend bỏ qua tổ chức thật có trong danh sách, và tắt hẳn trên production.

Đây không phải quyết định SOC-Q1 (sàn nhiều nhà xe thật), câu hỏi đó vẫn chờ chủ dự án. Vì vậy tài khoản demo chỉ thích, bình luận, lưu, theo dõi được ở nhà xe của mình; ở nhà xe khác giao diện giải thích lý do. Trang `/members` chỉ liệt kê nhân vật hư cấu; hồ sơ công khai của khách thật (SOC-Q6) vẫn chưa làm.

## 6. DEMO SIMULATION

Chuyến demo đang chạy không có GPS và API không trả trạng thái GPS cho tổ chức demo. Trang chuyến có ô "DEMO SIMULATION", mặc định tắt. Khi bật, trình duyệt tự di chuyển biểu tượng qua các điểm dừng của sơ đồ; không ghi, không gửi gì về máy chủ, không trộn với `ride_trip_locations`.

## 7. Thử các trạng thái giao diện

- Trống: trang một nhà xe, lọc "Đang hoạt động" cùng loại xe không chạy lúc đó.
- Đang tải và lỗi: bật "Offline" hoặc "Slow 3G" trong DevTools rồi bấm "Làm mới".
