import { apiClient } from '@/lib/api-client';
import type { Booking } from '@/types';
import type { PaginatedResponse, PaginationParams } from '@/types/api';

export interface BookingWire {
  id: string;
  customer_id: string;
  customer_name?: string | null;
  customer_phone?: string | null;
  customer_email?: string | null;
  pickup_address: string;
  destination: string;
  departure_time: string;
  return_time?: string | null;
  passenger_count: number;
  requested_seat_capacity: number;
  // Decimal strings such as "1234567.89" (never floats).
  quoted_price?: string | null;
  confirmed_price?: string | null;
  status: string;
  notes?: string | null;
  created_at?: string;
  updated_at?: string;
}

export interface BookingCreateInput {
  // Required for ADMIN/STAFF; a CUSTOMER caller omits it (backend resolves it).
  customerId?: string;
  pickupAddress: string;
  destination: string;
  // UTC ISO instants (convert form input with businessInputToIso).
  departureTime: string;
  returnTime?: string | null;
  passengerCount: number;
  requestedSeatCapacity: number;
  // Decimal strings, sent as typed so no float rounding reaches the API.
  quotedPrice?: string | null;
  confirmedPrice?: string | null;
  notes?: string | null;
}

// Partial update: only keys present are sent. null clears return time,
// prices and notes; the other fields cannot be null in the API.
export interface BookingUpdateInput {
  pickupAddress?: string;
  destination?: string;
  departureTime?: string;
  returnTime?: string | null;
  passengerCount?: number;
  requestedSeatCapacity?: number;
  // Decimal strings, sent as typed so no float rounding reaches the API.
  quotedPrice?: string | null;
  confirmedPrice?: string | null;
  notes?: string | null;
}

export interface BookingCreateWire {
  customer_id?: string;
  pickup_address: string;
  destination: string;
  departure_time: string;
  return_time?: string;
  passenger_count: number;
  requested_seat_capacity: number;
  quoted_price?: string;
  confirmed_price?: string;
  notes?: string;
}

export interface BookingUpdateWire {
  pickup_address?: string;
  destination?: string;
  departure_time?: string;
  return_time?: string | null;
  passenger_count?: number;
  requested_seat_capacity?: number;
  quoted_price?: string | null;
  confirmed_price?: string | null;
  notes?: string | null;
}

const textOrNull = (value: string | null | undefined): string | null => {
  const trimmed = value?.trim();
  return trimmed ? trimmed : null;
};

// Keeps nulls as nulls: no placeholder names, prices or dates.
export const mapBooking = (wire: BookingWire): Booking => ({
  id: wire.id,
  customerId: wire.customer_id,
  customerName: textOrNull(wire.customer_name),
  customerPhone: textOrNull(wire.customer_phone),
  customerEmail: textOrNull(wire.customer_email),
  pickupAddress: wire.pickup_address,
  destination: wire.destination,
  departureTime: wire.departure_time,
  returnTime: wire.return_time ?? null,
  passengerCount: wire.passenger_count,
  requestedSeatCapacity: wire.requested_seat_capacity,
  quotedPrice: wire.quoted_price ?? null,
  confirmedPrice: wire.confirmed_price ?? null,
  status: wire.status,
  notes: textOrNull(wire.notes),
  createdAt: wire.created_at ?? '',
  updatedAt: wire.updated_at ?? '',
});

// Optional fields are omitted when empty; status is never sent (the backend
// sets the initial status itself).
export const mapBookingCreate = (input: BookingCreateInput): BookingCreateWire => {
  const wire: BookingCreateWire = {
    pickup_address: input.pickupAddress.trim(),
    destination: input.destination.trim(),
    departure_time: input.departureTime,
    passenger_count: Number(input.passengerCount),
    requested_seat_capacity: Number(input.requestedSeatCapacity),
  };
  if (input.customerId) wire.customer_id = input.customerId;
  if (input.returnTime) wire.return_time = input.returnTime;
  if (input.quotedPrice !== undefined && input.quotedPrice !== null) wire.quoted_price = input.quotedPrice;
  if (input.confirmedPrice !== undefined && input.confirmedPrice !== null) wire.confirmed_price = input.confirmedPrice;
  const notes = textOrNull(input.notes);
  if (notes) wire.notes = notes;
  return wire;
};

export const mapBookingUpdate = (input: BookingUpdateInput): BookingUpdateWire => {
  const wire: BookingUpdateWire = {};
  if (input.pickupAddress !== undefined) wire.pickup_address = input.pickupAddress.trim();
  if (input.destination !== undefined) wire.destination = input.destination.trim();
  if (input.departureTime !== undefined) wire.departure_time = input.departureTime;
  if (input.returnTime !== undefined) wire.return_time = input.returnTime || null;
  if (input.passengerCount !== undefined) wire.passenger_count = Number(input.passengerCount);
  if (input.requestedSeatCapacity !== undefined) wire.requested_seat_capacity = Number(input.requestedSeatCapacity);
  if (input.quotedPrice !== undefined) wire.quoted_price = input.quotedPrice;
  if (input.confirmedPrice !== undefined) wire.confirmed_price = input.confirmedPrice;
  if (input.notes !== undefined) wire.notes = textOrNull(input.notes);
  return wire;
};

export const bookingService = {
  async getBookings(params: PaginationParams = {}): Promise<PaginatedResponse<Booking>> {
    const searchParams = new URLSearchParams();
    if (params.skip !== undefined) searchParams.set('skip', String(params.skip));
    if (params.limit !== undefined) searchParams.set('limit', String(params.limit));
    if (params.search) searchParams.set('search', params.search);
    if (params.status) searchParams.set('status', params.status);

    const query = searchParams.toString();
    const path = `/api/v1/bookings${query ? `?${query}` : ''}`;
    const raw = await apiClient.get<PaginatedResponse<BookingWire>>(path);

    return {
      items: (raw.items || []).map(mapBooking),
      total: raw.total ?? 0,
      skip: raw.skip ?? params.skip ?? 0,
      limit: raw.limit ?? params.limit ?? 100,
    };
  },

  async getBooking(id: string): Promise<Booking> {
    const raw = await apiClient.get<BookingWire>(`/api/v1/bookings/${id}`);
    return mapBooking(raw);
  },

  async createBooking(data: BookingCreateInput): Promise<Booking> {
    const payload = mapBookingCreate(data);
    const raw = await apiClient.post<BookingWire>('/api/v1/bookings', payload);
    return mapBooking(raw);
  },

  async updateBooking(id: string, data: BookingUpdateInput): Promise<Booking> {
    const payload = mapBookingUpdate(data);
    const raw = await apiClient.put<BookingWire>(`/api/v1/bookings/${id}`, payload);
    return mapBooking(raw);
  },

  async updateBookingStatus(id: string, status: string): Promise<Booking> {
    const raw = await apiClient.patch<BookingWire>(`/api/v1/bookings/${id}/status`, { status });
    return mapBooking(raw);
  },
};
