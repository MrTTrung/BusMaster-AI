# Kiến trúc bảo mật

Báo cáo chi tiết: `docs/SECURITY_HARDENING_REPORT.md`, `docs/deployment/PRODUCTION_CONFIGURATION.md`, `docs/deployment/HTTPS_TLS.md`.

| Lớp | Hiện tại (code) | Bằng chứng |
|---|---|---|
| Xác thực | JWT, `SECRET_KEY` bắt buộc từ môi trường, khởi động thất bại nếu thiếu/yếu ở production | `core/config.py`, `core/startup.py`; `test_config_secrets.py`, `test_config_security.py` |
| Phân quyền | 4 vai trò, kiểm ở backend từng route; giới hạn theo chủ sở hữu (khách hàng, tài xế) | `api/deps/auth.py`; `test_role_change.py` và các test API |
| Cách ly dữ liệu theo công ty | Lọc ORM đóng khi thiếu ngữ cảnh, gán công ty cho dòng mới, cấm chuyển công ty, khoá ngoại kép | `core/tenancy.py`; `test_tenant_isolation.py`; probe qua proxy Docker |
| Giới hạn tần suất | Có | `core/rate_limit.py`; `test_rate_limit_unit.py` |
| AI | Không gửi định danh thật cho LLM (tham chiếu giả danh), lọc PII tài liệu, xác nhận của người | `test_ai_candidate_refs.py`, `test_ai_documents_pii.py`, `test_ai_safety.py` |
| Log | Không ghi query, body, header nhạy cảm; log Nginx không ghi query/Referer | `core/access_log.py`, `scripts/nginx_log_policy.py` (43 test), TASK 28C runtime |
| Vận chuyển | TLS 1.2/1.3, HSTS, header bảo mật ở Nginx | TASK 28 (cục bộ, chứng chỉ tự ký) |
| Container | Image chạy non-root | TASK 28 |
| Cách ly công ty ở database | Row-Level Security `FORCE` trên mọi bảng nghiệp vụ; backend dùng role runtime (không superuser/BYPASSRLS/owner), production từ chối khởi động nếu sai; ngữ cảnh theo transaction | `docs/deployment/DATABASE_ROLES_RLS.md`, `tests/integration/test_rls.py` |
| Bí mật | `.env` bị ignore; bí mật nằm trong biến môi trường container (thấy được qua `docker inspect`, giới hạn đã biết) | TASK 28 báo cáo |

**Chưa có:** quyền chi tiết theo hành động, mã hoá cột dữ liệu nhạy cảm, theo dõi lỗi tập trung, quét phụ thuộc tự động, kiểm thử xâm nhập độc lập.
