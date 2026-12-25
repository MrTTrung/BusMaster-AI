# Dữ liệu DEMO cho mạng xã hội vận tải

Dành cho người quản trị môi trường local/staging và người dùng thử. **Không chạy trên production**: lệnh seed từ chối, và backend production từ chối mọi tổ chức demo.

## 1. Có gì trong bản demo

| Mã | Nhà xe hư cấu | Khu vực | Đuôi email |
|---|---|---|---|
| `demo-may-tra` | Mây Trà Bus | Thái Nguyên | `may-tra` |
| `demo-sen-do` | Sen Đỏ Express | Hà Nội | `sen-do` |
| `demo-song-ngoc` | Sóng Ngọc Limousine | Quảng Ninh | `song-ngoc` |
| `demo-lua-vang` | Lụa Vàng Bus | Bắc Ninh | `lua-vang` |
| `demo-canh-buom` | Cánh Buồm Xanh | Hải Phòng | `canh-buom` |
| `demo-nui-cuc` | Núi Cúc Coach | Ninh Bình | `nui-cuc` |

Tổng: 62 tài khoản, 20 xe, 18 tài xế, 12 tuyến, 48 chuyến (6 đang chạy, 12 mở bán, 12 đã lên lịch, 12 hoàn thành, 6 hủy), 108 vé minh họa, 72 đánh giá, 125 lượt thích, 60 bình luận, 22 lượt theo dõi, 24 chuyến đã lưu, 15 bài Journal, 90 thông báo, 9 báo cáo bình luận.

Bảng tin hiện 42 chuyến: chuyến đã hủy không lên bảng tin (quy tắc SM có sẵn), chỉ xem được trong trang quản trị hoặc qua liên kết. Hệ thống không có trạng thái vé "chờ xác nhận" nên demo cũng không có.

## 2. Đăng nhập

Email: `<vai trò>.<đuôi email>@demo.example.com`. Mọi tài khoản dùng chung một mật khẩu, sinh ngẫu nhiên khi seed.

| Vai trò | Phần đầu email | Ví dụ | Vào trang |
|---|---|---|---|
| Quản trị nhà xe | `admin` | `admin.may-tra@demo.example.com` | `/admin/social` để duyệt báo cáo |
| Nhân viên | `nhanvien` | `nhanvien.sen-do@demo.example.com` | `/admin/social` (chỉ xem) |
| Tài xế | `taixe1` đến `taixe3` | `taixe1.nui-cuc@demo.example.com` | `/driver` |
| Hành khách | `khach1` đến `khach5` | `khach1.may-tra@demo.example.com` | `/`, `/notifications`, `/me/activity` |

Mật khẩu nằm trong `tests/e2e/out/social-demo.password` trên máy đã chạy seed. Thư mục này bị Git bỏ qua, lệnh seed không in mật khẩu. Đổi mật khẩu: xóa tệp đó, chạy `reset` rồi `seed`.

Trang không cần đăng nhập: `/` (bảng tin), `/operators`, `/operators/<mã>`, `/members`, `/blog`, `/fleet`.

## 3. Lệnh

Staging:

```bash
scripts/social_demo.sh <staging env> seed --dry-run     # làm thử rồi hoàn tác
scripts/social_demo.sh <staging env> seed --report
scripts/social_demo.sh <staging env> report
scripts/social_demo.sh <staging env> reset              # chỉ xóa nội dung của 6 tổ chức trên
```

Bật trang demo trong file env staging rồi `dcs up -d backend`:

```
PUBLIC_ORGANIZATION_CODE=demo-may-tra
DEMO_NETWORK_ORGANIZATION_CODES=demo-may-tra,demo-sen-do,demo-song-ngoc,demo-lua-vang,demo-canh-buom,demo-nui-cuc
```

Để quay lại demo một nhà xe cũ: `PUBLIC_ORGANIZATION_CODE=demo-busmaster` và bỏ trống biến thứ hai.

Local, trên database thử (role chủ sở hữu, thư mục `backend`): đặt `DEPLOYMENT_ENVIRONMENT=local` và `DATABASE_URL`, rồi `python -m app.cli.seed_social_demo seed --confirm-database <tên database> --credentials-file <tệp ngoài Git>`.

**Giờ chuyến được tính lúc seed.** Sau khoảng hai giờ, chuyến "đang chạy" sẽ quá giờ đến; sau vài ngày, chuyến mở bán đã qua giờ. Chạy lại `seed` không đổi bản ghi cũ. Muốn làm mới trước buổi trình diễn: `reset` rồi `seed`. `reset` xóa cả những gì người dùng thử đã tạo trong 6 tổ chức này.

## 4. Các lớp an toàn

- Seed, report và reset đều từ chối khi `DEPLOYMENT_ENVIRONMENT` không được đặt rõ là `local` hoặc `staging`, hoặc khi `--confirm-database` khác tên database đang nối.
- Chỉ ghi và xóa trong 6 tổ chức có mã trong bộ dữ liệu, mỗi tổ chức được kiểm tra `is_demo` trước. Một công ty thật trùng mã làm lệnh dừng.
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
