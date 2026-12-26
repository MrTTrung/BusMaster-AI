import { apiClient } from '@/lib/api-client';
import type { RideTripStatus } from '@/services/mobility';
import type { ShowcaseDriver, ShowcaseVehicle } from '@/services/showcase';

/* Social Mobility (docs/enterprise/SOCIAL_MOBILITY_SPEC.md, contract §19).
 * A post is a real Shared Ride trip. Coordinates are never part of a post. */

export type GpsStatus = 'LIVE' | 'STALE' | 'NO_SIGNAL';
export type FeedStatus = Exclude<RideTripStatus, 'CANCELLED'>;
export type ReportReason = 'SPAM' | 'ABUSE' | 'PRIVACY' | 'IMPERSONATION' | 'OTHER';
export type ReportStatus = 'OPEN' | 'ACTIONED' | 'DISMISSED';

export const REPORT_REASON_LABELS: Record<ReportReason, string> = {
  SPAM: 'Spam, quảng cáo', ABUSE: 'Xúc phạm, quấy rối', PRIVACY: 'Lộ thông tin cá nhân', IMPERSONATION: 'Mạo danh', OTHER: 'Lý do khác',
};
export const REPORT_STATUS_LABELS: Record<ReportStatus, string> = { OPEN: 'Chờ xử lý', ACTIONED: 'Đã ẩn bình luận', DISMISSED: 'Đã bỏ qua' };

export interface PostStop {
  stopOrder: number; stopId: string; name: string; address: string; plannedTime: string; allowPickup: boolean; allowDropoff: boolean;
  arrivedAt: string | null; departedAt: string | null; eta: string | null;
}
/** slug is set for demo companies only. */
export interface PostOperator { name: string; slug: string | null; isDemo: boolean }
export interface TripPost {
  id: string; status: RideTripStatus; departureTime: string; arrivalTime: string; actualStart: string | null; actualEnd: string | null;
  operator: PostOperator;
  route: { id: string; code: string; name: string };
  vehicle: { vehicleType: string; seatCapacity: number; profileId: string | null; headline: string | null };
  driver: { profileId: string; displayName: string } | null;
  stops: PostStop[]; delayMinutes: number | null; seatsAvailable: number | null;
  bookingHint: { fromStopId: string; toStopId: string; day: string } | null;
  gpsStatus: GpsStatus | null; lastPositionAt: string | null; likeCount: number; commentCount: number;
  viewer: { liked: boolean; saved: boolean; myBookingId: string | null } | null;
  /** False on a trip of another demo company: an account acts in its own company only. */
  interactive: boolean;
}
export interface Page<T> { items: T[]; total: number; skip: number; limit: number }
export interface FeedFilters { routes: { id: string; code: string; name: string }[]; vehicleTypes: string[]; operators: { slug: string; name: string }[] }
export interface FeedQuery { statuses?: FeedStatus[]; routeId?: string; vehicleType?: string; operator?: string; driver?: string; skip?: number; limit?: number }
export interface Toggle { active: boolean; count: number }
export interface Author { label: string; kind: 'CUSTOMER' | 'DRIVER' | 'OPERATOR'; avatar: string | null }
export interface SocialComment {
  id: string; rideTripId: string; parentId: string | null; body: string | null; status: 'VISIBLE' | 'HIDDEN' | 'DELETED';
  author: Author; createdAt: string; editedAt: string | null; replyCount: number; isMine: boolean;
}
export interface CommentThread extends SocialComment { replies: SocialComment[] }
export interface MyComment extends SocialComment { moderationReason: string | null }
export interface CommentReport {
  id: string; reason: ReportReason; note: string | null; status: ReportStatus; createdAt: string; handledAt: string | null;
  comment: { id: string; body: string; status: 'VISIBLE' | 'HIDDEN' | 'DELETED'; moderationReason: string | null; author: Author | null; createdAt: string };
  trip: { id: string; departureTime: string; branchId: string };
}
export interface OperatorProfile {
  name: string; slug: string | null; isDemo: boolean; followerCount: number; vehicleCount: number; driverCount: number;
  trips: { upcoming: number; running: number; completed: number }; ratingAvg: number | null; ratingCount: number; isFollowing: boolean | null;
}
export interface OperatorDetail extends OperatorProfile { vehicles: ShowcaseVehicle[]; drivers: ShowcaseDriver[] }
export interface Member {
  name: string; role: 'ADMIN' | 'STAFF' | 'DRIVER' | 'CUSTOMER'; area: string; bio: string; avatar: string; operator: PostOperator; joinedAt: string;
}
export interface AppNotification {
  id: string; kind: string; title: string; body: string | null; link: string | null; rideTripId: string | null; createdAt: string; readAt: string | null;
}

/** snake_case wire object -> camelCase. Values are untouched. */
export const camel = <T,>(wire: unknown): T => {
  if (Array.isArray(wire)) return wire.map((w) => camel(w)) as T;
  if (wire && typeof wire === 'object') {
    return Object.fromEntries(Object.entries(wire).map(([k, v]) => [k.replace(/_([a-z])/g, (_, c: string) => c.toUpperCase()), camel(v)])) as T;
  }
  return wire as T;
};

