import React, { useCallback, useEffect, useState } from 'react';
import { Bus, ChevronRight, MapPinned, RefreshCw, Users } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { ErrorState } from '@/components/ui/error-state';
import { Skeleton } from '@/components/ui/skeleton';
import { useToast } from '@/components/ui/toast';
import { getErrorMessage } from '@/lib/api-client';
import { cn } from '@/lib/utils';
import { LoadState, RideBookingStatusBadge, TripStatusBadge, useList } from '@/components/domain/ride-parts';
import { formatTime, mobilityService, type ManifestEntry, type RideTrip } from '@/services/mobility';
import { useLocationSharing, type SharingState } from '@/components/domain/use-location-sharing';

/*
 * Driver view of assigned Shared Ride trips (SM-B7). The driver starts the
 * trip, marks each passenger on board, off the bus or absent, and ends the
 * trip when nobody is left. Only the passenger's name is shown (no phone).
 * Phase C: arrival/departure at each stop, and real position sharing that
 * the driver switches on (the browser asks for permission).
 */

type Detail = { trip: RideTrip; manifest: ManifestEntry[] };

export const DriverRidesPage: React.FC = () => {
  const { toast } = useToast();
  const [showFinished, setShowFinished] = useState(false);
  const list = useList(() => mobilityService.driverTrips(showFinished), 'Không tải được chuyến đi chung.');
  const { reload } = list;
  useEffect(() => { void reload(); }, [reload, showFinished]);

  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [detail, setDetail] = useState<Detail | null>(null);
  const [detailError, setDetailError] = useState<string | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [sharing, setSharing] = useState(false);

  const loadDetail = useCallback(async (id: string) => {
    setDetailError(null);
    try {
      setDetail(await mobilityService.driverTrip(id));
    } catch (err: unknown) {
      setDetailError(getErrorMessage(err, 'Không tải được danh sách khách.'));
    }
  }, []);
  useEffect(() => { if (selectedId) { setDetail(null); void loadDetail(selectedId); } }, [selectedId, loadDetail]);

  const run = async (key: string, action: () => Promise<unknown>, done: string) => {
    setBusy(key);
    try {
      await action();
      toast('success', done);
      if (selectedId) await loadDetail(selectedId);
      await reload();
    } catch (err: unknown) {
      toast('error', getErrorMessage(err, 'Thao tác không thành công.'));
    } finally { setBusy(null); }
  };

  const trip = detail?.trip;
  const running = trip?.status === 'IN_PROGRESS';
  const share = useLocationSharing(running ? trip.id : null, sharing);
  useEffect(() => { setSharing(false); }, [selectedId]);
  const byStop = (order: number) => detail?.manifest.filter((m) => m.pickupOrder === order || m.dropoffOrder === order) ?? [];

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between gap-2">
        <h1 className="text-lg font-semibold">Chuyến đi chung</h1>
        <div className="flex items-center gap-2">
          <label className="flex items-center gap-2 text-xs text-muted-foreground">
            <input type="checkbox" checked={showFinished} onChange={(e) => setShowFinished(e.target.checked)} />
            Cả chuyến đã xong
          </label>
          <Button size="icon" variant="ghost" aria-label="Tải lại" onClick={() => void reload()}><RefreshCw className="h-4 w-4" /></Button>
        </div>
      </div>

      <div className="rounded-xl border bg-card">
        <LoadState {...list} onRetry={() => void reload()}
          empty={{ icon: Bus, title: 'Chưa có chuyến đi chung được giao', description: 'Chuyến sẽ hiện ở đây khi điều hành phân công bạn.' }}>
          {(trips) => (
            <ul className="divide-y">
              {trips.map((t) => (
                <li key={t.id}>
                  <button type="button" onClick={() => setSelectedId(t.id)} aria-current={selectedId === t.id}
                    className={cn('flex min-h-14 w-full items-center gap-3 px-4 py-3 text-left transition-colors hover:bg-muted/50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring',
                      selectedId === t.id && 'bg-muted/60')}>
                    <div className="min-w-0 flex-1">
                      <p className="truncate font-medium">{t.routeName}</p>
                      <p className="text-xs text-muted-foreground">{formatTime(t.departureTime)} · {t.vehiclePlate}</p>
                    </div>
                    <TripStatusBadge status={t.status} />
                    <ChevronRight className="h-4 w-4 text-muted-foreground" aria-hidden />
                  </button>
                </li>
              ))}
            </ul>
          )}
        </LoadState>
      </div>

      {selectedId && (
        <section aria-labelledby="ride-detail" className="space-y-4 rounded-xl border bg-card p-4">
          {detailError ? <ErrorState message={detailError} onRetry={() => void loadDetail(selectedId)} /> : !trip ? (
            <div className="space-y-2" role="status" aria-label="Đang tải"><Skeleton className="h-6 w-1/2" /><Skeleton className="h-24 w-full" /></div>
          ) : (
            <>
              <div className="flex flex-wrap items-center gap-2">
                <h2 id="ride-detail" className="font-semibold">{trip.routeName}</h2>
                <TripStatusBadge status={trip.status} />
                <span className="ml-auto flex items-center gap-1 text-xs text-muted-foreground"><Users className="h-3.5 w-3.5" aria-hidden />{detail.manifest.length} vé</span>
              </div>
              <div className="flex flex-wrap gap-2">
                {(trip.status === 'SCHEDULED' || trip.status === 'OPEN') && (
                  <Button className="h-11 flex-1" isLoading={busy === 'start'}
                    onClick={() => void run('start', () => mobilityService.driverTripAction(trip.id, 'start'), 'Đã bắt đầu chuyến.')}>Bắt đầu chuyến</Button>
                )}
                {running && (
                  <Button className="h-11 flex-1" variant="outline" isLoading={busy === 'complete'}
                    onClick={() => void run('complete', () => mobilityService.driverTripAction(trip.id, 'complete'), 'Đã kết thúc chuyến.')}>Kết thúc chuyến</Button>
                )}
              </div>
              {running && <SharingControl on={sharing} state={share} onToggle={() => setSharing((v) => !v)} />}
              <ol className="space-y-3">
                {trip.stops.map((s) => {
                  const people = byStop(s.stopOrder);
                  return (
                    <li key={s.stopId} className="rounded-lg border p-3">
                      <div className="flex items-center gap-2">
                        <span className="flex h-6 w-6 items-center justify-center rounded-full bg-muted text-xs tabular-nums">{s.stopOrder + 1}</span>
                        <p className="flex-1 font-medium">{s.stopName}</p>
                        <span className="text-xs tabular-nums text-muted-foreground">
                          {s.departedAt ? `Đã rời ${formatTime(s.departedAt)}` : s.arrivedAt ? `Đã đến ${formatTime(s.arrivedAt)}` : formatTime(s.plannedTime)}
                        </span>
                      </div>
                      {running && !s.departedAt && (
                        <div className="mt-2 flex gap-2">
                          {!s.arrivedAt ? (
                            <Button size="sm" variant="outline" className="h-10 flex-1" isLoading={busy === `stop-${s.stopOrder}`}
                              onClick={() => void run(`stop-${s.stopOrder}`, () => mobilityService.stopEvent(trip.id, s.stopOrder, 'arrive'), `Đã đến ${s.stopName}.`)}>
                              Đã đến điểm
                            </Button>
                          ) : (
                            <Button size="sm" variant="outline" className="h-10 flex-1" isLoading={busy === `stop-${s.stopOrder}`}
                              onClick={() => void run(`stop-${s.stopOrder}`, () => mobilityService.stopEvent(trip.id, s.stopOrder, 'depart'), `Đã rời ${s.stopName}.`)}>
                              Rời điểm
                            </Button>
                          )}
                        </div>
                      )}
                      {people.length > 0 && (
                        <ul className="mt-2 space-y-2">
                          {people.map((m) => {
                            const pickupHere = m.pickupOrder === s.stopOrder;
                            return (
                              <li key={`${m.bookingId}-${s.stopOrder}`} className="flex flex-wrap items-center gap-2 rounded-md bg-muted/40 px-2 py-2 text-sm">
                                <span className="text-xs font-medium uppercase text-muted-foreground">{pickupHere ? 'Đón' : 'Trả'}</span>
                                <span className="font-medium">{m.customerName}</span>
                                <span className="text-xs text-muted-foreground">{m.seats} ghế{m.seatNumbers.length ? ` · số ${m.seatNumbers.join(', ')}` : ''}</span>
                                <RideBookingStatusBadge status={m.status} />
                                {running && pickupHere && m.status === 'BOOKED' && (
                                  <span className="ml-auto flex gap-2">
                                    <Button size="sm" className="h-9" isLoading={busy === `${m.bookingId}-board`}
                                      onClick={() => void run(`${m.bookingId}-board`, () => mobilityService.driverBookingAction(m.bookingId, 'board'), 'Đã đón khách.')}>Lên xe</Button>
                                    <Button size="sm" variant="ghost" className="h-9" isLoading={busy === `${m.bookingId}-noshow`}
                                      onClick={() => void run(`${m.bookingId}-noshow`, () => mobilityService.driverBookingAction(m.bookingId, 'no-show'), 'Đã ghi vắng mặt.')}>Vắng</Button>
                                  </span>
                                )}
                                {running && !pickupHere && m.status === 'BOARDED' && (
                                  <Button size="sm" className="ml-auto h-9" variant="outline" isLoading={busy === `${m.bookingId}-alight`}
                                    onClick={() => void run(`${m.bookingId}-alight`, () => mobilityService.driverBookingAction(m.bookingId, 'alight'), 'Khách đã xuống xe.')}>Xuống xe</Button>
                                )}
                              </li>
                            );
                          })}
                        </ul>
                      )}
                    </li>
                  );
                })}
              </ol>
            </>
          )}
        </section>
      )}
    </div>
  );
};

