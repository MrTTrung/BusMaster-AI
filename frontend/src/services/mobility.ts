import { apiClient } from '@/lib/api-client';
import type { PaginatedResponse } from '@/types/api';

/*
 * Shared Ride (Smart Mobility Phase B), contract §16.2. The backend enforces
 * every role, branch scope and business rule; nothing here decides a seat,
 * a fare or a permission. No company id is ever sent.
 */

const BASE = '/api/v1/mobility';

export type StopStatus = 'PENDING_APPROVAL' | 'APPROVED' | 'INACTIVE';
export type RideTripStatus = 'SCHEDULED' | 'OPEN' | 'IN_PROGRESS' | 'COMPLETED' | 'CANCELLED';
export type RideBookingStatus = 'BOOKED' | 'BOARDED' | 'COMPLETED' | 'CANCELLED' | 'NO_SHOW';

export const STOP_STATUS_LABELS: Record<StopStatus, string> = {
  PENDING_APPROVAL: 'Chờ duyệt',
  APPROVED: 'Đã duyệt',
  INACTIVE: 'Ngừng dùng',
};
export const TRIP_STATUS_LABELS: Record<RideTripStatus, string> = {
  SCHEDULED: 'Đã lên lịch',
  OPEN: 'Đang mở bán',
  IN_PROGRESS: 'Đang chạy',
  COMPLETED: 'Hoàn thành',
  CANCELLED: 'Đã huỷ',
};
export const BOOKING_STATUS_LABELS: Record<RideBookingStatus, string> = {
  BOOKED: 'Đã đặt',
  BOARDED: 'Đã lên xe',
  COMPLETED: 'Đã xuống xe',
  CANCELLED: 'Đã huỷ',
  NO_SHOW: 'Vắng mặt',
};

export interface Stop {
  id: string; branchId: string; code: string; name: string; address: string;
  lat: string | null; lng: string | null; status: StopStatus; approvedAt: string | null;
  /** SM-K-Q1: basis of the approval; null for stops approved before it was recorded. */
  approvalAuthority: string | null; approvalReference: string | null;
  approvalDocumentDate: string | null; approvalNote: string | null;
}
export interface StopApprovalBasis { authority: string; reference: string; documentDate: string; note: string }
export interface RouteStop {
  stopId: string; stopOrder: number; minutesFromStart: number; allowPickup: boolean; allowDropoff: boolean;
  stopCode: string; stopName: string; stopStatus: StopStatus;
}
export interface RideRoute { id: string; branchId: string; code: string; name: string; isActive: boolean; stops: RouteStop[] }
export interface Fare { fromStopId: string; toStopId: string; amountPerSeat: string; isActive: boolean }
export interface TripStop {
  stopId: string; stopOrder: number; plannedTime: string; allowPickup: boolean; allowDropoff: boolean;
  arrivedAt: string | null; departedAt: string | null; stopCode: string; stopName: string;
}
export interface RideTrip {
  id: string; branchId: string; routeId: string; routeCode: string; routeName: string;
  vehicleId: string; vehiclePlate: string; driverId: string; departureTime: string; arrivalTime: string;
  seatCapacity: number; status: RideTripStatus; actualStart: string | null; actualEnd: string | null;
  cancelReason: string | null; stops: TripStop[]; bookedSeatsMax: number;
}
export interface RideBooking {
  id: string; rideTripId: string; customerId: string; pickupStopId: string; dropoffStopId: string;
  pickupName: string; dropoffName: string; pickupTime: string; dropoffTime: string; seats: number;
  seatNumbers: number[]; farePerSeat: string; totalAmount: string; status: RideBookingStatus;
  tripStatus: RideTripStatus; cancelReason: string | null; createdAt: string;
  /** Only for ADMIN/STAFF, when the booking was made without an account. */
  guest?: { bookingCode: string; fullName: string; phone: string; email: string | null; note: string | null } | null;
}
/** What the holder of booking code + phone sees: no personal data. */
export interface GuestBooking {
  bookingCode: string; status: RideBookingStatus; tripStatus: RideTripStatus; operatorName: string; routeName: string;
  departureTime: string; pickupName: string; pickupAddress: string; pickupTime: string; dropoffName: string;
  dropoffAddress: string; dropoffTime: string; seats: number; seatNumbers: number[]; farePerSeat: string; totalAmount: string;
}
export interface GuestBookingInput {
  rideTripId: string; pickupStopId: string; dropoffStopId: string; seats: number;
  fullName: string; phone: string; email: string; note: string; idempotencyKey: string;
}
export interface ManifestEntry {
  bookingId: string; customerName: string; seats: number; seatNumbers: number[]; pickupOrder: number;
  dropoffOrder: number; pickupName: string; dropoffName: string; status: RideBookingStatus;
}
export interface PublicStop { id: string; code: string; name: string; address: string }
export interface PublicTrip {
  rideTripId: string; routeCode: string; routeName: string; status: RideTripStatus; vehicleType: string;
  seatCapacity: number; pickupStopId: string; dropoffStopId: string; pickupTime: string; dropoffTime: string;
  availableSeats: number; farePerSeat: string | null;
}

