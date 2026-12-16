# AI-powered Bus Booking & Fleet Management Platform

> Tài liệu yêu cầu và đặc tả đầu vào cho Claude Code. Nội dung nghiệp vụ
> bên dưới được chuyển từ tài liệu DOCX người dùng cung cấp. Không tự ý
> thay đổi yêu cầu nguồn; mọi điểm chưa rõ phải được ghi nhận để xin xác
> nhận.

## Hướng dẫn thực thi dành cho Claude Code

### Mục tiêu

-   Đọc toàn bộ đặc tả nghiệp vụ bên dưới trước khi thay đổi mã nguồn.
-   Đây là đặc tả sản phẩm mục tiêu cho hệ thống đặt xe và quản lý đội
    xe AI Smart Bus.
-   Trước khi code, kiểm tra repository hiện tại: branch, git status,
    commit gần nhất, cấu trúc frontend/backend, API hiện có,
    database/migrations, tests và tài liệu dự án.
-   Đối chiếu yêu cầu với trạng thái triển khai thực tế; lập bảng
    `Đã có / Thiếu / Một phần / Không phù hợp / Cần quyết định` kèm bằng
    chứng (file, endpoint, test).
-   Ưu tiên hoàn thiện MVP theo P0 trước; không triển khai P1/P2/P3 khi
    P0 chưa đạt nghiệm thu.
-   Tận dụng kiến trúc, API, model, migration và UI hiện có. Không viết
    lại hoặc thay thế hàng loạt chỉ vì sở thích cá nhân.

### Quy tắc an toàn khi làm việc trong repository

-   Không chuyển branch, reset, clean, rebase, force-push, xóa file hoặc
    ghi đè công việc hiện có nếu chưa được người dùng cho phép.
-   Không dùng `git add .`; chỉ stage đúng các file thuộc module đang
    làm.
-   Không đưa `.env`, API key, secrets, `.agent/`, `.agents/`,
    `skills-lock.json` hoặc dữ liệu cá nhân vào commit.
-   Không tự bịa endpoint, trường dữ liệu, trạng thái, giá, booking code
    hoặc quy tắc nghiệp vụ. Nếu backend chưa hỗ trợ, ghi rõ và đề xuất
    phương án chờ xác nhận.
-   Backend là nguồn xác thực cuối cùng cho authentication,
    authorization và business rules; frontend chỉ ẩn/hiện giao diện theo
    quyền, không thay thế kiểm tra backend.
-   Không để AI truy cập trực tiếp database. AI chỉ được gọi các công cụ
    nghiệp vụ được backend phân quyền.
-   AI không tự xác nhận đơn, tự sửa lịch đã xác nhận, tự hủy đơn hoặc
    tự ghi nhận thanh toán.
-   Mọi thay đổi dữ liệu phải có validation, authorization và audit log
    phù hợp. Kiểm tra xung đột phân xe trong transaction database.
-   Tiền tệ dùng kiểu số chính xác (NUMERIC/DECIMAL), không dùng
    floating point cho nghiệp vụ tiền.
-   Giữ nguyên dữ liệu và thay đổi chưa commit của người dùng. Không sửa
    ngoài phạm vi task đã xác định.

### Quy trình bắt buộc cho từng module

1.  Đọc code và tài liệu liên quan; nêu rõ phạm vi file sẽ sửa.
2.  Xác định contract API/backend thực tế trước khi tích hợp UI.
3.  Thực hiện một module nhỏ, không làm dàn trải nhiều module cùng lúc.
4.  Chạy kiểm thử phù hợp ngay sau thay đổi: typecheck, unit/integration
    tests, build và kiểm thử API nếu có.
5.  Sửa lỗi phát sinh trong phạm vi module; không che lỗi bằng
    mock/fallback giả.
6.  Báo cáo file thay đổi, bằng chứng test, rủi ro và phần còn thiếu.
7.  Chỉ commit sau khi test đạt; commit riêng theo module. Không
    push/merge nếu chưa được yêu cầu.

