import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Bus, RefreshCw } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { EmptyState } from '@/components/ui/empty-state';
import { ErrorState } from '@/components/ui/error-state';
import { Skeleton } from '@/components/ui/skeleton';
import { nativeSelect } from '@/components/domain/ride-parts';
import { useAuth } from '@/context/AuthContext';
import { getErrorMessage } from '@/lib/api-client';
import { cn } from '@/lib/utils';
import { socialService, type FeedFilters, type FeedStatus, type TripPost } from '@/services/social';
import { TripPostCard } from './trip-post-card';

const TABS: { key: string; label: string; statuses?: FeedStatus[] }[] = [
  { key: 'all', label: 'Tất cả' },
  { key: 'running', label: 'Đang hoạt động', statuses: ['IN_PROGRESS'] },
  { key: 'upcoming', label: 'Sắp khởi hành', statuses: ['SCHEDULED', 'OPEN'] },
  { key: 'completed', label: 'Đã hoàn thành', statuses: ['COMPLETED'] },
];
const PAGE = 10;
export const FEED_POLL_MS = 30_000;

/** A position we could not refresh must not keep claiming to be live. */
export const withoutLiveClaim = (p: TripPost): TripPost => (p.gpsStatus === 'LIVE' ? { ...p, gpsStatus: 'STALE' } : p);

export const FeedSkeleton = () => (
  <div role="status" aria-label="Đang tải bảng tin" className="space-y-4">
    {[0, 1].map((i) => (
      <div key={i} className="space-y-4 rounded-2xl border bg-card p-4">
        <div className="flex gap-3"><Skeleton className="h-10 w-10 rounded-full" /><Skeleton className="h-10 flex-1" /></div>
        <Skeleton className="h-6 w-2/3" /><Skeleton className="h-28 w-full" />
      </div>
    ))}
  </div>
);

