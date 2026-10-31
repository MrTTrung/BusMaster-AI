# AI Smart Bus — Component Library Specification

**Status:** Draft for Architecture & UI/UX Approval  
**Framework:** React, TypeScript, Tailwind CSS, shadcn/ui, Lucide Icons  
**Companion Documents:** `docs/DESIGN_SYSTEM.md`, `docs/UI_GUIDELINES.md`

---

## 1. Component Architecture Overview

The component library is built on top of **Tailwind CSS** and **shadcn/ui** primitives (Radix UI accessible primitives). Components are organized into three distinct tiers:

1. **Foundational Primitives:** Reusable atomic controls (Buttons, Badges, Inputs, Dialogs, Popovers, Dropdowns).
2. **Transportation Domain Primitives:** Specialized widgets tailored to fleet operations (Vehicle badges, license plate displays, currency formatters, timeline steppers).
3. **Composite Domain Blocks:** Feature-level assemblies (Dispatch calendars, Conflict alert modals, AI draft review cards, Financial breakdown cards, Driver execution controllers).

```
frontend/src/
  ├── components/
  │   ├── ui/                    # Foundational shadcn/ui primitives
  │   │   ├── button.tsx
  │   │   ├── badge.tsx
  │   │   ├── input.tsx
  │   │   ├── dialog.tsx
  │   │   ├── sheet.tsx
  │   │   ├── card.tsx
  │   │   ├── table.tsx
  │   │   └── calendar.tsx
  │   ├── domain/                # Domain-specific transportation components
  │   │   ├── stat-card.tsx
  │   │   ├── vehicle-status-badge.tsx
  │   │   ├── booking-status-badge.tsx
  │   │   ├── conflict-alert-banner.tsx
  │   │   ├── price-breakdown-card.tsx
  │   │   ├── ai-draft-preview-card.tsx
  │   │   ├── vehicle-seat-layout.tsx
  │   │   ├── booking-timeline.tsx
  │   │   └── driver-trip-execution-card.tsx
  │   └── ai/                    # AI assistant widgets
  │       ├── ai-assistant-drawer.tsx
  │       ├── ai-prompt-bar.tsx
  │       └── ai-preview-modal.tsx
```

---

## 2. Foundational Primitives Specification

### 2.1 Button (`<Button />`)

Supports standard action states, loading spinners, and an exclusive AI Assistant variant.

#### TypeScript Interface
```typescript
export interface ButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: 'default' | 'destructive' | 'outline' | 'secondary' | 'ghost' | 'link' | 'ai';
  size?: 'default' | 'sm' | 'lg' | 'icon';
  isLoading?: boolean;
  leftIcon?: React.ReactNode;
  rightIcon?: React.ReactNode;
}
```

#### Variants & Visual Styles
- `default`: High-contrast Transportation Blue (`bg-primary text-primary-foreground hover:bg-primary/90`).
- `destructive`: Safety red (`bg-rose-600 text-white hover:bg-rose-700`).
- `outline`: Bordered slate (`border border-input bg-background hover:bg-accent hover:text-accent-foreground`).
- `secondary`: Subtle slate fill (`bg-secondary text-secondary-foreground hover:bg-secondary/80`).
- `ghost`: Transparent with hover background (`hover:bg-accent hover:text-accent-foreground`).
- `ai`: Gradient Violet for AI interactions (`bg-gradient-to-r from-violet-600 to-indigo-600 text-white shadow-sm hover:from-violet-700 hover:to-indigo-700`).

---

### 2.2 Status Badges (`<VehicleStatusBadge />`, `<BookingStatusBadge />`)

Renders consistent, accessible status pills across tables, cards, and detail views.

#### TypeScript Interface
```typescript
export type VehicleStatus = 'AVAILABLE' | 'RESERVED' | 'IN_TRIP' | 'MAINTENANCE' | 'INACTIVE';

export interface VehicleStatusBadgeProps {
  status: VehicleStatus;
  showIcon?: boolean;
  size?: 'sm' | 'default';
}

export type BookingStatus = 
  | 'PENDING'      // Customer requested, awaiting admin review
  | 'QUOTED'       // Admin provided quote, waiting customer confirm
  | 'CONFIRMED'    // Price locked, customer agreed
  | 'ASSIGNED'     // Bus & driver dispatched
  | 'IN_TRIP'      // Currently on the road
  | 'COMPLETED'    // Trip ended, final payment settled
  | 'CANCELLED';   // Cancelled

export interface BookingStatusBadgeProps {
  status: BookingStatus;
  showIcon?: boolean;
}
```

