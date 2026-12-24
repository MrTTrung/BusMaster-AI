# SM-K — Dữ liệu khởi tạo và nội dung ban đầu

Ngày: 2026-12-24, cập nhật 2026-12-25 (SM-K-Q1, SM-K-Q3 đã duyệt) · Nhánh: `feature/sm-k-seed-data` (chưa merge)

Người đọc: quản trị viên của doanh nghiệp vận tải và nhóm phát triển.

Mục tiêu: Đội xe, Shared Ride và BusMaster Journal đã có chức năng nhưng chưa có dữ liệu thật. SM-K không tạo dữ liệu giả. SM-K làm ba việc:

- xây công cụ và quy trình để doanh nghiệp nhập dữ liệu thật;
- chuẩn bị nội dung biên tập ban đầu ở dạng **bản nháp**;
- tách dữ liệu demo khỏi dữ liệu thật.

Việc nhập dữ liệu thật **đang chờ doanh nghiệp cung cấp** dữ liệu (mục 8).

---

## 1. Kết quả audit trước khi thay đổi

| Hạng mục | Hiện trạng trước SM-K | Kết luận |
|---|---|---|
| Git | `feature/frontend-integration` trùng với origin (0/0), không có thay đổi tracked. Các thư mục `.agent/`, `.agents/`, `docs/audit/` chưa commit đều được giữ nguyên. | Làm trên nhánh mới `feature/sm-k-seed-data`. |
| Backend: script seed | Không có. `app/cli` chỉ có `create_organization`, `create_user`, `db_roles`, `reset_password`. | Cần công cụ nhập liệu. |
| Backend: quy tắc nghiệp vụ | Điểm dừng tạo ra ở `PENDING_APPROVAL`, chỉ ADMIN duyệt. Tuyến chỉ nhận điểm dừng `APPROVED`. Chuyến tạo ra ở `SCHEDULED`, chỉ đặt được khi `OPEN`. Hồ sơ xe/tài xế bắt đầu ở `DRAFT`, chỉ bản đã duyệt được công khai. Bài viết phải được duyệt. | Công cụ nhập phải **đi qua các service này**, không ghi thẳng vào bảng. |
| Backend: audit | Tạo xe qua API không ghi audit. | Công cụ nhập tự ghi `vehicle.create` (`source=import`). |
| Database | `ai_smart_bus` trên máy người dùng cũ hơn code và chứa dữ liệu thật. | **Không chạm.** Mọi test chạy trên PostgreSQL container riêng, bằng runtime role. |
| Frontend: dữ liệu giả | Không có mock data. Số hotline/Zalo lấy từ cấu hình build (`VITE_SUPPORT_*`), không hardcode. Thẻ xe hiển thị icon, không dùng ảnh stock. Cỡ xe 29/35/45 trên trang chủ lấy từ `docs/BUSINESS_ANALYSIS.md`. | Không cần sửa. |
| Frontend: Empty / Loading / Error | Mọi trang có gọi API đều dùng `LoadState` (loading, lỗi kèm nút thử lại, empty state). Các form có trạng thái đang gửi. Các trang không có trạng thái này là trang tĩnh hoặc khung chứa tab. | Không cần sửa. |
| API | Không cần endpoint mới. | Chỉ bổ sung hai hành vi (mục 9). |

## 2. Nguyên tắc dữ liệu

1. **Không có dữ liệu giả hiển thị như thật.** Không ảnh xe giả, không hồ sơ tài xế giả, không chuyến "đang hoạt động" giả. File CSV mẫu chỉ có dòng tiêu đề.
2. **Không duyệt hay mở bán thay người.** Công cụ nhập không duyệt điểm dừng, hồ sơ hay bài viết, và không mở bán chuyến. Các bước đó do ADMIN làm trên màn hình quản trị.
3. **Idempotent.** Chạy lại cùng một file không tạo bản ghi trùng.
4. **Không ghi đè.** Bản ghi đã có (kể cả bản do người dùng tạo tay) được bỏ qua và không bị sửa. Muốn sửa thì sửa trên màn hình quản trị.
5. **Đi qua service.** Validation, kiểm tra chi nhánh, kiểm tra trùng lịch xe/tài xế, audit log và RLS đều áp dụng như khi thao tác trên giao diện.
6. **Có nguồn tham khảo.** Nội dung pháp luật, tin tức và kỹ thuật phải có nguồn. Bài pháp luật ghi rõ không phải văn bản pháp luật chính thức.

