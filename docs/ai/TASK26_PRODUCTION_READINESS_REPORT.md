# TASK 26 – Sẵn sàng production và gia cố cuối

Ngày: 2026-12-23 · Nhánh: `feature/frontend-integration` · Baseline: `7ab3343` · Commit cuối: xem `git log` (commit TASK 26 ngay sau baseline).

Trạng thái dùng trong báo cáo: PASS / FAIL / PARTIAL / NOT TESTED / BLOCKED. Mức độ: P0 (chặn) đến P3 (nhỏ).

## 1. Kết luận

**NO-GO cho production thật vào lúc này.**

Phần mã đã đạt: mọi ISSUE-03 đến ISSUE-10 trong phạm vi đã được sửa và kiểm thử, hồi quy tự động đạt. Nhưng các điều kiện vận hành và thiết bị chưa có bằng chứng:

| Điều kiện còn thiếu | Mức | Trạng thái |
|---|---|---|
| Sao lưu và khôi phục PostgreSQL chưa từng được chạy thử | P1 | NOT TESTED |
| Chưa có cấu hình triển khai production (Dockerfile, reverse proxy, HTTPS, process manager chạy đúng 1 worker) | P1 | NOT TESTED (không có trong repo) |
| Micro và loa trên thiết bị thật (Chrome/Edge/Safari, Android, iOS) | P2 | NOT TESTED |
| Gemini thật cho tài liệu, ảnh và soạn thảo (TASK 25 chỉ duyệt 10 câu chat) | P2 | BLOCKED (chưa có ngân sách được duyệt) |

Khi đủ 4 điều kiện trên và chủ dự án duyệt, có thể đánh giá lại thành GO. Báo cáo này không kết luận GO chỉ dựa trên test tự động.

## 2. Các vấn đề đã sửa

| Mã | Mức (TASK 25) | Đã làm | Bằng chứng | Trạng thái |
|---|---|---|---|---|
| ISSUE-03 | P2 | Thêm `pii.py`: che email, SĐT, dãy số, họ tên (có nhãn, có danh xưng, chuỗi bắt đầu bằng họ Việt, có hoặc không dấu, cột "Họ tên"/"Name") và địa chỉ (có nhãn, mẫu số nhà + đường/phường/quận, UK/US/KR, cột "Địa chỉ"). Che cả tên tệp, tên sheet, nhãn cột. Phần nào luật không chắc (cụm viết hoa còn sót, dòng giống địa chỉ, mọi ảnh) thì **chặn gửi** (`409 pii_review_required`), liệt kê cụm đó, chỉ gửi khi người dùng tick xác nhận riêng | 18 test PII, 20 test tài liệu, E2E giao diện 4 bước, probe kiểm tra prompt thực tế | PASS |
| ISSUE-04 | P2 | Giữ 1 worker. Cảnh báo khi khởi động nếu phát hiện nhiều worker. Giao diện báo rõ khi bản xem trước mất sau khởi động lại hoặc hết hạn | Chạy uvicorn thật `--workers 2`: cả 2 worker in cảnh báo. Khởi động lại: hội thoại `404`, xác nhận bản xem trước cũ `404`, ghi `0` dòng. 11 test | PASS |
| ISSUE-05 | P3 | Bỏ đoạn 8 ký tự UUID trong lý do trùng lịch và trong kết quả thao tác ghi; thay bằng giờ khởi hành "chuyến xe liên quan" và "Trạng thái: Đã lưu vào hệ thống" | Test lập lịch, test thao tác ghi, E2E TASK 24 | PASS |
| ISSUE-06 | P3 | `test_list_incidents_filters_and_pagination` chỉ đếm dữ liệu của chính nó (mã `run` riêng) | Chèn một sự cố "lạ" vào DB test rồi chạy 3 lần: 9/9 cả 3 lần, đã xoá dữ liệu lạ. Toàn bộ pytest 3 lần liên tiếp: 591 passed | PASS |
| ISSUE-07 | P3 | Trình duyệt không hỗ trợ nhận diện giọng nói: nút "Nói" bị khoá kèm lời giải thích hiện sẵn, ẩn chọn ngôn ngữ, không bao giờ gọi xin quyền micro. Ô nhập và đọc to không bị ảnh hưởng | E2E TASK 24 và TASK 25 (trình duyệt giả lập không hỗ trợ) | PASS (mock) |
| ISSUE-09 | P2 | `business_decisions.py`: danh mục P-01, P-02, D-08/Q6 do backend giữ. Câu hỏi doanh thu, lợi nhuận, công thức giá được trả lời cố định **trước** mọi lời gọi AI (0 token, chạy được cả khi AI tắt). `CopilotReply.refusal` phân biệt `permission` / `not_approved` / `no_data`, câu chữ do backend viết. Lỗi hệ thống vẫn là HTTP 5xx. Thêm `GET /ai/copilot/business-decisions` | 24 test (gồm 6 câu hỏi bình thường không bị chặn nhầm) | PASS (mock). Gemini thật: NOT TESTED |
| ISSUE-10 | P1 thực tế | Tái hiện được lỗi rò: GPS, hãng máy, MotionPhoto còn nguyên sau "làm sạch" vì mã cũ chép mọi thứ sau SOS đầu tiên. Viết lại bộ làm sạch JPEG theo từng scan, chỉ giữ segment giải mã, cắt sau EOI. PNG đã đúng, có thêm test | Ảnh thật có EXIF/GPS: trình giải mã .NET đọc ảnh đã làm sạch được, cùng kích thước, cùng điểm ảnh, không còn thuộc tính GPS/Make/Model/Orientation/DateTime. 2 test tích hợp qua API (JPEG progressive, XMP giữa 2 scan, đuôi sau EOI; PNG tEXt/tIME/iCCP/đuôi). Không dùng tệp tạm | PASS |

