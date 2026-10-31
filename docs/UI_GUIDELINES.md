# AI Smart Bus — UI/UX Guidelines & Interaction Rules

**Status:** Draft for Architecture & UI/UX Approval  
**Target Audiences:** Admin & Fleet Dispatchers, Traveling Customers & Bookers, Professional Drivers  
**Companion Documents:** `AGENTS.md`, `docs/DESIGN_SYSTEM.md`, `docs/COMPONENT_LIBRARY.md`

---

## 1. Portal-Specific Interaction Paradigms

```
+----------------------------------------------------------------------------------------+
|                                THREE TARGET PORTALS                                    |
|                                                                                        |
|  [ 1. ADMIN & STAFF PORTAL ]    [ 2. CUSTOMER BOOKING PORTAL ]   [ 3. DRIVER APP (PWA) ]|
|  * Dense operations dashboard   * High trust, clear pricing      * Mobile-first screen |
|  * Dispatch calendar & Gantt    * 24/7 self-service booking      * Large touch targets |
|  * AI draft intake & review     * Order lookup without account   * 1-tap trip actions  |
|  * Hard conflict blocking       * Direct Hotline & Zalo fallback * GPS share toggle    |
+----------------------------------------------------------------------------------------+
```

### 1.1 Admin & Operations Portal (Fleet Dispatch & Commercial Management)
- **Primary Viewport:** Desktop ($\ge 1280\text{px}$) with tablet landscape fallback ($\ge 1024\text{px}$).
- **Information Density:** Medium-high density. Tables and calendars should maximize visible items without visual clutter.
- **Keyboard Optimization:**
  - `Cmd+K` / `Ctrl+K`: Global command search (search vehicle, driver, customer, booking ID, or jump to route).
  - `Esc`: Dismiss modal, drawer, or combobox.
  - `Enter`: Submit search / confirm non-destructive selection.
- **Safety Confirmations:** All destructive operations (cancelling a confirmed booking, deleting an unassigned vehicle, revoking driver assignment) require a double-confirm modal stating affected downstream schedules.

### 1.2 Customer Booking Portal (Public & Customer Self-Service)
- **Primary Viewport:** Responsive (Mobile $375\text{px}$ to Desktop $1440\text{px}$).
- **Zero Friction Guest Access:** Customers are **never forced to register** to request a bus quote. Guest intake requires only Name, Phone, Route, and Timing.
- **Elderly / Non-Technical Accommodation:**
  - Vietnamese customers frequently prefer talking to a human.
  - A persistent, high-contrast floating CTA with **"Gọi ngay: 09xx xxx xxx"** and **"Chat Zalo tư vấn"** must remain accessible on all public pages.
- **Quote Transparency:** The booking summary must explicitly label estimates as:
  > *"Báo giá ước tính — Giá cuối cùng sẽ được nhân viên điều hành xác nhận sau khi kiểm tra lịch trình chi tiết."*

### 1.3 Driver Mobile Portal (PWA)
- **Primary Viewport:** Mobile portrait ($360\text{px}$ to $430\text{px}$).
- **Touch Target Minimums:** All interactive buttons and status triggers must have at least $\ge 48\text{px}\times 48\text{px}$ hit areas.
- **One-Handed Drive-Safe UX:**
  - Important status buttons ("Bắt đầu đón khách", "Đã đến điểm", "Kết thúc chuyến") use full-width sticky footer placement.
  - Large confirmation dialogs prevent accidental taps during transit.
  - Quick dial link for the booked passenger group leader: `tel:<customer_phone>`.
  - Immediate emergency / incident report button with pre-selected categories (Va chạm, Xe hỏng, Tắc đường nghiêm trọng, Khách đến muộn).

---

## 2. Form Design Patterns & Data Entry

All forms follow a structured layout with floating or persistent clear labels, micro-copy hints, and real-time validation.

```
+------------------------------------------------------------------------------------+
| TYPICAL ENTERPRISE FORM FIELD SPECIFICATION                                        |
|                                                                                    |
| [ Điểm đón khách ] *                                           [ 📍 Chọn trên bản đồ ]|
| +--------------------------------------------------------------------------------+ |
| | 🏢 Bến xe Mỹ Đình, Đường Phạm Hùng, Nam Từ Liêm, Hà Nội                        | |
| +--------------------------------------------------------------------------------+ |
| (i) Tài xế sẽ có mặt trước giờ khởi hành 30 phút để đón đoàn.                     | |
+------------------------------------------------------------------------------------+
```

