# Môi trường STAGING

Staging chạy **cùng image, cùng cấu hình bảo mật** với production (`docker-compose.prod.yml`), chỉ khác ở những điểm trong `docker-compose.staging.yml`. Dùng để kiểm thử toàn hệ thống trước khi nhập dữ liệu doanh nghiệp thật. Kết quả kiểm thử gần nhất: `docs/enterprise/STAGING_VALIDATION_REPORT.md`.

## 1. Khác production ở đâu

| Mục | Production | Staging |
|---|---|---|
| Compose project | `ai-smart-bus` | `ai-smart-bus-staging` |
| Volume database | `ai_smart_bus_pgdata` | `ai_smart_bus_staging_pgdata` |
| `DEPLOYMENT_ENVIRONMENT` | `production` (mặc định) | `staging`, **ghi cứng trong file override**, không đọc từ env |
| `APP_ENV` | `production` | `production` (giữ nguyên: cùng các kiểm tra khi khởi động) |
| Tổ chức demo | Không được tạo, không hoạt động (SM-K-Q3) | Được phép, nhưng không đặt vé/giao dịch được |
| Cổng proxy | 80/443 công khai | `127.0.0.1:28080/28443` |
| Mạng backplane | `172.30.0.0/24`, proxy `172.30.0.10` | `172.31.0.0/24`, proxy `172.31.0.10` |

`scripts/check_deploy_config.py` kiểm các điểm trên (7 kiểm tra `staging:`).

## 2. Bí mật và dữ liệu

- File env **riêng**, nằm ngoài repository, tạo từ `.env.example`. Sinh mật khẩu mới (`python -c "import secrets; print(secrets.token_urlsafe(32))"`), **không** dùng lại mật khẩu, `SECRET_KEY` hay bản sao lưu của production.
- Không sao chép dữ liệu cá nhân từ database thật vào staging. Dữ liệu kiểm thử dùng email `@example.com` và tên có tiền tố `STAGING`/`DEMO`.
- `AI_PROVIDER=disabled` nếu chưa duyệt chi phí AI.
- `scripts/check_prod_env.py <env>` phải báo `OK` (cảnh báo `DEPLOYMENT_ENVIRONMENT=staging` là bình thường).

## 3. Dựng staging

```bash
dcs() { docker compose -f docker-compose.prod.yml -f docker-compose.staging.yml --env-file <staging env> "$@"; }
docker volume create ai_smart_bus_staging_pgdata      # một lần
dcs build
dcs up -d db
dcs run --rm migrate alembic upgrade head
dcs run --rm migrate python -m app.cli.db_roles ensure-runtime-login --name "$APP_DB_USER"
dcs run --rm migrate python -m app.cli.db_roles verify --name "$APP_DB_USER"
dcs run --rm migrate python -m app.cli.schema_audit --runtime-role "$APP_DB_USER"   # phải: 0 lỗi
dcs up -d
```

Chứng chỉ: staging trên máy chủ cần chứng chỉ thật cho tên miền staging (`HTTPS_TLS.md`). Staging cục bộ (máy phát triển) có thể dùng chứng chỉ tự ký cho `bus-staging.localhost`, giữ ngoài repository.

## 4. Kiểm thử

```bash
tests/e2e/staging/bootstrap.sh <staging env>          # tổ chức stgb, demo-staging và 3 ADMIN thử
python -I tests/e2e/staging/staging_smoke.py <thư mục chứa certs/> <staging env>
python -I tests/e2e/staging/staging_api_e2e.py <certs/fullchain.pem> <staging env>
node tests/e2e/staging/staging_ui.mjs                 # sau staging_api_e2e.py
```

- Chạy `staging_api_e2e.py` trước mỗi lần chạy `staging_ui.mjs`: bộ UI đặt ghế trên chuyến do bộ API vừa tạo.
- Đăng ký công khai bị giới hạn 10 lần/IP/giờ (trong bộ nhớ). Chạy bộ API nhiều lần liên tiếp sẽ gặp `429`; khởi động lại backend staging để xoá bộ đếm.
- Kết quả và mật khẩu thử nằm trong `tests/e2e/out/` (git-ignored).

## 5. Sao lưu và khôi phục

Dùng đúng các hàm `bus_backup`, `bus_restore`, `bus_verify_restore` của `PRODUCTION_DEPLOYMENT.md` mục 6, chỉ thay `dc` bằng `dcs`, thư mục sao lưu và file env. Sau khi khôi phục: `db_roles apply-grants`, `db_roles verify`, `schema_audit` (trước `apply-grants`, audit báo thiếu quyền: hệ thống đóng, không mở).

## 6. Không được

- Dùng `DEPLOYMENT_ENVIRONMENT=staging` cho hệ thống kinh doanh thật.
- Trỏ staging vào volume hoặc database của production.
- `docker compose down -v` hay xoá volume khi chưa có bản sao lưu đã khôi phục thử.