#### Visual Styles
- `AVAILABLE` / `COMPLETED`: Emerald subtle (`bg-emerald-50 text-emerald-700 border-emerald-200 dark:bg-emerald-950/40 dark:text-emerald-300 dark:border-emerald-800`).
- `RESERVED` / `ASSIGNED`: Sky subtle (`bg-sky-50 text-sky-700 border-sky-200 dark:bg-sky-950/40 dark:text-sky-300 dark:border-sky-800`).
- `IN_TRIP`: Violet subtle (`bg-purple-50 text-purple-700 border-purple-200 dark:bg-purple-950/40 dark:text-purple-300 dark:border-purple-800`).
- `PENDING`: Amber subtle (`bg-amber-50 text-amber-700 border-amber-200 dark:bg-amber-950/40 dark:text-amber-300 dark:border-amber-800`).
- `MAINTENANCE` / `CANCELLED`: Rose subtle (`bg-rose-50 text-rose-700 border-rose-200 dark:bg-rose-950/40 dark:text-rose-300 dark:border-rose-800`).
- `INACTIVE`: Slate muted (`bg-slate-100 text-slate-700 border-slate-200 dark:bg-slate-800 dark:text-slate-300 dark:border-slate-700`).

---

### 2.3 Form Fields & Specialized Formatters

#### 1. Currency VND Input (`<VNDCurrencyInput />`)
```typescript
export interface VNDCurrencyInputProps {
  value: number | null;
  onChange: (value: number | null) => void;
  label?: string;
  error?: string;
  placeholder?: string;
  disabled?: boolean;
}
```
- Internally cleans non-numeric input and applies `Intl.NumberFormat('vi-VN')`.
- Displays trailing unit label: `₫`.

#### 2. Vietnamese Phone Input (`<VNPhoneInput />`)
```typescript
export interface VNPhoneInputProps {
  value: string;
  onChange: (value: string) => void;
  label?: string;
  error?: string;
  required?: boolean;
}
```
- Real-time format masking: `0912 345 678`.
- Validates 10-digit mobile prefixes (Viettel, VinaPhone, MobiFone, Vietnamobile).

---

## 3. Domain-Specific Fleet Components

### 3.1 Stat Card (`<StatCard />`)

Used across the Admin Dashboard and Financial Reports to surface vital operational indicators.

```
+-------------------------------------------------------------+
| STAT CARD COMPONENT                                         |
|                                                             |
| TỔNG DOANH THU THÁNG                      [ 💰 Icon Badge ] |
| 142.500.000 ₫                                               |
| +12.4% so với tháng trước                 [ Biểu đồ mini ]  |
+-------------------------------------------------------------+
```

#### TypeScript Interface
```typescript
export interface StatCardProps {
  title: string;
  value: string | number;
  change?: {
    value: number; // percentage
    trend: 'up' | 'down' | 'neutral';
    label: string; // e.g. "so với tháng trước"
  };
  icon: React.ComponentType<{ className?: string }>;
  variant?: 'default' | 'success' | 'warning' | 'danger' | 'primary';
  subtitle?: string;
}
```

---

### 3.2 Schedule Calendar (`<ScheduleCalendar />`)

The operational heartbeat for vehicle and driver scheduling. Renders Gantt timeline and monthly views with real-time conflict highlighting.

```
+---------------------------------------------------------------------------------------+
| SCHEDULE CALENDAR COMPONENT (GANTT VIEW)                                              |
|                                                                                       |
| [ < ] [ Hôm nay ] [ > ]     Tháng 11, 2026      [ Ngày ] [ Tuần ] [ Tháng ] [ Lọc xe ]|
|---------------------------------------------------------------------------------------|
| PHƯƠNG TIỆN | 06:00       09:00       12:00       15:00       18:00       21:00   |
|-------------+-------------------------------------------------------------------------|
| 29B-123.45  | [====== Chuyến: Thái Nguyên -> Hà Nội ======]                           |
| (29 chỗ)    | Khách: Nguyễn Văn An (Tài xế: Trần Văn Bình)                            |
|-------------+-------------------------------------------------------------------------|
| 29B-888.99  |                         [==== Chuyến: Hà Nội -> Hạ Long =====]          |
| (35 chỗ)    |                         Khách: Cty Á Châu (Tài xế: Lê Hùng)             |
|-------------+-------------------------------------------------------------------------|
| 29B-999.45  | [! XUNG ĐỘT !] Chuyến 1 chồng lấn Chuyến 2 (14:00 - 16:00)              |
| (45 chỗ)    | [======================= BẢO DƯỠNG ĐỊNH KỲ ===================]         |
+---------------------------------------------------------------------------------------+
```

