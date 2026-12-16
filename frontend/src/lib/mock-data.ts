/**
 * Central mock data store for AI Smart Bus frontend MVP.
 * All modules import from here to ensure data consistency.
 * Replace with real API calls during backend integration.
 */

import type { Vehicle, Driver, Booking, BookingStatus } from '@/types';

// ─── VEHICLES ──────────────────────────────────────────────────────────────────

export const mockVehicles: Vehicle[] = [
  {
    id: 'v-001',
    licensePlate: '29B-123.45',
    vehicleType: 'Xe khách trung',
    seatCapacity: 29,
    brand: 'Hyundai County',
    manufactureYear: 2020,
    fuelConsumption: 9.5,
    status: 'AVAILABLE',
    registrationExpiry: '2025-03-15',
    insuranceExpiry: '2025-06-30',
    currentOdometer: 124500,
  },
  {
    id: 'v-002',
    licensePlate: '29B-888.99',
    vehicleType: 'Xe khách lớn',
    seatCapacity: 35,
    brand: 'Thaco Meadow',
    manufactureYear: 2021,
    fuelConsumption: 12.0,
    status: 'AVAILABLE',
    registrationExpiry: '2025-08-20',
    insuranceExpiry: '2025-08-20',
    currentOdometer: 89200,
  },
  {
    id: 'v-003',
    licensePlate: '29B-999.45',
    vehicleType: 'Xe khách VIP',
    seatCapacity: 45,
    brand: 'Hyundai Universe',
    manufactureYear: 2022,
    fuelConsumption: 14.5,
    status: 'IN_TRIP',
    registrationExpiry: '2025-11-10',
    insuranceExpiry: '2025-12-01',
    currentOdometer: 145000,
  },
];

// ─── DRIVERS ───────────────────────────────────────────────────────────────────

export const mockDrivers: Driver[] = [
  {
    id: 'd-001',
    userId: 'u-d-001',
    fullName: 'Trần Văn Bình',
    phone: '0912 345 678',
    licenseNumber: 'D12345678',
    licenseClass: 'D',
    licenseExpiry: '2026-05-20',
    status: 'ON_TRIP',
    completedTripsCount: 142,
  },
  {
    id: 'd-002',
    userId: 'u-d-002',
    fullName: 'Lê Văn Hùng',
    phone: '0988 901 234',
    licenseNumber: 'E98765432',
    licenseClass: 'E',
    licenseExpiry: '2025-12-31',
    status: 'ACTIVE',
    completedTripsCount: 98,
  },
  {
    id: 'd-003',
    userId: 'u-d-003',
    fullName: 'Hoàng Minh Tuấn',
    phone: '0903 567 890',
    licenseNumber: 'D55512345',
    licenseClass: 'D',
    licenseExpiry: '2027-03-15',
    status: 'ACTIVE',
    completedTripsCount: 67,
  },
  {
    id: 'd-004',
    userId: 'u-d-004',
    fullName: 'Nguyễn Đức Nam',
    phone: '0977 123 456',
    licenseNumber: 'E33344455',
    licenseClass: 'E',
    licenseExpiry: '2025-02-28',
    status: 'OFF_DUTY',
    completedTripsCount: 34,
  },
];

// ─── CUSTOMERS ─────────────────────────────────────────────────────────────────

export interface Customer {
  id: string;
  fullName: string;
  phone: string;
  email?: string;
  totalBookings: number;
  totalSpend: number;
  outstandingDebt: number;
  loyaltyTier: 'NEW' | 'REGULAR' | 'VIP';
  lastBookingDate: string;
  notes?: string;
}

