# Kiến trúc API

Hợp đồng chi tiết từng endpoint: `docs/API_INTEGRATION_CONTRACT.md`; đặc tả gốc: `docs/API_SPEC.md`.

## 1. Hiện tại (code)

| | |
|---|---|
| Phiên bản | Tiền tố `/api/v1` (`backend/app/api/v1/router.py`); 19 module, 127 route (tính cả alias có dấu `/`) |
| Xác thực | JWT Bearer ở header `Authorization` (`core/security.py`, `endpoints/auth.py`) |
| Phân quyền | `Depends(require_roles(...))` ở từng route; vai trò đọc lại từ DB |
| Kiểm tra đầu vào | Pydantic schema (`backend/app/schemas`, `schemas/validators.py`) |
| Giới hạn tần suất | `core/rate_limit.py` |
| Tài liệu OpenAPI | Tắt ở production (Nginx trả 404 cho `/api/v1/docs`, `redoc`, `openapi.json`) |
| Ghi log | Access log không ghi query (`core/access_log.py`) |

| Module | Route | Module | Route |
|---|---|---|---|
| `ai` | 10 | `incidents` | 5 |
| `ai_copilot` | 17 | `maintenance` | 5 |
| `audit_logs` | 1 | `payments` | 6 |
| `auth` | 6 | `price_rules` | 7 |
| `bookings` | 8 | `refunds` | 6 |
| `customers` | 8 | `schedules` | 7 |
| `driver_applications` | 7 | `trips` | 8 |
| `drivers` | 7 | `users` | 5 |
| `health` | 1 | `vehicles` | 5 |
| `organizations` | 8 | | |

Cách ly theo công ty áp dụng cho mọi endpoint: `docs/API_INTEGRATION_CONTRACT.md` §15.

## 2. Quy ước cho endpoint mới (ĐỀ XUẤT)

Giữ phong cách hiện có: route dưới `/api/v1/<tài nguyên>`, phân quyền bằng `require_roles`, phân trang và lọc như các endpoint danh sách hiện có, mã lỗi 400/401/403/404/409/422 như `API_INTEGRATION_CONTRACT.md`. Thao tác tạo có hậu quả tài chính cần khoá idempotency. Mọi endpoint mới phải được thêm vào `API_INTEGRATION_CONTRACT.md` trong cùng commit.
