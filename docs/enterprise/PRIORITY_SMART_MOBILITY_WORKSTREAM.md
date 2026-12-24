# Workstream ưu tiên: Smart Mobility

Sheet theo dõi riêng cho phạm vi ưu tiên (quyết định của chủ dự án ngày 2026-12-24). Thiết kế: `SMART_MOBILITY_ARCHITECTURE.md`. Backlog ERP còn lại ở `ENTERPRISE_REMAINING_BACKLOG.md`, không trộn vào đây.

Trạng thái: `TODO` · `IN PROGRESS` · `DONE` (đủ điều kiện Phần 9: code, test, RBAC + cách ly, API/UI, tài liệu, commit) · `PARTIAL` (phần làm được đã DONE, phần còn lại bị chặn) · `BLOCKED` (thiếu quyết định, ghi rõ).

Môi trường kiểm thử: PostgreSQL 18 tạm (tmpfs, không volume), test chạy bằng role runtime theo `docs/deployment/DATABASE_ROLES_RLS.md` mục 9. Không migrate `ai_smart_bus`.

## Phase A — Product Foundation

| TASK | Nội dung | Phụ thuộc | Trạng thái | Acceptance criteria | Bằng chứng | Commit |
|---|---|---|---|---|---|---|
| SM-A1 | Phạm vi sản phẩm, Charter/Shared Ride, mô hình dữ liệu, quyền | — | DONE | Tài liệu thiết kế; quyết định mới ghi ở Decision Matrix §14; quyết định còn thiếu liệt kê | `SMART_MOBILITY_ARCHITECTURE.md`, `BUSINESS_DECISION_MATRIX.md` §14 | (commit Phase A) |
| SM-A2 | Phạm vi chi nhánh: `users.branch_id`, ADMIN gán chi nhánh cho STAFF, helper kiểm chi nhánh | Q-01, RLS | DONE | STAFF chỉ thấy/ghi chi nhánh mình trên bảng Shared Ride; STAFF chưa phân công bị từ chối; ADMIN thấy mọi chi nhánh; không cross-company | Migration `a2c4e6f8b0d1` (upgrade/downgrade/upgrade); `tests/mobility/test_branch_scope.py` 7 test; suite 715 passed bằng role runtime; 2 đột biến bị bắt (không hợp lệ: công cụ đột biến hỏng; kết quả chạy lại ở mục Đính chính); vitest `staff-branch-field.test.tsx` 2 test; contract §16.1. Áp dụng cho bảng Charter: SM-H1 | (commit SM-A2) |

## Phase B — Shared Ride Core