export const mockCustomers: Customer[] = [
  {
    id: 'c-001',
    fullName: 'Nguyễn Văn An',
    phone: '0912 678 901',
    email: 'an.nguyen@email.com',
    totalBookings: 8,
    totalSpend: 52000000,
    outstandingDebt: 0,
    loyaltyTier: 'VIP',
    lastBookingDate: '2026-11-01',
    notes: 'Khách VIP, thường đặt xe 45 chỗ cho đoàn công ty',
  },
  {
    id: 'c-002',
    fullName: 'Cty Du Lịch Á Châu',
    phone: '0988 999 000',
    email: 'booking@achautravel.vn',
    totalBookings: 15,
    totalSpend: 187500000,
    outstandingDebt: 12500000,
    loyaltyTier: 'VIP',
    lastBookingDate: '2026-10-28',
    notes: 'Đối tác du lịch, thanh toán sau chuyến 7 ngày',
  },
  {
    id: 'c-003',
    fullName: 'Trường THCS Lê Quý Đôn',
    phone: '0903 123 456',
    email: 'vanthu@lequydon.edu.vn',
    totalBookings: 4,
    totalSpend: 18000000,
    outstandingDebt: 3500000,
    loyaltyTier: 'REGULAR',
    lastBookingDate: '2026-10-15',
  },
  {
    id: 'c-004',
    fullName: 'Phạm Thị Hoa',
    phone: '0934 567 890',
    totalBookings: 2,
    totalSpend: 9500000,
    outstandingDebt: 0,
    loyaltyTier: 'REGULAR',
    lastBookingDate: '2026-09-20',
  },
  {
    id: 'c-005',
    fullName: 'Công ty TNHH Xây Dựng Minh Long',
    phone: '0968 234 567',
    email: 'admin@minhlong.vn',
    totalBookings: 1,
    totalSpend: 7500000,
    outstandingDebt: 0,
    loyaltyTier: 'NEW',
    lastBookingDate: '2026-10-05',
  },
];

// ─── BOOKINGS ──────────────────────────────────────────────────────────────────

// Legacy demo shape (unused); real bookings come from services/bookings.ts.
export const mockBookings: Array<Partial<Booking> & { bookingCode: string }> = [
  {
    id: 'bk-001',
    bookingCode: 'BK-202611-01',
    customerName: 'Nguyễn Văn An',
    customerPhone: '0912 678 901',
    customerEmail: 'an.nguyen@email.com',
    pickupAddress: 'Số 1 Lương Ngọc Quyến, Thái Nguyên',
    destination: 'Cầu Giấy, Hà Nội',
    departureTime: '2026-11-05T06:00:00',
    returnTime: '2026-11-05T18:00:00',
    passengerCount: 38,
    requestedSeatCapacity: 45,
    quotedPrice: '7000000',
    confirmedPrice: '7000000',
    status: 'CONFIRMED',
    notes: 'Đoàn công ty, cần xe đúng giờ',
    createdAt: '2026-10-28T09:15:00',
  },
  {
    id: 'bk-002',
    bookingCode: 'BK-202611-02',
    customerName: 'Cty Du Lịch Á Châu',
    customerPhone: '0988 999 000',
    customerEmail: 'booking@achautravel.vn',
    pickupAddress: 'Kim Mã, Hà Nội',
    destination: 'Hạ Long, Quảng Ninh (2N1Đ)',
    departureTime: '2026-11-08T05:00:00',
    passengerCount: 30,
    requestedSeatCapacity: 35,
    quotedPrice: '12500000',
    confirmedPrice: null,
    status: 'PENDING',
    notes: 'Tour Hạ Long 2 ngày 1 đêm, cần tài xế có kinh nghiệm',
    createdAt: '2026-10-31T14:22:00',
  },
  {
    id: 'bk-003',
    bookingCode: 'BK-202611-03',
    customerName: 'Trường THCS Lê Quý Đôn',
    customerPhone: '0903 123 456',
    pickupAddress: '25 Quang Trung, Hoàn Kiếm, Hà Nội',
    destination: 'Khu du lịch Ba Vì, Hà Nội',
    departureTime: '2026-11-10T07:30:00',
    returnTime: '2026-11-10T18:00:00',
    passengerCount: 25,
    requestedSeatCapacity: 29,
    quotedPrice: '4500000',
    confirmedPrice: null,
    status: 'QUOTED',
    notes: 'Học sinh tiểu học, cần xe an toàn',
    createdAt: '2026-11-01T08:00:00',
  },
  {
    id: 'bk-004',
    bookingCode: 'BK-202610-28',
    customerName: 'Phạm Thị Hoa',
    customerPhone: '0934 567 890',
    pickupAddress: 'Ngã tư Sở, Hà Nội',
    destination: 'Chùa Hương, Hà Nam',
    departureTime: '2026-10-25T05:30:00',
    returnTime: '2026-10-25T19:00:00',
    passengerCount: 28,
    requestedSeatCapacity: 29,
    quotedPrice: '3800000',
    confirmedPrice: '3800000',
    status: 'COMPLETED',
    createdAt: '2026-10-20T10:00:00',
  },
  {
    id: 'bk-005',
    bookingCode: 'BK-202610-30',
    customerName: 'Công ty TNHH Xây Dựng Minh Long',
    customerPhone: '0968 234 567',
    pickupAddress: 'Cầu Giấy, Hà Nội',
    destination: 'Nghệ An',
    departureTime: '2026-11-15T04:00:00',
    passengerCount: 40,
    requestedSeatCapacity: 45,
    quotedPrice: '15000000',
    confirmedPrice: null,
    status: 'PENDING',
    notes: 'Đi công trình, cần xuất hóa đơn VAT',
    createdAt: '2026-11-01T16:30:00',
  },
];

