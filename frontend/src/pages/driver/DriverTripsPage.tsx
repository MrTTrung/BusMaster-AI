import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { AlertOctagon, Bus, CheckCircle2, ChevronRight, Clock3, MapPin, RefreshCw } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from '@/components/ui/dialog';
import { Textarea } from '@/components/ui/textarea';
import { Select } from '@/components/ui/select';
import { FormField, FormAlert } from '@/components/ui/form-field';
import { EmptyState } from '@/components/ui/empty-state';
import { ErrorState } from '@/components/ui/error-state';
import { Skeleton } from '@/components/ui/skeleton';
import { tripService, INCIDENT_CATEGORIES, INCIDENT_TYPES, type IncidentCategory, type IncidentType, type TripStop } from '@/services/trips';
import { INCIDENT_CATEGORY_LABELS, INCIDENT_TYPE_LABELS, STOP_TYPE_LABELS, TRIP_STATUS_LABELS } from '@/lib/status-labels';
import { getErrorMessage } from '@/lib/api-client';
import { cn, formatDateTime } from '@/lib/utils';
import type { Trip } from '@/types';

/*
 * Driver view of assigned trips. The backend returns only the trips of the
 * signed-in driver's profile and lets a driver report an incident; changing a
 * trip status stays with ADMIN/STAFF. A driver cannot read bookings, so the
 * departure time and route are only shown when the trip has stops.
 */

const TONE: Record<string, 'info' | 'success' | 'warning' | 'danger' | 'secondary'> = {
  PLANNED: 'info',
  STARTED: 'success',
  ARRIVED_PICKUP: 'warning',
  COMPLETED: 'secondary',
  INCIDENT: 'danger',
  CANCELLED: 'danger',
};

const TripStatus: React.FC<{ status: string }> = ({ status }) => (
  <Badge variant={TONE[status] ?? 'outline'} className="font-medium">{TRIP_STATUS_LABELS[status] ?? status}</Badge>
);

const MIN_DESCRIPTION = 5;

