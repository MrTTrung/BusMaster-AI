import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import {
  AlertOctagon,
  AlertTriangle,
  ArrowRight,
  CalendarClock,
  CheckCircle2,
  Inbox,
  PlayCircle,
  RefreshCw,
  Route,
  Ticket,
} from 'lucide-react';
import { PageHeader } from '@/components/layout/PageHeader';
import { KpiStrip } from '@/components/domain/kpi-strip';
import { Button } from '@/components/ui/button';
import { ErrorState } from '@/components/ui/error-state';
import { EmptyState } from '@/components/ui/empty-state';
import { Skeleton } from '@/components/ui/skeleton';
import { BackendHealthCheck } from '@/components/health/BackendHealthCheck';
import { vehicleService } from '@/services/vehicles';
import { driverService } from '@/services/drivers';
import { customerService } from '@/services/customers';
import { bookingService } from '@/services/bookings';
import { tripService } from '@/services/trips';
import { mobilityService } from '@/services/mobility';
import { bookingAnalyticsService, type BookingAnalytics } from '@/services/booking-analytics';
import { getErrorMessage } from '@/lib/api-client';
import { cn, formatDateTime } from '@/lib/utils';
import type { Booking } from '@/types';

/*
 * Every number is either a list `total` returned by the backend for a filter it
 * supports, or a field of GET /bookings/analytics (ADMIN/STAFF). Nothing is
 * computed from a partial page and nothing is invented. Charter (bookings, trips) and
 * Shared Ride (ride trips, seat bookings) are counted separately, never added up.
 * Revenue is not shown:
 * whether "confirmed price sum" counts as revenue is an open business decision.
 */

type CountKey =
  | 'vehicles' | 'drivers' | 'customers' | 'bookings' | 'trips'
  | 'pendingBookings' | 'plannedTrips' | 'startedTrips' | 'atPickupTrips' | 'incidentTrips'
  | 'rideTrips' | 'rideOpen' | 'rideRunning' | 'rideScheduled' | 'rideBookings';
type Counts = Record<CountKey, number | null | undefined>;

const LOADING_COUNTS: Counts = {
  vehicles: undefined, drivers: undefined, customers: undefined, bookings: undefined, trips: undefined,
  pendingBookings: undefined, plannedTrips: undefined, startedTrips: undefined, atPickupTrips: undefined, incidentTrips: undefined,
  rideTrips: undefined, rideOpen: undefined, rideRunning: undefined, rideScheduled: undefined, rideBookings: undefined,
};

const RECENT_LIMIT = 5;
const PERIODS = [
  { days: 7, label: '7 ngày' },
  { days: 30, label: '30 ngày' },
] as const;

/** Calendar date (YYYY-MM-DD) in the business timezone, `offset` days from today. */
const vnDate = (offset = 0) => {
  const d = new Date(Date.now() + offset * 86_400_000);
  return new Intl.DateTimeFormat('en-CA', { timeZone: 'Asia/Ho_Chi_Minh' }).format(d);
};
const shortDay = (iso: string) => {
  const [, m, d] = iso.split('-');
  return `${d}/${m}`;
};

