import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { QueryWrapper } from '@/test/query-wrapper';
import { act, cleanup, fireEvent, render, screen, within } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { SIMULATION_STEP_MS } from '@/components/social/demo-parts';
import { TripFeed } from '@/components/social/trip-feed';
import { socialService, type OperatorDetail, type TripPost } from '@/services/social';
import { MembersPage, OperatorDetailPage, OperatorsPage, TripPage } from './SocialPages';

let role: string | null = 'CUSTOMER';
const toast = vi.fn();
vi.mock('@/context/AuthContext', () => ({
  useAuth: () => ({ status: role ? 'authenticated' : 'anonymous', isAuthenticated: Boolean(role), user: role ? { role } : null }),
}));
vi.mock('@/components/ui/toast', () => ({ useToast: () => ({ toast }) }));
vi.mock('@/services/social', async (importOriginal) => {
  const actual = await importOriginal<typeof import('@/services/social')>();
  return { ...actual, socialService: Object.fromEntries(Object.keys(actual.socialService).map((k) => [k, vi.fn()])) };
});
const svc = vi.mocked(socialService);

const operator = { name: '[DEMO] Sen Đỏ Express', slug: 'demo-sen-do', isDemo: true };
const post = (over: Partial<TripPost> = {}): TripPost => ({
  id: 't1', status: 'OPEN', departureTime: '2026-12-26T01:00:00Z', arrivalTime: '2026-12-26T03:00:00Z', actualStart: null, actualEnd: null,
  operator, interactive: true, route: { id: 'r1', code: 'R1', name: 'Tuyến biển' },
  vehicle: { vehicleType: 'Xe 16 chỗ', seatCapacity: 16, profileId: null, headline: null }, driver: null,
  stops: [0, 1, 2].map((i) => ({ stopOrder: i, stopId: `s${i}`, name: `Bến ${i}`, address: '', plannedTime: '2026-12-26T01:00:00Z', allowPickup: true, allowDropoff: true, arrivedAt: null, departedAt: null, eta: null })),
  delayMinutes: null, seatsAvailable: 4, bookingHint: { fromStopId: 's0', toStopId: 's1', day: '2026-12-25T18:00:00Z' },
  gpsStatus: null, lastPositionAt: null, likeCount: 2, commentCount: 0, viewer: { liked: false, saved: false, myBookingId: null }, ...over,
});
const detail: OperatorDetail = {
  ...operator, followerCount: 4, vehicleCount: 1, driverCount: 1, trips: { upcoming: 4, running: 1, completed: 2 }, ratingAvg: 4.5, ratingCount: 8, isFollowing: null, vehicles: [], drivers: [],
};
const page = <T,>(items: T[]) => ({ items, total: items.length, skip: 0, limit: 10 });
const view = (path: string, element: React.ReactElement, at: string) =>
  render(<MemoryRouter initialEntries={[at]}><Routes><Route path={path} element={element} /></Routes></MemoryRouter>, { wrapper: QueryWrapper });

beforeEach(() => {
  role = 'CUSTOMER';
  vi.resetAllMocks();
  svc.filters.mockResolvedValue({ routes: [], vehicleTypes: [], operators: [{ slug: 'demo-sen-do', name: operator.name }, { slug: 'demo-may-tra', name: '[DEMO] Mây Trà Bus' }] });
  svc.feed.mockResolvedValue(page([post()]));
  svc.comments.mockResolvedValue(page([]));
});
afterEach(() => { cleanup(); vi.useRealTimers(); });