## 3. Tách dữ liệu demo, staging và production

| Môi trường | Database | Dữ liệu được phép | Cách tách |
|---|---|---|---|
| Development / test | Container PostgreSQL riêng (ví dụ `bus-rls-pg`) | Dữ liệu test tự dọn; tổ chức demo | Không dùng chung với production |
| Staging | Database staging riêng | Bản sao dữ liệu thật đã được doanh nghiệp đồng ý; tổ chức demo | `DEPLOYMENT_ENVIRONMENT=staging` (được phép cả khi `APP_ENV=production`); tổ chức demo có `is_demo = true` |
| Production | Database production | **Chỉ dữ liệu thật** | `DEPLOYMENT_ENVIRONMENT=production` (mặc định khi `APP_ENV=production`): tổ chức demo không được tạo và không hoạt động |

Tổ chức demo:

- Tạo bằng `python -m app.cli.create_organization --code demo-<tên> --name "<tên>" --demo`. Lệnh này là công cụ của owner, chạy bằng kết nối owner giống service `migrate`.
- Mã tổ chức phải bắt đầu bằng `demo-`. Tiền tố này chỉ dành cho tổ chức demo. Tên tổ chức được tự động thêm `[DEMO]` ở đầu.
- **Không đặt được vé:** đặt vé đi chung (khách hoặc nhân viên đặt hộ) và gửi yêu cầu thuê xe đều bị từ chối với `409`, mã `DEMO_NOT_BOOKABLE`.
- **Không hoạt động trên production (SM-K-Q3):** trên deployment `production`, tài khoản của tổ chức demo không đăng nhập được và mọi request đều nhận `403`. Trang công khai cũng trả `403` nếu tổ chức công khai là tổ chức demo. Các CLI seed/import từ chối tài khoản của tổ chức demo. `create_organization --demo` chỉ chạy được trên `local` và `staging`.
- **Nhận diện staging:** chỉ dựa vào cấu hình triển khai `DEPLOYMENT_ENVIRONMENT` (`local` | `staging` | `production`), không suy đoán từ `APP_ENV`. Nếu bỏ trống, `APP_ENV=production` được hiểu là production, các trường hợp khác là local. Backend từ chối khởi động khi cấu hình mâu thuẫn: `production` đi với `APP_ENV` khác `production`, hoặc `local` đi với `APP_ENV=production`. `scripts/check_prod_env.py` chỉ chấp nhận `production` hoặc `staging`, và cảnh báo khi đặt `staging`.
- **Biểu ngữ DEMO:** hiện trên mọi màn hình quản trị, tài xế và khách hàng của tổ chức demo, cùng trang công khai, trang đăng nhập và trang đăng ký khi tổ chức công khai là tổ chức demo.
- Dữ liệu demo tách khỏi công ty thật nhờ tenant isolation (RLS): người dùng của công ty thật không đọc được dữ liệu của tổ chức demo.
- Trang công khai chỉ phục vụ tổ chức `PUBLIC_ORGANIZATION_CODE` (mặc định `default`). Trên staging có thể đặt biến này thành một tổ chức demo; trên production thì bị chặn (xem trên).
- Runtime role không có quyền sửa cột `is_demo`; giao diện quản trị cũng không có trường cho cột này.
- Đưa dữ liệu vào tổ chức demo bằng chính công cụ nhập CSV (mục 7). Trong file, đặt tên có tiền tố `[DEMO]`.

## 4. BusMaster Journal

Blog được hiển thị với tên **BusMaster Journal** ("Journal" trên thanh menu công khai). Đường dẫn `/blog` và API `/api/v1/blog` giữ nguyên.

### 4.1 Danh mục

Gồm: Đánh giá xe · Tin tức xe · Kinh nghiệm du lịch · An toàn giao thông · Bảo dưỡng · Hành trình và tuyến đường.

