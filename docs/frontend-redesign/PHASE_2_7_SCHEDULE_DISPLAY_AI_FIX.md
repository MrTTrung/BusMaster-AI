# Phase 2.7 – Hiển thị lịch và dữ liệu gửi AI khi chuyến thiếu giờ về

Ngày 29/12/2026 · nhánh `feature/social-mobility-expansion` · bắt đầu từ `385df48`

**Kết quả: hoàn thành.** Chuyến thiếu giờ về không còn bị hiển thị hoặc gửi cho AI với giờ kết thúc giả. Quy tắc chống trùng lịch P1 không đổi. Không có migration, không đổi dữ liệu, chưa push.

## 1. Nguyên nhân gốc

Khi đơn không có giờ về, phần đọc dữ liệu ở backend tự lấy giờ khởi hành thay vào (`return_time or departure_time`). Quy tắc P1 thì đúng: xe và tài xế bị giữ không thời hạn. Vì vậy màn hình và AI nhận một câu chuyện khác với quy tắc đang chạy.

| Nơi | Lỗi cũ |
|---|---|
| Copilot vận hành: số liệu, báo cáo xung đột | Trả giờ kết thúc bằng giờ khởi hành, màn hình hiện `14:00 – 14:00`; cảnh báo không nói lý do là thiếu giờ về |
| Câu hỏi gửi AI ở Copilot vận hành | `ket_thuc`, `a_den`, `b_den` chứa giờ khởi hành |
| Trợ lý AI: khung giờ kiểm tra | Hiện `X → X`; không hỏi nhân viên giờ về còn thiếu |
| Trợ lý AI: yêu cầu chỉ có giờ về, không có ngày | Tự hiểu là về trong ngày khởi hành |
| Trợ lý đa năng | Gửi dấu `—`, hoặc giờ về sai (không sau giờ đi) như giờ thật |
| Đề xuất xe/tài xế thay thế | Vẫn đề xuất cho chuyến chưa biết khi nào kết thúc |
| Màn Chuyến đi | Không nói gì khi thiếu giờ về; chi tiết hiện `Về —` |

## 2. File đã thay đổi

**Backend:** `app/services/trip_guard.py` (chỉ thêm hàm đọc, không sửa hay xóa dòng nào), `app/services/ai/operations.py`, `scheduling.py`, `operations_assistant.py`, `assistant.py`, `copilot/tools.py`, `app/schemas/ai.py`, `app/schemas/ai_operations.py`.

**Frontend:** `pages/admin/AIOperationsPage.tsx`, `AIAssistantPage.tsx`, `TripsPage.tsx`, `services/ai-operations.ts`, `services/ai.ts`, `lib/status-labels.ts`.

**Test:** `tests/api/test_ai.py`, `test_ai_operations.py`, `test_ai_copilot.py`, `tests/test_ai_unit.py`, `tests/test_ai_customer_copilot_unit.py`, `TripsPage.test.tsx`, `AIOperationsPage.test.tsx` (mới).

**Tài liệu:** `docs/API_INTEGRATION_CONTRACT.md` (mục 12.6), `docs/BUSINESS_DECISION_MATRIX.md` (§18), báo cáo này.

## 3. Giải pháp

- **Một nơi quyết định "giờ kết thúc đã biết"** (`known_end`): giờ về hợp lệ của đơn; chuyến đã hoàn thành mà đơn thiếu giờ về thì lấy giờ kết thúc thực tế; còn lại là không biết. Có test đối chiếu với quy tắc giữ lịch để hai bên không lệch nhau.
- **API** trả `null` khi không biết, kèm lý do bằng chữ.
- **Màn hình** hiện `Chưa xác định giờ kết thúc` và cảnh báo xe, tài xế vẫn được giữ lịch cho đến khi đơn có giờ về hợp lệ. Báo cáo xung đột có thêm nút mở Đơn đặt xe để bổ sung.
- **AI** nhận chữ "chưa xác định", kèm chỉ dẫn không đoán giờ hay thời lượng và phải đề nghị bổ sung.
- **Không đề xuất xe/tài xế thay thế** cho chuyến chưa biết giờ kết thúc; hệ thống yêu cầu bổ sung giờ về trước.
- **Trợ lý AI cho nhân viên** liệt kê và hỏi giờ về còn thiếu. Luồng của khách không đổi.

### Một hành vi cũ đã thay đổi

Từ TASK 17, khi nhân viên chỉ ghi "18h về", hệ thống tự hiểu là về trong ngày khởi hành và kèm cảnh báo. Yêu cầu Phase 2.7 là không tự suy luận giờ về, nên nay hệ thống giữ lại giờ 18:00 và hỏi ngày về. Hai test cũ của hành vi này đã được sửa theo.

## 4. Kiểm thử

Chạy trên PostgreSQL tạm trên máy, chỉ sao cấu trúc bảng, bằng tài khoản chạy thật của ứng dụng (có RLS). AI là bản giả lập trên máy. Các phần của bộ backend dùng database riêng; các kịch bản trình duyệt chạy lần lượt.