### Thứ tự ưu tiên theo tài liệu nguồn

-   P0: Quản lý xe, tài xế, đặt xe, lịch trình; kiểm tra trùng lịch;
    tính giá; khách hàng đặt xe trực tuyến.
-   P1: Bản đồ, AI nhập lịch, nhắc nhở; báo cáo tài chính, CRM.
-   P2: OCR, giọng nói, Driver PWA; GPS, dự báo doanh thu.
-   P3: Dự đoán bảo dưỡng, SaaS nhiều nhà xe.

### Đầu ra bắt buộc sau mỗi đợt làm việc

-   Tóm tắt trạng thái trước và sau khi sửa.
-   Danh sách file đã tạo/sửa/xóa (nếu có).
-   API/backend contract được sử dụng, không suy đoán.
-   Lệnh kiểm thử đã chạy và kết quả thực tế.
-   Các yêu cầu đã hoàn thành, chưa hoàn thành, bị chặn và cần người
    dùng quyết định.
-   Đề xuất đúng một bước tiếp theo có mức ưu tiên cao nhất.

------------------------------------------------------------------------

## Đặc tả sản phẩm gốc (chuyển từ DOCX)

AI-powered Bus Booking & Fleet Management Platform

Hệ thống đặt xe, điều hành lịch trình, quản lý phương tiện, tài xế,
khách hàng, chi phí và trợ lý AI trên cùng một nền tảng.

## 1.1. Mục tiêu sản phẩm

Xây dựng hệ thống giải quyết 5 vấn đề chính:

Khách hàng có thể tự đặt xe trực tuyến 24/7.

Chủ xe quản lý toàn bộ lịch trình của 1--3 xe.

AI hỗ trợ nhập đơn từ văn bản, giọng nói, ảnh và tin nhắn.

Tự động tính giá thuê, chi phí và lợi nhuận từng chuyến.

Nhắc lịch, tránh trùng xe và hỗ trợ tài xế hoàn thành chuyến đi.

## 1.2. Đối tượng sử dụng

  Admin                 Toàn quyền quản lý
  --------------------- --------------------------------------------
  Khách hàng            Tìm xe, gửi yêu cầu, đặt xe, theo dõi đơn
  Nhân viên điều hành   Quản lý đơn, lịch xe, báo giá
  Tài xế                Xem lịch, nhận chuyến, cập nhật trạng thái
  Vai trò               Quyền và nhiệm vụ

Với quy mô hiện tại, một người có thể đảm nhiệm cả vai trò Admin và điều
hành. Hệ thống vẫn nên phân quyền ngay từ đầu.

## 1.3. Phạm vi phương tiện

Xe 29 chỗ.

Xe 35 chỗ.

Xe 45 chỗ.

Có thể bổ sung loại xe khác trong tương lai.

Quản lý biển số, tài xế, đăng kiểm, bảo hiểm và bảo dưỡng.

## 2. Thiết kế các phân hệ chức năng

Tôi đề xuất 10 phân hệ chính.

Module 01 -- Quản lý phương tiện

Chức năng:

Thêm, sửa, xóa và xem thông tin xe.

Quản lý biển số và số chỗ.

Quản lý hình ảnh xe.

Quản lý tình trạng hoạt động.

Theo dõi lịch sử sửa chữa.

Theo dõi đăng kiểm và bảo hiểm.

Theo dõi số km vận hành.

Trạng thái xe:

  Trạng thái    Ý nghĩa
  ------------- -----------------------
  Available     Sẵn sàng
  Reserved      Đã được xếp lịch
  In Trip       Đang thực hiện chuyến
  Maintenance   Đang bảo dưỡng
  Inactive      Ngừng hoạt động

Module 02 -- Đặt xe trực tuyến (Customer Booking)

Đây là giao diện dành cho khách hàng.

Khách hàng không cần tài khoản vẫn có thể gửi yêu cầu đặt xe.