| TASK | Nội dung | Phụ thuộc | Trạng thái | Acceptance criteria | Bằng chứng | Commit |
|---|---|---|---|---|---|---|
| SM-B1 | Điểm dừng được duyệt (`stops`) | SM-A2 | DONE (backend) | Tạo → `PENDING_APPROVAL`; chỉ ADMIN duyệt; chỉ `APPROVED` dùng được; chi nhánh và công ty cách ly; RLS | `test_stop_approval_and_branch_scope`, `test_stop_coordinates_are_validated`; đột biến bỏ lọc chi nhánh bị bắt. | |
| SM-B2 | Tuyến và điểm trên tuyến (`routes`, `route_stops`) | SM-B1 | DONE (backend) | Thứ tự duy nhất; điểm phải `APPROVED` và cùng chi nhánh; ≥ 2 điểm; điểm đầu cho đón, điểm cuối cho xuống | `test_route_rules`. | |
| SM-B3 | Giá theo chặng (`route_fares`), cấu hình ADMIN | SM-B2 | DONE (backend) | Chỉ ADMIN; giá > 0; cặp điểm theo đúng chiều tuyến; audit; không công thức tự tính | `test_fares_are_admin_only_and_follow_the_route`, `test_missing_fare_is_not_bookable`. | |
| SM-B4 | Chuyến theo tuyến (`ride_trips`, `ride_trip_stops`) | SM-B2 | DONE (backend) | Chụp điểm và giờ dự kiến từ tuyến; `seat_capacity` ≤ số ghế xe; chống trùng xe/tài xế với cả chuyến Charter và lịch | `test_trip_creation_rules_and_conflicts`, `test_charter_and_shared_ride_block_each_other`, `test_trip_cancel_and_update_rules`; đột biến bỏ kiểm chi nhánh chuyến bị bắt. | |
| SM-B5 | Đặt chỗ theo chặng và tồn ghế (`ride_bookings`, `ride_seat_segments`) | SM-B3, SM-B4 | DONE (backend) | Không bán vượt; không trùng ghế (unique ở DB); đồng thời: test song song; điểm đón/xuống hợp lệ; giá chụp lại; chưa có giá → 409 | `test_segment_inventory_never_oversells`, `test_database_refuses_a_double_sold_seat`, `test_concurrent_bookings_do_not_oversell` (8 luồng/3 ghế → 3×201, 5×409), `test_staff_books_*`, `test_customers_see_only_*`; đột biến bỏ khoá chuyến và bỏ kiểm ghế đều bị bắt. Migration `b5c7d9e1f3a5` (từ đầu + downgrade/upgrade), RLS 8 bảng FORCE; suite 733 passed bằng role runtime; contract §16.2. Backend xong, giao diện: SM-B9 | |
| SM-B6 | Huỷ booking (nhân viên; khách theo cấu hình, mặc định tắt) | SM-B5 | DONE (backend) | Trả ghế; lý do bắt buộc; không hoàn tiền tự động; cấu hình trống → khách không tự huỷ được | `test_cancellation` (mặc định tắt → 403; trong hạn → 409; lý do bắt buộc; trả ghế; audit). | |
| SM-B7 | Lên xe/xuống xe/vắng mặt, vòng đời chuyến | SM-B5 | DONE (backend) | Chỉ tài xế được giao; chỉ khi `IN_PROGRESS`; kết thúc chuyến khi còn khách trên xe → 409 | `test_driver_runs_the_trip`. | |
| SM-B8 | Tìm chuyến công khai (điểm đi/đến, ghế trống theo chặng) | SM-B5 | DONE (backend) | Chỉ chuyến `OPEN` của công ty công khai; không lộ dữ liệu cá nhân, biển số, id người dùng | `test_public_search_is_an_allowlist`, `test_unauthenticated_access_is_limited_to_public`; chuyến `IN_PROGRESS` chỉ bán được khi điểm đón chưa qua. | |
| SM-B9 | Giao diện Shared Ride: ADMIN/STAFF (điểm dừng, tuyến, giá, chuyến), khách (tìm và đặt chỗ), tài xế (danh sách khách, lên/xuống) | SM-B1..B8 | DONE (chờ kiểm trình duyệt ở SM-I) | API thật, không mock; loading/empty/error; responsive | `/admin/shared-ride` (tab Chuyến, Tuyến & giá, Điểm dừng; cấu hình tự huỷ cho ADMIN), `/rides` (tìm công khai, đặt ghế), `/my-rides`, `/driver/rides`; vitest `mobility.test.ts` + `SharedRidePages.test.tsx` 11 test (tổng 24); tsc và `vite build` đạt. Chưa chạy E2E trên trình duyệt | |

## Phase C — Live Trip

| TASK | Nội dung | Phụ thuộc | Trạng thái | Acceptance criteria | Bằng chứng |
|---|---|---|---|---|---|
| SM-C1 | Tài xế gửi vị trí; cập nhật trạng thái điểm (đến/rời) | SM-B7 | DONE | Chỉ tài xế được giao, chỉ `IN_PROGRESS`; toạ độ hợp lệ; không nhận vị trí tương lai | Migration `c9d1e3f5a7b9` (`ride_trip_locations`, RLS FORCE, runtime chỉ SELECT/INSERT); `test_only_the_assigned_driver_reports_while_running`, `test_locations_are_append_only_for_the_runtime_role`, `test_stop_progress_is_recorded_in_order`; 3 đột biến bị bắt (không hợp lệ: công cụ đột biến hỏng; kết quả chạy lại ở mục Đính chính) |
| SM-C2 | Khách theo dõi chuyến: vị trí, `freshness`, ETA theo lịch + độ trễ | SM-C1 | DONE | Chỉ khi có booking hiệu lực và chuyến đang chạy; `STALE`/`NO_SIGNAL` rõ ràng | `test_customer_live_view_freshness_and_eta`, `test_live_view_is_private`, `test_no_live_view_outside_the_running_trip`; 3 đột biến bị bắt (không hợp lệ: công cụ đột biến hỏng; kết quả chạy lại ở mục Đính chính); `LiveTripPanel` (vitest 3 test) trên `/my-rides` và `/admin/shared-ride` |
| SM-C3 | Giao diện tài xế: danh sách khách theo điểm, thao tác lên/xuống | SM-B7 | DONE (chờ kiểm trình duyệt ở SM-I) | Responsive mobile | `/driver/rides`: đến/rời điểm, chia sẻ vị trí thật (người lái bật, trình duyệt xin quyền), nút ≥ 40 px; `use-location-sharing` vitest 2 test |

