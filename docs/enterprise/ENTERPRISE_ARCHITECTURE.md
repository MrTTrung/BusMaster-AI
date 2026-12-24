# Kiến trúc Enterprise

Chi tiết kiến trúc hiện tại: `docs/ARCHITECTURE.md`. Tài liệu này ghi cấu trúc thực tế và hướng mở rộng đã đề xuất.

## 1. Hiện tại (code)

| Lớp | Công nghệ | Vị trí |
|---|---|---|
| Frontend | React 18, Vite 6, TypeScript 5.6, Tailwind 3, Radix/shadcn, Motion, Recharts, React Router 7 | `frontend/src` (`pages`, `components`, `services`, `context`, `routes`) |
| API | FastAPI, REST `/api/v1` | `backend/app/api/v1/endpoints` (19 module, 127 route) |
| Nghiệp vụ | Service theo miền | `backend/app/services` (+ `services/ai`) |
| Truy cập dữ liệu | SQLAlchemy 2, repository | `backend/app/repositories`, `backend/app/models` |
| Database | PostgreSQL 18, Alembic | `backend/alembic/versions` (10 migration) |
| AI | Lớp LLM trừu tượng, tắt được (`AI_PROVIDER=disabled`); worker nền trong tiến trình | `services/ai/llm.py`, `core/workers.py` |
| Triển khai | Docker Compose, Nginx reverse proxy, TLS | `docker-compose.prod.yml`, `deploy/nginx`, `backend/Dockerfile`, `frontend/Dockerfile` |

Luồng gọi: endpoint → `require_roles` (đọc tài khoản, gắn công ty vào session) → service (quy tắc, khoá, audit) → repository → SQLAlchemy (lọc theo công ty, `core/tenancy.py`).

## 2. Hướng mở rộng

- **Modular monolith.** Mỗi phân hệ mới là một gói miền (`models`, `schemas`, `services`, `endpoints`) có ranh giới rõ; phân hệ chỉ gọi nhau qua service, không truy vấn chéo bảng của nhau.
- **Đa tổ chức (Q-01, ĐÃ LÀM hai lớp).** Một schema chung, `organization_id` trên mọi bảng nghiệp vụ; lọc và gán công ty ở session ORM, đóng khi thiếu ngữ cảnh; khoá ngoại kép ở DB. Lớp thứ hai: Row-Level Security PostgreSQL (`FORCE`, ngữ cảnh theo transaction, backend dùng role runtime không bypass được; `docs/deployment/DATABASE_ROLES_RLS.md`).
- **Job nền (CHƯA DUYỆT, Q-04 chỉ duyệt khung test frontend).** Nhắc lịch, thông báo, báo cáo định kỳ cần duyệt gói; hiện chỉ có worker trong tiến trình cho AI.
- **Tích hợp ngoài.** Interface adapter cho thanh toán, hoá đơn, SMS, bản đồ, GPS; bản giả chỉ dùng trong test và được đánh dấu rõ.
