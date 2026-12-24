# Kiến trúc database

Mô tả cột chi tiết: `docs/DATABASE.md`.

## 1. Hiện tại (code)

PostgreSQL 18, SQLAlchemy 2, Alembic. Head migration: `e1a2b3c4d5f6` (đa công ty, 2026-12-24).

| Bảng | Model | Bảng | Model |
|---|---|---|---|
| `users` | `models/user.py` | `schedules` | `models/schedule.py` |
| `customers` | `models/customer.py` | `price_rules` | `models/price_rule.py` |
| `drivers` | `models/driver.py` | `payments` | `models/payment.py` |
| `driver_applications` | `models/driver_application.py` | `refunds` | `models/refund.py` |
| `vehicles` | `models/vehicle.py` | `incidents` | `models/incident.py` |
| `bookings` | `models/booking.py` | `maintenance` | `models/maintenance.py` |
| `trips` | `models/trip.py` | `audit_logs` | `models/audit_log.py` |
| `trip_stops` | `models/trip_stop.py` | `organizations`, `branches` | `models/organization.py` |

Cộng `alembic_version`: 18 bảng. Mọi bảng nghiệp vụ có `organization_id` và khoá ngoại kép (chi tiết `docs/DATABASE.md` §11).

- Khoá chính UUID; thời gian `timestamptz`, lưu UTC (D-09).
- Chống trùng lịch bằng advisory lock của transaction (`services/trip_guard.py`); chưa có ràng buộc exclusion (`tstzrange`/GiST).
- Kiểm thử chỉ trên database tên `*_test` (`backend/tests/conftest.py`); database phát triển `ai_smart_bus` bị chặn.
- Sao lưu/khôi phục: `scripts/db-backup.ps1`, `scripts/db-restore.ps1`.

## 2. Quy tắc migration cho phần mở rộng (ĐỀ XUẤT)

- Thêm cột theo kiểu mở rộng rồi thu hẹp: thêm cột cho phép null, điền dữ liệu, rồi mới đặt `NOT NULL`. Không xoá cột trong cùng bản phát hành với thay đổi code.
- Mọi migration có `downgrade` và được chạy thử `upgrade → downgrade → upgrade` trên database `*_test`.
- Không chạy migration trên database thật khi chưa được chủ dự án cho phép.
- Q-01 đã làm: `organization_id` trên 15 bảng (thêm cột, điền `default`, rồi `NOT NULL`), đã chạy `upgrade → downgrade → upgrade` trên `ai_smart_bus_test` và upgrade trên database Docker có dữ liệu. **Database phát triển `ai_smart_bus` chưa được nâng cấp** (cần chủ dự án chạy `alembic upgrade head` sau khi sao lưu). RLS (lớp thứ hai) đã làm ở migration `f2b3c4d5e6a7`: `docs/deployment/DATABASE_ROLES_RLS.md`.