export const DashboardPage: React.FC = () => {
  const [counts, setCounts] = useState<Counts>(LOADING_COUNTS);
  const [pending, setPending] = useState<Booking[] | null | undefined>(undefined);
  const [failures, setFailures] = useState<string[]>([]);
  const [days, setDays] = useState<7 | 30>(7);
  const [analytics, setAnalytics] = useState<BookingAnalytics | null | undefined>(undefined);
  const [analyticsError, setAnalyticsError] = useState<string | null>(null);
  const [refreshing, setRefreshing] = useState(false);

  const loadCounts = useCallback(async (isCancelled: () => boolean = () => false) => {
    setRefreshing(true);
    setCounts(LOADING_COUNTS);
    setPending(undefined);
    const next: Counts = { ...LOADING_COUNTS };
    const failed: string[] = [];
    let recent: Booking[] | null = null;
    const count = (key: CountKey, label: string, request: () => Promise<{ total: number }>) =>
      request().then((res) => { next[key] = res.total; }).catch(() => { next[key] = null; failed.push(label); });

    await Promise.all([
      count('vehicles', 'xe', () => vehicleService.getVehicles({ limit: 1 })),
      count('drivers', 'tài xế', () => driverService.getDrivers({ limit: 1 })),
      count('customers', 'khách hàng', () => customerService.getCustomers({ limit: 1 })),
      count('bookings', 'đơn đặt', () => bookingService.getBookings({ limit: 1 })),
      count('trips', 'chuyến đi', () => tripService.getTrips({ limit: 1 })),
      bookingService.getBookings({ status: 'PENDING', limit: RECENT_LIMIT })
        .then((res) => { next.pendingBookings = res.total; recent = res.items; })
        .catch(() => { next.pendingBookings = null; failed.push('đơn chờ xác nhận'); }),
      count('plannedTrips', 'chuyến đã lên lịch', () => tripService.getTrips({ status: 'PLANNED', limit: 1 })),
      count('startedTrips', 'chuyến đang chạy', () => tripService.getTrips({ status: 'STARTED', limit: 1 })),
      count('atPickupTrips', 'chuyến đến điểm đón', () => tripService.getTrips({ status: 'ARRIVED_PICKUP', limit: 1 })),
      count('incidentTrips', 'chuyến sự cố', () => tripService.getTrips({ status: 'INCIDENT', limit: 1 })),
      count('rideTrips', 'chuyến đi chung', () => mobilityService.listTrips({ limit: 1 })),
      count('rideOpen', 'chuyến đi chung đang mở bán', () => mobilityService.listTrips({ status: 'OPEN', limit: 1 })),
      count('rideRunning', 'chuyến đi chung đang chạy', () => mobilityService.listTrips({ status: 'IN_PROGRESS', limit: 1 })),
      count('rideScheduled', 'chuyến đi chung đã lên lịch', () => mobilityService.listTrips({ status: 'SCHEDULED', limit: 1 })),
      count('rideBookings', 'vé đi chung', () => mobilityService.listBookings({ limit: 1 })),
    ]);
    if (isCancelled()) return;
    setCounts(next);
    setPending(recent);
    setFailures(failed);
    setRefreshing(false);
  }, []);

  const loadAnalytics = useCallback(async (period: number, isCancelled: () => boolean = () => false) => {
    setAnalytics(undefined);
    setAnalyticsError(null);
    try {
      const data = await bookingAnalyticsService.get({ basis: 'created', dateFrom: vnDate(-(period - 1)), dateTo: vnDate() });
      if (!isCancelled()) setAnalytics(data);
    } catch (err: unknown) {
      if (isCancelled()) return;
      setAnalytics(null);
      setAnalyticsError(getErrorMessage(err, 'Không tải được số liệu phân tích.'));
    }
  }, []);

  useEffect(() => {
    let cancelled = false;
    void loadCounts(() => cancelled);
    return () => { cancelled = true; };
  }, [loadCounts]);

  useEffect(() => {
    let cancelled = false;
    void loadAnalytics(days, () => cancelled);
    return () => { cancelled = true; };
  }, [days, loadAnalytics]);

  const refresh = () => {
    void loadCounts();
    void loadAnalytics(days);
  };

  const running =
    counts.startedTrips === undefined || counts.atPickupTrips === undefined
      ? undefined
      : counts.startedTrips === null || counts.atPickupTrips === null
        ? null
        : counts.startedTrips + counts.atPickupTrips;

  // Alerts: only what the analytics endpoint reports, with its own wording.
  const alerts = useMemo(() => {
    if (!analytics) return [];
    const list: { key: string; label: string; count: number; detail: string; to: string }[] = [];
    if (analytics.trip_conflicts.length > 0) {
      list.push({
        key: 'conflicts',
        label: 'Chuyến trùng xe hoặc tài xế',
        count: analytics.trip_conflicts.length,
        detail: 'Hai chuyến dùng chung xe hoặc tài xế trong cùng khung giờ.',
        to: '/admin/trips',
      });
    }
    if (analytics.upcoming_without_trip_total > 0) {
      list.push({
        key: 'no-trip',
        label: 'Đơn sắp khởi hành chưa có chuyến',
        count: analytics.upcoming_without_trip_total,
        detail: 'Đơn sắp tới chưa được xếp xe và tài xế.',
        to: '/admin/bookings',
      });
    }
    for (const f of analytics.flags) {
      if (f.count > 0) list.push({ key: f.kind, label: f.label, count: f.count, detail: f.explanation, to: '/admin/booking-analytics' });
    }
    return list;
  }, [analytics]);

  const chartData = analytics?.by_day.map((d) => ({ day: shortDay(d.date), date: d.date, count: d.count })) ?? [];

  return (
    <div className="space-y-6">
      <PageHeader
        title="Tổng quan điều hành"
        description="Số liệu lấy trực tiếp từ hệ thống. Chưa hiển thị doanh thu vì cách tính doanh thu chưa được phê duyệt."
        actions={
          <>
            <Button variant="outline" size="sm" onClick={refresh} disabled={refreshing}>
              <RefreshCw className={cn('mr-1.5 h-4 w-4', refreshing && 'animate-spin')} aria-hidden="true" /> Làm mới
            </Button>
            <Button asChild size="sm">
              <Link to="/admin/bookings">Mở đơn đặt xe</Link>
            </Button>
          </>
        }
      />

      {failures.length > 0 && (
        <ErrorState
          variant="inline"
          title="Một số số liệu không tải được"
          message={`Không tải được: ${failures.join(', ')}. Các ô tương ứng hiển thị "—".`}
          onRetry={() => void loadCounts()}
        />
      )}

      <section aria-labelledby="dash-ops" className="space-y-3">
        <h2 id="dash-ops" className="text-sm font-semibold text-foreground">Cần xử lý</h2>
        <h3 className="text-xs font-medium uppercase tracking-wide text-muted-foreground">Thuê nguyên xe</h3>
        <KpiStrip
          label="Chỉ số thuê nguyên xe"
          items={[
            { label: 'Đơn chờ xác nhận', value: counts.pendingBookings, icon: Inbox, tone: counts.pendingBookings ? 'warning' : 'default', to: '/admin/bookings', hint: 'Trạng thái Chờ xác nhận' },
            { label: 'Chuyến đang chạy', value: running, icon: PlayCircle, tone: 'success', to: '/admin/trips', hint: 'Đang chạy + đã đến điểm đón' },
            { label: 'Chuyến có sự cố', value: counts.incidentTrips, icon: AlertOctagon, tone: counts.incidentTrips ? 'danger' : 'default', to: '/admin/trips' },
            { label: 'Chuyến đã lên lịch', value: counts.plannedTrips, icon: CalendarClock, to: '/admin/trips' },
          ]}
        />
        <h3 className="pt-1 text-xs font-medium uppercase tracking-wide text-muted-foreground">Đi chung theo tuyến</h3>
        <KpiStrip
          label="Chỉ số đi chung theo tuyến"
          items={[
            { label: 'Chuyến đang mở bán', value: counts.rideOpen, icon: Ticket, to: '/admin/shared-ride', hint: 'Đang nhận đặt ghế' },
            { label: 'Chuyến đang chạy', value: counts.rideRunning, icon: PlayCircle, tone: 'success', to: '/admin/shared-ride' },
            { label: 'Chuyến đã lên lịch', value: counts.rideScheduled, icon: CalendarClock, to: '/admin/shared-ride', hint: 'Chưa mở bán' },
            { label: 'Vé đi chung', value: counts.rideBookings, icon: Route, to: '/admin/shared-ride', hint: 'Mọi trạng thái' },
          ]}
        />
      </section>

      <div className="grid gap-6 xl:grid-cols-3">
        {/* Bookings per day */}
        <section aria-labelledby="dash-trend" className="rounded-xl border bg-card p-5 shadow-xs xl:col-span-2">
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div>
              <h2 id="dash-trend" className="text-sm font-semibold text-foreground">Đơn mới theo ngày</h2>
              <p className="mt-0.5 text-xs text-muted-foreground">
                {analytics ? `${analytics.total_bookings} đơn tạo trong ${days} ngày qua · ${analytics.passengers_total} khách` : `Theo ngày tạo đơn, ${days} ngày qua`}
              </p>
            </div>
            <div role="group" aria-label="Khoảng thời gian" className="inline-flex rounded-lg border p-0.5">
              {PERIODS.map((p) => (
                <button
                  key={p.days}
                  type="button"
                  aria-pressed={days === p.days}
                  onClick={() => setDays(p.days)}
                  className={cn(
                    'rounded-md px-3 py-1 text-xs font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring',
                    days === p.days ? 'bg-primary text-primary-foreground' : 'text-muted-foreground hover:text-foreground'
                  )}
                >
                  {p.label}
                </button>
              ))}
            </div>
          </div>
          <div className="mt-4 h-60">
            {analytics === undefined ? (
              <Skeleton className="h-full w-full" />
            ) : analytics === null ? (
              <ErrorState variant="inline" message={analyticsError ?? 'Không tải được số liệu.'} onRetry={() => void loadAnalytics(days)} />
            ) : analytics.total_bookings === 0 ? (
              <EmptyState icon={Inbox} title="Chưa có đơn trong khoảng này" description="Biểu đồ hiện khi có đơn mới." />
            ) : (
              <>
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={chartData} margin={{ top: 8, right: 4, bottom: 0, left: 0 }}>
                    <CartesianGrid vertical={false} stroke="hsl(var(--border))" />
                    <XAxis dataKey="day" tickLine={false} axisLine={false} fontSize={11} interval="preserveStartEnd" minTickGap={12} stroke="hsl(var(--muted-foreground))" />
                    <YAxis allowDecimals={false} tickLine={false} axisLine={false} fontSize={11} width={32} stroke="hsl(var(--muted-foreground))" />
                    <Tooltip
                      cursor={{ fill: 'hsl(var(--muted))' }}
                      contentStyle={{ borderRadius: 8, border: '1px solid hsl(var(--border))', fontSize: 12 }}
                      formatter={(v) => [`${v} đơn`, 'Đơn mới']}
                      labelFormatter={(l) => `Ngày ${l}`}
                    />
                    <Bar dataKey="count" fill="#2563EB" radius={[4, 4, 0, 0]} maxBarSize={28} isAnimationActive={false} />
                  </BarChart>
                </ResponsiveContainer>
                <table className="sr-only">
                  <caption>Số đơn mới theo ngày</caption>
                  <thead><tr><th>Ngày</th><th>Số đơn</th></tr></thead>
                  <tbody>{chartData.map((d) => <tr key={d.date}><td>{d.day}</td><td>{d.count}</td></tr>)}</tbody>
                </table>
              </>
            )}
          </div>
        </section>

        {/* Attention list */}
        <section aria-labelledby="dash-alerts" className="rounded-xl border bg-card p-5 shadow-xs">
          <h2 id="dash-alerts" className="text-sm font-semibold text-foreground">Cần chú ý</h2>
          <p className="mt-0.5 text-xs text-muted-foreground">Từ kiểm tra tự động của hệ thống.</p>
          <div className="mt-4">
            {analytics === undefined ? (
              <div className="space-y-2">{Array.from({ length: 3 }).map((_, i) => <Skeleton key={i} className="h-12 w-full" />)}</div>
            ) : analytics === null ? (
              <p className="text-sm text-muted-foreground">Không tải được cảnh báo.</p>
            ) : alerts.length === 0 ? (
              <p className="flex items-center gap-2 rounded-lg bg-emerald-50 px-3 py-3 text-sm text-emerald-800 dark:bg-emerald-950/40 dark:text-emerald-300">
                <CheckCircle2 className="h-4 w-4 shrink-0" aria-hidden="true" /> Không có cảnh báo.
              </p>
            ) : (
              <ul className="space-y-2">
                {alerts.map((a) => (
                  <li key={a.key}>
                    <Link
                      to={a.to}
                      className="flex items-start gap-3 rounded-lg border border-amber-200 bg-amber-50/60 p-3 transition-colors hover:bg-amber-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring dark:border-amber-900 dark:bg-amber-950/30"
                    >
                      <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-700 dark:text-amber-400" aria-hidden="true" />
                      <span className="min-w-0 flex-1">
                        <span className="flex items-baseline justify-between gap-2">
                          <span className="text-sm font-medium text-foreground">{a.label}</span>
                          <span className="font-tabular text-sm font-semibold text-amber-800 dark:text-amber-300">{a.count}</span>
                        </span>
                        <span className="mt-0.5 block text-xs text-muted-foreground">{a.detail}</span>
                      </span>
                    </Link>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </section>
      </div>

      <div className="grid gap-6 xl:grid-cols-3">
        <section aria-labelledby="dash-pending" className="rounded-xl border bg-card shadow-xs xl:col-span-2">
          <div className="flex items-center justify-between border-b px-5 py-4">
            <h2 id="dash-pending" className="text-sm font-semibold text-foreground">Đơn chờ xác nhận mới nhất</h2>
            <Link to="/admin/bookings" className="inline-flex items-center gap-1 text-xs font-medium text-primary hover:underline">
              Xem tất cả <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
            </Link>
          </div>
          <div className="px-5 py-2">
            {pending === undefined ? (
              <div className="space-y-3 py-3" role="status" aria-label="Đang tải đơn chờ xác nhận">
                {Array.from({ length: 3 }).map((_, i) => <Skeleton key={i} className="h-12 w-full" />)}
              </div>
            ) : pending === null ? (
              <p className="py-4 text-sm text-muted-foreground">Không tải được danh sách đơn. Bấm “Thử lại” ở thông báo phía trên.</p>
            ) : pending.length === 0 ? (
              <EmptyState icon={Inbox} title="Không có đơn chờ xác nhận" description="Đơn mới gửi lên sẽ xuất hiện ở đây." />
            ) : (
              <ul className="divide-y">
                {pending.map((b) => (
                  <li key={b.id} className="flex flex-col gap-1 py-3 sm:flex-row sm:items-center sm:justify-between">
                    <div className="min-w-0">
                      <p className="truncate text-sm font-medium">{b.customerName || 'Chưa có tên khách'}</p>
                      <p className="truncate text-xs text-muted-foreground">{b.pickupAddress} → {b.destination}</p>
                    </div>
                    <div className="shrink-0 text-xs text-muted-foreground sm:text-right">
                      <p>Khởi hành {formatDateTime(b.departureTime)}</p>
                      <p>{b.passengerCount} khách · xe {b.requestedSeatCapacity} chỗ</p>
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </section>

        <section aria-labelledby="dash-data" className="rounded-xl border bg-card p-5 shadow-xs">
          <h2 id="dash-data" className="text-sm font-semibold text-foreground">Dữ liệu hệ thống</h2>
          <dl className="mt-3 divide-y text-sm">
            {([
              ['Xe', counts.vehicles, '/admin/vehicles'],
              ['Tài xế', counts.drivers, '/admin/drivers'],
              ['Khách hàng', counts.customers, '/admin/customers'],
              ['Đơn thuê xe', counts.bookings, '/admin/bookings'],
              ['Chuyến thuê xe', counts.trips, '/admin/trips'],
              ['Chuyến đi chung', counts.rideTrips, '/admin/shared-ride'],
              ['Vé đi chung', counts.rideBookings, '/admin/shared-ride'],
            ] as const).map(([label, value, to]) => (
              <div key={label} className="flex items-center justify-between py-2">
                <dt><Link to={to} className="text-muted-foreground hover:text-foreground hover:underline">{label}</Link></dt>
                <dd className="font-tabular font-semibold">
                  {value === undefined ? <span className="inline-block h-4 w-6 animate-pulse rounded bg-muted align-middle" aria-label="Đang tải" /> : value === null ? '—' : value}
                </dd>
              </div>
            ))}
          </dl>
          <div className="mt-4 border-t pt-4">
            <BackendHealthCheck />
          </div>
        </section>
      </div>
    </div>
  );
};