Không thuộc TASK 26 (không đổi): ISSUE-01, ISSUE-02 (đã sửa ở TASK 25), ISSUE-08.

## 3. Phát hiện mới, chưa sửa

| Mã | Mức | Mô tả | Lý do chưa sửa |
|---|---|---|---|
| NEW-01 | P3 | Trợ lý xếp xe của TASK 20/23 (`assistant.py`, gợi ý xe/tài xế) gửi UUID đầy đủ của xe và tài xế cho LLM, rồi kiểm lại câu trả lời theo danh sách hợp lệ. Probe phát hiện khi log prompt có cả lượt E2E TASK 20 (91/92). Báo cáo bảo mật TASK 25 ghi "không có UUID đầy đủ" là chưa đủ vì probe khi đó chạy trước lượt này | Không phải dữ liệu cá nhân hay bí mật; sửa cần đổi hợp đồng của trợ lý TASK 20 và nhiều test. Đề xuất: đổi sang mã XE-xx/TX-xx như Copilot |
| NEW-02 | P3 | Tài liệu Google khuyên dùng `thinking_level` thay `thinkingBudget` cho thế hệ model mới. `thinkingBudget` vẫn chạy (TASK 25 đo được 333 token suy nghĩ) | Đổi tham số sẽ đổi chi phí và hành vi, cần gọi API thật để kiểm, chưa được duyệt |
| NEW-03 | P3 | Hai test bị skip có sẵn, phụ thuộc dữ liệu trong DB test (`test_ai.py:316`, `test_users.py:286`) | Không do TASK 26 gây ra |

Giới hạn còn lại của ISSUE-03: che tên và địa chỉ dựa trên luật, không phải mô hình nhận dạng. Tên nước ngoài, tên viết thường, biệt danh và địa chỉ không có từ khoá có thể không được che. Vì vậy cổng xác nhận là bắt buộc, không tắt được. Cổng này cũng cố ý báo dư (có thể hỏi lại với cụm vô hại). Hệ thống không tuyên bố đã che toàn bộ PII. Ảnh: máy chủ không đọc chữ, mặt hay biển số trong ảnh, nên ảnh luôn phải xác nhận.

