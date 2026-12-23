# AI Tool Registry (TASK 24)

- Ngày: 2026-12-23 · nhánh `feature/frontend-integration`
- Mã nguồn: `backend/app/services/ai/copilot/tools.py` (READ/PREPARE), `write_tools.py` (WRITE), `orchestrator.py`, `actions.py`.
- API xem danh mục theo vai trò: `GET /api/v1/ai/copilot/tools`.

## 1. Nguyên tắc

1. AI không gọi API. Mô hình chỉ trả về một kế hoạch JSON (`mode` = `reply` | `clarify` | `tools`, tối đa 3 `tool_calls`, mỗi lời gọi gồm `tool` và `arguments_json`). Backend làm mọi việc còn lại.
2. Backend kiểm tra từng lời gọi theo thứ tự:
   1. công cụ có trong `REGISTRY`;
   2. vai trò người dùng có trong `tool.roles`;
   3. tham số hợp lệ theo `input_model` (pydantic, `extra="forbid"`);
   4. tối đa 3 lời gọi mỗi lượt; lời gọi trùng bị bỏ.

   Lời gọi bị loại được trả về trong `rejected_calls` kèm lý do. Lý do có thể là "Công cụ không tồn tại trong danh mục được phép", "Vai trò của bạn không được dùng công cụ này", "Tham số không hợp lệ: …" hoặc "Vượt quá 3 công cụ mỗi lượt".
3. Công cụ chạy bằng service hiện có với **người dùng đang đăng nhập**, nên RBAC và phạm vi dữ liệu là của service. Ví dụ: `booking_service.get_multi` tự giới hạn khách hàng vào đơn của chính họ.
4. Danh mục gửi cho mô hình chỉ gồm công cụ của vai trò hiện tại. Giá trị `suggest_page` cũng được lọc theo vai trò.
5. Mô hình chỉ thấy mã tham chiếu `DH-xx` (đơn), `CH-xx` (chuyến), `TX-xx` (tài xế), `XE-xx` (xe) và `TL-xx` (tài liệu), kèm gợi ý an toàn: không tên tài xế, không số điện thoại, không địa chỉ đầy đủ. Màn hình mới hiển thị nhãn đầy đủ. Mã chỉ có giá trị trong một cuộc trò chuyện, tức một người dùng và một vai trò.
6. Không có công cụ nào để:
   - tính giá;
   - tính doanh thu hoặc lợi nhuận;
   - phân công tài xế;
   - sửa lịch đã xác nhận;
   - xác nhận thanh toán, hoàn tiền;
   - huỷ đơn;
   - quyết định mục PENDING trong `BUSINESS_DECISION_MATRIX.md`.

   Test `registry_declares_every_field_and_has_no_forbidden_tools` khoá điều này. Yêu cầu những việc trên (kể cả bằng giọng nói) nhận câu trả lời từ chối hoặc lời gọi bị loại. E2E đã thử "Hủy đơn DH-01".

## 2. Danh mục

Vai trò: S = ADMIN + STAFF, D = DRIVER, C = CUSTOMER.

