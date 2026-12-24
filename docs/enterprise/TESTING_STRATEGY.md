# Chiến lược kiểm thử

## 1. Bộ kiểm thử hiện có

| Bộ | Lệnh | Kết quả gần nhất |
|---|---|---|
| Backend unit + API + integration | `backend\.venv\Scripts\python.exe -m pytest -q` với `TEST_DATABASE_URL` trỏ tới `ai_smart_bus_test`, `AI_PROVIDER=disabled` | 2026-12-24: **667 passed, 2 skipped** (sau đa công ty) |
| Frontend kiểu và build | `npm run build` trong `frontend` (`tsc --noEmit && vite build`) | 2026-12-24: đạt |
| Frontend component/unit | `npm test` trong `frontend` (vitest + Testing Library, jsdom; service được mock trong test, không gọi API) | 2026-12-24: **11/11** |
| Kiểm tĩnh triển khai | `python scripts/check_deploy_config.py` | 2026-12-24: 50/50 |
| Chính sách log Nginx | `python -m unittest discover -s scripts/tests` | 2026-12-24: 43/43 |
| E2E giao diện (TASK 20/23/24/25) và security probe | `tests/e2e/README.md` | TASK 27 Phase 9; **không chạy lại** 2026-12-24. TASK 24 có 1 lần chập chờn chưa rõ nguyên nhân |
| Docker runtime | Quy trình TASK 28 | TASK 28/28C: đạt. 2026-12-24 sau đa công ty: migration trên database có dữ liệu, smoke 35/35, probe cách ly qua proxy đạt; UI smoke và E2E **không chạy lại** |

## 2. Quy tắc

- Kiểm thử chỉ chạy trên database `*_test`; `conftest.py` từ chối database phát triển và kiểm `current_database()`.
- Không gọi LLM thật trong test.
- Mỗi phân hệ mới cần: test service (quy tắc nghiệp vụ, transaction), test API (mã lỗi, validation), test phân quyền (mỗi vai trò được/không được), test migration (`upgrade`/`downgrade` trên `*_test`).
- Không ghi `PASS` nếu chưa chạy; kết quả API không được ghi thành bằng chứng E2E giao diện.
- Nhãn trạng thái: `IMPLEMENTED`, `TESTED`, `VERIFIED`, `NOT TESTED`, `BLOCKED`, `PRODUCTION READY` (`MODULE_IMPLEMENTATION_MATRIX.md`).

## 3. Thiếu

- Component test mới có cho trang Công ty & chi nhánh; các trang cũ chưa có.
- E2E chưa tự động trong CI; chưa có CI.
- Kiểm thử tải và diễn tập khôi phục trên staging.
