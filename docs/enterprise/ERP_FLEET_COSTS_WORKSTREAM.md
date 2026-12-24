# Workstream ERP-1 — Chi phí vận hành xe

Mục 1 của `ENTERPRISE_REMAINING_BACKLOG.md`. Căn cứ: Q-03, chốt ngày 2026-12-24: "Hoãn sổ cái, công nợ và lương. Làm trước: theo dõi chi phí (nhiên liệu, cầu đường, chi phí xe) và lợi nhuận chuyến từ dữ liệu ghi nhận".

| Mã | Việc | Trạng thái | Bằng chứng |
|---|---|---|---|
| ERP-1a | Ghi chi phí nhiên liệu, cầu đường, chi phí khác theo xe; tuỳ chọn gắn với một chuyến (Charter hoặc Shared Ride) của chính xe đó | DONE | Migration `b9c1d3e5f7a9` (RLS FORCE); `tests/mobility/test_vehicle_costs.py` 4 test bằng role runtime; contract §17 |
| ERP-1b | Huỷ dòng sai (không sửa, không xoá), có lý do và nhật ký | DONE | Chỉ ADMIN (giả định ERP-Q1) |
| ERP-1c | Tổng hợp theo xe trong kỳ, cộng chi phí bảo dưỡng có sẵn | DONE | `GET /vehicle-costs/summary` |
| ERP-1d | Giao diện `/admin/vehicle-costs`: lọc, tổng theo loại và theo xe, ghi chi phí, huỷ dòng | DONE | vitest `VehicleCostsPage.test.tsx` 3 test |
| ERP-1e | Đính kèm hoá đơn | BLOCKED | Chưa duyệt nơi lưu tệp (Q-04) |
| ERP-1f | Tài xế tự ghi chi phí (đổ dầu, phí đường) cho chuyến của mình | Chưa làm | Cần quyết định ERP-Q2 |

## Giả định và câu hỏi (không tự đặt ra)

| Mã | Câu hỏi | Đang làm |
|---|---|---|
| ERP-Q1 | Ai được huỷ dòng chi phí | Giả định: chỉ ADMIN; STAFF ghi và xem. Có thể đổi |
| ERP-Q2 | Tài xế có được ghi chi phí không, có cần duyệt không | Chưa làm cho tới khi có quyết định |
| ERP-Q3 | Có cần thêm loại chi phí ngoài nhiên liệu, cầu đường (ví dụ bến bãi, rửa xe) | Hiện chỉ có `FUEL`, `TOLL`, `OTHER` (kèm ghi chú). Thêm loại khi được duyệt |
| ERP-Q4 | Chi phí có thuộc chi nhánh không | Hiện dùng chung toàn công ty, vì xe Charter chưa có chi nhánh (SM-H1, SM-Q12) |

## Kiểm chứng

- Suite backend chạy bằng role runtime trên database test cô lập: 781 passed (777 có sẵn + 4 test mới).
- Migration chạy thử: downgrade một bước rồi upgrade lại.
- 5 đột biến chạy thật đều bị bắt (công cụ đã sửa, xem mục Đính chính của workstream Smart Mobility): bỏ kiểm chuyến cùng xe, bỏ ẩn dòng đã huỷ, cho ghi ngày tương lai, cho STAFF huỷ dòng, bỏ cận dưới của kỳ bảo dưỡng.
- vitest 51 passed; `tsc` và `vite build` sạch.
- Chưa kiểm giao diện trên trình duyệt thật. Không chạy migration trên `ai_smart_bus`.

## Việc tiếp theo

Mục 2 của backlog (lợi nhuận chuyến) dùng các dòng chi phí có gắn chuyến. Cần thêm doanh thu của Charter và Shared Ride.
