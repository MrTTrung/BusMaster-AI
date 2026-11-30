import { apiClient } from '@/lib/api-client';
import type { Vehicle, VehicleStatus } from '@/types';
import type { PaginatedResponse, PaginationParams } from '@/types/api';

export interface VehicleWire {
  id: string;
  license_plate: string;
  vehicle_type: string;
  seat_capacity: number;
  brand: string;
  model?: string | null;
  manufacture_year: number;
  fuel_consumption: number | null;
  status: string;
  registration_expiry: string;
  insurance_expiry: string;
  current_odometer: number | null;
  is_active?: boolean;
  created_at?: string;
  updated_at?: string;
}

export interface VehicleCreateInput {
  licensePlate: string;
  vehicleType: string;
  seatCapacity: number;
  brand: string;
  model?: string;
  manufactureYear: number;
  fuelConsumption?: number;
  status?: VehicleStatus;
  registrationExpiry: string;
  insuranceExpiry: string;
  currentOdometer?: number;
}

export interface VehicleUpdateInput {
  licensePlate?: string;
  vehicleType?: string;
  seatCapacity?: number;
  brand?: string;
  model?: string;
  manufactureYear?: number;
  fuelConsumption?: number;
  status?: VehicleStatus;
  registrationExpiry?: string;
  insuranceExpiry?: string;
  currentOdometer?: number;
  isActive?: boolean;
}

export interface VehicleCreateWire {
  license_plate: string;
  vehicle_type: string;
  seat_capacity: number;
  brand: string;
  model?: string | null;
  manufacture_year: number;
  fuel_consumption?: number | null;
  status?: string;
  registration_expiry: string;
  insurance_expiry: string;
  current_odometer?: number | null;
}

export interface VehicleUpdateWire {
  license_plate?: string;
  vehicle_type?: string;
  seat_capacity?: number;
  brand?: string;
  model?: string | null;
  manufacture_year?: number;
  fuel_consumption?: number | null;
  status?: string;
  registration_expiry?: string;
  insurance_expiry?: string;
  current_odometer?: number | null;
  is_active?: boolean;
}

export const mapVehicle = (wire: VehicleWire): Vehicle => ({
  id: wire.id,
  licensePlate: wire.license_plate,
  vehicleType: wire.vehicle_type,
  seatCapacity: wire.seat_capacity,
  brand: wire.brand,
  manufactureYear: wire.manufacture_year,
  fuelConsumption: wire.fuel_consumption ?? 0,
  status: (wire.status as VehicleStatus) || 'AVAILABLE',
  registrationExpiry: wire.registration_expiry,
  insuranceExpiry: wire.insurance_expiry,
  currentOdometer: wire.current_odometer ?? 0,
});

export const mapVehicleCreate = (input: VehicleCreateInput): VehicleCreateWire => ({
  license_plate: input.licensePlate.trim().toUpperCase(),
  vehicle_type: input.vehicleType,
  seat_capacity: Number(input.seatCapacity),
  brand: input.brand,
  model: input.model || null,
  manufacture_year: Number(input.manufactureYear),
  fuel_consumption: input.fuelConsumption !== undefined ? Number(input.fuelConsumption) : null,
  status: input.status || 'AVAILABLE',
  registration_expiry: input.registrationExpiry,
  insurance_expiry: input.insuranceExpiry,
  current_odometer: input.currentOdometer !== undefined ? Number(input.currentOdometer) : 0,
});

export const mapVehicleUpdate = (input: VehicleUpdateInput): VehicleUpdateWire => {
  const wire: VehicleUpdateWire = {};
  if (input.licensePlate !== undefined) wire.license_plate = input.licensePlate.trim().toUpperCase();
  if (input.vehicleType !== undefined) wire.vehicle_type = input.vehicleType;
  if (input.seatCapacity !== undefined) wire.seat_capacity = Number(input.seatCapacity);
  if (input.brand !== undefined) wire.brand = input.brand;
  if (input.model !== undefined) wire.model = input.model || null;
  if (input.manufactureYear !== undefined) wire.manufacture_year = Number(input.manufactureYear);
  if (input.fuelConsumption !== undefined) wire.fuel_consumption = Number(input.fuelConsumption);
  if (input.status !== undefined) wire.status = input.status;
  if (input.registrationExpiry !== undefined) wire.registration_expiry = input.registrationExpiry;
  if (input.insuranceExpiry !== undefined) wire.insurance_expiry = input.insuranceExpiry;
  if (input.currentOdometer !== undefined) wire.current_odometer = Number(input.currentOdometer);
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
