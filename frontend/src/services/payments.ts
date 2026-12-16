import { apiClient } from '@/lib/api-client';
import type { PaginatedResponse } from '@/types/api';

/**
 * Payment as returned by /api/v1/payments. Money fields are kept as the
 * backend's Decimal strings (e.g. "1500000.00"); they are never converted to
 * floating point. Refund totals are computed by the backend, not here.
 */
export interface PaymentRecord {
  id: string;
  bookingId: string;
  amount: string;
  paymentMethod: string;
  paymentType: string;
  paymentDate: string;
  status: string;
  refundedAmount: string;
  committedRefundAmount: string;
  remainingRefundableAmount: string;
  createdAt: string;
  updatedAt: string;
}

/** Query parameters supported by GET /payments. */
export interface PaymentSearchParams {
  skip?: number;
  limit?: number;
  search?: string;
  status?: string;
  bookingId?: string;
}

/** Body of POST /payments: every field is required by the backend. */
export interface PaymentCreateInput {
  bookingId: string;
  amount: string;      // Decimal string, > 0, max 2 decimals
  paymentMethod: string;
  paymentType: string;
  paymentDate: string; // UTC ISO instant
  status: string;
}

/**
 * Refund as returned by /api/v1/refunds. `amount` is the backend Decimal
 * string. The response carries no customer or booking details.
 */
export interface RefundRecord {
  id: string;
  paymentId: string;
  bookingId: string;
  amount: string;
  status: string;
  createdAt: string;
  updatedAt: string;
}

/**
 * Refund workflow enforced by the backend (refund service ALLOWED_TRANSITIONS
 * and the DB check constraint). Mirrored here only to decide which actions
 * to offer; the server still validates every transition.
 */
export const REFUND_STATUSES = ['PENDING', 'APPROVED', 'REJECTED', 'SUCCEEDED', 'FAILED'] as const;
export type RefundTargetStatus = 'APPROVED' | 'REJECTED' | 'SUCCEEDED' | 'FAILED';
export const REFUND_NEXT_STATUSES: Record<string, readonly RefundTargetStatus[]> = {
  PENDING: ['APPROVED', 'REJECTED'],
  APPROVED: ['SUCCEEDED', 'FAILED'],
};

/**
 * Actions to offer for a refund. Only ADMIN may process refunds (backend
 * TASK 18.2); terminal and unknown statuses offer nothing.
 */
export const allowedRefundActions = (status: string, canProcess: boolean): readonly RefundTargetStatus[] =>
  (canProcess ? REFUND_NEXT_STATUSES[status.trim().toUpperCase()] ?? [] : []);

/** Query parameters supported by GET /refunds (no free-text search). */
export interface RefundSearchParams {
  skip?: number;
  limit?: number;
  status?: string;
  paymentId?: string;
  bookingId?: string;
}

const asText = (value: unknown): string => (value === null || value === undefined ? '' : String(value));

// All PaymentResponse fields are non-nullable in the backend schema.
const mapPayment = (item: Record<string, unknown>): PaymentRecord => ({
  id: asText(item.id),
  bookingId: asText(item.booking_id),
  amount: asText(item.amount),
  paymentMethod: asText(item.payment_method),
  paymentType: asText(item.payment_type),
  paymentDate: asText(item.payment_date),
  status: asText(item.status),
  refundedAmount: asText(item.refunded_amount),
  committedRefundAmount: asText(item.committed_refund_amount),
  remainingRefundableAmount: asText(item.remaining_refundable_amount),
  createdAt: asText(item.created_at),
  updatedAt: asText(item.updated_at),
});

const paymentQuery = (params: PaymentSearchParams): string => {
  const q = new URLSearchParams();
  q.set('skip', String(params.skip ?? 0));
  q.set('limit', String(params.limit ?? 100));
  if (params.search) q.set('search', params.search);
  if (params.status) q.set('status', params.status);
  if (params.bookingId) q.set('booking_id', params.bookingId);
  return q.toString();
};

export const paymentService = {
  async list(params: PaymentSearchParams = {}): Promise<PaginatedResponse<PaymentRecord>> {
    const raw = await apiClient.get<PaginatedResponse<Record<string, unknown>>>(`/api/v1/payments?${paymentQuery(params)}`);
    return {
      items: (raw.items || []).map(mapPayment),
      total: raw.total ?? 0,
      skip: raw.skip ?? 0,
      limit: raw.limit ?? params.limit ?? 100,
    };
  },
  async get(id: string): Promise<PaymentRecord> {
    return mapPayment(await apiClient.get<Record<string, unknown>>(`/api/v1/payments/${id}`));
  },
  async create(input: PaymentCreateInput): Promise<PaymentRecord> {
    // Exactly the six fields of PaymentCreate (the backend forbids extra fields).
    const raw = await apiClient.post<Record<string, unknown>>('/api/v1/payments', {
      booking_id: input.bookingId,
      amount: input.amount,
      payment_method: input.paymentMethod.trim(),
      payment_type: input.paymentType.trim(),
      payment_date: input.paymentDate,
      status: input.status.trim(),
    });
    return mapPayment(raw);
  },
  /** Exists in the API; deliberately not used by the UI (decision Q3). */
  async updateStatus(id: string, status: string): Promise<void> {
    await apiClient.patch(`/api/v1/payments/${id}/status`, { status });
  },
};

const mapRefund = (item: Record<string, unknown>): RefundRecord => ({
  id: asText(item.id),
  paymentId: asText(item.payment_id),
  bookingId: asText(item.booking_id),
  amount: asText(item.amount),
  status: asText(item.status),
  createdAt: asText(item.created_at),
  updatedAt: asText(item.updated_at),
});

const refundQuery = (params: RefundSearchParams): string => {
  const q = new URLSearchParams();
  q.set('skip', String(params.skip ?? 0));
  q.set('limit', String(params.limit ?? 100));
  if (params.status) q.set('status', params.status);
  if (params.paymentId) q.set('payment_id', params.paymentId);
  if (params.bookingId) q.set('booking_id', params.bookingId);
  return q.toString();
};

export const refundService = {
  async list(params: RefundSearchParams = {}): Promise<PaginatedResponse<RefundRecord>> {
    const raw = await apiClient.get<PaginatedResponse<Record<string, unknown>>>(`/api/v1/refunds?${refundQuery(params)}`);
    return {
      items: (raw.items || []).map(mapRefund),
      total: raw.total ?? 0,
      skip: raw.skip ?? 0,
      limit: raw.limit ?? params.limit ?? 100,
    };
  },
  async get(id: string): Promise<RefundRecord> {
    return mapRefund(await apiClient.get<Record<string, unknown>>(`/api/v1/refunds/${id}`));
  },
  /** RefundCreate forbids extra fields: never send status (always PENDING). */
  async create(paymentId: string, amount: string): Promise<RefundRecord> {
    return mapRefund(await apiClient.post<Record<string, unknown>>('/api/v1/refunds', { payment_id: paymentId, amount }));
  },
  /** ADMIN only on the backend (TASK 18.2); STAFF receives 403. */
  async updateStatus(id: string, status: RefundTargetStatus): Promise<RefundRecord> {
    return mapRefund(await apiClient.patch<Record<string, unknown>>(`/api/v1/refunds/${id}/status`, { status }));
  },
};