Một danh mục đã tồn tại thì không bị tạo lại (so tên không phân biệt hoa/thường). Danh mục đang tắt được giữ nguyên trạng thái tắt.

### 4.2 Bài viết biên tập ban đầu

Có 6 bài nháp tiếng Việt, mỗi danh mục một bài. Nội dung nằm trong `backend/app/cli/journal_content.py`.

| Danh mục | Bài | Nguồn |
|---|---|---|
| Đánh giá xe | Tiêu chí BusMaster dùng khi đánh giá một mẫu xe khách | Tài liệu nhà sản xuất (**biên tập viên bổ sung**) |
| Tin tức xe | Hai luật mới về đường bộ có hiệu lực từ 01/01/2025 | Luật 36/2024/QH15, Luật 35/2024/QH15, Nghị định 168/2024/NĐ-CP, văn bản hợp nhất, vbpl.vn |
| Kinh nghiệm du lịch | Chuẩn bị cho chuyến đi đoàn bằng xe khách | Kinh nghiệm chung, không phải nội dung pháp luật hay kỹ thuật |
| An toàn giao thông | An toàn khi đi xe khách | Luật 36/2024/QH15, vbpl.vn |
| Bảo dưỡng | Bảo dưỡng định kỳ xe khách | Sổ tay bảo dưỡng của nhà sản xuất (**biên tập viên bổ sung**) |
| Hành trình và tuyến đường | Lên lịch trình cho chuyến đi dài | Luật 36/2024/QH15, vbpl.vn |

Cách nội dung được kiểm soát:

- Bài liên quan đến pháp luật có đoạn **"Lưu ý: … không phải văn bản pháp luật chính thức …"** và mục **"Nguồn tham khảo"**. Không bài nào nêu mức phạt cụ thể.
- Ngày 2026-12-24, các nguồn công khai xác nhận hai luật và nghị định trên có hiệu lực từ 01/01/2025, và **đều đã được sửa đổi, bổ sung**: Luật 36/2024/QH15 sửa bởi Luật 118/2025/QH15; Nghị định 168/2024/NĐ-CP đã có nghị định sửa đổi. Vì vậy các bài không trích số điều khoản. Biên tập viên phải đối chiếu văn bản hợp nhất mới nhất trước khi gửi duyệt.
- **Mỗi bài có ít nhất một ghi chú `[[BIÊN TẬP: …]]`.** Backend từ chối gửi duyệt hoặc phê duyệt một bài còn ghi chú này (`422`). Như vậy không bài seed nào lên trang công khai khi chưa có người biên tập.

### 4.3 Quy trình

```
python -m app.cli.seed_journal --as admin@<công ty> [--organization <mã>] --dry-run   # xem trước
python -m app.cli.seed_journal --as admin@<công ty> [--organization <mã>]             # tạo danh mục + bài nháp
```

1. ADMIN chạy lệnh trên máy chủ. Các bài nháp đứng tên tài khoản `--as`.
2. Vào **Quản trị → BusMaster Journal → Bài của tôi**. Với từng bài:
   - đọc lại nội dung;
   - bổ sung số liệu thật và nguồn;
   - đối chiếu văn bản pháp luật;
   - **xóa mọi ghi chú `[[BIÊN TẬP: …]]`**.
3. Gửi duyệt. ADMIN hoặc STAFF duyệt như bài thường. Chỉ bản đã duyệt được công khai.

Chạy lại lệnh không tạo trùng. Một bài được coi là đã có khi khóa seed của nó có trong audit log (kể cả khi bài đã được đổi tên), hoặc khi đã có bài cùng tiêu đề.

## 5. Đội xe

### 5.1 Xe và hồ sơ xe

- Xe được nhập bằng `import_data vehicles`, hoặc thêm trên màn hình **Xe**. Khóa nhận diện là biển số.
- Nếu file có `headline`, `description` hoặc `amenities`, hệ thống tạo **hồ sơ xe ở trạng thái DRAFT**. Hồ sơ không bao giờ được duyệt tự động.
- ADMIN gửi duyệt và duyệt hồ sơ trên màn hình **Hồ sơ công khai**. Trang `/fleet` chỉ hiển thị bản đã duyệt của xe đang hoạt động.
- **Ảnh xe: chưa hỗ trợ.** Lưu trữ file chưa được duyệt (Q-04). Hệ thống không nhận URL ảnh và không hiển thị ảnh stock. Doanh nghiệp vẫn chuẩn bị sẵn ảnh thật (mục 8) để đưa lên khi Q-04 được duyệt.