## 4. Model Gemini (Phase 2)

| Mục | Kết quả |
|---|---|
| Model thực tế khi chạy | `gemini-3.5-flash-lite` (từ `backend/.env`, `AI_MODEL`); TASK 25 đã xác nhận qua `modelVersion` trong phản hồi |
| Nguồn cấu hình | Duy nhất `settings.AI_MODEL`; không có model viết cứng ở chỗ khác |
| Thay đổi | Mặc định trong code và `.env.example`: `gemini-2.5-flash` → `gemini-3.5-flash-lite` (đồng bộ với model đang chạy; runtime không đổi). Bỏ `temperature` khỏi request |
| Lý do | Theo trang deprecations của Google, `gemini-2.5-flash` ngừng ngày 2026-12-01 và được chuyển sang `gemini-3.5-flash-lite`. Google ghi `temperature`/`top_p`/`top_k` bị bỏ qua trên model hiện tại, các thế hệ sau có thể trả HTTP 400, nên khuyên bỏ. Không đổi model vì "tốt hơn"; không gọi API thật để thử |
| Khoá API | Không ghi log, không trả về; `.env.example` để trống; tests chạy `AI_PROVIDER=disabled` với LLM giả |
| Nguồn | https://ai.google.dev/gemini-api/docs/deprecations · https://ai.google.dev/gemini-api/docs/models/gemini-3.5-flash-lite · https://ai.google.dev/gemini-api/docs/generate-content/whats-new-gemini-3.6 |

## 5. Bảo mật tài liệu (Phase 3)

| Kiểm tra | Kết quả |
|---|---|
| SĐT, email không tới LLM | PASS (probe, test) |
| Họ tên, địa chỉ không tới LLM (tài liệu mẫu tiếng Việt) | PASS. Trước đây probe ghi "giới hạn đã biết: KHÔNG được che" |
| Cụm chưa chắc chắn: không gửi gì, không ghi log, chờ xác nhận | PASS |
| Trích dẫn giữ nhãn trang/sheet/dòng; bản gốc không bị sửa; tìm kiếm cục bộ dùng bản gốc | PASS |
| Không có PII trong log (caplog) | PASS |
| Tài khoản khác không đọc/xoá/hỏi tài liệu của nhau, kể cả ADMIN | PASS (probe) |
| Injection trong tài liệu chỉ nằm trong thẻ dữ liệu | PASS (probe) |
| Ảnh: GPS, camera, thời gian, orientation, XMP, ICC, thumbnail, MotionPhoto bị xoá | PASS |
| Tệp tạm | Không dùng (đã kiểm mã) |
| Probe tổng | 91/92. Mục fail là NEW-01, không thuộc luồng tài liệu |

## 6. Giọng nói trên thiết bị thật (Phase 4)

**NOT TESTED.** Không có thiết bị và không có kết quả do chủ dự án cung cấp. Kết quả mock (E2E) không được tính là PASS cho thiết bị. Checklist cho người kiểm: `docs/ai/TASK25_VOICE_DEVICE_TEST.md`. Thay đổi ISSUE-07 cần thêm 1 dòng kiểm tra: trên trình duyệt không hỗ trợ (ví dụ Firefox desktop), nút "Nói" bị khoá và không có hộp thoại xin quyền micro.

## 7. Worker và khởi động lại (Phase 5)

