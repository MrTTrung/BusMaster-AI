import { afterEach, describe, expect, it, vi } from 'vitest';
import { act, cleanup, render, renderHook, screen } from '@testing-library/react';
import { LiveTripPanel } from './live-trip-panel';
import { useLocationSharing, SEND_EVERY_MS } from './use-location-sharing';
import { mobilityService, type LiveTrip } from '@/services/mobility';

afterEach(() => { cleanup(); vi.restoreAllMocks(); vi.useRealTimers(); });

const live = (over: Partial<LiveTrip> = {}): LiveTrip => ({
  rideTripId: 't1', routeName: 'Tuyến biển', status: 'IN_PROGRESS', freshness: 'LIVE', locationAgeSeconds: 20,
  location: { lat: '10.7626', lng: '106.6601', accuracyM: '12', recordedAt: '2026-12-25T01:00:00Z' },
  estimateBasis: 'schedule_with_observed_delay', delayMinutes: 30, pickupOrder: 1, dropoffOrder: 2,
  stops: [
    { stopOrder: 0, stopName: 'Bến A', plannedTime: '2026-12-25T00:00:00Z', arrivedAt: '2026-12-25T00:25:00Z', departedAt: '2026-12-25T00:30:00Z', eta: null },
    { stopOrder: 1, stopName: 'Bến B', plannedTime: '2026-12-25T01:00:00Z', arrivedAt: null, departedAt: null, eta: '2026-12-25T01:30:00Z' },
    { stopOrder: 2, stopName: 'Bến C', plannedTime: '2026-12-25T02:00:00Z', arrivedAt: null, departedAt: null, eta: '2026-12-25T02:30:00Z' },
  ],
  ...over,
});

describe('LiveTripPanel', () => {
  it('shows freshness, the real position time, delay and how ETA was estimated', async () => {
    render(<LiveTripPanel load={() => Promise.resolve(live())} />);
    expect(await screen.findByText(/Đang cập nhật · 20 giây trước/)).toBeTruthy();
    expect(screen.getByText(/Trễ khoảng 30 phút/)).toBeTruthy();
    expect(screen.getByText('Điểm đón')).toBeTruthy();
    expect(screen.getByText(/lịch tuyến \+ độ trễ đo được/)).toBeTruthy();
    expect(screen.getByText(/Đã rời/)).toBeTruthy();
  });

  it('says plainly when there is no signal or it is stale', async () => {
    const { unmount } = render(<LiveTripPanel load={() => Promise.resolve(live({ freshness: 'NO_SIGNAL', location: null, locationAgeSeconds: null }))} />);
    expect(await screen.findByText('Chưa có tín hiệu')).toBeTruthy();
    expect(screen.getByText(/chưa gửi vị trí/)).toBeTruthy();
    unmount();
    render(<LiveTripPanel load={() => Promise.resolve(live({ freshness: 'STALE', locationAgeSeconds: 600 }))} />);
    expect(await screen.findByText(/Tín hiệu cũ · 10 phút trước/)).toBeTruthy();
  });

  it('shows the backend refusal (trip not running) with a retry', async () => {
    render(<LiveTripPanel load={() => Promise.reject(new Error('Live tracking is only available while the trip is in progress'))} />);
    expect(await screen.findByRole('button', { name: /thử lại/i })).toBeTruthy();
  });
});

describe('useLocationSharing', () => {
  const install = () => {
    let success: PositionCallback = () => undefined;
    let failure: PositionErrorCallback = () => undefined;
    const geo = {
      watchPosition: vi.fn((s: PositionCallback, e: PositionErrorCallback) => { success = s; failure = e; return 7; }),
      clearWatch: vi.fn(),
    };
    Object.defineProperty(navigator, 'geolocation', { value: geo, configurable: true });
    const position = (ts: number) => ({ coords: { latitude: 10.1, longitude: 106.2, accuracy: 8 }, timestamp: ts } as GeolocationPosition);
    return { geo, emit: (ts: number) => success(position(ts)), deny: () => failure({ code: 1, PERMISSION_DENIED: 1 } as GeolocationPositionError) };
  };

  it('does nothing until switched on, then sends real positions at most every interval', async () => {
    const { geo, emit } = install();
    const send = vi.spyOn(mobilityService, 'reportLocation').mockResolvedValue({});
    const { result, rerender } = renderHook(({ on }) => useLocationSharing('t1', on), { initialProps: { on: false } });
    expect(geo.watchPosition).not.toHaveBeenCalled();
    rerender({ on: true });
    expect(result.current.kind).toBe('waiting');
    vi.spyOn(Date, 'now').mockReturnValue(1_000_000);
    await act(async () => { emit(999_000); });
    await act(async () => { emit(999_500); }); // within the interval: dropped
    expect(send).toHaveBeenCalledTimes(1);
    expect(send).toHaveBeenCalledWith('t1', expect.objectContaining({ lat: 10.1, lng: 106.2, accuracyM: 8, recordedAt: new Date(999_000).toISOString() }));
    vi.spyOn(Date, 'now').mockReturnValue(1_000_000 + SEND_EVERY_MS);
    await act(async () => { emit(1_015_000); });
    expect(send).toHaveBeenCalledTimes(2);
    expect(result.current.kind).toBe('sharing');
    rerender({ on: false });
    expect(geo.clearWatch).toHaveBeenCalledWith(7);
  });

  it('reports a denied permission', async () => {
    const { deny } = install();
    const { result } = renderHook(() => useLocationSharing('t1', true));
    await act(async () => { deny(); });
    expect(result.current.kind).toBe('denied');
  });
});