### 2.1 Input States & Transitions
- **Default:** Light gray border (`--border`), neutral background (`--background`), regular placeholder text (`--muted-foreground`).
- **Focus:** 2px ring highlight (`--ring`) with transition (`transition: all 150ms ease-in-out`), border color switches to brand blue.
- **Error:** Rose border (`#E11D48`), subtle red background tint (`#FFF1F2`), inline error text below field with an `AlertCircle` icon.
- **Disabled:** Muted background (`--muted`), cursor `not-allowed`, reduced opacity ($50\%$).
- **Success / Validated:** Emerald checkmark inside trailing accessory slot.

### 2.2 Specialized Input Formatters & Masks

#### 1. Vietnamese Phone Number Mask
- Format: `09xx xxx xxx` or `08xx xxx xxx` or `03xx xxx xxx` (10 digits).
- Regex validation: `/^(0|\+84)(3|5|7|8|9)[0-9]{8}$/`.
- Auto-formats spacing as the user types: `0912 345 678`.

#### 2. Currency (VND) Input
- Numeric only with automated thousand-separators (period `.`).
- Appends `₫` suffix in trailing accessory.
- Example: User types `7500000` $\rightarrow$ Displays `7.500.000 ₫`.
- Internal state stores pure unformatted integer: `7500000`.

#### 3. Vehicle License Plate Input
- Auto-uppercase transformation.
- Format: `29B-123.45`, `30F-987.65`, `20B-008.99`.
- Regex validation: `/^[0-9]{2}[A-Z]{1,2}-[0-9]{3,5}(\.[0-9]{2})?$/`.

#### 4. Date & Time Range Picker
- Departure Date/Time and Return Date/Time must be evaluated jointly.
- **Rule 1:** Return Time cannot be earlier than Departure Time.
- **Rule 2:** Minimum trip duration is 1 hour.
- **Rule 3:** If Return Time is selected across multiple calendar days, display a multi-day trip badge: *"Chuyến đi 2 ngày 1 đêm"*.
- **Rule 4:** Automatically calculates the estimated turn-around and buffer time required before the vehicle's next assignment.

---

## 3. Data Tables & List Views

Data tables are the primary working surface for Fleet, Bookings, Drivers, and Finance modules.

```
+----------------------------------------------------------------------------------------------------------------+
| DATA TABLE STANDARD TOOLBAR & HEADER                                                                           |
|                                                                                                                |
| [ 🔍 Tìm biển số, khách hàng, mã đơn... ]  [ Tất cả trạng thái ▼ ]  [ Bộ lọc nâng cao ▼ ]    [ + Tạo đơn mới ] |
|----------------------------------------------------------------------------------------------------------------|
| [ ] | MÃ ĐƠN     | KHÁCH HÀNG        | TUYẾN ĐƯỜNG          | XE / TÀI XẾ   | GIÁ CHỐT    | TRẠNG THÁI | THAO TÁC|
|-----+------------+-------------------+----------------------+---------------+-------------+------------+---------|
| [ ] | #BK-202611 | Nguyễn Văn An     | Thái Nguyên -> Hà Nội| 29B-123.45    | 7.000.000 ₫ | [Đã chốt]  | [ ••• ] |
|     |            | 0912 *** 678      | 05/11/2026 06:00     | Trần Văn Bình | (Đã cọc 2M) |            |         |
|-----+------------+-------------------+----------------------+---------------+-------------+------------+---------|
| [ ] | #BK-202612 | Cty Du Lịch Á Châu| Hà Nội -> Hạ Long    | Chưa phân     | 12.500.000 ₫| [Chờ duyệt]| [ Duyệt]|
|     |            | 0988 *** 999      | 08/11/2026 05:00     | Chưa phân     |             |            |         |
+----------------------------------------------------------------------------------------------------------------+
```

### 3.1 Table Display Rules
- **Row Density:** 
  - Standard mode: `py-3.5` (row height $\sim 56\text{px}$), ideal for desktop operations.
  - Compact mode: `py-2` (row height $\sim 42\text{px}$), ideal for large fleet logs.
- **Sticky Header:** The column header remains fixed at the top of the viewport when scrolling vertically (`sticky top-0 z-10 bg-muted/90 backdrop-blur-sm`).
- **Sorting Indicators:** Columns with sorting capabilities display a subtle `ArrowUpDown` icon, transitioning to `ArrowUp` or `ArrowDown` upon activation.
- **Data Privacy Masking:** To respect customer privacy on shared dispatch screens, customer phone numbers and physical addresses can be toggled to masked view (`0912 *** 678`) with a click-to-reveal button restricted to authorized roles.
- **Pagination & Counter:** Displays total count: *"Hiển thị 1-10 của 48 đơn đặt xe"*, accompanied by items-per-page selector (10, 25, 50) and accessible Prev/Next navigation buttons.