Thông tin cần nhập:

Họ tên.

Số điện thoại.

Email (không bắt buộc).

Điểm đón.

Điểm đến.

Ngày và giờ khởi hành.

Ngày và giờ kết thúc.

Số lượng hành khách.

Loại xe mong muốn.

Số điểm dừng.

Yêu cầu riêng.

Quy trình đặt xe: khách hàng truy cập website

Chọn loại xe và nhập lịch trình

02

Hệ thống kiểm tra

Kiểm tra xe, thời gian và sức chứa

03

AI hỗ trợ báo giá

Tính giá dự kiến và tạo yêu cầu

04

Admin xác nhận

Kiểm tra lịch và chốt giá

05

Khách xác nhận đặt xe

Nhận thông tin và trạng thái đặt xe

06

Hoàn thành chuyến đi

Cập nhật thanh toán và đánh giá

Lưu ý: Đặt xe trực tuyến ban đầu nên là yêu cầu đặt xe chờ xác nhận,
không tự động cam kết có xe hoặc chốt giá khi chưa được chủ xe duyệt.

Module 03 -- Quản lý lịch trình và điều phối xe

Đây là trung tâm vận hành của hệ thống.

Chức năng:

Lịch xe theo ngày, tuần, tháng.

Lọc lịch theo biển số.

Lọc lịch theo tài xế.

Hiển thị chuyến đang chạy.

Cảnh báo lịch trùng.

Kiểm tra thời gian nghỉ giữa các chuyến.

Tự động đề xuất xe phù hợp.

Gán tài xế cho chuyến.

Hủy hoặc đổi lịch.

Với 1--3 xe, thuật toán không cần quá phức tạp. Tuy nhiên, cần thiết kế
tốt để mở rộng sau này.

Quy tắc phân xe:

Xe phải có đủ sức chứa.

Xe không được trùng thời gian chuyến.

Xe không ở trạng thái bảo dưỡng.

Tài xế phải có bằng lái phù hợp và còn hiệu lực.

Tài xế không được bị trùng lịch.

Phải tính cả thời gian xe di chuyển đến điểm đón và quay về nếu cần.

Module 04 -- AI Assistant

Đây là phần tạo sự khác biệt của sản phẩm.

AI có 4 phương thức tiếp nhận dữ liệu:

  Phương thức              Công nghệ
  ------------------------ --------------------------
  Nhập văn bản             LLM
  Nhập giọng nói           Speech-to-Text
  Chụp ảnh giấy đặt xe     OCR + Vision
  Nhập nội dung tin nhắn   LLM + trích xuất dữ liệu

Ví dụ bạn nhập:

Ngày 5/11 có khách thuê xe 45 chỗ đi Hà Nội, đón ở Thái Nguyên lúc 6 giờ
sáng, về lúc 18 giờ, giá dự kiến 7 triệu.

AI sẽ trích xuất:

Sau đó:

Kiểm tra thông tin còn thiếu.

Kiểm tra lịch xe.

Đề xuất phương tiện.

Tính lại báo giá theo bảng giá.

Hiển thị bản xem trước.

Chờ Admin xác nhận.

AI cũng có thể trả lời:

Hôm nay xe nào chạy?

Ngày mai xe 45 chỗ có trống không?

Tháng này doanh thu bao nhiêu?

Chuyến nào chưa thanh toán?

Xe nào sắp đến hạn bảo dưỡng?

Quan trọng: AI chỉ được đọc và thực hiện các thao tác đã được phân
quyền. Không cho AI tự ý sửa lịch đã xác nhận, hủy đơn hoặc thu tiền.

Module 05 -- Bản đồ và định tuyến

Tích hợp bản đồ với những chức năng:

Tìm kiếm địa điểm.

Chọn điểm đón/trả.

Hiển thị tuyến đường.

Tính khoảng cách.

Ước tính thời gian di chuyển.

Thêm điểm dừng.

Tính cả chiều đi và chiều về.

