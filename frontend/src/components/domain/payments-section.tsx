import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { CircleDollarSign, RefreshCw, Plus, Search, Eye, Check, ArrowRight } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Card, CardContent } from '@/components/ui/card';
import { Input } from '@/components/ui/input';
import { CardGridSkeleton } from '@/components/ui/skeleton';
import { EmptyState } from '@/components/ui/empty-state';
import { ErrorState } from '@/components/ui/error-state';
import { Pagination } from '@/components/ui/pagination';
import { useToast } from '@/components/ui/toast';
import { StatCard } from '@/components/domain/stat-card';
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from '@/components/ui/dialog';
import { formatDateTime, formatMoney, businessInputToIso, cn } from '@/lib/utils';
import { ApiError, getErrorMessage } from '@/lib/api-client';
import type { Booking } from '@/types';
import { paymentService, type PaymentRecord } from '@/services/payments';
import { bookingService } from '@/services/bookings';

const PAGE_SIZE = 20;
const BOOKING_RESULTS_LIMIT = 10;
const TEXT_MAX = { method: 50, type: 50, status: 30 } as const; // backend max lengths
// Backend: Numeric(12,2), > 0 -> at most 10 integer digits and 2 decimals.
const AMOUNT_PATTERN = /^\d{1,10}(\.\d{1,2})?$/;
// Statuses the refund service writes automatically when a refund SUCCEEDS.
// They are real backend values (usable as filters) but are not suggested
// when recording a new payment.
const REFUND_DERIVED_STATUSES = ['PARTIALLY_REFUNDED', 'REFUNDED'] as const;

type FormState = { amount: string; method: string; type: string; date: string; status: string };
type FormErrors = Partial<Record<keyof FormState | 'bookingId', string>>;
const emptyForm: FormState = { amount: '', method: '', type: '', date: '', status: '' };

const shortId = (id: string) => id.slice(0, 8);
const isPositiveAmount = (v: string) => AMOUNT_PATTERN.test(v) && /[1-9]/.test(v);
const bookingSummary = (b: Booking) =>
  `${b.customerName ?? 'Chưa có tên khách'} · ${b.pickupAddress} → ${b.destination}`;
// The Booking API returns prices as JSON numbers (BookingResponse uses float);
// values up to Numeric(12,2) are represented exactly by String(number).
const bookingPrices = (b: Booking) =>
  `Giá báo: ${formatMoney(b.quotedPrice)} · Giá chốt: ${formatMoney(b.confirmedPrice)}`;

const addSeen = (prev: string[], values: string[]) =>
  Array.from(new Set([...prev, ...values.map(v => v.trim()).filter(Boolean)])).sort();

export interface PaymentsSectionProps {
  /**
   * Bumped by the refund section after a refund changes on the server
   * (TASK 18.2). Each change reloads the current page, the counts and an open
   * detail from the API; refund totals and the payment status are never
   * recomputed here.
   */
  refreshKey?: number;
}