| Kiểm tra | Kết quả |
|---|---|
| `start.ps1` chạy 1 process, không có `--workers` | PASS |
| uvicorn thật `--workers 2`: cảnh báo ở mỗi worker | PASS |
| Không phát hiện nhầm khi chạy 1 worker | PASS (test) |
| Sau khởi động lại: hội thoại cũ | `404` PASS |
| Sau khởi động lại: xác nhận bản xem trước cũ | `404`, ghi `0` dòng, PASS |
| Giới hạn tần suất reset sau khởi động lại | Quan sát được: admin bị `429` trong E2E, hết sau khi khởi động lại. Đây là đặc tính của bộ nhớ trong process, đã ghi vào giới hạn |
| Ngắt đột ngột khi đang xử lý (ReadError, không ghi dở) | PASS ở TASK 25; TASK 26 không đổi luồng này nên không chạy lại |

Giới hạn khi chạy 1 worker: khởi động lại làm mất hội thoại, tài liệu và bản xem trước chưa xác nhận (không ghi gì sai). Không mở rộng ngang được cho đến khi chủ dự án duyệt nơi lưu chung (Redis hoặc DB). Không tự cài Redis, không chuyển sang DB.

## 8. Hồi quy

| Bộ | Kết quả |
|---|---|
| pytest toàn bộ (DB test, `AI_PROVIDER=disabled`) | 591 passed, 2 skipped. Chạy 3 lần liên tiếp, cùng kết quả |
| `tsc --noEmit` | PASS |
| `npm run build` | PASS |
| E2E TASK 20 (`drive.mjs`) | 24/24 |
| E2E TASK 23 | 28/28 |
| E2E TASK 24 (thêm 4 bước PII, khoá micro) | 55/55 |
| E2E TASK 25 giao diện (RBAC, bàn phím, responsive, giọng nói mock) | 38/38 |
| Probe bảo mật TASK 25 (RBAC, tài liệu, injection, hiệu năng) | 91/92 (NEW-01) |
| Alembic trên DB test | `c5e7a9d1f3b4 (head)`, một head |

Thay đổi kỳ vọng E2E (do hành vi được cố ý thay đổi, không để che lỗi):
- Probe: tên và địa chỉ nay phải được che.
- TASK 24: kết quả thao tác không còn dòng "Mã bảo dưỡng".
- TASK 24 và TASK 25: micro bị khoá thay cho báo lỗi sau khi bấm.

## 9. Checklist production

### Backend
- [ ] `APP_ENV=production`, `SECRET_KEY` ngẫu nhiên ≥ 32 ký tự (backend tự từ chối giá trị mẫu)
- [ ] `BACKEND_CORS_ORIGINS` liệt kê đúng domain, không có `*` (backend tự từ chối)
- [ ] Chạy **đúng 1 worker**; không đặt `WEB_CONCURRENCY` > 1; kiểm log không có cảnh báo worker
- [ ] Đặt sau reverse proxy có HTTPS; không tin `X-Forwarded-For` khi chưa cấu hình proxy
- [ ] `/health` trả 200 khi theo dõi
- [ ] Bảng `audit_logs` tồn tại (production từ chối khởi động nếu thiếu)

### Frontend
- [ ] `VITE_API_BASE_URL` trỏ đúng backend; build bằng `npm run build`
- [ ] Phục vụ qua HTTPS (micro trên trình duyệt chỉ hoạt động với HTTPS)
- [ ] Kiểm tra giọng nói trên thiết bị thật theo `TASK25_VOICE_DEVICE_TEST.md`

### AI
- [ ] `AI_API_KEY` chỉ ở `.env` của máy chủ, không commit
- [ ] `AI_MODEL` do chủ dự án chọn (hiện `gemini-3.5-flash-lite`)
- [ ] Đặt hạn mức và cảnh báo chi phí ở Google Cloud
- [ ] Kiểm Gemini thật cho tài liệu, ảnh, soạn thảo sau khi duyệt ngân sách
- [ ] Theo dõi `429` và chi phí; giới hạn hiện tại: 30 yêu cầu / người / 10 phút và giới hạn theo IP

