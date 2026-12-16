import { apiClient } from '@/lib/api-client';
import type { PaginatedResponse, PaginationParams } from '@/types/api';

/**
 * Schedule as returned by GET/POST/PUT/PATCH /api/v1/schedules.
 * Nulls are kept: no plate, driver name or link is invented.
 * `status` is free text (1–20 chars): the backend has no allowed-value list
 * or transitions; only "CANCELLED" (any case) has a meaning there — such a
 * schedule no longer blocks trip creation (trip_guard).
 */
export interface ScheduleRecord {
  id: string;
  vehicleId: string;
  driverId: string;
  tripId: string | null;
  bookingId: string | null;
  vehicleLicensePlate: string | null;
  driverName: string | null;
  startTime: string;
  endTime: string;
  status: string;
  includeDeadhead: boolean;
  createdAt: string;
  updatedAt: string;
}

/** The one schedule status the backend gives a meaning to (case-insensitive). */
export const NON_OCCUPYING_SCHEDULE_STATUS = 'CANCELLED';

interface ScheduleWire {
  id: string;
  vehicle_id: string;
  driver_id: string;
  trip_id?: string | null;
  booking_id?: string | null;
  vehicle_license_plate?: string | null;
  driver_name?: string | null;
  start_time: string;
  end_time: string;
  status: string;
  include_deadhead: boolean;
  created_at: string;
  updated_at: string;
}

const mapSchedule = (wire: ScheduleWire): ScheduleRecord => ({
  id: wire.id,
  vehicleId: wire.vehicle_id,
  driverId: wire.driver_id,
  tripId: wire.trip_id ?? null,
  bookingId: wire.booking_id ?? null,
  vehicleLicensePlate: wire.vehicle_license_plate ?? null,
  driverName: wire.driver_name ?? null,
  startTime: wire.start_time,
  endTime: wire.end_time,
  status: wire.status,
  includeDeadhead: wire.include_deadhead,
  createdAt: wire.created_at,
  updatedAt: wire.updated_at,
});

/**
 * Query parameters supported by GET /schedules. The backend `date` filter is
 * not exposed: it uses UTC day bounds, which conflicts with D-09
 * (Asia/Ho_Chi_Minh business days).
 */
export interface ScheduleSearchParams extends PaginationParams {
  vehicleId?: string;
  driverId?: string;
  tripId?: string;
}

const queryOf = (params: ScheduleSearchParams) => {
  const search = new URLSearchParams();
  if (params.skip !== undefined) search.set('skip', String(params.skip));
  if (params.limit !== undefined) search.set('limit', String(params.limit));
  if (params.search) search.set('search', params.search);
  if (params.status) search.set('status', params.status);
  if (params.vehicleId) search.set('vehicle_id', params.vehicleId);
  if (params.driverId) search.set('driver_id', params.driverId);
  if (params.tripId) search.set('trip_id', params.tripId);
  const query = search.toString();
  return query ? `?${query}` : '';
};

export interface ScheduleCreateInput {
  vehicleId: string;
  driverId: string;
  tripId?: string | null;
  bookingId?: string | null;
  startTime: string; // UTC ISO
  endTime: string;   // UTC ISO
  status: string;
  includeDeadhead: boolean;
}

/** Partial update: only keys present are sent. null clears trip/booking links. */
export interface ScheduleUpdateInput {
  vehicleId?: string;
  driverId?: string;
  tripId?: string | null;
  bookingId?: string | null;
  startTime?: string;
  endTime?: string;
  includeDeadhead?: boolean;
}

export const scheduleService = {
  async list(params: ScheduleSearchParams = {}): Promise<PaginatedResponse<ScheduleRecord>> {
    const raw = await apiClient.get<PaginatedResponse<ScheduleWire>>(`/api/v1/schedules${queryOf(params)}`);
    return {
      items: (raw.items || []).map(mapSchedule),
      total: raw.total ?? 0,
      skip: raw.skip ?? 0,
      limit: raw.limit ?? params.limit ?? 100,
    };
  },

  async get(id: string): Promise<ScheduleRecord> {
    return mapSchedule(await apiClient.get<ScheduleWire>(`/api/v1/schedules/${id}`));
  },

  async create(input: ScheduleCreateInput): Promise<ScheduleRecord> {
    const payload: Record<string, unknown> = {
      vehicle_id: input.vehicleId,
      driver_id: input.driverId,
      start_time: input.startTime,
      end_time: input.endTime,
      status: input.status.trim(),
      include_deadhead: input.includeDeadhead,
    };
    // Optional links are omitted when not chosen (backend default: null).
    if (input.tripId) payload.trip_id = input.tripId;
    if (input.bookingId) payload.booking_id = input.bookingId;
    return mapSchedule(await apiClient.post<ScheduleWire>('/api/v1/schedules', payload));
  },

  async update(id: string, input: ScheduleUpdateInput): Promise<ScheduleRecord> {
    const payload: Record<string, unknown> = {};
    if (input.vehicleId !== undefined) payload.vehicle_id = input.vehicleId;
    if (input.driverId !== undefined) payload.driver_id = input.driverId;
    if (input.tripId !== undefined) payload.trip_id = input.tripId;
    if (input.bookingId !== undefined) payload.booking_id = input.bookingId;
    if (input.startTime !== undefined) payload.start_time = input.startTime;
    if (input.endTime !== undefined) payload.end_time = input.endTime;
    if (input.includeDeadhead !== undefined) payload.include_deadhead = input.includeDeadhead;
    return mapSchedule(await apiClient.put<ScheduleWire>(`/api/v1/schedules/${id}`, payload));
  },

  async updateStatus(id: string, status: string): Promise<ScheduleRecord> {
    return mapSchedule(await apiClient.patch<ScheduleWire>(`/api/v1/schedules/${id}/status`, { status: status.trim() }));
  },
};
