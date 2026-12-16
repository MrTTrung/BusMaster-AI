# AI Smart Bus

Nền tảng đặt xe và điều hành đội xe khách hợp đồng (29–45 chỗ), có trợ lý AI hỗ trợ lập đơn.
Yêu cầu nghiệp vụ: [docs/BUSINESS_ANALYSIS.md](docs/BUSINESS_ANALYSIS.md) · Hợp đồng API: [docs/API_INTEGRATION_CONTRACT.md](docs/API_INTEGRATION_CONTRACT.md) · Quyết định nghiệp vụ: [docs/BUSINESS_DECISION_MATRIX.md](docs/BUSINESS_DECISION_MATRIX.md).

| Phần | Công nghệ |
| --- | --- |
| Frontend | React 18, Vite 5, TypeScript, Tailwind CSS, shadcn/ui (`frontend/`) |
| Backend | Python 3.11, FastAPI, SQLAlchemy 2, Alembic, JWT (`backend/`, API `/api/v1/`) |
| Database | PostgreSQL (đã kiểm thử với PostgreSQL 18) |
| AI | Google Gemini, gọi **chỉ từ backend** |

## Chức năng và phân quyền

| Vai trò | Được dùng |
| --- | --- |
| ADMIN | Toàn bộ trang quản trị `/admin/*`; riêng ADMIN: tạo tài xế, tạo/đổi quy tắc giá, **duyệt/xử lý hoàn tiền** |
| STAFF | Trang quản trị `/admin/*`; tạo yêu cầu hoàn tiền nhưng không duyệt/xử lý |
| DRIVER | `/driver/trips`: chỉ chuyến được phân công cho mình (máy chủ lọc), báo sự cố |
| CUSTOMER | Gửi yêu cầu đặt xe tại `/book` (đặt xe khách vãng lai chưa mở) |

Phân quyền được thực thi ở backend (vai trò đọc từ CSDL ở mỗi request); việc ẩn nút trên giao diện không phải là cơ chế bảo mật.

Nguyên tắc đã chốt (xem [AGENTS.md](AGENTS.md)): AI chỉ tạo **bản nháp**, con người xác nhận; AI không tự hủy đơn, không xác nhận thanh toán; hệ thống chặn trùng xe/tài xế giữa chuyến và lịch điều hành; giờ nghiệp vụ là **Asia/Ho_Chi_Minh**; tiền là Decimal (API trả chuỗi).

## Yêu cầu

- Python 3.11
- Node.js 18 trở lên (kèm npm)
- PostgreSQL 14 trở lên (đã kiểm thử với 18)

## 1. Cơ sở dữ liệu

Tạo hai database: một cho chạy ứng dụng, một **riêng** cho test (test ghi và xóa dữ liệu).

```sql
CREATE DATABASE ai_smart_bus;
CREATE DATABASE ai_smart_bus_test;
```

## 2. Backend

```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate    ·    macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env        # Windows: copy .env.example .env
```

Sửa `backend/.env` (không commit file này):

| Biến | Bắt buộc | Ý nghĩa |
| --- | --- | --- |
| `SECRET_KEY` | Có | Khóa ký JWT, ngẫu nhiên, **ít nhất 32 ký tự**; giá trị giữ chỗ bị từ chối khi khởi động. Tạo: `python -c "import secrets; print(secrets.token_urlsafe(48))"` |
| `DATABASE_URL` | Có | `postgresql+psycopg://USER:PASSWORD@HOST:5432/ai_smart_bus` (hoặc dùng các biến `POSTGRES_*`). Nếu mật khẩu có ký tự đặc biệt, hãy URL-encode. |
| `APP_ENV` | Không | `development` (mặc định) hoặc `production` |
| `BACKEND_CORS_ORIGINS` | Bắt buộc khi `production` | Danh sách origin của frontend, JSON hoặc phân tách bằng dấu phẩy. Không cho phép `*` ở production. Mặc định dev: `http://localhost:3000`, `http://127.0.0.1:3000` |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | Không | Thời hạn token (mặc định 30). Hệ thống chưa có refresh token; `REFRESH_TOKEN_EXPIRE_DAYS` hiện chưa được dùng. |
| `AI_API_KEY` | Không | Khóa Google Gemini. Để trống thì các API AI trả `503` (không bao giờ trả kết quả giả). |
| `AI_MODEL` | Không | Mặc định `gemini-2.5-flash` |

