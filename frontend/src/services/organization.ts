import { apiClient } from '@/lib/api-client';
import type { PaginatedResponse } from '@/types/api';

/*
 * Current organization and its branches (enterprise Q-01). The backend always
 * answers for the signed-in account's own organization; no organization id is
 * ever sent from here.
 */

export interface Organization {
  id: string;
  code: string;
  name: string;
  isActive: boolean;
}

export interface Branch {
  id: string;
  code: string;
  name: string;
  address: string | null;
  phone: string | null;
  isActive: boolean;
  updatedAt: string;
}

interface OrganizationWire {
  id: string;
  code: string;
  name: string;
  is_active: boolean;
}

interface BranchWire {
  id: string;
  code: string;
  name: string;
  address: string | null;
  phone: string | null;
  is_active: boolean;
  updated_at: string;
}

export interface BranchInput {
  code: string;
  name: string;
  address?: string;
  phone?: string;
}

export interface BranchChanges {
  name?: string;
  address?: string | null;
  phone?: string | null;
  isActive?: boolean;
}

// Mirrors the backend rules (schemas/organization.py).
export const BRANCH_CODE_PATTERN = /^[A-Za-z0-9][A-Za-z0-9_-]{0,49}$/;

export const validateBranch = (input: BranchInput): Partial<Record<keyof BranchInput, string>> => {
  const errors: Partial<Record<keyof BranchInput, string>> = {};
  const code = input.code.trim();
  if (!code) errors.code = 'Nhập mã chi nhánh.';
  else if (!BRANCH_CODE_PATTERN.test(code)) errors.code = 'Mã chỉ gồm chữ, số, "-" hoặc "_", tối đa 50 ký tự.';
  const name = input.name.trim();
  if (!name) errors.name = 'Nhập tên chi nhánh.';
  else if (name.length > 255) errors.name = 'Tên tối đa 255 ký tự.';
  if ((input.address ?? '').trim().length > 500) errors.address = 'Địa chỉ tối đa 500 ký tự.';
  if ((input.phone ?? '').trim().length > 50) errors.phone = 'Số điện thoại tối đa 50 ký tự.';
  return errors;
};

const mapOrganization = (w: OrganizationWire): Organization => ({
  id: w.id, code: w.code, name: w.name, isActive: w.is_active,
});

const mapBranch = (w: BranchWire): Branch => ({
  id: w.id, code: w.code, name: w.name, address: w.address, phone: w.phone,
  isActive: w.is_active, updatedAt: w.updated_at,
});

const blankToNull = (value?: string | null) => {
  if (value === undefined) return undefined;
  const trimmed = (value ?? '').trim();
  return trimmed ? trimmed : null;
};

export const organizationService = {
  async current(): Promise<Organization> {
    return mapOrganization(await apiClient.get<OrganizationWire>('/api/v1/organizations/current'));
  },
  async rename(name: string): Promise<Organization> {
    return mapOrganization(await apiClient.patch<OrganizationWire>('/api/v1/organizations/current', { name: name.trim() }));
  },
  async listBranches(params: { search?: string; isActive?: boolean } = {}): Promise<PaginatedResponse<Branch>> {
    const query = new URLSearchParams({ limit: '500' });
    if (params.search?.trim()) query.set('search', params.search.trim());
    if (params.isActive !== undefined) query.set('is_active', String(params.isActive));
    const raw = await apiClient.get<PaginatedResponse<BranchWire>>(`/api/v1/branches?${query.toString()}`);
    return { items: (raw.items || []).map(mapBranch), total: raw.total ?? 0, skip: raw.skip ?? 0, limit: raw.limit ?? 500 };
  },
  async createBranch(input: BranchInput): Promise<Branch> {
    return mapBranch(await apiClient.post<BranchWire>('/api/v1/branches', {
      code: input.code.trim(),
      name: input.name.trim(),
      address: blankToNull(input.address) ?? null,
      phone: blankToNull(input.phone) ?? null,
    }));
  },
  async updateBranch(id: string, changes: BranchChanges): Promise<Branch> {
    const body: Record<string, unknown> = {};
    if (changes.name !== undefined) body.name = changes.name.trim();
    if (changes.address !== undefined) body.address = blankToNull(changes.address);
    if (changes.phone !== undefined) body.phone = blankToNull(changes.phone);
    if (changes.isActive !== undefined) body.is_active = changes.isActive;
    return mapBranch(await apiClient.patch<BranchWire>(`/api/v1/branches/${encodeURIComponent(id)}`, body));
  },
};
