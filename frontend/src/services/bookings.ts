import { apiClient } from '@/lib/api-client';
import type { Booking, BookingStatus } from '@/types';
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
  quoted_price?: number | null;
  confirmed_price?: number | null;
  status: string;
  notes?: string | null;
  created_at?: string;
  updated_at?: string;
}

export interface BookingCreateInput {
  customerId?: string;
  customerName?: string;
  customerPhone?: string;
  customerEmail?: string;
  pickupAddress: string;
  destination: string;
  departureTime: string;
  returnTime?: string;
  passengerCount: number;
  requestedSeatCapacity: number;
  quotedPrice?: number;
  confirmedPrice?: number;
  notes?: string;
}

export interface BookingUpdateInput {
  pickupAddress?: string;
  destination?: string;
  departureTime?: string;
  returnTime?: string;
  passengerCount?: number;
  requestedSeatCapacity?: number;
  quotedPrice?: number | null;
  confirmedPrice?: number | null;
  notes?: string;
  status?: string;
}

export interface BookingCreateWire {
  customer_id?: string;
  pickup_address: string;
  destination: string;
  departure_time: string;
  return_time?: string | null;
  passenger_count: number;
  requested_seat_capacity: number;
  quoted_price?: number | null;
  confirmed_price?: number | null;
  notes?: string | null;
}

export interface BookingUpdateWire {
  pickup_address?: string;
  destination?: string;
  departure_time?: string;
  return_time?: string | null;
  passenger_count?: number;
  requested_seat_capacity?: number;
  quoted_price?: number | null;
  confirmed_price?: number | null;
  notes?: string | null;
  status?: string;
}

export const mapBooking = (wire: BookingWire): Booking => ({
  id: wire.id,
  bookingCode: wire.id,
  customerName: wire.customer_name || 'Khách vãng lai',
  customerPhone: wire.customer_phone || '',
  customerEmail: wire.customer_email || undefined,
  pickupAddress: wire.pickup_address,
  destination: wire.destination,
  departureTime: wire.departure_time,
  returnTime: wire.return_time || undefined,
  passengerCount: wire.passenger_count,
  requestedSeatCapacity: wire.requested_seat_capacity,
  quotedPrice: wire.quoted_price ?? 0,
  confirmedPrice: wire.confirmed_price ?? null,
  status: (wire.status as BookingStatus) || 'PENDING',
  notes: wire.notes || undefined,
  createdAt: wire.created_at || new Date().toISOString(),
});

export const mapBookingCreate = (input: BookingCreateInput): BookingCreateWire => ({
  customer_id: input.customerId,
  pickup_address: input.pickupAddress.trim(),
  destination: input.destination.trim(),
  departure_time: input.departureTime,
  return_time: input.returnTime || null,
  passenger_count: Number(input.passengerCount),
  requested_seat_capacity: Number(input.requestedSeatCapacity),
  quoted_price: input.quotedPrice !== undefined ? Number(input.quotedPrice) : null,
  confirmed_price: input.confirmedPrice !== undefined ? Number(input.confirmedPrice) : null,
  notes: input.notes ? input.notes.trim() : null,
});

export const mapBookingUpdate = (input: BookingUpdateInput): BookingUpdateWire => {
  const wire: BookingUpdateWire = {};
  if (input.pickupAddress !== undefined) wire.pickup_address = input.pickupAddress.trim();
  if (input.destination !== undefined) wire.destination = input.destination.trim();
  if (input.departureTime !== undefined) wire.departure_time = input.departureTime;
  if (input.returnTime !== undefined) wire.return_time = input.returnTime || null;
  if (input.passengerCount !== undefined) wire.passenger_count = Number(input.passengerCount);
  if (input.requestedSeatCapacity !== undefined) wire.requested_seat_capacity = Number(input.requestedSeatCapacity);
  if (input.quotedPrice !== undefined) wire.quoted_price = input.quotedPrice !== null ? Number(input.quotedPrice) : null;
  if (input.confirmedPrice !== undefined) wire.confirmed_price = input.confirmedPrice !== null ? Number(input.confirmedPrice) : null;
  if (input.notes !== undefined) wire.notes = input.notes ? input.notes.trim() : null;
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
      skip: raw.skip ?? 0,
      limit: raw.limit ?? 100,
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
