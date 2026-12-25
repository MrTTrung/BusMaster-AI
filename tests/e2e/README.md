# Bộ E2E TASK 20/23/24/25 và security probe

Tài liệu cho người phát triển và người kiểm thử chạy lại các bộ E2E trên máy Windows. Các công cụ này được dùng ở TASK 20–25 và để nghiệm thu TASK 27 Phase 7. Chúng được đưa vào repo ở TASK 27 Phase 9.

| Thành phần | Tệp | Loại kiểm thử |
|---|---|---|
| Backend E2E | `backend/t25_app.py` (dựa trên `e2e_app.py`, `t23_app.py`, `t24_app.py`) | Ứng dụng FastAPI thật, LLM **giả** cho kết quả cố định, seed/cleanup dữ liệu E2E |
| Chốt chặn database | `backend/e2e_env.py` | Bắt buộc, chạy trước khi import ứng dụng |
| UI TASK 20 | `ui/t20_drive.mjs` | **Giao diện** (Chrome headless qua DevTools) |
| UI TASK 23 | `ui/t23_drive.mjs` | **Giao diện** |
| UI TASK 24 | `ui/t24_drive.mjs` | **Giao diện** |
| UI TASK 25 | `ui/t25_ui.mjs` | **Giao diện** (gồm responsive 1920/1440/1366/390 px) |
| Security probe TASK 25 | `backend/t25_probe.py` | **API** (không phải giao diện), kèm kiểm prompt gửi LLM |

Kết quả của probe là kết quả **API**. Không dùng nó làm bằng chứng E2E giao diện.

## 1. An toàn

- Chỉ chạy trên một database **riêng cho kiểm thử**, tên kết thúc bằng `_test` (mặc định `ai_smart_bus_test`). Seed và cleanup **ghi và xoá** dữ liệu.
- `run-backend.ps1` lấy thông tin đăng nhập trong `backend\.env` (không in ra) và **chỉ thay tên database**. Sau đó `backend/e2e_env.py` dừng chương trình, không làm gì, nếu:
  - `DATABASE_URL` không được đặt;
  - tên database không kết thúc `_test`, hoặc là `ai_smart_bus`, `postgres`, `template0`, `template1`;
  - `current_database()` trên server khác tên trong URL;
  - engine của ứng dụng trỏ tới database khác;
  - `AI_PROVIDER` khác `disabled`.