export type Freshness = 'LIVE' | 'STALE' | 'NO_SIGNAL';
export interface LiveStop { stopOrder: number; stopName: string; plannedTime: string; arrivedAt: string | null; departedAt: string | null; eta: string | null }
export interface LiveTrip {
  rideTripId: string; routeName: string; status: RideTripStatus; freshness: Freshness; locationAgeSeconds: number | null;
  location: { lat: string; lng: string; accuracyM: string | null; recordedAt: string } | null;
  estimateBasis: 'schedule' | 'schedule_with_observed_delay'; delayMinutes: number | null; stops: LiveStop[];
  pickupOrder: number | null; dropoffOrder: number | null;
}

/* eslint-disable @typescript-eslint/no-explicit-any -- wire objects are mapped field by field below */
const stop = (w: any): Stop => ({
  id: w.id, branchId: w.branch_id, code: w.code, name: w.name, address: w.address,
  lat: w.lat ?? null, lng: w.lng ?? null, status: w.status, approvedAt: w.approved_at ?? null,
  approvalAuthority: w.approval_authority ?? null, approvalReference: w.approval_reference ?? null,
  approvalDocumentDate: w.approval_document_date ?? null, approvalNote: w.approval_note ?? null,
});
const route = (w: any): RideRoute => ({
  id: w.id, branchId: w.branch_id, code: w.code, name: w.name, isActive: w.is_active,
  stops: (w.stops || []).map((s: any) => ({
    stopId: s.stop_id, stopOrder: s.stop_order, minutesFromStart: s.minutes_from_start,
    allowPickup: s.allow_pickup, allowDropoff: s.allow_dropoff, stopCode: s.stop_code,
    stopName: s.stop_name, stopStatus: s.stop_status,
  })),
});
const fare = (w: any): Fare => ({
  fromStopId: w.from_stop_id, toStopId: w.to_stop_id, amountPerSeat: String(w.amount_per_seat), isActive: w.is_active,
});
const trip = (w: any): RideTrip => ({
  id: w.id, branchId: w.branch_id, routeId: w.route_id, routeCode: w.route_code, routeName: w.route_name,
  vehicleId: w.vehicle_id, vehiclePlate: w.vehicle_plate, driverId: w.driver_id,
  departureTime: w.departure_time, arrivalTime: w.arrival_time, seatCapacity: w.seat_capacity,
  status: w.status, actualStart: w.actual_start ?? null, actualEnd: w.actual_end ?? null,
  cancelReason: w.cancel_reason ?? null, bookedSeatsMax: w.booked_seats_max ?? 0,
  stops: (w.stops || []).map((s: any) => ({
    stopId: s.stop_id, stopOrder: s.stop_order, plannedTime: s.planned_time, allowPickup: s.allow_pickup,
    allowDropoff: s.allow_dropoff, arrivedAt: s.arrived_at ?? null, departedAt: s.departed_at ?? null,
    stopCode: s.stop_code, stopName: s.stop_name,
  })),
});
const booking = (w: any): RideBooking => ({
  id: w.id, rideTripId: w.ride_trip_id, customerId: w.customer_id, pickupStopId: w.pickup_stop_id,
  dropoffStopId: w.dropoff_stop_id, pickupName: w.pickup_name, dropoffName: w.dropoff_name,
  pickupTime: w.pickup_time, dropoffTime: w.dropoff_time, seats: w.seats, seatNumbers: w.seat_numbers || [],
  farePerSeat: String(w.fare_per_seat), totalAmount: String(w.total_amount), status: w.status,
  tripStatus: w.trip_status, cancelReason: w.cancel_reason ?? null, createdAt: w.created_at,
  guest: w.guest ? { bookingCode: w.guest.booking_code, fullName: w.guest.full_name, phone: w.guest.phone,
    email: w.guest.email ?? null, note: w.guest.note ?? null } : null,
});
const guestBooking = (w: any): GuestBooking => ({
  bookingCode: w.booking_code, status: w.status, tripStatus: w.trip_status, operatorName: w.operator_name,
  routeName: w.route_name, departureTime: w.departure_time, pickupName: w.pickup_name, pickupAddress: w.pickup_address,
  pickupTime: w.pickup_time, dropoffName: w.dropoff_name, dropoffAddress: w.dropoff_address, dropoffTime: w.dropoff_time,
  seats: w.seats, seatNumbers: w.seat_numbers || [], farePerSeat: String(w.fare_per_seat), totalAmount: String(w.total_amount),
});
const manifestEntry = (w: any): ManifestEntry => ({
  bookingId: w.booking_id, customerName: w.customer_name, seats: w.seats, seatNumbers: w.seat_numbers || [],
  pickupOrder: w.pickup_order, dropoffOrder: w.dropoff_order, pickupName: w.pickup_name,
  dropoffName: w.dropoff_name, status: w.status,
});
const publicTrip = (w: any): PublicTrip => ({
  rideTripId: w.ride_trip_id, routeCode: w.route_code, routeName: w.route_name, status: w.status,
  vehicleType: w.vehicle_type, seatCapacity: w.seat_capacity, pickupStopId: w.pickup_stop_id,
  dropoffStopId: w.dropoff_stop_id, pickupTime: w.pickup_time, dropoffTime: w.dropoff_time,
  availableSeats: w.available_seats, farePerSeat: w.fare_per_seat == null ? null : String(w.fare_per_seat),
});
const liveTrip = (w: any): LiveTrip => ({
  rideTripId: w.ride_trip_id, routeName: w.route_name, status: w.status, freshness: w.freshness,
  locationAgeSeconds: w.location_age_seconds ?? null,
  location: w.location ? { lat: String(w.location.lat), lng: String(w.location.lng),
    accuracyM: w.location.accuracy_m == null ? null : String(w.location.accuracy_m), recordedAt: w.location.recorded_at } : null,
  estimateBasis: w.estimate_basis, delayMinutes: w.delay_minutes ?? null,
  stops: (w.stops || []).map((s: any) => ({ stopOrder: s.stop_order, stopName: s.stop_name, plannedTime: s.planned_time,
    arrivedAt: s.arrived_at ?? null, departedAt: s.departed_at ?? null, eta: s.eta ?? null })),
  pickupOrder: w.pickup_order ?? null, dropoffOrder: w.dropoff_order ?? null,
});
const page = <T,>(raw: any, map: (w: any) => T): PaginatedResponse<T> => ({
  items: (raw.items || []).map(map), total: raw.total ?? 0, skip: raw.skip ?? 0, limit: raw.limit ?? 0,
});
/* eslint-enable @typescript-eslint/no-explicit-any */

