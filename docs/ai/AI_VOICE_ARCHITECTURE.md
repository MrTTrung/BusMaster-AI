# AI Voice & Multimodal Architecture (TASK 24 – Giai đoạn 1)

- Ngày: 2026-12-23
- Nhánh: `feature/frontend-integration`, baseline `570f547` (đã xác minh local = remote, cây làm việc sạch ngoài file của phiên khác: `.agent/`, `.agents/`, `docs/audit/task16-screenshots/*`).
- Đã đọc: `docs/ai/AI_SYSTEM_AUDIT.md`, `AI_SECURITY_REPORT.md`, `AI_TEST_REPORT.md`, `AI_UPGRADE_ROADMAP.md`, `docs/BUSINESS_DECISION_MATRIX.md`, `AGENTS.md`, `docs/API_INTEGRATION_CONTRACT.md`, mã `backend/app/services/ai/*`, `endpoints/ai.py`, service incident/maintenance/booking/trip, `frontend/src/routes`, `lib/api-client.ts`.

## 1. Hiện trạng tái sử dụng

| Thành phần có sẵn | Dùng lại thế nào |
|---|---|
| `LLMClient` + `GeminiClient` (JSON có schema, giới hạn token, timeout 30 s, retry 1 lần khi 500/503) | Mọi lời gọi mới đi qua đây. Thêm `generate_json_media` cho ảnh/âm thanh, không đổi chữ ký cũ. |
| `TrackedLLM`, `AIRequestLimiter` (user + IP), `ResponseDeduplicator`, `UsageTracker` | Mỗi tính năng mới có tên feature riêng trong `/ai/usage`; mọi endpoint có thể gọi LLM dùng `rate_limited(...)`. |
| `wrap_user_input` + `UNTRUSTED_INPUT_RULE` | Bổ sung thẻ `<document>` cho nội dung file và `<history>` cho hội thoại cũ. |
| `operations_snapshot`, `scheduling_report`, `booking_analytics` | Trở thành tool READ của bộ điều phối; không viết lại. |
| `booking_service.get_multi`, `trip_service.get_multi` (đã tự giới hạn theo CUSTOMER/DRIVER) | Tool READ của khách/tài xế gọi đúng các service này với user hiện tại, nên quyền giữ nguyên. |
| `incident_service.create_for_trip`, `maintenance_service.create` | Hai tool WRITE (được chủ dự án duyệt 2026-12-23) gọi đúng service này. |
| `audit.stage(...)` | Ghi `ai_action.*` cùng transaction với thao tác. |

Không đụng tới: trợ lý đặt chuyến (TASK 17/20), trợ lý khách (TASK 20/23), Copilot vận hành (TASK 23).

## 2. Quyết định của chủ dự án (2026-12-23)

| Câu hỏi | Quyết định |
|---|---|
| Đọc PDF | Cài `pypdf` (thuần Python, BSD). Đây là gói duy nhất được thêm. |
| Ảnh PNG/JPG | Cho phép gửi Gemini, bắt buộc người dùng đồng ý theo từng file; xoá metadata trước khi gửi. |
| Thao tác GHI | Chỉ: báo sự cố cho chuyến; tạo bản ghi bảo dưỡng xe. |
| Nhận diện giọng nói phía máy chủ | Có provider Gemini, mặc định tắt (`AI_VOICE_SERVER_STT_ENABLED=false`). |

Quyết định kỹ thuật của tôi (thận trọng, có thể nới sau): Tài liệu và Soạn thảo chỉ mở cho ADMIN/STAFF (dữ liệu nội bộ, chi phí cao hơn). CUSTOMER và DRIVER dùng được Copilot hội thoại với bộ công cụ của vai trò mình và giọng nói.

## 3. Kiến trúc tổng thể

```
Trình duyệt                                Backend FastAPI                        Nhà cung cấp
┌──────────────────────────┐   HTTPS   ┌──────────────────────────────┐
│ CopilotPage               │──────────▶│ /ai/copilot/*  (orchestrator) │──┐
│  ├ VoiceInput ── STT ─────┼─ (1) ───▶ │ /ai/voice/transcribe (tắt)    │  │  Gemini
│  │   WebSpeech | ServerWav│           │ /ai/documents/*  (parse local)│  ├─▶ generateContent
│  ├ SpeechControls ── TTS  │           │ /ai/writing                   │  │  (JSON schema)
│  │   speechSynthesis      │           │ Tool Registry → services cũ   │──┘
│  ├ DocumentPanel          │           │ Pending actions (bộ nhớ, TTL) │
│  └ WritingStudio          │           │ Conversations (bộ nhớ, TTL)   │──▶ PostgreSQL (qua service cũ)
└──────────────────────────┘           └──────────────────────────────┘
(1) Web Speech API gửi âm thanh tới Google (Chrome) hoặc Microsoft (Edge) — do trình duyệt, không qua backend.
```