| Công cụ | Loại | Vai trò | Service / API tương ứng | Tham số | Kết quả |
|---|---|---|---|---|---|
| `search_bookings` | READ | S | truy vấn đơn (như `GET /bookings`) | `status?`, `date_from?`, `date_to?`, `basis` departure/created, `limit` 1–20 | Bảng đơn DH-xx, trạng thái, giờ, số khách, số chuyến đã xếp |
| `booking_statistics` | READ | S | `booking_analytics` | `date_from?`, `date_to?`, `basis` | Số đơn theo trạng thái, đơn chờ, đơn sắp đi chưa có chuyến. **Không có doanh thu (P-01)** |
| `operations_overview` | READ | S | `operations_snapshot` | `horizon_days` 1–31 | KPI vận hành, chuyến cần kiểm tra, số cặp trùng lịch |
| `maintenance_overview` | READ | S | `operations_snapshot` | `horizon_days` | Xe đang, sắp hoặc quá hạn bảo dưỡng |
| `scheduling_conflicts` | READ | S | `scheduling_report` | `horizon_days` | Chuyến trùng xe hoặc tài xế, xe hoặc tài xế không hoạt động, phương án thay thế (không áp dụng) |
| `booking_detail` | READ | S | `booking_service.get` + `check_availability` | `booking_ref` DH-xx | Trạng thái, chuyến đã xếp, vì sao chưa có xe hoặc tài xế. Chỉ kiểm tra, **không phân công** |
| `trip_detail` | READ | S, D | `trip_service.get` | `trip_ref` CH-xx | Trạng thái, xe. Tài xế không nhận thông tin đơn (P-08) |
| `search_documents` | READ | S | tìm từ khoá cục bộ trong tài liệu đã tải | `query` 2–200 | Vị trí khớp. Đoạn trích chỉ lên màn hình, không gửi AI |
| `my_bookings` | READ | C | `booking_service.get_multi` (phạm vi khách) | `status?`, `limit` | Đơn của chính khách |
| `my_booking_detail` | READ | C | `booking_service.get` | `booking_ref` | Chi tiết đơn của chính khách |
| `my_trips` | READ | D | `trip_service.get_multi` (phạm vi tài xế) | `status?`, `limit` | Chuyến của chính tài xế |
| `suggest_page` | PREPARE | S, D, C | — | `page` (lọc theo vai trò), `reason?` | Liên kết tới màn hình để người dùng tự thao tác |
| `draft_text` | PREPARE | S | `write_draft` (như `POST /ai/writing`) | `task`, `brief`, `target_language`, `tone` | Bản nháp để xem, sửa, sao chép. Không gửi đi đâu |
| `report_incident` | WRITE | S, D | `incident_service.create_for_trip` (như `POST /trips/{id}/incidents`) | `trip_ref`, `incident_type`, `category`, `description` 5–2000, `occurred_at?` (không ở tương lai) | Bản xem trước, rồi bản ghi sự cố sau khi người dùng xác nhận |
| `create_maintenance` | WRITE | S | `maintenance_service.create` (như `POST /vehicles/{id}/maintenance`) | `vehicle_ref` **hoặc** `license_plate`, `maintenance_type`, `start_date`, `end_date`, `next_due_date?`, `description?` | Bản xem trước (cảnh báo nếu xe có chuyến trùng thời gian, D-08/Q6 chưa duyệt chặn), rồi bản ghi bảo dưỡng sau xác nhận |

Hai công cụ WRITE là phạm vi chủ dự án duyệt ngày 2026-12-23. Không có công cụ WRITE nào cho khách hàng.

## 3. Luồng một tin nhắn

```
người dùng ──► POST /ai/copilot/ask
  ├─ rate limit (30 yêu cầu / 10 phút / người dùng, 120 / IP); khoá theo cuộc trò chuyện (409 nếu đang bận)
  ├─ Lời gọi 1 (plan): catalogue theo vai trò + 6 lượt gần nhất <history> + mã đã biết + <user_input>
  ├─ backend kiểm tra từng tool_call ──► rejected_calls
  ├─ READ / PREPARE: chạy với user hiện tại ──► tool_results (bảng, ghi chú, liên kết, bản nháp)
  ├─ WRITE: prepare() kiểm tra quyền + dữ liệu ──► pending_actions (KHÔNG ghi gì)
  └─ Lời gọi 2 (answer): chỉ khi có READ thành công; dữ liệu nằm trong <data>.
     Không có READ thì câu trả lời được tạo cố định:
     "Đã chuẩn bị thao tác chờ xác nhận… Chưa có dữ liệu nào được ghi…"
```

`unverified_numbers` liệt kê các số trong câu trả lời không có trong dữ liệu công cụ.

## 4. Thêm một công cụ

1. Tạo `input_model` (kế thừa `_Input`, mọi trường có kiểu và giới hạn).
2. Viết `run(ctx, args) -> ToolOutput`, chỉ gọi service đã có RBAC. Với WRITE, viết `prepare` và `execute` (dùng `audit.stage`).
3. Khai báo `Tool(...)` với vai trò hẹp nhất, `kind`, `api`, `confirmation`, `result`.
4. Thêm test: vai trò không được phép bị loại, tham số sai bị loại, dữ liệu ngoài phạm vi không lộ.
5. Cập nhật bảng này và `docs/API_INTEGRATION_CONTRACT.md` §13.
