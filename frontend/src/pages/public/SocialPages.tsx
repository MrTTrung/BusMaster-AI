import React, { useCallback, useEffect, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { Avatar, DemoTag, OperatorLogo, SimulationBar, VehiclePicture, useSimulation } from '@/components/social/demo-parts';
import { ArrowLeft, Bell, Bookmark, Bus, MessageCircle, Users } from 'lucide-react';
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
import { socialService, type AppNotification, type Member, type OperatorDetail, type OperatorProfile, type TripPost } from '@/services/social';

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
  const simulation = useSimulation(post?.stops.length ?? 1);
  const demo = Boolean(post?.operator.isDemo);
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
              {demo && <VehiclePicture type={post.vehicle.vehicleType} seats={post.vehicle.seatCapacity} className="aspect-[16/7] rounded-xl" />}
              {demo && running && <SimulationBar running={simulation.running} onToggle={simulation.toggle} />}
              <RouteDiagram post={post} simulatedAt={demo ? simulation.step : null} />
              {running && !demo && <p className="text-xs text-muted-foreground">Tiến độ theo xác nhận của tài xế tại từng điểm dừng. Giờ dự kiến = lịch tuyến + độ trễ đo được.</p>}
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
          <Comments tripId={post.id} readOnly={isAuthenticated && !post.interactive} onCount={() => void load()} />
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

/** Every company of the demo site. On a real site there is one, so this shows that one. */
export const OperatorsPage: React.FC = () => {
  const { status, isAuthenticated } = useAuth();
  const list = useList<OperatorProfile>(() => socialService.operators(isAuthenticated), 'Không tải được danh sách nhà xe.');
  const { reload } = list;
  useEffect(() => { if (status !== 'loading') void reload(); }, [status, reload]);
  return (
    <div className="mx-auto max-w-5xl space-y-6 px-4 py-8">
      {back}
      <h1 className="text-2xl font-semibold tracking-tight">Nhà xe</h1>
      <LoadState {...list} onRetry={() => void reload()} empty={{ icon: Bus, title: 'Chưa có nhà xe' }}>
        {(items) => <div className="grid gap-5 md:grid-cols-2">{items.map((o) => (
          <OperatorCard key={o.slug ?? o.name} slug={o.slug ?? undefined}>
            <Button asChild size="sm" variant="outline"><Link to={o.slug ? `/operators/${o.slug}` : '/operator'}>Xem trang nhà xe</Link></Button>
          </OperatorCard>))}</div>}
      </LoadState>
    </div>
  );
};

const fleetCard = 'flex items-center gap-3 rounded-xl border bg-card p-3 hover:bg-muted/50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring';
export const OperatorDetailPage: React.FC = () => {
  const { slug = '' } = useParams();
  const { status, isAuthenticated } = useAuth();
  const [op, setOp] = useState<OperatorDetail | null>(null);
  useEffect(() => {
    if (status === 'loading') return;
    setOp(null);
    // The card above reports a failure; the fleet is simply absent then.
    socialService.operatorDetail(slug, isAuthenticated).then(setOp).catch(() => setOp(null));
  }, [slug, status, isAuthenticated]);
  return (
    <div className="mx-auto max-w-3xl space-y-6 px-4 py-8">
      <Link to="/operators" className="inline-flex items-center gap-1.5 text-sm text-muted-foreground hover:text-foreground"><ArrowLeft className="h-4 w-4" aria-hidden="true" /> Tất cả nhà xe</Link>
      <OperatorCard key={slug} titleAs="h1" slug={slug} />
      {op && (
        <>
          <section aria-labelledby="op-vehicles" className="space-y-3">
            <h2 id="op-vehicles" className="text-lg font-semibold">Đội xe</h2>
            <ul className="grid gap-3 sm:grid-cols-2">{op.vehicles.map((v) => (
              <li key={v.id}><Link to={`/fleet/vehicles/${v.id}`} className="block overflow-hidden rounded-xl border bg-card hover:shadow-md focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring">
                {op.isDemo && <VehiclePicture type={v.vehicleType} seats={v.seatCapacity} className="aspect-[16/7]" />}
                <span className="block p-3"><span className="block text-sm font-medium">{v.headline}</span><span className="text-xs text-muted-foreground">{v.vehicleType} · {v.amenities.join(', ')}</span></span>
              </Link></li>))}</ul>
          </section>
          <section aria-labelledby="op-drivers" className="space-y-3">
            <h2 id="op-drivers" className="text-lg font-semibold">Tài xế</h2>
            <ul className="grid gap-3 sm:grid-cols-3">{op.drivers.map((d) => (
              <li key={d.id}><Link to={`/fleet/drivers/${d.id}`} className={fleetCard}>
                <Avatar id={d.avatar} label={d.displayName} />
                <span><span className="block text-sm font-medium">{d.displayName}</span><span className="text-xs text-muted-foreground">{d.yearsExperience} năm kinh nghiệm</span></span>
              </Link></li>))}</ul>
          </section>
        </>
      )}
      <section aria-labelledby="op-trips" className="space-y-4">
        <h2 id="op-trips" className="text-lg font-semibold">Chuyến của nhà xe</h2>
        <TripFeed key={slug} operator={slug} />
      </section>
    </div>
  );
};

const ROLE: Record<Member['role'], string> = { ADMIN: 'Quản trị nhà xe', STAFF: 'Nhân viên nhà xe', DRIVER: 'Tài xế', CUSTOMER: 'Hành khách' };
/** Fictional people of the demo site. A real site has none: public customer profiles are not approved (SOC-Q6). */
export const MembersPage: React.FC = () => {
  const list = useList<Member>(() => socialService.members(), 'Không tải được thành viên.');
  const { reload } = list;
  const [role, setRole] = useState<Member['role'] | ''>('');
  useEffect(() => { void reload(); }, [reload]);
  return (
    <div className="mx-auto max-w-5xl space-y-6 px-4 py-8">
      {back}
      <header className="space-y-1">
        <h1 className="flex items-center gap-2 text-2xl font-semibold tracking-tight">Thành viên</h1>
        <p className="text-sm text-muted-foreground">Nhân vật hư cấu của bản demo, không phải người thật.</p>
      </header>
      <div className="flex flex-wrap gap-2" role="group" aria-label="Lọc theo vai trò">
        {(['', 'CUSTOMER', 'DRIVER', 'STAFF', 'ADMIN'] as const).map((r) => (
          <Button key={r} size="sm" variant={role === r ? 'default' : 'outline'} aria-pressed={role === r} onClick={() => setRole(r)}>{r ? ROLE[r] : 'Tất cả'}</Button>))}
      </div>
      <LoadState {...list} onRetry={() => void reload()} empty={{ icon: Users, title: 'Chưa có thành viên công khai' }}>
        {(items) => <ul className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">{items.filter((m) => !role || m.role === role).map((m) => (
          <li key={`${m.operator.slug}-${m.name}`} className="space-y-3 rounded-2xl border bg-card p-4">
            <div className="flex items-center gap-3">
              <Avatar id={m.avatar} label={m.name} className="h-12 w-12" />
              <div className="min-w-0"><p className="break-words font-semibold sm:truncate">{m.name}</p><p className="text-xs text-muted-foreground">{ROLE[m.role]} · {m.area}</p></div>
              <DemoTag className="ml-auto" />
            </div>
            <p className="text-sm">{m.bio}</p>
            <Link to={`/operators/${m.operator.slug}`} className="flex items-center gap-2 text-xs text-muted-foreground hover:text-foreground">
              <OperatorLogo operator={m.operator} className="h-5 w-5"><Bus className="h-3 w-3" aria-hidden="true" /></OperatorLogo>
              {m.operator.name} · tham gia {new Date(m.joinedAt).toLocaleDateString('vi-VN', { month: '2-digit', year: 'numeric' })}
            </Link>
          </li>))}</ul>}
      </LoadState>
    </div>
  );
};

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
