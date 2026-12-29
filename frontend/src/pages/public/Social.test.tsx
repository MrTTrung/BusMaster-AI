import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { QueryWrapper } from '@/test/query-wrapper';
import { act, cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { SocialModerationPage } from '@/pages/admin/SocialModerationPage';
import { FEED_POLL_MS, TripFeed } from '@/components/social/trip-feed';
import { NotificationBell } from '@/components/social/notification-bell';
import { ApiError } from '@/lib/api-client';
import { bookingLink, camel, socialService, type CommentReport, type CommentThread, type TripPost } from '@/services/social';
import { NotificationsPage, OperatorPage, TripPage } from './SocialPages';
import { RideSearchPage } from './SharedRidePages';
import { mobilityService } from '@/services/mobility';

let role: string | null = 'CUSTOMER';
const toast = vi.fn();
const navigate = vi.fn();
vi.mock('@/context/AuthContext', () => ({
  useAuth: () => ({ status: role ? 'authenticated' : 'anonymous', isAuthenticated: Boolean(role), user: role ? { role } : null }),
}));
vi.mock('@/components/ui/toast', () => ({ useToast: () => ({ toast }) }));
vi.mock('react-router-dom', async (importOriginal) => ({
  ...(await importOriginal<typeof import('react-router-dom')>()), useNavigate: () => navigate,
}));
vi.mock('@/services/social', async (importOriginal) => {
  const actual = await importOriginal<typeof import('@/services/social')>();
  return { ...actual, socialService: Object.fromEntries(Object.keys(actual.socialService).map((k) => [k, vi.fn()])) };
});
const svc = vi.mocked(socialService);

const post = (over: Partial<TripPost> = {}): TripPost => ({
  id: 't1', status: 'OPEN', departureTime: '2026-12-26T01:00:00Z', arrivalTime: '2026-12-26T03:00:00Z', actualStart: null, actualEnd: null,
  operator: { name: 'Nhà xe Thử', slug: null, isDemo: false }, interactive: true, route: { id: 'r1', code: 'R1', name: 'Tuyến biển' },
  vehicle: { vehicleType: 'Limousine', seatCapacity: 9, profileId: null, headline: null }, driver: null,
  stops: [0, 1].map((i) => ({ stopOrder: i, stopId: `s${i}`, name: `Bến ${i}`, address: '', plannedTime: '2026-12-26T01:00:00Z', allowPickup: true, allowDropoff: true, arrivedAt: null, departedAt: null, eta: null })),
  delayMinutes: null, seatsAvailable: 4, bookingHint: { fromStopId: 's0', toStopId: 's1', day: '2026-12-25T18:00:00Z' },
  gpsStatus: null, lastPositionAt: null, likeCount: 2, commentCount: 0, viewer: { liked: false, saved: false, myBookingId: null }, ...over,
});
const page = <T,>(items: T[], total = items.length) => ({ items, total, skip: 0, limit: 10 });
const comment = (over: Partial<CommentThread> = {}): CommentThread => ({
  id: 'c1', rideTripId: 't1', parentId: null, body: 'Có wifi không?', status: 'VISIBLE', author: { label: 'Khách hàng #A1B2C3', kind: 'CUSTOMER', avatar: null },
  createdAt: '2026-12-25T01:00:00Z', editedAt: null, replyCount: 0, isMine: false, replies: [], ...over,
});
const view = (ui: React.ReactElement, at = '/') => render(<MemoryRouter initialEntries={[at]}>{ui}</MemoryRouter>, { wrapper: QueryWrapper });
const tripPage = () => view(<Routes><Route path="/trips/:id" element={<TripPage />} /></Routes>, '/trips/t1');

beforeEach(() => {
  role = 'CUSTOMER';
  vi.resetAllMocks();
  svc.filters.mockResolvedValue({ routes: [{ id: 'r1', code: 'R1', name: 'Tuyến biển' }], vehicleTypes: ['Limousine'], operators: [] });
  svc.feed.mockResolvedValue(page([post()]));
  svc.trip.mockResolvedValue(post());
  svc.comments.mockResolvedValue(page<CommentThread>([]));
});
afterEach(() => { cleanup(); vi.useRealTimers(); vi.restoreAllMocks(); });

describe('social service helpers', () => {
  it('maps nested snake_case and builds the booking link in the business timezone', () => {
    expect(camel({ like_count: 1, stops: [{ planned_time: 'x', allow_pickup: true }], driver: null }))
      .toEqual({ likeCount: 1, stops: [{ plannedTime: 'x', allowPickup: true }], driver: null });
    // 18:00Z on the 25th is already the 26th in Vietnam.
    expect(bookingLink({ fromStopId: 'a', toStopId: 'b', day: '2026-12-25T18:00:00Z' })).toBe('/rides?from=a&to=b&day=2026-12-26');
  });
});

describe('TripFeed', () => {
  it('shows a post with a booking link and filters by status', async () => {
    view(<TripFeed />);
    expect(await screen.findByRole('link', { name: 'Tuyến biển' })).toBeTruthy();
    expect(screen.getByRole('link', { name: 'Đặt chỗ' }).getAttribute('href')).toBe('/rides?from=s0&to=s1&day=2026-12-26');
    expect(screen.queryByText('ĐANG HOẠT ĐỘNG')).toBeNull();
    svc.feed.mockResolvedValue(page<TripPost>([]));
    fireEvent.click(screen.getByRole('button', { name: 'Đang hoạt động' }));
    expect(await screen.findByText('Không có chuyến phù hợp bộ lọc')).toBeTruthy();
    expect(svc.feed).toHaveBeenLastCalledWith(expect.objectContaining({ statuses: ['IN_PROGRESS'], skip: 0 }), true);
  });

  it('shows an error with retry, and an empty state without invented trips', async () => {
    svc.feed.mockRejectedValueOnce(new ApiError('Máy chủ lỗi', 500));
    view(<TripFeed />);
    expect(await screen.findByText('Máy chủ lỗi')).toBeTruthy();
    svc.feed.mockResolvedValue(page<TripPost>([]));
    fireEvent.click(screen.getByRole('button', { name: /Thử lại/ }));
    expect(await screen.findByText('Chưa có chuyến nào được đăng')).toBeTruthy();
  });

  it('likes with the count of the server; a visitor is sent to sign in', async () => {
    svc.like.mockResolvedValue({ active: true, count: 3 });
    const first = view(<TripFeed />);
    fireEvent.click(await screen.findByRole('button', { name: 'Thích, 2 lượt' }));
    const liked = await screen.findByRole('button', { name: 'Thích, 3 lượt' });
    expect(liked.getAttribute('aria-pressed')).toBe('true');
    first.unmount();
    role = null;
    svc.feed.mockResolvedValue(page([post({ viewer: null })]));
    view(<TripFeed />);
    fireEvent.click(await screen.findByRole('button', { name: 'Thích, 2 lượt' }));
    expect(navigate).toHaveBeenCalledWith('/login?redirect=%2Ftrips%2Ft1');
    expect(svc.like).toHaveBeenCalledTimes(1);
  });

  it('stops claiming a live position when a running trip cannot be refreshed', async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    svc.feed.mockResolvedValue(page([post({ status: 'IN_PROGRESS', gpsStatus: 'LIVE', lastPositionAt: '2026-12-26T01:10:00Z' })]));
    svc.trip.mockRejectedValue(new ApiError('mất mạng', 0));
    view(<TripFeed />);
    expect(await screen.findByText('ĐANG HOẠT ĐỘNG')).toBeTruthy();
    expect(screen.getByText(/GPS đang cập nhật/)).toBeTruthy();
    await act(async () => { await vi.advanceTimersByTimeAsync(FEED_POLL_MS + 50); });
    expect(screen.queryByText(/GPS đang cập nhật/)).toBeNull();
    expect(screen.getByText(/GPS tín hiệu cũ/)).toBeTruthy();
  });
});

