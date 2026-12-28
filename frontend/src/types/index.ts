/**
 * Domain entity types matching docs/DATABASE.md and docs/API_SPEC.md
 */

export type UserRole = 'ADMIN' | 'STAFF' | 'DRIVER' | 'CUSTOMER';

export type VehicleStatus = 'AVAILABLE' | 'RESERVED' | 'IN_TRIP' | 'MAINTENANCE' | 'INACTIVE';

export type BookingStatus =
  | 'PENDING'    // Customer request created, awaiting staff review
  | 'QUOTED'     // Price quoted, waiting for the customer
  | 'CONFIRMED'  // Price agreed, staff recorded the customer's agreement
  | 'COMPLETED'  // Final: the trip was really run
  | 'REJECTED'   // Final: the operator declined
  | 'CANCELLED'; // Final: called off

// Derived from the booking's trips (never a booking status).
export type BookingOperationalStatus = 'ASSIGNED' | 'IN_TRIP';

export type TripStatus =
  | 'PLANNED'
  | 'STARTED'
  | 'ARRIVED_PICKUP'
  | 'COMPLETED'
  | 'INCIDENT'
  | 'CANCELLED';

export interface Vehicle {
  id: string;
  licensePlate: string;
  vehicleType: string;
  seatCapacity: 29 | 35 | 45 | number;
  brand: string | null;
  manufactureYear: number | null;
  fuelConsumption: number | null; // L/100km; null = not recorded
  status: VehicleStatus;
  registrationExpiry: string | null;
  insuranceExpiry: string | null;
  currentOdometer: number | null; // km; null = not recorded
}

export interface Driver {
  id: string;
  userId: string;
  // Name, phone and email come from the linked user account and may be null.
  fullName: string | null;
  phone: string | null;
  email?: string | null;
  licenseNumber: string;
  // Free string in the API (DriverCreate.license_class, max 10).
  licenseClass: string;
  licenseExpiry: string;
  // Free-form in the API: driver status values are not finalized (DATABASE.md §9).
  status: string;
  createdAt?: string;
  updatedAt?: string;
}

// Mirrors BookingResponse. The API has no booking code: the id is the only
// identifier. Status follows the D-10 state machine enforced by the backend.
export interface Booking {
  id: string;
  customerId: string;
  customerName: string | null;
  customerPhone: string | null;
  customerEmail: string | null;
  pickupAddress: string;
  destination: string;
  departureTime: string;
  returnTime: string | null;
  passengerCount: number;
  requestedSeatCapacity: number;
  // Decimal strings from the API ("1234567.89"); format with formatMoney.
  quotedPrice: string | null;
  confirmedPrice: string | null;
  status: string;
  operationalStatus: BookingOperationalStatus | null;
  // Filled only in the answer to a status change (e.g. money not refunded).
  warnings: string[];
  notes: string | null;
  createdAt: string;
  updatedAt: string;
}

// Mirrors TripResponse. A trip always belongs to one booking (booking_id is
// required); a booking may have several trips. Route, customer, time window
// and price live on the booking, not on the trip.
export interface Trip {
  id: string;
  bookingId: string;
  vehicleId: string;
  driverId: string;
  vehiclePlate: string | null;
  driverName: string | null;
  actualStart: string | null;
  actualEnd: string | null;
  distanceKm: number | null;
  // Backend accepts only TRIP_STATUSES (trip_guard); CANCELLED is final.
  status: string;
  createdAt: string;
  updatedAt: string;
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
