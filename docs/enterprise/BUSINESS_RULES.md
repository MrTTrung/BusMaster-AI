# Quy tắc nghiệp vụ

Chỉ ghi các quy tắc **đã được duyệt** và quy tắc **đang có trong code**. Quy tắc mới phải được chủ dự án duyệt trước khi thêm vào đây. Nguồn chi tiết: `docs/BUSINESS_ANALYSIS.md`, `docs/BUSINESS_DECISION_MATRIX.md`, `AGENTS.md`.

## 1. Không được vi phạm (đã duyệt)

| # | Quy tắc | Thực thi trong code |
|---|---|---|
| BR-01 | Đăng ký công khai luôn tạo tài khoản `CUSTOMER` | `endpoints/auth.py` (register); `test_registration.py` |
| BR-02 | Khách hàng muốn làm tài xế phải gửi đơn ứng tuyển | `endpoints/driver_applications.py`; `test_driver_applications.py` |
| BR-03 | Chỉ `ADMIN` được duyệt đơn | `admin_router` với `require_roles("ADMIN")` |
| BR-04 | Khi duyệt: tài khoản được gán `DRIVER` và tạo hồ sơ tài xế `INACTIVE` | `services/driver_application.py` (`NEW_DRIVER_STATUS = "INACTIVE"`); `test_driver_applications.py` |
| BR-05 | Mỗi tài khoản có một vai trò chính cố định | `users.role`, enum `user_role` |
| BR-06 | Người dùng không tự đổi vai trò hay loại tài khoản; ADMIN đổi vai trò phải ghi lý do | `test_role_change.py`; Decision Matrix §12 |
| BR-07 | Mọi API phân quyền ở backend; vai trò đọc lại từ DB mỗi request | `api/deps/auth.py::require_roles` |
| BR-08 | Không tin quyền do frontend gửi lên | Như trên; frontend route guard không phải ranh giới bảo mật (D-14) |
| BR-09 | Không lộ thông tin tài xế/khách hàng trên API công khai | Không có route công khai trả dữ liệu cá nhân; D-13 (danh mục xe công khai) chưa duyệt |
| BR-10 | Không dùng dữ liệu mock thay cho API đã có | Frontend gọi API thật (`frontend/src/services/*`) |
| BR-11 | AI chỉ đề xuất; không tự sửa lịch đã xác nhận, không tự huỷ booking, không duyệt thanh toán | `services/ai/confirm.py` yêu cầu người xác nhận; `test_ai_safety.py`, `test_ai_copilot_actions.py` |
| BR-12 | Chống trùng lịch xe và tài xế | `services/trip_guard.py` (khoảng thời gian chồng nhau → 409; advisory lock); D-08 |
| BR-13 | Múi giờ nghiệp vụ `Asia/Ho_Chi_Minh`, lưu UTC | D-09 (đã duyệt; một số chỗ chưa chuyển đổi, xem Decision Matrix §4) |
| BR-14 | Ưu tiên ngừng dùng/lưu trữ thay vì xoá với dữ liệu vận hành và tài chính | D-12 (nguyên tắc); không có endpoint DELETE cho dữ liệu nghiệp vụ (chỉ có xoá tài liệu và hội thoại AI tạm trong RAM của chính người dùng) |
| BR-15 | Hoàn tiền: khoá dòng, số tiền dương, tổng hoàn không vượt số đã thu, chuyển trạng thái hợp lệ | `services/refund.py`; `test_refunds.py` |
| BR-16 | Dữ liệu của mỗi công ty tách biệt; công ty lấy từ tài khoản ở backend, không bao giờ từ request (Q-01, duyệt 2026-12-24) | `core/tenancy.py`, `api/deps/auth.py::bind_organization`; khoá ngoại kép; `test_tenant_isolation.py` |
| BR-17 | Công ty chỉ được tạo trên máy chủ (CLI); không thêm vai trò mới; 4 vai trò áp dụng trong phạm vi công ty | `cli/create_organization.py`; `test_create_organization.py` |
| BR-18 | Đăng ký công khai tạo tài khoản trong công ty `PUBLIC_ORGANIZATION_CODE` | `endpoints/auth.py` (`get_public_db`); `test_public_registration_goes_to_the_public_organization` |
| BR-19 | Chi nhánh không bị xoá, chỉ ngừng hoạt động | `services/organization.py`; `test_organizations.py` |
| BR-28 | Đơn Charter đi theo máy trạng thái D-10 (duyệt 2026-12-28): 6 trạng thái, 3 trạng thái cuối; xác nhận cần giá chốt và ghi nhận khách đồng ý; từ chối và huỷ cần lý do; huỷ chuyến trước khi huỷ đơn; không tự hoàn tiền | `services/charter_states.py`; `test_charter_states.py`; Decision Matrix §17. Chưa có: phạm vi chi nhánh của STAFF với dữ liệu Charter (cần migration) |

