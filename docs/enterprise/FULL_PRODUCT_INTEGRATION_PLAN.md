# Kế hoạch tích hợp toàn bộ sản phẩm

Ngày 2026-12-25. Nhánh tích hợp: `integration/full-product`, tạo từ `31626c9` (`feature/staging-demo-data`). Kết quả: `FINAL_INTEGRATION_REPORT.md`, `FULL_PRODUCT_ACCEPTANCE_REPORT.md`.

## 1. Hiện trạng Git (sau `git fetch --prune`)

| Nhánh | Commit | Trên remote | Ghi chú |
|---|---|---|---|
| `develop` | `991f92e` | **Không** (`origin/develop` không tồn tại) | Mốc gốc của mọi nhánh dưới |
| `feature/frontend-integration` | `db92670` | `origin` = `db92670` | Nhánh mặc định của GitHub (remote HEAD) |
| `feature/sm-k-seed-data` | `ca6ba8e` | `origin` = `ca6ba8e` | |
| `integration/staging-validation` | `ed05dfc` | `origin` = `ed05dfc` | |
| `feature/staging-demo-data` | `31626c9` | `origin` = `31626c9` | |
| `origin/main` | `5cb9f43` | Có | Một commit "Initial commit" chỉ có `README.md`, **không có tổ tiên chung** với `develop` |
| `analysis`, `feature/backend-foundation`, `feature/frontend-dashboard` | — | — | Đã nằm trọn trong chuỗi dưới (0 commit ngoài chuỗi) |

Không nhánh nào (local hay remote) có commit nằm ngoài chuỗi, trừ `origin/main`. `stash@{0}` (bản sao lưu tài liệu phân tích cũ) giữ nguyên, không đụng tới.

## 2. Đồ thị commit và phụ thuộc

Lịch sử là **một đường thẳng**, mỗi nhánh chứa trọn nhánh trước:

```
develop 991f92e
  └─ +130  feature/frontend-integration db92670
  │        Nền ứng dụng → TASK 20–28 (đặt xe AI, tài khoản, giao diện, AI copilot, giọng nói,
  │        tài liệu, E2E, Docker) → Enterprise (tenancy 2b75912, chi nhánh 5711be6, RLS e22c79d,
  │        SM-A2 2ecb260) → Smart Mobility SM-B..SM-J (29d5ed6..af861b3) → ERP-1 5bf168e, ERP-2 (chặn)
  └─ +11   feature/sm-k-seed-data ca6ba8e        SM-K1..K3, SM-K-Q1/Q3, biểu ngữ DEMO, lỗi 409/422
  └─ +6    integration/staging-validation ed05dfc  migration downgrade, schema_audit, staging, E2E staging
  └─ +2    feature/staging-demo-data 31626c9      PUBLIC_ORGANIZATION_CODE staging, seed DEMO
  └─ +4    integration/full-product               lỗi 401/403/404/429 tiếng Việt, dashboard Shared Ride, dọn mock
```

Thứ tự phụ thuộc module (mỗi tầng chỉ dùng tầng trên nó):

1. Enterprise Core: tổ chức, chi nhánh, RBAC, tenancy, RLS.
2. Fleet: xe, tài xế, giấy tờ, bảo dưỡng, sự cố.
3. Transportation (Charter): đơn, chuyến, lịch, chống trùng xe/tài xế, giá chốt từng đơn, thanh toán ghi nhận, hoàn tiền.
4. Smart Mobility (Shared Ride): điểm dừng (duyệt kèm căn cứ), tuyến, giá chặng, chuyến, vé, lên/xuống xe, vị trí thật.
5. Showcase, hồ sơ công khai, đánh giá; BusMaster Journal.
6. ERP-1: chi phí xe, chi phí chuyến.
7. AI: trợ lý đặt xe, copilot vận hành, tài liệu, giọng nói (nhà cung cấp LLM tắt khi chưa duyệt).
8. SM-K: seed Journal, import CSV, tổ chức demo; staging, triển khai.

