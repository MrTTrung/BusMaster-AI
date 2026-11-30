import { apiClient } from '@/lib/api-client';
import type { Driver } from '@/types';
import type { PaginatedResponse, PaginationParams } from '@/types/api';

export interface DriverWire {
  id: string;
  user_id: string;
  full_name?: string | null;
  phone?: string | null;
  email?: string | null;
  license_number: string;
  license_class: string;
  license_expiry: string;
  status: string;
  created_at?: string;
  updated_at?: string;
}

export interface DriverCreateInput {
  userId: string;
  fullName?: string;
  phone?: string;
  licenseNumber: string;
  licenseClass: string;
  licenseExpiry: string;
  status?: string;
}

export interface DriverUpdateInput {
  licenseNumber?: string;
  licenseClass?: string;
  licenseExpiry?: string;
  status?: string;
  phone?: string;
}

export interface DriverCreateWire {
  user_id: string;
  license_number: string;
  license_class: string;
  license_expiry: string;
  status?: string;
  phone?: string;
}

export interface DriverUpdateWire {
  license_number?: string;
  license_class?: string;
  license_expiry?: string;
  status?: string;
  phone?: string;
}

export const mapDriver = (wire: DriverWire): Driver => ({
  id: wire.id,
  userId: wire.user_id,
  fullName: wire.full_name || 'Tài xế',
  phone: wire.phone || '',
  licenseNumber: wire.license_number,
  licenseClass: (wire.license_class as 'D' | 'E') || 'D',
  licenseExpiry: wire.license_expiry,
  status: (wire.status as 'ACTIVE' | 'ON_TRIP' | 'OFF_DUTY') || 'ACTIVE',
  completedTripsCount: 0,
});

export const mapDriverCreate = (input: DriverCreateInput): DriverCreateWire => ({
  user_id: input.userId,
  license_number: input.licenseNumber.trim().toUpperCase(),
  license_class: input.licenseClass.trim().toUpperCase(),
  license_expiry: input.licenseExpiry,
  status: input.status || 'ACTIVE',
  phone: input.phone,
});

export const mapDriverUpdate = (input: DriverUpdateInput): DriverUpdateWire => {
  const wire: DriverUpdateWire = {};
  if (input.licenseNumber !== undefined) wire.license_number = input.licenseNumber.trim().toUpperCase();
  if (input.licenseClass !== undefined) wire.license_class = input.licenseClass.trim().toUpperCase();
  if (input.licenseExpiry !== undefined) wire.license_expiry = input.licenseExpiry;
  if (input.status !== undefined) wire.status = input.status;
  if (input.phone !== undefined) wire.phone = input.phone;
  return wire;
};

export const driverService = {
  async getDrivers(params: PaginationParams = {}): Promise<PaginatedResponse<Driver>> {
    const searchParams = new URLSearchParams();
    if (params.skip !== undefined) searchParams.set('skip', String(params.skip));
    if (params.limit !== undefined) searchParams.set('limit', String(params.limit));
    if (params.search) searchParams.set('search', params.search);
    if (params.status) searchParams.set('status', params.status);

    const query = searchParams.toString();
    const path = `/api/v1/drivers${query ? `?${query}` : ''}`;
    const raw = await apiClient.get<PaginatedResponse<DriverWire>>(path);

    return {
      items: (raw.items || []).map(mapDriver),
      total: raw.total ?? 0,
      skip: raw.skip ?? 0,
      limit: raw.limit ?? 100,
    };
  },

  async getDriver(id: string): Promise<Driver> {
    const raw = await apiClient.get<DriverWire>(`/api/v1/drivers/${id}`);
    return mapDriver(raw);
  },

  async createDriver(data: DriverCreateInput): Promise<Driver> {
    const payload = mapDriverCreate(data);
    const raw = await apiClient.post<DriverWire>('/api/v1/drivers', payload);
    return mapDriver(raw);
  },

  async updateDriver(id: string, data: DriverUpdateInput): Promise<Driver> {
    const payload = mapDriverUpdate(data);
    const raw = await apiClient.put<DriverWire>(`/api/v1/drivers/${id}`, payload);
    return mapDriver(raw);
  },

  async updateDriverStatus(id: string, status: string): Promise<Driver> {
    const raw = await apiClient.patch<DriverWire>(`/api/v1/drivers/${id}/status`, { status });
    return mapDriver(raw);
  },
};
