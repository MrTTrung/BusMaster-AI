# TASK 16 – Báo cáo Design System & UI Foundation

- Ngày: 15/12/2026 (hạn 17/12/2026)
- Nhánh: `feature/frontend-integration`, **chưa commit, chưa push**
- Phạm vi: chỉ `frontend/`, `DESIGN.md` và `docs/`. Không sửa backend, không đổi API contract, không đổi nghiệp vụ Booking/Trip/Schedule.

## 1. Tóm tắt

| Hạng mục | Kết quả |
|---|---|
| Design system | `DESIGN.md` viết lại theo `docs/DESIGN_SYSTEM.md` (bản Linear cũ đã sao lưu). Lint: 0 lỗi |
| Accessibility | Có skip link, focus ring, tên truy cập cho nút icon, label ↔ input, `prefers-reduced-motion`. Dialog trả focus đúng chỗ. Sửa tương phản chữ nhỏ |
| Header / chức năng giả | Gỡ ô tìm kiếm ⌘K giả và chuông thông báo giả. Gỡ `alert()` giả lập phê duyệt AI. Gỡ tên/role dự phòng giả |
| UI foundation | Có Table, Skeleton (bảng + lưới thẻ), Tooltip, EmptyState, ErrorState, Toast. Áp dụng cho 5 trang quản trị chính |
| Package | **Không thêm, không gỡ package nào** |
| TypeScript / build | `tsc --noEmit` sạch; `npm run build` thành công |
| Kiểm tra trình duyệt | 13 ảnh before + 13 ảnh after + 3 ảnh bàn phím; 17/17 kiểm tra bàn phím/a11y tự động đạt |

## 2. Design system (mục B)

- `docs/DESIGN_SYSTEM.md` **không bị sửa**. Đây vẫn là nguồn chính thức.
- `DESIGN.md` cũ là bản chép nguyên văn design system của Linear (xem TASK 15). Đã sao lưu sang `docs/design-references/DESIGN.linear-reference.backup.md` (548 dòng, so `cmp` giống hệt).
- `DESIGN.md` mới theo định dạng design.md (YAML front matter + prose), lấy token từ `docs/DESIGN_SYSTEM.md`:
  - màu light/dark;
  - nhóm ngữ nghĩa success / warning / danger / info / ai / inactive;
  - typography Inter + JetBrains Mono;
  - radius, spacing, motion;
  - component button, input, card, badge, dialog.
- Đầu file ghi rõ: nếu có mâu thuẫn thì `docs/DESIGN_SYSTEM.md` thắng.
- Không phát minh hệ thống mới. Các lớp màu Tailwind emerald/amber/rose/violet đang dùng trong code khớp với bảng màu ngữ nghĩa chính thức, nên chỉ chỉnh sắc độ khi thiếu tương phản.
- Lint (`npx -p @google/design.md designmd lint DESIGN.md`) cho **0 lỗi, 40 cảnh báo, 1 info**. Cả 40 cảnh báo là `orphaned-tokens`: token có khai báo nhưng chưa được component nào trong file tham chiếu. Giữ các token này vì chúng là token chính thức.

## 3. Accessibility (mục C)

### 3.1 Bố cục chung

- **AdminLayout:**
  - skip link "Bỏ qua tới nội dung chính" tới `<main id="main-content" tabIndex={-1}>`;
  - logo là `<Link>` có tên;
  - sidebar là `<aside aria-label>` chứa `<nav>`;
  - nút menu mobile có `aria-expanded` / `aria-controls`; Escape đóng drawer; drawer đóng thì `invisible` nên không nhận focus;
  - khi thu gọn, link điều hướng có `aria-label` và tooltip;
  - link mở tab mới có thông báo sr-only;
  - nút chế độ tối có `aria-pressed`.
- **DriverLayout:** nút gọi điện và đăng xuất có tên, có `type="button"` và focus ring.
- **PublicLayout:** logo đổi từ `div onClick` sang `<Link>`, truy cập được bằng bàn phím.

### 3.2 Form

