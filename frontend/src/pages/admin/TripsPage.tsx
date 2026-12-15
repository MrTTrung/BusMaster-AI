import React, { useState, useMemo, useEffect, useCallback } from 'react';
import {
  Navigation, CheckCircle2, AlertTriangle, Clock,
  Bus, UserCheck, Play, Flag, Siren,
  RefreshCw
} from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Card, CardContent } from '@/components/ui/card';
import { CardGridSkeleton } from '@/components/ui/skeleton';
import { EmptyState } from '@/components/ui/empty-state';
import { ErrorState } from '@/components/ui/error-state';
import { useToast } from '@/components/ui/toast';
import { StatCard } from '@/components/domain/stat-card';
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from '@/components/ui/dialog';
import { Textarea } from '@/components/ui/textarea';
import { TRIP_STATUS_LABELS } from '@/lib/mock-data';
import type { Trip, TripStatusType } from '@/lib/mock-data';
import { formatDateTime, cn } from '@/lib/utils';
import { tripService, type TripStop } from '@/services/trips';
import { bookingService } from '@/services/bookings';
import { vehicleService } from '@/services/vehicles';
import { driverService } from '@/services/drivers';

type TabKey = 'ALL' | TripStatusType;
const TABS: { key: TabKey; label: string }[] = [
  { key: 'ALL', label: 'Tất cả' },
  { key: 'STARTED', label: 'Đang chạy' },
  { key: 'PLANNED', label: 'Đã lên lịch' },
  { key: 'COMPLETED', label: 'Hoàn thành' },
  { key: 'INCIDENT', label: 'Sự cố' },
];

const STATUS_STYLES: Record<TripStatusType, string> = {
  PLANNED: 'bg-blue-50 dark:bg-blue-950/40 border-blue-200 text-blue-700 dark:text-blue-300',
  STARTED: 'bg-emerald-50 dark:bg-emerald-950/40 border-emerald-200 text-emerald-700 dark:text-emerald-300',
  ARRIVED_PICKUP: 'bg-indigo-50 dark:bg-indigo-950/40 border-indigo-200 text-indigo-700 dark:text-indigo-300',
  COMPLETED: 'bg-muted border-border text-muted-foreground',
  INCIDENT: 'bg-rose-50 dark:bg-rose-950/40 border-rose-200 text-rose-700 dark:text-rose-300',
};