describe('TripPage', () => {
  it('posts a comment, replies, and reports only others', async () => {
    svc.comments.mockResolvedValue(page([comment(), comment({ id: 'c2', body: 'Của tôi', isMine: true })]));
    svc.comment.mockResolvedValue(comment());
    svc.report.mockResolvedValue(undefined);
    tripPage();
    expect(await screen.findByText('Có wifi không?')).toBeTruthy();
    expect(screen.getAllByRole('button', { name: 'Báo cáo' })).toHaveLength(1);
    expect(screen.getAllByRole('button', { name: 'Sửa' })).toHaveLength(1);
    fireEvent.change(screen.getByLabelText('Viết bình luận hoặc hỏi nhà xe'), { target: { value: 'Xin chào' } });
    fireEvent.click(screen.getByRole('button', { name: 'Gửi' }));
    await waitFor(() => expect(svc.comment).toHaveBeenCalledWith('t1', 'Xin chào'));
    fireEvent.click(screen.getByRole('button', { name: 'Báo cáo' }));
    const dialog = await screen.findByRole('dialog');
    fireEvent.change(within(dialog).getByLabelText('Lý do báo cáo'), { target: { value: 'ABUSE' } });
    fireEvent.click(within(dialog).getByRole('button', { name: 'Gửi báo cáo' }));
    await waitFor(() => expect(svc.report).toHaveBeenCalledWith('c1', 'ABUSE', ''));
  });

  it('keeps the text and shows the reason when a comment is refused', async () => {
    svc.comment.mockRejectedValue(new ApiError('Bạn bình luận quá nhanh.', 429, null, 'COMMENT_RATE_LIMITED'));
    tripPage();
    const box = await screen.findByLabelText('Viết bình luận hoặc hỏi nhà xe') as HTMLTextAreaElement;
    fireEvent.change(box, { target: { value: 'Xin chào' } });
    fireEvent.click(screen.getByRole('button', { name: 'Gửi' }));
    expect(await screen.findByText('Bạn bình luận quá nhanh.')).toBeTruthy();
    expect(box.value).toBe('Xin chào');
  });

  it('opens the exact live view only for a passenger with a booking', async () => {
    const live = vi.spyOn(mobilityService, 'bookingLive').mockRejectedValue(new ApiError('x', 500));
    svc.trip.mockResolvedValue(post({ status: 'IN_PROGRESS', gpsStatus: 'LIVE' }));
    const first = tripPage();
    await screen.findByText('ĐANG HOẠT ĐỘNG');
    expect(live).not.toHaveBeenCalled();
    first.unmount();
    svc.trip.mockResolvedValue(post({ status: 'IN_PROGRESS', gpsStatus: 'LIVE', viewer: { liked: false, saved: false, myBookingId: 'b1' } }));
    tripPage();
    expect(await screen.findByText('Theo dõi chuyến của bạn')).toBeTruthy();
    expect(live).toHaveBeenCalledWith('b1');
  });
});

