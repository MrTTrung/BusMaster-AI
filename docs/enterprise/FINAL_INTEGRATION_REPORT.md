# Báo cáo tích hợp cuối

Ngày 2026-12-25.

| Mục | Giá trị |
|---|---|
| Nhánh | `integration/full-product` |
| HEAD | `863317e`, chưa push |
| Kế hoạch | `FULL_PRODUCT_INTEGRATION_PLAN.md` |
| Nghiệm thu | `FULL_PRODUCT_ACCEPTANCE_REPORT.md` |
| Khoảng cách Production | `PRODUCTION_READINESS_GAP.md` |

**Kết luận:**
- Staging: ĐẠT CÓ ĐIỀU KIỆN. Phần phụ thuộc quyết định nghiệp vụ còn mở bị khoá đúng chỗ.
- Production: CHƯA SẴN SÀNG.

## 1. Nhánh và đồ thị commit

Lịch sử nối thẳng, không cần merge:

`develop 991f92e` → +130 → `feature/frontend-integration db92670` → +11 → `feature/sm-k-seed-data ca6ba8e` → +6 → `integration/staging-validation ed05dfc` → +2 → `feature/staging-demo-data 31626c9` → +4 → `integration/full-product 863317e`

Tổng cộng 152 commit trên `develop`.

| Nhánh | Remote |
|---|---|
| `develop` | Chưa có trên remote |
| `origin/main` (`5cb9f43`) | Một commit README, không chung tổ tiên với lịch sử dự án |
| Các nhánh khác | Đều nằm trọn trong chuỗi |

Chi tiết: `FULL_PRODUCT_INTEGRATION_PLAN.md` §1–2.

## 2. Module đã tích hợp

1. Enterprise Core: tổ chức, chi nhánh, RBAC, tenancy, RLS.
2. Fleet: xe, tài xế, giấy tờ có cảnh báo hạn và xác minh, bảo dưỡng, sự cố, nhật ký.
3. Transportation: đơn Charter, chuyến, lịch, chống trùng, thanh toán và hoàn tiền ghi nhận thủ công.
4. Smart Mobility: Shared Ride (điểm duyệt kèm căn cứ, tuyến, giá chặng, ghế, lên/xuống xe, vị trí thật), song song với Charter.
5. Showcase, hồ sơ công khai, đánh giá sau chuyến.
6. BusMaster Journal.
7. ERP-1: chi phí xe, chi phí chuyến.
8. AI: phần quy tắc chạy không cần LLM; thao tác ghi cần xác nhận.
9. SM-K: seed Journal, import CSV, tổ chức demo bị chặn giao dịch, biểu ngữ DEMO.
10. Staging và triển khai.

## 3. Module còn thiếu hoặc bị khoá

| Phần | Lý do |
|---|---|
| Công thức giá | D-06 |
| Huỷ/hoàn tiền theo chính sách, đặt cọc | D-11 |
| Thanh toán Shared Ride, cổng thanh toán | SM-Q3, P-05 |
| Doanh thu, lợi nhuận chuyến | ERP-Q5 |
| Ảnh, file | Q-04 |
| Thông báo SMS/email/push, thiết bị GPS | Q-05 |
| Mã đặt chỗ | SM-Q7 |
| Charter theo chi nhánh | SM-Q12 |
| Backlog ERP 3–13 (HRM, kế toán, CRM nâng cao, kho...) | Chưa bắt đầu: `ENTERPRISE_REMAINING_BACKLOG.md` |

## 4. Lỗi đã sửa trong đợt này

| Commit | Sửa |
|---|---|
| `a25cc36` | Lỗi 401/403/404/429 tiếng Việt, có `code` ổn định, `detail` giữ nguyên (T3) |
| `4aac5b8` | Dashboard đếm Shared Ride riêng: trước đó chuyến đi chung đang chạy hiện 0 |
| `2495434` | Test AI chập chờn theo thời gian; kiểm DEMO thêm dashboard Shared Ride và trang 404 |
| `863317e` | Xoá hai trường chỉ dữ liệu mock cũ dùng |

Lỗi của các đợt trước: `STAGING_VALIDATION_REPORT.md` §5.

## 5. Backend

**817 passed, 0 failed.**
- Chạy bằng role runtime `bus_app_test` (không superuser, không BYPASSRLS) trên container PostgreSQL 18 cô lập.
- Lần chạy đầu phát hiện test chập chờn (mục 4). Chạy lại sau khi sửa: toàn bộ đạt.

## 6. Frontend

- vitest **65 passed** (17 tệp).
- `tsc` sạch.
- `vite build` đạt.
- Không còn dữ liệu mock trong luồng đã có API.

## 7. E2E

Staging, image build từ nhánh này:

| Bộ | Kết quả |
|---|---|
| Smoke | 36/36 |
| E2E API | 61/61 |
| E2E trình duyệt | 52/52 |
| DEMO theo vai trò | 46/46 |

E2E trình duyệt và DEMO chạy ở desktop 1440 px và mobile 390 px.

Ảnh chụp nằm ở `tests/e2e/out/shots/staging/` và `tests/e2e/out/shots/demo/` (git-ignored).

## 8. Bảo mật và RLS

