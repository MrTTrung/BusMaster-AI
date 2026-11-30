import { apiClient } from '@/lib/api-client';
import type { PaginatedResponse } from '@/types/api';

export interface IncidentRecord {
  id: string;
  incidentType: string;
  category: string;
  description: string;
  occurredAt: string;
  vehicleId?: string | null;
  driverId?: string | null;
  tripId?: string | null;
  scheduleId?: string | null;
}

export interface MaintenanceRecord {
  id: string;
  vehicleId: string;
  maintenanceType: string;
  startDate: string;
  endDate: string;
  odometer?: string | null;
  cost?: string | null;
  description?: string | null;
  nextDueDate?: string | null;
}

const text = (value: unknown): string => (value === null || value === undefined ? '' : String(value));

export const incidentService = {
  async list(): Promise<PaginatedResponse<IncidentRecord>> {
    const raw = await apiClient.get<PaginatedResponse<Record<string, unknown>>>('/api/v1/incidents?limit=100');
    return {
      items: (raw.items || []).map((item) => ({
        id: text(item.id),
        incidentType: text(item.incident_type),
        category: text(item.category),
        description: text(item.description),
        occurredAt: text(item.occurred_at),
        vehicleId: item.vehicle_id ? text(item.vehicle_id) : null,
        driverId: item.driver_id ? text(item.driver_id) : null,
        tripId: item.trip_id ? text(item.trip_id) : null,
        scheduleId: item.schedule_id ? text(item.schedule_id) : null,
      })),
      total: raw.total ?? 0,
      skip: raw.skip ?? 0,
      limit: raw.limit ?? 100,
    };
  },
  async create(input: {
    incidentType: string;
    category: string;
    description: string;
    occurredAt?: string;
    vehicleId?: string;
    driverId?: string;
    tripId?: string;
    scheduleId?: string;
  }): Promise<void> {
    await apiClient.post('/api/v1/incidents', {
      incident_type: input.incidentType,
      category: input.category,
      description: input.description,
      occurred_at: input.occurredAt || null,
      vehicle_id: input.vehicleId || null,
      driver_id: input.driverId || null,
      trip_id: input.tripId || null,
      schedule_id: input.scheduleId || null,
    });
  },
  async update(id: string, description: string): Promise<void> {
    await apiClient.put(`/api/v1/incidents/${id}`, { description });
  },
};

export const maintenanceService = {
  async list(vehicleId?: string): Promise<PaginatedResponse<MaintenanceRecord>> {
    const query = vehicleId ? `?limit=100&vehicle_id=${vehicleId}` : '?limit=100';
    const raw = await apiClient.get<PaginatedResponse<Record<string, unknown>>>(`/api/v1/maintenance${query}`);
    return {
      items: (raw.items || []).map((item) => ({
        id: text(item.id),
        vehicleId: text(item.vehicle_id),
        maintenanceType: text(item.maintenance_type),
        startDate: text(item.start_date),
        endDate: text(item.end_date),
        odometer: item.odometer === null || item.odometer === undefined ? null : text(item.odometer),
        cost: item.cost === null || item.cost === undefined ? null : text(item.cost),
        description: item.description ? text(item.description) : null,
        nextDueDate: item.next_due_date ? text(item.next_due_date) : null,
      })),
      total: raw.total ?? 0,
      skip: raw.skip ?? 0,
      limit: raw.limit ?? 100,
    };
  },
  async create(vehicleId: string, input: {
    maintenanceType: string;
    startDate: string;
    endDate: string;
    cost?: string;
    description?: string;
  }): Promise<void> {
    await apiClient.post(`/api/v1/vehicles/${vehicleId}/maintenance`, {
      maintenance_type: input.maintenanceType,
      start_date: input.startDate,
      end_date: input.endDate,
      cost: input.cost || null,
      description: input.description || null,
    });
  },
  async update(id: string, input: { description?: string; endDate?: string }): Promise<void> {
    const payload: Record<string, unknown> = {};
    if (input.description !== undefined) payload.description = input.description;
    if (input.endDate !== undefined) payload.end_date = input.endDate;
    await apiClient.put(`/api/v1/maintenance/${id}`, payload);
  },
};