Ước tính nhiên liệu.

Tôi đề xuất hỗ trợ hai chế độ:

Chế độ 1 -- Lập lịch: Admin xem tuyến đường, khoảng cách và thời gian dự
kiến.

Chế độ 2 -- Theo dõi: Tài xế chia sẻ GPS từ điện thoại để chủ xe xem vị
trí khi đang chạy.

GPS thực tế cần quyền định vị, xử lý chạy nền và chính sách bảo mật phù
hợp; không nên giả định chỉ tích hợp bản đồ là có thể theo dõi xe trực
tiếp.

## Module 06 -- Quản lý tài chính

Các tính năng:

Báo giá chuyến đi.

Quản lý doanh thu.

Quản lý chi phí.

Quản lý công nợ.

Quản lý tiền đặt cọc.

Quản lý thanh toán.

Báo cáo lợi nhuận.

Công thức:

Chi phí bao gồm:

Nhiên liệu.

Lương tài xế.

Phí cầu đường.

Ăn nghỉ.

Bến bãi.

Bảo dưỡng và khấu hao phân bổ.

Các chi phí phát sinh.

Hệ thống phải phân biệt giá báo khách, giá đã chốt và tiền thực tế đã
thu.

## Module 07 -- Quản lý tài xế

Hồ sơ tài xế.

Số điện thoại.

Loại bằng lái.

Hạn sử dụng bằng lái.

Lịch làm việc.

Số chuyến.

Tiền công.

Lịch sử sự cố.

Đánh giá của khách.

  Thời điểm                   Nội dung
  --------------------------- ------------------
  Khi có yêu cầu mới          Thông báo Admin
  Trước chuyến 1 ngày         Nhắc tài xế
  Trước chuyến 2 giờ          Nhắc kiểm tra xe
  Khi khách chưa thanh toán   Nhắc công nợ
  Khi xe đến hạn bảo dưỡng    Cảnh báo Admin
  Khi sắp hết hạn đăng kiểm   Cảnh báo Admin

Các kênh: thông báo trên ứng dụng, email, Zalo hoặc SMS tùy khả năng
tích hợp.

## Module 09 -- Quản lý khách hàng CRM

Thông tin khách hàng.

Lịch sử đặt xe.

Số chuyến đã sử dụng.

Tổng tiền đã chi.

Công nợ.

Đánh giá.

Phân loại khách hàng thân thiết.

AI có thể đề xuất khách hàng cần chăm sóc và gợi ý chương trình ưu đãi.

Module 10 -- Dashboard và báo cáo

Các chỉ số quan trọng:

Tổng số xe.

Xe đang rảnh.

Xe đang chạy.

Số chuyến trong ngày.

Đơn chờ xác nhận.

Doanh thu ngày/tháng.

Tổng chi phí.

Lợi nhuận.

Công nợ.

Tỷ lệ sử dụng xe.

## 3. Thiết kế cơ sở dữ liệu (Database Design)

Tôi đề xuất sử dụng PostgreSQL. Đây là cơ sở dữ liệu phù hợp vì hệ thống
có nhiều mối quan hệ giữa khách hàng, xe, tài xế, đơn đặt xe, lịch trình
và thanh toán.

## 3.1. Sơ đồ quan hệ dữ liệu (ERD)

Cấu trúc dữ liệu gồm 15 bảng chính:

  STT   Bảng              Chức năng
  ----- ----------------- ------------------------
  1     users             Tài khoản đăng nhập
  2     customers         Khách hàng
  3     vehicles          Thông tin xe
  4     drivers           Thông tin tài xế
  5     bookings          Đơn đặt xe
  6     trips             Chuyến đi thực tế
  7     trip_stops        Các điểm đón/trả/dừng
  8     schedules         Lịch phân xe và tài xế
  9     price_rules       Bảng giá
  10    payments          Thanh toán
  11    expenses          Chi phí chuyến đi
  12    maintenance       Bảo dưỡng
  13    notifications     Thông báo
  14    reviews           Đánh giá khách hàng
  15    ai_interactions   Lịch sử tương tác AI