// ─── TRIPS ─────────────────────────────────────────────────────────────────────

export type TripStatusType = 'PLANNED' | 'STARTED' | 'ARRIVED_PICKUP' | 'COMPLETED' | 'INCIDENT';

export interface Trip {
  id: string;
  bookingId: string;
  bookingCode: string;
  vehicleId: string;
  vehiclePlate: string;
  driverId: string;
  driverName: string;
  customerName: string;
  route: string;
  plannedStart: string;
  plannedEnd: string;
  actualStart?: string;
  actualEnd?: string;
  distanceKm: number;
  status: TripStatusType;
  passengerCount: number;
  confirmedPrice: number;
}

export const mockTrips: Trip[] = [
  {
    id: 't-001',
    bookingId: 'bk-001',
    bookingCode: 'BK-202611-01',
    vehicleId: 'v-003',
    vehiclePlate: '29B-999.45',
    driverId: 'd-001',
    driverName: 'Trần Văn Bình',
    customerName: 'Nguyễn Văn An',
    route: 'Thái Nguyên → Hà Nội',
    plannedStart: '2026-11-05T06:00:00',
    plannedEnd: '2026-11-05T18:00:00',
    actualStart: '2026-11-05T06:05:00',
    distanceKm: 80,
    status: 'STARTED',
    passengerCount: 38,
    confirmedPrice: 7000000,
  },
  {
    id: 't-002',
    bookingId: 'bk-004',
    bookingCode: 'BK-202610-28',
    vehicleId: 'v-001',
    vehiclePlate: '29B-123.45',
    driverId: 'd-002',
    driverName: 'Lê Văn Hùng',
    customerName: 'Phạm Thị Hoa',
    route: 'Hà Nội → Chùa Hương',
    plannedStart: '2026-10-25T05:30:00',
    plannedEnd: '2026-10-25T19:00:00',
    actualStart: '2026-10-25T05:35:00',
    actualEnd: '2026-10-25T18:50:00',
    distanceKm: 65,
    status: 'COMPLETED',
    passengerCount: 28,
    confirmedPrice: 3800000,
  },
];

// ─── SCHEDULES ─────────────────────────────────────────────────────────────────

export interface ScheduleItem {
  id: string;
  tripId?: string;
  bookingId: string;
  bookingCode: string;
  vehicleId: string;
  vehiclePlate: string;
  vehicleCapacity: number;
  driverId: string;
  driverName: string;
  customerName: string;
  route: string;
  start: string;
  end: string;
  status: BookingStatus;
  confirmedPrice: number;
}