## 3. Cách tích hợp

- **Không cần merge.** Mọi nhánh đã nối thẳng nên nhánh tích hợp chỉ cần tạo từ đầu chuỗi (`31626c9`). Không có code trùng hay xung đột giữa các nhánh. Kiểm bằng `git merge-base --is-ancestor` cho từng cặp nhánh và `git rev-list --count` ngoài chuỗi.
- **Kiểm theo nhóm.** Mỗi nhóm đã được kiểm ở chính commit của nó (báo cáo TASK 27/28, SM-I, ERP-1, SM-K, `STAGING_VALIDATION_REPORT.md`). Ở nhánh này, toàn bộ bộ kiểm thử chạy lại trên commit cuối, kèm kiểm tra theo vai trò và theo module trên staging (mục 5).
- **Sửa trong scope.** Chỉ sửa lỗi kỹ thuật và chỗ tích hợp còn hở, không đổi quy tắc nghiệp vụ:
  - lỗi 401/403/404/429 còn tiếng Anh (T3);
  - dashboard quản trị không đếm Shared Ride;
  - một test AI chập chờn theo thời gian;
  - hai trường dữ liệu mock cũ không còn dùng.

## 4. Đưa vào `develop` và `main`

| Bước | Việc | Cần duyệt |
|---|---|---|
| 1 | Push `integration/full-product` để review | Có |
| 2 | `develop` fast-forward tới đầu nhánh tích hợp (không tạo merge commit; lịch sử nối thẳng), rồi push `develop` (nhánh mới trên remote) | Có |
| 3 | Đổi nhánh mặc định GitHub từ `feature/frontend-integration` sang `develop` | Có (thiết lập repo) |
| 4 | `main`: xem phương án dưới | Có |

`origin/main` chỉ có một commit README tự tạo của GitHub, không liên quan tới lịch sử dự án. Có ba phương án; không phương án nào cần force push:

| Phương án | Cách làm | Ưu | Nhược |
|---|---|---|---|
| **A (khuyến nghị)** | Trên một nhánh mới từ `develop`: `git merge origin/main --allow-unrelated-histories`. Giữ README của dự án nếu xung đột. Mở PR vào `main`. Sau khi merge, `main` chứa toàn bộ lịch sử dự án cộng commit README | Không mất lịch sử nào, không force push, từ đó `develop → main` là PR bình thường | Có một merge commit nối hai lịch sử |
| B | Giữ `main` như hiện tại. Dùng `develop` làm nhánh chính, tạo nhánh phát hành `release/*` từ `develop` | Không đụng `main` | `main` vô nghĩa, dễ nhầm |
| C | Thay `main` bằng lịch sử dự án (xoá rồi tạo lại nhánh, hoặc force push) | `main` sạch | Viết lại lịch sử remote: **trái quy tắc**, chỉ chủ repo tự làm nếu muốn |

## 5. Tiêu chí nghiệm thu trước khi vào `develop`

Tất cả phải đạt. Kết quả ghi ở `FULL_PRODUCT_ACCEPTANCE_REPORT.md`.

1. Backend pytest bằng role runtime (không superuser, không BYPASSRLS).
2. Frontend: `tsc`, vitest, `vite build`.
3. `check_deploy_config.py`, `check_prod_env.py`.
4. Migration:
   - một head;
   - database trống → head;
   - head → base → head;
   - từng bước cả 21 revision;
   - `schema_audit` 0 lỗi.
5. Staging, chạy bằng image build từ nhánh này:
   - smoke;
   - E2E API;
   - E2E trình duyệt;
   - kiểm DEMO theo vai trò (desktop và mobile).
6. Sao lưu → khôi phục vào database tạm → số bảng, số dòng và revision khớp.
7. Dữ liệu DEMO và `PUBLIC_ORGANIZATION_CODE=demo-busmaster` giữ nguyên trên staging, cơ chế chặn giao dịch demo còn nguyên.
8. Không secret trong commit.
