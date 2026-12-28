import React, { useEffect, useMemo, useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { ArrowRight, Bus, MapPin, Ticket } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { FormAlert, FormField } from '@/components/ui/form-field';
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from '@/components/ui/dialog';
import { useToast } from '@/components/ui/toast';
import { useAuth } from '@/context/AuthContext';
import { getErrorMessage } from '@/lib/api-client';
import { LoadState, RideBookingStatusBadge, nativeSelect, useList } from '@/components/domain/ride-parts';
import { GuestBookDialog } from '@/components/domain/guest-booking';
import { LiveTripPanel } from '@/components/domain/live-trip-panel';
import { formatTime, formatVnd, mobilityService, type PublicStop, type PublicTrip } from '@/services/mobility';

/*
 * Shared Ride for customers (SM-B5, SM-B8). Search is public and shows only
 * what the backend allows (no plate, driver or other passengers). A visitor
 * books as a guest or signs in; seats are assigned by the system. No payment
 * is taken here (SM-Q3 open).
 */

const today = () => new Date(Date.now() + 7 * 3600_000).toISOString().slice(0, 10); // Asia/Ho_Chi_Minh

export const RideSearchPage: React.FC = () => {
  const { user } = useAuth();
  const isCustomer = user?.role?.toUpperCase() === 'CUSTOMER';
  const navigate = useNavigate();
  const { toast } = useToast();

  const [stops, setStops] = useState<PublicStop[] | null>(null);
  const [stopsError, setStopsError] = useState<string | null>(null);
  const loadStops = React.useCallback(() => {
    setStopsError(null);
    mobilityService.publicStops().then(setStops).catch((err: unknown) => setStopsError(getErrorMessage(err, 'Không tải được danh sách điểm dừng.')));
  }, []);
  useEffect(() => { loadStops(); }, [loadStops]);

  // A trip post links here with its stops and day already chosen.
  const [params] = useSearchParams();
  const preset = { from: params.get('from') ?? '', to: params.get('to') ?? '', day: params.get('day') ?? '' };
  const [from, setFrom] = useState(preset.from);
  const [to, setTo] = useState(preset.to);
  const [day, setDay] = useState(/^\d{4}-\d{2}-\d{2}$/.test(preset.day) ? preset.day : today());
  const [query, setQuery] = useState<{ from: string; to: string; day: string } | null>(null);
  const [trips, setTrips] = useState<PublicTrip[] | null>(null);
  const [searching, setSearching] = useState(false);
  const [searchError, setSearchError] = useState<string | null>(null);
  const [selected, setSelected] = useState<PublicTrip | null>(null);
  const [guestTrip, setGuestTrip] = useState<PublicTrip | null>(null);

  const search = React.useCallback(async (q: { from: string; to: string; day: string }) => {
    setSearching(true); setSearchError(null);
    try {
      setTrips(await mobilityService.searchTrips({ fromStopId: q.from, toStopId: q.to, on: q.day }));
    } catch (err: unknown) {
      setSearchError(getErrorMessage(err, 'Không tìm được chuyến.'));
    } finally { setSearching(false); }
  }, []);

  const presetSearch = React.useRef(Boolean(preset.from && preset.to));
  useEffect(() => {
    if (!stops || !presetSearch.current) return;
    presetSearch.current = false;
    const known = (id: string) => stops.some((s) => s.id === id);
    if (known(from) && known(to) && from !== to) { const q = { from, to, day }; setQuery(q); void search(q); }
  }, [stops, from, to, day, search]);

  const formError = !from || !to ? 'Chọn điểm đón và điểm đến.' : from === to ? 'Điểm đón và điểm đến phải khác nhau.' : null;
  const login = () => navigate(`/login?redirect=${encodeURIComponent(query && preset.from ? `/rides?${new URLSearchParams(query).toString()}` : '/rides')}`);
  const stopName = (id: string) => stops?.find((s) => s.id === id)?.name ?? '';

  return (
    <div className="mx-auto max-w-5xl space-y-8 px-4 py-8 sm:py-12">
      <header className="space-y-2">
        <p className="text-xs font-medium uppercase tracking-wider text-primary">Đi chung theo tuyến</p>
        <h1 className="text-2xl font-semibold tracking-tight sm:text-3xl">Đặt ghế trên chuyến cố định</h1>
        <p className="max-w-2xl text-sm text-muted-foreground">
          Chọn điểm đón, điểm đến và ngày đi. Chỉ hiện điểm dừng đã được duyệt và số ghế còn trống thật trên chặng của bạn.
        </p>
      </header>

      <form className="grid gap-3 rounded-2xl border bg-card p-4 shadow-sm sm:grid-cols-[1fr_1fr_auto_auto] sm:items-end sm:p-5" noValidate
        onSubmit={(e) => { e.preventDefault(); if (formError) return; const q = { from, to, day }; setQuery(q); void search(q); }}>
        {stopsError && <div className="sm:col-span-4"><FormAlert tone="error">{stopsError} <button type="button" className="underline" onClick={loadStops}>Thử lại</button></FormAlert></div>}
        <FormField id="ride-from" label="Điểm đón">
          {({ error: _e, ...c }) => (
            <select {...c} className={`${nativeSelect} h-10 w-full`} value={from} onChange={(e) => setFrom(e.target.value)} disabled={!stops}>
              <option value="">{stops ? 'Chọn điểm đón' : 'Đang tải…'}</option>
              {stops?.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
            </select>
          )}
        </FormField>
        <FormField id="ride-to" label="Điểm đến">
          {({ error: _e, ...c }) => (
            <select {...c} className={`${nativeSelect} h-10 w-full`} value={to} onChange={(e) => setTo(e.target.value)} disabled={!stops}>
              <option value="">{stops ? 'Chọn điểm đến' : 'Đang tải…'}</option>
              {stops?.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
            </select>
          )}
        </FormField>
        <FormField id="ride-day" label="Ngày đi">
          {({ error: _e, ...c }) => <Input {...c} type="date" className="h-10" min={today()} value={day} onChange={(e) => setDay(e.target.value)} />}
        </FormField>
        <Button type="submit" className="h-10" disabled={Boolean(formError)} isLoading={searching}>Tìm chuyến</Button>
      </form>

      {query && (
        <section aria-labelledby="ride-results" aria-live="polite" className="space-y-3">
          <h2 id="ride-results" className="text-sm font-semibold">
            {stopName(query.from)} <ArrowRight className="inline h-3.5 w-3.5" aria-hidden /> {stopName(query.to)} · {query.day.split('-').reverse().join('/')}
          </h2>
          <LoadState items={trips} loading={searching} error={searchError} onRetry={() => void search(query)}
            empty={{ icon: Bus, title: 'Không có chuyến phù hợp', description: 'Thử ngày khác hoặc cặp điểm khác.' }}>
            {(list) => (
              <ul className="grid gap-3 md:grid-cols-2">
                {list.map((t) => (
                  <li key={t.rideTripId} className="group rounded-2xl border bg-card p-4 shadow-xs transition-shadow duration-200 hover:shadow-md">
                    <div className="flex items-start justify-between gap-3">
                      <div>
                        <p className="font-medium">{t.routeName}</p>
                        <p className="text-xs text-muted-foreground">{t.vehicleType}</p>
                      </div>
                      <p className="text-right text-lg font-semibold tabular-nums">{formatVnd(t.farePerSeat)}<span className="block text-xs font-normal text-muted-foreground">mỗi ghế</span></p>
                    </div>
                    <div className="mt-4 flex items-center gap-3 text-sm">
                      <span className="tabular-nums">{formatTime(t.pickupTime)}</span>
                      <span className="h-px flex-1 bg-border" aria-hidden />
                      <span className="tabular-nums">{formatTime(t.dropoffTime)}</span>
                    </div>
                    <div className="mt-4 flex items-center justify-between">
                      <span className={t.availableSeats > 0 ? 'text-sm text-emerald-700 dark:text-emerald-400' : 'text-sm text-muted-foreground'}>
                        {t.availableSeats > 0 ? `Còn ${t.availableSeats} ghế` : 'Hết ghế'}
                      </span>
                      <Button size="sm" disabled={t.availableSeats < 1 || t.farePerSeat == null}
                        onClick={() => (isCustomer ? setSelected(t) : user ? login() : setGuestTrip(t))}>
                        {t.farePerSeat == null ? 'Chưa có giá' : isCustomer ? 'Đặt ghế' : user ? 'Đăng nhập để đặt' : 'Đặt xe'}
                      </Button>
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </LoadState>
        </section>
      )}

      <BookDialog trip={selected} onClose={() => setSelected(null)} onBooked={() => {
        setSelected(null);
        toast('success', 'Đặt ghế thành công.');
        navigate('/my-rides');
      }} />
      <GuestBookDialog trip={guestTrip} pickupName={stopName(guestTrip?.pickupStopId ?? '')} dropoffName={stopName(guestTrip?.dropoffStopId ?? '')}
        onLogin={login} onClose={(booked) => { setGuestTrip(null); if (booked && query) void search(query); }} />
    </div>
  );
};

const BookDialog: React.FC<{ trip: PublicTrip | null; onClose: () => void; onBooked: () => void }> = ({ trip, onClose, onBooked }) => {
  const [seats, setSeats] = useState(1);
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  useEffect(() => { setSeats(1); setError(null); }, [trip]);
  const max = Math.min(trip?.availableSeats ?? 1, 20);
  const total = useMemo(() => (trip?.farePerSeat ? String(Number(trip.farePerSeat) * seats) : null), [trip, seats]);

  const book = async () => {
    if (!trip) return;
    setSaving(true); setError(null);
    try {
      await mobilityService.createBooking({ rideTripId: trip.rideTripId, pickupStopId: trip.pickupStopId, dropoffStopId: trip.dropoffStopId, seats });
      onBooked();
    } catch (err: unknown) {
      setError(getErrorMessage(err, 'Không đặt được ghế.'));
    } finally { setSaving(false); }
  };

  return (
    <Dialog open={trip !== null} onOpenChange={(o) => { if (!o) onClose(); }}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Đặt ghế · {trip?.routeName}</DialogTitle>
          <DialogDescription>{trip ? `Đón ${formatTime(trip.pickupTime)} · xuống ${formatTime(trip.dropoffTime)}` : ''}</DialogDescription>
        </DialogHeader>
        {error && <FormAlert tone="error">{error}</FormAlert>}
        <FormField id="book-seats" label="Số ghế" hint={`Còn ${trip?.availableSeats ?? 0} ghế trên chặng này. Số ghế do hệ thống xếp.`}>
          {({ error: _e, ...c }) => (
            <select {...c} className={`${nativeSelect} w-full`} value={seats} onChange={(e) => setSeats(Number(e.target.value))}>
              {Array.from({ length: Math.max(1, max) }, (_, i) => i + 1).map((n) => <option key={n} value={n}>{n}</option>)}
            </select>
          )}
        </FormField>
        <div className="flex items-center justify-between rounded-lg bg-muted/50 px-3 py-2 text-sm">
          <span>Tạm tính</span><span className="font-semibold tabular-nums">{formatVnd(total)}</span>
        </div>
        <p className="text-xs text-muted-foreground">Chưa thu tiền trực tuyến. Giá chốt theo bảng giá tại thời điểm đặt.</p>
        <DialogFooter>
          <Button variant="outline" onClick={onClose}>Huỷ</Button>
          <Button isLoading={saving} onClick={() => void book()}>Xác nhận đặt</Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
};

export const MyRidesPage: React.FC = () => {
  const { toast } = useToast();
  const list = useList(async () => (await mobilityService.myBookings()).items, 'Không tải được vé của bạn.');
  const { reload } = list;
  useEffect(() => { void reload(); }, [reload]);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [tracking, setTracking] = useState<string | null>(null);

  const cancel = async (id: string) => {
    if (!window.confirm('Huỷ vé này? Ghế sẽ được trả lại cho chuyến.')) return;
    setBusyId(id);
    try {
      await mobilityService.cancelBooking(id);
      toast('success', 'Đã huỷ vé.');
      await reload();
    } catch (err: unknown) {
      toast('error', getErrorMessage(err, 'Không huỷ được vé.'));
    } finally { setBusyId(null); }
  };

  return (
    <div className="mx-auto max-w-3xl space-y-6 px-4 py-8">
      <div className="flex items-center justify-between gap-3">
        <h1 className="text-2xl font-semibold tracking-tight">Vé đi chung của tôi</h1>
        <div className="flex gap-2">
          <Button asChild variant="ghost" size="sm"><Link to="/my-bookings">Đơn thuê xe</Link></Button>
          <Button asChild variant="outline" size="sm"><Link to="/rides">Tìm chuyến</Link></Button>
        </div>
      </div>
      <div className="rounded-2xl border bg-card shadow-xs">
        <LoadState {...list} onRetry={() => void reload()}
          empty={{ icon: Ticket, title: 'Bạn chưa có vé đi chung', description: <Link className="underline" to="/rides">Tìm chuyến theo tuyến</Link> }}>
          {(bookings) => (
            <ul className="divide-y">
              {bookings.map((b) => (
                <li key={b.id} className="space-y-2 px-5 py-4">
                  <div className="flex flex-wrap items-center gap-2">
                    <MapPin className="h-4 w-4 text-muted-foreground" aria-hidden />
                    <span className="font-medium">{b.pickupName} → {b.dropoffName}</span>
                    <RideBookingStatusBadge status={b.status} />
                    <span className="ml-auto font-semibold tabular-nums">{formatVnd(b.totalAmount)}</span>
                  </div>
                  <p className="text-sm text-muted-foreground">
                    Đón {formatTime(b.pickupTime)} · {b.seats} ghế{b.seatNumbers.length ? ` (số ${b.seatNumbers.join(', ')})` : ''}
                  </p>
                  <div className="flex flex-wrap gap-2">
                    {b.tripStatus === 'IN_PROGRESS' && (b.status === 'BOOKED' || b.status === 'BOARDED') && (
                      <Button size="sm" variant={tracking === b.id ? 'secondary' : 'outline'} className="h-8"
                        aria-expanded={tracking === b.id} onClick={() => setTracking((t) => (t === b.id ? null : b.id))}>
                        {tracking === b.id ? 'Ẩn theo dõi' : 'Theo dõi xe'}
                      </Button>
                    )}
                    {b.status === 'BOOKED' && (
                      <Button size="sm" variant="ghost" className="h-8 px-2" isLoading={busyId === b.id} onClick={() => void cancel(b.id)}>Huỷ vé</Button>
                    )}
                  </div>
                  {tracking === b.id && (
                    <div className="rounded-xl border bg-muted/20 p-4"><LiveTripPanel load={() => mobilityService.bookingLive(b.id)} /></div>
                  )}
                </li>
              ))}
            </ul>
          )}
        </LoadState>
      </div>
      <p className="text-xs text-muted-foreground">Nếu nhà xe chưa cho khách tự huỷ hoặc đã quá hạn, hệ thống sẽ báo lại; khi đó hãy liên hệ nhà xe.</p>
    </div>
  );
};