## 1b. Smart Mobility (duyệt 2026-12-24, `BUSINESS_DECISION_MATRIX.md` §14)

| # | Quy tắc | Thực thi trong code |
|---|---|---|
| BR-20 | Charter và Shared Ride song song; không đổi hành vi, dữ liệu, API của Charter | Bảng và API Shared Ride tách riêng (`/mobility`); test Charter giữ nguyên |
| BR-21 | ADMIN quản lý mọi chi nhánh; STAFF chỉ chi nhánh được phân công; DRIVER chỉ dữ liệu, xe, chuyến của mình; CUSTOMER chỉ dữ liệu và booking của mình | Đang triển khai (SM-A2) |
| BR-22 | Shared Ride: chỉ đón/trả ở điểm dừng đã duyệt; không bán vượt số ghế; không trùng ghế | Đã triển khai (SM-B1..B8, `tests/mobility/test_shared_ride.py`) |
| BR-23 | Hồ sơ tài xế/xe chỉ công khai khi ADMIN đã duyệt; thay đổi quan trọng phải duyệt lại; không công khai SĐT, giấy tờ, thông tin nhạy cảm | Đã triển khai (SM-D2, SM-E1; `test_profiles.py`, `test_showcase.py`) |
| BR-24 | Review chỉ sau chuyến hoàn thành; tách review xe và tài xế; không trùng, không giả | Đã triển khai (SM-E2, `tests/mobility/test_reviews.py`) |
| BR-25 | Blog: chỉ bài đã duyệt mới công khai; DRIVER chỉ gửi duyệt | Đã triển khai (SM-F1, `tests/mobility/test_blog.py`) |
| BR-26 | Không GPS giả; vị trí chỉ chia sẻ cho khách của chuyến, trong lúc chuyến chạy; có trạng thái dữ liệu cũ/mất tín hiệu | Chưa triển khai (SM-C1, SM-C2) |
| BR-27 | Giấy tờ xe: cảnh báo 30/15/7/1 ngày và khi quá hạn, trong hệ thống | Chưa triển khai (SM-D1) |

## 2. Còn mở, không được tự đặt ra

Công thức giá (D-06), số chuyến trên một booking (D-07), buffer/nghỉ tài xế/chặn bảo dưỡng (D-08), thứ tự trạng thái chuyến, trạng thái thanh toán và lịch (phần còn mở của D-10), đặt cọc/huỷ/hoàn tiền (D-11), chính sách xoá từng loại dữ liệu (D-12), danh mục xe công khai (D-13), đặt chỗ không cần tài khoản (D-03, D-04, D-05).

Quyết định cho phạm vi Enterprise: `DEVELOPMENT_PROGRESS.md`. Đã chốt 2026-12-24: Q-01 (đa công ty, schema chung + RLS), Q-02 (chỉ thuê nguyên xe; **được thay thế** cho phạm vi tương lai bởi quyết định Smart Mobility ngày 2026-12-24: thêm Shared Ride; đại lý/hoa hồng vẫn ngoài phạm vi), Q-03 (hoãn sổ cái và lương; làm chi phí và lợi nhuận chuyến trước), Q-04 (chỉ duyệt vitest + Testing Library).
