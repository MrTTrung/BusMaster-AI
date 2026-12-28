import { apiClient } from '@/lib/api-client';
import type { PaginatedResponse, PaginationParams } from '@/types/api';
import type { Trip, TripStatus } from '@/types';

// Exactly the values the backend accepts (backend app/services/trip_guard.py
// TRIP_STATUSES). D-10 rules: CANCELLED needs a reason, is reached only from
// PLANNED or INCIDENT, and is final; the order of the others is not enforced.
export const TRIP_STATUSES: readonly TripStatus[] = ['PLANNED', 'STARTED', 'ARRIVED_PICKUP', 'COMPLETED', 'INCIDENT', 'CANCELLED'];
export const NEW_TRIP_STATUSES: readonly TripStatus[] = TRIP_STATUSES.filter(s => s !== 'CANCELLED');
export const nextTripStatuses = (current: string): readonly TripStatus[] =>
  current === 'CANCELLED' ? []
    : current === 'PLANNED' || current === 'INCIDENT' ? TRIP_STATUSES : NEW_TRIP_STATUSES;

// Backend app/schemas/incident.py IncidentType / IncidentCategory literals.
export const INCIDENT_TYPES = ['VEHICLE', 'DRIVER', 'PASSENGER', 'ROUTE', 'OTHER'] as const;
export const INCIDENT_CATEGORIES = ['COLLISION', 'BREAKDOWN', 'SEVERE_TRAFFIC', 'CUSTOMER_LATE', 'OTHER'] as const;
export type IncidentType = (typeof INCIDENT_TYPES)[number];
export type IncidentCategory = (typeof INCIDENT_CATEGORIES)[number];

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
  // UTC ISO instants (convert form input with businessInputToIso).
  actualStart?: string | null;
  actualEnd?: string | null;
  distanceKm?: number | null;
}

// Partial update: only keys present are sent. null clears actual times and
// distance; booking/vehicle/driver cannot be null. Status uses its own endpoint.
export interface TripUpdateInput {
  bookingId?: string;
  vehicleId?: string;
  driverId?: string;
  actualStart?: string | null;
  actualEnd?: string | null;
  distanceKm?: number | null;
}

export interface IncidentReportInput {
  incidentType: IncidentType;
  category: IncidentCategory;
  description: string;
  // Omitted -> the backend records the server time.
  occurredAt?: string;
}

export interface TripStop {
  id: string;
  tripId: string;
  stopOrder: number;
  stopType: string;
  address: string;
  lat: number | null;
  lng: number | null;
  plannedTime: string | null;
}

interface TripStopWire {
  id: string;
  trip_id: string;
  stop_order: number;
  stop_type: string;
  address: string;
  lat?: number | null;
  lng?: number | null;
  planned_time?: string | null;
}

const textOrNull = (value: string | null | undefined): string | null => {
  const trimmed = value?.trim();
  return trimmed ? trimmed : null;
};

// Only fields the API returns; nulls stay null. Route, customer, planned
// times, passengers and price belong to the booking and are not invented here.
export const mapTrip = (wire: TripWire): Trip => ({
  id: wire.id,
  bookingId: wire.booking_id,
  vehicleId: wire.vehicle_id,
  driverId: wire.driver_id,
  vehiclePlate: textOrNull(wire.vehicle_license_plate),
  driverName: textOrNull(wire.driver_name),
  actualStart: wire.actual_start ?? null,
  actualEnd: wire.actual_end ?? null,
  distanceKm: wire.distance_km ?? null,
  status: wire.status,
  createdAt: wire.created_at ?? '',
  updatedAt: wire.updated_at ?? '',
});

const mapStop = (stop: TripStopWire): TripStop => ({
  id: stop.id,
  tripId: stop.trip_id,
  stopOrder: stop.stop_order,
  stopType: stop.stop_type,
  address: stop.address,
  lat: stop.lat ?? null,
  lng: stop.lng ?? null,
  plannedTime: stop.planned_time ?? null,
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
      skip: raw.skip ?? params.skip ?? 0,
      limit: raw.limit ?? params.limit ?? 100,
    };
  },

  async getTrip(id: string): Promise<Trip> {
    const raw = await apiClient.get<TripWire>(`/api/v1/trips/${id}`);
    return mapTrip(raw);
  },

  async createTrip(data: TripCreateInput): Promise<Trip> {
    const payload: Record<string, unknown> = {
      booking_id: data.bookingId,
      vehicle_id: data.vehicleId,
      driver_id: data.driverId,
      status: data.status,
    };
    if (data.actualStart) payload.actual_start = data.actualStart;
    if (data.actualEnd) payload.actual_end = data.actualEnd;
    if (data.distanceKm !== undefined && data.distanceKm !== null) payload.distance_km = Number(data.distanceKm);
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
    if (data.distanceKm !== undefined) payload.distance_km = data.distanceKm === null ? null : Number(data.distanceKm);

    const raw = await apiClient.put<TripWire>(`/api/v1/trips/${id}`, payload);
    return mapTrip(raw);
  },

  async getTripStops(id: string): Promise<TripStop[]> {
    const raw = await apiClient.get<TripStopWire[]>(`/api/v1/trips/${id}/stops`);
    return (raw || []).map(mapStop);
  },

  async updateTripStatus(id: string, status: string, reason?: string): Promise<Trip> {
    const raw = await apiClient.patch<TripWire>(`/api/v1/trips/${id}/status`, reason ? { status, reason } : { status });
    return mapTrip(raw);
  },

  async reportIncident(tripId: string, data: IncidentReportInput): Promise<unknown> {
    const payload: Record<string, unknown> = {
      incident_type: data.incidentType,
      category: data.category,
      description: data.description.trim(),
    };
    if (data.occurredAt) payload.occurred_at = data.occurredAt;
    return apiClient.post(`/api/v1/trips/${tripId}/incidents`, payload);
  },
};