/** `operator` pins the feed to one demo company (its page), `driver` to a public driver profile; otherwise a filter offers the companies. */
export const TripFeed: React.FC<{ operator?: string; driver?: string }> = ({ operator: pinned, driver }) => {
  const { status: authStatus, isAuthenticated } = useAuth();
  const [tab, setTab] = useState('all');
  const [routeId, setRouteId] = useState('');
  const [vehicleType, setVehicleType] = useState('');
  const [chosen, setChosen] = useState('');
  const operator = pinned ?? chosen;
  const [filters, setFilters] = useState<FeedFilters | null>(null);
  const [posts, setPosts] = useState<TripPost[] | null>(null);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [outdated, setOutdated] = useState(false);
  const request = useRef(0); // only the latest request may write state
  const ready = authStatus !== 'loading';

  const load = useCallback(async (skip: number) => {
    const mine = ++request.current;
    setLoading(true);
    setError(null);
    try {
      const page = await socialService.feed({ statuses: TABS.find((t) => t.key === tab)?.statuses, routeId, vehicleType, operator, driver, skip, limit: PAGE }, isAuthenticated);
      if (mine !== request.current) return;
      setPosts((old) => {
        if (skip === 0 || !old) return page.items;
        const known = new Set(old.map((p) => p.id));
        return [...old, ...page.items.filter((p) => !known.has(p.id))];
      });
      setTotal(page.total);
      setOutdated(false);
    } catch (err: unknown) {
      if (mine === request.current) setError(getErrorMessage(err, 'Không tải được bảng tin.'));
    } finally {
      if (mine === request.current) setLoading(false);
    }
  }, [tab, routeId, vehicleType, operator, driver, isAuthenticated]);

  useEffect(() => { if (ready) { setPosts(null); void load(0); } }, [ready, load]);
  // The filters are optional: without them the feed still works.
  useEffect(() => { if (ready) socialService.filters(isAuthenticated).then(setFilters).catch(() => setFilters(null)); }, [ready, isAuthenticated]);

  // Running trips change by themselves: refresh those already on screen.
  const running = posts?.filter((p) => p.status === 'IN_PROGRESS').map((p) => p.id).join(',') ?? '';
  useEffect(() => {
    if (!running) return undefined;
    const timer = window.setInterval(() => {
      if (document.hidden) return;
      void Promise.allSettled(running.split(',').map((id) => socialService.trip(id, isAuthenticated))).then((results) => {
        const fresh = new Map(results.flatMap((r) => (r.status === 'fulfilled' ? [[r.value.id, r.value] as const] : [])));
        const asked = new Set(running.split(','));
        setPosts((old) => old?.map((p) => fresh.get(p.id) ?? (asked.has(p.id) ? withoutLiveClaim(p) : p)) ?? old);
        setOutdated(results.some((r) => r.status === 'rejected'));
      });
    }, FEED_POLL_MS);
    return () => window.clearInterval(timer);
  }, [running, isAuthenticated]);

  const change = (next: TripPost) => setPosts((old) => old?.map((p) => (p.id === next.id ? next : p)) ?? old);
  const filtered = tab !== 'all' || routeId || vehicleType || chosen;

  return (
    <div className="space-y-4">
      <div className="space-y-3">
        <div className="flex gap-2 overflow-x-auto pb-1" role="group" aria-label="Lọc theo trạng thái chuyến">
          {TABS.map((t) => (
            <button key={t.key} type="button" aria-pressed={tab === t.key} onClick={() => setTab(t.key)}
              className={cn('whitespace-nowrap rounded-full border px-3.5 py-1.5 text-sm font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring',
                tab === t.key ? 'border-primary bg-primary text-primary-foreground' : 'bg-card text-muted-foreground hover:text-foreground')}>
              {t.label}
            </button>
          ))}
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {!pinned && !driver && filters && (filters.operators?.length ?? 0) > 1 && (
            <select aria-label="Lọc theo nhà xe" className={cn(nativeSelect, 'max-w-[14rem]')} value={chosen} onChange={(e) => setChosen(e.target.value)}>
              <option value="">Mọi nhà xe</option>
              {filters.operators.map((o) => <option key={o.slug} value={o.slug}>{o.name}</option>)}
            </select>
          )}
          {!pinned && !driver && filters && filters.routes.length > 0 && (
            <select aria-label="Lọc theo tuyến" className={cn(nativeSelect, 'max-w-[14rem]')} value={routeId} onChange={(e) => setRouteId(e.target.value)}>
              <option value="">Mọi tuyến</option>
              {filters.routes.map((r) => <option key={r.id} value={r.id}>{r.name}</option>)}
            </select>
          )}
          {filters && filters.vehicleTypes.length > 0 && (
            <select aria-label="Lọc theo loại xe" className={cn(nativeSelect, 'max-w-[12rem]')} value={vehicleType} onChange={(e) => setVehicleType(e.target.value)}>
              <option value="">Mọi loại xe</option>
              {filters.vehicleTypes.map((v) => <option key={v} value={v}>{v}</option>)}
            </select>
          )}
          <Button size="sm" variant="ghost" className="ml-auto" disabled={loading} onClick={() => void load(0)}>
            <RefreshCw className="mr-1.5 h-4 w-4" aria-hidden="true" /> Làm mới
          </Button>
        </div>
      </div>

      {outdated && <p role="status" className="text-xs text-amber-700 dark:text-amber-300">Chưa cập nhật được trạng thái mới nhất, đang thử lại.</p>}
      {error && <ErrorState message={error} onRetry={() => void load(posts?.length && posts.length < total ? posts.length : 0)} />}
      {!posts && !error && <FeedSkeleton />}
      {posts && posts.length === 0 && !error && (
        <EmptyState icon={Bus} title={filtered ? 'Không có chuyến phù hợp bộ lọc' : 'Chưa có chuyến nào được đăng'}
          description={filtered ? 'Thử bỏ bớt bộ lọc để xem các chuyến khác.' : 'Chuyến đi chung sẽ hiện ở đây khi nhà xe mở lịch.'} />
      )}
      {posts?.map((p) => <TripPostCard key={p.id} post={p} onChange={change} />)}
      {posts && posts.length > 0 && posts.length < total && (
        <Button variant="outline" className="w-full" isLoading={loading} onClick={() => void load(posts.length)}>Xem thêm chuyến</Button>
      )}
    </div>
  );
};
