import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { ApiError } from '@/lib/api-client';
import { bookingService } from '@/services/bookings';
import { tripService } from '@/services/trips';
import type { Booking, Trip } from '@/types';
import { TripsPage } from './TripsPage';

const toast = vi.fn();
vi.mock('@/components/ui/toast', () => ({ useToast: () => ({ toast }) }));
vi.mock('@/services/vehicles', () => ({
  vehicleService: { getVehicles: vi.fn().mockResolvedValue({ items: ['v1', 'v2'].map(id => ({ id, licensePlate: `51B-${id}`, seatCapacity: 29, status: 'AVAILABLE' })) }) },
}));
vi.mock('@/services/drivers', () => ({
  driverService: { getDrivers: vi.fn().mockResolvedValue({ items: [{ id: 'd1', fullName: 'Tài xế Một', licenseNumber: 'L1', status: 'ACTIVE' }] }) },
}));
vi.mock('@/services/bookings', async (importOriginal) => ({
  ...(await importOriginal<typeof import('@/services/bookings')>()),
  bookingService: { getBooking: vi.fn(), getBookings: vi.fn(), updateBooking: vi.fn() },
}));
vi.mock('@/services/trips', async (importOriginal) => ({
  ...(await importOriginal<typeof import('@/services/trips')>()),
  tripService: { getTrips: vi.fn(), createTrip: vi.fn(), updateTrip: vi.fn() },
}));
const bookings = vi.mocked(bookingService);
const trips = vi.mocked(tripService);

// 28/01/2027 10:19 in Vietnam
const booking = (over: Partial<Booking> = {}): Booking => ({
  id: 'b0000001-aaaa', customerId: 'c1', customerName: 'Khách Một', customerPhone: null, customerEmail: null,
  pickupAddress: 'Đón', destination: 'Trả', departureTime: '2027-01-28T03:19:00Z', returnTime: null, passengerCount: 10,
  requestedSeatCapacity: 29, quotedPrice: null, confirmedPrice: null, status: 'CONFIRMED', operationalStatus: null, warnings: [],
  notes: null, createdAt: '2026-12-01T00:00:00Z', updatedAt: '2026-12-01T00:00:00Z', ...over,
});
const trip = (over: Partial<Trip> = {}): Trip => ({
  id: 't0000001-aaaa', bookingId: 'b0000001-aaaa', vehicleId: 'v1', vehiclePlate: '51B-v1', driverId: 'd1', driverName: 'Tài xế Một',
  status: 'PLANNED', actualStart: null, actualEnd: null, distanceKm: null, createdAt: '2026-12-01T00:00:00Z', updatedAt: '2026-12-01T00:00:00Z', ...over,
} as Trip);
const END = '2027-01-28T08:00:00.000Z'; // 15:00 in Vietnam
const endField = () => screen.queryByLabelText(/Giờ kết thúc dự kiến/) as HTMLInputElement | null;
const dialog = () => within(screen.getByRole('dialog'));
const save = (name = 'Tạo chuyến') => fireEvent.click(dialog().getByRole('button', { name }));

async function openCreate(picked: Booking) {
  bookings.getBookings.mockResolvedValue({ items: [picked], total: 1, skip: 0, limit: 10 });
  render(<TripsPage />);
  fireEvent.click(await screen.findByRole('button', { name: /Tạo chuyến/ }));
  fireEvent.change(screen.getByLabelText('Tìm đơn đặt xe'), { target: { value: 'Khách' } });
  fireEvent.click(dialog().getByRole('button', { name: 'Tìm' }));
  fireEvent.click(await dialog().findByRole('button', { name: /Khách Một/ }));
  await dialog().findByRole('option', { name: /51B-v1/ });
  fireEvent.change(screen.getByLabelText('Xe *'), { target: { value: 'v1' } });
  fireEvent.change(screen.getByLabelText('Tài xế *'), { target: { value: 'd1' } });
  fireEvent.change(screen.getByLabelText('Trạng thái *'), { target: { value: 'PLANNED' } });
}

beforeEach(() => {
  vi.clearAllMocks();
  trips.getTrips.mockResolvedValue({ items: [], total: 0, skip: 0, limit: 20 });
  trips.createTrip.mockResolvedValue(trip());
  bookings.updateBooking.mockImplementation(async (_id, data) => booking({ returnTime: data.returnTime ?? null }));
});
afterEach(cleanup);

