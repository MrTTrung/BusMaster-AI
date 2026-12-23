# AI Upgrade Roadmap (TASK 23)

- Ngày: 2026-12-23 · nhánh `feature/frontend-integration`
- Xem thêm: `AI_SYSTEM_AUDIT.md` (hiện trạng trước khi nâng cấp), `AI_SECURITY_REPORT.md`, `AI_TEST_REPORT.md`, `docs/API_INTEGRATION_CONTRACT.md` §12.

## 1. Đã làm, theo phase

| Phase | Commit | Kết quả |
|---|---|---|
| 0 – Audit | `1115d81` | `AI_SYSTEM_AUDIT.md`: truy vết 7 chức năng AI từ UI tới DB; không có chức năng giả hay dữ liệu mẫu; nêu các lỗ hổng chi phí và bảo mật |
| 5 – An toàn và chi phí | `466b45a` | Giới hạn token trả lời và suy nghĩ; `413` khi prompt quá dài; chống gọi trùng; giới hạn theo IP; timeout 30 giây; bản nháp vào khối `<draft_context>`; không gửi tên tài xế; doanh thu/lợi nhuận/giá theo P-01, P-02; test không thể chạm khoá thật |
| 1 – Copilot đặt xe khách hàng | `990092d` | Không tự đoán ngày về; câu trả lời liệt kê giá trị đã hiểu; chặn gửi trùng bằng ref |
| 2 – Copilot vận hành | `d730b61` | `GET /ai/operations/snapshot` (không AI) và `POST /ai/operations/ask` (dữ liệu / nhận định / đề xuất / thiếu dữ liệu) |
| 3 – AI Analytics | `6d0a6f9` | So sánh với kỳ trước cùng độ dài, từ truy vấn thật |
| 4 – Lịch xe và tài xế | `99e8eda` | `GET /ai/scheduling/report`: chuyến trùng và chuyến có xe/tài xế không hoạt động, kèm phương án thay thế có lý do; không áp dụng |
| 6 – Giao diện | `859355a` | Trang `/admin/ai-operations`; phạm vi dữ liệu và so sánh kỳ trước trên trang Phân tích đặt xe |

## 2. Chức năng đã có trước và vẫn giữ nguyên

- **Trợ lý lập chuyến cho nhân viên:** trích xuất, khớp khách, kiểm tra xe và tài xế thật, chấm điểm, gợi ý khung giờ, xác nhận có kiểm tra lại.
- **Trợ lý đặt xe cho khách hàng:** hội thoại nhiều lượt, biểu mẫu sửa được, dialog xác nhận, chống bấm hai lần, `POST /bookings` chỉ chạy sau khi khách xác nhận.
- **Hỏi đáp số liệu đặt xe:** đối chiếu số trong câu trả lời với dữ liệu gốc.
- **Theo dõi token cho ADMIN.**

## 3. Chưa làm được: thiếu API hoặc chờ quyết định nghiệp vụ

| Hạng mục | Lý do | Cần gì |
|---|---|---|
| Doanh thu, lợi nhuận | P-01 `PENDING BUSINESS APPROVAL`; AI trả lời `answerable = false` | Định nghĩa doanh thu được duyệt |
| Báo giá hoặc ước tính giá trong trợ lý | P-02 / D-06 chưa có công thức | Công thức giá |
| Tuyến đường, quãng đường, ETA | Không có dữ liệu tuyến hay quãng đường (màn hình Tuyến đường đang hoãn) | Nguồn dữ liệu tuyến được duyệt |
| Chặn xe đang bảo dưỡng, thời gian nghỉ, giãn cách | D-08, Q6 đang mở; hiện chỉ cảnh báo "cần kiểm tra" | Quy tắc được duyệt, rồi đưa vào `trip_guard` và `check_availability` |
| Đề xuất tài xế INACTIVE | T21-O1 đang mở; không đề xuất | Quyết định về điều kiện đủ của tài xế |
| "Hiệu suất sử dụng xe" (%) | Chưa có định nghĩa; hiện chỉ đếm số chuyến | Định nghĩa (theo giờ, theo ngày hay theo ghế) |
| Trạng thái sự cố (mở/đã xử lý) | Q19: sự cố không có trạng thái hay mức độ | Mô hình dữ liệu sự cố |
| Gợi ý chuyển trạng thái đơn hoặc chuyến | D-10 chưa chốt quy trình | Quy trình trạng thái |
| Dự báo nhu cầu | Chưa có phương pháp dự báo được duyệt; AI từ chối dự báo | Phương pháp và dữ liệu lịch sử |
| Xung đột chuyến–lịch (schedules) trong báo cáo | Báo cáo chỉ xét cặp chuyến–chuyến; lịch vẫn được kiểm tra khi ghi | Có thể bổ sung khi có nhu cầu (không cần quyết định nghiệp vụ) |
| Mở thẳng một chuyến từ báo cáo | `TripsPage` chưa hỗ trợ liên kết sâu theo id; liên kết hiện mở danh sách chuyến | Thêm tham số `?trip=<id>` cho TripsPage (việc giao diện nhỏ) |
| Giới hạn và cache dùng chung giữa nhiều worker | Đang ở bộ nhớ tiến trình | Duyệt kiến trúc và cài Redis (hoặc tương đương) |
| Chi phí bằng tiền | Chưa có bảng giá nhà cung cấp được duyệt | Bảng giá |

## 4. Đề xuất bước tiếp theo

1. **Chủ dự án chạy thử với Gemini thật**, ít lời gọi, trên DB dev hoặc staging:
   - xác nhận `thinkingConfig` được chấp nhận và câu trả lời không bị cắt;
   - đánh giá chất lượng câu trả lời của Copilot vận hành;
   - điều chỉnh `AI_MAX_OUTPUT_TOKENS` / `AI_THINKING_BUDGET` nếu cần.
2. **Quyết định các mục P-01, P-02, D-08, Q6, T21-O1, D-10.** Mỗi quyết định mở khoá một phần ở §3 mà không cần đổi kiến trúc AI: các quy tắc sẽ vào backend, AI chỉ đọc kết quả.
3. **Thêm liên kết sâu tới chuyến** cho báo cáo lịch.
4. **Kho dùng chung cho limiter và cache** trước khi chạy nhiều worker.