export const TripsPage: React.FC = () => {
  const [trips, setTrips] = useState<Trip[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);

  const [activeTab, setActiveTab] = useState<TabKey>('ALL');
  const [incidentOpen, setIncidentOpen] = useState(false);
  const [selectedTrip, setSelectedTrip] = useState<Trip | null>(null);
  const [incidentDesc, setIncidentDesc] = useState('');
  const [isSubmitting, setIsSubmitting] = useState(false);
  const { toast } = useToast();
  const [createOpen, setCreateOpen] = useState(false);
  const [stops, setStops] = useState<TripStop[]>([]);
  const [options, setOptions] = useState<{ bookings: Array<{ id: string }>; vehicles: Array<{ id: string; label: string }>; drivers: Array<{ id: string; label: string }> }>({ bookings: [], vehicles: [], drivers: [] });
  const [createForm, setCreateForm] = useState({ bookingId: '', vehicleId: '', driverId: '', status: 'PLANNED' });

  const loadData = useCallback(async () => {
    setIsLoading(true);
    setLoadError(null);
    try {
      const response = await tripService.getTrips({
        status: activeTab !== 'ALL' ? activeTab : undefined,
      });
      setTrips(response.items);
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : 'Không thể tải danh sách chuyến đi từ máy chủ';
      setLoadError(msg);
    } finally {
      setIsLoading(false);
    }
  }, [activeTab]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  const kpi = useMemo(() => ({
    total: trips.length,
    running: trips.filter(t => t.status === 'STARTED' || t.status === 'ARRIVED_PICKUP').length,
    completed: trips.filter(t => t.status === 'COMPLETED').length,
    planned: trips.filter(t => t.status === 'PLANNED').length,
  }), [trips]);

  const tabCount = (key: TabKey) => key === 'ALL' ? trips.length : trips.filter(t => t.status === key).length;

  const showAlert = (type: 'success' | 'error', msg: string) => toast(type, msg);
  const kpiValue = (count: number) => (loadError ? '—' : count);

  const openCreate = async () => {
    setCreateOpen(true);
    try {
      const [bookings, vehicles, drivers] = await Promise.all([
        bookingService.getBookings({ limit: 100 }),
        vehicleService.getVehicles({ limit: 100 }),
        driverService.getDrivers({ limit: 100 }),
      ]);
      setOptions({
        bookings: bookings.items.map((item) => ({ id: item.id })),
        vehicles: vehicles.items.map((item) => ({ id: item.id, label: item.licensePlate })),
        drivers: drivers.items.map((item) => ({ id: item.id, label: item.fullName })),
      });
    } catch (err: unknown) {
      showAlert('error', err instanceof Error ? err.message : 'Không tải được dữ liệu tạo chuyến');
    }
  };

  const showStops = async (id: string) => {
    try {
      setStops(await tripService.getTripStops(id));
      setSelectedTrip(trips.find((trip) => trip.id === id) ?? null);
    } catch (err: unknown) {
      showAlert('error', err instanceof Error ? err.message : 'Không tải được điểm dừng');
    }
  };

  const handleCreate = async () => {
    if (!createForm.bookingId || !createForm.vehicleId || !createForm.driverId || !createForm.status.trim()) {
      showAlert('error', 'Cần đơn, xe, tài xế và trạng thái.');
      return;
    }
    setIsSubmitting(true);
    try {
      await tripService.createTrip({
        bookingId: createForm.bookingId,
        vehicleId: createForm.vehicleId,
        driverId: createForm.driverId,
        status: createForm.status.trim(),
      });
      setCreateOpen(false);
      showAlert('success', 'Đã tạo chuyến.');
      await loadData();
    } catch (err: unknown) {
      showAlert('error', err instanceof Error ? err.message : 'Không tạo được chuyến');
    } finally {
      setIsSubmitting(false);
    }
  };

  const updateStatus = async (id: string, status: TripStatusType) => {
    try {
      const updated = await tripService.updateTripStatus(id, status);
      setTrips(ts => ts.map(t => t.id === id ? { ...t, status: updated.status, actualStart: updated.actualStart, actualEnd: updated.actualEnd } : t));
      showAlert('success', `Đã cập nhật trạng thái: ${TRIP_STATUS_LABELS[status] || status}`);
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : 'Không thể cập nhật trạng thái chuyến đi';
      showAlert('error', msg);
    }
  };

  const handleIncident = async () => {
    if (!selectedTrip || !incidentDesc.trim()) {
      showAlert('error', 'Vui lòng nhập mô tả sự cố');
      return;
    }
    setIsSubmitting(true);
    try {
      await tripService.reportIncident(selectedTrip.id, {
        incidentType: 'VEHICLE',
        category: 'BREAKDOWN',
        description: incidentDesc,
      });
      setIncidentOpen(false);
      showAlert('error', `⚠️ Đã ghi nhận sự cố cho chuyến ${selectedTrip.bookingCode}`);
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : 'Lỗi khi gửi báo cáo sự cố';
      showAlert('error', msg);
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold tracking-tight flex items-center gap-2">
            <Navigation className="w-5 h-5 text-primary" /> Chuyến đang chạy
          </h1>
          <p className="text-xs text-muted-foreground mt-0.5">Giám sát lộ trình, điều hành xe — Kết nối API `/api/v1/trips`</p>
        </div>
        <Button variant="outline" size="sm" onClick={() => void openCreate()} className="gap-1.5 h-9 text-xs">
          Tạo chuyến
        </Button>
        <Button variant="outline" size="sm" onClick={() => void loadData()} disabled={isLoading} className="gap-1.5 h-9 text-xs">
          <RefreshCw className={cn('w-3.5 h-3.5', isLoading && 'animate-spin')} />
          Làm mới
        </Button>
      </div>

      {/* KPI Ribbon */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <StatCard title="Tổng chuyến" value={kpiValue(kpi.total)} icon={Navigation} variant="default" />
        <StatCard title="Đang chạy" value={kpiValue(kpi.running)} icon={Play} variant="primary" />
        <StatCard title="Đã hoàn thành" value={kpiValue(kpi.completed)} icon={CheckCircle2} variant="success" />
        <StatCard title="Đã lên lịch" value={kpiValue(kpi.planned)} icon={Clock} variant="default" />
      </div>

      {/* Tabs (status filter) */}
      <div className="flex gap-1 overflow-x-auto pb-1" role="group" aria-label="Lọc chuyến theo trạng thái">
        {TABS.map(t => (
          <button key={t.key} type="button" aria-pressed={activeTab === t.key} onClick={() => setActiveTab(t.key)}
            className={cn('flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium whitespace-nowrap transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-1',
              activeTab === t.key ? 'bg-primary text-primary-foreground font-semibold' : 'bg-muted text-muted-foreground hover:bg-muted/80')}>
            {t.label}
            <span className={cn('px-1.5 py-0.5 rounded-full text-[10px] font-bold',
              activeTab === t.key ? 'bg-white/20' : 'bg-background')}>
              {tabCount(t.key)}
            </span>
          </button>
        ))}
      </div>

      {/* Loading & Content */}
      {isLoading ? (
        <CardGridSkeleton cards={4} className="space-y-3" label="Đang tải dữ liệu chuyến đi..." />
      ) : loadError ? (
        <ErrorState title="Không tải được danh sách chuyến" message={loadError} onRetry={() => void loadData()} />
      ) : trips.length === 0 ? (
        <EmptyState
          icon={Navigation}
          title="Không có chuyến nào"
          description="Thay đổi tab trạng thái hoặc phân công chuyến từ lịch điều hành."
        />
      ) : (
        <div className="space-y-3">
          {trips.map(t => (
            <Card key={t.id} className={cn(t.status === 'INCIDENT' && 'border-rose-300 dark:border-rose-700')}>
              <CardContent className="p-4">
                <div className="flex flex-col sm:flex-row gap-3">
                  {/* Status badge */}
                  <div className="flex items-start justify-between sm:block sm:w-32 shrink-0">
                    <span className={cn('inline-flex items-center px-2 py-1 rounded-full text-xs font-medium border',
                      STATUS_STYLES[t.status] || STATUS_STYLES.PLANNED)}>
                      {t.status === 'STARTED' && <span className="w-2 h-2 rounded-full bg-emerald-500 animate-pulse mr-1.5" />}
                      {TRIP_STATUS_LABELS[t.status] || t.status}
                    </span>
                    <span className="font-mono text-xs text-muted-foreground block sm:mt-1">{t.bookingCode}</span>
                  </div>

                  {/* Trip info */}
                  <div className="flex-1 space-y-2">
                    <div className="flex flex-wrap items-center gap-3">
                      <span className="flex items-center gap-1 text-sm font-semibold">
                        <Bus className="w-3.5 h-3.5 text-primary" /> {t.vehiclePlate}
                      </span>
                      <span className="flex items-center gap-1 text-sm text-muted-foreground">
                        <UserCheck className="w-3.5 h-3.5" /> {t.driverName}
                      </span>
                    </div>
                    <p className="text-sm font-medium text-foreground">
                      Booking: <span className="font-mono text-xs">{t.bookingId}</span>
                    </p>
                    <div className="flex flex-wrap gap-4 text-xs text-muted-foreground">
                      <span>Trạng thái API: {t.status}</span>
                      {t.actualStart && <span className="text-emerald-700 dark:text-emerald-400 font-medium">Bắt đầu: {formatDateTime(t.actualStart)}</span>}
                      {t.actualEnd && <span>Kết thúc: {formatDateTime(t.actualEnd)}</span>}
                      {t.distanceKm > 0 && <span>{t.distanceKm} km</span>}
                    </div>
                  </div>

                  {/* Price and Actions */}
                  <div className="flex flex-row sm:flex-col items-center sm:items-end gap-2 justify-between sm:justify-start sm:w-44 shrink-0">
                    <span className="text-[11px] text-muted-foreground">Giá thuộc đơn đặt, không có trên chuyến</span>
                    <div className="flex gap-1 flex-wrap justify-end">
                      <Button size="sm" variant="outline" className="h-7 text-xs" onClick={() => void showStops(t.id)}>
                        Điểm dừng
                      </Button>
                      {t.status === 'PLANNED' && (
                        <Button size="sm" className="h-7 text-xs gap-1" onClick={() => void updateStatus(t.id, 'STARTED')}>
                          <Play className="w-3 h-3" /> Xuất phát
                        </Button>
                      )}
                      {t.status === 'STARTED' && (
                        <Button size="sm" className="h-7 text-xs gap-1 bg-emerald-700 hover:bg-emerald-800 text-white" onClick={() => void updateStatus(t.id, 'COMPLETED')}>
                          <Flag className="w-3 h-3" /> Hoàn thành
                        </Button>
                      )}
                      {(t.status === 'STARTED' || t.status === 'PLANNED') && (
                        <Button size="sm" variant="destructive" className="h-7 text-xs gap-1"
                          onClick={() => { setSelectedTrip(t); setIncidentDesc(''); setIncidentOpen(true); }}>
                          <Siren className="w-3 h-3" /> Báo sự cố
                        </Button>
                      )}
                    </div>
                  </div>
                </div>
              </CardContent>
            </Card>
          ))}
        </div>
      )}

      {stops.length > 0 && selectedTrip && (
        <Card>
          <CardContent className="p-4 text-xs space-y-1">
            <p className="font-semibold">Điểm dừng của chuyến {selectedTrip.id}</p>
            {stops.map((stop) => (
              <p key={stop.id}>{stop.stopOrder}. {stop.stopType} — {stop.address}</p>
            ))}
          </CardContent>
        </Card>
      )}

      {/* Incident Dialog */}
      <Dialog open={incidentOpen} onOpenChange={setIncidentOpen}>
        <DialogContent className="max-w-sm">
          <DialogHeader>
            <DialogTitle className="text-rose-600 flex items-center gap-2">
              <AlertTriangle className="w-5 h-5" /> Báo cáo sự cố trên đường
            </DialogTitle>
          </DialogHeader>
          <div className="space-y-3 py-2">
            <p className="text-sm text-muted-foreground">
              Chuyến: <strong className="text-foreground">{selectedTrip?.bookingCode}</strong> ({selectedTrip?.vehiclePlate})
            </p>
            <div>
              <label htmlFor="f-trips-1" className="block text-xs font-medium mb-1">Mô tả sự cố chi tiết *</label>
              <Textarea id="f-trips-1"
                value={incidentDesc}
                onChange={e => setIncidentDesc(e.target.value)}
                placeholder="Mô tả sự cố (hỏng hóc, va chạm, kẹt xe nghiêm trọng)..."
                rows={4}
              />
            </div>
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={() => setIncidentOpen(false)} disabled={isSubmitting}>Hủy</Button>
            <Button variant="destructive" onClick={() => void handleIncident()} isLoading={isSubmitting}>
              Gửi báo cáo sự cố
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      <Dialog open={createOpen} onOpenChange={setCreateOpen}>
        <DialogContent>
          <DialogHeader><DialogTitle>Tạo chuyến</DialogTitle></DialogHeader>
          <div className="space-y-2">
            <select className="w-full h-9 rounded-md border bg-background px-2 text-sm" value={createForm.bookingId} onChange={(e) => setCreateForm((f) => ({ ...f, bookingId: e.target.value }))}>
              <option value="">Đơn đặt</option>
              {options.bookings.map((item) => <option key={item.id} value={item.id}>{item.id}</option>)}
            </select>
            <select className="w-full h-9 rounded-md border bg-background px-2 text-sm" value={createForm.vehicleId} onChange={(e) => setCreateForm((f) => ({ ...f, vehicleId: e.target.value }))}>
              <option value="">Xe</option>
              {options.vehicles.map((item) => <option key={item.id} value={item.id}>{item.label}</option>)}
            </select>
            <select className="w-full h-9 rounded-md border bg-background px-2 text-sm" value={createForm.driverId} onChange={(e) => setCreateForm((f) => ({ ...f, driverId: e.target.value }))}>
              <option value="">Tài xế</option>
              {options.drivers.map((item) => <option key={item.id} value={item.id}>{item.label}</option>)}
            </select>
            <select aria-label="Trạng thái chuyến" className="w-full h-9 rounded-md border bg-background px-2 text-sm" value={createForm.status} onChange={(e) => setCreateForm((f) => ({ ...f, status: e.target.value }))}>
              {Object.keys(TRIP_STATUS_LABELS).map((s) => <option key={s} value={s}>{TRIP_STATUS_LABELS[s]}</option>)}
            </select>
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={() => setCreateOpen(false)}>Đóng</Button>
            <Button onClick={() => void handleCreate()} isLoading={isSubmitting}>Tạo</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
};