---

## 4. Conflict Warning & Prevention UX (Critical Safety Rules)

The platform must strictly enforce scheduling safety. Overlapping a vehicle or an unqualified driver is fundamentally prohibited.

```
+------------------------------------------------------------------------------------+
| 🚨 SCHEDULING CONFLICT MODAL (CANNOT BE OVERRIDDEN WITHOUT SCHEDULE ADJUSTMENT)    |
|                                                                                    |
| [ ! ] XUNG ĐỘT LỊCH TRÌNH PHƯƠNG TIỆN                                              |
| Xe 29B-123.45 (Xe 29 chỗ) đã được xếp cho chuyến đi khác trong khoảng thời gian này:|
|                                                                                    |
| * Chuyến hiện tại: Hà Nội -> Ninh Bình (05/11 06:00 - 05/11 14:00)                  |
| * Chuyến muốn gán: Thái Nguyên -> Hà Nội (05/11 12:00 - 05/11 19:00)               |
| * Thời gian trùng lặp: 2 giờ 00 phút                                              |
|                                                                                    |
| Gợi ý của hệ thống:                                                                |
| 1. Chọn xe khác đang sẵn sàng: [ Xe 29B-888.99 (29 chỗ) - Trống cả ngày ]          |
| 2. Điều chỉnh giờ đón chuyến mới sau 15:30 (sau thời gian xe hoàn thành & di chuyển)|
|                                                                                    |
| [ Đổi phương tiện khác ]                                 [ Hủy thao tác ]          |
+------------------------------------------------------------------------------------+
```

### 4.1 Visual Hierarchy of Conflict States
1. **Soft Conflict Warning (Buffer / Rest Time Alert):**
   - Color: Amber (`--warning`).
   - Trigger: Vehicle or driver has less than the recommended buffer time (e.g. 60 minutes) between trips.
   - Action: Operator can acknowledge warning with explicit justification checkbox.
2. **Hard Conflict Block (Direct Overlap / Maintenance / Expired License):**
   - Color: Rose / Red (`--danger`).
   - Trigger: Time overlap with an existing trip, vehicle under maintenance, or driver license expired/mismatched.
   - Action: **Primary confirmation button is disabled.** System offers one-click reassignment to an available resource.

---

## 5. AI Interaction & Human-in-the-Loop Guardrails

In compliance with `AGENTS.md` and `docs/REQUIREMENTS.md`, the AI Assistant is an **advisor and intake accelerator**, never an autonomous decision-maker.

```
+------------------------------------------------------------------------------------+
| AI DRAFT RECOMMENDATION CARD (EXPLICIT HUMAN APPROVAL CHECKPOINT)                  |
|                                                                                    |
| [ 🤖 Trợ lý AI ] [ Nguồn: Tin nhắn Zalo ]                      [ Bản nháp chờ duyệt]|
|                                                                                    |
| Nội dung gốc: "Ngày 5/11 có khách thuê xe 45 chỗ đi Hà Nội, đón ở Thái Nguyên      |
|                lúc 6 giờ sáng, về lúc 18 giờ, giá dự kiến 7 triệu."                |
|                                                                                    |
| THÔNG TIN TRÍCH XUẤT:                                                              |
| * Tuyến đường: Thái Nguyên -> Hà Nội (Khứ hồi)                                     |
| * Khởi hành:   05/11/2026 06:00 | Về: 05/11/2026 18:00                             |
| * Loại xe:     45 chỗ | Dự kiến: 40-45 hành khách                                  |
| * Giá khách đề xuất: 7.000.000 ₫                                                   |
|                                                                                    |
| KẾT QUẢ KIỂM TRA HỆ THỐNG:                                                         |
| * Xe 45 chỗ 29B-999.45: [ Sẵn sàng ] (Không trùng lịch)                            |
| * Báo giá theo bảng giá chuẩn: 7.200.000 ₫ (Chênh lệch: +200.000 ₫ so với khách đề xuất)|
| * Thời gian di chuyển dự tính: 2h15m mỗi chiều | Quãng đường: 168 km               |
|                                                                                    |
| [ ✏️ Chỉnh sửa thông tin ]    [ ❌ Từ chối ]       [ ✅ Phê duyệt & Tạo đơn nháp ]  |
+------------------------------------------------------------------------------------+
```

