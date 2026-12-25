import React, { useCallback, useEffect, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { ArrowLeft, Bell, Bookmark, MessageCircle } from 'lucide-react';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { EmptyState } from '@/components/ui/empty-state';
import { ErrorState } from '@/components/ui/error-state';
import { Skeleton } from '@/components/ui/skeleton';
import { useToast } from '@/components/ui/toast';
import { LiveTripPanel } from '@/components/domain/live-trip-panel';
import { LoadState, Section, useList } from '@/components/domain/ride-parts';
import { Comments } from '@/components/social/comments';
import { NOTIFICATIONS_READ_EVENT } from '@/components/social/notification-bell';
import { OperatorCard } from '@/components/social/operator-card';
import { RouteDiagram, RouteFullscreen } from '@/components/social/route-progress';
import { FEED_POLL_MS, FeedSkeleton, TripFeed, withoutLiveClaim } from '@/components/social/trip-feed';
import { BookButton, PostActions, PostHeader, TripPostCard } from '@/components/social/trip-post-card';
import { useAuth } from '@/context/AuthContext';
import { getErrorMessage } from '@/lib/api-client';
import { cn } from '@/lib/utils';
import { formatTime, mobilityService } from '@/services/mobility';
import { socialService, type AppNotification, type TripPost } from '@/services/social';

const back = (
  <Link to="/" className="inline-flex items-center gap-1.5 text-sm text-muted-foreground hover:text-foreground">
    <ArrowLeft className="h-4 w-4" aria-hidden="true" /> Bảng tin
  </Link>
);

/** Public trip page: post, schematic route, comments. The exact position is
 * shown only to a passenger with a booking, through the existing Live Trip API. */
export const TripPage: React.FC = () => {
  const { id = '' } = useParams();
  const { status, isAuthenticated } = useAuth();
  const [post, setPost] = useState<TripPost | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [outdated, setOutdated] = useState(false);
  const ready = status !== 'loading';

  const load = useCallback(async () => {
    try {
      setPost(await socialService.trip(id, isAuthenticated));
      setError(null); setOutdated(false);
    } catch (err: unknown) {
      setError(getErrorMessage(err, 'Không tải được chuyến.'));
      setOutdated(true);
      setPost((p) => p && withoutLiveClaim(p));
    }
  }, [id, isAuthenticated]);
  useEffect(() => { if (ready) { setPost(null); void load(); } }, [ready, load]);
  const running = post?.status === 'IN_PROGRESS';
  useEffect(() => {
    if (!running) return undefined;
    const timer = window.setInterval(() => { if (!document.hidden) void load(); }, FEED_POLL_MS);
    return () => window.clearInterval(timer);
  }, [running, load]);

  const bookingId = post?.viewer?.myBookingId;
  return (
    <div className="mx-auto max-w-2xl space-y-5 px-4 py-8">
      {back}
      {error && !post && <ErrorState message={error} onRetry={() => void load()} />}
      {!post && !error && <FeedSkeleton />}
      {post && (
        <>
          <article className="overflow-hidden rounded-2xl border bg-card shadow-xs">
            <PostHeader post={post} title={<h1 className="text-2xl font-semibold tracking-tight">{post.route.name}</h1>} />
            <div className="space-y-4 px-4 py-4">
              {outdated && <p role="status" className="text-xs text-amber-700 dark:text-amber-300">Chưa cập nhật được trạng thái mới nhất, đang thử lại.</p>}
              <RouteDiagram post={post} />
              {running && <p className="text-xs text-muted-foreground">Tiến độ theo xác nhận của tài xế tại từng điểm dừng. Giờ dự kiến = lịch tuyến + độ trễ đo được.</p>}
              <div className="flex flex-wrap gap-2"><BookButton post={post} /><RouteFullscreen post={post} /></div>
              <p className="text-xs text-muted-foreground">Chỉ lên, xuống xe ở điểm dừng đã duyệt và khi có vé hợp lệ.</p>
            </div>
            <PostActions post={post} onChange={setPost} />
          </article>
          {running && bookingId && (
            <section aria-labelledby="my-live" className="space-y-3 rounded-2xl border bg-card p-4 sm:p-5">
              <h2 id="my-live" className="text-base font-semibold">Theo dõi chuyến của bạn</h2>
              <LiveTripPanel load={() => mobilityService.bookingLive(bookingId)} />
            </section>
          )}
          <Comments tripId={post.id} onCount={() => void load()} />
        </>
      )}
    </div>
  );
};

export const OperatorPage: React.FC = () => (
  <div className="mx-auto max-w-2xl space-y-6 px-4 py-8">
    {back}
    <OperatorCard titleAs="h1">
      <Button asChild size="sm" variant="outline"><Link to="/fleet">Xe, tài xế và đánh giá</Link></Button>
      <Button asChild size="sm" variant="outline"><Link to="/blog">Journal</Link></Button>
    </OperatorCard>
    <section aria-labelledby="operator-trips" className="space-y-4">
      <h2 id="operator-trips" className="text-lg font-semibold">Chuyến của nhà xe</h2>
      <TripFeed />
    </section>
  </div>
);

const PAGE = 20;
export const NotificationsPage: React.FC = () => {
  const { toast } = useToast();
  const navigate = useNavigate();
  const [unreadOnly, setUnreadOnly] = useState(false);
  const [items, setItems] = useState<AppNotification[] | null>(null);
  const [total, setTotal] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  const load = useCallback(async (skip: number) => {
    setLoading(true); setError(null);
    try {
      const page = await socialService.notifications(unreadOnly, skip, PAGE);
      setItems((old) => (skip && old ? [...old, ...page.items.filter((n) => !old.some((o) => o.id === n.id))] : page.items));
      setTotal(page.total);
    } catch (err: unknown) {
      setError(getErrorMessage(err, 'Không tải được thông báo.'));
    } finally { setLoading(false); }
  }, [unreadOnly]);
  useEffect(() => { setItems(null); void load(0); }, [load]);

  const open = async (n: AppNotification) => {
    if (!n.readAt) {
      // Reading is a side effect of opening: a failure must not block the link.
      try { await socialService.markRead(n.id); window.dispatchEvent(new Event(NOTIFICATIONS_READ_EVENT)); } catch { /* stays unread */ }
    }
    if (n.link) navigate(n.link); else void load(0);
  };
  const readAll = async () => {
    try {
      await socialService.markAllRead();
      window.dispatchEvent(new Event(NOTIFICATIONS_READ_EVENT));
      await load(0);
    } catch (err: unknown) { toast('error', getErrorMessage(err, 'Thao tác không thành công.')); }
  };

  return (
    <div className="mx-auto max-w-2xl space-y-5 px-4 py-8">
      <header className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-2xl font-semibold tracking-tight">Thông báo</h1>
        <div className="flex gap-2">
          <Button size="sm" variant="outline" aria-pressed={unreadOnly} onClick={() => setUnreadOnly((v) => !v)}>{unreadOnly ? 'Xem tất cả' : 'Chỉ chưa đọc'}</Button>
          <Button size="sm" variant="ghost" onClick={() => void readAll()}>Đánh dấu đã đọc hết</Button>
        </div>
      </header>
      {error && <ErrorState message={error} onRetry={() => void load(0)} />}
      {!items && !error && <div role="status" aria-label="Đang tải thông báo" className="space-y-3">{[0, 1, 2].map((i) => <Skeleton key={i} className="h-16 w-full" />)}</div>}
      {items?.length === 0 && <EmptyState icon={Bell} title={unreadOnly ? 'Không có thông báo chưa đọc' : 'Chưa có thông báo'} description="Theo dõi nhà xe hoặc lưu chuyến để nhận cập nhật." />}
      {items && items.length > 0 && (
        <ul className="divide-y overflow-hidden rounded-2xl border bg-card">
          {items.map((n) => (
            <li key={n.id}>
              <button type="button" onClick={() => void open(n)}
                className={cn('flex w-full items-start gap-3 px-4 py-3 text-left hover:bg-muted/50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-ring', !n.readAt && 'bg-primary/5')}>
                <span aria-hidden="true" className={cn('mt-1.5 h-2 w-2 shrink-0 rounded-full', n.readAt ? 'bg-transparent' : 'bg-primary')} />
                <span className="min-w-0 flex-1">
                  <span className={cn('block text-sm', !n.readAt && 'font-semibold')}>{n.title}{!n.readAt && <span className="sr-only"> (chưa đọc)</span>}</span>
                  {n.body && <span className="block text-sm text-muted-foreground">{n.body}</span>}
                  <span className="block text-xs tabular-nums text-muted-foreground">{formatTime(n.createdAt)}</span>
                </span>
              </button>
            </li>
          ))}
        </ul>
      )}
      {items && items.length < total && <Button variant="outline" className="w-full" isLoading={loading} onClick={() => void load(items.length)}>Xem thêm</Button>}
    </div>
  );
};

const COMMENT_STATE = { VISIBLE: ['success', 'Đang hiển thị'], HIDDEN: ['danger', 'Bị ẩn'], DELETED: ['secondary', 'Đã xóa'] } as const;

/** What the signed-in user follows, saved and wrote. Private to that user. */
export const ActivityPage: React.FC = () => {
  const saved = useList(() => socialService.saved(), 'Không tải được chuyến đã lưu.');
  const comments = useList(() => socialService.myComments(), 'Không tải được bình luận của bạn.');
  const { reload: reloadSaved } = saved;
  const { reload: reloadComments } = comments;
  useEffect(() => { void reloadSaved(); void reloadComments(); }, [reloadSaved, reloadComments]);
  return (
    <div className="mx-auto max-w-2xl space-y-6 px-4 py-8">
      <header className="space-y-1">
        <h1 className="text-2xl font-semibold tracking-tight">Hoạt động của tôi</h1>
        <p className="text-sm text-muted-foreground">Chỉ bạn xem được trang này.</p>
      </header>
      <OperatorCard />
      <Section id="saved-trips" title="Chuyến đã lưu">
        <LoadState {...saved} onRetry={() => void reloadSaved()} empty={{ icon: Bookmark, title: 'Chưa lưu chuyến nào' }}>
          {(list) => <div className="space-y-4 p-4">{list.map((p) => <TripPostCard key={p.id} post={p} onChange={() => void reloadSaved()} />)}</div>}
        </LoadState>
      </Section>
      <Section id="my-comments" title="Bình luận của tôi">
        <LoadState {...comments} onRetry={() => void reloadComments()} empty={{ icon: MessageCircle, title: 'Chưa có bình luận' }}>
          {(list) => (
            <ul className="divide-y">
              {list.map((c) => (
                <li key={c.id} className="space-y-1 px-5 py-4">
                  <div className="flex flex-wrap items-center gap-2">
                    <Badge variant={COMMENT_STATE[c.status][0]}>{COMMENT_STATE[c.status][1]}</Badge>
                    <span className="text-xs tabular-nums text-muted-foreground">{formatTime(c.createdAt)}</span>
                    <Link to={`/trips/${c.rideTripId}#comment-${c.id}`} className="text-xs text-primary hover:underline">Xem chuyến</Link>
                  </div>
                  {c.body && <p className="whitespace-pre-wrap break-words text-sm">{c.body}</p>}
                  {c.status === 'HIDDEN' && c.moderationReason && <p className="text-xs text-muted-foreground">Lý do ẩn: {c.moderationReason}</p>}
                </li>
              ))}
            </ul>
          )}
        </LoadState>
      </Section>
    </div>
  );
};
