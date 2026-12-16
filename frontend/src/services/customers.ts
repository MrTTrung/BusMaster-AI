import { apiClient } from '@/lib/api-client';
import type { PaginatedResponse, PaginationParams } from '@/types/api';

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

// Mirrors CustomerResponse. Booking counts, spend and debt are not provided by
// the API, so they are not part of this type. loyalty_class is free text: its
// values are not finalized (backend schemas/customer.py).
export interface Customer {
  id: string;
  userId: string | null;
  fullName: string;
  phone: string;
  email: string | null;
  loyaltyClass: string | null;
  notes: string | null;
  createdAt?: string;
  updatedAt?: string;
}

export interface CustomerCreateInput {
  fullName: string;
  phone: string;
  email?: string | null;
  loyaltyClass?: string | null;
  notes?: string | null;
  userId?: string | null;
}

// Partial update: only keys present are sent. null clears an optional field
// (email, loyaltyClass, notes); fullName and phone cannot be null.
export interface CustomerUpdateInput {
  fullName?: string;
  phone?: string;
  email?: string | null;
  loyaltyClass?: string | null;
  notes?: string | null;
  userId?: string;
}

export interface CustomerCreateWire {
  full_name: string;
  phone: string;
  email?: string;
  loyalty_class?: string;
  notes?: string;
  user_id?: string;
}

export interface CustomerUpdateWire {
  full_name?: string;
  phone?: string;
  email?: string | null;
  loyalty_class?: string | null;
  notes?: string | null;
  user_id?: string;
}

const textOrNull = (value: string | null | undefined): string | null => {
  const trimmed = value?.trim();
  return trimmed ? trimmed : null;
};

export const mapCustomer = (wire: CustomerWire): Customer => ({
  id: wire.id,
  userId: wire.user_id ?? null,
  fullName: wire.full_name,
  phone: wire.phone,
  email: textOrNull(wire.email),
  loyaltyClass: textOrNull(wire.loyalty_class),
  notes: textOrNull(wire.notes),
  createdAt: wire.created_at,
  updatedAt: wire.updated_at,
});

// Optional fields are omitted when blank: nothing is defaulted on the client.
export const mapCustomerCreate = (input: CustomerCreateInput): CustomerCreateWire => {
  const wire: CustomerCreateWire = {
    full_name: input.fullName.trim(),
    phone: input.phone.trim(),
  };
  const email = textOrNull(input.email);
  if (email) wire.email = email;
  const loyalty = textOrNull(input.loyaltyClass);
  if (loyalty) wire.loyalty_class = loyalty;
  const notes = textOrNull(input.notes);
  if (notes) wire.notes = notes;
  const userId = textOrNull(input.userId);
  if (userId) wire.user_id = userId;
  return wire;
};

export const mapCustomerUpdate = (input: CustomerUpdateInput): CustomerUpdateWire => {
  const wire: CustomerUpdateWire = {};
  if (input.fullName !== undefined) wire.full_name = input.fullName.trim();
  if (input.phone !== undefined) wire.phone = input.phone.trim();
  if (input.email !== undefined) wire.email = textOrNull(input.email);
  if (input.loyaltyClass !== undefined) wire.loyalty_class = textOrNull(input.loyaltyClass);
  if (input.notes !== undefined) wire.notes = textOrNull(input.notes);
  if (input.userId !== undefined) wire.user_id = input.userId.trim();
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
      skip: raw.skip ?? params.skip ?? 0,
      limit: raw.limit ?? params.limit ?? 100,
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