const SHARING_TEXT: Record<SharingState['kind'], string> = {
  off: 'Đang tắt. Bật để khách có vé theo dõi được xe.',
  waiting: 'Đang chờ vị trí từ thiết bị…',
  sharing: 'Đang chia sẻ vị trí.',
  denied: 'Trình duyệt chưa cho phép lấy vị trí. Hãy cấp quyền vị trí cho trang này.',
  unsupported: 'Thiết bị không hỗ trợ lấy vị trí.',
  error: 'Có lỗi khi gửi vị trí.',
};

const SharingControl: React.FC<{ on: boolean; state: SharingState; onToggle: () => void }> = ({ on, state, onToggle }) => (
  <div className={cn('flex flex-col gap-2 rounded-lg border p-3 sm:flex-row sm:items-center',
    state.kind === 'sharing' && 'border-emerald-300 bg-emerald-50/60 dark:border-emerald-800 dark:bg-emerald-950/30')}>
    <MapPinned className="hidden h-5 w-5 text-muted-foreground sm:block" aria-hidden />
    <p className="flex-1 text-sm" role="status">
      {SHARING_TEXT[state.kind]}
      {state.kind === 'sharing' && <span className="text-muted-foreground"> Lần gửi gần nhất {formatTime(state.lastSentAt)}.</span>}
      {state.kind === 'error' && <span className="text-muted-foreground"> {state.message}</span>}
    </p>
    <Button className="h-11" variant={on ? 'outline' : 'default'} aria-pressed={on} onClick={onToggle}>
      {on ? 'Dừng chia sẻ' : 'Chia sẻ vị trí'}
    </Button>
  </div>
);