Không thêm bảng hay migration nào. D-15 (bảng gợi ý AI) chưa được duyệt, nên hội thoại, tài liệu và thao tác chờ xác nhận chỉ sống trong bộ nhớ tiến trình, có thời hạn, mất khi khởi động lại.

## 4. Giọng nói vào (STT)

Giao diện `SpeechToTextProvider` (frontend `src/lib/voice/stt.ts`):

```ts
interface SpeechToTextProvider {
  id: 'web-speech' | 'server-wav';
  supported(): boolean;
  start(opts: { lang: 'vi-VN'|'en-US'|'ko-KR'; maxSeconds: number }, cb: SttCallbacks): Promise<void>;
  pause(): void; resume(): void; stop(): void; abort(): void;
}
```

- `WebSpeechProvider`: `SpeechRecognition` liên tục, `interimResults`; hiển thị chữ tạm và chữ chốt. Tạm dừng = dừng phiên nhận diện và giữ chữ đã có; tiếp tục = mở phiên mới và nối tiếp. Tự kết thúc khi hết `maxSeconds`.
- `ServerWavProvider`: `getUserMedia` → `AudioContext` → PCM 16 kHz mono 16-bit → WAV → `POST /ai/voice/transcribe`. Chỉ hiện khi `/ai/copilot/capabilities` báo `server_stt_enabled=true`.
- Chọn provider: Web Speech nếu có; nếu không và máy chủ bật STT thì ServerWav; nếu không có cả hai: thông báo “Trình duyệt không hỗ trợ nhận diện giọng nói, vui lòng gõ” và nút micro bị vô hiệu hoá có giải thích.
- Quyền micro: chỉ xin khi người dùng bấm micro. `not-allowed`/`NotAllowedError` → hướng dẫn mở quyền; `no-speech`, `audio-capture`, `network` có thông báo riêng.
- Không tự gửi: kết quả chỉ được đổ vào ô nhập, người dùng sửa rồi bấm Gửi.
- Không ghi âm nền: micro tắt khi rời trang, khi bấm Kết thúc, khi hết thời gian.
- Backend (`/ai/voice/transcribe`): kiểm tra RIFF/WAVE, PCM 16-bit, mono, 8–48 kHz, thời lượng tính từ số byte ≤ `AI_VOICE_MAX_SECONDS` (60) → 413; tắt → 503 rõ ràng. Âm thanh không được ghi đĩa hay lưu lại.

## 5. Giọng nói ra (TTS)

`TextToSpeechProvider` (`src/lib/voice/tts.ts`) với `BrowserSpeechProvider` dùng `speechSynthesis`:
- Chọn giọng theo ngôn ngữ (vi-VN ưu tiên, en-US), người dùng chọn giọng và tốc độ 0.5–2.0; lưu lựa chọn trong `localStorage` (không phải dữ liệu cá nhân).
- Đọc, tạm dừng, tiếp tục, dừng; phát câu mới thì `cancel()` câu cũ.
- `toSpeakableText()` bỏ khối mã, JSON, UUID, URL, mã kỹ thuật (`TX-01`, `CH-02` giữ dạng đọc được), ký hiệu markdown; chia đoạn ≤ 200 ký tự để tránh lỗi cắt của Chrome.
- Chỉ đọc nội dung đã hiển thị cho chính người dùng (đã qua phân quyền backend); không đọc trường ẩn hay dữ liệu thô của tool.
- Không có giọng tiếng Việt trên máy → thông báo và vẫn cho đọc bằng giọng mặc định nếu người dùng chọn.
- Không có hiệu ứng chuyển động bắt buộc; chỉ báo trạng thái bằng chữ + icon, tôn trọng `prefers-reduced-motion`.
- Provider máy chủ (Gemini TTS…) chưa làm: tốn phí và cần duyệt; giao diện đã sẵn để thêm.

## 6. Tài liệu (Document Intelligence)

Luồng: tải lên → kiểm tra → trích xuất **trên máy chủ** thành các đoạn có nhãn vị trí → lưu trong bộ nhớ (TTL 30 phút, tối đa 5 file/người) → hỏi: chọn đoạn liên quan → che thông tin cá nhân → gửi tối đa `AI_DOC_CONTEXT_CHARS` ký tự → AI trả lời kèm mã đoạn → backend kiểm tra trích dẫn.