#### TypeScript Interface
```typescript
export interface CalendarEvent {
  id: string;
  title: string;
  vehicleId: string;
  driverId: string;
  startTime: Date;
  endTime: Date;
  type: 'TRIP' | 'MAINTENANCE' | 'BLOCKED';
  status: 'PENDING' | 'CONFIRMED' | 'IN_PROGRESS' | 'COMPLETED';
  hasConflict?: boolean;
  conflictDetails?: string;
}

export interface ScheduleCalendarProps {
  viewMode: 'DAY' | 'WEEK' | 'MONTH';
  onViewModeChange: (mode: 'DAY' | 'WEEK' | 'MONTH') => void;
  selectedDate: Date;
  onDateChange: (date: Date) => void;
  vehicles: Array<{ id: string; licensePlate: string; seatCapacity: number }>;
  events: CalendarEvent[];
  onEventClick: (event: CalendarEvent) => void;
  onSelectSlot: (slot: { vehicleId: string; start: Date; end: Date }) => void;
}
```

---

### 3.3 Conflict Alert Banner (`<ConflictAlertBanner />`)

Prominent non-ignorable alert displayed when vehicle overlap, maintenance collision, or driver assignment violations occur.

```typescript
export interface ConflictAlertBannerProps {
  type: 'VEHICLE_OVERLAP' | 'DRIVER_OVERLAP' | 'MAINTENANCE_BLOCKED' | 'LICENSE_INVALID' | 'INSUFFICIENT_REST';
  message: string;
  conflictingEntityName: string;
  timeRange: { start: string; end: string };
  resolutionOptions?: Array<{
    label: string;
    action: () => void;
  }>;
}
```

---

### 3.4 Three-Tier Price Breakdown Card (`<PriceBreakdownCard />`)

Guarantees full accounting transparency across the three required monetary states.

#### TypeScript Interface
```typescript
export interface PriceBreakdownCardProps {
  quotedPrice: number;        // Giá báo dự kiến
  confirmedPrice: number | null; // Giá chốt (null if still pending)
  paidAmount: number;         // Đã thu (tiền cọc + thanh toán)
  costTotal?: number;         // Tổng chi phí (xăng dầu, cầu đường, lương)
  isPriceLocked: boolean;
  onLockPrice?: (lockedPrice: number) => void;
  onAddPayment?: () => void;
  readOnly?: boolean;
}
```

#### Layout Anatomy
1. **Tier 1 (Báo giá ước tính):** Formatted VND with an indicator of calculation basis (Km $\times$ Đơn giá loại xe + Chi phí dừng đỗ).
2. **Tier 2 (Giá chốt hợp đồng):** Displayed with a lock badge. When unlocked, provides an inline edit field for the owner to finalize the agreed price.
3. **Tier 3 (Thực thu & Công nợ):** Summarizes deposits, completed transactions, and outstanding balance in bold high-contrast red/emerald badge.

---

### 3.5 AI Draft Preview Card (`<AIDraftPreviewCard />`)

The critical human-in-the-loop bridge for AI intake. Displays extracted fields, checks calendar availability, and enforces human confirmation.

```typescript
export interface ExtractedBookingData {
  customerName?: string;
  customerPhone?: string;
  pickupAddress: string;
  destination: string;
  departureTime: string;
  returnTime?: string;
  passengerCount: number;
  requestedSeatCapacity: 29 | 35 | 45;
  suggestedVehicleId?: string;
  suggestedVehiclePlate?: string;
  isVehicleAvailable: boolean;
  customerProposedPrice?: number;
  systemCalculatedPrice: number;
  missingFields: string[];
}

export interface AIDraftPreviewCardProps {
  intakeSource: 'TEXT' | 'MESSAGE' | 'VOICE' | 'OCR_IMAGE';
  rawInputContent: string;
  extractedData: ExtractedBookingData;
  onApprove: (approvedData: ExtractedBookingData) => void;
  onReject: () => void;
  onEditField: (field: string, newValue: unknown) => void;
  isSubmitting?: boolean;
}
```