const qs = (params: Record<string, string | number | boolean | undefined | null>) => {
  const q = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) if (v !== undefined && v !== null && v !== '') q.set(k, String(v));
  const s = q.toString();
  return s ? `?${s}` : '';
};
const id = encodeURIComponent;

export interface StopInput { code: string; name: string; address: string; lat?: string; lng?: string; branchId?: string }
export interface RouteStopInput { stopId: string; minutesFromStart: number }
export interface TripInput { routeId: string; vehicleId: string; driverId: string; departureTime: string; seatCapacity?: number }

// Mirrors backend rules so the user sees the problem before sending.
export const CODE_PATTERN = /^[A-Za-z0-9][A-Za-z0-9_-]{0,49}$/;

export const validateRouteStops = (stops: RouteStopInput[]): string | null => {
  if (stops.length < 2) return 'Tuyến cần ít nhất 2 điểm dừng.';
  if (new Set(stops.map((s) => s.stopId)).size !== stops.length) return 'Một điểm dừng chỉ xuất hiện một lần trên tuyến.';
  if (stops[0].minutesFromStart !== 0) return 'Điểm đầu tiên có thời gian 0 phút.';
  for (let i = 1; i < stops.length; i += 1) {
    if (!(stops[i].minutesFromStart > stops[i - 1].minutesFromStart)) return 'Thời gian các điểm phải tăng dần.';
  }
  return null;
};

