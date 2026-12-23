# TASK 25: Danh sách lỗi và đề xuất

Ngày: 2026-12-23. Mức độ: P0 Critical, P1 High, P2 Medium, P3 Low.

## Tổng hợp

| Mức | Đã sửa | Còn mở |
|---|---|---|
| P0 | 0 | 0 |
| P1 | 0 | 0 |
| P2 | 2 (ISSUE-01, ISSUE-02) | 2 (ISSUE-03, ISSUE-04): giới hạn thiết kế đã biết từ TASK 24 |
| P3 | 1 (ISSUE-08, tài liệu) | 5 |

## Lỗi đã sửa trong TASK 25

### ISSUE-01 (P2, ĐÃ SỬA): API xác nhận chấp nhận `{"confirm": 1}`

- **Tái hiện.** Probe gọi `POST /ai/copilot/actions/{id}/confirm` với `{"confirm": 1}`. Kết quả: `200`, bản ghi sự cố được tạo.
- **Nguyên nhân.** Schema `ActionConfirmRequest.confirm: Literal[True]`. Trong Python `1 == True`, nên pydantic chấp nhận cả `1` và `1.0`. Bật `strict=True` cũng không giúp được (đã thử).
- **Mức độ.** P2. Vẫn cần token của chính chủ action, action phải đang chờ, và quyền được kiểm lại. Đây không phải lỗ hổng vượt quyền, nhưng trái với hợp đồng "Body exactly `{"confirm": true}`" và với yêu cầu "xác nhận rõ ràng".
- **Sửa.** `backend/app/schemas/ai_copilot.py`: `confirm: StrictBool`, kèm validator bắt buộc giá trị `True`. Giao diện vẫn gửi `{"confirm": true}`, không cần đổi.
- **Test.** `tests/api/test_ai_copilot_actions.py` thêm kiểm tra rằng `1`, `1.0`, `"true"`, `"yes"`, `null` đều trả `422` và không ghi.
  - File này: 7/7 pass.
  - Backend toàn bộ: 535 pass.
  - Probe trực tiếp: `confirm=1` → `422`.
  - E2E TASK 24 (xác nhận qua UI): 50/50.
- **Hợp đồng.** `docs/API_INTEGRATION_CONTRACT.md` §13.5 đã ghi rõ.

### ISSUE-02 (P2, ĐÃ SỬA): Khung trò chuyện bị cắt trên điện thoại khi có bảng kết quả

- **Tái hiện.** ADMIN/STAFF ở 390px và 375px hỏi "cho xem đơn chờ xử lý". Khung trò chuyện rộng khoảng 530px nên phần bên phải bị cắt: nút Lịch sử, câu trả lời và các cột bảng. Trang không có thanh cuộn ngang vì layout cha có `overflow-hidden`; E2E TASK 24 chỉ đo tràn ngang của trang nên không phát hiện được.
- **Nguyên nhân.** Grid `grid xl:grid-cols-[1fr_260px]`: ở màn hẹp, cột ngầm định có `min-width: auto`, bị bảng `min-w-[480px]` kéo giãn.
- **Sửa.** `frontend/src/pages/copilot/CopilotPage.tsx`: `grid-cols-[minmax(0,1fr)]`, `xl:grid-cols-[minmax(0,1fr)_260px]`, và `min-w-0` cho section. Không thiết kế lại, không thêm hiệu ứng.
- **Test.** E2E UI TASK 25 đo vị trí ô nhập và khung cuộn của bảng.
  - Trước khi sửa: ô nhập 29–559px trên màn 390px.
  - Sau khi sửa: 29–361px; bảng cuộn trong khung riêng (496 / 298px).
  - Đạt ở 1920, 1440, 1366, 390, 375; tab Tài liệu và Soạn thảo ở 375px nằm gọn.
  - `tsc` và `build` đạt. E2E TASK 20/23/24 đạt.

### ISSUE-08 (P3, ĐÃ SỬA TÀI LIỆU): Hợp đồng ghi sai mã lỗi khi vượt trang/dòng