- **RLS:** chạy bằng role runtime thật.
- **Cách ly công ty:** công ty B đọc/sửa dữ liệu công ty A → 404 (7/7).
- **Phân quyền:** STAFF chỉ chi nhánh mình; DRIVER, CUSTOMER chỉ dữ liệu của mình.
- **Quyền runtime:** không tắt được FORCE RLS, không `TRUNCATE`, không đọc `alembic_version`.
- **Proxy và log:** header bảo mật, CSP, CORS, 413, log không chứa token/secret (smoke).
- **Chặn demo:** đặt vé demo → 409 `DEMO_NOT_BOOKABLE`; production từ chối tổ chức demo.
- **Không lộ tồn tại:** thông báo 404 không cho biết bản ghi có ở công ty hay chi nhánh khác.

## 9. Database và migration

- 1 head `d3e5f7a9b1c4` (21 revision).
- Database trống → head: đạt.
- head → base → head: đạt.
- Từng bước 21/21: đạt.
- `schema_audit`: 0 lỗi, 24 cảnh báo index. Thứ tự ưu tiên: `PRODUCTION_READINESS_GAP.md` §2.1.
- `ai_smart_bus` thật **không** bị đụng tới.
- Sao lưu → khôi phục vào database tạm trên staging: 35 bảng, số dòng và revision khớp.

## 10. Staging

| Mục | Trạng thái |
|---|---|
| Container | 4 container `healthy` |
| Image | Build từ nhánh tích hợp; image trước giữ ở tag `staging-prev` để quay lại |
| Trang công khai | `PUBLIC_ORGANIZATION_CODE=demo-busmaster` |
| Dữ liệu DEMO | Giữ nguyên (lệnh `report` trước và sau khớp) |
| Biểu ngữ DEMO, chặn giao dịch | Còn nguyên |

## 11. Quyết định nghiệp vụ chờ duyệt

Bảng đầy đủ (module ảnh hưởng, phần vẫn chạy, phần bị khoá, dữ liệu cần cung cấp): `FULL_PRODUCT_ACCEPTANCE_REPORT.md` §4.

- Q-04
- D-06 / SM-Q1 / P-02
- D-11 / SM-Q2 / P-06 / P-07
- SM-Q3 / P-05
- ERP-Q5
- Q-05
- SM-Q7 / D-05
- SM-Q12
- P-03
- SM-Q9/10/11 (xác nhận giả định)
- T21-O2/O3/O4

## 12. Khoảng cách tới Production

| Mục | Khoảng cách |
|---|---|
| G1 | Máy chủ, tên miền, chứng chỉ |
| G2 | Migrate `ai_smart_bus` theo quy trình bản sao |
| G3 | Push, merge |
| G4 | Sao lưu ngoài máy |
| G5 | Giám sát |
| G6 | Rollback trên máy chủ |
| G7 | Dữ liệu thật |

Đánh giá đủ 15 mục: `PRODUCTION_READINESS_GAP.md` §6.

## 13. PR cần review

| PR đề xuất | Từ → vào | Nội dung |
|---|---|---|
| 1 | `integration/full-product` → `develop` | 152 commit (cả chuỗi). `develop` chưa có trên remote nên cách gọn nhất là push `develop` fast-forward tới `863317e`. Nếu cần review trên GitHub, tạo `develop` từ `991f92e` trước rồi mở PR |
| 2 | Nhánh nối `main` → `main` | Phương án A (`FULL_PRODUCT_INTEGRATION_PLAN.md` §4): merge `origin/main` với `--allow-unrelated-histories` |

Review tập trung vào 10 commit mới nhất (`ed05dfc..863317e`). Các nhóm trước đã có báo cáo nghiệm thu riêng.

## 14. Commit đề xuất đưa vào `develop`

Toàn bộ `991f92e..863317e`, theo nhóm:

1. Nền và TASK 20–28: `cd70226..224d4e2`.
2. Enterprise và RLS: `986fcff..2ecb260`.
3. Smart Mobility: `29d5ed6..af861b3`.
4. ERP: `5bf168e`, `ff142df`, rồi `db92670`.
5. SM-K: `098ab23..ca6ba8e`.
6. Staging: `e8a4c2f..ed05dfc`.
7. Demo: `66851c6`, `31626c9`.
8. Tích hợp: `a25cc36`, `4aac5b8`, `2495434`, `863317e`, cùng commit tài liệu của báo cáo này.

## 15. Việc cần chủ dự án phê duyệt

1. Push `integration/full-product`.
2. Đưa vào `develop` (fast-forward) và push `develop`.
3. Đổi nhánh mặc định GitHub sang `develop`.
4. Chọn phương án cho `main` (khuyến nghị A).
5. Chạy G2: sao lưu → khôi phục bản sao → migrate bản sao → kiểm → migrate `ai_smart_bus` thật.
6. Hạ tầng: máy chủ, tên miền, sao lưu ngoài máy, giám sát, CI/CD (phát sinh chi phí).
7. Các quyết định nghiệp vụ ở mục 11.
8. Có gọi LLM trả phí cho tính năng AI hay không.
9. Migration index theo §2.1 của `PRODUCTION_READINESS_GAP.md`, chạy cùng G2.
