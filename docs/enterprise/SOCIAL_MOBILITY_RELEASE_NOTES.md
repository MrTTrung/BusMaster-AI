# Social Mobility: ghi chú phát hành (2026-12-25)

Nhánh `feature/social-mobility-expansion`, tách từ `a43c4dc`. Chưa push, chưa merge, chưa triển khai.

## Có gì mới

| Trang | Nội dung |
|---|---|
| `/` | Bảng tin chuyến thật ở đầu trang, bộ lọc trạng thái, tuyến và loại xe; thẻ nhà xe; bài Journal mới. Các phần giới thiệu cũ giữ nguyên bên dưới |
| `/trips/:id` | Chi tiết chuyến, sơ đồ tuyến toàn màn hình, bình luận. Khách có vé trên chuyến đang chạy xem được vị trí chính xác qua API live có sẵn |
| `/operator` | Hồ sơ nhà xe, nút theo dõi |
| `/notifications`, `/me/activity` | Thông báo; chuyến đã lưu và bình luận của chính mình |
| `/admin/social` | Hàng đợi báo cáo bình luận |

Thay đổi ở trang cũ: `/rides` nhận sẵn điểm đón, điểm đến, ngày từ bài đăng; khách đã đăng nhập có thêm một hàng liên kết riêng dưới thanh điều hướng trên màn hình rộng.

## Phải làm trước khi chạy backend mới

**Chạy migration `b2d4f6a8c0e2` trước, khởi động backend mới sau.** Backend mới ghi thông báo trong cùng transaction khi mở, bắt đầu, hoàn thành hoặc huỷ chuyến, khi xe rời điểm dừng và khi duyệt bài Journal lần đầu. Thiếu bảng `notifications` thì các thao tác đó lỗi. Migration chỉ thêm 6 bảng mới, không sửa bảng cũ. Chạy trên DB thật cần backup và phê duyệt riêng.

Quay lui: chạy lại backend cũ là đủ, 6 bảng mới không ảnh hưởng nó. `alembic downgrade d3e5f7a9b1c4` sẽ **xoá** toàn bộ bình luận, lượt thích, theo dõi và thông báo.

## Kết quả kiểm thử

| Hạng mục | Kết quả |
|---|---|
| Backend pytest, role runtime, RLS thật | 828/828 (11 test mới) |
| Migration upgrade, downgrade, upgrade trên DB tạm | Đạt |
| `schema_audit` | 0 lỗi, 30 cảnh báo (khoá ngoại chưa có index) |
| vitest | 80/80 (12 test mới) |
| `tsc`, `vite build` | Đạt |
| Trình duyệt thật (Chrome, 1440, 1024, 390 px) với DB tạm | 27/27 bước |
| E2E staging | **Chưa chạy**: image staging chưa có code mới |

## Giới hạn đã biết

- Bộ đếm chống spam nằm trong bộ nhớ của từng tiến trình backend. Chạy nhiều tiến trình thì giới hạn thực tế nhân lên theo số tiến trình.
- Bảng thông báo chưa có chính sách xoá dữ liệu cũ.
- Phần chờ quyết định: xem `SOCIAL_MOBILITY_SPEC.md` mục 3.

## Bổ sung: dữ liệu DEMO

Bộ dữ liệu 6 nhà xe hư cấu, lệnh seed/report/reset, trang `/operators`, `/operators/:slug`, `/members` và chế độ DEMO SIMULATION. Hướng dẫn, cách đăng nhập và giới hạn: `SOCIAL_DEMO.md`. Không có migration mới. Mặc định tắt: khi không đặt `DEMO_NETWORK_ORGANIZATION_CODES`, trang của công ty thật giữ nguyên hành vi.

### Sửa lỗi: `/admin/social` báo HTTP 500 (2026-12-26)

- **Nguyên nhân.** Backend của nhánh này được khởi động với database chưa chạy migration `b2d4f6a8c0e2`. Truy vấn báo cáo gặp `UndefinedTable: relation "social_reports" does not exist`. Quyền, RLS và cách giao diện đọc phản hồi không có lỗi.
- **Cách sửa đúng.** Chạy migration cho database đó (database thật cần backup và phê duyệt riêng).
- **Thay đổi trong code.** Khi khởi động, backend so bảng và cột cần có với database: production từ chối chạy, môi trường phát triển ghi lỗi nêu tên bảng thiếu. Yêu cầu chạm vào bảng thiếu trả `503 DATABASE_NOT_MIGRATED` kèm câu giải thích tiếng Việt; traceback vẫn nằm trong log.

## Dữ liệu DEMO tích lũy lâu dài

- Lệnh mới `activity`: hoàn thành chuyến quá giờ theo đúng vòng đời, tạo thêm chuyến tương lai, không xóa gì.
- Dịch vụ `demo-activity` chỉ có trên staging, mặc định tắt, có giới hạn số lượng.
- `reset` cần `--delete-history`; `refresh` đã bị bỏ.
- Không có migration và không đổi API. Chi tiết: `SOCIAL_DEMO.md` §4.