Ghi chú kỹ thuật (không phải quy tắc nghiệp vụ): `LOCATION_STALE_SECONDS = 120`, `LOCATION_FUTURE_TOLERANCE_SECONDS = 30`; trình duyệt gửi tối đa 1 vị trí / 15 giây. Chưa có bản đồ (Q-05) nên chỉ hiện toạ độ và tiến độ theo điểm.

## Phase D–H (tóm tắt, chi tiết bổ sung khi tới phase)

| TASK | Nội dung | Trạng thái | Ghi chú |
|---|---|---|---|
| SM-D1 | Giấy tờ xe + cảnh báo 30/15/7/1/quá hạn (trong hệ thống) | DONE | Migration `d1e3f5a7b9c1` (RLS FORCE, unique (xe, loại) trừ OTHER); `test_vehicle_documents.py` 13 test (gồm từng mốc 30/15/7/1/quá hạn); suite 752 passed bằng role runtime; 4 đột biến bị bắt (không hợp lệ: công cụ đột biến hỏng; kết quả chạy lại ở mục Đính chính); trang `/admin/vehicle-documents` (vitest 4 test); contract §16.4. Chưa upload tệp (Q-04) |
| SM-D2 | Hồ sơ tài xế/xe mở rộng, gửi duyệt, duyệt lại khi đổi | DONE | Migration `e3f5a7b9c1d3` (2 bảng, RLS FORCE, bản đã duyệt `published` tách riêng); `test_profiles.py` 4 test; suite 756 passed bằng role runtime; 4 đột biến bị bắt (không hợp lệ: công cụ đột biến hỏng; kết quả chạy lại ở mục Đính chính); `/admin/profiles`, `/driver/my-profile` (vitest 4 test); contract §16.5 |
| SM-D3 | Thư viện ảnh xe | BLOCKED (một phần) | Lưu trữ tệp chưa duyệt (Q-04). Làm được: mô hình dữ liệu và luồng duyệt; upload chờ duyệt storage |
| SM-E1 | Showcase xe công khai, lọc, chi tiết | DONE | `/api/v1/showcase` chỉ bản đã duyệt, DTO allowlist, không biển số (D-13), chưa có ảnh (SM-D3); `test_showcase.py` 4 test; trang `/fleet`, `/fleet/vehicles/:id`, `/fleet/drivers/:id`; contract §16.7 |
| SM-E2 | Đánh giá xe và tài xế | DONE | Migration `f5a7b9c1d3e5`; chỉ chuyến `COMPLETED` của chính khách, xe và tài xế riêng, không trùng; ADMIN ẩn có lý do (SM-Q10); `test_reviews.py` 5 test; trang `/my-reviews`, `/admin/reviews`; contract §16.6 |
| SM-F1 | Blog: danh mục, bài, kiểm duyệt, bookmark | DONE (không ảnh) | Migration `a7b9c1d3e5f7` (3 bảng, RLS FORCE); bản đã xuất bản tách riêng; `test_blog.py` 5 test; `/blog`, `/blog/:id`, `/admin/blog`, `/driver/blog`; contract §16.8. Ảnh trong bài chờ storage (Q-04) |
| SM-G1 | Charter + Showcase, phân biệt hai loại booking ở UI | DONE | Chỉ giao diện, không đổi API/dữ liệu Charter. Trang chủ giới thiệu hai dịch vụ; nhãn tách "Đơn thuê xe" (Charter) và "Vé đi chung", có liên kết chéo; `/book?seats=N` điền sẵn cỡ xe từ trang chủ và showcase (gợi ý, khách sửa được; giá trị sai bị bỏ qua); vitest 3 test |
| SM-H1 | Gắn chi nhánh cho bảng Charter (migration đưa dữ liệu cũ vào chi nhánh chính) | BLOCKED (SM-Q12) | Hệ thống chưa có khái niệm "chi nhánh chính"; cần quyết định trước khi viết migration dữ liệu. Tới lúc đó phạm vi chi nhánh chỉ áp dụng cho Shared Ride (kiến trúc §2) |
| SM-H2 | Màn hình quản trị tuyến, điểm, chuyến, booking Shared Ride, nội dung | DONE | Tuyến/điểm/chuyến có từ SM-B9; thêm tab "Vé" ở `/admin/shared-ride` (lọc trạng thái, phân trang, huỷ vé `BOOKED` có lý do; STAFF theo chi nhánh do backend áp); nội dung: `/admin/profiles`, `/admin/reviews`, `/admin/blog`; vitest `BookingsTab.test.tsx` 2 test |
| SM-I | Kiểm thử E2E, đồng thời, browser, Docker | DONE một phần | **Đồng thời**: `tests/mobility/test_concurrency.py` 4 test bằng role runtime (6 khách tranh 3 ghế → đúng 3 vé; chặng chồng/không chồng; review trùng song song → 1; bookmark song song → 1), chạy lặp 3 lần đạt; bỏ khoá dòng chuyến → test bắt được. **Docker**: build lại image backend/frontend (tag `sm-i`); image không có `.env`, không có `tests/`, chạy user `app`, có migration `a7b9c1d3e5f7`; chạy thử image backend với DB test cô lập (role runtime): health `database: connected`, API công khai 200, API cần đăng nhập 401, log không lỗi; `check_deploy_config.py` 54 PASS (kiểm tĩnh). **Trình duyệt/E2E**: BLOCKED, dự án chưa có Playwright/Cypress, cài thêm cần duyệt (AGENTS.md); chưa kiểm giao diện trên trình duyệt thật. Suite lúc đó: 773 passed + 1 test chập chờn có sẵn (`test_ai_candidate_refs.py::test_codes_depend_only_on_position_not_on_the_ids`, prompt chứa thời gian hiện tại; chạy riêng 5/5 đạt; module AI không đổi). Ghi trước đây "781 passed" là đếm sai (xem Đính chính) |
| SM-J | Chuẩn bị phát hành | DONE (tài liệu) | `docs/enterprise/SMART_MOBILITY_RELEASE_NOTES.md`: chức năng, 7 migration theo thứ tự, cấu hình, kết quả kiểm, việc phải làm trước Production, mục bị chặn/giả định, rollback. **Không** tuyên bố Production-ready. Chưa push, chưa merge (cần duyệt) |

