/**
 * Domain entity types matching docs/DATABASE.md and docs/API_SPEC.md
 */

export type UserRole = 'ADMIN' | 'STAFF' | 'DRIVER' | 'CUSTOMER';

export type VehicleStatus = 'AVAILABLE' | 'RESERVED' | 'IN_TRIP' | 'MAINTENANCE' | 'INACTIVE';

export type BookingStatus =
  | 'PENDING'    // Customer request created, awaiting admin review
  | 'QUOTED'     // Admin quoted, waiting customer confirmation
  | 'CONFIRMED'  // Price locked, customer confirmed
  | 'ASSIGNED'   // Vehicle and driver dispatched
  | 'IN_TRIP'    // Currently running
  | 'COMPLETED'  // Completed and settled
  | 'CANCELLED'; // Cancelled

export type TripStatus =
  | 'PLANNED'
  | 'STARTED'
  | 'ARRIVED_PICKUP'
  | 'COMPLETED'
  | 'INCIDENT';

export interface Vehicle {
  id: string;
  licensePlate: string;
  vehicleType: string;
  seatCapacity: 29 | 35 | 45 | number;
  brand: string;
  manufactureYear: number;
  fuelConsumption: number; // L/100km
  status: VehicleStatus;
  registrationExpiry: string;
  insuranceExpiry: string;
  currentOdometer: number;
}

export interface Driver {
  id: string;
  userId: string;
  fullName: string;
  phone: string;
  licenseNumber: string;
  licenseClass: 'D' | 'E' | string;
  licenseExpiry: string;
  status: 'ACTIVE' | 'ON_TRIP' | 'OFF_DUTY';
  completedTripsCount: number;
}

export interface Booking {
  id: string;
  bookingCode: string;
  customerName: string;
  customerPhone: string;
  customerEmail?: string;
  pickupAddress: string;
  destination: string;
  departureTime: string;
  returnTime?: string;
  passengerCount: number;
  requestedSeatCapacity: number;
  quotedPrice: number;
  confirmedPrice: number | null;
  status: BookingStatus;
  notes?: string;
  createdAt: string;
}

export interface StatMetric {
  title: string;
  value: string | number;
  change?: {
    value: number;
    trend: 'up' | 'down' | 'neutral';
    label: string;
  };
  subtitle?: string;
  variant?: 'default' | 'success' | 'warning' | 'danger' | 'primary';
}

export interface NavItem {
  title: string;
  href: string;
  icon: string;
  badge?: number | string;
  roles?: UserRole[];
}