- Codemod nối `label htmlFor` ↔ `id` cho 51 nhãn:
  - Bookings 14, Vehicles 10, BookingRequest 10, Drivers 7, Customers 5;
  - Login 2, BookingLookup 2, Trips 1.
- Ô tìm kiếm và bộ lọc trên các trang danh sách có `aria-label`; ô tìm kiếm dùng `type="search"`.
- Finance (11 ô), Operations (10 ô) và Schedule (1 ô) chỉ có placeholder. Đã thêm `aria-label` theo đúng nội dung placeholder. Nhãn hiển thị vẫn còn thiếu (xem mục 9).

### 3.3 Nút icon

Nút chỉ có icon có `aria-label` gồm cả đối tượng, ví dụ "Chỉnh sửa Tài xế A", "Ngừng hoạt động xe 20B-…". Icon trang trí có `aria-hidden`. Không thêm `aria-label` cho nút đã có chữ.

### 3.4 Dialog

- Nút đóng đổi nhãn "Close" thành "Đóng" và dùng `focus-visible`.
- **Lỗi đã sửa:** các trang mở dialog bằng state có điều khiển, không dùng `DialogTrigger`, nên khi đóng thì focus rơi về `<body>`. `DialogContent` giờ ghi nhớ phần tử đang focus lúc mở và trả focus về đó khi đóng. Sửa một lần ở component, áp dụng cho mọi dialog.

### 3.5 Bảng, trạng thái động, bộ lọc

- **Bảng:**
  - `TableHead` mặc định có `scope="col"`;
  - mỗi bảng có `caption` sr-only;
  - bảng nằm trong vùng cuộn ngang trên mobile.
- **Trạng thái động:**
  - skeleton dùng `role="status"` kèm nhãn sr-only;
  - ErrorState dùng `role="alert"`;
  - toast lỗi vào vùng `aria-live="assertive"`, toast khác vào `polite`.
  - Đã kiểm chứng toast không bị `aria-hidden` khi có modal đang mở.
- **Tab lọc** ở Bookings và Trips dùng `role="group"` + `aria-pressed` và có focus ring. Đây là nút lọc, không phải tablist ARIA.

### 3.6 Reduced motion

- `index.css` thêm `@media (prefers-reduced-motion: reduce)`:
  - animation và transition rút về 0.01ms;
  - `scroll-behavior: auto`;
  - riêng `.animate-spin` vẫn quay để còn tín hiệu đang xử lý.
- Thay `transition-all` bằng thuộc tính cụ thể ở stat-card, conflict-alert-banner, tabs và card chuyến đi.

### 3.7 Tương phản (WCAG AA, đo bằng công thức WCAG 2.x)

| Cặp màu | Tỉ lệ | Xử lý |
|---|---|---|
| emerald-600 / nền trắng (chữ nhỏ) | 3.77 | → emerald-700 (5.48) |
| amber-600 / nền trắng (chữ nhỏ) | 3.19 | → amber-700 (5.02) |
| chữ trắng / rose-500 (badge destructive) | 3.67 | → rose-600 (4.70) |
| chữ trắng / emerald-600 (nút "Hoàn thành") | 3.77 | → emerald-700 (5.48) |
| icon amber-500 / emerald-500 (icon hạn xe) | < 3 | → -600 (≥ 3:1 cho thành phần phi văn bản) |
| muted-foreground / background | 4.76 | Đạt |
| muted-foreground / muted | 4.34 | Chưa đạt với chữ nhỏ; là token chính thức, chỉ báo cáo |
| chữ trắng / `--destructive` (346 84% 61%) | 3.60 | Token chính thức, chỉ báo cáo |
| Dark mode: chữ trắng / primary `#3B82F6` | 3.64 | Token chính thức, chỉ báo cáo |

## 4. Header và chức năng giả (mục D)

