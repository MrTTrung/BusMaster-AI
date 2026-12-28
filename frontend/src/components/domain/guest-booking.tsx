import React, { useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { CheckCircle2, LogIn, Phone, UserRound } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Textarea } from '@/components/ui/textarea';
import { FormAlert, FormField } from '@/components/ui/form-field';
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from '@/components/ui/dialog';
import { RideBookingStatusBadge, nativeSelect } from '@/components/domain/ride-parts';
import { ApiError, getErrorMessage } from '@/lib/api-client';
import { supportContact } from '@/lib/support-contact';
import { PHONE_PATTERN } from '@/services/account';
import { formatTime, formatVnd, mobilityService, type GuestBooking, type PublicTrip, type RideBooking } from '@/services/mobility';

/** Same as GUEST_BOOKING_MAX_SEATS on the server, which decides. */
const MAX_SEATS = 5;

export const cleanPhone = (value: string) => value.replace(/[\s.\-()]/g, '');
export const showCode = (code: string) => `${code.slice(0, 5)}-${code.slice(5)}`;

/** crypto.randomUUID exists only on https/localhost; a phone on the local network needs the fallback. */
const newKey = (): string => {
  if (typeof crypto.randomUUID === 'function') return crypto.randomUUID();
  const b = crypto.getRandomValues(new Uint8Array(16));
  b[6] = (b[6] & 0x0f) | 0x40; b[8] = (b[8] & 0x3f) | 0x80;
  const h = Array.from(b, (x) => x.toString(16).padStart(2, '0')).join('');
  return `${h.slice(0, 8)}-${h.slice(8, 12)}-${h.slice(12, 16)}-${h.slice(16, 20)}-${h.slice(20)}`;
};

export const ContactOperator: React.FC = () => (
  supportContact.phoneHref ? (
    <a href={supportContact.phoneHref} className="inline-flex items-center gap-1 font-medium text-primary hover:underline">
      <Phone className="h-3.5 w-3.5" aria-hidden="true" /> Gọi nhà xe {supportContact.phone}
    </a>
  ) : <Link to="/operator" className="font-medium text-primary hover:underline">Xem trang nhà xe</Link>
);

/** The ticket of a guest: after booking and on the lookup page. */
export const GuestTicket: React.FC<{ booking: GuestBooking }> = ({ booking: b }) => (
  <div className="space-y-4 rounded-xl border bg-muted/20 p-4 text-sm">
    <div className="flex flex-wrap items-end justify-between gap-2">
      <div>
        <p className="text-xs text-muted-foreground">Mã đặt chỗ</p>
        <p className="select-all font-mono text-xl font-semibold tracking-wider">{showCode(b.bookingCode)}</p>
      </div>
      <RideBookingStatusBadge status={b.status} />
    </div>
    <dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-2 [&_dt]:text-muted-foreground">
      <dt>Tuyến xe</dt><dd className="font-medium">{b.routeName} · {b.operatorName}</dd>
      <dt>Khởi hành</dt><dd className="tabular-nums">{formatTime(b.departureTime)}</dd>
      <dt>Điểm đón</dt><dd>{b.pickupName} · <span className="tabular-nums">{formatTime(b.pickupTime)}</span><span className="block text-xs text-muted-foreground">{b.pickupAddress}</span></dd>
      <dt>Điểm trả</dt><dd>{b.dropoffName} · <span className="tabular-nums">{formatTime(b.dropoffTime)}</span><span className="block text-xs text-muted-foreground">{b.dropoffAddress}</span></dd>
      <dt>Số ghế</dt><dd>{b.seats}{b.seatNumbers.length ? ` (số ${b.seatNumbers.join(', ')})` : ''}</dd>
      <dt>Tổng tiền</dt><dd className="font-semibold tabular-nums">{formatVnd(b.totalAmount)}</dd>
    </dl>
  </div>
);

