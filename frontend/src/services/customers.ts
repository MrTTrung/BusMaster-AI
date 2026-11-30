import { apiClient } from '@/lib/api-client';
import type { PaginatedResponse, PaginationParams } from '@/types/api';

export type LoyaltyTier = 'NEW' | 'REGULAR' | 'VIP';

export interface CustomerWire {
  id: string;
  user_id?: string | null;
  full_name: string;
  phone: string;
  email?: string | null;
  loyalty_class?: string | null;
  notes?: string | null;
  created_at?: string;
  updated_at?: string;
}

export interface Customer {
  id: string;
  fullName: string;
  phone: string;
  email?: string;
  totalBookings: number;
  totalSpend: number;
  outstandingDebt: number;
  loyaltyTier: LoyaltyTier;
  lastBookingDate: string;
  notes?: string;
}

export interface CustomerCreateInput {
  fullName: string;
  phone: string;
  email?: string;
  loyaltyTier?: LoyaltyTier;
  notes?: string;
  userId?: string;
}

export interface CustomerUpdateInput {
  fullName?: string;
  phone?: string;
  email?: string;
  loyaltyTier?: LoyaltyTier;
  notes?: string;
}

export interface CustomerCreateWire {
  full_name: string;
  phone: string;
  email?: string | null;
  loyalty_class?: string | null;
  notes?: string | null;
  user_id?: string | null;
}

export interface CustomerUpdateWire {
  full_name?: string;
  phone?: string;
  email?: string | null;
  loyalty_class?: string | null;
  notes?: string | null;
}

const normalizeLoyaltyTier = (tier?: string | null): LoyaltyTier => {
  if (!tier) return 'NEW';
  const upper = tier.toUpperCase();
  if (upper === 'VIP') return 'VIP';
  if (upper === 'REGULAR') return 'REGULAR';
  return 'NEW';
};

export const mapCustomer = (wire: CustomerWire): Customer => ({
  id: wire.id,
  fullName: wire.full_name,
  phone: wire.phone,
  email: wire.email || undefined,
  totalBookings: 0,
  totalSpend: 0,
  outstandingDebt: 0,
  loyaltyTier: normalizeLoyaltyTier(wire.loyalty_class),
  lastBookingDate: wire.updated_at || wire.created_at || '',
  notes: wire.notes || undefined,
});

export const mapCustomerCreate = (input: CustomerCreateInput): CustomerCreateWire => ({
  full_name: input.fullName.trim(),
  phone: input.phone.trim(),
  email: input.email ? input.email.trim() : null,
  loyalty_class: input.loyaltyTier || 'NEW',
  notes: input.notes ? input.notes.trim() : null,
  user_id: input.userId || null,
});

export const mapCustomerUpdate = (input: CustomerUpdateInput): CustomerUpdateWire => {
  const wire: CustomerUpdateWire = {};
  if (input.fullName !== undefined) wire.full_name = input.fullName.trim();
  if (input.phone !== undefined) wire.phone = input.phone.trim();
  if (input.email !== undefined) wire.email = input.email ? input.email.trim() : null;
  if (input.loyaltyTier !== undefined) wire.loyalty_class = input.loyaltyTier;
  if (input.notes !== undefined) wire.notes = input.notes ? input.notes.trim() : null;
  return wire;
};

export const customerService = {
  async getCustomers(params: PaginationParams = {}): Promise<PaginatedResponse<Customer>> {
    const searchParams = new URLSearchParams();
    if (params.skip !== undefined) searchParams.set('skip', String(params.skip));
    if (params.limit !== undefined) searchParams.set('limit', String(params.limit));
    if (params.search) searchParams.set('search', params.search);

    const query = searchParams.toString();
    const path = `/api/v1/customers${query ? `?${query}` : ''}`;
    const raw = await apiClient.get<PaginatedResponse<CustomerWire>>(path);

    return {
      items: (raw.items || []).map(mapCustomer),
      total: raw.total ?? 0,
      skip: raw.skip ?? 0,
      limit: raw.limit ?? 100,
    };
  },

  async getCustomer(id: string): Promise<Customer> {
    const raw = await apiClient.get<CustomerWire>(`/api/v1/customers/${id}`);
    return mapCustomer(raw);
  },

  async createCustomer(data: CustomerCreateInput): Promise<Customer> {
    const payload = mapCustomerCreate(data);
    const raw = await apiClient.post<CustomerWire>('/api/v1/customers', payload);
    return mapCustomer(raw);
  },

  async updateCustomer(id: string, data: CustomerUpdateInput): Promise<Customer> {
    const payload = mapCustomerUpdate(data);
    const raw = await apiClient.put<CustomerWire>(`/api/v1/customers/${id}`, payload);
    return mapCustomer(raw);
  },
};
