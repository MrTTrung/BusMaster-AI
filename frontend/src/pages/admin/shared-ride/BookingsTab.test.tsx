import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import { BookingsTab } from './BookingsTab';
import { mobilityService, type RideBooking } from '@/services/mobility';

const toast = vi.fn();
vi.mock('@/components/ui/toast', () => ({ useToast: () => ({ toast }) }));
vi.mock('@/services/mobility', async (importOriginal) => ({
  ...(await importOriginal<typeof import('@/services/mobility')>()),
  mobilityService: { listBookings: vi.fn(), cancelBooking: vi.fn() },
}));
const svc = vi.mocked(mobilityService);
const b = (over: Partial<RideBooking> = {}): RideBooking => ({
  id: 'k1', rideTripId: 't', customerId: 'c', pickupStopId: 'a', dropoffStopId: 'b', pickupName: 'Bến A', dropoffName: 'Bến B',
  pickupTime: '2026-12-25T01:00:00Z', dropoffTime: '2026-12-25T03:00:00Z', seats: 2, seatNumbers: [1, 2], farePerSeat: '100000',
  totalAmount: '200000', status: 'BOOKED', tripStatus: 'OPEN', cancelReason: null, createdAt: '2026-12-20T01:00:00Z', ...over,
});

beforeEach(() => { vi.clearAllMocks(); });
afterEach(cleanup);

describe('BookingsTab (SM-H2)', () => {
  it('marks a booking made without an account', async () => {
    svc.listBookings.mockResolvedValue({ items: [b({ guest: { bookingCode: 'ABCDE23456', fullName: 'Khách A', phone: '0912345678', email: null, note: null } })], total: 1, skip: 0, limit: 20 });
    render(<BookingsTab />);
    expect(await screen.findByText('Khách không tài khoản')).toBeTruthy();
    expect(screen.getByRole('link', { name: '0912345678' })).toBeTruthy();
  });

  it('filters by status, pages, and cancels a booked ticket with a reason', async () => {
    svc.listBookings.mockResolvedValue({ items: [b(), b({ id: 'k2', status: 'COMPLETED' })], total: 45, skip: 0, limit: 20 });
    svc.cancelBooking.mockResolvedValue(b({ status: 'CANCELLED' }));
    render(<BookingsTab />);
    expect(await screen.findAllByText('Bến A → Bến B')).toHaveLength(2);
    expect(screen.getAllByRole('button', { name: 'Huỷ vé' })).toHaveLength(1); // only BOOKED
    fireEvent.change(screen.getByLabelText('Lọc trạng thái vé'), { target: { value: 'BOOKED' } });
    await vi.waitFor(() => expect(svc.listBookings).toHaveBeenLastCalledWith({ status: 'BOOKED', skip: 0, limit: 20 }));
    fireEvent.click(await screen.findByRole('button', { name: 'Huỷ vé' }));
    const confirm = screen.getByRole('button', { name: 'Xác nhận huỷ' }) as HTMLButtonElement;
    expect(confirm.disabled).toBe(true);
    fireEvent.change(screen.getByLabelText('Lý do huỷ vé'), { target: { value: 'Khách báo bận' } });
    fireEvent.click(confirm);
    await vi.waitFor(() => expect(svc.cancelBooking).toHaveBeenCalledWith('k1', 'Khách báo bận'));
  });

  it('shows the error state', async () => {
    svc.listBookings.mockRejectedValue(new Error('x'));
    render(<BookingsTab />);
    expect(await screen.findByRole('button', { name: /thử lại/i })).toBeTruthy();
  });
});
