# HTTPS, chứng chỉ TLS và header bảo mật (TASK 27)

Tài liệu cho người vận hành. Cấu hình liên quan:

| Tệp | Nội dung |
|---|---|
| `deploy/nginx/templates/default.conf.template` | HTTP → HTTPS, máy chủ HTTPS, chặn Host lạ, chặn tài liệu API, proxy `/api` và frontend |
| `deploy/nginx/snippets/tls.conf` | Chỉ cho TLS 1.2/1.3, bộ mã hoá theo hồ sơ Mozilla "intermediate", tắt session ticket |
| `deploy/nginx/snippets/security-headers.conf` | CSP và các header bảo mật |
| `docker-compose.prod.yml` | Cổng 80/443, mount chứng chỉ chỉ-đọc, thư mục ACME, `HSTS_MAX_AGE` |
| `.env.example` | `DOMAIN`, `TLS_CERT_DIR`, `ACME_WEBROOT`, `HSTS_MAX_AGE`, `BACKEND_CORS_ORIGINS` |

> **Trạng thái: NOT TESTED.** Máy phát triển chưa có Docker, domain hay chứng chỉ thật. Chưa có kết nối HTTPS nào được thử. Mục 7 liệt kê những gì đã kiểm được và những gì phải kiểm trên máy chủ thật.

## 1. Cách hoạt động

- **Cổng 80 (HTTP):** chỉ phục vụ `/.well-known/acme-challenge/` (để cấp và gia hạn chứng chỉ). Mọi đường dẫn khác chuyển `301` sang `https://<DOMAIN>`. Đích chuyển hướng luôn là `DOMAIN` đã cấu hình, không lấy theo header `Host` do client gửi.
- **Cổng 443 (HTTPS):** dùng chứng chỉ thật trong `TLS_CERT_DIR`, gồm `fullchain.pem` và `privkey.pem`. **Không có chứng chỉ tự ký dự phòng:** thiếu chứng chỉ thì Nginx không khởi động.
- **Host lạ:** trên HTTP bị đóng kết nối (`444`); trên HTTPS bị từ chối bắt tay TLS (`ssl_reject_handshake`), nên máy quét không nhận được chứng chỉ thật.
- **Tài liệu API:** `/api/v1/docs`, `/api/v1/redoc`, `/api/v1/openapi.json` và `/docs` trả `404` ở proxy. Backend vẫn phục vụ các đường dẫn này nhưng chỉ trong mạng nội bộ của Docker.
- **Header chuyển tiếp:** proxy ghi đè `X-Forwarded-For` bằng IP thật của client và đặt `X-Forwarded-Proto: https`. Backend chỉ tin các header này khi request đến từ IP cố định của proxy (`FORWARDED_ALLOW_IPS = PROXY_IP`).

## 2. Lấy chứng chỉ lần đầu (Let's Encrypt, certbot trên máy chủ)

Điều kiện:
- DNS của `DOMAIN` đã trỏ về IP máy chủ.
- Cổng 80 và 443 mở trên tường lửa.
- Chủ hệ thống đã chọn nhà cấp chứng chỉ. Let's Encrypt là gợi ý, chưa phải quyết định.

Lần đầu chưa có chứng chỉ nên proxy chưa chạy được. Dùng chế độ standalone khi cổng 80 còn trống:

```bash
sudo certbot certonly --standalone -d bus.example.vn --agree-tos -m <email-van-hanh>
```

Sau đó chép chứng chỉ sang `TLS_CERT_DIR` với quyền đọc cho proxy. Proxy chạy bằng uid 101 và **không đọc được** tệp gốc của certbot (chỉ root đọc được):

```bash
sudo install -d -m 750 -o root -g 101 /srv/bus/certs
sudo install -m 640 -o root -g 101 /etc/letsencrypt/live/bus.example.vn/fullchain.pem /srv/bus/certs/fullchain.pem
sudo install -m 640 -o root -g 101 /etc/letsencrypt/live/bus.example.vn/privkey.pem   /srv/bus/certs/privkey.pem
sudo install -d -m 755 /srv/bus/acme
```

Trong `.env`: `TLS_CERT_DIR=/srv/bus/certs`, `ACME_WEBROOT=/srv/bus/acme`.

## 3. Gia hạn tự động

Khi stack đã chạy, cổng 80 do proxy giữ nên chuyển sang chế độ webroot:

```bash
sudo certbot reconfigure --cert-name bus.example.vn --webroot -w /srv/bus/acme   # lần gia hạn sau dùng webroot
sudo certbot renew --dry-run                                                      # thử gia hạn, không đổi chứng chỉ
```

Thêm deploy hook để mỗi lần gia hạn tự chép chứng chỉ và nạp lại Nginx mà không dừng dịch vụ. Tạo tệp `/etc/letsencrypt/renewal-hooks/deploy/ai-smart-bus.sh`:

```bash
#!/bin/sh
set -e
install -m 640 -o root -g 101 /etc/letsencrypt/live/bus.example.vn/fullchain.pem /srv/bus/certs/fullchain.pem
install -m 640 -o root -g 101 /etc/letsencrypt/live/bus.example.vn/privkey.pem   /srv/bus/certs/privkey.pem
cd /srv/bus/app && docker compose -f docker-compose.prod.yml --env-file .env exec -T proxy nginx -s reload
```

Kiểm tra lịch gia hạn bằng `systemctl list-timers | grep certbot`. Đặt nhắc việc kiểm tra ngày hết hạn mỗi tháng, ví dụ bằng `openssl x509 -enddate -noout -in /srv/bus/certs/fullchain.pem`.

## 4. HSTS – bật theo từng bước

