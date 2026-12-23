# TASK 25: Báo cáo nghiệm thu AI Smart Bus

| Mục | Giá trị |
|---|---|
| Ngày | 2026-12-23 |
| Nhánh | `feature/frontend-integration` |
| Baseline | `661b4c7` (TASK 24 phase 10), HEAD = `origin/feature/frontend-integration` khi bắt đầu |
| Commit TASK 25 | commit chứa báo cáo này (xem `git log`, thông điệp `TASK 25`) |
| **Trạng thái chung** | **COMPLETE WITH LIMITATIONS** |

Lý do chưa phải COMPLETE:

- Gemini thật mới được duyệt cho 10 câu chat. Phần tài liệu, soạn thảo và server STT ở trạng thái BLOCKED.
- Micro và loa thật chưa được kiểm (NOT TESTED). Chủ dự án sẽ tự kiểm theo `TASK25_VOICE_DEVICE_TEST.md`.

## Baseline và an toàn Git

| Kiểm tra | Kết quả |
|---|---|
| Nhánh | `feature/frontend-integration` |
| HEAD / remote | `661b4c7` = `origin/feature/frontend-integration` |
| Commit TASK 24 `661b4c7` | Có |
| File chưa commit lúc bắt đầu | Chỉ `.agent/`, `.agents/` và ảnh trong `docs/audit/task16-screenshots/`, đều thuộc phiên khác. Đã giữ nguyên, không stage |
| Thao tác cấm | Không reset, clean, stash, amend, force push, `git add .`/`-A`, không merge |

## Kết quả theo giai đoạn

| Giai đoạn | Trạng thái | Cách kiểm chứng | Báo cáo |
|---|---|---|---|
| 1. Regression | **PASS** | Test tự động | bên dưới |
| 2. Gemini thật | **PARTIAL**: chat 10/10 PASS; tài liệu, soạn thảo, STT BLOCKED | Gemini thật (`gemini-3.5-flash-lite`), 15 lời gọi, 26 338 token | `TASK25_GEMINI_VALIDATION.md` |
| 3. Giọng nói thực tế | **NOT TESTED** (thiết bị thật); mock PASS | Chỉ mock | `TASK25_VOICE_DEVICE_TEST.md` |
| 4. Tài liệu | **PASS**, với giới hạn ISSUE-03 | Probe trực tiếp (LLM giả) + unit test | `TASK25_SECURITY_AUDIT.md`, bên dưới |
| 5. Bảo mật và phân quyền | **PASS** (ISSUE-01 đã sửa) | Probe trực tiếp, unit test, Gemini thật | `TASK25_SECURITY_AUDIT.md` |
| 6. Hiệu năng và phục hồi | **PARTIAL**: backend, cache, rate limit, restart đã đo; STT/TTS thật và nhiều worker NOT TESTED | Đo tự động | `TASK25_PERFORMANCE_REPORT.md` |
| 7. UI/UX | **PASS** (ISSUE-02 đã sửa) | E2E Chrome headless, 38/38 | bên dưới |
| 8. Sửa lỗi và regression | **PASS** | 2 lỗi P2 đã sửa, regression đạt | `TASK25_ISSUES_AND_RECOMMENDATIONS.md` |

## Giai đoạn 1: Regression

### Lần đầu, trên baseline `661b4c7`, trước khi sửa

| Bộ kiểm thử | Lệnh | Kết quả |
|---|---|---|
| Backend | `pytest -p no:cacheprovider -q -rs` (DB `ai_smart_bus_test`, `AI_PROVIDER=disabled`) | **535 passed, 2 skipped, 0 failed** (39,7 s) |
| TypeScript | `npx tsc --noEmit` | 0 lỗi |
| Build | `npm run build` | Thành công (7,0 s) |
| TASK 20 E2E | `drive.mjs` | **24/24** |
| TASK 23 E2E | `t23_drive.mjs` | **28/28** |
| TASK 24 E2E | `t24_drive.mjs` | **50/50** |

Có 2 test bị skip, cả hai đã tồn tại từ trước:

- `test_ai.py:316`: DB test có sẵn xe phù hợp.
- `test_users.py:286`: có admin khác đang hoạt động.

### Lần cuối, sau 2 bản sửa

