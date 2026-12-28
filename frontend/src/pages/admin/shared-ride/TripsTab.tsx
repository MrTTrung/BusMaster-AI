import React, { useEffect, useState } from 'react';
import { Bus } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Textarea } from '@/components/ui/textarea';
import { FormAlert, FormField } from '@/components/ui/form-field';
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from '@/components/ui/dialog';
import { useToast } from '@/components/ui/toast';
import { getErrorMessage } from '@/lib/api-client';
import { GuestLine } from '@/components/domain/guest-booking';
import { LoadState, RideBookingStatusBadge, Section, TripStatusBadge, nativeSelect, useList } from '@/components/domain/ride-parts';
import { LiveTripPanel } from '@/components/domain/live-trip-panel';
import {
  formatTime, formatVnd, mobilityService,
  type RideBooking, type RideRoute, type RideTrip, type RideTripStatus,
} from '@/services/mobility';
import { vehicleService } from '@/services/vehicles';
import { driverService } from '@/services/drivers';
import type { Driver, Vehicle } from '@/types';

/* Trips on a route (SM-B4): staff schedule, open for sale and cancel them.
 * Vehicle/driver conflicts with Charter and other rides are refused by the
 * backend and shown as returned. */

const toIsoWithZone = (local: string) => (local ? new Date(local).toISOString() : '');