export const mockSchedule: ScheduleItem[] = [
  {
    id: 's-001',
    tripId: 't-001',
    bookingId: 'bk-001',
    bookingCode: 'BK-202611-01',
    vehicleId: 'v-003',
    vehiclePlate: '29B-999.45',
    vehicleCapacity: 45,
    driverId: 'd-001',
    driverName: 'Trần Văn Bình',
    customerName: 'Nguyễn Văn An',
    route: 'Thái Nguyên → Hà Nội',
    start: '2026-11-05T06:00:00',
    end: '2026-11-05T18:00:00',
    status: 'CONFIRMED',
    confirmedPrice: 7000000,
  },
  {
    id: 's-002',
    bookingId: 'bk-003',
    bookingCode: 'BK-202611-03',
    vehicleId: 'v-001',
    vehiclePlate: '29B-123.45',
    vehicleCapacity: 29,
    driverId: 'd-002',
    driverName: 'Lê Văn Hùng',
    customerName: 'Trường THCS Lê Quý Đôn',
    route: 'Hà Nội → Ba Vì',
    start: '2026-11-10T07:30:00',
    end: '2026-11-10T18:00:00',
    status: 'QUOTED',
    confirmedPrice: 4500000,
  },
  {
    id: 's-003',
    bookingId: 'bk-005',
    bookingCode: 'BK-202610-30',
    vehicleId: 'v-003',
    vehiclePlate: '29B-999.45',
    vehicleCapacity: 45,
    driverId: 'd-001',
    driverName: 'Trần Văn Bình',
    customerName: 'Công ty Xây Dựng Minh Long',
    route: 'Hà Nội → Nghệ An',
    start: '2026-11-15T04:00:00',
    end: '2026-11-16T20:00:00',
    status: 'PENDING',
    confirmedPrice: 15000000,
  },
];

// ─── FINANCE ───────────────────────────────────────────────────────────────────

export interface Payment {
  id: string;
  bookingId: string;
  bookingCode: string;
  customerName: string;
  amount: number;
  paymentMethod: 'CASH' | 'BANK_TRANSFER';
  paymentType: 'DEPOSIT' | 'FINAL' | 'FULL';
  paymentDate: string;
  status: 'PAID' | 'PENDING' | 'OVERDUE';
}

export const mockPayments: Payment[] = [
  {
    id: 'pay-001',
    bookingId: 'bk-001',
    bookingCode: 'BK-202611-01',
    customerName: 'Nguyễn Văn An',
    amount: 2000000,
    paymentMethod: 'BANK_TRANSFER',
    paymentType: 'DEPOSIT',
    paymentDate: '2026-10-28',
    status: 'PAID',
  },
  {
    id: 'pay-002',
    bookingId: 'bk-001',
    bookingCode: 'BK-202611-01',
    customerName: 'Nguyễn Văn An',
    amount: 5000000,
    paymentMethod: 'CASH',
    paymentType: 'FINAL',
    paymentDate: '2026-11-05',
    status: 'PENDING',
  },
  {
    id: 'pay-003',
    bookingId: 'bk-004',
    bookingCode: 'BK-202610-28',
    customerName: 'Phạm Thị Hoa',
    amount: 3800000,
    paymentMethod: 'CASH',
    paymentType: 'FULL',
    paymentDate: '2026-10-25',
    status: 'PAID',
  },
  {
    id: 'pay-004',
    bookingId: 'bk-002',
    bookingCode: 'BK-202611-02',
    customerName: 'Cty Du Lịch Á Châu',
    amount: 12500000,
    paymentMethod: 'BANK_TRANSFER',
    paymentType: 'FULL',
    paymentDate: '2026-11-15',
    status: 'PENDING',
  },
];

export interface Expense {
  id: string;
  tripId: string;
  bookingCode: string;
  category: 'FUEL' | 'DRIVER_PAY' | 'TOLL' | 'MEAL' | 'PARKING' | 'MAINTENANCE' | 'OTHER';
  amount: number;
  description: string;
  expenseDate: string;
}