export const DriverTripsPage: React.FC = () => {
  const [trips, setTrips] = useState<Trip[]>([]);
  const [stops, setStops] = useState<TripStop[]>([]);
  const [stopsState, setStopsState] = useState<'idle' | 'loading' | 'error'>('idle');
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [incidentOpen, setIncidentOpen] = useState(false);
  const [incidentCategory, setIncidentCategory] = useState<IncidentCategory>('BREAKDOWN');
  const [incidentType, setIncidentType] = useState<IncidentType>('VEHICLE');
  const [incidentDesc, setIncidentDesc] = useState('');
  const [descTouched, setDescTouched] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const inFlight = useRef(false);
  const detailRef = useRef<HTMLElement>(null);

  const loadTrips = useCallback(async () => {
    setIsLoading(true);
    setError(null);
    try {
      const response = await tripService.getTrips({ limit: 50 });
      setTrips(response.items);
      setSelectedId((current) => (current && response.items.some((t) => t.id === current) ? current : response.items[0]?.id ?? null));
    } catch (err: unknown) {
      setError(getErrorMessage(err, 'Không tải được danh sách chuyến.'));
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadTrips();
  }, [loadTrips]);

  useEffect(() => {
    if (!selectedId) {
      setStops([]);
      setStopsState('idle');
      return;
    }
    let cancelled = false;
    setStopsState('loading');
    tripService
      .getTripStops(selectedId)
      .then((items) => {
        if (cancelled) return;
        setStops([...items].sort((a, b) => a.stopOrder - b.stopOrder));
        setStopsState('idle');
      })
      .catch(() => {
        if (cancelled) return;
        setStops([]);
        setStopsState('error');
      });
    return () => {
      cancelled = true;
    };
  }, [selectedId]);

  const selected = trips.find((trip) => trip.id === selectedId) ?? null;
  const descError =
    incidentDesc.trim().length < MIN_DESCRIPTION ? `Mô tả tối thiểu ${MIN_DESCRIPTION} ký tự để điều hành hiểu tình huống.` : undefined;

  const openIncident = () => {
    setSubmitError(null);
    setDescTouched(false);
    setIncidentOpen(true);
  };

  const handleReportIncident = async () => {
    setDescTouched(true);
    if (!selected || descError || inFlight.current) return;
    inFlight.current = true;
    setIsSubmitting(true);
    setSubmitError(null);
    try {
      await tripService.reportIncident(selected.id, { incidentType, category: incidentCategory, description: incidentDesc });
      setIncidentOpen(false);
      setIncidentDesc('');
      setNotice('Đã gửi báo cáo sự cố tới điều hành. Trạng thái chuyến không tự thay đổi.');
    } catch (err: unknown) {
      setSubmitError(getErrorMessage(err, 'Không gửi được báo cáo sự cố.'));
    } finally {
      inFlight.current = false;
      setIsSubmitting(false);
    }
  };

  const selectTrip = (id: string) => {
    setSelectedId(id);
    setNotice(null);
    // On phones the detail sits below the list: bring it into view.
    requestAnimationFrame(() => detailRef.current?.scrollIntoView({ block: 'start', behavior: 'smooth' }));
  };

  return (
    <div className="space-y-5">
      <div className="flex items-end justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold tracking-tight text-foreground">Chuyến được phân công</h1>
          <p className="mt-1 text-sm text-muted-foreground">Chỉ hiện chuyến của hồ sơ tài xế gắn với tài khoản này.</p>
        </div>
        <Button variant="outline" size="icon" className="h-11 w-11 shrink-0" onClick={() => void loadTrips()} disabled={isLoading} aria-label="Tải lại danh sách chuyến">
          <RefreshCw className={cn('h-4 w-4', isLoading && 'animate-spin')} aria-hidden="true" />
        </Button>
      </div>

      {notice && <FormAlert tone="success">{notice}</FormAlert>}

      {isLoading ? (
        <div className="space-y-3" role="status" aria-label="Đang tải chuyến">
          {Array.from({ length: 3 }).map((_, i) => <Skeleton key={i} className="h-20 w-full rounded-xl" />)}
        </div>
      ) : error ? (
        <ErrorState message={error} onRetry={() => void loadTrips()} />
      ) : trips.length === 0 ? (
        <EmptyState icon={Bus} title="Chưa có chuyến nào" description="Trang này liệt kê chuyến thuê nguyên xe. Chuyến đi chung theo tuyến nằm ở trang riêng."
          action={<Button asChild variant="outline"><Link to="/driver/rides">Xem chuyến đi chung</Link></Button>} />
      ) : (
        <>
          <ul className="space-y-2.5" aria-label="Danh sách chuyến">
            {trips.map((trip) => {
              const active = trip.id === selectedId;
              return (
                <li key={trip.id}>
                  <button
                    type="button"
                    onClick={() => selectTrip(trip.id)}
                    aria-current={active ? 'true' : undefined}
                    className={cn(
                      'flex w-full items-center gap-3 rounded-xl border bg-card p-4 text-left shadow-xs transition-colors',
                      'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring',
                      active ? 'border-primary ring-1 ring-primary/30' : 'hover:border-primary/40'
                    )}
                  >
                    <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-slate-100 text-slate-700 dark:bg-muted dark:text-slate-200">
                      <Bus className="h-5 w-5" aria-hidden="true" />
                    </span>
                    <span className="min-w-0 flex-1">
                      <span className="block font-mono text-sm font-semibold text-foreground">{trip.vehiclePlate || 'Chưa có biển số'}</span>
                      <span className="mt-0.5 block text-xs text-muted-foreground">
                        {trip.actualStart ? `Bắt đầu ${formatDateTime(trip.actualStart)}` : `Tạo ngày ${formatDateTime(trip.createdAt)}`}
                      </span>
                    </span>
                    <TripStatus status={trip.status} />
                    <ChevronRight className="h-4 w-4 shrink-0 text-muted-foreground" aria-hidden="true" />
                  </button>
                </li>
              );
            })}
          </ul>

          {selected && (
            <section ref={detailRef} aria-labelledby="trip-detail-title" className="scroll-mt-20 rounded-xl border bg-card shadow-xs">
              <div className="flex flex-wrap items-start justify-between gap-2 border-b p-4">
                <div>
                  <h2 id="trip-detail-title" className="text-base font-semibold text-foreground">Chi tiết chuyến</h2>
                  <p className="mt-0.5 font-mono text-sm text-muted-foreground">{selected.vehiclePlate || 'Chưa có biển số'}</p>
                </div>
                <TripStatus status={selected.status} />
              </div>

              <dl className="grid grid-cols-2 gap-x-4 gap-y-3 p-4 text-sm">
                <div><dt className="text-xs text-muted-foreground">Bắt đầu thực tế</dt><dd className="mt-0.5 font-medium">{formatDateTime(selected.actualStart)}</dd></div>
                <div><dt className="text-xs text-muted-foreground">Kết thúc thực tế</dt><dd className="mt-0.5 font-medium">{formatDateTime(selected.actualEnd)}</dd></div>
                <div><dt className="text-xs text-muted-foreground">Quãng đường</dt><dd className="mt-0.5 font-medium">{selected.distanceKm != null ? `${selected.distanceKm} km` : '—'}</dd></div>
                <div><dt className="text-xs text-muted-foreground">Tài xế</dt><dd className="mt-0.5 font-medium">{selected.driverName || '—'}</dd></div>
              </dl>

              <div className="border-t p-4">
                <h3 className="flex items-center gap-1.5 text-sm font-semibold text-foreground">
                  <MapPin className="h-4 w-4 text-muted-foreground" aria-hidden="true" /> Lộ trình
                </h3>
                {stopsState === 'loading' ? (
                  <Skeleton className="mt-3 h-12 w-full" />
                ) : stopsState === 'error' ? (
                  <p className="mt-2 text-sm text-rose-700 dark:text-rose-300">Không tải được điểm dừng.</p>
                ) : stops.length === 0 ? (
                  <p className="mt-2 text-sm text-muted-foreground">Điều hành chưa nhập điểm dừng cho chuyến này.</p>
                ) : (
                  <ol className="mt-3 space-y-3 border-l-2 border-slate-200 pl-4 dark:border-border">
                    {stops.map((stop) => (
                      <li key={stop.id} className="relative">
                        <span className="absolute -left-[1.4rem] top-1 h-2.5 w-2.5 rounded-full border-2 border-white bg-primary dark:border-card" aria-hidden="true" />
                        <p className="text-xs font-medium text-muted-foreground">
                          {stop.stopOrder}. {STOP_TYPE_LABELS[stop.stopType.toUpperCase()] ?? stop.stopType}
                          {stop.plannedTime && <span className="ml-2 inline-flex items-center gap-1"><Clock3 className="h-3 w-3" aria-hidden="true" />{formatDateTime(stop.plannedTime)}</span>}
                        </p>
                        <p className="text-sm text-foreground">{stop.address}</p>
                      </li>
                    ))}
                  </ol>
                )}
              </div>

              <div className="border-t p-4">
                <Button variant="destructive" className="h-12 w-full text-base" onClick={openIncident}>
                  <AlertOctagon className="mr-2 h-5 w-5" aria-hidden="true" /> Báo sự cố
                </Button>
                <p className="mt-2 flex items-start gap-1.5 text-xs text-muted-foreground">
                  <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                  Báo cáo được gửi tới điều hành. Đổi trạng thái chuyến do quản trị viên hoặc nhân viên thực hiện.
                </p>
              </div>
            </section>
          )}
        </>
      )}

      <Dialog open={incidentOpen} onOpenChange={(open) => !isSubmitting && setIncidentOpen(open)}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Báo sự cố</DialogTitle>
            <DialogDescription>Chuyến {selected?.vehiclePlate || ''}. Điều hành nhận báo cáo ngay khi bạn gửi.</DialogDescription>
          </DialogHeader>
          <form
            className="space-y-4"
            noValidate
            onSubmit={(e) => {
              e.preventDefault();
              void handleReportIncident();
            }}
          >
            {submitError && <FormAlert tone="error">{submitError}</FormAlert>}
            <div className="grid gap-4 sm:grid-cols-2">
              <FormField id="incident-type" label="Liên quan đến">
                {(c) => (
                  <Select id={c.id} value={incidentType} onChange={(e) => setIncidentType(e.target.value as IncidentType)}>
                    {INCIDENT_TYPES.map((v) => <option key={v} value={v}>{INCIDENT_TYPE_LABELS[v]}</option>)}
                  </Select>
                )}
              </FormField>
              <FormField id="incident-category" label="Loại sự cố">
                {(c) => (
                  <Select id={c.id} value={incidentCategory} onChange={(e) => setIncidentCategory(e.target.value as IncidentCategory)}>
                    {INCIDENT_CATEGORIES.map((v) => <option key={v} value={v}>{INCIDENT_CATEGORY_LABELS[v]}</option>)}
                  </Select>
                )}
              </FormField>
            </div>
            <FormField id="incident-desc" label="Mô tả" required error={descTouched ? descError : undefined}>
              {({ error: _e, ...c }) => (
                <Textarea
                  {...c}
                  value={incidentDesc}
                  onChange={(e) => setIncidentDesc(e.target.value)}
                  onBlur={() => setDescTouched(true)}
                  rows={4}
                  maxLength={2000}
                  placeholder="Ví dụ: xe báo lỗi động cơ, đang dừng ở km 25 cao tốc"
                />
              )}
            </FormField>
            <DialogFooter className="gap-2">
              <Button type="button" variant="outline" onClick={() => setIncidentOpen(false)} disabled={isSubmitting}>Hủy</Button>
              <Button type="submit" variant="destructive" isLoading={isSubmitting}>Gửi báo cáo</Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>
    </div>
  );
};
