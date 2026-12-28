import { afterEach, expect, it, vi } from 'vitest';
import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { BookingLookupPage } from './BookingLookupPage';
import { ApiError } from '@/lib/api-client';
import { mobilityService, type GuestBooking } from '@/services/mobility';

vi.mock('@/context/AuthContext', () => ({ useAuth: () => ({ user: null }) }));
vi.mock('@/services/mobility', async (importOriginal) => ({
  ...(await importOriginal<typeof import('@/services/mobility')>()), mobilityService: { guestLookup: vi.fn() },
}));
const svc = vi.mocked(mobilityService);
afterEach(() => { cleanup(); svc.guestLookup.mockReset(); });
const open = () => render(<MemoryRouter initialEntries={['/lookup?code=ABCDE23456']}><BookingLookupPage /></MemoryRouter>);

it('asks for the phone even when the link carries the code, then shows the ticket', async () => {
  svc.guestLookup.mockResolvedValue({ bookingCode: 'ABCDE23456', status: 'CANCELLED', routeName: 'Tuyến biển', operatorName: 'X',
    departureTime: '2026-12-25T01:00:00Z', pickupTime: '2026-12-25T01:00:00Z', dropoffTime: '2026-12-25T03:00:00Z', seatNumbers: [], seats: 1, totalAmount: '1' } as unknown as GuestBooking);
  open();
  fireEvent.click(screen.getByRole('button', { name: 'Tra cứu' }));
  expect(await screen.findByText('Nhập số điện thoại đã dùng khi đặt.')).toBeTruthy();
  expect(svc.guestLookup).not.toHaveBeenCalled();
  fireEvent.change(screen.getByLabelText(/Số điện thoại/), { target: { value: '0912 345 678' } });
  fireEvent.click(screen.getByRole('button', { name: 'Tra cứu' }));
  expect(await screen.findByText('ABCDE-23456')).toBeTruthy();
  expect(screen.getByText('Đã huỷ')).toBeTruthy();
  expect(svc.guestLookup).toHaveBeenCalledWith('ABCDE23456', '0912345678');
});

it('shows the not-found answer', async () => {
  svc.guestLookup.mockRejectedValue(new ApiError('Không tìm thấy vé', 404));
  open();
  fireEvent.change(screen.getByLabelText(/Số điện thoại/), { target: { value: '0912345678' } });
  fireEvent.click(screen.getByRole('button', { name: 'Tra cứu' }));
  expect((await screen.findByRole('alert')).textContent).toContain('Không tìm thấy vé');
});