| Thành phần | Trước | Sau |
|---|---|---|
| Ô tìm kiếm ⌘K | Ô nhập không có chức năng, phím tắt không tồn tại | **Gỡ bỏ.** Chưa có API tìm kiếm tổng hợp; không dựng hệ thống tìm kiếm lớn |
| Chuông thông báo | Nút disabled, không có nguồn dữ liệu | **Gỡ bỏ.** Backend chưa có API thông báo |
| Tên/role người dùng | Dự phòng giả "Quản Trị Viên" / "ADMIN" / "AD" | Chỉ hiện `fullName`/`email` và `role` thật từ `/auth/me` |
| Chế độ tối, đăng xuất | Nút icon không tên | Có tên, tooltip, `aria-pressed` |
| Thu gọn sidebar | Nút không tên | Có `aria-label`, `aria-expanded`, tooltip |
| `AIAssistantPage` (không gắn route) | `alert()` giả lập "Đã phê duyệt thành công", dữ liệu nháp viết cứng | Hiển thị trạng thái "chưa có API" (dùng lại `DeferredPage`). File giữ nguyên, có ghi chú lý do |
| KPI khi API lỗi | Hiện "0 người", "0 xe" như thể không có dữ liệu | Hiện "—" |
| Danh sách khi API lỗi | Hiện "Không tìm thấy…" (rỗng giả) | Hiện ErrorState kèm nút "Thử lại" |

Route `/admin/ai-assistant`, `reports`, `routes`, `users` vẫn render `DeferredPage` như trước. Không trang nào còn giả lập thao tác nghiệp vụ thành công.

## 5. Component UI foundation (mục E)

| Component | File | Trạng thái | Ghi chú |
|---|---|---|---|
| Table | `components/ui/table.tsx` | Tạo mới | Theo mẫu shadcn; `TableHead` mặc định `scope="col"` |
| Skeleton, TableSkeleton, CardGridSkeleton | `components/ui/skeleton.tsx` | Tạo mới | Một thông báo sr-only, khối placeholder `aria-hidden` |
| Tooltip, SimpleTooltip | `components/ui/tooltip.tsx` | Tạo mới | Dùng `@radix-ui/react-tooltip` **đã có sẵn** trong `package.json` |
| EmptyState | `components/ui/empty-state.tsx` | Tạo mới | Chỉ dùng khi tải thành công nhưng không có dòng nào |
| ErrorState | `components/ui/error-state.tsx` | Tạo mới | `role="alert"`, nút Thử lại |
| Toast (`ToastProvider`, `useToast`) | `components/ui/toast.tsx` | Tạo mới | Không phụ thuộc thư viện; tối đa 3 toast, tự đóng sau 5 giây, nút đóng có tên |
| Dialog, Badge, Tabs, Button, Input, Select | `components/ui/*` | Dùng lại / chỉnh nhẹ | Không tạo component trùng |

Áp dụng:

| Trang | Thay đổi |
|---|---|
| Drivers, Customers | Bảng thô → `Table`; spinner → `TableSkeleton` |
| Vehicles, Bookings, Trips | Giữ bố cục lưới thẻ; spinner → `CardGridSkeleton` |

Cả 5 trang đều có thêm:
- `ErrorState` khi API lỗi;
- `EmptyState` khi danh sách rỗng;
- KPI hiện "—" khi lỗi;
- banner thông báo tự viết (`setTimeout` 4 giây) thay bằng toast dùng chung.

Logic gọi API và thông điệp lỗi giữ nguyên.

`DeferredPage` giữ nguyên vì đã trình bày đúng là "chưa có API". Không dùng EmptyState ở đây vì EmptyState chỉ dành cho kết quả rỗng.

## 6. Package

**Không có thay đổi.** `package.json` và `package-lock.json` không bị sửa. Tooltip dùng gói Radix đã có; Toast tự viết, không thêm thư viện.

## 7. TypeScript và build

- `npx tsc --noEmit`: **sạch**, 0 lỗi.
- `npm run build` (Vite 5.4.21): **thành công**, 1699 module.
  - Bundle JS 504.09 kB (gzip 147.65 kB); CSS 47.21 kB.
  - Có cảnh báo chunk > 500 kB. Đây chỉ là cảnh báo; có thể tách code bằng lazy route ở task sau.
- `dist/` nằm trong `.gitignore`.

## 8. Kiểm tra trên trình duyệt và ảnh chụp (mục G)

### Cách chụp và giới hạn

