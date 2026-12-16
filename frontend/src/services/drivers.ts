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
  phone?: string | null;
  licenseNumber: string;
  licenseClass: string;
  licenseExpiry: string;
  // Omitted -> the backend applies its own default.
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

const textOrNull = (value: string | null | undefined): string | null => {
  const trimmed = value?.trim();
  return trimmed ? trimmed : null;
};

// Keeps nulls as nulls: the UI shows "—" instead of a made-up name or phone.
export const mapDriver = (wire: DriverWire): Driver => ({
  id: wire.id,
  userId: wire.user_id,
  fullName: textOrNull(wire.full_name),
  phone: textOrNull(wire.phone),
  email: textOrNull(wire.email),
  licenseNumber: wire.license_number,
  licenseClass: wire.license_class,
  licenseExpiry: wire.license_expiry,
  status: wire.status,
  createdAt: wire.created_at,
  updatedAt: wire.updated_at,
});

export const mapDriverCreate = (input: DriverCreateInput): DriverCreateWire => {
  const wire: DriverCreateWire = {
    user_id: input.userId.trim(),
    license_number: input.licenseNumber.trim().toUpperCase(),
    license_class: input.licenseClass.trim(),
    license_expiry: input.licenseExpiry,
  };
  const status = input.status?.trim();
  if (status) wire.status = status;
  const phone = input.phone?.trim();
  if (phone) wire.phone = phone;
  return wire;
};

export const mapDriverUpdate = (input: DriverUpdateInput): DriverUpdateWire => {
  const wire: DriverUpdateWire = {};
  if (input.licenseNumber !== undefined) wire.license_number = input.licenseNumber.trim().toUpperCase();
  if (input.licenseClass !== undefined) wire.license_class = input.licenseClass.trim();
  if (input.licenseExpiry !== undefined) wire.license_expiry = input.licenseExpiry;
  if (input.status !== undefined) wire.status = input.status.trim();
  if (input.phone !== undefined) wire.phone = input.phone.trim();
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
      skip: raw.skip ?? params.skip ?? 0,
      limit: raw.limit ?? params.limit ?? 100,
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
