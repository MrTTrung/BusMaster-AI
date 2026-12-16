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
  // No API provides this yet; only legacy mock data sets it.
  completedTripsCount?: number;
}

// Mirrors BookingResponse. The API has no booking code: the id is the only
// identifier. Status is free-form until D-10 is decided; only "PENDING" (the
// backend's initial status) is confirmed.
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
  notes: string | null;
  createdAt: string;
  updatedAt: string;
  // Legacy mock data only; never derived from API data.
  bookingCode?: string;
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
  // Backend accepts only TRIP_STATUSES (trip_guard); transitions are not enforced.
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