HSTS buộc trình duyệt chỉ dùng HTTPS trong `max-age` giây và **không thu hồi được** với những trình duyệt đã ghi nhận. Vì vậy tăng dần:

| Giai đoạn | `HSTS_MAX_AGE` | Khi nào |
|---|---|---|
| Lần đầu | `300` (mặc định) | Ngay khi HTTPS chạy |
| Ổn định | `86400` | Sau vài ngày không lỗi chứng chỉ hay chuyển hướng |
| Lâu dài | `31536000` | Sau khi đã chạy ổn với mức `86400` và đã kiểm tra quy trình gia hạn |

Không dùng `includeSubDomains` hay `preload` khi chưa xác minh **mọi** subdomain đều có HTTPS. Đây là quyết định của chủ hệ thống. Đổi giá trị: sửa `.env` rồi `docker compose ... up -d proxy`.

## 5. Header bảo mật và CSP

| Header | Giá trị | Lý do |
|---|---|---|
| `Content-Security-Policy` | `default-src 'self'`; script chỉ từ chính trang; style thêm `'unsafe-inline'` và Google Fonts; font từ `fonts.gstatic.com`; ảnh và media thêm `data:` / `blob:`; `connect-src 'self'`; `frame-ancestors 'none'`; `object-src 'none'` | Trình duyệt chỉ gọi `/api` cùng nguồn. Gemini do backend gọi |
| `X-Content-Type-Options` | `nosniff` | |
| `X-Frame-Options` | `DENY` | Chống nhúng trang (cùng mục đích với `frame-ancestors`) |
| `Referrer-Policy` | `strict-origin-when-cross-origin` | |
| `Permissions-Policy` | `microphone=(self)`, tắt camera, định vị, thanh toán, USB | Micro cần cho nhập giọng nói của Copilot |
| `Cross-Origin-Opener-Policy` | `same-origin` | |
| `Strict-Transport-Security` | `max-age=${HSTS_MAX_AGE}` | Chỉ có trên HTTPS |

`'unsafe-inline'` cho style là điểm còn nới lỏng: các thư viện giao diện tự chèn thẻ `<style>`. Script vẫn bị khoá hoàn toàn. Mỗi khi đổi thư viện frontend hoặc thêm tài nguyên bên ngoài, phải kiểm lại CSP theo mục 7.

## 6. CORS

Ở production, frontend và API **cùng nguồn** (`https://DOMAIN` và `https://DOMAIN/api`), nên trình duyệt không cần CORS. Backend vẫn bắt buộc khai báo `BACKEND_CORS_ORIGINS` khi `APP_ENV=production` và từ chối `*`. Đặt đúng một nguồn: `["https://bus.example.vn"]`. Backend không bật `allow_credentials`, vì xác thực bằng Bearer token chứ không dùng cookie.

## 7. Kiểm tra

### 7.1 Đã kiểm trong TASK 27 PHASE 3 (máy phát triển, không có Nginx/Docker)

| Kiểm tra | Cách làm | Kết quả |
|---|---|---|
| CORS | Backend chạy `APP_ENV=production` thật (database test, cùng cờ uvicorn với Docker), gửi preflight và request | PASS. Nguồn đã cấu hình được chấp nhận. Nguồn lạ và `Origin: null` bị từ chối (400, không có `Access-Control-Allow-Origin`). Không có `Allow-Credentials`. Không có header `Server`. Lỗi 401/422 không lộ stack trace |
| CSP và header bảo mật | Chrome headless qua một máy chủ thay thế (Node, **không phải Nginx**). Máy chủ này đọc header **trực tiếp từ `security-headers.conf`**, áp quy tắc SPA giống `nginx-spa.conf` và proxy `/api` tới backend production | PASS 40/40: 23 trang (khách, đăng nhập, 18 trang quản trị, 5 trang khách hàng), 32 lần tải trang, **0 vi phạm CSP**. Google Fonts tải được. Đủ 6 header. Không có HSTS trên HTTP. Đối chứng âm: script và `fetch` tới nguồn lạ đều bị CSP chặn |
| Chặn tài liệu API | Qua máy chủ thay thế, cùng biểu thức chính quy với template | PASS: `docs`, `redoc`, `openapi.json` và `/docs` trả 404 |
| SPA fallback và deep link | Mở thẳng từng đường dẫn con | PASS (theo quy tắc của máy chủ thay thế) |

### 7.2 NOT TESTED – phải kiểm trên máy chủ thật

```bash
docker compose -f docker-compose.prod.yml --env-file .env exec proxy nginx -t    # cú pháp
curl -sI http://bus.example.vn/vehicles          # 301 -> https://bus.example.vn/vehicles
curl -sI https://bus.example.vn/                  # 200 + đủ header ở mục 5 + HSTS
curl -sI https://bus.example.vn/api/v1/docs       # 404
curl -sI -H 'Host: other.example' http://<IP-máy-chủ>/   # kết nối bị đóng (444)
openssl s_client -connect <IP-máy-chủ>:443 -servername other.example </dev/null   # handshake bị từ chối
curl -s https://bus.example.vn/api/v1/health      # {"status":"ok",...,"database":"connected"}
```

Ngoài ra:
- Quét TLS bằng công cụ bên ngoài, ví dụ SSL Labs: chỉ TLS 1.2/1.3, chuỗi chứng chỉ đủ.
- Đăng nhập, tải tài liệu (gần 5 MB) và dùng micro qua HTTPS trên Chrome/Edge, Safari, Android, iOS.
- Gia hạn thử bằng `certbot renew --dry-run`.
- Dò lại CSP trong DevTools: tab Console không có dòng "Refused to …".