#### Visual Safety Guardrail
- The card displays an explicit notice:
  > *"Bản nháp do AI đề xuất. Mọi thay đổi lịch trình và giá dịch vụ chỉ có hiệu lực sau khi người quản trị nhấn nút Phê duyệt."*
- Primary action: `<Button variant="default">Phê duyệt & Tạo đơn</Button>`
- Secondary action: `<Button variant="outline">Chỉnh sửa thông tin</Button>`
- Reject action: `<Button variant="destructive">Từ chối bản nháp</Button>`

---

### 3.6 Vehicle Seat Layout Visualizer (`<VehicleSeatLayout />`)

Visual diagram showing seat configuration for the 3 confirmed bus types: 29 seats, 35 seats, and 45 seats.

```typescript
export interface VehicleSeatLayoutProps {
  capacity: 29 | 35 | 45;
  bookedSeats?: number[];
  passengerCount?: number;
  isInteractive?: boolean;
  onSelectSeat?: (seatNumber: number) => void;
}
```

---

### 3.7 Driver Trip Execution Card (`<DriverTripExecutionCard />`)

Mobile-optimized card for drivers running active trips.

```typescript
export type TripProgressStatus = 
  | 'READY_TO_START'
  | 'EN_ROUTE_TO_PICKUP'
  | 'ARRIVED_AT_PICKUP'
  | 'IN_TRANSIT'
  | 'TRIP_COMPLETED';

export interface DriverTripExecutionCardProps {
  tripId: string;
  pickupLocation: string;
  destination: string;
  passengerContact: {
    name: string;
    phone: string;
    notes?: string;
  };
  scheduledTime: string;
  currentStatus: TripProgressStatus;
  isSharingGps: boolean;
  onStatusAdvance: (nextStatus: TripProgressStatus) => Promise<void>;
  onToggleGpsShare: (enabled: boolean) => void;
  onReportIncident: () => void;
}
```
- Includes quick-action call button: `<a href="tel:...">Gọi trưởng đoàn</a>`.
- Single giant progression button with state validation (prevents double-tap errors).
- Emergency Incident trigger opens pre-formatted issue reporter.

---

### 3.8 AI Assistant Drawer (`<AIAssistantDrawer />`)

A slide-over drawer accessible throughout the Admin portal via a persistent floating button or `Cmd+J`.

```typescript
export interface AIAssistantDrawerProps {
  isOpen: boolean;
  onClose: () => void;
  onApplyDraft: (draft: ExtractedBookingData) => void;
}
```
- Supports quick operational queries:
  - *"Hôm nay có những xe nào chạy?"*
  - *"Ngày mai xe 45 chỗ có trống không?"*
  - *"Doanh thu tháng này là bao nhiêu?"*
  - *"Có chuyến nào chưa thanh toán hết không?"*
- Dedicated tabs: **Hỏi đáp vận hành** (Q&A) and **Nhập đơn nhanh** (Smart Intake).

---

## 4. Accessibility & Interaction Specifications

| Component | ARIA Role / Attributes | Keyboard Interactions | Focus Ring Behavior |
|---|---|---|---|
| `<ScheduleCalendar />` | `role="region" aria-label="Dispatch Calendar"` | Arrow keys to navigate slots, `Enter` to open slot details | Highlighted active cell with 2px brand ring |
| `<AIDraftPreviewCard />` | `role="region" aria-label="AI Draft Intake Preview"` | `Tab` between editable inputs, `Esc` to cancel edit | Standard input focus |
| `<ConflictAlertBanner />` | `role="alert" aria-live="assertive"` | `Tab` into resolution action buttons | High contrast ring |
| `<DriverTripExecutionCard />` | `role="region" aria-label="Active Trip Controller"` | Standard touch / focus | High contrast active state |
| `<PriceBreakdownCard />` | `role="group" aria-label="Financial Breakdown"` | `Tab` to lock button or add payment button | Standard focus ring |
