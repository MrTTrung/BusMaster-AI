import { apiClient } from '@/lib/api-client';
import type { PaginatedResponse } from '@/types/api';

// User management (TASK 19). ADMIN only; the backend enforces the role.
// New accounts: ADMIN/STAFF/DRIVER (customers register themselves, TASK 21).
// An existing account may be moved to any role, CUSTOMER included, with a reason.
export const ASSIGNABLE_ROLES = ['ADMIN', 'STAFF', 'DRIVER'] as const;
export const ALL_ROLES = ['ADMIN', 'STAFF', 'DRIVER', 'CUSTOMER'] as const;
export type UserRole = (typeof ALL_ROLES)[number];

export const ROLE_LABELS: Record<string, string> = {
  ADMIN: 'Quản trị',
  STAFF: 'Điều hành',
  DRIVER: 'Tài xế',
  CUSTOMER: 'Khách hàng',
};

export interface ManagedUserWire {
  id: string;
  full_name: string;
  email: string;
  phone: string | null;
  role: string;
  is_active: boolean;
  branch_id?: string | null;
  driver_id: string | null;
  customer_id: string | null;
  created_at: string;
  updated_at: string;
}

export interface ManagedUser {
  id: string;
  fullName: string;
  email: string;
  phone: string | null;
  role: string;
  isActive: boolean;
  // SM-A2: branch of a STAFF account (ADMIN sees every branch).
  branchId: string | null;
  driverId: string | null;
  customerId: string | null;
  createdAt: string;
  updatedAt: string;
}

export interface UserListParams {
  skip?: number;
  limit?: number;
  search?: string;
  role?: string;
  isActive?: boolean;
}

export interface UserCreateInput {
  fullName: string;
  email: string;
  phone: string | null;
  role: string;
  password: string;
}

// Partial update: only keys present are sent; phone null clears it.
export interface UserUpdateInput {
  fullName?: string;
  email?: string;
  phone?: string | null;
  role?: string;
  // Required by the backend whenever `role` changes (TASK 21); kept in the audit log.
  roleChangeReason?: string;
}

export const mapUser = (w: ManagedUserWire): ManagedUser => ({
  id: w.id,
  fullName: w.full_name,
  email: w.email,
  phone: w.phone ?? null,
  role: w.role,
  isActive: w.is_active,
  branchId: w.branch_id ?? null,
  driverId: w.driver_id ?? null,
  customerId: w.customer_id ?? null,
  createdAt: w.created_at,
  updatedAt: w.updated_at,
});

export const mapUserUpdate = (input: UserUpdateInput): Record<string, unknown> => {
  const wire: Record<string, unknown> = {};
  if (input.fullName !== undefined) wire.full_name = input.fullName.trim();
  if (input.email !== undefined) wire.email = input.email.trim();
  if (input.phone !== undefined) wire.phone = input.phone?.trim() || null;
  if (input.role !== undefined) wire.role = input.role;
  if (input.roleChangeReason !== undefined) wire.role_change_reason = input.roleChangeReason.trim();
  return wire;
};

export const userService = {
  async getUsers(params: UserListParams = {}): Promise<PaginatedResponse<ManagedUser>> {
    const q = new URLSearchParams();
    if (params.skip !== undefined) q.set('skip', String(params.skip));
    if (params.limit !== undefined) q.set('limit', String(params.limit));
    if (params.search) q.set('search', params.search);
    if (params.role) q.set('role', params.role);
    if (params.isActive !== undefined) q.set('is_active', String(params.isActive));
    const query = q.toString();
    const raw = await apiClient.get<PaginatedResponse<ManagedUserWire>>(`/api/v1/users${query ? `?${query}` : ''}`);
    return {
      items: (raw.items || []).map(mapUser),
      total: raw.total ?? 0,
      skip: raw.skip ?? params.skip ?? 0,
      limit: raw.limit ?? params.limit ?? 50,
    };
  },

  async createUser(input: UserCreateInput): Promise<ManagedUser> {
    const raw = await apiClient.post<ManagedUserWire>('/api/v1/users', {
      full_name: input.fullName.trim(),
      email: input.email.trim(),
      phone: input.phone?.trim() || null,
      role: input.role,
      password: input.password,
    });
    return mapUser(raw);
  },

  async updateUser(id: string, input: UserUpdateInput): Promise<ManagedUser> {
    const raw = await apiClient.put<ManagedUserWire>(`/api/v1/users/${id}`, mapUserUpdate(input));
    return mapUser(raw);
  },

  // SM-A2: ADMIN assigns a STAFF account to a branch; null clears it.
  async setBranch(id: string, branchId: string | null): Promise<ManagedUser> {
    const raw = await apiClient.put<ManagedUserWire>(`/api/v1/users/${id}/branch`, { branch_id: branchId });
    return mapUser(raw);
  },

  async setActive(id: string, isActive: boolean): Promise<ManagedUser> {
    const raw = await apiClient.patch<ManagedUserWire>(`/api/v1/users/${id}/status`, { is_active: isActive });
    return mapUser(raw);
  },
};
