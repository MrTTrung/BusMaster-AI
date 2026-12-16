import React, { useCallback, useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { Bus, Clock, UserCheck, Users, Navigation, CalendarClock, PlayCircle, AlertOctagon, Inbox } from 'lucide-react';
import { StatCard } from '@/components/domain/stat-card';
import { Button } from '@/components/ui/button';
import { Card, CardHeader, CardTitle, CardContent } from '@/components/ui/card';
import { ErrorState } from '@/components/ui/error-state';
import { EmptyState } from '@/components/ui/empty-state';
import { Skeleton } from '@/components/ui/skeleton';
import { BackendHealthCheck } from '@/components/health/BackendHealthCheck';
import { vehicleService } from '@/services/vehicles';
import { driverService } from '@/services/drivers';
import { customerService } from '@/services/customers';
import { bookingService } from '@/services/bookings';
import { tripService } from '@/services/trips';
import { formatDateTime } from '@/lib/utils';
import type { Booking } from '@/types';

// Every number below is a list "total" returned by the backend for a filter it
// supports. Nothing is computed from a partial page and nothing is invented.
// - Booking "PENDING" is the backend's initial booking status (services/booking.py).
// - Trip statuses are the owner-approved set (trip_guard.TRIP_STATUSES).
type CountKey =
  | 'vehicles' | 'drivers' | 'customers' | 'bookings' | 'trips'
  | 'pendingBookings' | 'plannedTrips' | 'startedTrips' | 'atPickupTrips' | 'incidentTrips';

type Counts = Record<CountKey, number | null>;

const EMPTY_COUNTS: Counts = {
  vehicles: null, drivers: null, customers: null, bookings: null, trips: null,
  pendingBookings: null, plannedTrips: null, startedTrips: null, atPickupTrips: null, incidentTrips: null,
};

const RECENT_LIMIT = 5;

export const DashboardPage: React.FC = () => {
  const navigate = useNavigate();
  const [counts, setCounts] = useState<Counts>(EMPTY_COUNTS);
  const [pending, setPending] = useState<Booking[]>([]);
  const [failures, setFailures] = useState<string[]>([]);
  const [loading, setLoading] = useState(true);

  const load = useCallback(async (isCancelled: () => boolean = () => false) => {
    setLoading(true);
    const next: Counts = { ...EMPTY_COUNTS };
    const failed: string[] = [];
    let recent: Booking[] = [];

    const count = (key: CountKey, label: string, request: () => Promise<{ total: number }>) =>
      request().then((res) => { next[key] = res.total; }).catch(() => { failed.push(label); });

    await Promise.all([
      count('vehicles', 'xe', () => vehicleService.getVehicles({ limit: 1 })),
      count('drivers', 'tài xế', () => driverService.getDrivers({ limit: 1 })),
      count('customers', 'khách hàng', () => customerService.getCustomers({ limit: 1 })),
      count('bookings', 'đơn đặt', () => bookingService.getBookings({ limit: 1 })),
      count('trips', 'chuyến đi', () => tripService.getTrips({ limit: 1 })),
      bookingService.getBookings({ status: 'PENDING', limit: RECENT_LIMIT })
        .then((res) => { next.pendingBookings = res.total; recent = res.items; })
        .catch(() => { failed.push('đơn chờ xác nhận'); }),
      count('plannedTrips', 'chuyến đã lên lịch', () => tripService.getTrips({ status: 'PLANNED', limit: 1 })),
      count('startedTrips', 'chuyến đang chạy', () => tripService.getTrips({ status: 'STARTED', limit: 1 })),
      count('atPickupTrips', 'chuyến đến điểm đón', () => tripService.getTrips({ status: 'ARRIVED_PICKUP', limit: 1 })),
      count('incidentTrips', 'chuyến sự cố', () => tripService.getTrips({ status: 'INCIDENT', limit: 1 })),
    ]);
    if (isCancelled()) return;
    setCounts(next);
    setPending(recent);
    setFailures(failed);
    setLoading(false);
  }, []);

  useEffect(() => {
    let cancelled = false;
    void load(() => cancelled);
    return () => { cancelled = true; };
  }, [load]);

  const valueOf = (value: number | null) => (loading ? '…' : value === null ? '—' : value);
  const running =
    counts.startedTrips === null || counts.atPickupTrips === null ? null : counts.startedTrips + counts.atPickupTrips;
  const pendingFailed = failures.includes('đơn chờ xác nhận');

  return (
    <div className="space-y-6">
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 p-4 rounded-xl bg-gradient-to-r from-primary/10 via-primary/5 to-background border">
        <div>
          <h1 className="text-xl font-bold tracking-tight text-foreground">Bảng điều hành</h1>
          <p className="text-xs text-muted-foreground mt-0.5">
            Số liệu lấy trực tiếp từ hệ thống. Chưa có chỉ số doanh thu, công nợ hay lợi nhuận vì backend chưa cung cấp báo cáo.
          </p>
        </div>
        <div className="flex gap-2">
          <Button size="sm" variant="outline" onClick={() => void load()} disabled={loading} className="text-xs">
            Làm mới
          </Button>
          <Button size="sm" onClick={() => navigate('/admin/bookings')} className="text-xs">
            Mở đơn đặt xe
          </Button>
        </div>
      </div>

      {!loading && failures.length > 0 && (
        <ErrorState
          variant="inline"
          title="Một số số liệu không tải được"
          message={`Không tải được: ${failures.join(', ')}. Các ô tương ứng hiển thị "—".`}
          onRetry={() => void load()}
        />
      )}

      <section aria-labelledby="dash-ops" className="space-y-3">
        <h2 id="dash-ops" className="text-sm font-semibold text-foreground">Cần xử lý</h2>
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
          <StatCard title="Đơn chờ xác nhận" value={valueOf(counts.pendingBookings)} icon={Inbox} variant="warning"
            subtitle="Trạng thái PENDING" />
          <StatCard title="Chuyến đã lên lịch" value={valueOf(counts.plannedTrips)} icon={CalendarClock} variant="primary" />
          <StatCard title="Chuyến đang chạy" value={valueOf(running)} icon={PlayCircle} variant="success"
            subtitle="Đang chạy + đã đến điểm đón" />
          <StatCard title="Chuyến có sự cố" value={valueOf(counts.incidentTrips)} icon={AlertOctagon}
            variant={counts.incidentTrips ? 'danger' : 'default'} />
        </div>
      </section>

      <section aria-labelledby="dash-totals" className="space-y-3">
        <h2 id="dash-totals" className="text-sm font-semibold text-foreground">Tổng quan dữ liệu</h2>
        <div className="grid grid-cols-2 lg:grid-cols-5 gap-4">
          <StatCard title="Xe" value={valueOf(counts.vehicles)} icon={Bus} />
          <StatCard title="Tài xế" value={valueOf(counts.drivers)} icon={UserCheck} />
          <StatCard title="Khách hàng" value={valueOf(counts.customers)} icon={Users} />
          <StatCard title="Đơn đặt" value={valueOf(counts.bookings)} icon={Clock} />
          <StatCard title="Chuyến đi" value={valueOf(counts.trips)} icon={Navigation} />
        </div>
      </section>

      <div className="grid gap-4 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader className="flex flex-row items-center justify-between space-y-0">
            <CardTitle className="text-sm">Đơn chờ xác nhận mới nhất</CardTitle>
            <Link to="/admin/bookings" className="text-xs font-medium text-primary hover:underline">Xem tất cả</Link>
          </CardHeader>
          <CardContent>
            {loading ? (
              <div className="space-y-3" role="status" aria-label="Đang tải đơn chờ xác nhận">
                {Array.from({ length: 3 }).map((_, i) => <Skeleton key={i} className="h-12 w-full" />)}
              </div>
            ) : pendingFailed ? (
              <p className="text-sm text-muted-foreground">Không tải được danh sách đơn. Bấm "Thử lại" ở thông báo phía trên.</p>
            ) : pending.length === 0 ? (
              <EmptyState icon={Inbox} title="Không có đơn chờ xác nhận" description="Đơn mới gửi lên sẽ xuất hiện ở đây." />
            ) : (
              <ul className="divide-y">
                {pending.map((b) => (
                  <li key={b.id} className="py-2.5 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-1">
                    <div className="min-w-0">
                      <p className="text-sm font-medium truncate">{b.customerName || 'Chưa có tên khách'}</p>
                      <p className="text-xs text-muted-foreground truncate">{b.pickupAddress} → {b.destination}</p>
                    </div>
                    <div className="text-xs text-muted-foreground sm:text-right shrink-0">
                      <p>Khởi hành {formatDateTime(b.departureTime)}</p>
                      <p>{b.passengerCount} khách</p>
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="text-sm">Kết nối backend</CardTitle>
          </CardHeader>
          <CardContent>
            <BackendHealthCheck />
          </CardContent>
        </Card>
      </div>
    </div>
  );
};