export const mockExpenses: Expense[] = [
  { id: 'exp-001', tripId: 't-001', bookingCode: 'BK-202611-01', category: 'FUEL', amount: 700000, description: 'Xăng dầu cả ngày', expenseDate: '2026-11-05' },
  { id: 'exp-002', tripId: 't-001', bookingCode: 'BK-202611-01', category: 'DRIVER_PAY', amount: 500000, description: 'Lương tài xế Trần Văn Bình', expenseDate: '2026-11-05' },
  { id: 'exp-003', tripId: 't-001', bookingCode: 'BK-202611-01', category: 'TOLL', amount: 100000, description: 'Phí cao tốc Thái Nguyên - HN', expenseDate: '2026-11-05' },
  { id: 'exp-004', tripId: 't-002', bookingCode: 'BK-202610-28', category: 'FUEL', amount: 550000, description: 'Dầu diesel Hà Nội - Chùa Hương', expenseDate: '2026-10-25' },
  { id: 'exp-005', tripId: 't-002', bookingCode: 'BK-202610-28', category: 'DRIVER_PAY', amount: 450000, description: 'Lương tài xế Lê Văn Hùng', expenseDate: '2026-10-25' },
  { id: 'exp-006', tripId: 't-002', bookingCode: 'BK-202610-28', category: 'PARKING', amount: 50000, description: 'Bãi đỗ xe Chùa Hương', expenseDate: '2026-10-25' },
];

// ─── MONTHLY REVENUE (for charts) ──────────────────────────────────────────────

export interface MonthlyRevenue {
  month: string;
  revenue: number;
  expense: number;
  profit: number;
  trips: number;
}

export const mockMonthlyRevenue: MonthlyRevenue[] = [
  { month: 'T6', revenue: 85000000, expense: 58000000, profit: 27000000, trips: 12 },
  { month: 'T7', revenue: 110000000, expense: 72000000, profit: 38000000, trips: 16 },
  { month: 'T8', revenue: 142000000, expense: 95000000, profit: 47000000, trips: 21 },
  { month: 'T9', revenue: 98000000, expense: 65000000, profit: 33000000, trips: 14 },
  { month: 'T10', revenue: 125000000, expense: 81000000, profit: 44000000, trips: 18 },
  { month: 'T11', revenue: 142500000, expense: 94300000, profit: 48200000, trips: 19 },
];

// ─── ROUTES ────────────────────────────────────────────────────────────────────

export interface Route {
  id: string;
  name: string;
  pickup: string;
  destination: string;
  distanceKm: number;
  estimatedHours: number;
  tollFee: number;
  basePrice29: number;
  basePrice35: number;
  basePrice45: number;
  popular: boolean;
}

export const mockRoutes: Route[] = [
  {
    id: 'rt-001',
    name: 'Thái Nguyên → Hà Nội',
    pickup: 'Thái Nguyên',
    destination: 'Hà Nội',
    distanceKm: 80,
    estimatedHours: 2,
    tollFee: 100000,
    basePrice29: 3500000,
    basePrice35: 4500000,
    basePrice45: 6000000,
    popular: true,
  },
  {
    id: 'rt-002',
    name: 'Hà Nội → Hạ Long',
    pickup: 'Hà Nội',
    destination: 'Hạ Long, Quảng Ninh',
    distanceKm: 170,
    estimatedHours: 3,
    tollFee: 200000,
    basePrice29: 6000000,
    basePrice35: 8000000,
    basePrice45: 12000000,
    popular: true,
  },
  {
    id: 'rt-003',
    name: 'Hà Nội → Ba Vì',
    pickup: 'Hà Nội',
    destination: 'Ba Vì, Hà Nội',
    distanceKm: 55,
    estimatedHours: 1.5,
    tollFee: 50000,
    basePrice29: 3000000,
    basePrice35: 4000000,
    basePrice45: 5500000,
    popular: true,
  },
  {
    id: 'rt-004',
    name: 'Hà Nội → Ninh Bình',
    pickup: 'Hà Nội',
    destination: 'Ninh Bình',
    distanceKm: 93,
    estimatedHours: 2,
    tollFee: 120000,
    basePrice29: 4000000,
    basePrice35: 5500000,
    basePrice45: 7500000,
    popular: false,
  },
  {
    id: 'rt-005',
    name: 'Hà Nội → Nghệ An',
    pickup: 'Hà Nội',
    destination: 'Nghệ An',
    distanceKm: 295,
    estimatedHours: 5,
    tollFee: 350000,
    basePrice29: 8000000,
    basePrice35: 10000000,
    basePrice45: 14000000,
    popular: false,
  },
];