- Dùng Chrome headless qua CDP, viewport 1440×900 và 390×844 (mobile).
- **Backend local không chạy được:** PostgreSQL từ chối mật khẩu trong `.env` local. Đây là lỗi môi trường, không sửa.
- Vì vậy các request `/api/v1/*` được giả lập **ở tầng trình duyệt** bằng dữ liệu gắn nhãn "(TEST)" / "Thử Nghiệm". Không có fixture nào trong mã ứng dụng.
- Endpoint health không thuộc `/api/v1`, nên thẻ "Backend Health" hiện "API:" rỗng ở cả before lẫn after. Đây là giới hạn của harness, không phải lỗi mới.
- Ảnh before/after chưa kiểm chứng với dữ liệu backend thật.

### Ảnh trong `docs/audit/task16-screenshots/`

Mỗi ảnh có ở `before/` và `after/`, cùng tên file.

| Ảnh | Nội dung | Thay đổi thấy được ở after |
|---|---|---|
| `01-dashboard-desktop` | Dashboard, header, sidebar desktop | Không còn ô ⌘K và chuông giả |
| `02-dashboard-mobile` | Dashboard trên mobile | — |
| `03-sidebar-mobile-open` | Drawer sidebar mobile đang mở | — |
| `04-vehicles` | Danh sách xe | — |
| `05-bookings` | Danh sách đơn đặt | — |
| `06-trips` | Danh sách chuyến đi | — |
| `07-schedule` | Lịch điều hành | — |
| `08-drivers-table` | Bảng tài xế | Dùng component `Table` |
| `09-customers-table` | Bảng khách hàng | Dùng component `Table` |
| `10-vehicles-empty` | Xe, API trả danh sách rỗng | EmptyState |
| `11-drivers-error` | Tài xế, API trả 503 | Before: "0 người" + "Không tìm thấy". After: "—" + ErrorState có nút Thử lại |
| `12-dashboard-error` | Dashboard, API lỗi | — |
| `13-ai-assistant` | Route Trợ lý AI | Vẫn là `DeferredPage` như trước |

Thư mục `keyboard/`:
- `k1-skip-link-focus`: skip link hiện khi Tab.
- `k2-tab-focus-sidebar`: focus ring trên sidebar.
- `k3-error-toast`: lưu thất bại hiện toast lỗi, dialog giữ nguyên để người dùng sửa.
- `a11y-results.json`: kết quả kiểm tra tự động.

### Kiểm tra tự động (17/17 đạt)

1. Lần Tab đầu tiên vào skip link; Enter chuyển focus tới `<main>`.
2. 14 điểm dừng Tab tiếp theo đều có tên truy cập.
3. Không còn control nào thiếu tên trên 9 trang: dashboard, vehicles, bookings, trips, schedule, drivers, customers, finance, operations.
4. Menu mobile: Enter mở, Escape đóng, `aria-expanded` cập nhật; drawer đóng thì `visibility: hidden`.
5. Với `prefers-reduced-motion: reduce`, transition của sidebar còn 0.01ms.
6. Lưu thất bại hiện toast trong vùng `aria-live="assertive"`.
7. Dialog: Enter mở, Escape đóng, focus quay về nút đã mở dialog.

Lần chạy đầu có 6 mục không đạt: nút làm mới health không có tên; ô nhập ở Schedule/Finance/Operations thiếu tên; dialog làm mất focus. Đã sửa cả 6 và chạy lại đạt toàn bộ.

### Đã kiểm tra trên ảnh

- Bố cục responsive ở 390px và 1440px.
- Tên dài xuống dòng trong bảng.
- Trạng thái rỗng, trạng thái lỗi, toast.

## 9. File thay đổi

### Tạo mới

- `docs/design-references/DESIGN.linear-reference.backup.md`
- `docs/audit/TASK_16_UI_FOUNDATION_REPORT.md` (file này)
- `docs/audit/task16-screenshots/` (before/after/keyboard, khoảng 1.5 MB)
- `frontend/src/components/ui/table.tsx`, `skeleton.tsx`, `tooltip.tsx`, `empty-state.tsx`, `error-state.tsx`, `toast.tsx`

### Sửa

