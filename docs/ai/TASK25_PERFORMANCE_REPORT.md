# TASK 25: Hiệu năng và khả năng phục hồi

Ngày: 2026-12-23. Máy: Windows 11, một tiến trình uvicorn (không có `--workers`), PostgreSQL cục bộ, DB `ai_smart_bus_test`.

## Trạng thái: PARTIAL

Backend, cache, rate limit và hành vi khi restart: đã đo. Thời gian nhận diện và đọc trên thiết bị thật: **NOT TESTED**. Môi trường nhiều worker: **NOT TESTED**; đây là giới hạn đã biết của thiết kế.

## 1. Thời gian phản hồi backend (LLM giả, không có độ trễ mạng)

Nguồn: `t25_probe.py`, client httpx trên cùng máy. Thời gian này **không** gồm thời gian của LLM.

| Endpoint | n | p50 | p95 | max |
|---|---|---|---|---|
| `GET /ai/copilot/capabilities` | 20 | 3,6 ms | 3,8 ms | 3,9 ms |
| `GET /ai/copilot/tools` | 20 | 3,5 ms | 4,2 ms | 4,4 ms |
| `GET /ai/copilot/conversations` | 20 | 3,3 ms | 3,8 ms | 3,9 ms |
| `POST /ai/copilot/ask` (plan + `search_bookings` + answer, LLM giả) | 10 | 9,8 ms | 10,8 ms | 11,2 ms |
| `POST /ai/documents` (DOCX 400 đoạn, phân tích + chia đoạn) | 5 | 10,1 ms | 11,1 ms | 11,5 ms |

Phần xử lý của backend (truy vấn DB, kiểm tra, định dạng) dưới 12 ms. Thời gian người dùng chờ phụ thuộc gần như hoàn toàn vào LLM.

## 2. Thời gian phản hồi Gemini thật

Nguồn: `TASK25_GEMINI_VALIDATION.md`, `gemini-3.5-flash-lite`, 10 câu.

| Loại câu | Số câu | Trung bình | Khoảng |
|---|---|---|---|
| Tra cứu: 2 lời gọi (plan + answer) | 5 | 7,3 s | 6,1–9,1 s |
| Từ chối, làm rõ hoặc xem trước: 1 lời gọi | 5 | 2,95 s | 1,5–4,0 s |

Timeout mỗi lời gọi là 30 s (`AI_TIMEOUT_SECONDS`). Không có câu nào chạm timeout. Trong lúc chờ, giao diện có trạng thái "Đang xử lý" và nút "Dừng" (đã kiểm bằng E2E).

## 3. Giọng nói

| Chỉ số | Trạng thái |
|---|---|
| Thời gian nhận diện (Web Speech API) | NOT TESTED: cần thiết bị thật (mục B6 trong `TASK25_VOICE_DEVICE_TEST.md`) |
| Thời gian bắt đầu đọc (speechSynthesis) | NOT TESTED: cần thiết bị thật (mục D8) |
| Server STT (Gemini) | BLOCKED: đang tắt mặc định, ngoài ngân sách đã duyệt |

## 4. Bộ nhớ

Đo Working Set và Private Bytes của tiến trình uvicorn (`Get-Process`):

| Thời điểm | Working Set | Private |
|---|---|---|
| Sau khi khởi động và chạy probe lần 1 | 91,7 MB | 127,8 MB |
| Sau probe đầy đủ (92 mục: ~25 lần tải tài liệu, ~60 câu hỏi, 1 file 5 MB) | 143 MB | 128,3 MB |

- Private Bytes gần như không đổi.
- Working Set tăng do bộ đệm tạm khi xử lý file 5 MB và zip bomb 60 MB. Có tính đến các trần đã có: 5 tài liệu × 400 000 ký tự / người dùng, TTL 30 phút; 5 hội thoại × 20 lượt / người dùng.
- Chưa chạy thử tải lâu dài với nhiều người dùng cùng lúc.

## 5. Rate limit và cache

| Kiểm tra | Kết quả | Trạng thái |
|---|---|---|
| 30 yêu cầu / 10 phút / người dùng | Tài khoản đã dùng 3 yêu cầu trước đó; yêu cầu thứ 28 trong vòng lặp, tức thứ 31 tổng cộng, trả `429` | PASS |
| `429` có `Retry-After` | `Retry-After: 598` (giây) | PASS |
| Câu hỏi trùng trong 120 s (cache dedup) | Lần 1: 2 lời gọi LLM; lần 2: **0 lời gọi** (cache hit) | PASS |
| Giới hạn tải tài liệu 20 / 10 phút | Có test tự động trong `test_ai_documents.py` | PASS (test tự động) |
| Rate limit chạy trước lời gọi AI | `test_rate_limit_applies_before_any_ai_call` | PASS (test tự động) |

## 6. Restart backend

| Tình huống | Kết quả quan sát | Trạng thái |
|---|---|---|
| Hội thoại khi restart | `GET /ai/copilot/conversations/{id}` sau restart → `404` (mất) | Ghi nhận: đúng như thiết kế (lưu trong bộ nhớ) |
| Bản xem trước đang chờ xác nhận khi restart | Xác nhận sau restart → `404`, **không ghi** (rows = 0) | PASS (an toàn: không có bản ghi ngoài ý muốn) |
| Yêu cầu đang xử lý khi restart | Fake LLM trễ 4 s; dừng server giữa chừng → client nhận `ReadError` sau 5,3 s, không có phản hồi. Câu hỏi không ghi DB, nên không có dữ liệu dở dang | PASS (an toàn) |
| Xác nhận ghi đang chạy khi restart | Chưa giả lập. Thao tác ghi chạy trong một transaction (dữ liệu + audit cùng commit), nên hoặc ghi đủ hoặc không ghi gì | NOT TESTED (suy luận từ code) |
| Tài liệu đã tải khi restart | Mất (lưu trong bộ nhớ, TTL 30 phút) | Ghi nhận theo thiết kế |
| Giao diện sau restart | Lịch sử bị xoá; câu hỏi mới vẫn chạy. Khi máy chủ lỗi, UI hiện thông báo `role=alert`, không có JSON thô (E2E) | PASS |

## 7. Nhiều worker: NOT TESTED (giới hạn thiết kế)

`start.ps1` chạy `uvicorn app.main:app` với **một** tiến trình. Các thành phần sau lưu trong bộ nhớ của từng tiến trình:

- rate limiter theo người dùng và theo IP;
- cache dedup;
- usage tracker;
- hội thoại;
- tài liệu;
- bản xem trước chờ xác nhận.

Nếu chạy `--workers N` hoặc nhiều container:

- Rate limit thực tế có thể tăng tối đa N lần, và cache dedup chỉ trúng trong cùng một worker. Chi phí tối đa vì thế cũng tăng N lần.
- Hội thoại, tài liệu và bản xem trước tạo ở worker A sẽ trả `404` nếu request sau rơi vào worker B. Hệ thống **an toàn**: không ghi nhầm, nhưng người dùng phải thao tác lại.
- `/ai/usage` chỉ thấy số liệu của worker trả lời request đó.

Theo yêu cầu TASK 25, tôi không cài Redis và không đổi kiến trúc. Đề xuất ghi tại ISSUE-04 trong `TASK25_ISSUES_AND_RECOMMENDATIONS.md`.