### 5.2 Tài xế và giấy tờ

- **Không nhập tài xế bằng file.** Tài xế vào hệ thống qua **đơn ứng tuyển** (`/driver-applications`). Đơn ở trạng thái `PENDING` cho đến khi ADMIN duyệt. Hoặc ADMIN tạo tài khoản bằng `create_user` và hồ sơ trên màn hình Tài xế.
- Giấy tờ xe (đăng ký, bảo hiểm, đăng kiểm, phù hiệu, giấy phép kinh doanh vận tải…) được ghi trên màn hình **Giấy tờ xe**, rồi ADMIN **xác minh** (`/verify`). Hệ thống chưa lưu file scan (Q-04): người xác minh đối chiếu bản giấy hoặc bản điện tử bên ngoài hệ thống.
- Hồ sơ công khai của tài xế cũng đi qua DRAFT, gửi duyệt rồi ADMIN duyệt. Chỉ bản đã duyệt được hiển thị.

## 6. Shared Ride

Thứ tự bắt buộc:

```
điểm dừng (PENDING_APPROVAL) → ADMIN duyệt → tuyến → giá → chuyến (SCHEDULED) → ADMIN/STAFF mở bán (OPEN)
```

- **Điểm dừng:** nhập ở trạng thái `PENDING_APPROVAL`. Chỉ ADMIN duyệt (tab **Điểm dừng**). Khi duyệt phải ghi **căn cứ phê duyệt** (SM-K-Q1): đơn vị/cơ quan, số văn bản hoặc căn cứ (bắt buộc), ngày văn bản (không ở tương lai) và ghi chú (tuỳ chọn). Hệ thống tự ghi người duyệt và thời điểm duyệt; căn cứ được lưu ở điểm dừng và trong audit log. Điểm dừng duyệt trước SM-K-Q1 hiển thị "Chưa ghi căn cứ phê duyệt". Tuyến và chuyến không nhận điểm dừng chưa duyệt. Lúc đặt vé, backend kiểm tra lại điểm dừng còn được duyệt hay không.
- **Tuyến:** mỗi dòng của file là một điểm dừng của tuyến. Phút từ lúc khởi hành bắt đầu từ 0 và tăng dần. Điểm đầu phải cho đón khách, điểm cuối phải cho trả khách.
- **Giá:** giá mỗi ghế cho từng cặp điểm đón → điểm trả. Import chỉ đặt giá cho tuyến **chưa có giá nào**. Đổi giá làm trên màn hình quản trị, có audit.
- **Chuyến:** tạo ở trạng thái `SCHEDULED`, chưa đặt được vé và không hiện trong tìm kiếm công khai. Backend kiểm tra trùng lịch xe và tài xế. Mở bán là thao tác thủ công.
- Giá, số ghế, trạng thái và khả năng đặt vé luôn do backend trả về. Frontend không tự tính.

## 7. Hướng dẫn import

### 7.1 Lệnh

```
cd backend
python -m app.cli.import_data --as admin@<công ty> [--organization <mã>] --dry-run <loại> <tệp>.csv
python -m app.cli.import_data --as admin@<công ty> [--organization <mã>] <loại> <tệp>.csv
```

- `<loại>`: `vehicles`, `stops`, `routes`, `fares`, `trips`. Nhập **theo đúng thứ tự này**.
- `--as`: tài khoản ADMIN đang hoạt động. Mọi thay đổi được ghi audit dưới tên tài khoản này.
- `--organization`: nếu có, hệ thống kiểm tra tài khoản thuộc đúng tổ chức. Tổ chức luôn được lấy từ tài khoản, không lấy từ file.
- Lệnh kết nối theo `backend/.env` của máy chủ. Trước khi chạy, kiểm tra `.env` trỏ đúng database của môi trường cần nhập.

### 7.2 Định dạng tệp

