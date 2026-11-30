import { apiClient } from '@/lib/api-client';
import type { PaginatedResponse, PaginationParams } from '@/types/api';
import type { Trip, TripStatusType } from '@/lib/mock-data';

export interface TripWire {
  id: string;
  booking_id: string;
  vehicle_id: string;
  driver_id: string;
  vehicle_license_plate?: string | null;
  driver_name?: string | null;
  actual_start?: string | null;
  actual_end?: string | null;
  distance_km?: number | null;
  status: string;
  created_at?: string;
  updated_at?: string;
}

export interface TripSearchParams extends PaginationParams {
  bookingId?: string;
  vehicleId?: string;
  driverId?: string;
}

export interface TripCreateInput {
  bookingId: string;
  vehicleId: string;
  driverId: string;
  status: string;
  actualStart?: string;
  actualEnd?: string;
  distanceKm?: number;
}

export interface TripUpdateInput {
  bookingId?: string;
  vehicleId?: string;
  driverId?: string;
  status?: string;
  actualStart?: string;
  actualEnd?: string;
  distanceKm?: number;
}

export interface IncidentReportInput {
  incidentType: 'VEHICLE' | 'DRIVER' | 'PASSENGER' | 'ROUTE' | 'OTHER';
  category: 'COLLISION' | 'BREAKDOWN' | 'SEVERE_TRAFFIC' | 'CUSTOMER_LATE' | 'OTHER';
  description: string;
  occurredAt?: string;
}

export interface TripStop {
  id: string;
  tripId: string;
  stopOrder: number;
  stopType: string;
  address: string;
  lat?: number | null;
  lng?: number | null;
  plannedTime?: string | null;
}

export const mapTrip = (wire: TripWire): Trip => ({
  id: wire.id,
  bookingId: wire.booking_id,
  bookingCode: wire.booking_id,
  vehicleId: wire.vehicle_id,
  vehiclePlate: wire.vehicle_license_plate || '',
  driverId: wire.driver_id,
  driverName: wire.driver_name || '',
  customerName: '',
  route: '',
  plannedStart: '',
  plannedEnd: '',
  actualStart: wire.actual_start || undefined,
  actualEnd: wire.actual_end || undefined,
  distanceKm: wire.distance_km ?? 0,
  status: (wire.status as TripStatusType) || 'PLANNED',
  passengerCount: 0,
  confirmedPrice: 0,
});

export const tripService = {
  async getTrips(params: TripSearchParams = {}): Promise<PaginatedResponse<Trip>> {
    const searchParams = new URLSearchParams();
    if (params.skip !== undefined) searchParams.set('skip', String(params.skip));
    if (params.limit !== undefined) searchParams.set('limit', String(params.limit));
    if (params.search) searchParams.set('search', params.search);
    if (params.status) searchParams.set('status', params.status);
    if (params.bookingId) searchParams.set('booking_id', params.bookingId);
    if (params.vehicleId) searchParams.set('vehicle_id', params.vehicleId);
    if (params.driverId) searchParams.set('driver_id', params.driverId);

    const query = searchParams.toString();
    const path = `/api/v1/trips${query ? `?${query}` : ''}`;
    const raw = await apiClient.get<PaginatedResponse<TripWire>>(path);

    return {
      items: (raw.items || []).map(mapTrip),
      total: raw.total ?? 0,
      skip: raw.skip ?? 0,
      limit: raw.limit ?? 100,
    };
  },

  async getTrip(id: string): Promise<Trip> {
    const raw = await apiClient.get<TripWire>(`/api/v1/trips/${id}`);
    return mapTrip(raw);
  },

  async createTrip(data: TripCreateInput): Promise<Trip> {
    const payload = {
      booking_id: data.bookingId,
      vehicle_id: data.vehicleId,
      driver_id: data.driverId,
      status: data.status,
      actual_start: data.actualStart || null,
      actual_end: data.actualEnd || null,
      distance_km: data.distanceKm !== undefined ? Number(data.distanceKm) : null,
    };
    const raw = await apiClient.post<TripWire>('/api/v1/trips', payload);
    return mapTrip(raw);
  },

  async updateTrip(id: string, data: TripUpdateInput): Promise<Trip> {
    const payload: Record<string, unknown> = {};
    if (data.bookingId !== undefined) payload.booking_id = data.bookingId;
    if (data.vehicleId !== undefined) payload.vehicle_id = data.vehicleId;
    if (data.driverId !== undefined) payload.driver_id = data.driverId;
    if (data.actualStart !== undefined) payload.actual_start = data.actualStart;
    if (data.actualEnd !== undefined) payload.actual_end = data.actualEnd;
    if (data.distanceKm !== undefined) payload.distance_km = Number(data.distanceKm);

    const raw = await apiClient.put<TripWire>(`/api/v1/trips/${id}`, payload);
    return mapTrip(raw);
  },

  async getTripStops(id: string): Promise<TripStop[]> {
    const raw = await apiClient.get<Array<{
      id: string;
      trip_id: string;
      stop_order: number;
      stop_type: string;
      address: string;
      lat?: number | null;
      lng?: number | null;
      planned_time?: string | null;
    }>>(`/api/v1/trips/${id}/stops`);
    return (raw || []).map((stop) => ({
      id: stop.id,
      tripId: stop.trip_id,
      stopOrder: stop.stop_order,
      stopType: stop.stop_type,
      address: stop.address,
      lat: stop.lat,
      lng: stop.lng,
      plannedTime: stop.planned_time,
    }));
  },

  async updateTripStatus(id: string, status: string): Promise<Trip> {
    const raw = await apiClient.patch<TripWire>(`/api/v1/trips/${id}/status`, { status });
    return mapTrip(raw);
  },

  async reportIncident(tripId: string, data: IncidentReportInput): Promise<unknown> {
    const payload = {
      incident_type: data.incidentType,
      category: data.category,
      description: data.description.trim(),
      occurred_at: data.occurredAt || new Date().toISOString(),
    };
    return apiClient.post(`/api/v1/trips/${tripId}/incidents`, payload);
  },
};