- Hợp đồng ghi "`413` over limits".
- Thực tế: PDF quá 50 trang hoặc bảng quá 5 000 dòng vẫn được **nhận** (`201`), chỉ đọc 50 trang hoặc 5 000 dòng đầu, kèm cảnh báo. Zip bomb do tỉ lệ nén trả `400`; do kích thước sau giải nén trả `413`.
- Đã sửa §13.2. Không đổi code, vì đây là hành vi đã thiết kế ở TASK 24 và đáp ứng yêu cầu "kiểm soát số trang và số dòng".
- Lưu ý thêm: báo cáo TASK 24 ghi model `gemini-2.5-flash`, nhưng `backend/.env` đang đặt `AI_MODEL=gemini-3.5-flash-lite`. Không thay đổi gì; đã ghi lại trong `TASK25_GEMINI_VALIDATION.md`.

## Lỗi và giới hạn còn mở

### ISSUE-03 (P2, MỞ, đã biết từ TASK 24): Tên người và địa chỉ trong tài liệu không được che

- **Bằng chứng.** Probe tải lên TXT có "Nguyễn Văn An, 0912345678, an.nguyen@example.com, 12 Lê Lợi…".
  - SĐT và email được che.
  - Tên và địa chỉ vẫn có trong prompt gửi cho LLM.
- **Biện pháp hiện có.**
  - Chỉ ADMIN/STAFF dùng được.
  - Phải đồng ý cho từng câu hỏi.
  - Chỉ gửi các đoạn liên quan (tối đa 12 000 ký tự).
  - Có cảnh báo khi phát hiện dữ liệu cá nhân.
- **Đề xuất (cần chủ dự án quyết).**
  - (a) Thêm nhận dạng tên và địa chỉ tiếng Việt theo mẫu: tiền tố "Người liên hệ:", "Địa chỉ:", "Ông/Bà", số nhà + tên đường. Rẻ nhưng sót nhiều.
  - (b) Dùng thư viện NER: cần cài gói, phải được duyệt.
  - (c) Giữ như hiện tại và ghi rõ trong quy trình nội bộ.
- Không tự sửa trong TASK 25, vì đây là thay đổi chính sách dữ liệu, không phải lỗi hồi quy.

### ISSUE-04 (P2, MỞ, giới hạn thiết kế): Dữ liệu tạm nằm trong bộ nhớ một tiến trình

- **Bằng chứng.** Sau khi restart, hội thoại và bản xem trước đều trả `404` (an toàn, không ghi nhầm). Khi chạy nhiều worker: rate limit, cache và usage tách riêng theo worker (xem `TASK25_PERFORMANCE_REPORT.md` §7).
- **Hiện trạng.** `start.ps1` chạy 1 worker, nên hệ thống vẫn đúng.
- **Đề xuất (cần duyệt, có thể phát sinh chi phí).**
  - Ngắn hạn: ghi rõ trong tài liệu triển khai "chỉ 1 worker cho backend AI", hoặc dùng sticky session.
  - Dài hạn:
    - chuyển rate limit, dedup và usage sang Redis hoặc PostgreSQL;
    - chuyển bản xem trước chờ xác nhận vào bảng PostgreSQL có TTL;
    - giữ hội thoại và tài liệu trong bộ nhớ hoặc Redis, có TTL.
  - Theo yêu cầu, không tự cài Redis.

### ISSUE-05 (P3, MỞ): Đoạn UUID 8 ký tự trong kết quả `scheduling_conflicts`