describe('demo site', () => {
  it('marks a demo post, never opens the booking form, and filters by company', async () => {
    view('/', <TripFeed />, '/');
    expect(await screen.findByText('DEMO')).toBeTruthy();
    expect(screen.queryByRole('link', { name: 'Đặt chỗ' })).toBeNull();
    fireEvent.click(screen.getByRole('button', { name: 'Đặt chỗ' }));
    expect(toast).toHaveBeenCalledWith('info', expect.stringContaining('không thể đặt vé'));
    fireEvent.change(screen.getByLabelText('Lọc theo nhà xe'), { target: { value: 'demo-may-tra' } });
    await vi.waitFor(() => expect(svc.feed).toHaveBeenLastCalledWith(expect.objectContaining({ operator: 'demo-may-tra' }), true));
  });

  it('explains instead of calling the API on a trip of another company', async () => {
    svc.feed.mockResolvedValue(page([post({ interactive: false, viewer: null })]));
    view('/', <TripFeed />, '/');
    fireEvent.click(await screen.findByRole('button', { name: 'Thích, 2 lượt' }));
    expect(svc.like).not.toHaveBeenCalled();
    expect(toast).toHaveBeenCalledWith('info', expect.stringContaining('thuộc nhà xe khác'));
  });

  it('simulates only after the visitor turns it on, labelled as not GPS, and can be turned off', async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    svc.trip.mockResolvedValue(post({ status: 'IN_PROGRESS' }));
    view('/trips/:id', <TripPage />, '/trips/t1');
    expect(await screen.findByText('DEMO SIMULATION')).toBeTruthy();
    expect(screen.getByText(/không phải GPS/)).toBeTruthy();
    expect(screen.queryByText(/GPS đang cập nhật/)).toBeNull();
    expect(screen.queryByText('Vị trí mô phỏng (DEMO)')).toBeNull();
    fireEvent.click(screen.getByRole('button', { name: 'Bật mô phỏng' }));
    const at = () => screen.getByText('Vị trí mô phỏng (DEMO)').closest('li')?.textContent ?? '';
    expect(at()).toContain('Bến 0');
    await act(async () => { await vi.advanceTimersByTimeAsync(SIMULATION_STEP_MS + 50); });
    expect(at()).toContain('Bến 1');
    fireEvent.click(screen.getByRole('button', { name: 'Tắt mô phỏng' }));
    expect(screen.queryByText('Vị trí mô phỏng (DEMO)')).toBeNull();
  });

  it('has no simulation, picture or demo tag for a real company', async () => {
    svc.trip.mockResolvedValue(post({ status: 'IN_PROGRESS', operator: { name: 'Nhà xe Thật', slug: null, isDemo: false } }));
    const { container } = view('/trips/:id', <TripPage />, '/trips/t1');
    expect(await screen.findByText('ĐANG HOẠT ĐỘNG')).toBeTruthy();
    expect(screen.queryByText('DEMO SIMULATION')).toBeNull();
    expect(screen.queryByText('DEMO')).toBeNull();
    expect(container.querySelector('img[src^="/demo/"]')).toBeNull();
  });

  it('shows the companies, and a company page without a follow button for a foreign account', async () => {
    svc.operators.mockResolvedValue([detail]);
    svc.operatorDetail.mockResolvedValue(detail);
    const list = view('/operators', <OperatorsPage />, '/operators');
    expect((await screen.findByRole('link', { name: 'Xem trang nhà xe' })).getAttribute('href')).toBe('/operators/demo-sen-do');
    list.unmount();
    view('/operators/:slug', <OperatorDetailPage />, '/operators/demo-sen-do');
    expect(await screen.findByRole('heading', { level: 1, name: operator.name })).toBeTruthy();
    expect(screen.queryByRole('button', { name: 'Theo dõi nhà xe' })).toBeNull();
    expect(screen.queryByLabelText('Lọc theo nhà xe')).toBeNull();
  });

  it('lists fictional members by role, and an empty state on a real site', async () => {
    const m = (name: string, r: 'DRIVER' | 'CUSTOMER') => ({ name, role: r, area: 'Hà Nội', bio: 'x', avatar: '01', operator, joinedAt: '2026-01-01T00:00:00Z' });
    svc.members.mockResolvedValueOnce([m('An', 'DRIVER'), m('Bình', 'CUSTOMER')]);
    const first = view('/', <MembersPage />, '/');
    expect(await screen.findByText('Bình')).toBeTruthy();
    fireEvent.click(within(screen.getByRole('group', { name: 'Lọc theo vai trò' })).getByRole('button', { name: 'Tài xế' }));
    expect(screen.queryByText('Bình')).toBeNull();
    first.unmount();
    svc.members.mockResolvedValueOnce([]);
    view('/', <MembersPage />, '/');
    expect(await screen.findByText('Chưa có thành viên công khai')).toBeTruthy();
  });
});
