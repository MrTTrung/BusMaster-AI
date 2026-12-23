# AI Multimodal Implementation Report (TASK 24)

- Ngày: 2026-12-23 · nhánh `feature/frontend-integration` · baseline `570f547`
- Thiết kế: `AI_VOICE_ARCHITECTURE.md`. Công cụ: `AI_TOOL_REGISTRY.md`. Bảo mật: `AI_ACTION_SECURITY_REPORT.md`. Kiểm thử: `AI_VOICE_TEST_REPORT.md`. API: `docs/API_INTEGRATION_CONTRACT.md` §13.

## 1. Các giai đoạn và commit

| GĐ | Nội dung | Commit |
|---|---|---|
| 1 | Audit và kiến trúc | `98c5d23` |
| 2 | Nhập giọng nói: Web Speech + WAV/Gemini phía máy chủ (tắt mặc định), cấu hình giới hạn | `61cc4a6` |
| 3 | Đọc câu trả lời: `speechSynthesis`, lọc văn bản, chia câu | `175f67a` |
| 4 | Đọc tài liệu: PDF/DOCX/XLSX/CSV/TXT/PNG/JPG, che dữ liệu, trích dẫn | `a9d6510` |
| 5 | Soạn thảo: email, báo cáo, thông báo, tin khách, tóm tắt, dịch vi/en/ko, sửa lỗi, viết lại | `dd4f308` |
| 6 | Registry công cụ và bộ điều phối | `708801a` |
| 7 | Thao tác GHI có xác nhận | `9646a73` |
| 8 | Hội thoại nhiều lượt | `ca73305` |
| 9 | Giao diện Copilot | `05cfba9` |
| 10 | Bảo mật, hồi quy, nghiệm thu, tài liệu | commit cuối của task |

## 2. Năng lực đã chạy được

**Giọng nói**
- Nút "Nói" chỉ mở micro khi bấm. Có tạm dừng, nghe tiếp, dừng, giới hạn 60 s, chọn ngôn ngữ vi/en/ko và hiện chữ đang nhận diện.
- Văn bản nhận diện được chép vào ô nhập để sửa. Chỉ gửi khi người dùng bấm Gửi.
- Không lưu âm thanh.

**Đọc câu trả lời**
- Mỗi câu trả lời có nút Đọc, tạm dừng, tiếp tục, dừng.
- Cài đặt ngôn ngữ, giọng, tốc độ 0,5–2×. Tuỳ chọn tự đọc khi hỏi bằng giọng nói (mặc định tắt).
- Không đọc JSON, mã kỹ thuật, UUID, URL. Hiệu ứng tôn trọng `prefers-reduced-motion`.

**Copilot hội thoại**
- Gồm `/admin/copilot`, `/driver/copilot`, `/copilot` (khách).
- Thẻ kết quả: bảng dữ liệu có nguồn, ghi chú, liên kết màn hình, bản nháp.
- Hiển thị công cụ bị từ chối, mã tham chiếu kèm giải thích, cảnh báo số chưa kiểm chứng, gợi ý câu tiếp theo.
- Có lịch sử khôi phục và xoá được.
- Một nút Dừng dùng chung cho request, giọng đọc và micro.

**Thao tác GHI** (staff, tài xế)
- Báo sự cố cho chuyến; tạo lịch bảo dưỡng (staff).
- Luồng: xem trước, rồi hộp thoại xác nhận, rồi backend kiểm tra lại, ghi kèm audit và trả bản ghi thật.

**Tài liệu** (staff)
- Tải lên, danh sách, xoá.
- Bảy kiểu việc: hỏi đáp, tóm tắt, trích xuất, giải thích bảng, tìm, so sánh 2 file, tạo báo cáo.
- Đồng ý theo từng câu hỏi; trích dẫn trang, sheet hoặc dòng kèm dấu đã đối chiếu.
- Tìm nhanh cục bộ không dùng AI.

**Soạn thảo** (staff)
- Chọn loại văn bản, ngôn ngữ, giọng văn; nhập bằng micro.
- Bản nháp sửa được, sao chép, tải `.txt` hoặc `.md`. Mở thẳng từ bản nháp trong hội thoại.

## 3. Định dạng hỗ trợ

| Loại | Đọc bằng | Giới hạn | Vị trí trích dẫn |
|---|---|---|---|
| TXT | stdlib | 5 MB, 400 000 ký tự | Dòng a–b |
| CSV | `csv` (tự đoán dấu phân cách) + thống kê cột số cục bộ | 5 000 dòng | Dòng a–b |
| XLSX | `zipfile` + XML an toàn (không dùng openpyxl) | 5 000 dòng, chống zip bomb | Sheet "X", dòng a–b |
| DOCX | `zipfile` + XML an toàn | chống zip bomb, từ chối macro | Đoạn a–b |
| PDF | `pypdf` 7.4.2 (gói mới duy nhất, đã duyệt) | 50 trang, từ chối PDF mã hoá | Trang n |
| PNG, JPG | stdlib (xoá metadata) rồi Gemini đa phương thức | 40 MP, cần đồng ý | Ảnh |
| Âm thanh | WAV PCM16 mono 8–48 kHz (chỉ khi bật STT máy chủ) | 60 s | — |

