import { afterEach, describe, expect, it, vi } from 'vitest';
import { apiClient } from '@/lib/api-client';
import { formatVnd, mobilityService, validateRouteStops } from './mobility';

afterEach(() => vi.restoreAllMocks());

describe('validateRouteStops', () => {
  const s = (stopId: string, minutesFromStart: number) => ({ stopId, minutesFromStart });
  it('accepts an ordered route', () => {
    expect(validateRouteStops([s('a', 0), s('b', 30), s('c', 45)])).toBeNull();
  });
  it('mirrors the backend rules', () => {
    expect(validateRouteStops([s('a', 0)])).toMatch(/ít nhất 2/);
    expect(validateRouteStops([s('a', 0), s('a', 10)])).toMatch(/một lần/);
    expect(validateRouteStops([s('a', 5), s('b', 10)])).toMatch(/0 phút/);
    expect(validateRouteStops([s('a', 0), s('b', 10), s('c', 10)])).toMatch(/tăng dần/);
    expect(validateRouteStops([s('a', 0), s('b', NaN)])).toMatch(/tăng dần/);
  });
});

describe('mobilityService', () => {
  it('maps the public search allow-list and keeps a missing fare as null', async () => {
    const get = vi.spyOn(apiClient, 'get').mockResolvedValue([{
      ride_trip_id: 't1', route_code: 'R1', route_name: 'Sài Gòn - Vũng Tàu', status: 'OPEN', vehicle_type: 'Limousine',
      seat_capacity: 9, pickup_stop_id: 'a', dropoff_stop_id: 'b', pickup_time: '2026-12-25T01:00:00Z',
      dropoff_time: '2026-12-25T03:00:00Z', available_seats: 4, fare_per_seat: null,
    }]);
    const [trip] = await mobilityService.searchTrips({ fromStopId: 'a', toStopId: 'b', on: '2026-12-25' });
    expect(get).toHaveBeenCalledWith('/api/v1/mobility/public/trips?from_stop_id=a&to_stop_id=b&on=2026-12-25');
    expect(trip).toMatchObject({ rideTripId: 't1', availableSeats: 4, farePerSeat: null, routeName: 'Sài Gòn - Vũng Tàu' });
  });

  it('sends a booking without seat numbers or company id', async () => {
    const post = vi.spyOn(apiClient, 'post').mockResolvedValue({
      id: 'k1', ride_trip_id: 't1', customer_id: 'c1', pickup_stop_id: 'a', dropoff_stop_id: 'b', pickup_name: 'A',
      dropoff_name: 'B', pickup_time: '', dropoff_time: '', seats: 2, seat_numbers: [1, 2], fare_per_seat: '100000',
      total_amount: '200000', status: 'BOOKED', trip_status: 'OPEN', created_at: '',
    });
    const booking = await mobilityService.createBooking({ rideTripId: 't1', pickupStopId: 'a', dropoffStopId: 'b', seats: 2 });
    expect(post).toHaveBeenCalledWith('/api/v1/mobility/bookings', { ride_trip_id: 't1', pickup_stop_id: 'a', dropoff_stop_id: 'b', seats: 2 });
    expect(booking.seatNumbers).toEqual([1, 2]);
    expect(booking.totalAmount).toBe('200000');
  });

  it('sends a customer cancel without a reason and a staff cancel with one', async () => {
    const post = vi.spyOn(apiClient, 'post').mockResolvedValue({ id: 'k1', seat_numbers: [] });
    await mobilityService.cancelBooking('k1');
    await mobilityService.cancelBooking('k1', '  Khách gọi huỷ ');
    expect(post).toHaveBeenNthCalledWith(1, '/api/v1/mobility/bookings/k1/cancel', {});
    expect(post).toHaveBeenNthCalledWith(2, '/api/v1/mobility/bookings/k1/cancel', { reason: 'Khách gọi huỷ' });
  });
});

describe('formatVnd', () => {
  it('formats or shows a dash', () => {
    expect(formatVnd(null)).toBe('—');
    expect(formatVnd('150000')).toMatch(/150[.,]000/);
  });
});