### Database
- [ ] `alembic upgrade head` trên production và kiểm `alembic current` = head
- [ ] Sao lưu định kỳ (`pg_dump -Fc`) và **chạy thử khôi phục** (`pg_restore` vào DB trống, so số dòng các bảng chính). Hiện: NOT TESTED
- [ ] Tài khoản DB của ứng dụng không có quyền superuser

### Vận hành
- [ ] Có Dockerfile hoặc tài liệu triển khai (hiện chưa có; AGENTS.md định hướng Docker)
- [ ] Quy trình khởi động lại: báo trước cho người dùng rằng hội thoại, tài liệu và bản xem trước AI sẽ mất
- [ ] Log tập trung; không ghi khoá API hay nội dung tài liệu
- [ ] Các quyết định nghiệp vụ còn mở (P-01, P-02, D-08/Q6, huỷ, hoàn tiền, thanh toán, tuyến, ETA) được chủ dự án xem lại

## 10. Chi phí

0 lời gọi Gemini thật trong TASK 26 (0 token, 0 đồng). Mọi kiểm thử dùng LLM giả. Chỉ đọc tài liệu công khai của Google.

## 11. Rủi ro còn lại

1. Chưa chứng minh được khả năng khôi phục dữ liệu (P1).
2. Chưa có cấu hình triển khai: rủi ro chạy nhầm nhiều worker hoặc thiếu HTTPS (P1). Cảnh báo worker chỉ là cảnh báo.
3. Che PII theo luật có thể sót tên hoặc địa chỉ. Đã giảm bằng cổng xác nhận bắt buộc, nhưng người dùng vẫn có thể bấm xác nhận khi chưa đọc kỹ (P2).
4. Giọng nói trên thiết bị thật chưa kiểm (P2).
5. Chưa kiểm hành vi Gemini thật trên luồng tài liệu và ảnh (P2).
6. Bộ phát hiện câu hỏi doanh thu/giá dựa trên từ khoá: có thể sót cách hỏi lạ (khi đó prompt vẫn cấm mô hình tự định nghĩa) hoặc chặn nhầm câu có từ "doanh thu" (P3).
7. NEW-01, NEW-02 (P3).

## 12. Tệp thay đổi

Backend:
- `backend/app/core/workers.py` (mới)
- `backend/app/core/config.py`
- `backend/app/main.py`
- `backend/.env.example`
- `backend/app/services/ai/business_decisions.py` (mới)
- `backend/app/services/ai/documents/pii.py` (mới)
- `backend/app/services/ai/documents/assistant.py`
- `backend/app/services/ai/documents/parsers.py`
- `backend/app/services/ai/documents/store.py`
- `backend/app/services/ai/copilot/orchestrator.py`
- `backend/app/services/ai/copilot/write_tools.py`
- `backend/app/services/ai/scheduling.py`
- `backend/app/services/ai/writing.py`
- `backend/app/services/ai/llm.py`
- `backend/app/schemas/ai_copilot.py`
- `backend/app/api/v1/endpoints/ai_copilot.py`

Test:
- `backend/tests/api/test_ai_documents_pii.py` (mới)
- `backend/tests/api/test_ai_business_decisions.py` (mới)
- `backend/tests/api/test_workers.py` (mới)
- `backend/tests/api/test_ai_documents.py`
- `backend/tests/api/test_ai_scheduling.py`
- `backend/tests/api/test_ai_copilot_actions.py`
- `backend/tests/api/test_incidents.py`
- `backend/tests/test_ai_unit.py`

Frontend:
- `frontend/src/components/copilot/DocumentsPanel.tsx`
- `frontend/src/components/copilot/MicControl.tsx`
- `frontend/src/components/copilot/copilot-parts.tsx`
- `frontend/src/pages/copilot/CopilotPage.tsx`
- `frontend/src/services/ai-copilot.ts`

Tài liệu:
- `docs/API_INTEGRATION_CONTRACT.md` (§14)
- `docs/ai/TASK26_PRODUCTION_READINESS_REPORT.md`