export const TripsTab: React.FC<{ isAdmin: boolean }> = ({ isAdmin }) => {
  const { toast } = useToast();
  const [status, setStatus] = useState<RideTripStatus | ''>('');
  const list = useList(async () => (await mobilityService.listTrips({ status: status || undefined })).items, 'Không tải được chuyến.');
  const { reload } = list;
  useEffect(() => { void reload(); }, [reload, status]);

  const [routes, setRoutes] = useState<RideRoute[]>([]);
  const [vehicles, setVehicles] = useState<Vehicle[]>([]);
  const [drivers, setDrivers] = useState<Driver[]>([]);
  const [optionsError, setOptionsError] = useState<string | null>(null);
  useEffect(() => {
    Promise.all([mobilityService.listRoutes(), vehicleService.getVehicles({ limit: 500 }), driverService.getDrivers({ limit: 500, status: 'ACTIVE' })])
      .then(([r, v, d]) => { setRoutes(r.items.filter((x) => x.isActive)); setVehicles(v.items); setDrivers(d.items); })
      .catch((err: unknown) => setOptionsError(getErrorMessage(err, 'Không tải được tuyến, xe hoặc tài xế.')));
  }, []);

  const [form, setForm] = useState({ routeId: '', vehicleId: '', driverId: '', departure: '', capacity: '' });
  const [touched, setTouched] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [cancelling, setCancelling] = useState<RideTrip | null>(null);
  const [viewing, setViewing] = useState<RideTrip | null>(null);
  const [watching, setWatching] = useState<RideTrip | null>(null);

  const errors: Record<string, string> = {};
  if (!form.routeId) errors.routeId = 'Chọn tuyến.';
  if (!form.vehicleId) errors.vehicleId = 'Chọn xe.';
  if (!form.driverId) errors.driverId = 'Chọn tài xế.';
  if (!form.departure) errors.departure = 'Chọn giờ khởi hành.';
  else if (new Date(form.departure).getTime() <= Date.now()) errors.departure = 'Giờ khởi hành phải ở tương lai.';
  const vehicle = vehicles.find((v) => v.id === form.vehicleId);
  if (form.capacity && vehicle && Number(form.capacity) > vehicle.seatCapacity) errors.capacity = `Xe này có ${vehicle.seatCapacity} ghế.`;

  const create = async () => {
    setTouched(true);
    if (Object.keys(errors).length) return;
    setSaving(true); setFormError(null);
    try {
      await mobilityService.createTrip({
        routeId: form.routeId, vehicleId: form.vehicleId, driverId: form.driverId,
        departureTime: toIsoWithZone(form.departure), seatCapacity: form.capacity ? Number(form.capacity) : undefined,
      });
      toast('success', 'Đã lên lịch chuyến.');
      setForm({ routeId: '', vehicleId: '', driverId: '', departure: '', capacity: '' }); setTouched(false);
      await reload();
    } catch (err: unknown) {
      setFormError(getErrorMessage(err, 'Không tạo được chuyến.'));
    } finally { setSaving(false); }
  };

  const openTrip = async (trip: RideTrip) => {
    setBusyId(trip.id);
    try {
      await mobilityService.openTrip(trip.id);
      toast('success', 'Đã mở bán chuyến.');
      await reload();
    } catch (err: unknown) {
      toast('error', getErrorMessage(err, 'Không mở bán được chuyến.'));
    } finally { setBusyId(null); }
  };

  const set = (key: keyof typeof form) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) => setForm((f) => ({ ...f, [key]: e.target.value }));

  return (
    <div className="space-y-6">
      {isAdmin && <CancelSetting />}
      <div className="grid gap-6 xl:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
        <Section id="trip-list" title="Chuyến đi chung" actions={
          <select aria-label="Lọc trạng thái chuyến" className={nativeSelect} value={status} onChange={(e) => setStatus(e.target.value as RideTripStatus | '')}>
            <option value="">Tất cả</option>
            <option value="SCHEDULED">Đã lên lịch</option>
            <option value="OPEN">Đang mở bán</option>
            <option value="IN_PROGRESS">Đang chạy</option>
            <option value="COMPLETED">Hoàn thành</option>
            <option value="CANCELLED">Đã huỷ</option>
          </select>
        }>
          <LoadState {...list} onRetry={() => void reload()}
            empty={{ icon: Bus, title: status ? 'Không có chuyến phù hợp' : 'Chưa có chuyến', description: 'Lên lịch chuyến trên một tuyến đang dùng.' }}>
            {(trips) => (
              <ul className="divide-y">
                {trips.map((t) => (
                  <li key={t.id} className="flex flex-col gap-3 px-5 py-4 md:flex-row md:items-center">
                    <div className="min-w-0 flex-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <p className="font-medium">{t.routeName}</p>
                        <TripStatusBadge status={t.status} />
                      </div>
                      <p className="mt-1 text-xs text-muted-foreground">
                        {formatTime(t.departureTime)} → {formatTime(t.arrivalTime)} · {t.vehiclePlate}
                      </p>
                      <SeatMeter used={t.bookedSeatsMax} total={t.seatCapacity} />
                    </div>
                    <div className="flex flex-wrap gap-2">
                      <Button size="sm" variant="outline" className="h-8" onClick={() => setViewing(t)}>Khách</Button>
                      {t.status === 'IN_PROGRESS' && (
                        <Button size="sm" variant="outline" className="h-8" onClick={() => setWatching(t)}>Theo dõi</Button>
                      )}
                      {t.status === 'SCHEDULED' && (
                        <Button size="sm" className="h-8" isLoading={busyId === t.id} onClick={() => void openTrip(t)}>Mở bán</Button>
                      )}
                      {(t.status === 'SCHEDULED' || t.status === 'OPEN') && (
                        <Button size="sm" variant="ghost" className="h-8" onClick={() => setCancelling(t)}>Huỷ chuyến</Button>
                      )}
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </LoadState>
        </Section>

        <section aria-labelledby="trip-form" className="h-fit rounded-xl border bg-card p-5 shadow-xs">
          <h2 id="trip-form" className="text-sm font-semibold">Lên lịch chuyến</h2>
          <p className="mt-1 text-xs text-muted-foreground">Giờ tại các điểm lấy theo tuyến. Xe hoặc tài xế bận (kể cả chuyến thuê nguyên xe) sẽ bị từ chối.</p>
          {optionsError && <div className="mt-3"><FormAlert tone="error">{optionsError}</FormAlert></div>}
          <form className="mt-4 space-y-4" noValidate onSubmit={(e) => { e.preventDefault(); void create(); }}>
            {formError && <FormAlert tone="error">{formError}</FormAlert>}
            <FormField id="trip-route" label="Tuyến" required error={touched ? errors.routeId : undefined}>
              {({ error: _e, ...c }) => (
                <select {...c} className={`${nativeSelect} w-full`} value={form.routeId} onChange={set('routeId')}>
                  <option value="">Chọn tuyến</option>
                  {routes.map((r) => <option key={r.id} value={r.id}>{r.name} ({r.code})</option>)}
                </select>
              )}
            </FormField>
            <FormField id="trip-vehicle" label="Xe" required error={touched ? errors.vehicleId : undefined}>
              {({ error: _e, ...c }) => (
                <select {...c} className={`${nativeSelect} w-full`} value={form.vehicleId} onChange={set('vehicleId')}>
                  <option value="">Chọn xe</option>
                  {vehicles.map((v) => <option key={v.id} value={v.id}>{v.licensePlate} · {v.seatCapacity} ghế</option>)}
                </select>
              )}
            </FormField>
            <FormField id="trip-driver" label="Tài xế" required error={touched ? errors.driverId : undefined}>
              {({ error: _e, ...c }) => (
                <select {...c} className={`${nativeSelect} w-full`} value={form.driverId} onChange={set('driverId')}>
                  <option value="">Chọn tài xế</option>
                  {drivers.map((d) => <option key={d.id} value={d.id}>{d.fullName || d.licenseNumber}</option>)}
                </select>
              )}
            </FormField>
            <div className="grid grid-cols-[minmax(0,2fr)_minmax(0,1fr)] gap-3">
              <FormField id="trip-departure" label="Khởi hành" required error={touched ? errors.departure : undefined}>
                {({ error: _e, ...c }) => <Input {...c} type="datetime-local" value={form.departure} onChange={set('departure')} />}
              </FormField>
              <FormField id="trip-capacity" label="Số ghế bán" hint="Trống = số ghế xe" error={touched ? errors.capacity : undefined}>
                {({ error: _e, ...c }) => <Input {...c} inputMode="numeric" value={form.capacity} onChange={(e) => setForm((f) => ({ ...f, capacity: e.target.value.replace(/\D/g, '') }))} />}
              </FormField>
            </div>
            <Button type="submit" className="w-full" isLoading={saving}>Lên lịch</Button>
          </form>
        </section>
      </div>

      <CancelTripDialog trip={cancelling} onClose={() => setCancelling(null)} onDone={() => { setCancelling(null); void reload(); }} />
      <TripBookingsDialog trip={viewing} onClose={() => setViewing(null)} />
      <Dialog open={watching !== null} onOpenChange={(o) => { if (!o) setWatching(null); }}>
        <DialogContent className="max-h-[85vh] overflow-y-auto sm:max-w-lg">
          <DialogHeader>
            <DialogTitle>Theo dõi {watching?.routeName}</DialogTitle>
            <DialogDescription>{watching ? `${watching.vehiclePlate} · khởi hành ${formatTime(watching.departureTime)}` : ''}</DialogDescription>
          </DialogHeader>
          {watching && <LiveTripPanel load={() => mobilityService.tripLive(watching.id)} />}
        </DialogContent>
      </Dialog>
    </div>
  );
};

export const SeatMeter: React.FC<{ used: number; total: number }> = ({ used, total }) => {
  const pct = total ? Math.min(100, Math.round((used / total) * 100)) : 0;
  return (
    <div className="mt-2 flex items-center gap-2" title="Số ghế đã bán ở chặng đông nhất">
      <div className="h-1.5 w-28 overflow-hidden rounded-full bg-muted" role="meter" aria-valuemin={0} aria-valuemax={total} aria-valuenow={used}
        aria-label="Ghế đã bán ở chặng đông nhất">
        <div className="h-full rounded-full bg-primary transition-[width] duration-500" style={{ width: `${pct}%` }} />
      </div>
      <span className="text-xs tabular-nums text-muted-foreground">{used}/{total} ghế</span>
    </div>
  );
};

const CancelTripDialog: React.FC<{ trip: RideTrip | null; onClose: () => void; onDone: () => void }> = ({ trip, onClose, onDone }) => {
  const [reason, setReason] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  useEffect(() => { setReason(''); setError(null); }, [trip]);
  const submit = async () => {
    if (!trip) return;
    if (reason.trim().length < 5) { setError('Lý do tối thiểu 5 ký tự.'); return; }
    setSaving(true); setError(null);
    try {
      await mobilityService.cancelTrip(trip.id, reason);
      onDone();
    } catch (err: unknown) {
      setError(getErrorMessage(err, 'Không huỷ được chuyến.'));
    } finally { setSaving(false); }
  };
  return (
    <Dialog open={trip !== null} onOpenChange={(o) => { if (!o) onClose(); }}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Huỷ chuyến {trip?.routeName}</DialogTitle>
          <DialogDescription>Chỉ huỷ được khi không còn khách đã đặt. Huỷ từng vé trước nếu cần.</DialogDescription>
        </DialogHeader>
        {error && <FormAlert tone="error">{error}</FormAlert>}
        <FormField id="cancel-reason" label="Lý do" required>
          {({ error: _e, ...c }) => <Textarea {...c} rows={3} value={reason} onChange={(e) => setReason(e.target.value)} />}
        </FormField>
        <DialogFooter>
          <Button variant="outline" onClick={onClose}>Đóng</Button>
          <Button variant="destructive" isLoading={saving} onClick={() => void submit()}>Huỷ chuyến</Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
};

const TripBookingsDialog: React.FC<{ trip: RideTrip | null; onClose: () => void }> = ({ trip, onClose }) => {
  const { toast } = useToast();
  const [items, setItems] = useState<RideBooking[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [cancelId, setCancelId] = useState<string | null>(null);
  const [reason, setReason] = useState('');
  const load = React.useCallback(() => {
    if (!trip) return;
    setItems(null); setError(null);
    mobilityService.tripBookings(trip.id).then(setItems).catch((err: unknown) => setError(getErrorMessage(err, 'Không tải được danh sách khách.')));
  }, [trip]);
  useEffect(() => { load(); setCancelId(null); }, [load]);

  const cancel = async (id: string) => {
    if (reason.trim().length < 5) { toast('error', 'Lý do huỷ tối thiểu 5 ký tự.'); return; }
    try {
      await mobilityService.cancelBooking(id, reason);
      toast('success', 'Đã huỷ vé và trả ghế.');
      setCancelId(null); setReason(''); load();
    } catch (err: unknown) {
      toast('error', getErrorMessage(err, 'Không huỷ được vé.'));
    }
  };

  return (
    <Dialog open={trip !== null} onOpenChange={(o) => { if (!o) onClose(); }}>
      <DialogContent className="max-h-[85vh] overflow-y-auto sm:max-w-xl">
        <DialogHeader>
          <DialogTitle>Khách trên chuyến {trip?.routeName}</DialogTitle>
          <DialogDescription>{trip ? `${formatTime(trip.departureTime)} · ${trip.vehiclePlate}` : ''}</DialogDescription>
        </DialogHeader>
        <LoadState items={items} loading={items === null && !error} error={error} onRetry={load}
          empty={{ title: 'Chưa có khách đặt chỗ' }}>
          {(bookings) => (
            <ul className="divide-y rounded-lg border">
              {bookings.map((b) => (
                <li key={b.id} className="space-y-2 px-3 py-2 text-sm">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-medium">{b.pickupName} → {b.dropoffName}</span>
                    <RideBookingStatusBadge status={b.status} />
                    <span className="ml-auto tabular-nums">{formatVnd(b.totalAmount)}</span>
                  </div>
                  <p className="text-xs text-muted-foreground">
                    {b.seats} ghế{b.seatNumbers.length ? ` · số ${b.seatNumbers.join(', ')}` : ''} · đón {formatTime(b.pickupTime)}
                  </p>
                  <GuestLine guest={b.guest} />
                  {b.status === 'BOOKED' && (cancelId === b.id ? (
                    <div className="flex gap-2">
                      <Input aria-label="Lý do huỷ vé" placeholder="Lý do huỷ (≥ 5 ký tự)" value={reason} onChange={(e) => setReason(e.target.value)} />
                      <Button size="sm" variant="destructive" onClick={() => void cancel(b.id)}>Xác nhận</Button>
                    </div>
                  ) : (
                    <Button size="sm" variant="ghost" className="h-7 px-2" onClick={() => { setCancelId(b.id); setReason(''); }}>Huỷ vé</Button>
                  ))}
                </li>
              ))}
            </ul>
          )}
        </LoadState>
        <DialogFooter><Button variant="outline" onClick={onClose}>Đóng</Button></DialogFooter>
      </DialogContent>
    </Dialog>
  );
};

const CancelSetting: React.FC = () => {
  const { toast } = useToast();
  const [value, setValue] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  useEffect(() => {
    mobilityService.getSettings()
      .then((s) => setValue(s.cancelCutoffMinutes == null ? '' : String(s.cancelCutoffMinutes)))
      .catch((err: unknown) => setError(getErrorMessage(err, 'Không tải được cấu hình.')));
  }, []);
  const save = async () => {
    setSaving(true);
    try {
      const s = await mobilityService.updateSettings(value ? Number(value) : null);
      setValue(s.cancelCutoffMinutes == null ? '' : String(s.cancelCutoffMinutes));
      toast('success', 'Đã lưu cấu hình huỷ vé.');
    } catch (err: unknown) {
      toast('error', getErrorMessage(err, 'Không lưu được cấu hình.'));
    } finally { setSaving(false); }
  };
  return (
    <section aria-labelledby="cancel-setting" className="rounded-xl border bg-card p-5 shadow-xs">
      <h2 id="cancel-setting" className="text-sm font-semibold">Khách tự huỷ vé</h2>
      <p className="mt-1 text-xs text-muted-foreground">
        Để trống: khách không tự huỷ, nhân viên huỷ giúp. Nhập số phút: khách tự huỷ được đến trước giờ đón chừng ấy phút. Không hoàn tiền tự động.
      </p>
      {error ? <div className="mt-3"><FormAlert tone="error">{error}</FormAlert></div> : value === null ? (
        <p className="mt-3 text-sm text-muted-foreground" role="status">Đang tải…</p>
      ) : (
        <form className="mt-3 flex flex-col gap-2 sm:flex-row sm:items-end" noValidate onSubmit={(e) => { e.preventDefault(); void save(); }}>
          <FormField id="cancel-cutoff" label="Hạn tự huỷ (phút trước giờ đón)" className="sm:w-72">
            {({ error: _e, ...c }) => <Input {...c} inputMode="numeric" placeholder="Tắt" value={value} onChange={(e) => setValue(e.target.value.replace(/\D/g, '').slice(0, 5))} />}
          </FormField>
          <Button type="submit" isLoading={saving}>Lưu</Button>
        </form>
      )}
    </section>
  );
};