Tạo bảng (migration):

```bash
alembic upgrade head
```

Tạo tài khoản đầu tiên (chưa có API quản lý người dùng; lệnh này chạy trên máy chủ, mật khẩu nhập qua prompt ẩn và không bao giờ được in ra):

```bash
python -m app.cli.create_user --email admin@your-company.vn --full-name "Quản trị viên" --role ADMIN
```

Vai trò: `ADMIN`, `STAFF`, `DRIVER`, `CUSTOMER`. Tài khoản DRIVER cần thêm hồ sơ tài xế (ADMIN tạo ở trang **Đội ngũ tài xế**); tài khoản CUSTOMER cần hồ sơ khách hàng liên kết `user_id` để đặt xe.

Chạy backend:

```bash
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

- Kiểm tra: http://127.0.0.1:8000/health (có trạng thái kết nối DB)
- Tài liệu API: http://127.0.0.1:8000/api/v1/docs

## 3. Frontend

```bash
cd frontend
npm ci
cp .env.example .env        # tùy chọn
npm run dev                 # http://localhost:3000
```

Khi phát triển, để trống `VITE_API_BASE_URL`: Vite chuyển `/api` sang `http://localhost:8000`.
Khi triển khai, đặt `VITE_API_BASE_URL` là URL gốc của backend (ví dụ `https://api.example.com`) **trước khi build**, và thêm origin của frontend vào `BACKEND_CORS_ORIGINS`.

Build production:

```bash
npm run build      # tsc --noEmit + vite build -> frontend/dist
npm run preview    # xem thử bản build
```

## 4. Kiểm thử

Backend test **chỉ chạy** trên database riêng có tên kết thúc bằng `_test`. `tests/conftest.py` dừng ngay (exit 4) nếu thiếu `TEST_DATABASE_URL`, nếu URL trỏ tới DB phát triển trong `.env`, hoặc tới DB có tên bắt đầu bằng `aura`.

```bash
cd backend
# tạo bảng cho DB test (một lần, và sau mỗi migration mới)
DATABASE_URL="postgresql+psycopg://USER:PASSWORD@localhost:5432/ai_smart_bus_test" alembic upgrade head

# PowerShell: $env:TEST_DATABASE_URL="postgresql+psycopg://USER:PASSWORD@localhost:5432/ai_smart_bus_test"
export TEST_DATABASE_URL="postgresql+psycopg://USER:PASSWORD@localhost:5432/ai_smart_bus_test"
python -m pytest -q
```

Test AI không gọi Gemini thật. Một test AI tự bỏ qua (skip) khi DB test có sẵn xe phù hợp với khung giờ của nó.

Frontend:

```bash
cd frontend
npx tsc --noEmit -p tsconfig.json
npm run build
```

Kiểm tra migration (không ghi dữ liệu):

```bash
cd backend
alembic heads      # phải có đúng một head
alembic current    # DB đang ở head
alembic check      # models khớp schema
```

## Cấu trúc thư mục

```
backend/
  app/api/v1/endpoints/   REST endpoints
  app/services/           nghiệp vụ (trip_guard: chặn trùng xe/tài xế; refund: quy trình hoàn tiền)
  app/services/ai/        trợ lý AI (parse bản nháp, kiểm tra xe trống, xác nhận có người duyệt)
  app/cli/                lệnh quản trị chạy trên máy chủ
  alembic/versions/       migration
  tests/                  test API, integration, CLI
frontend/
  src/pages/              admin/, driver/, public/, auth/
  src/services/           gọi API (ánh xạ snake_case <-> camelCase)
  src/components/         ui/ (design system), domain/
docs/                     phân tích nghiệp vụ, kiến trúc, hợp đồng API
```

## Giới hạn hiện tại

- Chưa có API quản lý người dùng, đăng ký khách hàng, refresh token, tra cứu đơn công khai, báo cáo, tuyến đường (hiện là trang "chưa hỗ trợ").
- Không có cổng thanh toán: thanh toán và hoàn tiền là ghi nhận nghiệp vụ; trạng thái `REFUNDED`/`PARTIALLY_REFUNDED` chỉ do quy trình hoàn tiền đặt.
- Trạng thái đơn, thanh toán và lịch điều hành vẫn là chữ tự do (quyết định D-10 còn mở); trạng thái chuyến và hoàn tiền có tập giá trị cố định.
- Xem thêm phần "Known issues" trong báo cáo phát hành.
