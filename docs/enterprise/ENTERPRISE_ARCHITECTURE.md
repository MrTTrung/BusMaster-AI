# Kiến trúc Enterprise

Chi tiết kiến trúc hiện tại: `docs/ARCHITECTURE.md`. Tài liệu này ghi cấu trúc thực tế và hướng mở rộng đã đề xuất.

## 1. Hiện tại (code)

| Lớp | Công nghệ | Vị trí |
|---|---|---|
| Frontend | React 18, Vite 6, TypeScript 5.6, Tailwind 3, Radix/shadcn, Motion, Recharts, React Router 7 | `frontend/src` (`pages`, `components`, `services`, `context`, `routes`) |
| API | FastAPI, REST `/api/v1` | `backend/app/api/v1/endpoints` (18 module, 119 route) |
| Nghiệp vụ | Service theo miền | `backend/app/services` (+ `services/ai`) |
| Truy cập dữ liệu | SQLAlchemy 2, repository | `backend/app/repositories`, `backend/app/models` |
| Database | PostgreSQL 18, Alembic | `backend/alembic/versions` (9 migration) |
| AI | Lớp LLM trừu tượng, tắt được (`AI_PROVIDER=disabled`); worker nền trong tiến trình | `services/ai/llm.py`, `core/workers.py` |
| Triển khai | Docker Compose, Nginx reverse proxy, TLS | `docker-compose.prod.yml`, `deploy/nginx`, `backend/Dockerfile`, `frontend/Dockerfile` |

Luồng gọi: endpoint → `require_roles` → service (quy tắc, khoá, audit) → repository → SQLAlchemy.

## 2. Hướng mở rộng (ĐỀ XUẤT, chưa duyệt)

- **Modular monolith.** Mỗi phân hệ mới là một gói miền (`models`, `schemas`, `services`, `endpoints`) có ranh giới rõ; phân hệ chỉ gọi nhau qua service, không truy vấn chéo bảng của nhau.
- **Đa tổ chức (nếu Q-01 được duyệt).** Một schema chung, cột `organization_id` trên mọi bảng nghiệp vụ, Row-Level Security của PostgreSQL làm lớp chặn thứ hai sau kiểm tra trong service; ngữ cảnh tổ chức lấy từ tài khoản ở backend, không lấy từ request.
- **Job nền (nếu Q-04 được duyệt).** Hàng đợi bền vững cho nhắc lịch, thông báo, báo cáo; hiện chỉ có worker trong tiến trình cho AI.
- **Tích hợp ngoài.** Interface adapter cho thanh toán, hoá đơn, SMS, bản đồ, GPS; bản giả chỉ dùng trong test và được đánh dấu rõ.