File mẫu nằm ở `docs/enterprise/import-templates/` (chỉ có dòng tiêu đề). Quy cách chung:

- Mã hóa UTF-8, có hoặc không có BOM: Excel "CSV UTF-8" dùng được.
- Phân cách bằng dấu phẩy. Ô trống nghĩa là không có giá trị.
- Cột không có trong mẫu làm cả file bị từ chối, ví dụ `photo_url`.

| Tệp | Cột bắt buộc | Cột tùy chọn | Ghi chú |
|---|---|---|---|
| `vehicles.csv` | `license_plate`, `vehicle_type`, `seat_capacity` | `brand`, `model`, `manufacture_year`, `fuel_consumption`, `registration_expiry`, `insurance_expiry` (YYYY-MM-DD), `current_odometer`, `headline` (≤ 120), `description` (≤ 4000), `amenities` (phân cách bằng `\|`, tối đa 20) | Biển số được viết hoa. Hồ sơ công khai không được chứa số điện thoại hay liên hệ. |
| `stops.csv` | `branch_code`, `code`, `name`, `address` | `lat`, `lng` (phải có cả hai) | Mã điểm dừng: chữ, số, `-`, `_`. |
| `routes.csv` | `route_code`, `route_name`, `branch_code`, `stop_code`, `minutes_from_start` | `allow_pickup`, `allow_dropoff` (`có`/`không`, `1`/`0`; mặc định có) | Mỗi dòng là một điểm dừng, theo thứ tự. |
| `fares.csv` | `route_code`, `from_stop_code`, `to_stop_code`, `amount_per_seat` | — | Số tiền VND, chấp nhận `120000` hoặc `"120,000"`. |
| `trips.csv` | `route_code`, `license_plate`, `driver_license_number`, `departure_time` | `seat_capacity` (≤ số ghế xe) | Giờ khởi hành phải có múi giờ, ví dụ `2027-01-15T07:30:00+07:00`. |

### 7.3 Kết quả và lỗi

- Hệ thống **kiểm tra cả file trước khi ghi**: cột, mã hóa, giá trị, dòng trùng trong file, mã tham chiếu chưa có, điểm dừng chưa duyệt. Có một dòng sai thì **không ghi gì**, và báo lỗi theo số dòng.
- Sau đó các dòng được ghi lần lượt. Nếu một service từ chối (ví dụ xe trùng lịch), lệnh dừng lại và báo lỗi. Sửa file rồi chạy lại: những dòng đã ghi sẽ được bỏ qua.
- Mã thoát của lệnh: `0` là thành công; `1` là có dòng lỗi; `2` là file hoặc tài khoản không hợp lệ.
- Khóa để bỏ qua bản ghi đã có:
  - xe: biển số;
  - điểm dừng và tuyến: mã;
  - giá: tuyến đã có giá;
  - chuyến: cùng tuyến, cùng xe và cùng giờ khởi hành (không tính chuyến đã hủy).

### 7.4 Cập nhật dữ liệu sau khi import

Import **chỉ thêm mới**. Mọi thay đổi sau đó làm trên màn hình quản trị, nơi có kiểm tra và audit:

- sửa xe;
- sửa hoặc tắt điểm dừng;
- sửa tuyến;
- đổi giá;
- đổi xe hoặc tài xế của chuyến;
- hủy chuyến.

## 8. Danh mục dữ liệu doanh nghiệp cần cung cấp

Trạng thái của mọi mục dưới đây: **chờ doanh nghiệp cung cấp**.