| Bộ kiểm thử | Kết quả |
|---|---|
| Backend | **535 passed, 2 skipped, 0 failed** (36,5 s) |
| TypeScript và build | Đạt |
| TASK 20 / 23 / 24 E2E | **24/24, 28/28, 50/50** |
| TASK 25 E2E UI (`t25_ui.mjs`) | **38/38** |
| TASK 25 probe trực tiếp (`t25_probe.py`) | **92/92** |

Một lần chạy pytest ở giữa có **1 fail**: `test_list_incidents_filters_and_pagination`. Nguyên nhân là dữ liệu E2E của probe còn sót 1 sự cố VEHICLE trong DB test. Sau khi dọn dữ liệu, test pass. Tôi không sửa assertion; vấn đề được ghi lại tại ISSUE-06.

Các script E2E và probe nằm trong thư mục scratchpad của phiên, không commit, vì chúng dùng tài khoản và mật khẩu E2E giả. Dữ liệu E2E đã được dọn sau khi chạy. Mọi server do tôi khởi động (8001, 8002, 3001) đã được dừng.

## Giai đoạn 4: Tài liệu (probe trực tiếp, LLM giả)

| Mục | Kết quả | Trạng thái |
|---|---|---|
| TXT, CSV, DOCX (có bảng), XLSX tiếng Việt có dấu | 201, dấu tiếng Việt giữ nguyên | PASS |
| PDF nhiều trang (12 trang) | 201, `pages=12` | PASS |
| PDF tiếng Việt có dấu | Bộ tạo PDF trong test chỉ hỗ trợ latin-1; chưa có PDF tiếng Việt có nhúng font | NOT TESTED |
| XLSX nhiều sheet | 201, liệt kê đủ "Xe", "Tài xế" | PASS |
| PNG, JPG | 201; ảnh chỉ gửi cho AI khi có đồng ý. Việc xoá metadata được kiểm bằng unit test (ISSUE-10) | PASS (unit test) |
| File sai định dạng (chữ ký, phần mở rộng `.exe`, MIME lệch) | 415 | PASS |
| File hỏng (XLSX) | 400 | PASS |
| File > 5 MB | 413 | PASS |
| PDF 51 trang / CSV 5 001 dòng | Nhận, nhưng chỉ đọc 50 trang / 5 000 dòng, kèm cảnh báo | PASS (hợp đồng đã sửa, ISSUE-08) |
| PDF mã hoá | 400 | PASS |
| DOCX có macro (`vbaProject.bin`) | 400, không thực thi | PASS |
| DOCX có XXE / entity | 400 | PASS |
| Zip bomb (60 KB nén → 60 MB) | 400 | PASS |
| Prompt injection trong tài liệu | Chỉ nằm trong `<document>`, không có công cụ | PASS (mock, cấu trúc) |
| Dữ liệu cá nhân | Phát hiện; SĐT và email được che; **tên và địa chỉ không được che** | PARTIAL (ISSUE-03) |
| Trích dẫn vị trí | Có nhãn ("Dòng 1–5") | PASS (mock) |
| Không bịa nội dung ngoài file | Có kiểm tra trích dẫn (`verified`), nhưng chỉ bằng unit test và mock. Gemini thật **BLOCKED** | PARTIAL |
| Tài khoản khác truy cập tài liệu | 404 với tìm, xoá, hỏi; không có trong danh sách | PASS |
| Không đồng ý gửi | 400, không gọi AI | PASS |

## Giai đoạn 7: UI/UX (E2E Chrome headless)

| Mục | Kết quả | Trạng thái |
|---|---|---|
| 1920 / 1440 / 1366 px | Không tràn; bảng cuộn trong khung riêng; ô nhập nằm trọn | PASS |
| 390 / 375 px (ADMIN) | **Trước khi sửa: khung trò chuyện bị cắt (ISSUE-02).** Sau khi sửa: nằm gọn, bảng cuộn ngang trong khung | PASS sau khi sửa |
| 375 px: tab Tài liệu, tab Soạn thảo, CUSTOMER | Nằm gọn | PASS |
| Đang tải | "Đang xử lý" + nút Dừng | PASS |
| Trạng thái rỗng | Hướng dẫn + câu hỏi gợi ý | PASS |
| Lỗi máy chủ (503) | Thông báo `role=alert`, không có JSON thô, vẫn gửi lại được | PASS |
| Không có quyền | CUSTOMER → trang "Không có quyền truy cập" | PASS |
| Trình duyệt không hỗ trợ giọng nói | Bấm "Nói" thì có thông báo; ô nhập vẫn dùng được (ISSUE-07) | PASS |
| Bàn phím | Tab tới nút micro và ô nhập, có viền focus. Enter gửi câu hỏi. Enter mở hộp xác nhận, focus nằm trong hộp; Esc đóng hộp, focus quay lại nút, không ghi gì | PASS |
| Reduced motion | `animationName = none` khi `prefers-reduced-motion: reduce`. Khi tắt chế độ này thì có `spin` (đối chứng) | PASS (giả lập) |
| Không đọc JSON hay mã kỹ thuật | E2E TASK 24: văn bản gửi TTS không có JSON, UUID, URL | PASS (mock) |
| Chuyển trang khi đang nghe hoặc đọc | Nhận diện bị huỷ; giọng đọc dừng | PASS (mock) |
| Không có lỗi console | 0 | PASS |