## Quyết định còn thiếu (không tự đặt ra)

| Mã | Câu hỏi | Ảnh hưởng | Cách xử lý tạm |
|---|---|---|---|
| SM-Q1 | Chính sách giá chặng (D-06) | Giá | ADMIN nhập giá từng cặp điểm; không công thức |
| SM-Q2 | Huỷ/hoàn tiền Shared Ride (D-11): khách được tự huỷ trước bao lâu, hoàn bao nhiêu | Huỷ | Nhân viên huỷ có lý do; khách tự huỷ tắt mặc định, bật bằng cấu hình |
| SM-Q3 | Thanh toán Shared Ride: trả trước hay trên xe, cổng thanh toán (Q-05) | Thanh toán | Booking ghi giá, chưa gắn `payments` |
| SM-Q4 | Lưu trữ tệp ảnh và giấy tờ (Q-04) | Ảnh xe, ảnh giấy tờ, ảnh blog | Mô hình dữ liệu và duyệt trước; upload sau khi duyệt |
| SM-Q5 | Ai duyệt điểm dừng (đề xuất: ADMIN) | SM-B1 | Đang dùng ADMIN, có thể đổi |
| SM-Q6 | Chọn ghế cụ thể hay hệ thống tự xếp | UI đặt chỗ | Hệ thống tự xếp ghế trống thấp nhất; khách không chọn số ghế |
| SM-Q7 | Booking code cho khách (D-05) | Tra cứu | Chưa làm |
| SM-Q8 | Ngưỡng dữ liệu GPS cũ | Live Trip | Cấu hình kỹ thuật, mặc định 120 giây |
| SM-Q9 | Ai xác minh giấy tờ xe | SM-D1 | Đang dùng ADMIN (giống SM-Q5), STAFF nhập và cập nhật; có thể đổi |
| SM-Q12 | Chi nhánh cho dữ liệu Charter (SM-H1) | SM-H1 | Cần quyết định: (1) chi nhánh nào là "chính" của mỗi công ty (cờ mới? chi nhánh tạo đầu tiên? mã cố định?); (2) công ty chưa có chi nhánh thì làm gì (tạo tự động hay để trống); (3) bảng nào nhận `branch_id` (bookings, trips, schedules, vehicles, drivers?); (4) đơn Charter mới của khách công khai thuộc chi nhánh nào. Chưa làm cho tới khi có quyết định |
| SM-Q11 | Quy tắc blog chưa có trong yêu cầu | SM-F1 | Giả định: chỉ tác giả sửa bài; mọi tác giả (kể cả ADMIN/STAFF) phải qua duyệt, ADMIN/STAFF được duyệt; chỉ ADMIN gỡ bài đã xuất bản (về `REJECTED`); blog toàn công ty, không theo chi nhánh; không công khai tên tác giả. Có thể đổi |
| SM-Q10 | Ai kiểm duyệt (ẩn) đánh giá | SM-E2 | Giả định: chỉ ADMIN ẩn/hiện lại, có lý do và nhật ký; STAFF chỉ xem; không xoá, không sửa đánh giá. Có thể đổi |

