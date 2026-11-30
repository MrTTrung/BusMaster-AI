import { apiClient } from '@/lib/api-client';
import type { PaginatedResponse, PaginationParams } from '@/types/api';

export interface ScheduleRecord {
  id: string;
  vehicleId: string;
  driverId: string;
  tripId?: string | null;
  bookingId?: string | null;
  vehicleLicensePlate?: string | null;
  driverName?: string | null;
  startTime: string;
  endTime: string;
  status: string;
  includeDeadhead: boolean;
}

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
}

const mapSchedule = (wire: ScheduleWire): ScheduleRecord => ({
  id: wire.id,
  vehicleId: wire.vehicle_id,
  driverId: wire.driver_id,
  tripId: wire.trip_id,
  bookingId: wire.booking_id,
  vehicleLicensePlate: wire.vehicle_license_plate,
  driverName: wire.driver_name,
  startTime: wire.start_time,
  endTime: wire.end_time,
  status: wire.status,
  includeDeadhead: wire.include_deadhead,
});

const queryOf = (params: PaginationParams & { vehicleId?: string; driverId?: string }) => {
  const search = new URLSearchParams();
  if (params.skip !== undefined) search.set('skip', String(params.skip));
  if (params.limit !== undefined) search.set('limit', String(params.limit));
  if (params.search) search.set('search', params.search);
  if (params.status) search.set('status', params.status);
  if (params.vehicleId) search.set('vehicle_id', params.vehicleId);
  if (params.driverId) search.set('driver_id', params.driverId);
  const query = search.toString();
  return query ? `?${query}` : '';
};

export const scheduleService = {
  async list(params: PaginationParams & { vehicleId?: string; driverId?: string } = {}): Promise<PaginatedResponse<ScheduleRecord>> {
    const raw = await apiClient.get<PaginatedResponse<ScheduleWire>>(`/api/v1/schedules${queryOf(params)}`);
    return {
      items: (raw.items || []).map(mapSchedule),
      total: raw.total ?? 0,
      skip: raw.skip ?? 0,
      limit: raw.limit ?? 100,
    };
  },

  async get(id: string): Promise<ScheduleRecord> {
    return mapSchedule(await apiClient.get<ScheduleWire>(`/api/v1/schedules/${id}`));
  },

  async create(input: {
    vehicleId: string;
    driverId: string;
    tripId?: string;
    bookingId?: string;
    startTime: string;
    endTime: string;
    status: string;
    includeDeadhead: boolean;
  }): Promise<ScheduleRecord> {
    const raw = await apiClient.post<ScheduleWire>('/api/v1/schedules', {
      vehicle_id: input.vehicleId,
      driver_id: input.driverId,
      trip_id: input.tripId || null,
      booking_id: input.bookingId || null,
      start_time: input.startTime,
      end_time: input.endTime,
      status: input.status.trim(),
      include_deadhead: input.includeDeadhead,
    });
    return mapSchedule(raw);
  },

  async update(id: string, input: {
    vehicleId?: string;
    driverId?: string;
    startTime?: string;
    endTime?: string;
    includeDeadhead?: boolean;
  }): Promise<ScheduleRecord> {
    const payload: Record<string, unknown> = {};
    if (input.vehicleId !== undefined) payload.vehicle_id = input.vehicleId;
    if (input.driverId !== undefined) payload.driver_id = input.driverId;
    if (input.startTime !== undefined) payload.start_time = input.startTime;
    if (input.endTime !== undefined) payload.end_time = input.endTime;
    if (input.includeDeadhead !== undefined) payload.include_deadhead = input.includeDeadhead;
    return mapSchedule(await apiClient.put<ScheduleWire>(`/api/v1/schedules/${id}`, payload));
  },

  async updateStatus(id: string, status: string): Promise<ScheduleRecord> {
    return mapSchedule(await apiClient.patch<ScheduleWire>(`/api/v1/schedules/${id}/status`, { status }));
  },
};