| Kiểm thử | Kết quả | Bằng chứng |
|---|---|---|
| Backend, trừ 2 file DEMO | **PASS** | 965/965 (285 + 279 + 149 + 252), gồm 14 test mới |
| Test mới có bắt được lỗi không | **PASS** | Trên code cũ: 12 test fail, 79 pass |
| Frontend: vitest, TypeScript, ESLint, build | **PASS** | 306/306, 0 lỗi; 9 test mới |
| API đầu cuối: Charter, Shared Ride, phân quyền, tách công ty | **PASS** | 61/61 |
| Trình duyệt: chuyến thiếu giờ về | **PASS** | 38/38; gồm 4 điểm từng fail ở Phase 2.6 |
| Trình duyệt: Trợ lý AI, yêu cầu thiếu giờ về | **PASS** | 9/9 |
| Trình duyệt: AI draft và xác nhận | **PASS** | 35/35 |
| Trình duyệt: quy tắc P1 | **PASS** | 24/24 |
| Trình duyệt: vai trò ADMIN, STAFF, DRIVER, CUSTOMER | **PASS** | 31/31, 29/29, 38/38 |
| Trình duyệt: thanh toán (chỉ hồi quy) | **PASS** | 29/29 |
| Trình duyệt: luồng đặt xe, đi chung, sự cố | **PASS, có ghi chú** | 20/22. Hai lỗi nằm ở kịch bản test (đã biết từ Phase 2.6); đúng hai việc đó đạt ở kịch bản bổ sung 7/7 |
| Độ rộng 320, 390, 768, 1366 px | **PASS** | Copilot vận hành, Chuyến đi, Trợ lý AI: không cuộn ngang, không lỗi console |
| 25 test DEMO (`test_demo_activity.py`, `test_social_demo.py`) | **BLOCKED** | Không chạy vì Phase 2.7 cấm chạy DEMO |
| AI thật (Gemini) | **BLOCKED** | Không được bật dịch vụ trả phí; mới xác nhận dữ liệu gửi đi, chưa xác nhận câu trả lời của AI thật |

Kịch bản "chuyến thiếu giờ về" có một lần bị treo và hết thời gian chờ ở lượt chạy đầu; không tìm được nguyên nhân. Hai lượt sau đều đạt 38/38. Kịch bản tạo sự cố AI giả lập (503, dữ liệu rác, quá thời gian) là cố ý.

## 5. Quy tắc P1 được giữ nguyên

| Quy tắc | Xác nhận |
|---|---|
| 1. Mọi chuyến cùng đơn dùng chung giờ đi – giờ về | `test_trip_end_time.py` đạt, file không bị sửa |
| 2. Không có giờ về thì không tạo chuyến | API trả `422 TRIP_END_REQUIRED`, cả khi tạo tay và khi xác nhận AI draft |
| 3. Chuyến cũ thiếu giờ về vẫn giữ xe và tài xế | Trình duyệt: 60 ngày sau vẫn bị giữ; bổ sung giờ về thì được nhả |
| 4. Hai chuyến liền kề được phép | Đạt ở backend và trình duyệt |
| 5. Không có race condition | Các test tạo chuyến và đổi giờ đồng thời đều đạt |
| 6. AI draft theo cùng quy tắc | Gửi trống, bằng giờ đi, trước giờ đi hoặc chữ đều bị từ chối, không ghi gì |

Trong `trip_guard.py` không có dòng nào bị xóa hoặc sửa.

## 6. Commit

| Commit | Nội dung |
|---|---|
| `4e84dee` | Backend và test |
| `1593203` | Frontend và test |
| `801e326` | Hợp đồng API và bảng quyết định |

Báo cáo này nằm trong commit ngay sau `801e326`. Tất cả chưa push.

## 7. Rủi ro còn lại

1. **Số "Chuyến cần kiểm tra" sẽ tăng** nếu dữ liệu có nhiều chuyến cũ thiếu giờ về. Danh sách tối đa 20 dòng, chuyến khởi hành sớm nhất đứng trước, nên nhiều chuyến cũ có thể đẩy chuyến mới ra khỏi danh sách. Cách xử lý là bổ sung giờ về cho các đơn đó.
2. **Frontend và backend phải cập nhật cùng lúc.** Frontend cũ sẽ hiện `—` ở chỗ giờ kết thúc không biết.
3. **AI vẫn có thể diễn đạt sai** dù dữ liệu gửi đúng. Backend vẫn là nơi chặn; AI không tự ghi được gì.
4. **Khách xem đơn của mình qua Trợ lý đa năng** cũng thấy "Chưa xác định giờ kết thúc" khi chưa nhập giờ về.
5. Màn Lịch điều hành và Đơn đặt xe không hiện giờ giả, nhưng cũng chưa có cảnh báo thiếu giờ về; ngoài phạm vi lỗi đã báo.

## 8. Chưa thực hiện

- Không bổ sung giờ về cho chuyến cũ trong database.
- Không chạm staging, G2, DEMO; không migration; không push, merge, PR, deploy.
- Không xử lý thanh toán (gửi lại có thể tạo trùng, đã nêu ở Phase 2.6).
- Không bắt đầu Phase 3.