## Đính chính 2026-12-24 (kiểm thử đột biến)

Công cụ đột biến dùng trong phiên làm việc này (`mutate.py`, ngoài repo) gọi `bash` từ Python. Trên máy này `bash` là WSL, nên lệnh test **không hề chạy** và công cụ luôn báo "bắt được". Mọi con số "N đột biến bị bắt" của SM-A2, Phase B, C, D1, D2, E1/E2, F1 và SM-I ghi trước đây đều **không có giá trị**. Ma trận đột biến RLS (`docs/deployment/DATABASE_ROLES_RLS.md` mục 8) ghi số test thất bại cụ thể, nên không dùng công cụ này.

Đã sửa công cụ: gọi Git Bash trực tiếp, báo lỗi nếu test không chạy, và kiểm bằng một đột biến không làm gì (kết quả SURVIVED). Chạy lại thật:

| Phần | Bắt được / tổng | Lỗ hổng tìm thấy và test bổ sung |
|---|---|---|
| SM-A2 | 3/3 | — |
| Phase B | 5/5 sau bổ sung | Trước khi bổ sung có 2 đột biến sống sót: bỏ kiểm "điểm dừng còn được duyệt" khi đặt vé; bỏ lọc chi nhánh ở danh sách vé. Đã thêm `test_booking_rechecks_that_stops_are_still_approved` và `test_staff_list_only_bookings_of_its_branch` |
| Phase C | 3/3 | — |
| SM-D1 | 4/4 | — |
| SM-D2 | 4/4 | — |
| SM-E1/E2 | 6/6 | — |
| SM-F1 | 6/6 sau bổ sung | Duyệt lại một bài đã sửa có thể giữ bản cũ: đã thêm bước sửa, duyệt, kiểm bản công khai mới trong `test_blog.py` |
| SM-I | 3/3 lần chạy | Bỏ khoá dòng chuyến không bị phát hiện, vì khoá chính ghế-chặng vẫn chặn bán vượt. Đã thêm `test_parallel_bookings_all_fit_when_seats_suffice`: không có khoá thì vé hợp lệ bị từ chối |

Cách đếm kết quả cũng sai một lần: lệnh đếm tính cả dấu chấm trong thông báo lỗi. Con số SM-I phải là 773 passed + 1 chập chờn. Các lần chạy không có lỗi (715, 733, 739, 752, 756, 765, 770) không bị ảnh hưởng. Lần chạy đầy đủ sau đính chính: 777 test Smart Mobility và lõi đều passed (đếm theo `--collect-only`).