/** Staff view: who booked without an account. */
export const GuestLine: React.FC<{ guest: RideBooking['guest'] }> = ({ guest }) => guest ? (
  <p className="break-words text-xs">
    <span className="mr-1.5 rounded bg-sky-100 px-1.5 py-0.5 font-medium text-sky-800 dark:bg-sky-950 dark:text-sky-300">Khách không tài khoản</span>
    {guest.fullName} · <a className="underline" href={`tel:${guest.phone}`}>{guest.phone}</a>{guest.email ? ` · ${guest.email}` : ''} · mã <span className="font-mono">{showCode(guest.bookingCode)}</span>
    {guest.note && <span className="block text-muted-foreground">Ghi chú: {guest.note}</span>}
  </p>
) : null;

interface Fields { fullName: string; phone: string; email: string; note: string; seats: number }
const EMPTY: Fields = { fullName: '', phone: '', email: '', note: '', seats: 1 };

const check = (f: Fields): Partial<Record<keyof Fields, string>> => ({
  ...(f.fullName.trim().length < 2 && { fullName: 'Nhập họ và tên.' }),
  ...(!PHONE_PATTERN.test(cleanPhone(f.phone)) && { phone: 'Nhập số điện thoại hợp lệ, ví dụ 0912345678.' }),
  ...(f.email.trim() && !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(f.email.trim()) && { email: 'Email không hợp lệ.' }),
});

