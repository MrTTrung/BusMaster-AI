import { apiClient } from '@/lib/api-client';
import type { PaginatedResponse } from '@/types/api';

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
}

export interface RefundRecord {
  id: string;
  paymentId: string;
  bookingId: string;
  amount: string;
  status: string;
}

const asText = (value: unknown): string => (value === null || value === undefined ? '' : String(value));

export const paymentService = {
  async list(): Promise<PaginatedResponse<PaymentRecord>> {
    const raw = await apiClient.get<PaginatedResponse<Record<string, unknown>>>('/api/v1/payments?limit=100');
    return {
      items: (raw.items || []).map((item) => ({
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
      })),
      total: raw.total ?? 0,
      skip: raw.skip ?? 0,
      limit: raw.limit ?? 100,
    };
  },
  async create(input: {
    bookingId: string;
    amount: string;
    paymentMethod: string;
    paymentType: string;
    paymentDate: string;
    status: string;
  }): Promise<PaymentRecord> {
    const raw = await apiClient.post<Record<string, unknown>>('/api/v1/payments', {
      booking_id: input.bookingId,
      amount: input.amount,
      payment_method: input.paymentMethod,
      payment_type: input.paymentType,
      payment_date: input.paymentDate,
      status: input.status,
    });
    return {
      id: asText(raw.id),
      bookingId: asText(raw.booking_id),
      amount: asText(raw.amount),
      paymentMethod: asText(raw.payment_method),
      paymentType: asText(raw.payment_type),
      paymentDate: asText(raw.payment_date),
      status: asText(raw.status),
      refundedAmount: asText(raw.refunded_amount),
      committedRefundAmount: asText(raw.committed_refund_amount),
      remainingRefundableAmount: asText(raw.remaining_refundable_amount),
    };
  },
  async updateStatus(id: string, status: string): Promise<void> {
    await apiClient.patch(`/api/v1/payments/${id}/status`, { status });
  },
};

export const refundService = {
  async list(): Promise<PaginatedResponse<RefundRecord>> {
    const raw = await apiClient.get<PaginatedResponse<Record<string, unknown>>>('/api/v1/refunds?limit=100');
    return {
      items: (raw.items || []).map((item) => ({
        id: asText(item.id),
        paymentId: asText(item.payment_id),
        bookingId: asText(item.booking_id),
        amount: asText(item.amount),
        status: asText(item.status),
      })),
      total: raw.total ?? 0,
      skip: raw.skip ?? 0,
      limit: raw.limit ?? 100,
    };
  },
  async create(paymentId: string, amount: string): Promise<void> {
    await apiClient.post('/api/v1/refunds', { payment_id: paymentId, amount });
  },
  async updateStatus(id: string, status: 'APPROVED' | 'REJECTED' | 'SUCCEEDED' | 'FAILED'): Promise<void> {
    await apiClient.patch(`/api/v1/refunds/${id}/status`, { status });
  },
};