Lịch sử Git không được viết lại. Message của các commit dưới đây vẫn ghi kết quả đột biến không hợp lệ; số liệu đúng là bảng ở trên:
`29d5ed6` (Phase B), `800e4a8` (Phase C), `8b058aa` (SM-D1), `09efa63` (SM-D2), `3c62b33` (SM-E1/E2), `3a20b7e` (SM-F1), `f49ef99` (SM-I: "Removing the trip lock is caught", thực tế phải đến `47db2ce` mới có test bắt được). Message của `2ecb260` (SM-A2) không ghi số đột biến, nhưng dòng SM-A2 trong bảng thì có. Commit `5bf168e` (ERP-1) chạy bằng công cụ đã sửa, kết quả hợp lệ.

## Nhật ký

| Ngày | Việc | Bằng chứng |
|---|---|---|
| 2026-12-24 | Phase A: thiết kế, tách workstream và backlog | Tài liệu trong commit Phase A |
| 2026-12-24 | SM-A2: STAFF gán chi nhánh, helper phạm vi chi nhánh | 7 test, suite 715 passed (runtime role) |
| 2026-12-24 | Phase B backend: điểm dừng, tuyến, giá chặng, chuyến, đặt chỗ theo chặng, huỷ, tài xế, tìm công khai | 18 test, suite 733 passed (runtime role); migration từ đầu; 4 đột biến bị bắt (không hợp lệ: công cụ đột biến hỏng; kết quả chạy lại ở mục Đính chính) |
| 2026-12-24 | SM-B9 giao diện Shared Ride | vitest 24 passed, tsc, build |
| 2026-12-24 | Phase C Live Trip (backend + giao diện) | 6 test backend, suite 739 passed (runtime role); migration chu kỳ; 6 đột biến bị bắt (không hợp lệ: công cụ đột biến hỏng; kết quả chạy lại ở mục Đính chính); vitest 29 passed |
| 2026-12-24 | SM-D1 giấy tờ xe và cảnh báo hết hạn | 13 test backend, suite 752 passed; 4 đột biến bị bắt (không hợp lệ: công cụ đột biến hỏng; kết quả chạy lại ở mục Đính chính); vitest 33 passed |
| 2026-12-24 | SM-D2 hồ sơ xe và tài xế có duyệt | 4 test backend, suite 756 passed; 4 đột biến bị bắt (không hợp lệ: công cụ đột biến hỏng; kết quả chạy lại ở mục Đính chính); vitest 37 passed |
| 2026-12-24 | Đính chính kiểm thử đột biến: sửa công cụ, chạy lại thật, thêm 4 test cho các lỗ hổng tìm thấy | Xem mục Đính chính |
| 2026-12-24 | SM-J ghi chú phát hành | Tài liệu; không đổi code |
| 2026-12-24 | SM-I kiểm thử đồng thời + Docker | 4 test đồng thời; suite 773 passed + 1 test AI chập chờn có sẵn (trước đây ghi nhầm 781, xem Đính chính); image build + chạy thử với DB test; E2E trình duyệt BLOCKED |
| 2026-12-24 | SM-H2 tab Vé đi chung cho vận hành; SM-H1 BLOCKED (SM-Q12) | vitest 48 passed, tsc, build; backend không đổi |
| 2026-12-24 | SM-G1 Charter + Showcase trên giao diện | vitest 46 passed, tsc, build; backend không đổi |
| 2026-12-24 | SM-F1 blog (danh mục, duyệt, bookmark) | 5 test backend, suite 770 passed (runtime role); migration chu kỳ; 5 đột biến bị bắt (không hợp lệ: công cụ đột biến hỏng; kết quả chạy lại ở mục Đính chính); vitest 43 passed, tsc, build |
| 2026-12-24 | SM-E2 đánh giá + SM-E1 showcase công khai | 9 test backend, suite 765 passed (runtime role); migration chu kỳ; 5 đột biến bị bắt (không hợp lệ: công cụ đột biến hỏng; kết quả chạy lại ở mục Đính chính); vitest 40 passed, tsc, build |