| # | Dữ liệu | Dùng cho | Người cung cấp / người duyệt | Ghi chú |
|---|---|---|---|---|
| D1 | Danh sách chi nhánh (mã, tên) | Điểm dừng, tuyến, nhân viên | Doanh nghiệp; ADMIN tạo trên màn hình | Phải có trước khi nhập điểm dừng |
| D2 | Danh sách xe: biển số, loại xe, số ghế, hãng, đời, mức tiêu hao, hạn đăng kiểm, hạn bảo hiểm, số km | `vehicles.csv` | Bộ phận đội xe | Theo giấy đăng ký xe |
| D3 | Mô tả công khai và tiện nghi từng xe | Hồ sơ xe (DRAFT) | Bộ phận kinh doanh; ADMIN duyệt | Không ghi số điện thoại |
| D4 | Ảnh thật của từng xe | Hồ sơ xe | Doanh nghiệp | **Bị chặn bởi Q-04** (lưu trữ file). Chuẩn bị trước, đưa lên sau |
| D5 | Giấy tờ xe: loại, số, ngày cấp, ngày hết hạn | Giấy tờ xe, xác minh | Bộ phận đội xe; ADMIN xác minh | Hệ thống chưa lưu file scan (Q-04) |
| D6 | Tài xế: họ tên, số GPLX, hạng, hạn GPLX, liên hệ | Đơn ứng tuyển hoặc tài khoản tài xế | Bộ phận nhân sự; ADMIN duyệt | Dữ liệu cá nhân: không gửi qua file import |
| D7 | Điểm dừng: mã, tên, địa chỉ, tọa độ | `stops.csv` | Doanh nghiệp; ADMIN (đơn vị có thẩm quyền) duyệt | Chỉ dùng điểm dừng được phép đón/trả khách |
| D8 | Tuyến: mã, tên, thứ tự điểm dừng, thời gian từ điểm đầu | `routes.csv` | Bộ phận điều hành | |
| D9 | Bảng giá theo cặp điểm đón → trả | `fares.csv` | Bộ phận kinh doanh | |
| D10 | Lịch chuyến: tuyến, xe, tài xế, giờ khởi hành, số ghế bán | `trips.csv` | Bộ phận điều hành | Chuyến tạo ra ở SCHEDULED; mở bán thủ công |
| D11 | Thời hạn khách tự hủy vé | Cài đặt Shared Ride | Ban điều hành | Mặc định khách không tự hủy được (SM-Q2) |
| D12 | Số liệu thật cho bài Journal: tiêu hao nhiên liệu, chu kỳ bảo dưỡng, kinh nghiệm tuyến | Bài nháp Journal | Bộ phận đội xe hoặc biên tập | Thay cho các ghi chú `[[BIÊN TẬP]]` |
| D13 | Hotline / Zalo hỗ trợ | `VITE_SUPPORT_PHONE`, `VITE_SUPPORT_ZALO_URL` | Doanh nghiệp | Không đặt thì trang web không hiển thị |

## 9. Thay đổi kỹ thuật

| Task | Commit | Nội dung |
|---|---|---|
| K1 | `098ab23` | `app/cli/seed_journal.py`, `app/cli/journal_content.py`; chặn `[[BIÊN TẬP:` khi gửi duyệt và phê duyệt; đổi nhãn giao diện thành "BusMaster Journal" |
| K2 | `92d9795` | `app/cli/import_data.py`; file mẫu `docs/enterprise/import-templates/*.csv` |
| K3 | `ff3b476` | Migration `c1d3e5f7a9b2` (`organizations.is_demo`); `create_organization --demo`; chặn đặt vé trong tổ chức demo (`409`) |
| K5 | `a1c56ef` | Tài liệu này; API contract §16.8 và §18 |
| Quyết định | `a15dddd` | SM-K-Q1, SM-K-Q3 vào Decision Matrix §14 và bản thiết kế sản phẩm |
| SM-K-Q1 | `17b04ef` | Migration `d3e5f7a9b1c4` (căn cứ phê duyệt điểm dừng); hộp thoại duyệt |
| SM-K-Q3 | `1181803` | `DEPLOYMENT_ENVIRONMENT`; chặn tổ chức demo trên production |
| Biểu ngữ | `c7cac13` | `organization_is_demo`, `GET /api/v1/site`, `DemoBanner` |
| Lỗi API | `3643622` | 409/422 thêm `code` + `message` tiếng Việt, giữ `detail` |
| Test ranh giới | `f6a6b54` | Production: giao dịch thật chạy, tổ chức demo bị chặn |

Kiểm thử, tất cả trên database container riêng bằng runtime role:

- Toàn bộ backend: 798 test được thu thập, chạy đạt, rc=0. SM-K thêm 17 test: Journal 7, import 7, demo 2, CLI tổ chức 1.
- Frontend: vitest 51/51; `tsc` sạch.
- Migration `c1d3e5f7a9b2`: upgrade, downgrade rồi upgrade lại đều chạy tốt.
- Mutation thật: 28 mutation khác nhau (Journal 10, import 11, demo 7), tất cả bị test bắt. Hai mutation ban đầu sống sót (khớp tiêu đề bài viết; bỏ qua điểm dừng đã có) đã được đóng bằng test bổ sung.
  - **Đính chính:** commit K1 (`098ab23`) ghi "11 real mutations" và commit K2 (`92d9795`) ghi "12". Hai con số này đếm cả lần chạy lại mutation từng sống sót. Số mutation khác nhau đúng là 10 và 11.
- Đợt 2 (2026-12-25): toàn bộ backend 814 test được thu thập, chạy đạt, rc=0; vitest 60/60; `tsc` sạch; `check_deploy_config` 55 PASS. Migration `d3e5f7a9b1c4`: upgrade, downgrade rồi upgrade lại đều chạy tốt. Mutation thật đợt 2: 24 mutation khác nhau (Q1 4, Q3 10, biểu ngữ 3, lỗi API 7), tất cả bị bắt; thêm 2 mutation tương đương được ghi riêng, không tính.
- **Không chạy migration hay CLI nào trên `ai_smart_bus`.** Áp dụng lên database thật cần người phê duyệt, và cần sao lưu trước.

## 10. Việc quản trị viên phải làm thủ công

1. Sao lưu database, rồi chạy migration `c1d3e5f7a9b2` và `d3e5f7a9b1c4` trên môi trường đích (cần phê duyệt). Đặt `DEPLOYMENT_ENVIRONMENT` đúng cho từng môi trường (`production` hoặc `staging`).
2. Tạo chi nhánh (D1) và tài khoản ADMIN/STAFF.
3. Chạy `seed_journal`, biên tập 6 bài nháp, xóa ghi chú `[[BIÊN TẬP]]`, rồi gửi duyệt.
4. Nhập xe; viết, gửi duyệt và duyệt hồ sơ xe.
5. Ghi và xác minh giấy tờ xe.
6. Duyệt đơn ứng tuyển tài xế; duyệt hồ sơ công khai của tài xế.
7. Nhập điểm dừng, rồi **duyệt từng điểm dừng, kèm căn cứ phê duyệt**. Điểm dừng đã duyệt từ trước: duyệt lại để ghi căn cứ (ngừng dùng, rồi duyệt lại khi không có chuyến chưa kết thúc).
8. Nhập tuyến, giá và chuyến; kiểm tra lại, rồi **mở bán** từng chuyến.
9. Cấu hình hotline/Zalo (D13) và thời hạn tự hủy vé (D11).
10. Sau khi Q-04 được duyệt: đưa ảnh xe thật (D4) và file giấy tờ lên hệ thống.

## 11. Câu hỏi và giới hạn còn mở

- **SM-K-Q1: ĐÃ DUYỆT (2026-12-25), ĐÃ LÀM.** Mỗi lần duyệt điểm dừng phải ghi căn cứ phê duyệt (mục 6).
- **SM-K-Q2:** Ảnh xe và file giấy tờ vẫn bị chặn bởi Q-04 (lưu trữ file).
- **SM-K-Q3: ĐÃ DUYỆT (2026-12-25), ĐÃ LÀM.** Staging được chứa tổ chức demo nhờ `DEPLOYMENT_ENVIRONMENT=staging`; production thì không (mục 3).
- Biểu ngữ DEMO: đã làm (mục 3).
- Lỗi `409`/`422`: đã chuẩn hoá. `detail` giữ nguyên bản gốc để debug; có thêm `code` (mã ổn định) và `message` (tiếng Việt); mỗi lỗi validation có thêm `msg_vi`. Thông báo chưa có trong bảng dịch nhận câu chung theo mã trạng thái. Các mã khác (401, 403, 404…) chưa được dịch, nằm ngoài phạm vi yêu cầu.
- Không có công cụ nhập tài xế hay giấy tờ bằng file. Đây là chủ ý: dữ liệu cá nhân phải đi qua quy trình xác minh.