## 4. Nhà cung cấp

| Thành phần | Provider | Trạng thái |
|---|---|---|
| LLM (kế hoạch, trả lời, tài liệu, soạn thảo, ảnh) | Gemini `gemini-2.5-flash` qua `GeminiClient` sẵn có | không đổi provider hay model |
| Nhận diện giọng nói | Web Speech API của trình duyệt | mặc định |
| Nhận diện giọng nói phía máy chủ | Gemini (âm thanh inline) | **tắt** (`AI_VOICE_SERVER_STT_ENABLED=false`) |
| Đọc văn bản | `speechSynthesis` của trình duyệt | miễn phí |

## 5. File chính

**Backend**
- `app/services/ai/voice.py`
- `app/services/ai/documents/{parsers,store,assistant}.py`
- `app/services/ai/writing.py`
- `app/services/ai/copilot/{refs,tools,write_tools,conversation,orchestrator,actions}.py`
- `app/schemas/ai_copilot.py`
- `app/api/v1/endpoints/ai_copilot.py`
- các thay đổi nhỏ: `llm.py` (media), `guard.py` (thẻ `document`/`history`, dedup media), `config.py`, `router.py`, `requirements.txt`

**Frontend**
- `src/lib/voice/{stt,tts,use-speech}.ts`
- `src/services/ai-copilot.ts`
- `src/components/copilot/{copilot-parts,MicControl,DocumentsPanel,WritingStudio}.tsx`
- `src/pages/copilot/CopilotPage.tsx`
- routes; menu trong `AdminLayout`, `DriverLayout`, `PublicLayout`, `account-menus`
- `lib/api-client.ts`: không ép JSON khi gửi thân nhị phân

**Test**
- 6 file mới trong `backend/tests/api/`, 70 test.

## 6. Ước tính chi phí và giới hạn sử dụng

Dưới đây là ước tính theo token. Giá tiền phụ thuộc bảng giá hiện hành của Google cho `gemini-2.5-flash`; cần nhân với đơn giá tại thời điểm triển khai.

| Hoạt động | Lời gọi LLM | Token ước tính mỗi lần |
|---|---|---|
| Tin nhắn Copilot có tra cứu | 2 (plan + answer) | vào khoảng 1 500–6 000 (catalogue + 6 lượt + dữ liệu ≤ 9 000 ký tự); ra ≤ 2 048 + 512 suy nghĩ mỗi lời gọi |
| Tin nhắn chỉ hỏi lại, hành động chờ hoặc gợi ý trang | 1 | vào khoảng 1 500–3 000 |
| Bản nháp trong hội thoại | +1 | — |
| Câu hỏi tài liệu | 1 | vào ≤ khoảng 4 000 (12 000 ký tự đoạn trích) |
| Soạn thảo | 1 | vào ≤ khoảng 3 000 |
| Ảnh | 1 | khoảng 258 token mỗi ảnh (cách Gemini tính ảnh) + câu hỏi |
| STT máy chủ (đang tắt) | 1 | khoảng 32 token/giây âm thanh, tối đa khoảng 1 900 cho 60 s |
| Đọc câu trả lời, nhận diện trên trình duyệt | 0 | 0 |

Mức token cho ảnh (khoảng 258) và âm thanh (khoảng 32/giây) lấy theo tài liệu Gemini lúc viết. Cần đối chiếu lại tài liệu và bảng giá hiện hành trước khi lập ngân sách.

Trần sử dụng có sẵn:
- 30 yêu cầu AI / 10 phút / người dùng và 120 / IP, nên tối đa 60 lời gọi LLM / 10 phút / người dùng với Copilot;
- prompt ≤ 24 000 ký tự;
- câu hỏi trùng trong 120 s dùng lại kết quả;
- tải tài liệu 20 lần / 10 phút.

Theo dõi qua `GET /ai/usage` (ADMIN).

## 7. Giới hạn còn lại

1. Hội thoại, tài liệu và hành động chờ chỉ nằm trong bộ nhớ một tiến trình: mất khi khởi động lại, không chia sẻ giữa nhiều worker.
2. Firefox không có nhận diện giọng nói (STT máy chủ tắt). Chưa thử trên thiết bị và trình duyệt thật.
3. Che dữ liệu cá nhân theo mẫu, không che tên người hay địa chỉ trong tài liệu.
4. Thao tác GHI chỉ gồm 2 loại đã duyệt. Mở rộng cần chủ dự án duyệt.
5. Banner "Dịch vụ AI đang tắt" xuất hiện khi `AI_PROVIDER=disabled`. Chất lượng câu trả lời với Gemini thật chưa được đánh giá trong task này, vì không được gọi Gemini thật.
6. Cảnh báo chồng lịch khi bảo dưỡng chưa chặn (D-08/Q6 chờ quyết định).