export const mobilityService = {
  // stops
  async listStops(params: { status?: StopStatus; search?: string } = {}) {
    return page(await apiClient.get(`${BASE}/stops${qs({ ...params, limit: 500 })}`), stop);
  },
  async createStop(input: StopInput) {
    return stop(await apiClient.post(`${BASE}/stops`, {
      code: input.code.trim(), name: input.name.trim(), address: input.address.trim(),
      lat: input.lat?.trim() || null, lng: input.lng?.trim() || null,
      ...(input.branchId ? { branch_id: input.branchId } : {}),
    }));
  },
  async deactivateStop(stopId: string) {
    return stop(await apiClient.patch(`${BASE}/stops/${id(stopId)}/status`, { status: 'INACTIVE' }));
  },
  /** SM-K-Q1: approval needs the authority and the reference; date and note are optional. */
  async approveStop(stopId: string, basis: StopApprovalBasis) {
    return stop(await apiClient.patch(`${BASE}/stops/${id(stopId)}/status`, {
      status: 'APPROVED', approval_authority: basis.authority.trim(), approval_reference: basis.reference.trim(),
      approval_document_date: basis.documentDate || null, approval_note: basis.note.trim() || null,
    }));
  },
  // routes and fares
  async listRoutes() {
    return page(await apiClient.get(`${BASE}/routes${qs({ limit: 200 })}`), route);
  },
  async createRoute(input: { code: string; name: string; stops: RouteStopInput[] }) {
    return route(await apiClient.post(`${BASE}/routes`, {
      code: input.code.trim(), name: input.name.trim(),
      stops: input.stops.map((s) => ({ stop_id: s.stopId, minutes_from_start: s.minutesFromStart })),
    }));
  },
  async setRouteActive(routeId: string, isActive: boolean) {
    return route(await apiClient.patch(`${BASE}/routes/${id(routeId)}`, { is_active: isActive }));
  },
  async listFares(routeId: string) {
    return ((await apiClient.get(`${BASE}/routes/${id(routeId)}/fares`)) as unknown[]).map(fare);
  },
  async replaceFares(routeId: string, fares: Fare[]) {
    const body = { fares: fares.map((f) => ({
      from_stop_id: f.fromStopId, to_stop_id: f.toStopId, amount_per_seat: f.amountPerSeat, is_active: f.isActive,
    })) };
    return ((await apiClient.put(`${BASE}/routes/${id(routeId)}/fares`, body)) as unknown[]).map(fare);
  },
  // trips
  async listTrips(params: { status?: RideTripStatus; limit?: number } = {}) {
    return page(await apiClient.get(`${BASE}/trips${qs({ ...params, limit: params.limit ?? 200 })}`), trip);
  },
  async createTrip(input: TripInput) {
    return trip(await apiClient.post(`${BASE}/trips`, {
      route_id: input.routeId, vehicle_id: input.vehicleId, driver_id: input.driverId,
      departure_time: input.departureTime, ...(input.seatCapacity ? { seat_capacity: input.seatCapacity } : {}),
    }));
  },
  async openTrip(tripId: string) { return trip(await apiClient.post(`${BASE}/trips/${id(tripId)}/open`, {})); },
  async cancelTrip(tripId: string, reason: string) {
    return trip(await apiClient.post(`${BASE}/trips/${id(tripId)}/cancel`, { reason: reason.trim() }));
  },
  async tripBookings(tripId: string) {
    return ((await apiClient.get(`${BASE}/trips/${id(tripId)}/bookings`)) as unknown[]).map(booking);
  },
  // bookings
  async createBooking(input: { rideTripId: string; pickupStopId: string; dropoffStopId: string; seats: number }) {
    return booking(await apiClient.post(`${BASE}/bookings`, {
      ride_trip_id: input.rideTripId, pickup_stop_id: input.pickupStopId,
      dropoff_stop_id: input.dropoffStopId, seats: input.seats,
    }));
  },
  async myBookings() { return page(await apiClient.get(`${BASE}/bookings${qs({ limit: 200 })}`), booking); },
  // staff: every booking in scope (branch-limited for STAFF by the backend)
  async listBookings(params: { status?: RideBookingStatus | ''; skip?: number; limit?: number } = {}) {
    return page(await apiClient.get(`${BASE}/bookings${qs({ status: params.status || undefined, skip: params.skip ?? 0, limit: params.limit ?? 20 })}`), booking);
  },
  async cancelBooking(bookingId: string, reason?: string) {
    return booking(await apiClient.post(`${BASE}/bookings/${id(bookingId)}/cancel`, reason?.trim() ? { reason: reason.trim() } : {}));
  },
  // driver
  async driverTrips(includeFinished = false) {
    return ((await apiClient.get(`${BASE}/driver/trips${qs({ include_finished: includeFinished })}`)) as unknown[]).map(trip);
  },
  async driverTrip(tripId: string) {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const raw = (await apiClient.get(`${BASE}/driver/trips/${id(tripId)}`)) as any;
    return { trip: trip(raw.trip), manifest: (raw.manifest || []).map(manifestEntry) as ManifestEntry[] };
  },
  async driverTripAction(tripId: string, action: 'start' | 'complete') {
    return trip(await apiClient.post(`${BASE}/driver/trips/${id(tripId)}/${action}`, {}));
  },
  async driverBookingAction(bookingId: string, action: 'board' | 'alight' | 'no-show') {
    return booking(await apiClient.post(`${BASE}/driver/bookings/${id(bookingId)}/${action}`, {}));
  },
  // live trip (Phase C)
  async reportLocation(tripId: string, position: { lat: number; lng: number; accuracyM?: number | null; recordedAt: string }) {
    return apiClient.post(`${BASE}/driver/trips/${id(tripId)}/locations`, {
      lat: position.lat.toFixed(6), lng: position.lng.toFixed(6),
      accuracy_m: position.accuracyM == null ? null : Math.round(position.accuracyM * 10) / 10,
      recorded_at: position.recordedAt,
    });
  },
  async stopEvent(tripId: string, stopOrder: number, event: 'arrive' | 'depart') {
    return trip(await apiClient.post(`${BASE}/driver/trips/${id(tripId)}/stops/${stopOrder}/${event}`, {}));
  },
  async bookingLive(bookingId: string) { return liveTrip(await apiClient.get(`${BASE}/bookings/${id(bookingId)}/live`)); },
  async tripLive(tripId: string) { return liveTrip(await apiClient.get(`${BASE}/trips/${id(tripId)}/live`)); },
  // company setting
  async getSettings() {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const raw = (await apiClient.get(`${BASE}/settings`)) as any;
    return { cancelCutoffMinutes: (raw.ride_customer_cancel_cutoff_minutes ?? null) as number | null };
  },
  async updateSettings(cancelCutoffMinutes: number | null) {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const raw = (await apiClient.put(`${BASE}/settings`, { ride_customer_cancel_cutoff_minutes: cancelCutoffMinutes })) as any;
    return { cancelCutoffMinutes: (raw.ride_customer_cancel_cutoff_minutes ?? null) as number | null };
  },
  // public
  async publicStops(): Promise<PublicStop[]> {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    return ((await apiClient.get(`${BASE}/public/stops`)) as any[]).map((s) => ({ id: s.id, code: s.code, name: s.name, address: s.address }));
  },
  async searchTrips(params: { fromStopId: string; toStopId: string; on?: string }) {
    const raw = await apiClient.get(`${BASE}/public/trips${qs({ from_stop_id: params.fromStopId, to_stop_id: params.toStopId, on: params.on })}`);
    return (raw as unknown[]).map(publicTrip);
  },
  /** Books without an account; the same idempotencyKey never makes a second booking. */
  async guestBook(input: GuestBookingInput): Promise<GuestBooking> {
    return guestBooking(await apiClient.post(`${BASE}/public/bookings`, {
      ride_trip_id: input.rideTripId, pickup_stop_id: input.pickupStopId, dropoff_stop_id: input.dropoffStopId, seats: input.seats,
      full_name: input.fullName, phone: input.phone, email: input.email || null, note: input.note || null,
      idempotency_key: input.idempotencyKey,
    }));
  },
  async guestLookup(bookingCode: string, phone: string): Promise<GuestBooking> {
    return guestBooking(await apiClient.post(`${BASE}/public/bookings/lookup`, { booking_code: bookingCode, phone }));
  },
};

export const formatVnd = (amount: string | null) =>
  amount == null ? '—' : `${Number(amount).toLocaleString('vi-VN', { maximumFractionDigits: 0 })} ₫`;

export const formatTime = (iso: string) =>
  new Date(iso).toLocaleString('vi-VN', { hour: '2-digit', minute: '2-digit', day: '2-digit', month: '2-digit', timeZone: 'Asia/Ho_Chi_Minh' });