### 5.1 Strict AI UI Rules
1. **Distinct Color Framing:** Any component rendering AI-generated predictions, schedule suggestions, or parsed drafts must be wrapped in a `--violet` accent border with an `AI Suggestion` badge.
2. **No Autonomous Confirmation:** The AI must never be able to directly commit records to the database. The UI must only render a draft state (`status: DRAFT_PENDING_CONFIRMATION`) until a human clicks `Phê duyệt`.
3. **No Autonomous Cancellation:** The AI Assistant cannot cancel a trip. If asked *"Hủy đơn của anh Nam"*, it may only produce a link or action button for the operator: *"Vui lòng nhấn vào đây để xem chi tiết đơn và xác nhận hủy theo quy trình"*.
4. **No Autonomous Payment Confirmation:** Even if a customer message says *"Em đã chuyển khoản 2 triệu cọc nhé"*, the AI must label this as an unverified customer statement, displaying a prompt: *"Khách báo đã chuyển khoản cọc. Vui lòng kiểm tra tài khoản ngân hàng và ghi nhận thanh toán thủ công"*.
5. **Missing Information Highlights:** If an intake message lacks required fields (e.g. no return time or passenger count), the UI must highlight missing fields in amber with quick-fill prompts.

---

## 6. Financial Clarity & Three-Tier Pricing Display

To prevent costly business miscalculations, the UI must visually separate the three financial layers of every booking:

```
+------------------------------------------------------------------------------------+
| THREE-TIER FINANCIAL STATUS DISPLAY CARD                                           |
|                                                                                    |
|  [ 1. BÁO GIÁ DỰ KIẾN ]     [ 2. GIÁ CHỐT HỢP ĐỒNG ]     [ 3. THỰC THU & CÔNG NỢ ] |
|     7.200.000 ₫                 7.000.000 ₫                  2.000.000 ₫           |
|  (Hệ thống / AI tính)     (Chủ xe đã duyệt & chốt)     (Đã thu cọc chuyển khoản)   |
|                                                        --------------------------- |
|                                                        CÒN NỢ: 5.000.000 ₫ (Chưa thu)|
+------------------------------------------------------------------------------------+
```

1. **Quoted Price (`quoted_price`):** System or AI estimated value based on distance, vehicle type, and standard pricing rules. Read-only audit field.
2. **Confirmed Price (`confirmed_price`):** Legally agreed contract price locked by the Admin/Staff. Displayed with a lock icon (`Lock`).
3. **Collected Amount & Receivables (`paid_amount` & `debt`):** Real cash/transfer received in bank accounts. The remaining balance is visually tagged:
   - If balance $> 0$: Amber/Rose badge (`Còn phải thu: 5.000.000 ₫`).
   - If balance $= 0$: Emerald badge (`Đã thanh toán đủ`).

---

## 7. Responsive Breakpoints & Device Support

The platform supports responsive layouts adhering to the following standard breakpoints:

| Breakpoint | Minimum Width | Target Devices | UI Behavior |
|---|---|---|---|
| `sm` | `640px` | Large mobile phones (landscape), small tablets | Stacks forms vertically, displays bottom sheets instead of large modals |
| `md` | `768px` | Tablets (portrait), iPad | Collapses sidebar into hamburger slide-out, tables switch to card lists or horizontal scroll |
| `lg` | `1024px` | Tablets (landscape), small laptops | Shows compact sidebar (72px), calendar switches to week/agenda view |
| `xl` | `1280px` | Standard desktop monitors | Full expanded sidebar (256px), full month calendar, multi-column forms |
| `2xl` | `1536px` | Large widescreen monitors | Max container width constraint (`1440px`), split-screen side-by-side inspection panels |

---

## 8. Accessibility & Quality Standards (WCAG 2.1 AA)

- **Color Contrast:** All text must achieve a minimum contrast ratio of `4.5:1` against its background (and `3:1` for large text $\ge 18\text{px}$ bold).
- **Focus Indicators:** Interactive controls must exhibit a high-visibility focus ring (`ring-2 ring-primary ring-offset-2`).
- **Screen Reader Announcements:** Dynamic alerts, conflict notices, and AI parsing completions must use `aria-live="polite"` or `role="alert"`.
- **Motion Reduction:** Honor user operating system preferences with `@media (prefers-reduced-motion: reduce)` to disable heavy animations on route rendering and modal entrances.