## 3.2. Thiết kế chi tiết từng bảng

1.  users -- Tài khoản

  Trường          Kiểu dữ liệu   Ý nghĩa
  --------------- -------------- --------------------------------
  id              UUID           Khóa chính
  full_name       VARCHAR        Họ tên
  email           VARCHAR        Email
  phone           VARCHAR        Số điện thoại
  password_hash   TEXT           Mật khẩu đã mã hóa
  role            ENUM           ADMIN, STAFF, DRIVER, CUSTOMER
  is_active       BOOLEAN        Trạng thái

2.  vehicles -- Phương tiện

  Trường                Kiểu dữ liệu   Ý nghĩa
  --------------------- -------------- ----------------
  id                    UUID           Khóa chính
  license_plate         VARCHAR        Biển số
  vehicle_type          VARCHAR        Loại xe
  seat_capacity         INT            Số chỗ
  brand                 VARCHAR        Hãng xe
  manufacture_year      INT            Năm sản xuất
  fuel_consumption      DECIMAL        Lít/100 km
  status                ENUM           Trạng thái
  registration_expiry   DATE           Hạn đăng kiểm
  insurance_expiry      DATE           Hạn bảo hiểm
  current_odometer      DECIMAL        Số km hiện tại

3.  drivers -- Tài xế

  Trường           Kiểu dữ liệu   Ý nghĩa
  ---------------- -------------- --------------------
  id               UUID           Khóa chính
  user_id          UUID           Liên kết tài khoản
  license_number   VARCHAR        Số bằng lái
  license_class    VARCHAR        Hạng bằng
  license_expiry   DATE           Hạn bằng
  status           ENUM           Trạng thái

4.  bookings -- Đơn đặt xe

  Trường                    Kiểu dữ liệu   Ý nghĩa
  ------------------------- -------------- -----------------
  id                        UUID           Mã đặt xe
  customer_id               UUID           Khách hàng
  pickup_address            TEXT           Điểm đón
  destination               TEXT           Điểm đến
  departure_time            TIMESTAMP      Giờ đi
  return_time               TIMESTAMP      Giờ về
  passenger_count           INT            Số khách
  requested_seat_capacity   INT            Loại xe yêu cầu
  quoted_price              DECIMAL        Giá báo
  confirmed_price           DECIMAL        Giá chốt
  status                    ENUM           Trạng thái đơn
  notes                     TEXT           Ghi chú

5.  trips -- Chuyến đi

  Trường         Kiểu dữ liệu   Ý nghĩa
  -------------- -------------- -------------------
  id             UUID           Mã chuyến
  booking_id     UUID           Đơn đặt xe
  vehicle_id     UUID           Xe được phân
  driver_id      UUID           Tài xế
  actual_start   TIMESTAMP      Giờ chạy thực tế
  actual_end     TIMESTAMP      Giờ kết thúc
  distance_km    DECIMAL        Quãng đường
  status         ENUM           Trạng thái chuyến

6.  payments -- Thanh toán

  Trường           Kiểu dữ liệu   Ý nghĩa
  ---------------- -------------- -----------------------
  id               UUID           Mã thanh toán
  booking_id       UUID           Đơn đặt xe
  amount           DECIMAL        Số tiền
  payment_method   VARCHAR        Tiền mặt/chuyển khoản
  payment_type     VARCHAR        Đặt cọc/thanh toán
  payment_date     TIMESTAMP      Ngày thanh toán
  status           ENUM           Trạng thái

7.  expenses -- Chi phí

  Trường         Kiểu dữ liệu   Ý nghĩa
  -------------- -------------- --------------
  id             UUID           Mã chi phí
  trip_id        UUID           Chuyến đi
  category       VARCHAR        Loại chi phí
  amount         DECIMAL        Số tiền
  description    TEXT           Mô tả
  expense_date   DATE           Ngày chi