// ─── USERS ─────────────────────────────────────────────────────────────────────

export type UserRoleType = 'ADMIN' | 'STAFF' | 'DRIVER' | 'CUSTOMER';

export interface AppUser {
  id: string;
  fullName: string;
  email: string;
  phone: string;
  role: UserRoleType;
  isActive: boolean;
  lastLogin: string;
  createdAt: string;
}

export const mockUsers: AppUser[] = [
  {
    id: 'u-001',
    fullName: 'Admin Quản Trị',
    email: 'admin@aismartbus.vn',
    phone: '0912 000 001',
    role: 'ADMIN',
    isActive: true,
    lastLogin: '2026-11-01T22:00:00',
    createdAt: '2026-01-01',
  },
  {
    id: 'u-002',
    fullName: 'Nguyễn Thị Mai',
    email: 'mai.nt@aismartbus.vn',
    phone: '0988 000 002',
    role: 'STAFF',
    isActive: true,
    lastLogin: '2026-11-01T18:30:00',
    createdAt: '2026-03-15',
  },
  {
    id: 'u-d-001',
    fullName: 'Trần Văn Bình',
    email: 'binh.tv@aismartbus.vn',
    phone: '0912 345 678',
    role: 'DRIVER',
    isActive: true,
    lastLogin: '2026-11-01T05:00:00',
    createdAt: '2026-02-10',
  },
  {
    id: 'u-d-002',
    fullName: 'Lê Văn Hùng',
    email: 'hung.lv@aismartbus.vn',
    phone: '0988 901 234',
    role: 'DRIVER',
    isActive: true,
    lastLogin: '2026-10-31T20:00:00',
    createdAt: '2026-02-10',
  },
  {
    id: 'u-d-003',
    fullName: 'Hoàng Minh Tuấn',
    email: 'tuan.hm@aismartbus.vn',
    phone: '0903 567 890',
    role: 'DRIVER',
    isActive: true,
    lastLogin: '2026-11-01T08:00:00',
    createdAt: '2026-04-01',
  },
  {
    id: 'u-d-004',
    fullName: 'Nguyễn Đức Nam',
    email: 'nam.nd@aismartbus.vn',
    phone: '0977 123 456',
    role: 'DRIVER',
    isActive: false,
    lastLogin: '2026-09-15T12:00:00',
    createdAt: '2026-05-20',
  },
];

// ─── MAINTENANCE RECORDS ────────────────────────────────────────────────────────

export interface MaintenanceRecord {
  id: string;
  vehicleId: string;
  vehiclePlate: string;
  type: string;
  description: string;
  date: string;
  cost: number;
  technician: string;
  nextDueKm?: number;
  nextDueDate?: string;
}

export const mockMaintenance: MaintenanceRecord[] = [
  {
    id: 'm-001',
    vehicleId: 'v-001',
    vehiclePlate: '29B-123.45',
    type: 'Thay dầu máy',
    description: 'Thay dầu 15W-40, lọc dầu, lọc gió',
    date: '2026-09-15',
    cost: 850000,
    technician: 'Xưởng Hoàng Auto',
    nextDueKm: 135000,
    nextDueDate: '2026-12-15',
  },
  {
    id: 'm-002',
    vehicleId: 'v-002',
    vehiclePlate: '29B-888.99',
    type: 'Thay lốp xe',
    description: 'Thay 4 lốp sau, cân chỉnh',
    date: '2026-10-01',
    cost: 4200000,
    technician: 'Xưởng Tiến Thành',
    nextDueKm: 169200,
  },
  {
    id: 'm-003',
    vehicleId: 'v-003',
    vehiclePlate: '29B-999.45',
    type: 'Bảo dưỡng định kỳ 10.000km',
    description: 'Thay dầu, kiểm tra phanh, lọc không khí',
    date: '2026-10-20',
    cost: 1500000,
    technician: 'Đại lý Hyundai',
    nextDueKm: 155000,
    nextDueDate: '2027-01-20',
  },
];

