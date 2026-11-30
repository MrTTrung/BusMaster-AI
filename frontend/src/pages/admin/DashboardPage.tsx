import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Bus, Clock, UserCheck, Users, Navigation, AlertTriangle } from 'lucide-react';
import { StatCard } from '@/components/domain/stat-card';
import { Button } from '@/components/ui/button';
import { Card, CardHeader, CardTitle, CardContent } from '@/components/ui/card';
import { BackendHealthCheck } from '@/components/health/BackendHealthCheck';
import { vehicleService } from '@/services/vehicles';
import { driverService } from '@/services/drivers';
import { customerService } from '@/services/customers';
import { bookingService } from '@/services/bookings';
import { tripService } from '@/services/trips';

interface Counts {
  vehicles: number | null;
  drivers: number | null;
  customers: number | null;
  bookings: number | null;
  trips: number | null;
}

export const DashboardPage: React.FC = () => {
  const navigate = useNavigate();
  const [counts, setCounts] = useState<Counts>({
    vehicles: null,
    drivers: null,
    customers: null,
    bookings: null,
    trips: null,
  });
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let cancelled = false;
    const load = async () => {
      setLoading(true);
      setError(null);
      const next: Counts = {
        vehicles: null,
        drivers: null,
        customers: null,
        bookings: null,
        trips: null,
      };
      const failures: string[] = [];
      const tasks: Array<Promise<void>> = [
        vehicleService.getVehicles({ limit: 1 }).then((res) => {
          next.vehicles = res.total;
        }).catch(() => { failures.push('xe'); }),
        driverService.getDrivers({ limit: 1 }).then((res) => {
          next.drivers = res.total;
        }).catch(() => { failures.push('tài xế'); }),
        customerService.getCustomers({ limit: 1 }).then((res) => {
          next.customers = res.total;
        }).catch(() => { failures.push('khách hàng'); }),
        bookingService.getBookings({ limit: 1 }).then((res) => {
          next.bookings = res.total;
        }).catch(() => { failures.push('đơn'); }),
        tripService.getTrips({ limit: 1 }).then((res) => {
          next.trips = res.total;
        }).catch(() => { failures.push('chuyến'); }),
      ];
      await Promise.all(tasks);
      if (cancelled) return;
      setCounts(next);
      setError(failures.length ? `Không tải được số lượng: ${failures.join(', ')}` : null);
      setLoading(false);
    };
    void load();
    return () => {
      cancelled = true;
    };
  }, []);

  const valueOf = (value: number | null) => (loading ? '…' : value === null ? '—' : value);

  return (
    <div className="space-y-6">
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 p-4 rounded-xl bg-gradient-to-r from-primary/10 via-primary/5 to-background border">
        <div>
          <h1 className="text-xl font-bold tracking-tight text-foreground">Bảng điều hành</h1>
          <p className="text-xs text-muted-foreground mt-0.5">
            Số lượng lấy từ danh sách API. Không có chỉ số doanh thu, công nợ hay lợi nhuận vì backend chưa cung cấp.
          </p>
        </div>
        <Button size="sm" onClick={() => navigate('/admin/bookings')} className="text-xs">
          Mở đơn đặt xe
        </Button>
      </div>

      {error && (
        <div className="flex items-center gap-2 rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800">
          <AlertTriangle className="h-4 w-4" />
          <span>{error}</span>
        </div>
      )}

      <div className="grid grid-cols-2 lg:grid-cols-5 gap-4">
        <StatCard title="Xe" value={valueOf(counts.vehicles)} icon={Bus} variant="primary" />
        <StatCard title="Tài xế" value={valueOf(counts.drivers)} icon={UserCheck} />
        <StatCard title="Khách hàng" value={valueOf(counts.customers)} icon={Users} />
        <StatCard title="Đơn đặt" value={valueOf(counts.bookings)} icon={Clock} />
        <StatCard title="Chuyến đi" value={valueOf(counts.trips)} icon={Navigation} />
      </div>

      <Card>
        <CardHeader>
          <CardTitle className="text-sm">Kết nối backend</CardTitle>
        </CardHeader>
        <CardContent>
          <BackendHealthCheck />
        </CardContent>
      </Card>
    </div>
  );
};