3.3. Quan hệ giữa các bảng

Một quyết định thiết kế quan trọng: Không nên gộp bookings và trips
thành một bảng.

Booking là yêu cầu thuê xe của khách.

Trip là chuyến xe được xác nhận và thực hiện.

Cách tách này giúp bạn quản lý được cả đơn chưa xác nhận, đơn bị hủy và
chuyến đi thực tế.

Ngoài ra, nên dùng UUID làm khóa chính, tiền tệ lưu theo VND bằng kiểu
số chính xác (NUMERIC), không dùng số thực dấu phẩy động.

## 4. Thiết kế kiến trúc hệ thống

Tôi đề xuất kiến trúc Modular Monolith trong phiên bản đầu tiên, thay vì
Microservices.

Với 1--3 xe, Microservices sẽ làm tăng độ phức tạp triển khai mà chưa
đem lại lợi ích tương xứng.

## 4.1. Công nghệ cụ thể

  Thành phần   Công nghệ                  Lý do
  ------------ -------------------------- -------------------------
  Frontend     React + TypeScript         Giao diện hiện đại
  UI           Tailwind CSS + shadcn/ui   Dễ thiết kế dashboard
  Backend      Python FastAPI             Phù hợp AI
  Database     PostgreSQL                 Quản lý quan hệ dữ liệu
  ORM          SQLAlchemy                 Kết nối database
  Migration    Alembic                    Quản lý thay đổi DB
  AI           LLM API                    Trợ lý tiếng Việt
  OCR          Vision API / OCR           Đọc ảnh đặt xe
  Speech       Speech-to-Text             Nhận dạng giọng nói
  Map          Google Maps / VietMap      Bản đồ và định tuyến
  Deployment   Docker                     Đóng gói ứng dụng
  CI/CD        GitHub Actions             Kiểm thử và triển khai

## 4.2. Cách AI kết nối với hệ thống

Đây là điểm cần thiết kế cẩn thận.

AI không được truy cập trực tiếp vào database. Thay vào đó:

Người dùng gửi yêu cầu.

AI phân tích và nhận diện ý định.

AI gọi các công cụ nghiệp vụ đã được cấp quyền.

Backend kiểm tra dữ liệu.

Backend trả kết quả cho AI.

AI giải thích kết quả cho người dùng.

Ví dụ, khi hỏi "Ngày mai xe nào trống?", AI gọi chức năng kiểm tra lịch
xe, backend truy vấn PostgreSQL và trả kết quả.

Khi muốn tạo chuyến, AI tạo bản nháp và chờ xác nhận.

## 5. Thiết kế API

Các API nên được tổ chức theo từng nhóm nghiệp vụ.

  Nhóm            Endpoint mẫu                 Chức năng
  --------------- ---------------------------- --------------------------
  Auth            POST /api/auth/login         Đăng nhập
  Vehicles        GET /api/vehicles            Danh sách xe
  Vehicles        POST /api/vehicles           Thêm xe
  Drivers         GET /api/drivers             Danh sách tài xế
  Bookings        POST /api/bookings           Tạo đơn
  Bookings        GET /api/bookings            Xem đơn
  Bookings        PATCH /api/bookings/{id}     Cập nhật đơn
  Trips           POST /api/trips              Tạo chuyến
  Schedules       GET /api/schedules           Xem lịch xe
  Pricing         POST /api/pricing/estimate   Ước tính giá
  Maps            POST /api/maps/route         Tính tuyến
  AI              POST /api/ai/chat            Trò chuyện với AI
  AI              POST /api/ai/parse-booking   Phân tích yêu cầu đặt xe
  Reports         GET /api/reports/revenue     Báo cáo doanh thu
  Notifications   GET /api/notifications       Danh sách thông báo

Các API thay đổi dữ liệu phải có xác thực, kiểm tra quyền và ghi nhật ký
thao tác. Việc phân xe cũng phải thực hiện kiểm tra xung đột trong
transaction database để tránh hai người đồng thời đặt cùng một xe.