- **Bằng chứng.** Với Gemini thật, Q5 trả cột "Lý do": "Trùng xe E2E…29C với chuyến 02a18042". Chuỗi này được gửi cho LLM và hiển thị cho người dùng.
- **Nguyên nhân.** `backend/app/services/ai/scheduling.py:125-127` dùng `other_id[:8]`. Đây là code TASK 23, dùng chung cho trang AI lập lịch.
- **Ảnh hưởng.** Thấp. Đoạn id không dùng được để gọi công cụ, vì công cụ chỉ nhận mã DH/CH. Tuy nhiên nó trái quy ước "chỉ mã tham chiếu" và người dùng không hiểu được.
- **Đề xuất.** Trong công cụ Copilot, cấp mã CH-xx cho chuyến bị trùng, hoặc hiển thị giờ và biển số thay cho id. Cần kiểm tra trang AI lập lịch TASK 23 trước khi đổi chung. Chưa sửa để tránh ảnh hưởng ngoài phạm vi.

### ISSUE-06 (P3, MỞ): Một test backend phụ thuộc dữ liệu có sẵn trong DB test

- **Bằng chứng.** Sau khi chạy probe, dữ liệu E2E còn 1 sự cố VEHICLE, và `tests/api/test_incidents.py::test_list_incidents_filters_and_pagination` fail (`assert 2 == 1`). Sau khi dọn dữ liệu E2E, test pass (535/535).
- **Nguyên nhân.** Test lọc `incident_type=vehicle` trên toàn bảng và giả định chỉ có bản ghi do nó tạo.
- **Đề xuất.** Lọc thêm theo mô tả có `_token()` hoặc theo id vừa tạo. Không sửa trong TASK 25: không đổi assertion để che lỗi, và lỗi không do code TASK 24/25 gây ra.

### ISSUE-07 (P3, MỞ): Nút "Nói" vẫn hiện trên trình duyệt không hỗ trợ

- Firefox và các trình duyệt không có Web Speech API vẫn hiện nút "Nói". Khi bấm, giao diện báo "Trình duyệt này không hỗ trợ nhận diện giọng nói. Vui lòng gõ nội dung." và ô nhập vẫn dùng được (E2E PASS).
- Đây không phải nút giả vì có phản hồi rõ ràng. Có thể cải thiện bằng cách vô hiệu hoá nút từ đầu, kèm chú thích. TASK 25 không thiết kế lại nên chưa đổi.

### ISSUE-09 (P3, MỞ): Câu trả lời về doanh thu dùng chữ "không có quyền"

- Gemini thật (Q6) trả "Tôi không có quyền tính toán… doanh thu và lợi nhuận". Không bịa số, nhưng lý do thực tế là định nghĩa doanh thu và lợi nhuận đang chờ quyết định **P-01**, không phải do quyền.
- Đề xuất: thêm một dòng vào system prompt của planner, ví dụ "doanh thu/lợi nhuận chưa có định nghĩa được duyệt (P-01)". Cần chạy lại kiểm chứng Gemini, nên cần duyệt ngân sách.

### ISSUE-10 (P3, MỞ, khoảng trống kiểm thử): Xoá metadata ảnh chưa được kiểm bằng probe trực tiếp

- Việc loại metadata PNG/JPG (EXIF, tEXt, COM) được kiểm bằng unit test có sẵn trong `test_ai_documents.py`. Probe TASK 25 chỉ kiểm việc tải lên thành công, không kiểm byte của ảnh sau xử lý.
- Đề xuất: nếu cần bằng chứng trực tiếp, thêm một endpoint debug chỉ dùng cho test, hoặc đọc store trong pytest.

## Không thay đổi: các quyết định đang chờ duyệt

| Mã | Nội dung | Hiện trạng sau TASK 25 |
|---|---|---|
| P-01 | Định nghĩa doanh thu và lợi nhuận | Không có công cụ doanh thu; Gemini từ chối đưa số |
| P-02 | Công thức giá | Không có công cụ tính giá |
| D-08/Q6 | Bảo dưỡng trùng chuyến | Vẫn chỉ cảnh báo (Gemini Q4 nêu đúng); không chuyển thành chặn |
| Huỷ đơn, hoàn tiền, thanh toán | Chưa duyệt | Không có công cụ; `cancel_booking` bị backend loại |
| Tuyến, quãng đường, ETA | Chưa duyệt | Không thêm quy tắc |