- `DESIGN.md`
- `frontend/src/App.tsx` (bọc `TooltipProvider` + `ToastProvider`), `frontend/src/index.css` (reduced motion)
- `frontend/src/components/ui/dialog.tsx`, `badge.tsx`, `tabs.tsx`
- `frontend/src/components/domain/stat-card.tsx`, `conflict-alert-banner.tsx`
- `frontend/src/components/health/BackendHealthCheck.tsx` (tên cho nút làm mới)
- `frontend/src/components/layout/AdminLayout.tsx`, `DriverLayout.tsx`, `PublicLayout.tsx`
- `frontend/src/pages/admin/DriversPage.tsx`, `CustomersPage.tsx`, `VehiclesPage.tsx`, `BookingsPage.tsx`, `TripsPage.tsx`
- `frontend/src/pages/admin/FinancePage.tsx`, `OperationsPage.tsx`, `SchedulePage.tsx` (chỉ thêm `aria-label`)
- `frontend/src/pages/admin/AIAssistantPage.tsx`
- `frontend/src/pages/auth/LoginPage.tsx`, `frontend/src/pages/public/BookingLookupPage.tsx`, `BookingRequestPage.tsx` (chỉ nối label ↔ id)

### Không đụng tới

- Toàn bộ `backend/`.
- `docs/DESIGN_SYSTEM.md`.
- `package.json` / lockfile.
- Ba file auth `frontend/src/context/AuthContext.tsx`, `frontend/src/lib/api-client.ts`, `frontend/src/lib/auth-storage.ts`. Chúng có thay đổi chưa commit từ trước task này (sửa lần cuối 13/12) và được giữ nguyên.
- `.agent/`, `.agents/`, `skills-lock.json` không được đưa vào Git.

## 10. Vấn đề còn lại (đề xuất cho task sau)

1. **Thông tin liên hệ giả ở PublicLayout:** hotline `0912.345.678` và link `zalo.me` chung chung là placeholder. Cần chủ dự án cung cấp số và link thật; chưa tự đổi vì không có dữ liệu.
2. **Tương phản ở PublicLayout:** nút CTA nổi dùng chữ trắng trên emerald-600 (3.77), chưa sửa vì nằm ngoài phạm vi trang quản trị.
3. **Token chính thức chưa đạt AA:**
   - `--destructive` với chữ trắng: 3.60;
   - primary dark mode: 3.64;
   - muted-foreground trên muted: 4.34.
   Cần chủ design system quyết định; không tự sửa `docs/DESIGN_SYSTEM.md`.
4. **Thiếu nhãn hiển thị:** Finance, Operations và Schedule mới có tên truy cập (`aria-label`); nên bổ sung nhãn nhìn thấy được khi làm lại các form này.
5. **Cột "Chuyến HT" (Drivers) và "Số đơn / Tổng chi / Công nợ" (Customers)** luôn hiện "—" vì backend chưa cung cấp. Giữ nguyên, không tự tính.
6. **Số đếm trên tab lọc** (Bookings, Trips) vẫn hiện 0 khi API lỗi. Không gây hiểu nhầm lớn vì đã có ErrorState, nhưng nên ẩn.
7. **Các trang khác vẫn dùng spinner hoặc banner tự viết:**
   - Schedule, Finance, Operations, Dashboard;
   - phía tài xế: DriverTripsPage.
   Chưa chuyển sang component chung trong TASK 16.
8. **Trang chưa gắn route, vẫn dùng mock-data:** `RoutesPage`, `ReportsPage`, `UsersPage`. Component `ai-draft-preview-card` hiện không còn trang nào dùng; giữ lại, không xóa file.
9. **Lỗi đã biết, ngoài phạm vi UI:**
   - `BookingRequestPage` bỏ qua trường họ tên / SĐT / điểm dừng khi gửi (bug B5 trong audit);
   - `BookingLookupPage` mới là khung giao diện.
10. **Bundle JS 504 kB:** nên lazy-load route.
11. **Chưa kiểm tra với backend thật** (xem mục 8). Cần chụp lại sau khi sửa kết nối DB local.

---
TASK 16 dừng tại đây, chờ duyệt TASK 17.
