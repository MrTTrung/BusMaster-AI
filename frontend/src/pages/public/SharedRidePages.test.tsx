import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { QueryWrapper } from '@/test/query-wrapper';
import { cleanup, fireEvent, render, screen, within } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { MyRidesPage, RideSearchPage } from './SharedRidePages';
import { mobilityService, type GuestBooking, type PublicTrip, type RideBooking } from '@/services/mobility';

let role: string | undefined = 'CUSTOMER';
const toast = vi.fn();
const navigate = vi.fn();

vi.mock('@/context/AuthContext', () => ({ useAuth: () => ({ user: role ? { role } : null }) }));
vi.mock('@/components/ui/toast', () => ({ useToast: () => ({ toast }) }));
vi.mock('react-router-dom', async (importOriginal) => ({
  ...(await importOriginal<typeof import('react-router-dom')>()),
  useNavigate: () => navigate,
}));
vi.mock('@/services/mobility', async (importOriginal) => {
  const actual = await importOriginal<typeof import('@/services/mobility')>();
  return {
    ...actual,
    mobilityService: { publicStops: vi.fn(), searchTrips: vi.fn(), createBooking: vi.fn(), guestBook: vi.fn(), myBookings: vi.fn(), cancelBooking: vi.fn() },
  };
});

const svc = vi.mocked(mobilityService);
const trip = (over: Partial<PublicTrip> = {}): PublicTrip => ({
  rideTripId: 't1', routeCode: 'R1', routeName: 'Tuyến biển', status: 'OPEN', vehicleType: 'Limousine', seatCapacity: 9,
  pickupStopId: 'a', dropoffStopId: 'b', pickupTime: '2026-12-25T01:00:00Z', dropoffTime: '2026-12-25T03:00:00Z',
  availableSeats: 3, farePerSeat: '120000', ...over,
});
const guestTicket: GuestBooking = {
  bookingCode: 'ABCDE23456', status: 'BOOKED', tripStatus: 'OPEN', operatorName: 'Nhà xe', routeName: 'Tuyến biển',
  departureTime: '2026-12-25T01:00:00Z', pickupName: 'Bến A', pickupAddress: '', pickupTime: '2026-12-25T01:00:00Z',
  dropoffName: 'Bến B', dropoffAddress: '', dropoffTime: '2026-12-25T03:00:00Z', seats: 2, seatNumbers: [1, 2],
  farePerSeat: '120000', totalAmount: '240000',
};
const view = (ui: React.ReactElement) => render(<MemoryRouter>{ui}</MemoryRouter>, { wrapper: QueryWrapper });

beforeEach(() => {
  role = 'CUSTOMER';
  toast.mockReset(); navigate.mockReset();
  svc.publicStops.mockResolvedValue([
    { id: 'a', code: 'A', name: 'Bến A', address: '' }, { id: 'b', code: 'B', name: 'Bến B', address: '' },
  ]);
});
afterEach(cleanup);

const searchAB = async () => {
  await screen.findAllByRole('option', { name: 'Bến A' }); // stops loaded
  fireEvent.change(screen.getByLabelText('Điểm đón'), { target: { value: 'a' } });
  fireEvent.change(screen.getByLabelText('Điểm đến'), { target: { value: 'b' } });
  fireEvent.click(screen.getByRole('button', { name: 'Tìm chuyến' }));
};