/** Visitor without an account: sign in, or book as a guest. */
export const GuestBookDialog: React.FC<{
  trip: PublicTrip | null; pickupName: string; dropoffName: string;
  onClose: (booked: boolean) => void; onLogin: () => void;
}> = ({ trip, pickupName, dropoffName, onClose, onLogin }) => {
  const [step, setStep] = useState<'choose' | 'form'>('choose');
  const [fields, setFields] = useState<Fields>(EMPTY);
  const [errors, setErrors] = useState<Partial<Record<keyof Fields, string>>>({});
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [done, setDone] = useState<GuestBooking | null>(null);
  const key = useRef('');
  const sending = useRef(false);

  useEffect(() => {
    if (!trip) return;
    setStep('choose'); setFields(EMPTY); setErrors({}); setError(null); setDone(null);
    key.current = newKey();
  }, [trip]);

  const set = (patch: Partial<Fields>) => {
    setFields((f) => ({ ...f, ...patch }));
    setErrors((e) => ({ ...e, ...Object.fromEntries(Object.keys(patch).map((k) => [k, undefined])) }));
  };
  const max = Math.min(trip?.availableSeats ?? 1, MAX_SEATS);
  const total = trip?.farePerSeat ? String(Number(trip.farePerSeat) * fields.seats) : null;

  const submit = async () => {
    if (!trip || sending.current) return;
    const problems = check(fields);
    setErrors(problems); setError(null);
    if (Object.keys(problems).length) return;
    sending.current = true; setSaving(true);
    try {
      setDone(await mobilityService.guestBook({
        rideTripId: trip.rideTripId, pickupStopId: trip.pickupStopId, dropoffStopId: trip.dropoffStopId, seats: fields.seats,
        fullName: fields.fullName.trim(), phone: cleanPhone(fields.phone), email: fields.email.trim(), note: fields.note.trim(),
        idempotencyKey: key.current,
      }));
    } catch (err: unknown) {
      if (err instanceof ApiError) setErrors(err.fieldErrors);
      setError(getErrorMessage(err, 'Không đặt được ghế.'));
    } finally { sending.current = false; setSaving(false); }
  };

  return (
    <Dialog open={trip !== null} onOpenChange={(o) => { if (!o && !saving) onClose(done !== null); }}>
      <DialogContent className="max-h-[92dvh] overflow-y-auto">
        <DialogHeader>
          <DialogTitle>{done ? 'Đặt chỗ thành công' : `Đặt xe · ${trip?.routeName ?? ''}`}</DialogTitle>
          <DialogDescription>
            {done ? 'Hãy lưu lại mã đặt chỗ: cần mã này và số điện thoại để tra cứu.'
              : trip ? `${pickupName} → ${dropoffName} · đón ${formatTime(trip.pickupTime)}` : ''}
          </DialogDescription>
        </DialogHeader>

        {done ? (
          <>
            <div role="status" className="flex items-center gap-2 text-sm font-medium text-emerald-700 dark:text-emerald-400">
              <CheckCircle2 className="h-4 w-4" aria-hidden="true" /> Chỗ của bạn đã được giữ.
            </div>
            <GuestTicket booking={done} />
            <p className="text-xs text-muted-foreground">Chưa thu tiền trực tuyến. Cần đổi hoặc huỷ vé, hãy liên hệ nhà xe. <ContactOperator /></p>
            <DialogFooter className="gap-2">
              <Button asChild variant="outline"><Link to={`/lookup?code=${done.bookingCode}`}>Tra cứu vé</Link></Button>
              <Button onClick={() => onClose(true)}>Xong</Button>
            </DialogFooter>
          </>
        ) : step === 'choose' ? (
          <div className="grid gap-3">
            <Button className="h-12 text-base" onClick={() => setStep('form')}><UserRound className="mr-2 h-4 w-4" aria-hidden="true" /> Tiếp tục với tư cách khách</Button>
            <Button className="h-12 text-base" variant="outline" onClick={onLogin}><LogIn className="mr-2 h-4 w-4" aria-hidden="true" /> Đăng nhập để đặt xe</Button>
            <p className="text-xs text-muted-foreground">Không cần tạo tài khoản. Đăng nhập nếu bạn muốn xem lại mọi vé và nhận thông báo chuyến đi.</p>
          </div>
        ) : (
          <form className="space-y-4" noValidate onSubmit={(e) => { e.preventDefault(); void submit(); }}>
            {error && <FormAlert tone="error">{error}</FormAlert>}
            <FormField id="guest-name" label="Họ và tên" required error={errors.fullName}>
              {({ error: _e, ...c }) => <Input {...c} className="h-11 text-base" autoComplete="name" maxLength={255} value={fields.fullName} onChange={(e) => set({ fullName: e.target.value })} />}
            </FormField>
            <FormField id="guest-phone" label="Số điện thoại" required error={errors.phone} hint="Nhà xe gọi số này khi cần; bạn cũng dùng số này để tra cứu vé.">
              {({ error: _e, ...c }) => <Input {...c} type="tel" inputMode="tel" className="h-11 text-base" autoComplete="tel" maxLength={20} value={fields.phone} onChange={(e) => set({ phone: e.target.value })} />}
            </FormField>
            <FormField id="guest-seats" label="Số hành khách" error={errors.seats} hint={`Mỗi người một ghế, còn ${trip?.availableSeats ?? 0} ghế. Đặt nhiều hơn ${MAX_SEATS} ghế cần đăng nhập.`}>
              {({ error: _e, ...c }) => (
                <select {...c} className={`${nativeSelect} h-11 w-full text-base`} value={fields.seats} onChange={(e) => set({ seats: Number(e.target.value) })}>
                  {Array.from({ length: Math.max(1, max) }, (_, i) => i + 1).map((n) => <option key={n} value={n}>{n}</option>)}
                </select>
              )}
            </FormField>
            <FormField id="guest-email" label="Email (không bắt buộc)" error={errors.email} hint="Để nhà xe liên hệ. Hệ thống chưa gửi email xác nhận.">
              {({ error: _e, ...c }) => <Input {...c} type="email" className="h-11 text-base" autoComplete="email" maxLength={255} value={fields.email} onChange={(e) => set({ email: e.target.value })} />}
            </FormField>
            <FormField id="guest-note" label="Ghi chú (không bắt buộc)" error={errors.note}>
              {({ error: _e, ...c }) => <Textarea {...c} rows={2} className="text-base" maxLength={500} value={fields.note} onChange={(e) => set({ note: e.target.value })} />}
            </FormField>
            <div className="flex items-center justify-between rounded-lg bg-muted/50 px-3 py-2 text-sm">
              <span>Tạm tính</span><span className="font-semibold tabular-nums">{formatVnd(total)}</span>
            </div>
            <p className="text-xs text-muted-foreground">Chưa thu tiền trực tuyến. Giá chốt theo bảng giá tại thời điểm đặt.</p>
            <DialogFooter className="gap-2">
              <Button type="button" variant="outline" disabled={saving} onClick={() => setStep('choose')}>Quay lại</Button>
              <Button type="submit" isLoading={saving}>Xác nhận đặt xe</Button>
            </DialogFooter>
          </form>
        )}
      </DialogContent>
    </Dialog>
  );
};