## 6. Thiết kế giao diện (UI/UX)

Tôi đề xuất 3 khu vực giao diện chính.

## 6.1. Admin Dashboard

Fleet Management Dashboard UI -- MotoSync by Ravinthranath A on Dribbble

MyFleetOS --- Fleet Management Software for Turo Hosts

FLITTEO - Infrastructure de la mobilité africaine \| FLITTEO - Gestion
intelligente de flotte

13

Menu bên trái:

Dashboard.

Quản lý xe.

Quản lý tài xế.

Đơn đặt xe.

Lịch trình.

Bản đồ.

Khách hàng.

Tài chính.

AI Assistant.

Báo cáo.

Cài đặt.

## 6.2. Customer Booking Website

RideCharter - Plantilla HTML5 para servicios de alquiler y fletamento de
autobuses

Bus Rental --- Web Platform by Fiona Bui on Dribbble

Instant Bus/Van Chartering Service Malaysia & Singapore \| Easygo.com.my

12

Trang khách hàng gồm:

Trang chủ.

Giới thiệu dịch vụ.

Danh sách xe.

Đặt xe.

Tra cứu đơn hàng.

Chính sách.

Liên hệ.

Nên có nút gọi điện và Zalo rõ ràng để khách lớn tuổi vẫn dễ đặt xe.

## 6.3. Driver App

New Coach Manager Driver App

Streamline communications and repetitive manual tasks - Sengerio

Mobile App Driver #2 - Transporta by Jordan Alfarishy for Valid - Virtue
Digital Indonesia on Dribbble

12

Tài xế chỉ cần những chức năng thiết yếu:

Đăng nhập.

Xem chuyến sắp tới.

Xem thông tin khách.

Mở bản đồ.

Xác nhận bắt đầu chuyến.

Cập nhật đã đến điểm đón.

Kết thúc chuyến.

Báo cáo sự cố.

Không nên đưa quá nhiều chức năng quản trị vào ứng dụng tài xế.

## 7.1. Thứ tự ưu tiên phát triển

Vì chỉ có 1--3 xe, tôi không muốn bạn mất quá nhiều thời gian vào những
tính năng AI phức tạp trước khi hệ thống cơ bản hoạt động.

  Mức độ   Chức năng
  -------- ----------------------------------------
  P0       Quản lý xe, tài xế, đặt xe, lịch trình
  P0       Kiểm tra trùng lịch, tính giá
  P0       Khách hàng đặt xe trực tuyến
  P1       Bản đồ, AI nhập lịch, nhắc nhở
  P1       Báo cáo tài chính, CRM
  P2       OCR, giọng nói, Driver PWA
  P2       GPS, dự báo doanh thu
  P3       Dự đoán bảo dưỡng, SaaS nhiều nhà xe

## 8. Những yêu cầu quan trọng về bảo mật và độ tin cậy

Vì hệ thống có thông tin cá nhân khách hàng, lịch trình di chuyển và dữ
liệu tài chính, cần chú ý:

Mật khẩu phải được hash bằng Argon2 hoặc bcrypt.

Phân quyền Admin, nhân viên, tài xế và khách hàng.

Khách chỉ xem được đơn của mình.

Tài xế chỉ xem chuyến được giao.

Không công khai số điện thoại và địa chỉ khách.

Sao lưu PostgreSQL định kỳ.

Ghi nhật ký thay đổi lịch xe, giá và thanh toán.

Không lưu API key trực tiếp trong mã nguồn.

Có cơ chế khôi phục khi mất kết nối.

Có sự đồng ý phù hợp khi thu thập vị trí GPS.

Đặc biệt, hệ thống cần có các quy tắc nghiệp vụ cứng:

Không được xếp một xe vào hai chuyến có thời gian chồng lấn.

Không được giao xe cho tài xế không đủ điều kiện.