describe('RideSearchPage', () => {
  it('searches and books with seats chosen by the system', async () => {
    svc.searchTrips.mockResolvedValue([trip()]);
    svc.createBooking.mockResolvedValue({} as RideBooking);
    view(<RideSearchPage />);
    await searchAB();
    expect(await screen.findByText('Còn 3 ghế')).toBeTruthy();
    expect(svc.searchTrips).toHaveBeenCalledWith(expect.objectContaining({ fromStopId: 'a', toStopId: 'b' }));
    fireEvent.click(screen.getByRole('button', { name: 'Đặt ghế' }));
    const dialog = await screen.findByRole('dialog');
    fireEvent.change(within(dialog).getByLabelText('Số ghế'), { target: { value: '2' } });
    fireEvent.click(within(dialog).getByRole('button', { name: 'Xác nhận đặt' }));
    await vi.waitFor(() => expect(navigate).toHaveBeenCalledWith('/my-rides'));
    expect(svc.createBooking).toHaveBeenCalledWith({ rideTripId: 't1', pickupStopId: 'a', dropoffStopId: 'b', seats: 2 });
  });

  it('refuses the same stop twice and shows sold-out and unpriced trips as not bookable', async () => {
    svc.searchTrips.mockResolvedValue([trip({ rideTripId: 'x', availableSeats: 0 }), trip({ rideTripId: 'y', farePerSeat: null })]);
    view(<RideSearchPage />);
    await screen.findAllByRole('option', { name: 'Bến A' });
    fireEvent.change(screen.getByLabelText('Điểm đón'), { target: { value: 'a' } });
    fireEvent.change(screen.getByLabelText('Điểm đến'), { target: { value: 'a' } });
    expect((screen.getByRole('button', { name: 'Tìm chuyến' }) as HTMLButtonElement).disabled).toBe(true);
    await searchAB();
    expect(await screen.findByText('Hết ghế')).toBeTruthy();
    expect((screen.getByRole('button', { name: 'Chưa có giá' }) as HTMLButtonElement).disabled).toBe(true);
  });

  it('lets a visitor sign in to book', async () => {
    role = undefined;
    svc.searchTrips.mockResolvedValue([trip()]);
    view(<RideSearchPage />);
    await searchAB();
    fireEvent.click(await screen.findByRole('button', { name: 'Đặt xe' }));
    fireEvent.click(await screen.findByRole('button', { name: 'Đăng nhập để đặt xe' }));
    expect(navigate).toHaveBeenCalledWith('/login?redirect=%2Frides');
    expect(svc.createBooking).not.toHaveBeenCalled();
  });

  const openGuestForm = async () => {
    role = undefined;
    svc.searchTrips.mockResolvedValue([trip()]);
    view(<RideSearchPage />);
    await searchAB();
    fireEvent.click(await screen.findByRole('button', { name: 'Đặt xe' }));
    fireEvent.click(await screen.findByRole('button', { name: 'Tiếp tục với tư cách khách' }));
  };
  const fill = () => {
    fireEvent.change(screen.getByLabelText(/Họ và tên/), { target: { value: ' Nguyễn Văn A ' } });
    fireEvent.change(screen.getByLabelText(/Số điện thoại/), { target: { value: '0912 345 678' } });
    fireEvent.change(screen.getByLabelText('Số hành khách'), { target: { value: '2' } });
  };

  it('books as a guest once, even on a double click, and shows the code', async () => {
    svc.guestBook.mockResolvedValue(guestTicket);
    await openGuestForm();
    fill();
    const send = screen.getByRole('button', { name: 'Xác nhận đặt xe' });
    fireEvent.click(send); fireEvent.click(send);
    expect(await screen.findByText('ABCDE-23456')).toBeTruthy();
    expect(svc.guestBook).toHaveBeenCalledTimes(1);
    expect(svc.guestBook).toHaveBeenCalledWith({ rideTripId: 't1', pickupStopId: 'a', dropoffStopId: 'b', seats: 2,
      fullName: 'Nguyễn Văn A', phone: '0912345678', email: '', note: '', idempotencyKey: expect.stringMatching(/^[0-9a-f-]{36}$/) });
    expect(screen.getByText('Đã đặt')).toBeTruthy();
    expect(screen.getByRole('link', { name: 'Tra cứu vé' }).getAttribute('href')).toBe('/lookup?code=ABCDE23456');
    expect(svc.createBooking).not.toHaveBeenCalled();
  });

  it('checks the guest form, and a retry after an error keeps the same key', async () => {
    svc.guestBook.mockReset();
    svc.guestBook.mockRejectedValueOnce(new Error('down')).mockResolvedValue(guestTicket);
    await openGuestForm();
    fireEvent.click(screen.getByRole('button', { name: 'Xác nhận đặt xe' }));
    expect(await screen.findByText('Nhập họ và tên.')).toBeTruthy();
    expect(svc.guestBook).not.toHaveBeenCalled();
    fill();
    expect(screen.queryByText('Nhập họ và tên.')).toBeNull(); // cleared once corrected
    fireEvent.click(screen.getByRole('button', { name: 'Xác nhận đặt xe' }));
    await screen.findByRole('alert');
    fireEvent.click(screen.getByRole('button', { name: 'Xác nhận đặt xe' }));
    await screen.findByText('ABCDE-23456');
    const [first, second] = svc.guestBook.mock.calls;
    expect(first[0].idempotencyKey).toBe(second[0].idempotencyKey);
  });

  it('shows the search error with a retry', async () => {
    svc.searchTrips.mockRejectedValueOnce(new Error('down')).mockResolvedValue([]);
    view(<RideSearchPage />);
    await searchAB();
    fireEvent.click(await screen.findByRole('button', { name: /thử lại/i }));
    expect(await screen.findByText('Không có chuyến phù hợp')).toBeTruthy();
  });
});

describe('MyRidesPage', () => {
  it('lists own tickets and shows the empty state', async () => {
    svc.myBookings.mockResolvedValue({ items: [], total: 0, skip: 0, limit: 200 });
    view(<MyRidesPage />);
    expect(await screen.findByText('Bạn chưa có vé đi chung')).toBeTruthy();
  });
});