// ─── NOTIFICATIONS ─────────────────────────────────────────────────────────────

export interface Notification {
  id: string;
  type: 'WARNING' | 'INFO' | 'SUCCESS' | 'DANGER';
  title: string;
  message: string;
  timestamp: string;
  read: boolean;
  link?: string;
}

export const mockNotifications: Notification[] = [
  {
    id: 'n-001',
    type: 'WARNING',
    title: 'Bảo dưỡng sắp đến hạn',
    message: '29B-123.45 cần thay dầu tại 135.000 km (còn ~10.500 km)',
    timestamp: '2026-11-01T20:00:00',
    read: false,
    link: '/admin/vehicles',
  },
  {
    id: 'n-002',
    type: 'INFO',
    title: 'Đơn mới từ khách hàng',
    message: 'Cty Du Lịch Á Châu gửi yêu cầu thuê xe 35 chỗ đi Hạ Long',
    timestamp: '2026-10-31T14:22:00',
    read: false,
    link: '/admin/bookings',
  },
  {
    id: 'n-003',
    type: 'DANGER',
    title: 'Hạn bằng lái sắp hết',
    message: 'Nguyễn Đức Nam: bằng lái hết hạn 28/02/2025',
    timestamp: '2026-11-01T08:00:00',
    read: false,
    link: '/admin/drivers',
  },
  {
    id: 'n-004',
    type: 'SUCCESS',
    title: 'Chuyến đi hoàn thành',
    message: 'BK-202610-28 (Phạm Thị Hoa - Chùa Hương) đã hoàn thành',
    timestamp: '2026-10-25T19:00:00',
    read: true,
    link: '/admin/trips',
  },
];

// ─── UTILITY HELPERS ───────────────────────────────────────────────────────────

export const VEHICLE_STATUS_LABELS: Record<string, string> = {
  AVAILABLE: 'Sẵn sàng',
  RESERVED: 'Đã đặt',
  IN_TRIP: 'Đang chạy',
  MAINTENANCE: 'Bảo dưỡng',
  INACTIVE: 'Ngừng HĐ',
};

export const BOOKING_STATUS_LABELS: Record<string, string> = {
  PENDING: 'Chờ xác nhận',
  QUOTED: 'Đã báo giá',
  CONFIRMED: 'Đã chốt',
  ASSIGNED: 'Đã phân xe',
  IN_TRIP: 'Đang chạy',
  COMPLETED: 'Hoàn thành',
  CANCELLED: 'Đã hủy',
};

export const TRIP_STATUS_LABELS: Record<string, string> = {
  PLANNED: 'Đã lên lịch',
  STARTED: 'Đang chạy',
  ARRIVED_PICKUP: 'Đến điểm đón',
  COMPLETED: 'Hoàn thành',
  INCIDENT: 'Sự cố',
};

export const EXPENSE_CATEGORY_LABELS: Record<string, string> = {
  FUEL: 'Nhiên liệu',
  DRIVER_PAY: 'Lương tài xế',
  TOLL: 'Phí cầu đường',
  MEAL: 'Ăn nghỉ',
  PARKING: 'Bến bãi',
  MAINTENANCE: 'Bảo dưỡng',
  OTHER: 'Khác',
};

export const PAYMENT_METHOD_LABELS: Record<string, string> = {
  CASH: 'Tiền mặt',
  BANK_TRANSFER: 'Chuyển khoản',
};

export const LOYALTY_LABELS: Record<string, string> = {
  NEW: 'Khách mới',
  REGULAR: 'Thân thiết',
  VIP: 'VIP',
};
