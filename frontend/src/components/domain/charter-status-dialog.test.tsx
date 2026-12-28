import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import { CharterStatusDialog } from './charter-status-dialog';
import { bookingService, mapBooking, type BookingTransitionOption } from '@/services/bookings';
import { nextTripStatuses, NEW_TRIP_STATUSES } from '@/services/trips';
import { apiClient } from '@/lib/api-client';

const booking = mapBooking({
  id: 'b1234567-0000', customer_id: 'c1', pickup_address: 'A', destination: 'B', departure_time: '2099-01-01T00:00:00Z',
  passenger_count: 10, requested_seat_capacity: 29, status: 'PENDING',
});
const option = (over: Partial<BookingTransitionOption>): BookingTransitionOption => ({
  status: 'QUOTED', blocker: null, requiresReason: false, requiresCustomerAgreement: false, requiresPrice: null, warnings: [], ...over,
});
const OPTIONS = [
  option({ status: 'QUOTED', requiresPrice: 'quoted_price' }),
  option({ status: 'CONFIRMED', requiresPrice: 'confirmed_price', requiresCustomerAgreement: true }),
  option({ status: 'CANCELLED', requiresReason: true, warnings: ['Đơn đang có 2.000.000 đ'] }),
];
// Created per test: vitest restores every spy between tests.
const spies = () => ({
  getTransitions: vi.spyOn(bookingService, 'getTransitions'),
  changeStatus: vi.spyOn(bookingService, 'changeStatus'),
});
let { getTransitions, changeStatus } = spies();
const onChanged = vi.fn();
const open = () => render(<CharterStatusDialog booking={booking} onClose={() => {}} onChanged={onChanged} />);

beforeEach(() => {
  vi.clearAllMocks();
  ({ getTransitions, changeStatus } = spies());
  getTransitions.mockResolvedValue({ status: 'PENDING', isFinal: false, options: OPTIONS });
  changeStatus.mockResolvedValue({ ...booking, status: 'CONFIRMED' });
});
afterEach(cleanup);

describe('CharterStatusDialog (D-10)', () => {
  it('offers only what the backend returned', async () => {
    open();
    expect(await screen.findAllByRole('radio')).toHaveLength(3);
    expect(screen.queryByText('Hoàn thành')).toBeNull();
    expect(screen.queryByRole('textbox')).toBeNull(); // no free-form status field
  });

  it('confirming needs a valid price and the recorded agreement', async () => {
    open();
    fireEvent.click((await screen.findAllByRole('radio'))[1]);
    const save = screen.getByRole('button', { name: 'Xác nhận đơn' });
    fireEvent.click(save);
    expect(screen.getByRole('alert').textContent).toMatch(/giá hợp lệ/);
    fireEvent.change(screen.getByLabelText('Giá chốt (₫) *'), { target: { value: '4800000' } });
    fireEvent.click(save);
    expect(screen.getByRole('alert').textContent).toMatch(/khách đã đồng ý/);
    expect(changeStatus).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole('checkbox'));
    fireEvent.click(save);
    await vi.waitFor(() => expect(onChanged).toHaveBeenCalled());
    expect(changeStatus).toHaveBeenCalledWith('b1234567-0000', { status: 'CONFIRMED', confirmedPrice: '4800000', customerAgreed: true });
  });

  it('cancelling needs a reason and shows the money warning', async () => {
    open();
    fireEvent.click((await screen.findAllByRole('radio'))[2]);
    expect(screen.getByText(/2\.000\.000/)).toBeTruthy();
    fireEvent.click(screen.getByRole('button', { name: 'Huỷ đơn' }));
    expect(screen.getByText(/Nhập lý do/)).toBeTruthy();
    fireEvent.change(screen.getByLabelText('Lý do *'), { target: { value: ' Khách đổi ý ' } });
    fireEvent.click(screen.getByRole('button', { name: 'Huỷ đơn' }));
    await vi.waitFor(() => expect(changeStatus).toHaveBeenCalledWith('b1234567-0000', { status: 'CANCELLED', reason: 'Khách đổi ý' }));
  });

  it('a blocked step is disabled with its explanation; a final booking offers nothing', async () => {
    getTransitions.mockResolvedValue({ status: 'PENDING', isFinal: false, options: [option({ status: 'CANCELLED', blocker: 'Đơn còn chuyến chưa huỷ.' })] });
    open();
    expect((await screen.findByRole('radio') as HTMLInputElement).disabled).toBe(true);
    expect(screen.getByText('Đơn còn chuyến chưa huỷ.')).toBeTruthy();
    cleanup();
    getTransitions.mockResolvedValue({ status: 'CANCELLED', isFinal: true, options: [] });
    open();
    expect(await screen.findByText(/trạng thái cuối/)).toBeTruthy();
    expect(screen.queryByRole('radio')).toBeNull();
  });

  it('a refused change keeps the dialog open with the server message', async () => {
    changeStatus.mockRejectedValue(new Error('x'));
    open();
    fireEvent.click((await screen.findAllByRole('radio'))[0]);
    fireEvent.change(screen.getByLabelText('Giá báo (₫) *'), { target: { value: '5000000' } });
    fireEvent.click(screen.getByRole('button', { name: 'Ghi nhận báo giá' }));
    expect(await screen.findByRole('alert')).toBeTruthy();
    expect(onChanged).not.toHaveBeenCalled();
  });
});

describe('wire format and trip rules', () => {
  it('sends snake_case fields and maps derived state', async () => {
    changeStatus.mockRestore();
    const patch = vi.spyOn(apiClient, 'patch').mockResolvedValue({ id: 'b1', status: 'CONFIRMED', operational_status: 'ASSIGNED', warnings: ['w'] });
    const result = await bookingService.changeStatus('b1', { status: 'CONFIRMED', confirmedPrice: '1', customerAgreed: true });
    expect(patch).toHaveBeenCalledWith('/api/v1/bookings/b1/status', { status: 'CONFIRMED', confirmed_price: '1', customer_agreed: true });
    expect(result.operationalStatus).toBe('ASSIGNED');
    expect(result.warnings).toEqual(['w']);
  });

  it('a trip is cancelled only before it runs or after an incident', () => {
    expect(NEW_TRIP_STATUSES).not.toContain('CANCELLED');
    expect(nextTripStatuses('PLANNED')).toContain('CANCELLED');
    expect(nextTripStatuses('STARTED')).not.toContain('CANCELLED');
    expect(nextTripStatuses('CANCELLED')).toEqual([]);
  });
});