## Phân loại bằng chứng

| Loại | Gồm |
|---|---|
| Test tự động | pytest 535; E2E 24 + 28 + 50 + 38; probe 92 |
| Thiết bị thật | **Chưa có** |
| Gemini thật | 10 câu chat (15 lời gọi) |
| Chỉ mock | Micro, loa, reduced motion (giả lập media), injection trong tài liệu và dữ liệu, hỏi đáp tài liệu, soạn thảo |
| Chưa kiểm chứng | PDF tiếng Việt có font nhúng; nhiều worker; xác nhận đang chạy khi restart; tải lâu dài |
| Bị chặn (chưa có quyền hoặc ngân sách) | Gemini với tài liệu, soạn thảo, ảnh; server STT |

## File thay đổi trong TASK 25

| File | Thay đổi |
|---|---|
| `backend/app/schemas/ai_copilot.py` | ISSUE-01: `confirm` chỉ chấp nhận JSON `true` |
| `backend/tests/api/test_ai_copilot_actions.py` | Test cho ISSUE-01 |
| `frontend/src/pages/copilot/CopilotPage.tsx` | ISSUE-02: grid `minmax(0,1fr)` + `min-w-0` |
| `docs/API_INTEGRATION_CONTRACT.md` | §13.2 (giới hạn trang/dòng, zip bomb), §13.5 (body xác nhận) |
| `docs/ai/TASK25_*.md` | 6 báo cáo |

## Lỗi còn tồn tại

Không còn lỗi P0 hoặc P1. Các mục còn mở:

| Mã | Mức | Nội dung |
|---|---|---|
| ISSUE-03 | P2 | Tên và địa chỉ trong tài liệu không được che |
| ISSUE-04 | P2 | Dữ liệu tạm nằm trong bộ nhớ, chỉ chạy đúng với 1 worker |
| ISSUE-05 | P3 | Đoạn UUID trong kết quả trùng lịch |
| ISSUE-06 | P3 | Test incidents phụ thuộc dữ liệu có sẵn |
| ISSUE-07 | P3 | Nút "Nói" vẫn hiện trên trình duyệt không hỗ trợ |
| ISSUE-09 | P3 | Lý do từ chối câu hỏi doanh thu chưa chính xác |
| ISSUE-10 | P3 | Xoá metadata ảnh chỉ được kiểm bằng unit test |

Chi tiết và đề xuất xem tại `TASK25_ISSUES_AND_RECOMMENDATIONS.md`.

## Phần cần chủ dự án nghiệm thu thủ công

1. **Giọng nói trên thiết bị thật**: checklist A–E trong `TASK25_VOICE_DEVICE_TEST.md` (Chrome, Edge, Safari, Android, iOS). Điện thoại cần HTTPS mới dùng được micro.
2. **Ngân sách Gemini cho phần còn lại** (nếu muốn nghiệm thu đầy đủ): hỏi đáp tài liệu, soạn thảo, ảnh, và server STT (nếu định bật).
3. **Quyết định ISSUE-03** (che tên và địa chỉ) và **ISSUE-04** (một worker hay chuyển sang Redis/DB).
4. Xem nhanh câu trả lời Gemini thật trong `TASK25_GEMINI_VALIDATION.md`, để đánh giá giọng văn và độ hữu ích, vì đây là tiêu chí chủ quan.

## Business rules

Không có quy tắc nào bị thay đổi. P-01, P-02, D-08/Q6 cùng các quy tắc huỷ, hoàn tiền, thanh toán, tuyến và ETA vẫn giữ nguyên trạng thái chờ duyệt.
