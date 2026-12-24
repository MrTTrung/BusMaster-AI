# Mức sẵn sàng phát hành

Cập nhật: 2026-12-24.

| Phạm vi | Kết luận |
|---|---|
| MVP hiện tại (thuê xe, một nhà xe) | **NO-GO cho production.** Docker runtime đạt cục bộ (TASK 28: `READY FOR STAGING VALIDATION`). Chưa có máy chủ Linux staging, domain, chứng chỉ thật, diễn tập rollback và khôi phục. Danh sách đầy đủ: `docs/deployment/PRODUCTION_VALIDATION_CHECKLIST.md` |
| Enterprise | **NOT STARTED** cho phần lớn phân hệ; chờ quyết định Q-01, Q-02, Q-03 (`DEVELOPMENT_PROGRESS.md`) |

## Điều kiện tối thiểu trước production (MVP)

1. Staging Linux với domain và chứng chỉ thật; chạy lại các nhóm E, F, G của checklist.
2. Diễn tập sao lưu và khôi phục trên staging.
3. Chạy lại E2E giao diện và security probe trên staging.
4. Theo dõi lỗi và giám sát cơ bản.
5. Chủ dự án duyệt các quyết định còn mở ảnh hưởng tới vận hành: D-06 (giá), D-11 (huỷ/hoàn tiền).
