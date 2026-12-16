import { apiClient } from '@/lib/api-client';
import type { Vehicle, VehicleStatus } from '@/types';
import type { PaginatedResponse, PaginationParams } from '@/types/api';

// Backend schema (schemas/vehicle.py): only license_plate, vehicle_type and
// seat_capacity are required. Every other field may be null and is kept null
// here: the UI shows "—" instead of inventing a value.
export interface VehicleWire {
  id: string;
  license_plate: string;
  vehicle_type: string;
  seat_capacity: number;
  brand: string | null;
  model?: string | null;
  manufacture_year: number | null;
  fuel_consumption: number | null;
  status: string;
  registration_expiry: string | null;
  insurance_expiry: string | null;
  current_odometer: number | null;
  is_active?: boolean;
  created_at?: string;
  updated_at?: string;
}

export interface VehicleCreateInput {
  licensePlate: string;
  vehicleType: string;
  seatCapacity: number;
  brand?: string | null;
  model?: string | null;
  manufactureYear?: number | null;
  fuelConsumption?: number | null;
  status?: VehicleStatus;
  registrationExpiry?: string | null;
  insuranceExpiry?: string | null;
  currentOdometer?: number | null;
}

export type VehicleUpdateInput = Partial<VehicleCreateInput> & { isActive?: boolean };

export interface VehicleCreateWire {
  license_plate: string;
  vehicle_type: string;
  seat_capacity: number;
  brand: string | null;
  model: string | null;
  manufacture_year: number | null;
  fuel_consumption: number | null;
  status: string;
  registration_expiry: string | null;
  insurance_expiry: string | null;
  current_odometer: number | null;
}

export type VehicleUpdateWire = Partial<VehicleCreateWire> & { is_active?: boolean };

const textOrNull = (value: string | null | undefined): string | null => (value && value.trim() ? value.trim() : null);
const numberOrNull = (value: number | null | undefined): number | null =>
  value === null || value === undefined || Number.isNaN(Number(value)) ? null : Number(value);

export const mapVehicle = (wire: VehicleWire): Vehicle => ({
  id: wire.id,
  licensePlate: wire.license_plate,
  vehicleType: wire.vehicle_type,
  seatCapacity: wire.seat_capacity,
  brand: wire.brand ?? null,
  manufactureYear: wire.manufacture_year ?? null,
  fuelConsumption: wire.fuel_consumption ?? null,
  status: (wire.status as VehicleStatus) || 'AVAILABLE',
  registrationExpiry: wire.registration_expiry ?? null,
  insuranceExpiry: wire.insurance_expiry ?? null,
  currentOdometer: wire.current_odometer ?? null,
});

export const mapVehicleCreate = (input: VehicleCreateInput): VehicleCreateWire => ({
  license_plate: input.licensePlate.trim().toUpperCase(),
  vehicle_type: input.vehicleType.trim(),
  seat_capacity: Number(input.seatCapacity),
  brand: textOrNull(input.brand),
  model: textOrNull(input.model),
  manufacture_year: numberOrNull(input.manufactureYear),
  fuel_consumption: numberOrNull(input.fuelConsumption),
  status: input.status || 'AVAILABLE',
  registration_expiry: textOrNull(input.registrationExpiry),
  insurance_expiry: textOrNull(input.insuranceExpiry),
  current_odometer: numberOrNull(input.currentOdometer),
});

export const mapVehicleUpdate = (input: VehicleUpdateInput): VehicleUpdateWire => {
  const wire: VehicleUpdateWire = {};
  if (input.licensePlate !== undefined) wire.license_plate = input.licensePlate.trim().toUpperCase();
  if (input.vehicleType !== undefined) wire.vehicle_type = input.vehicleType.trim();
  if (input.seatCapacity !== undefined) wire.seat_capacity = Number(input.seatCapacity);
  if (input.brand !== undefined) wire.brand = textOrNull(input.brand);
  if (input.model !== undefined) wire.model = textOrNull(input.model);
  if (input.manufactureYear !== undefined) wire.manufacture_year = numberOrNull(input.manufactureYear);
  if (input.fuelConsumption !== undefined) wire.fuel_consumption = numberOrNull(input.fuelConsumption);
  if (input.status !== undefined) wire.status = input.status;
  if (input.registrationExpiry !== undefined) wire.registration_expiry = textOrNull(input.registrationExpiry);
  if (input.insuranceExpiry !== undefined) wire.insurance_expiry = textOrNull(input.insuranceExpiry);
  if (input.currentOdometer !== undefined) wire.current_odometer = numberOrNull(input.currentOdometer);
  if (input.isActive !== undefined) wire.is_active = input.isActive;
  return wire;
};

export const vehicleService = {
  async getVehicles(params: PaginationParams = {}): Promise<PaginatedResponse<Vehicle>> {
    const searchParams = new URLSearchParams();
    if (params.skip !== undefined) searchParams.set('skip', String(params.skip));
    if (params.limit !== undefined) searchParams.set('limit', String(params.limit));
    if (params.search) searchParams.set('search', params.search);
    if (params.status) searchParams.set('status', params.status);

    const query = searchParams.toString();
    const path = `/api/v1/vehicles/${query ? `?${query}` : ''}`;
    const raw = await apiClient.get<PaginatedResponse<VehicleWire>>(path);

    return {
      items: (raw.items || []).map(mapVehicle),
      total: raw.total ?? 0,
      skip: raw.skip ?? 0,
      limit: raw.limit ?? 100,
    };
  },

  async getVehicle(id: string): Promise<Vehicle> {
    const raw = await apiClient.get<VehicleWire>(`/api/v1/vehicles/${id}`);
    return mapVehicle(raw);
  },

  async createVehicle(data: VehicleCreateInput): Promise<Vehicle> {
    const payload = mapVehicleCreate(data);
    const raw = await apiClient.post<VehicleWire>('/api/v1/vehicles/', payload);
    return mapVehicle(raw);
  },

  async updateVehicle(id: string, data: VehicleUpdateInput): Promise<Vehicle> {
    const payload = mapVehicleUpdate(data);
    const raw = await apiClient.put<VehicleWire>(`/api/v1/vehicles/${id}`, payload);
    return mapVehicle(raw);
  },

  async updateVehicleStatus(id: string, status: string): Promise<Vehicle> {
    const raw = await apiClient.patch<VehicleWire>(`/api/v1/vehicles/${id}/status`, { status });
    return mapVehicle(raw);
  },
};