| Định dạng | Cách đọc | Vị trí trích dẫn |
|---|---|---|
| TXT | UTF-8/UTF-8 BOM/UTF-16 BOM; từ chối byte NUL | Dòng a–b |
| CSV | `csv` chuẩn, đoán dấu phân cách `, ; tab` | Dòng a–b (lặp tiêu đề cột) |
| XLSX | `zipfile` + XML chuẩn, đọc giá trị đã lưu, không tính công thức | Sheet “X”, dòng a–b |
| DOCX | `zipfile` + XML chuẩn: đoạn văn, bảng | Đoạn a–b |
| PDF | `pypdf`, từng trang | Trang n |
| PNG/JPG | Kiểm tra chữ ký + kích thước; xoá metadata; gửi Gemini khi có đồng ý | Ảnh |

Bảo vệ: phần mở rộng + MIME khai báo + chữ ký byte phải khớp; ≤ 5 MB/file; ≤ 50 trang PDF; ≤ 5.000 dòng bảng; ZIP: ≤ 1.000 mục, tổng giải nén ≤ 50 MB, tỉ lệ nén ≤ 100, không mục mã hoá, từ chối `vbaProject.bin` (macro) và file `.docm/.xlsm`; XML có `<!DOCTYPE`/`<!ENTITY` bị từ chối; PDF mã hoá bị từ chối; ảnh > 40 triệu điểm ảnh bị từ chối. Không ghi file xuống đĩa, không thực thi gì trong file.

Nội dung file được bọc trong `<document>` và coi là dữ liệu không đáng tin. Che email, số điện thoại, dãy số dài (CCCD, tài khoản) trước khi gửi; người dùng phải tích đồng ý gửi trích đoạn cho nhà cung cấp AI ở mỗi câu hỏi. Tìm kiếm trong tài liệu (`/search`) chạy cục bộ, không tốn token.

## 7. Soạn thảo (Writing)

`POST /ai/writing` với `task` ∈ email, report, notice, customer_message, summarize, translate, proofread, rewrite_professional; `target_language` ∈ vi, en, ko. Quy tắc prompt: không bịa số liệu, ngày, giá, số điện thoại; thiếu thông tin thì để chỗ trống dạng `[Ngày khởi hành]` và liệt kê; không hứa hẹn về giá, hoàn tiền, huỷ, bồi thường (P-02, P-06, P-07 chưa duyệt). Kết quả là bản nháp: xem trước, sửa, sao chép, tải `.txt`/`.md`. Không có API gửi email/tin nhắn nào, nên không có nút gửi.

## 8. Bộ điều phối (Tool Registry + Orchestrator)

Mỗi tool khai báo: `name`, `description`, `input_model` (pydantic, `extra="forbid"`), `roles`, `kind` (READ | PREPARE | WRITE), `api` (endpoint tương đương), `confirmation` (WRITE: bắt buộc), `result` (mô tả). Danh sách đầy đủ ở `AI_TOOL_REGISTRY.md`.

Một lượt hội thoại tối đa 2 lời gọi LLM:
1. **Lập kế hoạch**: AI nhận danh mục tool **của vai trò hiện tại**, ngữ cảnh trang, các mã tham chiếu từ lượt trước, câu hỏi; trả `{mode: reply|clarify|tools, reply, tool_calls[≤3]}`.
2. Backend kiểm tra từng lời gọi: tool tồn tại, vai trò được phép, tham số hợp lệ. Lời gọi sai bị bỏ và báo lại cho người dùng. READ/PREPARE chạy bằng service cũ với user hiện tại. WRITE **không chạy**: backend tự dựng bản xem trước và tạo thao tác chờ xác nhận.
3. **Trả lời**: AI nhận kết quả đã rút gọn (bí danh thay tên/ID, không SĐT, không mô tả sự cố) trong `<data>` và viết câu trả lời; số không có trong dữ liệu bị liệt kê ở `unverified_numbers`.

Giao diện hiển thị kết quả tool trực tiếp từ backend (nguồn dữ liệu), không qua lời AI.

## 9. Thao tác và xác nhận

| Mức | Hành vi |
|---|---|
| READ | Chạy sau kiểm tra quyền; không ghi. |
| PREPARE | Bản nháp, báo cáo, phương án; không ghi dữ liệu nghiệp vụ. |
| WRITE | Chỉ tạo `pending_action` (TTL 10 phút) kèm nội dung và tác động. Người dùng bấm xác nhận → `POST /ai/copilot/actions/{id}/confirm` với `{"confirm": true}` → kiểm tra cùng user, vai trò (đọc lại từ DB), còn hạn, chưa thực hiện (khoá theo action, lần bấm thứ hai trả kết quả cũ), chạy lại kiểm tra của service, ghi `audit_logs` (`ai_action.incident_report`, `ai_action.maintenance_create`), trả bản ghi thật. |