export const PaymentsSection: React.FC<PaymentsSectionProps> = ({ refreshKey = 0 }) => {
  // Route /admin/finance is ADMIN/STAFF; the backend allows both roles to
  // list, view and create payments (DRIVER/CUSTOMER 403).
  const { toast } = useToast();

  const [items, setItems] = useState<PaymentRecord[]>([]);
  const [total, setTotal] = useState(0);
  const [isLoading, setIsLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [kpi, setKpi] = useState<Record<string, number | null>>({});
  const [bookingMap, setBookingMap] = useState<Record<string, Booking | null>>({});
  const [seen, setSeen] = useState<{ method: string[]; type: string[]; status: string[] }>({ method: [], type: [], status: [] });

  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [debouncedSearch, setDebouncedSearch] = useState('');
  const [debouncedStatus, setDebouncedStatus] = useState('');
  const [page, setPage] = useState(0);
  const requestSeq = useRef(0);

  // Create
  const [formOpen, setFormOpen] = useState(false);
  const [form, setForm] = useState<FormState>(emptyForm);
  const [errors, setErrors] = useState<FormErrors>({});
  const [isSaving, setIsSaving] = useState(false);
  const [selectedBooking, setSelectedBooking] = useState<Booking | null>(null);
  const [pickerOpen, setPickerOpen] = useState(true);
  const [bookingQuery, setBookingQuery] = useState('');
  const [bookingResults, setBookingResults] = useState<Booking[] | null>(null);
  const [bookingResultTotal, setBookingResultTotal] = useState(0);
  const [bookingSearching, setBookingSearching] = useState(false);
  const [bookingSearchError, setBookingSearchError] = useState<string | null>(null);

  // Detail
  const [detail, setDetail] = useState<PaymentRecord | null>(null);
  const [detailBooking, setDetailBooking] = useState<Booking | null>(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [detailErrors, setDetailErrors] = useState<string[]>([]);
  const openDetailId = useRef<string | null>(null);
  useEffect(() => { openDetailId.current = detail?.id ?? null; }, [detail]);

  useEffect(() => {
    const id = window.setTimeout(() => { setDebouncedSearch(search.trim()); setDebouncedStatus(statusFilter.trim()); }, 300);
    return () => window.clearTimeout(id);
  }, [search, statusFilter]);

  useEffect(() => { setPage(0); }, [debouncedSearch, debouncedStatus]);

  const loadBookingsFor = useCallback(async (list: PaymentRecord[]) => {
    const ids = Array.from(new Set(list.map(p => p.bookingId))).filter(id => !(id in bookingMap));
    if (ids.length === 0) return;
    const results = await Promise.allSettled(ids.map(id => bookingService.getBooking(id)));
    setBookingMap(prev => {
      const next = { ...prev };
      results.forEach((r, i) => { next[ids[i]] = r.status === 'fulfilled' ? r.value : null; });
      return next;
    });
  }, [bookingMap]);

  const loadData = useCallback(async () => {
    const seq = ++requestSeq.current;
    setIsLoading(true);
    setLoadError(null);
    setItems([]); // never show rows that belong to a previous filter/page
    try {
      const r = await paymentService.list({
        search: debouncedSearch || undefined,
        status: debouncedStatus || undefined,
        skip: page * PAGE_SIZE,
        limit: PAGE_SIZE,
      });
      if (seq !== requestSeq.current) return; // a newer request superseded this one
      setItems(r.items);
      setTotal(r.total);
      setSeen(prev => ({
        method: addSeen(prev.method, r.items.map(p => p.paymentMethod)),
        type: addSeen(prev.type, r.items.map(p => p.paymentType)),
        status: addSeen(prev.status, r.items.map(p => p.status)),
      }));
      void loadBookingsFor(r.items);
    } catch (err: unknown) {
      if (seq !== requestSeq.current) return;
      setLoadError(getErrorMessage(err, 'Không thể tải danh sách thanh toán'));
    } finally {
      if (seq === requestSeq.current) setIsLoading(false);
    }
    // loadBookingsFor only fills a cache; it is intentionally not a dependency.
  }, [debouncedSearch, debouncedStatus, page]);

  // Counts come from API totals only. No money is summed (decision Q7).
  const loadKpi = useCallback(async () => {
    const totalOf = (status?: string) =>
      paymentService.list({ status, limit: 1 }).then(r => r.total).catch(() => null);
    const keys = ['ALL', ...REFUND_DERIVED_STATUSES];
    const values = await Promise.all(keys.map(k => totalOf(k === 'ALL' ? undefined : k)));
    setKpi(Object.fromEntries(keys.map((k, i) => [k, values[i]])));
  }, []);

  useEffect(() => { void loadData(); }, [loadData]);
  useEffect(() => { void loadKpi(); }, [loadKpi]);

  // External refresh (refund processed): re-read everything shown from the API.
  const lastRefreshKey = useRef(refreshKey);
  useEffect(() => {
    if (lastRefreshKey.current === refreshKey) return;
    lastRefreshKey.current = refreshKey;
    void loadData();
    void loadKpi();
    const id = openDetailId.current;
    if (!id) return;
    setDetailLoading(true);
    paymentService.get(id)
      .then(fresh => {
        if (openDetailId.current !== fresh.id) return;
        setDetail(fresh);
        setDetailErrors([]);
      })
      .catch((err: unknown) => {
        if (openDetailId.current === id) setDetailErrors([getErrorMessage(err, 'Không tải được thanh toán mới nhất')]);
      })
      .finally(() => { if (openDetailId.current === id) setDetailLoading(false); });
  }, [refreshKey, loadData, loadKpi]);

  const refreshAll = () => {
    setBookingMap({});
    void loadData();
    void loadKpi();
  };

  const kpiText = (key: string) => (kpi[key] === undefined || kpi[key] === null ? '—' : `${kpi[key]} giao dịch`);

  // ---------- Booking picker ----------

  const searchBookings = async () => {
    const q = bookingQuery.trim();
    if (!q) { setBookingSearchError('Nhập tên/SĐT khách, điểm đón hoặc điểm đến để tìm'); return; }
    setBookingSearching(true);
    setBookingSearchError(null);
    try {
      const r = await bookingService.getBookings({ search: q, limit: BOOKING_RESULTS_LIMIT });
      setBookingResults(r.items);
      setBookingResultTotal(r.total);
    } catch (err: unknown) {
      setBookingResults(null);
      setBookingSearchError(getErrorMessage(err, 'Không tìm được đơn đặt xe'));
    } finally {
      setBookingSearching(false);
    }
  };

  const pickBooking = (b: Booking) => {
    setSelectedBooking(b);
    setPickerOpen(false);
    setErrors(prev => ({ ...prev, bookingId: undefined }));
  };

  // ---------- Create ----------

  const openCreate = () => {
    setForm(emptyForm);
    setErrors({});
    setSelectedBooking(null);
    setPickerOpen(true);
    setBookingQuery('');
    setBookingResults(null);
    setBookingResultTotal(0);
    setBookingSearchError(null);
    setFormOpen(true);
  };

  const validate = (): boolean => {
    const e: FormErrors = {};
    if (!selectedBooking) e.bookingId = 'Chọn đơn đặt xe';
    const amount = form.amount.trim();
    if (!amount) e.amount = 'Nhập số tiền đã nhận';
    else if (!isPositiveAmount(amount)) {
      e.amount = 'Số tiền phải > 0, chỉ gồm chữ số, tối đa 10 chữ số phần nguyên và 2 chữ số thập phân (dùng dấu chấm cho phần thập phân, không dùng dấu phân cách hàng nghìn)';
    }
    const text = (v: string, max: number, label: string) =>
      !v.trim() ? `Nhập ${label}` : v.trim().length > max ? `Tối đa ${max} ký tự` : undefined;
    e.method = text(form.method, TEXT_MAX.method, 'phương thức');
    e.type = text(form.type, TEXT_MAX.type, 'loại thanh toán');
    e.status = text(form.status, TEXT_MAX.status, 'trạng thái');
    if (!form.date) e.date = 'Nhập thời điểm thanh toán';
    else if (!businessInputToIso(form.date)) e.date = 'Thời gian không hợp lệ';
    const clean = Object.fromEntries(Object.entries(e).filter(([, v]) => v)) as FormErrors;
    setErrors(clean);
    return Object.keys(clean).length === 0;
  };

  const applyServerErrors = (err: unknown) => {
    if (!(err instanceof ApiError) || !err.isValidationError) return;
    const map: Record<string, keyof FormErrors> = {
      bookingId: 'bookingId', amount: 'amount', paymentMethod: 'method',
      paymentType: 'type', paymentDate: 'date', status: 'status',
    };
    const next: FormErrors = {};
    Object.entries(map).forEach(([api, field]) => { if (err.fieldErrors[api]) next[field] = err.fieldErrors[api]; });
    if (Object.keys(next).length > 0) setErrors(next);
  };

  const handleCreate = async () => {
    if (!validate() || !selectedBooking) return;
    setIsSaving(true);
    try {
      const created = await paymentService.create({
        bookingId: selectedBooking.id,
        amount: form.amount.trim(), // sent as the exact Decimal string typed
        paymentMethod: form.method,
        paymentType: form.type,
        paymentDate: businessInputToIso(form.date) as string,
        status: form.status,
      });
      setBookingMap(m => ({ ...m, [selectedBooking.id]: selectedBooking }));
      toast('success', `Đã ghi nhận thanh toán ${formatMoney(created.amount)} cho đơn #${shortId(created.bookingId)}`);
      setFormOpen(false);
      void loadData();
      void loadKpi();
    } catch (err: unknown) {
      applyServerErrors(err);
      toast('error', getErrorMessage(err, 'Không ghi nhận được thanh toán'));
    } finally {
      setIsSaving(false);
    }
  };

  // ---------- Detail ----------

  const openDetail = async (p: PaymentRecord) => {
    setDetail(p);
    setDetailBooking(bookingMap[p.bookingId] ?? null);
    setDetailErrors([]);
    setDetailLoading(true);
    const [fresh, booking] = await Promise.allSettled([
      paymentService.get(p.id),
      bookingService.getBooking(p.bookingId),
    ]);
    const problems: string[] = [];
    if (fresh.status === 'fulfilled') {
      setDetail(fresh.value);
      setItems(list => list.map(x => (x.id === fresh.value.id ? fresh.value : x)));
    } else problems.push(getErrorMessage(fresh.reason, 'Không tải được thanh toán mới nhất'));
    if (booking.status === 'fulfilled') {
      setDetailBooking(booking.value);
      setBookingMap(m => ({ ...m, [booking.value.id]: booking.value }));
    } else problems.push(getErrorMessage(booking.reason, 'Không tải được đơn đặt xe liên kết'));
    setDetailErrors(problems);
    setDetailLoading(false);
  };

  // ---------- Render helpers ----------

  const statusFilterOptions = useMemo(() => addSeen(seen.status, [...REFUND_DERIVED_STATUSES]), [seen.status]);
  const createStatusOptions = useMemo(
    () => seen.status.filter(s => !(REFUND_DERIVED_STATUSES as readonly string[]).includes(s.toUpperCase())),
    [seen.status],
  );
  const hasFilters = Boolean(debouncedSearch || debouncedStatus);
  const amountPreview = isPositiveAmount(form.amount.trim()) ? formatMoney(form.amount.trim()) : null;

  const fieldProps = (id: keyof FormErrors) => ({
    'aria-invalid': errors[id] ? true : undefined,
    'aria-describedby': errors[id] ? `f-pay-${id}-error` : undefined,
    className: errors[id] ? 'border-rose-500' : '',
  });
  const fieldError = (id: keyof FormErrors) =>
    errors[id] ? <p id={`f-pay-${id}-error`} className="text-xs text-rose-600 mt-1" role="alert">{errors[id]}</p> : null;

  const refundLine = (p: PaymentRecord) =>
    `Đã hoàn ${formatMoney(p.refundedAmount)} · Đang giữ cho hoàn tiền ${formatMoney(p.committedRefundAmount)} · Còn có thể hoàn ${formatMoney(p.remainingRefundableAmount)}`;

  return (
    <section className="space-y-4" aria-labelledby="payments-heading">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h2 id="payments-heading" className="text-base font-semibold flex items-center gap-2">
            <CircleDollarSign className="w-4 h-4 text-primary" aria-hidden="true" /> Thanh toán
          </h2>
          <p className="text-xs text-muted-foreground mt-0.5">
            Ghi nhận tiền đã nhận cho đơn đặt xe · Giờ theo Asia/Ho_Chi_Minh · Không có cổng thanh toán.
            Trạng thái chỉ hiển thị, không sửa tay tại đây.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Button variant="outline" size="sm" onClick={refreshAll} disabled={isLoading} className="gap-1.5 h-9 text-xs">
            <RefreshCw className={cn('w-3.5 h-3.5', isLoading && 'animate-spin')} aria-hidden="true" /> Làm mới
          </Button>
          <Button onClick={openCreate} className="gap-2 h-9">
            <Plus className="w-4 h-4" aria-hidden="true" /> Ghi nhận thanh toán
          </Button>
        </div>
      </div>

      {/* Counts only (API totals). No revenue sum: the API provides none. */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <StatCard title="Số giao dịch thanh toán" value={kpiText('ALL')} icon={CircleDollarSign} variant="primary" />
        <StatCard title="Hoàn một phần (PARTIALLY_REFUNDED)" value={kpiText('PARTIALLY_REFUNDED')} icon={CircleDollarSign} />
        <StatCard title="Đã hoàn toàn bộ (REFUNDED)" value={kpiText('REFUNDED')} icon={CircleDollarSign} />
      </div>

      <Card>
        <CardContent className="p-4 flex flex-col sm:flex-row gap-3">
          <div className="relative flex-1">
            <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-muted-foreground" aria-hidden="true" />
            <Input
              type="search"
              aria-label="Tìm thanh toán theo phương thức, loại, trạng thái, điểm đón/đến, tên, SĐT hoặc email khách"
              placeholder="Phương thức, loại, trạng thái, điểm đón/đến, khách (tên, SĐT, email)..."
              value={search}
              maxLength={100}
              onChange={e => setSearch(e.target.value)}
              className="pl-9"
            />
          </div>
          <Input
            aria-label="Lọc theo trạng thái thanh toán (khớp chính xác, không phân biệt hoa thường)"
            placeholder="Trạng thái (khớp chính xác)"
            list="payment-status-filter-options"
            value={statusFilter}
            maxLength={TEXT_MAX.status}
            onChange={e => setStatusFilter(e.target.value)}
            className="sm:w-60"
          />
          <datalist id="payment-status-filter-options">
            {statusFilterOptions.map(s => <option key={s} value={s} />)}
          </datalist>
        </CardContent>
      </Card>

      {isLoading ? (
        <CardGridSkeleton cards={3} className="space-y-3" label="Đang tải danh sách thanh toán..." />
      ) : loadError ? (
        <ErrorState title="Không tải được danh sách thanh toán" message={loadError} onRetry={() => void loadData()} />
      ) : items.length === 0 ? (
        <EmptyState
          icon={CircleDollarSign}
          title={hasFilters ? 'Không có thanh toán phù hợp bộ lọc' : 'Chưa có thanh toán nào'}
          description={hasFilters ? 'Thử đổi từ khóa hoặc trạng thái.' : 'Ghi nhận thanh toán bằng cách chọn đơn đặt xe và nhập số tiền đã nhận.'}
        />
      ) : (
        <ul className="space-y-3" aria-label={`Danh sách thanh toán, trang ${page + 1}`}>
          {items.map(p => {
            const booking = bookingMap[p.bookingId];
            return (
              <li key={p.id}>
                <Card>
                  <CardContent className="p-4 flex flex-col sm:flex-row gap-3">
                    <div className="sm:w-44 shrink-0 space-y-1">
                      <p className="text-base font-semibold tabular-nums">{formatMoney(p.amount)}</p>
                      <span className="inline-flex px-2 py-0.5 rounded-full text-xs border bg-muted break-all">{p.status}</span>
                      <span className="font-mono text-xs text-muted-foreground block" title={`ID thanh toán: ${p.id}`}>#{shortId(p.id)}</span>
                    </div>
                    <div className="flex-1 min-w-0 space-y-1 text-sm">
                      <p>
                        <span className="text-muted-foreground text-xs">Ngày thanh toán: </span>{formatDateTime(p.paymentDate)}
                        <span className="text-muted-foreground text-xs"> · Phương thức: </span>{p.paymentMethod}
                        <span className="text-muted-foreground text-xs"> · Loại: </span>{p.paymentType}
                      </p>
                      <p className="break-words">
                        <span className="text-xs text-muted-foreground">Đơn #{shortId(p.bookingId)}: </span>
                        {booking === undefined ? <span className="text-xs text-muted-foreground">đang tải...</span>
                          : booking === null ? <span className="text-xs text-muted-foreground">không tải được thông tin đơn</span>
                          : <>{booking.pickupAddress} <ArrowRight className="w-3 h-3 inline text-muted-foreground" aria-label="đến" /> {booking.destination} <span className="text-xs text-muted-foreground">· {booking.customerName ?? 'Chưa có tên khách'}</span></>}
                      </p>
                      <p className="text-xs text-muted-foreground">{refundLine(p)}</p>
                    </div>
                    <div className="sm:self-start">
                      <Button size="sm" variant="ghost" className="h-7 text-xs gap-1" onClick={() => void openDetail(p)} aria-label={`Chi tiết thanh toán ${shortId(p.id)}`}>
                        <Eye className="w-3 h-3" aria-hidden="true" /> Chi tiết
                      </Button>
                    </div>
                  </CardContent>
                </Card>
              </li>
            );
          })}
        </ul>
      )}

      {!loadError && (
        <Pagination page={page} pageSize={PAGE_SIZE} total={total} onPageChange={setPage} disabled={isLoading} itemLabel="thanh toán" />
      )}

      {/* Create dialog */}
      <Dialog open={formOpen} onOpenChange={open => { if (!isSaving) setFormOpen(open); }}>
        <DialogContent className="max-w-xl max-h-[90vh] overflow-y-auto">
          <DialogHeader><DialogTitle>Ghi nhận thanh toán</DialogTitle></DialogHeader>

          <fieldset className="space-y-2 rounded-lg border p-3">
            <legend className="text-xs font-medium px-1">Đơn đặt xe *</legend>
            {!pickerOpen && selectedBooking ? (
              <div className="flex items-start justify-between gap-2 text-sm">
                <div className="min-w-0">
                  <p className="font-medium break-words flex items-center gap-1">
                    <Check className="w-4 h-4 text-emerald-600 shrink-0" aria-hidden="true" />#{shortId(selectedBooking.id)} · {bookingSummary(selectedBooking)}
                  </p>
                  <p className="text-xs text-muted-foreground">
                    Khởi hành {formatDateTime(selectedBooking.departureTime)} · {selectedBooking.status}
                  </p>
                  <p className="text-xs text-muted-foreground">{bookingPrices(selectedBooking)} (chỉ để tham khảo)</p>
                </div>
                <Button size="sm" variant="ghost" className="h-7 text-xs shrink-0" onClick={() => setPickerOpen(true)}>Đổi đơn</Button>
              </div>
            ) : (
              <div className="space-y-2">
                <div className="flex gap-2">
                  <Input
                    aria-label="Tìm đơn đặt xe"
                    placeholder="Tên/SĐT khách, điểm đón hoặc điểm đến"
                    value={bookingQuery}
                    maxLength={100}
                    onChange={e => setBookingQuery(e.target.value)}
                    onKeyDown={e => { if (e.key === 'Enter') { e.preventDefault(); void searchBookings(); } }}
                  />
                  <Button variant="outline" onClick={() => void searchBookings()} isLoading={bookingSearching} className="shrink-0">Tìm</Button>
                  {selectedBooking && <Button variant="ghost" onClick={() => setPickerOpen(false)} className="shrink-0">Hủy</Button>}
                </div>
                {bookingSearchError && <p className="text-xs text-rose-600" role="alert">{bookingSearchError}</p>}
                {bookingResults && (bookingResults.length === 0 ? (
                  <p className="text-xs text-muted-foreground">Không tìm thấy đơn phù hợp.</p>
                ) : (
                  <div className="space-y-1">
                    <p className="text-xs text-muted-foreground">
                      {bookingResultTotal} kết quả{bookingResultTotal > bookingResults.length ? ` (hiển thị ${bookingResults.length} đầu tiên, hãy nhập cụ thể hơn)` : ''}. Chọn đúng đơn:
                    </p>
                    <ul className="max-h-56 overflow-y-auto divide-y rounded-md border">
                      {bookingResults.map(b => (
                        <li key={b.id}>
                          <button type="button" onClick={() => pickBooking(b)}
                            className="w-full text-left px-3 py-2 text-sm hover:bg-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring">
                            <span className="font-mono text-xs">#{shortId(b.id)}</span> <span className="font-medium">{bookingSummary(b)}</span>
                            <span className="block text-xs text-muted-foreground">
                              Khởi hành {formatDateTime(b.departureTime)} · {b.status} · {bookingPrices(b)}
                            </span>
                          </button>
                        </li>
                      ))}
                    </ul>
                  </div>
                ))}
              </div>
            )}
            {fieldError('bookingId')}
          </fieldset>

          <div className="grid grid-cols-2 gap-4 py-2">
            <div className="col-span-2">
              <label htmlFor="f-pay-amount" className="block text-xs font-medium mb-1">Số tiền đã nhận (VND) *</label>
              <Input id="f-pay-amount" inputMode="decimal" placeholder="Ví dụ: 1500000" value={form.amount}
                onChange={e => setForm(f => ({ ...f, amount: e.target.value }))} {...fieldProps('amount')} />
              {amountPreview && <p className="text-xs text-muted-foreground mt-1">= {amountPreview}</p>}
              {fieldError('amount')}
            </div>
            <div>
              <label htmlFor="f-pay-method" className="block text-xs font-medium mb-1">Phương thức *</label>
              <Input id="f-pay-method" list="payment-method-options" maxLength={TEXT_MAX.method} value={form.method}
                onChange={e => setForm(f => ({ ...f, method: e.target.value }))} {...fieldProps('method')} />
              {fieldError('method')}
            </div>
            <div>
              <label htmlFor="f-pay-type" className="block text-xs font-medium mb-1">Loại thanh toán *</label>
              <Input id="f-pay-type" list="payment-type-options" maxLength={TEXT_MAX.type} value={form.type}
                onChange={e => setForm(f => ({ ...f, type: e.target.value }))} {...fieldProps('type')} />
              {fieldError('type')}
            </div>
            <div>
              <label htmlFor="f-pay-date" className="block text-xs font-medium mb-1">Thời điểm thanh toán * <span className="text-muted-foreground font-normal">(giờ VN)</span></label>
              <Input id="f-pay-date" type="datetime-local" value={form.date}
                onChange={e => setForm(f => ({ ...f, date: e.target.value }))} {...fieldProps('date')} />
              {fieldError('date')}
            </div>
            <div>
              <label htmlFor="f-pay-status" className="block text-xs font-medium mb-1">Trạng thái ban đầu *</label>
              <Input id="f-pay-status" list="payment-status-create-options" maxLength={TEXT_MAX.status} value={form.status}
                placeholder="Chưa có danh sách chuẩn" onChange={e => setForm(f => ({ ...f, status: e.target.value }))} {...fieldProps('status')} />
              {fieldError('status')}
            </div>
            <datalist id="payment-method-options">{seen.method.map(s => <option key={s} value={s} />)}</datalist>
            <datalist id="payment-type-options">{seen.type.map(s => <option key={s} value={s} />)}</datalist>
            <datalist id="payment-status-create-options">{createStatusOptions.map(s => <option key={s} value={s} />)}</datalist>
            <p className="col-span-2 text-xs text-muted-foreground">
              Phương thức, loại và trạng thái là chữ tự nhập (máy chủ chưa có danh sách chuẩn); gợi ý chỉ lấy từ dữ liệu đã có.
              Hệ thống chưa tự đối soát số tiền thanh toán với giá của đơn. Thanh toán không sửa hoặc xóa được sau khi lưu.
            </p>
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={() => setFormOpen(false)} disabled={isSaving}>Hủy</Button>
            <Button onClick={() => void handleCreate()} isLoading={isSaving}>Lưu thanh toán</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      {/* Detail dialog */}
      <Dialog open={detail !== null} onOpenChange={open => { if (!open) setDetail(null); }}>
        <DialogContent className="max-w-lg max-h-[90vh] overflow-y-auto">
          <DialogHeader><DialogTitle>Chi tiết thanh toán {detail ? `#${shortId(detail.id)}` : ''}</DialogTitle></DialogHeader>
          {detail && (
            <div className="space-y-3 text-sm">
              {detailLoading && <p className="text-xs text-muted-foreground" role="status">Đang tải dữ liệu mới nhất...</p>}
              {detailErrors.map(msg => <ErrorState key={msg} variant="inline" title="Không tải đủ dữ liệu" message={msg} onRetry={() => void openDetail(detail)} />)}
              <dl className="grid grid-cols-2 gap-2">
                {([
                  ['Số tiền', formatMoney(detail.amount)],
                  ['Trạng thái', detail.status],
                  ['Phương thức', detail.paymentMethod],
                  ['Loại', detail.paymentType],
                  ['Thời điểm thanh toán', formatDateTime(detail.paymentDate)],
                  ['Ghi nhận lúc', formatDateTime(detail.createdAt)],
                  ['Đã hoàn (SUCCEEDED)', formatMoney(detail.refundedAmount)],
                  ['Đang giữ cho hoàn tiền', formatMoney(detail.committedRefundAmount)],
                  ['Còn có thể hoàn', formatMoney(detail.remainingRefundableAmount)],
                  ['Cập nhật lúc', formatDateTime(detail.updatedAt)],
                  ['ID', detail.id],
                ] as const).map(([k, v]) => (
                  <div key={k} className="min-w-0">
                    <dt className="text-xs text-muted-foreground">{k}</dt>
                    <dd className="break-all">{v}</dd>
                  </div>
                ))}
              </dl>
              <div className="rounded-lg border p-3 space-y-1">
                <p className="text-xs font-medium">Đơn đặt xe #{shortId(detail.bookingId)}</p>
                {detailBooking ? (
                  <>
                    <p className="break-words">{bookingSummary(detailBooking)}</p>
                    <p className="text-xs text-muted-foreground">Khởi hành {formatDateTime(detailBooking.departureTime)} · {detailBooking.status}</p>
                    <p className="text-xs text-muted-foreground">{bookingPrices(detailBooking)} (tham khảo; chưa đối soát với thanh toán)</p>
                  </>
                ) : <p className="text-xs text-muted-foreground">{detailLoading ? 'Đang tải...' : '—'}</p>}
              </div>
              <p className="text-xs text-muted-foreground">
                “Đang giữ” gồm các yêu cầu hoàn PENDING, APPROVED và SUCCEEDED; số liệu do máy chủ tính.
              </p>
            </div>
          )}
          <DialogFooter><Button variant="outline" onClick={() => setDetail(null)}>Đóng</Button></DialogFooter>
        </DialogContent>
      </Dialog>
    </section>
  );
};