describe('TripsPage: the expected end time (P1)', () => {
  it('asks for it when the booking has none, and saves it to the booking before creating the trip', async () => {
    await openCreate(booking());
    save();
    expect(await screen.findByText('Nhập giờ kết thúc dự kiến của đơn')).toBeTruthy();
    fireEvent.change(endField()!, { target: { value: '2027-01-28T10:19' } });
    save();
    expect(await screen.findByText('Giờ kết thúc phải sau giờ khởi hành')).toBeTruthy();
    expect(bookings.updateBooking).not.toHaveBeenCalled();
    expect(trips.createTrip).not.toHaveBeenCalled();

    fireEvent.change(endField()!, { target: { value: '2027-01-28T15:00' } });
    save();
    await waitFor(() => expect(trips.createTrip).toHaveBeenCalledTimes(1));
    expect(bookings.updateBooking).toHaveBeenCalledWith('b0000001-aaaa', { returnTime: END });
    expect(bookings.updateBooking.mock.invocationCallOrder[0]).toBeLessThan(trips.createTrip.mock.invocationCallOrder[0]);
  });

  it('only shows the return time the booking already has', async () => {
    await openCreate(booking({ returnTime: END }));
    expect(endField()).toBeNull();
    expect(dialog().getByText(/Về 28\/01\/2027 15:00/)).toBeTruthy();
    save();
    await waitFor(() => expect(trips.createTrip).toHaveBeenCalledTimes(1));
    expect(bookings.updateBooking).not.toHaveBeenCalled();
  });

  it('keeps the form on a conflict, shows the reason in it and says that the end time was saved', async () => {
    const message = 'Trùng giờ: Xe 51B-v1 và tài xế đã có chuyến #e7d1bdab từ 28/01/2027 10:00 đến 28/01/2027 12:00 (giờ Việt Nam)';
    trips.createTrip.mockRejectedValue(new ApiError(message, 409, { detail: message }, 'CONFLICT'));
    await openCreate(booking());
    fireEvent.change(endField()!, { target: { value: '2027-01-28T15:00' } });
    save();
    const alert = await dialog().findByRole('alert');
    expect(alert.textContent).toContain(message);
    expect(alert.textContent).toContain('đã được lưu vào đơn');
    expect((screen.getByLabelText('Xe *') as HTMLSelectElement).value).toBe('v1');
    save(); // trying again does not write the booking a second time
    await waitFor(() => expect(trips.createTrip).toHaveBeenCalledTimes(2));
    expect(bookings.updateBooking).toHaveBeenCalledTimes(1);
  });

  it('asks for the end when somebody else removed it meanwhile', async () => {
    trips.createTrip.mockRejectedValue(new ApiError('Đơn chưa có giờ về.', 422, { detail: 'x' }, 'TRIP_END_REQUIRED'));
    bookings.getBooking.mockResolvedValue(booking());
    await openCreate(booking({ returnTime: END }));
    save();
    await waitFor(() => expect(endField()).not.toBeNull());
  });

  it('an old trip without an end can be edited, but not given another vehicle', async () => {
    trips.getTrips.mockResolvedValue({ items: [trip()], total: 1, skip: 0, limit: 20 });
    trips.updateTrip.mockResolvedValue(trip({ distanceKm: 5 }));
    bookings.getBooking.mockResolvedValue(booking());
    render(<TripsPage />);
    fireEvent.click(await screen.findByRole('button', { name: /Sửa chuyến/ }));
    await dialog().findByRole('option', { name: /51B-v2/ });
    fireEvent.change(screen.getByLabelText('Xe *'), { target: { value: 'v2' } });
    save('Lưu thay đổi');
    expect(await screen.findByText('Nhập giờ kết thúc dự kiến của đơn')).toBeTruthy();
    fireEvent.change(screen.getByLabelText('Xe *'), { target: { value: 'v1' } });
    fireEvent.change(screen.getByLabelText('Quãng đường (km)'), { target: { value: '5' } });
    save('Lưu thay đổi');
    await waitFor(() => expect(trips.updateTrip).toHaveBeenCalledWith('t0000001-aaaa', { distanceKm: 5 }));
    expect(bookings.updateBooking).not.toHaveBeenCalled();
  });
});

describe('TripsPage: the end shown for a trip (Phase 2.7)', () => {
  const NO_END = /Chưa xác định giờ kết thúc/;
  const HELD = /Xe và tài xế vẫn được giữ lịch/;
  const show = async (t: Trip, b: Booking) => {
    trips.getTrips.mockResolvedValue({ items: [t], total: 1, skip: 0, limit: 20 });
    bookings.getBooking.mockResolvedValue(b);
    render(<TripsPage />);
    await screen.findByText(/Khởi hành 28\/01\/2027 10:19/);
  };

  it('shows the real return time and no warning', async () => {
    await show(trip(), booking({ returnTime: END }));
    expect(screen.getByText(/Về 28\/01\/2027 15:00/)).toBeTruthy();
    expect(screen.queryByText(NO_END)).toBeNull();
    expect(screen.queryByText(HELD)).toBeNull();
  });

  it.each([null, '2027-01-28T03:19:00Z', '2027-01-28T03:00:00Z'])('says the end is unknown and why it matters (return time %s)', async (returnTime) => {
    await show(trip(), booking({ returnTime }));
    expect(screen.getByText(NO_END)).toBeTruthy();
    expect(screen.getByText(HELD)).toBeTruthy();
    expect(screen.queryByText(/Về \d/)).toBeNull();
  });

  it.each(['COMPLETED', 'CANCELLED'])('does not say that a %s trip still holds the vehicle', async (status) => {
    await show(trip({ status }), booking());
    expect(screen.getByText(NO_END)).toBeTruthy();
    expect(screen.queryByText(HELD)).toBeNull();
  });
});