AI không có đường nào gọi endpoint xác nhận: endpoint chỉ nhận yêu cầu từ người dùng đã đăng nhập, không có tool “confirm”. Các thao tác bị cấm vĩnh viễn (huỷ đơn, xác nhận/hoàn tiền, phân công tài xế, sửa lịch đã xác nhận, đổi quyền, tính giá) không tồn tại trong registry, nên không thể gọi kể cả khi người dùng yêu cầu bằng giọng nói.

## 10. Hội thoại và ngữ cảnh

- Lưu ở backend theo khoá (user_id, role): tối đa 5 hội thoại, 20 lượt mỗi hội thoại, hết hạn sau 30 phút không dùng; chỉ 6 lượt gần nhất được gửi cho AI (bọc `<history>`).
- Mã tham chiếu (`DH-01`, `CH-02`, `TX-03`, `XE-01`) được giữ theo hội thoại để hiểu “chuyến đó”, “đơn thứ hai”; backend tự đổi lại thành ID thật, AI không thấy UUID.
- Đổi vai trò → khoá khác → không thấy hội thoại cũ. Người dùng khác không đọc được (404).
- Xoá hội thoại: `DELETE /ai/copilot/conversations/{id}`. Không lưu âm thanh.
- Ngữ cảnh trang: client gửi `page` thuộc danh sách cho phép; chỉ là gợi ý cho AI.

## 11. Giao diện

- Trang chuyên dụng: `/admin/copilot` (ADMIN/STAFF), `/driver/copilot` (DRIVER), `/copilot` (CUSTOMER, trong cổng khách).
- Truy cập từ các khu vực chính: mục điều hướng trong AdminLayout, DriverLayout và menu tài khoản khách; không có chatbot nổi.
- Thành phần: khung hội thoại, ô nhập + micro + đính kèm, trạng thái (Đang nghe / Đang xử lý / Đang đọc / Đang đọc tài liệu / Đang thực hiện), nút Dừng (huỷ request phía client, dừng đọc, tắt micro), thẻ nguồn dữ liệu, thẻ xem trước thao tác với nút Xác nhận/Bỏ, bảng Tài liệu, bảng Soạn thảo, cài đặt giọng đọc.

## 12. Bảo mật và chi phí

| Biến cấu hình | Mặc định | Ý nghĩa |
|---|---|---|
| `AI_VOICE_SERVER_STT_ENABLED` | false | Bật chép lời phía máy chủ (tốn token) |
| `AI_VOICE_MAX_SECONDS` | 60 | Giới hạn thời lượng ghi âm (cả client và server) |
| `AI_DOC_MAX_BYTES` | 5 MB | Dung lượng tối đa một file |
| `AI_DOC_MAX_PAGES` / `AI_DOC_MAX_ROWS` | 50 / 5000 | Giới hạn trang PDF / dòng bảng |
| `AI_DOC_CONTEXT_CHARS` | 12000 | Ký tự tài liệu tối đa gửi AI mỗi câu hỏi |
| `AI_DOC_TTL_SECONDS` / `AI_DOC_MAX_PER_USER` | 1800 / 5 | Thời gian giữ và số file mỗi người |
| `AI_CONVERSATION_TTL_SECONDS` / `_MAX_TURNS` / `_CONTEXT_TURNS` | 1800 / 20 / 6 | Giữ hội thoại |
| `AI_ACTION_TTL_SECONDS` | 600 | Hạn của thao tác chờ xác nhận |

Giới hạn TASK 23 giữ nguyên cho mọi tính năng mới: 30 yêu cầu/10 phút/người, 120/IP, 2.048 token đầu ra + 512 token suy nghĩ, 24.000 ký tự prompt, chống gọi trùng 120 s. Huỷ: client huỷ request (AbortController); lời gọi nhà cung cấp đang chạy vẫn kết thúc trong tối đa 30 s (giới hạn đã biết). Test chỉ dùng provider giả; không gọi Gemini thật.

## 13. Giai đoạn và commit dự kiến

1. Kiến trúc (tài liệu này) → 2. STT → 3. TTS → 4. Tài liệu (+ `pypdf`) → 5. Soạn thảo → 6. Tool Registry + Orchestrator → 7. Xác nhận thao tác → 8. Hội thoại → 9. Giao diện → 10. Bảo mật, hồi quy, nghiệm thu. Mỗi giai đoạn: test, báo cáo, commit riêng theo đường dẫn cụ thể.