const BASE = '/api/v1/social';
const enc = encodeURIComponent;
/** Visitors read the public company's feed; accounts read their own company with their own like/save state. */
const read = async <T,>(path: string, signedIn: boolean) =>
  camel<T>(await apiClient.get(`${BASE}${signedIn ? '' : '/public'}${path}`, { auth: signedIn }));
const toggle = async (path: string, on: boolean) =>
  camel<Toggle>(on ? await apiClient.put(`${BASE}${path}`, {}) : await apiClient.delete(`${BASE}${path}`));

export const socialService = {
  feed(q: FeedQuery, signedIn: boolean) {
    const p = new URLSearchParams();
    q.statuses?.forEach((s) => p.append('status', s));
    if (q.routeId) p.set('route_id', q.routeId);
    if (q.vehicleType) p.set('vehicle_type', q.vehicleType);
    if (q.operator) p.set('operator', q.operator);
    if (q.driver) p.set('driver_id', q.driver);
    p.set('skip', String(q.skip ?? 0));
    p.set('limit', String(q.limit ?? 10));
    return read<Page<TripPost>>(`/feed?${p.toString()}`, signedIn);
  },
  filters: (signedIn: boolean) => read<FeedFilters>('/filters', signedIn),
  trip: (id: string, signedIn: boolean) => read<TripPost>(`/trips/${enc(id)}`, signedIn),
  like: (tripId: string, on: boolean) => toggle(`/trips/${enc(tripId)}/like`, on),
  save: (tripId: string, on: boolean) => toggle(`/trips/${enc(tripId)}/save`, on),
  async saved() { return camel<TripPost[]>(await apiClient.get(`${BASE}/me/saved`)); },
  // comments
  comments: (tripId: string, signedIn: boolean, skip = 0, limit = 20) =>
    read<Page<CommentThread>>(`/trips/${enc(tripId)}/comments?skip=${skip}&limit=${limit}`, signedIn),
  async comment(tripId: string, body: string, parentId?: string) {
    return camel<SocialComment>(await apiClient.post(`${BASE}/trips/${enc(tripId)}/comments`, { body: body.trim(), ...(parentId ? { parent_id: parentId } : {}) }));
  },
  async editComment(id: string, body: string) { return camel<SocialComment>(await apiClient.patch(`${BASE}/comments/${enc(id)}`, { body: body.trim() })); },
  async deleteComment(id: string) { await apiClient.delete(`${BASE}/comments/${enc(id)}`); },
  async myComments() { return camel<MyComment[]>(await apiClient.get(`${BASE}/me/comments`)); },
  async report(id: string, reason: ReportReason, note: string) {
    await apiClient.post(`${BASE}/comments/${enc(id)}/report`, { reason, note: note.trim() || null });
  },
  // moderation
  async reports(status?: ReportStatus) { return camel<CommentReport[]>(await apiClient.get(`${BASE}/moderation/reports${status ? `?status=${status}` : ''}`)); },
  async hide(commentId: string, reason: string) { await apiClient.post(`${BASE}/moderation/comments/${enc(commentId)}/hide`, { reason: reason.trim() }); },
  async unhide(commentId: string) { await apiClient.post(`${BASE}/moderation/comments/${enc(commentId)}/unhide`, {}); },
  async dismiss(reportId: string) { await apiClient.post(`${BASE}/moderation/reports/${enc(reportId)}/dismiss`, {}); },
  // operator
  operator: (signedIn: boolean) => read<OperatorProfile>('/operator', signedIn),
  operators: (signedIn: boolean) => read<OperatorProfile[]>('/operators', signedIn),
  operatorDetail: (slug: string, signedIn: boolean) => read<OperatorDetail>(`/operators/${enc(slug)}`, signedIn),
  /** Fictional members of the demo site; empty on a real one. */
  members: () => read<Member[]>('/members', false),
  follow: (on: boolean) => toggle('/operator/follow', on),
  // notifications
  async notifications(unreadOnly = false, skip = 0, limit = 20) {
    return camel<Page<AppNotification>>(await apiClient.get(`${BASE}/notifications?unread_only=${unreadOnly}&skip=${skip}&limit=${limit}`));
  },
  async unreadCount() { return (await apiClient.get<{ unread: number }>(`${BASE}/notifications/unread-count`)).unread; },
  async markRead(id: string) { await apiClient.post(`${BASE}/notifications/${enc(id)}/read`, {}); },
  async markAllRead() { await apiClient.post(`${BASE}/notifications/read-all`, {}); },
};

/** Search page prefilled with the trip's own stops and day (business timezone). */
export const bookingLink = (hint: NonNullable<TripPost['bookingHint']>) => {
  const day = new Date(new Date(hint.day).getTime() + 7 * 3600_000).toISOString().slice(0, 10); // Asia/Ho_Chi_Minh
  return `/rides?${new URLSearchParams({ from: hint.fromStopId, to: hint.toStopId, day }).toString()}`;
};
