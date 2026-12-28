import React, { useMemo, useRef, useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { AlertCircle, CalendarClock, CheckCircle2, Info, Loader2, LogIn, MapPin, Phone, Sparkles, UserRound, Users } from 'lucide-react';
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from '@/components/ui/card';
import { Input } from '@/components/ui/input';
import { Textarea } from '@/components/ui/textarea';
import { Button } from '@/components/ui/button';
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from '@/components/ui/dialog';
import { BookingChat, chatId, type ChatMessage } from '@/components/domain/booking-chat';
import { useAuth } from '@/context/AuthContext';
import { bookingService } from '@/services/bookings';
import { aiService, describeAIError, formatVnDateTime, isoToVn, vnToIso, type AIDraftContext, type AIExtractedBooking } from '@/services/ai';
import { getErrorMessage } from '@/lib/api-client';
import { supportContact } from '@/lib/support-contact';
import { cn } from '@/lib/utils';
import type { Booking } from '@/types';

/**
 * AI Smart Booking for customers (TASK 20).
 *
 * The assistant only fills this form; it never creates a booking. The customer
 * reviews and edits every field, confirms explicitly, and the normal
 * POST /api/v1/bookings validates everything again. The form works without AI.
 */

type Form = {
  pickup: string;
  destination: string;
  depDate: string;
  depTime: string;
  retDate: string;
  retTime: string;
  passengers: string;
  seats: string;
  notes: string;
};
type FieldKey = keyof Form;

const EMPTY: Form = { pickup: '', destination: '', depDate: '', depTime: '', retDate: '', retTime: '', passengers: '', seats: '', notes: '' };
const MAX_COUNT = 1000; // same bound as the AI draft schema
const seatsParam = (v: string | null) => (v && /^\d{1,4}$/.test(v) && Number(v) >= 1 && Number(v) <= MAX_COUNT ? String(Number(v)) : '');

const LABELS: Record<FieldKey, string> = {
  pickup: 'Điểm đón', destination: 'Điểm đến', depDate: 'Ngày đi', depTime: 'Giờ đi', retDate: 'Ngày về', retTime: 'Giờ về',
  passengers: 'Số khách', seats: 'Số chỗ xe', notes: 'Ghi chú',
};

const SUGGESTIONS = [
  'Tôi muốn thuê xe 29 chỗ đi từ Thái Nguyên đến Hà Nội vào ngày mai, khoảng 25 người',
  'Đoàn 40 người đi Hạ Long thứ Bảy này, 6h sáng xuất phát, tối về',
  'Cần xe đưa đón sân bay Nội Bài cho 12 người',
];

const todayVn = () => isoToVn(new Date().toISOString()).date;

const toContext = (f: Form): AIDraftContext => ({
  origin: f.pickup, destination: f.destination,
  departure_date: f.depDate || null, departure_clock: f.depTime || null,
  return_date: f.retDate || null, return_clock: f.retTime || null,
  passenger_count: Number(f.passengers) || null, vehicle_capacity: Number(f.seats) || null,
  notes: f.notes,
});

/** Only values the assistant actually read overwrite the form. */
const fromDraft = (e: AIExtractedBooking, current: Form): { next: Form; changed: FieldKey[] } => {
  const ret = isoToVn(e.return_time);
  const patch: Partial<Form> = {};
  const set = (key: FieldKey, value: string | number | null | undefined) => {
    if (value === null || value === undefined || value === '') return;
    const text = String(value);
    if (text !== current[key]) patch[key] = text;
  };
  set('pickup', e.origin ?? e.pickup_address);
  set('destination', e.destination);
  set('depDate', e.departure_date);
  set('depTime', e.departure_clock);
  set('retDate', ret.date);
  // A return clock without a date is kept as is; the date is asked, never assumed.
  set('retTime', ret.time || e.return_clock);
  set('passengers', e.passenger_count);
  set('seats', e.requested_seat_capacity);
  let notes = e.notes ?? '';
  // The booking has no vehicle-class column: keep the wish visible in the notes.
  if (e.vehicle_class && !(notes || current.notes).toLowerCase().includes(e.vehicle_class.toLowerCase())) {
    notes = [`Loại xe mong muốn: ${e.vehicle_class}`, notes].filter(Boolean).join('. ');
  }
  if (notes && notes !== current.notes) patch.notes = notes;
  return { next: { ...current, ...patch }, changed: Object.keys(patch) as FieldKey[] };
};

/** "Điểm đón: Thái Nguyên" for the assistant's reply, so the customer sees what was understood. */
const describeField = (key: FieldKey, f: Form): string => {
  const value = f[key].trim();
  if (key === 'depDate' || key === 'retDate') {
    const [y, m, d] = value.split('-');
    return `${LABELS[key]}: ${d && m && y ? `${d}/${m}/${y}` : value}`;
  }
  const shown = value.length > 80 ? `${value.slice(0, 80)}…` : value;
  return `${LABELS[key]}: ${shown}`;
};

const isInt = (v: string) => /^\d+$/.test(v.trim());

const validate = (f: Form): Partial<Record<FieldKey, string>> => {
  const e: Partial<Record<FieldKey, string>> = {};
  if (f.pickup.trim().length < 2) e.pickup = 'Nhập điểm đón (ít nhất 2 ký tự).';
  if (f.destination.trim().length < 2) e.destination = 'Nhập điểm đến (ít nhất 2 ký tự).';
  if (f.pickup.trim() && f.pickup.trim().toLowerCase() === f.destination.trim().toLowerCase()) e.destination = 'Điểm đến trùng điểm đón.';
  if (!f.depDate) e.depDate = 'Chọn ngày đi.';
  if (!f.depTime) e.depTime = 'Chọn giờ đi.';
  // Compare instants (the form holds Vietnam wall time), not strings.
  if (f.depDate && f.depTime && new Date(vnToIso(f.depDate, f.depTime)).getTime() <= Date.now()) {
    e.depTime = 'Thời gian khởi hành phải ở tương lai.';
  }
  if (Boolean(f.retDate) !== Boolean(f.retTime)) e.retTime = 'Nhập đủ cả ngày và giờ về, hoặc để trống cả hai.';
  if (f.retDate && f.retTime && f.depDate && f.depTime
    && new Date(vnToIso(f.retDate, f.retTime)).getTime() < new Date(vnToIso(f.depDate, f.depTime)).getTime()) {
    e.retTime = 'Giờ về không được sớm hơn giờ đi.';
  }
  if (!isInt(f.passengers) || Number(f.passengers) < 1 || Number(f.passengers) > MAX_COUNT) e.passengers = `Số khách là số nguyên từ 1 đến ${MAX_COUNT}.`;
  if (!isInt(f.seats) || Number(f.seats) < 1 || Number(f.seats) > MAX_COUNT) e.seats = `Số chỗ là số nguyên từ 1 đến ${MAX_COUNT}.`;
  else if (isInt(f.passengers) && Number(f.seats) < Number(f.passengers)) e.seats = 'Số chỗ xe không được ít hơn số khách.';
  if (f.notes.length > 5000) e.notes = 'Ghi chú tối đa 5000 ký tự.';
  return e;
};

export const BookingRequestPage: React.FC = () => {
  const { user, isAuthenticated } = useAuth();
  const navigate = useNavigate();
  const isCustomer = isAuthenticated && user?.role?.toUpperCase() === 'CUSTOMER';

  const [params] = useSearchParams();
  // ?seats=N from the home page or the fleet showcase: a suggestion the customer can change.
  const [form, setForm] = useState<Form>(() => ({ ...EMPTY, seats: seatsParam(params.get('seats')) }));
  const [aiFilled, setAiFilled] = useState<Set<FieldKey>>(new Set());
  const [touched, setTouched] = useState(false);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [chatBusy, setChatBusy] = useState(false);
  const [lastText, setLastText] = useState<string | null>(null);
  const [reviewOpen, setReviewOpen] = useState(false);
  const [acknowledged, setAcknowledged] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState<string | null>(null);
  const [created, setCreated] = useState<Booking | null>(null);
  const submittingRef = useRef(false);
  // State updates are asynchronous: a ref stops a second send in the same tick.
  const chatBusyRef = useRef(false);
  const formRef = useRef(form);
  formRef.current = form;

  const errors = useMemo(() => validate(form), [form]);
  const hasErrors = Object.keys(errors).length > 0;

  const update = (key: FieldKey, value: string) => {
    setForm((f) => ({ ...f, [key]: value }));
    setAiFilled((s) => { if (!s.has(key)) return s; const n = new Set(s); n.delete(key); return n; });
    setSubmitError(null);
  };

  // ---- conversation -------------------------------------------------------
  const sendToAssistant = async (text: string) => {
    if (chatBusyRef.current) return;
    chatBusyRef.current = true;
    setLastText(text);
    setMessages((m) => [...m, { id: chatId(), role: 'user', text }]);
    setChatBusy(true);
    try {
      // The current form is the conversation context: manual edits are respected.
      const hasDraft = Object.values(formRef.current).some((v) => v.trim());
      const res = await aiService.customerDraft(text, hasDraft ? toContext(formRef.current) : null);
      // Merge into the latest form, so edits made while waiting are not lost.
      const { next, changed } = fromDraft(res.extracted, formRef.current);
      setForm(next);
      if (changed.length) setAiFilled((s) => new Set([...s, ...changed]));
      let reply: string;
      if (!res.is_booking_request && !changed.length) {
        reply = res.clarification || 'Tôi chỉ hỗ trợ đặt xe. Quý khách vui lòng mô tả chuyến đi cần đặt.';
      } else {
        const parts: string[] = [];
        parts.push(changed.length
          ? `Tôi hiểu và đã điền vào biểu mẫu:\n${changed.map((k) => `• ${describeField(k, next)}`).join('\n')}`
          : 'Không có thông tin mới để điền.');
        parts.push(res.missing_fields.length
          ? `Còn thiếu: ${res.missing_fields.join(', ')}.`
          : 'Thông tin bắt buộc đã đủ. Quý khách kiểm tra biểu mẫu rồi bấm "Xem lại và gửi yêu cầu".');
        reply = parts.join('\n');
      }
      setMessages((m) => [...m, { id: chatId(), role: 'assistant', text: reply, questions: res.clarification_questions.slice(0, 4), warnings: res.warnings }]);
      setLastText(null);
    } catch (err: unknown) {
      const info = describeAIError(err);
      setMessages((m) => [...m, {
        id: chatId(), role: 'assistant', tone: 'error',
        text: `${info.title}. ${info.message}\nQuý khách vẫn có thể tự điền biểu mẫu bên cạnh và gửi yêu cầu.`,
      }]);
      if (!info.retryable) setLastText(null);
    } finally {
      chatBusyRef.current = false;
      setChatBusy(false);
    }
  };

  const retry = lastText ? () => {
    const text = lastText;
    // Drop the failed exchange (user message + error), then send the same text again.
    setMessages((m) => m.slice(0, -2));
    void sendToAssistant(text);
  } : undefined;

  const resetConversation = () => {
    setMessages([]);
    setLastText(null);
    setAiFilled(new Set());
  };

  // ---- review and submit --------------------------------------------------
  const openReview = () => {
    setTouched(true);
    setSubmitError(null);
    if (!isCustomer) {
      setSubmitError('Vui lòng đăng nhập bằng tài khoản khách hàng để gửi yêu cầu. Nhân viên tạo đơn trong trang quản trị.');
      return;
    }
    if (hasErrors) return;
    setAcknowledged(false);
    setReviewOpen(true);
  };

  const submit = async () => {
    if (submittingRef.current || created || !acknowledged) return;
    submittingRef.current = true;
    setSubmitting(true);
    setSubmitError(null);
    try {
      const booking = await bookingService.createBooking({
        pickupAddress: form.pickup,
        destination: form.destination,
        departureTime: vnToIso(form.depDate, form.depTime),
        returnTime: form.retDate && form.retTime ? vnToIso(form.retDate, form.retTime) : null,
        passengerCount: Number(form.passengers),
        requestedSeatCapacity: Number(form.seats),
        notes: form.notes || null,
      });
      setCreated(booking);
      setReviewOpen(false);
    } catch (err: unknown) {
      setSubmitError(getErrorMessage(err, 'Không gửi được yêu cầu. Vui lòng thử lại.'));
    } finally {
      submittingRef.current = false;
      setSubmitting(false);
    }
  };

  const startOver = () => {
    setCreated(null);
    setForm(EMPTY);
    setAiFilled(new Set());
    setMessages([]);
    setTouched(false);
  };

  if (created) {
    return (
      <div className="max-w-xl mx-auto py-16 px-4">
        <Card className="p-8 border-emerald-200 bg-emerald-50/30 dark:bg-emerald-950/20">
          <div className="text-center">
            <div className="w-14 h-14 rounded-full bg-success-subtle text-success-text flex items-center justify-center mx-auto mb-4">
              <CheckCircle2 className="w-7 h-7" aria-hidden />
            </div>
            <CardTitle className="text-2xl font-bold text-foreground">Đã gửi yêu cầu đặt xe</CardTitle>
            <CardDescription className="mt-2">
              Trạng thái: <strong className="text-foreground">{created.status === 'PENDING' ? 'Chờ xử lý (PENDING)' : created.status}</strong>
            </CardDescription>
          </div>
          <dl className="my-6 grid grid-cols-[auto_1fr] gap-x-4 gap-y-2 rounded-lg border bg-background p-4 text-sm">
            <dt className="text-muted-foreground">Mã tham chiếu</dt>
            <dd className="font-mono text-xs break-all">{created.id}</dd>
            <dt className="text-muted-foreground">Lộ trình</dt>
            <dd>{created.pickupAddress} → {created.destination}</dd>
            <dt className="text-muted-foreground">Khởi hành</dt>
            <dd>{formatVnDateTime(created.departureTime)}</dd>
            {created.returnTime && (<><dt className="text-muted-foreground">Giờ về</dt><dd>{formatVnDateTime(created.returnTime)}</dd></>)}
            <dt className="text-muted-foreground">Số khách / số chỗ</dt>
            <dd>{created.passengerCount} khách · xe {created.requestedSeatCapacity} chỗ</dd>
          </dl>
          <p className="text-xs text-muted-foreground mb-6">
            Mã tham chiếu là mã nội bộ của hệ thống; mã đặt chỗ dạng ngắn chưa được ban hành (D-05). Nhân viên sẽ liên hệ báo giá và xác nhận.
          </p>
          <div className="flex flex-col sm:flex-row gap-3">
            <Button variant="outline" className="flex-1" onClick={startOver}>Đặt chuyến khác</Button>
            <Button className="flex-1" onClick={() => navigate(`/my-bookings/${created.id}`)}>Xem chi tiết đơn</Button>
          </div>
        </Card>
      </div>
    );
  }

  const fieldError = (key: FieldKey) => (touched ? errors[key] : undefined);
  const chatDisabledReason = !isCustomer ? (
    <span className="flex flex-wrap items-center gap-2">
      Trợ lý AI dành cho tài khoản khách hàng đã đăng nhập.
      {!isAuthenticated && (
        <Button size="sm" variant="outline" className="h-7 text-xs gap-1" onClick={() => navigate('/login?redirect=/book')}>
          <LogIn className="h-3 w-3" aria-hidden /> Đăng nhập
        </Button>
      )}
    </span>
  ) : undefined;

  return (
    <div className="max-w-6xl mx-auto py-10 px-4 space-y-6">
      <div className="space-y-1.5">
        <p className="inline-flex items-center gap-1.5 text-xs font-medium text-primary"><Sparkles className="h-3.5 w-3.5" aria-hidden /> Đặt xe thông minh</p>
        <h1 className="text-2xl sm:text-3xl font-bold text-foreground">Yêu cầu thuê xe</h1>
        <p className="text-sm text-muted-foreground max-w-2xl">
          Mô tả chuyến đi cho trợ lý AI hoặc tự điền biểu mẫu. Không có gì được gửi đi cho tới khi quý khách xem lại và xác nhận.
        </p>
      </div>

      {!isAuthenticated && (
        <div className="p-4 rounded-xl border border-amber-200 bg-amber-50 dark:bg-amber-950/30 dark:border-amber-800 text-amber-900 dark:text-amber-200 text-xs flex flex-col sm:flex-row items-start sm:items-center justify-between gap-3">
          <div className="flex items-start gap-2.5">
            <AlertCircle className="w-5 h-5 text-amber-600 mt-0.5 shrink-0" aria-hidden />
            <div>
              <p className="font-semibold text-sm">Quý khách chưa đăng nhập</p>
              <p className="text-amber-700 dark:text-amber-300 mt-0.5">
                Thuê nguyên xe trực tuyến cần tài khoản khách hàng. Đặt ghế đi chung theo tuyến thì không cần:{' '}
                <Link to="/rides" className="font-medium underline">tìm chuyến</Link>.
                {supportContact.phone ? ' Quý khách có thể đăng nhập hoặc gọi điều hành.' : ' Quý khách vui lòng đăng nhập hoặc đăng ký.'}
              </p>
            </div>
          </div>
          <div className="flex items-center gap-2 shrink-0 w-full sm:w-auto">
            <Button size="sm" onClick={() => navigate('/login?redirect=/book')} className="text-xs h-8 gap-1.5 w-full sm:w-auto">
              <LogIn className="w-3.5 h-3.5" aria-hidden /> Đăng nhập
            </Button>
            {supportContact.phoneHref ? (
              <a href={supportContact.phoneHref} className="inline-flex items-center justify-center gap-1.5 px-3 h-8 rounded-md bg-amber-700 text-white font-medium hover:bg-amber-800 transition-colors text-xs shrink-0">
                <Phone className="w-3.5 h-3.5" aria-hidden /> Gọi {supportContact.phone}
              </a>
            ) : (
              <Button size="sm" variant="outline" onClick={() => navigate('/register')} className="text-xs h-8 w-full sm:w-auto">
                Đăng ký
              </Button>
            )}
          </div>
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-[minmax(0,5fr)_minmax(0,7fr)] lg:items-start">
        <BookingChat
          className="lg:sticky lg:top-20"
          title="Trợ lý đặt xe AI"
          messages={messages}
          busy={chatBusy}
          onSend={(t) => void sendToAssistant(t)}
          onRetry={retry}
          onReset={resetConversation}
          suggestions={SUGGESTIONS}
          disabledReason={chatDisabledReason}
        />

        <form className="space-y-5" noValidate onSubmit={(e) => { e.preventDefault(); openReview(); }}>
          {isCustomer && user && (
            <Card>
              <CardContent className="flex items-start gap-3 p-4 text-sm">
                <UserRound className="mt-0.5 h-4 w-4 text-primary shrink-0" aria-hidden />
                <div>
                  <p className="font-medium text-foreground">{user.fullName}</p>
                  <p className="text-xs text-muted-foreground">{[user.email, user.phone].filter(Boolean).join(' · ')}</p>
                  <p className="mt-1 text-xs text-muted-foreground">Đơn được gắn với hồ sơ khách hàng của tài khoản này.</p>
                </div>
              </CardContent>
            </Card>
          )}

          <Card>
            <CardHeader className="pb-3">
              <CardTitle className="text-base flex items-center gap-2"><MapPin className="w-4 h-4 text-primary" aria-hidden /> Lộ trình</CardTitle>
            </CardHeader>
            <CardContent className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <Field id="sb-pickup" label="Điểm đón *" error={fieldError('pickup')} ai={aiFilled.has('pickup')}>
                <Input id="sb-pickup" value={form.pickup} maxLength={2000} placeholder="Ví dụ: Bến xe Thái Nguyên" onChange={(e) => update('pickup', e.target.value)} aria-invalid={Boolean(fieldError('pickup'))} />
              </Field>
              <Field id="sb-destination" label="Điểm đến *" error={fieldError('destination')} ai={aiFilled.has('destination')}>
                <Input id="sb-destination" value={form.destination} maxLength={2000} placeholder="Ví dụ: Hồ Gươm, Hà Nội" onChange={(e) => update('destination', e.target.value)} aria-invalid={Boolean(fieldError('destination'))} />
              </Field>
              <p className="sm:col-span-2 text-xs text-muted-foreground">
                Hệ thống chưa có dữ liệu tuyến, quãng đường hay thời gian di chuyển nên không ước tính giờ đến; điều hành sẽ xác nhận lộ trình.
              </p>
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="pb-3">
              <CardTitle className="text-base flex items-center gap-2"><CalendarClock className="w-4 h-4 text-primary" aria-hidden /> Thời gian <span className="text-xs font-normal text-muted-foreground">(giờ Việt Nam)</span></CardTitle>
            </CardHeader>
            <CardContent className="grid grid-cols-2 gap-4">
              <Field id="sb-dep-date" label="Ngày đi *" error={fieldError('depDate')} ai={aiFilled.has('depDate')}>
                <Input id="sb-dep-date" type="date" min={todayVn()} value={form.depDate} onChange={(e) => update('depDate', e.target.value)} aria-invalid={Boolean(fieldError('depDate'))} />
              </Field>
              <Field id="sb-dep-time" label="Giờ đi *" error={fieldError('depTime')} ai={aiFilled.has('depTime')}>
                <Input id="sb-dep-time" type="time" value={form.depTime} onChange={(e) => update('depTime', e.target.value)} aria-invalid={Boolean(fieldError('depTime'))} />
              </Field>
              <Field id="sb-ret-date" label="Ngày về" error={undefined} ai={aiFilled.has('retDate')}>
                <Input id="sb-ret-date" type="date" min={form.depDate || todayVn()} value={form.retDate} onChange={(e) => update('retDate', e.target.value)} />
              </Field>
              <Field id="sb-ret-time" label="Giờ về" error={fieldError('retTime')} ai={aiFilled.has('retTime')}>
                <Input id="sb-ret-time" type="time" value={form.retTime} onChange={(e) => update('retTime', e.target.value)} aria-invalid={Boolean(fieldError('retTime'))} />
              </Field>
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="pb-3">
              <CardTitle className="text-base flex items-center gap-2"><Users className="w-4 h-4 text-primary" aria-hidden /> Đoàn khách và xe</CardTitle>
            </CardHeader>
            <CardContent className="grid grid-cols-2 gap-4">
              <Field id="sb-passengers" label="Số khách *" error={fieldError('passengers')} ai={aiFilled.has('passengers')}>
                <Input id="sb-passengers" inputMode="numeric" type="number" min={1} max={MAX_COUNT} value={form.passengers} onChange={(e) => update('passengers', e.target.value)} aria-invalid={Boolean(fieldError('passengers'))} />
              </Field>
              <Field id="sb-seats" label="Số chỗ xe yêu cầu *" error={fieldError('seats')} ai={aiFilled.has('seats')}>
                <Input id="sb-seats" inputMode="numeric" type="number" min={1} max={MAX_COUNT} value={form.seats} onChange={(e) => update('seats', e.target.value)} aria-invalid={Boolean(fieldError('seats'))} />
              </Field>
              <div className="col-span-2">
                <Field id="sb-notes" label="Ghi chú, yêu cầu thêm" error={fieldError('notes')} ai={aiFilled.has('notes')}>
                  <Textarea id="sb-notes" rows={3} maxLength={5000} value={form.notes} placeholder="Ví dụ: đón thêm ở cầu Thăng Long, hành lý cồng kềnh, loại xe mong muốn…" onChange={(e) => update('notes', e.target.value)} />
                </Field>
              </div>
            </CardContent>
          </Card>

          <div className="flex items-start gap-2.5 rounded-xl border bg-muted/40 p-4 text-xs">
            <Info className="w-4 h-4 text-primary mt-0.5 shrink-0" aria-hidden />
            <div className="space-y-0.5">
              <p className="font-semibold text-foreground">Giá dự kiến: chưa có báo giá tự động</p>
              <p className="text-muted-foreground">Công thức giá chưa được duyệt (D-06), nên hệ thống không tự tính hay ước lượng giá. Nhân viên sẽ gửi báo giá sau khi tiếp nhận yêu cầu.</p>
            </div>
          </div>

          {submitError && !reviewOpen && (
            <div role="alert" className="p-3 rounded-lg border border-rose-200 bg-rose-50 text-rose-800 dark:bg-rose-950/40 dark:border-rose-800 dark:text-rose-300 text-xs flex items-center gap-2">
              <AlertCircle className="w-4 h-4 shrink-0" aria-hidden /> {submitError}
            </div>
          )}
          {touched && hasErrors && (
            <p role="alert" className="text-xs text-rose-600">Vui lòng sửa {Object.keys(errors).length} trường được đánh dấu trước khi gửi.</p>
          )}

          <div className="flex justify-end">
            <Button type="submit" size="lg" className="w-full sm:w-auto font-semibold">Xem lại và gửi yêu cầu</Button>
          </div>
        </form>
      </div>

      <Dialog open={reviewOpen} onOpenChange={(open) => { if (!submitting) setReviewOpen(open); }}>
        <DialogContent className="max-w-lg">
          <DialogHeader>
            <DialogTitle>Xác nhận yêu cầu đặt xe</DialogTitle>
            <DialogDescription>Kiểm tra lại thông tin. Yêu cầu chỉ được gửi khi quý khách bấm xác nhận.</DialogDescription>
          </DialogHeader>
          <dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-2 text-sm">
            <dt className="text-muted-foreground">Khách hàng</dt><dd>{user?.fullName}</dd>
            <dt className="text-muted-foreground">Lộ trình</dt><dd>{form.pickup} → {form.destination}</dd>
            <dt className="text-muted-foreground">Khởi hành</dt><dd>{form.depDate && form.depTime ? formatVnDateTime(vnToIso(form.depDate, form.depTime)) : '—'}</dd>
            <dt className="text-muted-foreground">Giờ về</dt><dd>{form.retDate && form.retTime ? formatVnDateTime(vnToIso(form.retDate, form.retTime)) : 'Không có'}</dd>
            <dt className="text-muted-foreground">Số khách</dt><dd>{form.passengers}</dd>
            <dt className="text-muted-foreground">Xe yêu cầu</dt><dd>{form.seats} chỗ</dd>
            <dt className="text-muted-foreground">Ghi chú</dt><dd className="whitespace-pre-line">{form.notes || '—'}</dd>
            <dt className="text-muted-foreground">Giá</dt><dd>Chưa có báo giá; nhân viên sẽ báo giá sau.</dd>
          </dl>
          <div className="rounded-lg border bg-muted/40 p-3 text-xs text-muted-foreground space-y-1">
            <p>Yêu cầu được ghi nhận ở trạng thái <strong className="text-foreground">Chờ xử lý</strong>; đây chưa phải xác nhận dịch vụ.</p>
            <p>Chính sách đặt cọc và hủy đơn chưa được công bố (D-11); điều kiện cụ thể sẽ do nhân viên thông báo khi báo giá.</p>
          </div>
          <label className="flex items-start gap-2 text-sm">
            <input type="checkbox" className="mt-1" checked={acknowledged} onChange={(e) => setAcknowledged(e.target.checked)} />
            <span>Tôi đã kiểm tra thông tin trên là chính xác.</span>
          </label>
          {submitError && (
            <p role="alert" className="text-xs text-rose-600">{submitError}</p>
          )}
          <DialogFooter className="gap-2">
            <Button variant="outline" onClick={() => setReviewOpen(false)} disabled={submitting}>Sửa lại</Button>
            <Button onClick={() => void submit()} disabled={!acknowledged || submitting} className="gap-1.5">
              {submitting ? <><Loader2 className="h-4 w-4 animate-spin" aria-hidden /> Đang gửi…</> : 'Xác nhận gửi yêu cầu'}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      {isCustomer && (
        <p className="text-center text-xs text-muted-foreground">
          Theo dõi các yêu cầu đã gửi tại <Link to="/my-bookings" className="text-primary underline-offset-4 hover:underline">Đơn thuê xe</Link>.
        </p>
      )}
    </div>
  );
};

const Field: React.FC<{ id: string; label: string; error?: string; ai?: boolean; children: React.ReactNode }> = ({ id, label, error, ai, children }) => (
  <div className="space-y-1">
    <label htmlFor={id} className="flex items-center gap-1.5 text-xs font-medium text-foreground">
      {label}
      {ai && <span className="inline-flex items-center gap-0.5 rounded bg-primary/10 px-1 py-px text-[10px] font-medium text-primary"><Sparkles className="h-2.5 w-2.5" aria-hidden />AI</span>}
    </label>
    <div className={cn(ai && '[&_input]:border-primary/40 [&_textarea]:border-primary/40')}>{children}</div>
    {error && <p className="text-xs text-rose-600">{error}</p>}
  </div>
);