describe('Operator, notifications, moderation', () => {
  it('follows the operator', async () => {
    svc.operator.mockResolvedValue({ name: 'Nhà xe Thử', slug: null, isDemo: false, followerCount: 1, vehicleCount: 2, driverCount: 3, trips: { upcoming: 1, running: 0, completed: 5 }, ratingAvg: null, ratingCount: 0, isFollowing: false });
    svc.follow.mockResolvedValue({ active: true, count: 2 });
    view(<OperatorPage />);
    fireEvent.click(await screen.findByRole('button', { name: 'Theo dõi nhà xe' }));
    expect(await screen.findByRole('button', { name: 'Đang theo dõi' })).toBeTruthy();
    expect(screen.getByText('Chưa có đánh giá')).toBeTruthy();
  });

  it('shows the unread count and marks a notification read when opened', async () => {
    svc.unreadCount.mockResolvedValue(2);
    svc.markRead.mockResolvedValue(undefined);
    svc.notifications.mockResolvedValue(page([{ id: 'n1', kind: 'trip.opened', title: 'Chuyến mới: Tuyến biển', body: null, link: '/trips/t1', rideTripId: 't1', createdAt: '2026-12-25T01:00:00Z', readAt: null }]));
    view(<><NotificationBell /><NotificationsPage /></>);
    expect(await screen.findByRole('link', { name: 'Thông báo, 2 chưa đọc' })).toBeTruthy();
    fireEvent.click(await screen.findByRole('button', { name: /Chuyến mới: Tuyến biển/ }));
    await waitFor(() => expect(navigate).toHaveBeenCalledWith('/trips/t1'));
    expect(svc.markRead).toHaveBeenCalledWith('n1');
  });

  const report: CommentReport = {
    id: 'r1', reason: 'ABUSE', note: null, status: 'OPEN', createdAt: '2026-12-25T01:00:00Z', handledAt: null,
    comment: { id: 'c1', body: 'Nội dung xấu', status: 'VISIBLE', moderationReason: null, author: null, createdAt: '2026-12-25T01:00:00Z' },
    trip: { id: 't1', departureTime: '2026-12-26T01:00:00Z', branchId: 'b' },
  };
  it('lets STAFF read but only ADMIN hide, with a reason', async () => {
    svc.reports.mockResolvedValue([report]);
    svc.hide.mockResolvedValue(undefined);
    role = 'STAFF';
    const staff = view(<SocialModerationPage />);
    expect(await screen.findByText('Nội dung xấu')).toBeTruthy();
    expect(screen.queryByRole('button', { name: 'Ẩn bình luận' })).toBeNull();
    staff.unmount();
    role = 'ADMIN';
    view(<SocialModerationPage />);
    fireEvent.click(await screen.findByRole('button', { name: 'Ẩn bình luận' }));
    const dialog = await screen.findByRole('dialog');
    const confirm = within(dialog).getByRole('button', { name: 'Ẩn bình luận' }) as HTMLButtonElement;
    expect(confirm.disabled).toBe(true);
    fireEvent.change(within(dialog).getByLabelText('Lý do ẩn'), { target: { value: 'Xúc phạm' } });
    fireEvent.click(confirm);
    await waitFor(() => expect(svc.hide).toHaveBeenCalledWith('c1', 'Xúc phạm'));
  });
});

describe('RideSearchPage from a post', () => {
  it('searches at once with the stops and day of the link', async () => {
    vi.spyOn(mobilityService, 'publicStops').mockResolvedValue([{ id: 'a', code: 'A', name: 'Bến A', address: '' }, { id: 'b', code: 'B', name: 'Bến B', address: '' }]);
    const search = vi.spyOn(mobilityService, 'searchTrips').mockResolvedValue([]);
    view(<RideSearchPage />, '/rides?from=a&to=b&day=2026-12-26');
    await waitFor(() => expect(search).toHaveBeenCalledWith({ fromStopId: 'a', toStopId: 'b', on: '2026-12-26' }));
    expect(search).toHaveBeenCalledTimes(1);
  });
});