Không được tự động xác nhận đơn khi chưa có sự phê duyệt.

Không được ghi nhận thanh toán thành công chỉ vì AI nói rằng khách đã
trả tiền.

Không được xóa dữ liệu tài chính đã phát sinh mà không có quy trình kiểm
soát.

## 9. Những tiêu chí nghiệm thu phiên bản đầu tiên

Tôi đề xuất các tiêu chí sau để biết sản phẩm đã thực sự dùng được hay
chưa.

  Tiêu chí              Kết quả mong muốn
  --------------------- -----------------------------------------------
  Quản lý phương tiện   Thêm và quản lý được 1--3 xe
  Đặt xe                Khách gửi yêu cầu thành công
  Phân xe               Phát hiện lịch trùng chính xác
  AI nhập lịch          Trích xuất đúng các trường thông tin bắt buộc
  Bản đồ                Hiển thị tuyến đường và khoảng cách
  Báo giá               Tính toán theo bảng giá cấu hình
  Tài chính             Theo dõi được thu, chi và công nợ
  Nhắc lịch             Gửi thông báo đúng lịch cấu hình
  Driver PWA            Tài xế xem và cập nhật chuyến
  Bảo mật               Phân quyền đúng vai trò

## 10. Định hướng ngân sách

Với dự án cá nhân, bạn có thể bắt đầu với chi phí tương đối thấp.

  Hạng mục          Chi phí dự kiến
  ----------------- ------------------------------------------------------
  Hosting/Cloud     100--300 nghìn/tháng
  Database          Có thể dùng gói miễn phí ban đầu
  AI API            100--500 nghìn/tháng để thử nghiệm
  Bản đồ            Phụ thuộc số lượt gọi API và chính sách nhà cung cấp
  Domain            Khoảng 200--500 nghìn/năm
  Email/thông báo   Có thể bắt đầu bằng gói miễn phí
  GPS thiết bị      Chưa cần đầu tư ở MVP

Đây là ngân sách lập kế hoạch tham khảo, không phải báo giá nhà cung
cấp. Chưa bao gồm công phát triển và thiết bị GPS chuyên dụng.

Tôi khuyên bạn đặt ngân sách thử nghiệm ban đầu khoảng 1--3 triệu đồng,
tận dụng các gói miễn phí và giới hạn mức sử dụng AI để tránh phát sinh
chi phí ngoài dự kiến.

## 11. Định hướng phát triển thành sản phẩm thương mại

Sau khi gia đình sử dụng ổn định, bạn có thể mở rộng thành nền tảng
SaaS.

Bello Buses Rental Management System \| Built with Blink

blink.new

Thay vì chỉ phục vụ một nhà xe, hệ thống có thể phục vụ nhiều nhà xe
khác nhau.

Ví dụ:

Nhà xe A có 3 xe.

Nhà xe B có 10 xe.

Nhà xe C có 25 xe.

Mỗi nhà xe có tài khoản quản trị, dữ liệu, nhân viên và lịch trình
riêng.

Khi phát triển hướng này, cần bổ sung organizations và organization_id
vào các bảng nghiệp vụ để cách ly dữ liệu giữa các nhà xe.

Có thể nghiên cứu mô hình kinh doanh:

Gói Basic: Quản lý xe và lịch trình.

Gói Pro: AI, bản đồ, báo cáo, CRM.

Gói Business: Nhiều xe, nhiều tài xế, nhiều chi nhánh.

------------------------------------------------------------------------

## Lưu ý về hình ảnh và sơ đồ trong DOCX

Tài liệu nguồn có hình minh họa giao diện, sơ đồ ERD, sơ đồ kiến trúc và
bản đồ. Các hình được giữ trong DOCX gốc nhưng không được nhúng lại vào
file Markdown này. Claude Code cần tham chiếu DOCX gốc nếu cần đọc chi
tiết hình ảnh; không suy diễn nội dung hình khi chưa kiểm tra.

## Kết thúc đặc tả