- **Không gọi LLM thật.** Ứng dụng dùng LLM giả qua `dependency_overrides`. Launcher đặt `AI_PROVIDER=disabled` và thay `AI_API_KEY` bằng giá trị giả.
- Tài khoản E2E có email `e2e.*@example.com`; xe có biển số bắt đầu bằng `E2E`. Cleanup chỉ xoá các dòng này và dữ liệu gắn với chúng.
- **Mật khẩu của tài khoản E2E là ngẫu nhiên**, sinh lại mỗi lần seed. Nó chỉ nằm trong `tests\e2e\out\accounts.json`. Thư mục `out\` bị `.gitignore` chặn và không bao giờ được commit.

## 2. Điều kiện

- Database `ai_smart_bus_test` đã có, ở Alembic head. Tạo và migrate database là việc riêng, cần người có quyền duyệt; bộ công cụ không tự làm.
- `backend\.venv` đã cài `backend\requirements.txt`; `backend\.env` có thông tin kết nối PostgreSQL cục bộ.
- `frontend\node_modules` đã cài (`npm ci`).
- Node.js ≥ 22 (cần `WebSocket` và `import.meta.dirname` có sẵn). Đã chạy với Node 26.
- Google Chrome. Nếu không nằm ở `C:\Program Files\Google\Chrome\Application\chrome.exe`, đặt `$env:CHROME_PATH`.
- Cổng trống: `8001` (backend), `3001` (Vite), `9333`–`9336` (Chrome DevTools).

## 3. Chạy

Mở ba cửa sổ PowerShell trong thư mục repo.

**Cửa sổ 1: dữ liệu và backend**

```powershell
.\tests\e2e\run-backend.ps1 -Action seed      # dọn dữ liệu E2E cũ, seed mới, ghi tests\e2e\out\accounts.json
.\tests\e2e\run-backend.ps1 -Action serve     # backend trên http://127.0.0.1:8001; Ctrl+C để dừng
```

**Cửa sổ 2: frontend**

```powershell
cd frontend
$env:VITE_API_BASE_URL = 'http://127.0.0.1:8001'
npx vite --port 3001 --strictPort --host 127.0.0.1
```

**Cửa sổ 3: các bộ giao diện**

```powershell
.\tests\e2e\run-ui.ps1 -Suite t20
.\tests\e2e\run-ui.ps1 -Suite t23
.\tests\e2e\run-ui.ps1 -Suite t24
.\tests\e2e\run-ui.ps1 -Suite t25
```

Mỗi bộ in từng dòng `PASS`/`FAIL`, ghi `results.json` và ảnh chụp vào `tests\e2e\out\shots\<bộ>\`, rồi thoát mã 0 khi mọi bước đạt.

### Security probe

Probe đếm một số bản ghi trên toàn bảng, và tính số tài liệu đang mở trong RAM của backend. Vì vậy nó **phải chạy trên trạng thái sạch**:

1. Dừng backend (Ctrl+C ở cửa sổ 1).
2. `.\tests\e2e\run-backend.ps1 -Action seed`
3. `.\tests\e2e\run-backend.ps1 -Action serve` (backend mới khởi động)
4. `.\tests\e2e\run-ui.ps1 -Suite t20`. Bộ này tạo các lượt gợi ý xe mà probe kiểm trong log prompt.
5. `.\tests\e2e\run-backend.ps1 -Action probe`. Kết quả ghi vào `tests\e2e\out\t25_probe.json`. Mọi prompt gửi tới LLM giả nằm trong `tests\e2e\out\t25_prompts.jsonl`.

Chạy probe sau các bộ giao diện khác trên **cùng** một backend, hoặc chạy hai lần liền mà không seed lại, sẽ cho FAIL giả do dữ liệu còn sót, không phải do lỗi backend. TASK 27 Phase 7 đã gặp cả hai trường hợp (85/89 và 91/92).

### Kiểm khởi động lại (trạng thái AI trong RAM)

```powershell
.\tests\e2e\run-backend.ps1 -Action restart_prepare   # backend đang chạy: tạo hội thoại + hành động chờ xác nhận
# dừng backend (Ctrl+C) rồi chạy lại: .\tests\e2e\run-backend.ps1 -Action serve
.\tests\e2e\run-backend.ps1 -Action restart_check     # mong đợi: hội thoại 404, xác nhận 404, rows_written 0
```

### Dọn dẹp

```powershell
.\tests\e2e\run-backend.ps1 -Action cleanup
```

Sau đó dừng Vite và backend. Có thể xoá thư mục `tests\e2e\out\`.

## 4. Kết quả tham chiếu (TASK 27, 2026-12-23/24, Windows, PostgreSQL 18.6, Chrome headless)

| Bộ | Kết quả |
|---|---|
| TASK 20 | 24/24 |
| TASK 23 | 28/28 |
| TASK 24 | 55/55 (Phase 9: 1 trong 3 lần FAIL ở bước tải tệp đầu tiên, xem mục 5) |
| TASK 25 giao diện | 38/38 |
| Security probe | 92/92 (trạng thái sạch) |
| Khởi động lại | hội thoại 404, xác nhận 404, 0 bản ghi |

## 5. Giới hạn

- Chỉ chạy trên Windows PowerShell 5.1, với Chrome headless. Chưa chạy trên Linux, Safari, Firefox hay thiết bị di động.
- Cổng cố định (8001, 3001, 9333–9336); chưa chạy song song được.
- **TASK 24 chập chờn (chưa rõ nguyên nhân).** Ở TASK 27 Phase 9, một lần chạy liền t20→t23→t24→t25 cho t24 30 PASS / 8 FAIL. Tệp tải lên đầu tiên (`bao-duong.csv`) không hiện trong danh sách, các bước hỏi tài liệu phía sau hỏng theo. Tệp thứ hai trong cùng lần chạy vẫn tải được. Chạy riêng t24 trên backend mới, và chạy lại cả chuỗi: đều 55/55. Gặp FAIL ở bước này thì ghi lại, rồi chạy lại trên backend mới với dữ liệu seed lại. **Không** sửa assertion.
- Không bao gồm các luồng giao diện cho 401/403/409/422, khôi phục phiên hay hết hạn phiên. Chưa có kịch bản nào cho các luồng này.
- Không bao gồm kiểm thử với Gemini thật. Các công cụ gọi Gemini thật ở TASK 25 được **cố ý để ngoài repo**, vì chúng tốn phí và cần khoá API.

## Bộ STAGING (2026-12-25)

Thư mục `staging/` kiểm cả hệ thống trên stack staging thật (Nginx HTTPS → FastAPI → PostgreSQL RLS, role runtime), không dùng LLM, không dùng database của máy phát triển. Cách dựng staging: `docs/deployment/STAGING.md`.

| Tệp | Loại | Nội dung |
|---|---|---|
| `staging/bootstrap.sh` | Chuẩn bị | Tổ chức `stgb` (công ty thứ hai), tổ chức demo `demo-staging`, 3 ADMIN thử; dừng nếu backend không phải `DEPLOYMENT_ENVIRONMENT=staging` |
| `staging/staging_smoke.py` | Proxy/HTTPS/bảo mật | HTTP 444/301, SNI lạ, TLS 1.1/1.2/1.3, header bảo mật, tài liệu API ẩn, CORS, RBAC, 413, log không chứa query/token/secret |
| `staging/staging_api_e2e.py` | **API** | 61 kiểm tra nghiệp vụ theo 4 vai trò: chi nhánh, ghế, đặt trùng song song, điểm dừng bị thu hồi, demo, blog, chéo công ty, riêng tư tài xế, GPS cũ/trực tiếp, chi phí xe, Charter |
| `staging/staging_ui.mjs` | **Giao diện** | Chrome headless: 4 vai trò, desktop 1440 px và mobile 390 px, loading/empty/error, lỗi tiếng Việt, biểu ngữ DEMO, điều hướng responsive, đặt ghế trên trình duyệt |

| `staging/demo_ui.mjs` | **Giao diện DEMO** | Sau `scripts/seed_staging_demo.py`: trang công khai, ADMIN, STAFF từng chi nhánh, DRIVER, CUSTOMER của tổ chức `demo-busmaster`; desktop và mobile, không rò rỉ dữ liệu công ty khác |

Kết quả ghi vào `out/staging_*.json` và ảnh chụp ở `out/shots/staging/` (bộ DEMO: `out/demo_ui_results.json`, `out/shots/demo/`).
