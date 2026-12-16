import React, { useState, useEffect, useCallback } from 'react';
import {
  Clock, Plus, Search, Eye, Edit2, ToggleRight,
  ArrowRight, Phone, RefreshCw, UserPlus, Check, Bus,
} from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Card, CardContent } from '@/components/ui/card';
import { Input } from '@/components/ui/input';
import { CardGridSkeleton } from '@/components/ui/skeleton';
import { EmptyState } from '@/components/ui/empty-state';
import { ErrorState } from '@/components/ui/error-state';
import { Pagination } from '@/components/ui/pagination';
import { useToast } from '@/components/ui/toast';
import { StatCard } from '@/components/domain/stat-card';
import { BookingStatusBadge } from '@/components/domain/booking-status-badge';
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from '@/components/ui/dialog';
import { Select } from '@/components/ui/select';
import { Textarea } from '@/components/ui/textarea';
import { formatMoney, formatDateTime, cn, businessInputToIso, isoToBusinessInput } from '@/lib/utils';
import { ApiError, getErrorMessage } from '@/lib/api-client';
import type { Booking } from '@/types';
import { bookingService, type BookingUpdateInput } from '@/services/bookings';
import { customerService, type Customer } from '@/services/customers';
import { tripService } from '@/services/trips';

const PAGE_SIZE = 20;
const CUSTOMER_RESULTS_LIMIT = 10;

// Only "PENDING" is confirmed (backend initial status). Other values are free
// text until D-10 is decided; they are discovered from data and shown as-is.
const INITIAL_STATUS = 'PENDING';

type FormState = {
  pickupAddress: string;
  destination: string;
  departureTime: string; // datetime-local, Asia/Ho_Chi_Minh wall time
  returnTime: string;
  passengerCount: string;
  requestedSeatCapacity: string;
  quotedPrice: string;
  confirmedPrice: string;
  notes: string;
};
type FormErrors = Partial<Record<keyof FormState | 'customer', string>>;

const emptyForm: FormState = {
  pickupAddress: '', destination: '', departureTime: '', returnTime: '',
  passengerCount: '', requestedSeatCapacity: '', quotedPrice: '', confirmedPrice: '', notes: '',
};

type NewCustomerForm = { fullName: string; phone: string; email: string };
type NewCustomerErrors = Partial<Record<keyof NewCustomerForm, string>>;
const emptyNewCustomer: NewCustomerForm = { fullName: '', phone: '', email: '' };

type BookingTrip = { id: string; plate: string | null; driver: string | null; status: string };

// Mirrors backend app/schemas/validators.py normalize_phone.
const normalizePhone = (value: string) => value.replace(/[\s.\-()]/g, '');
const isValidPhone = (value: string) => {
  const cleaned = normalizePhone(value);
  return /^0\d{9,10}$/.test(cleaned) || /^\+84\d{9,10}$/.test(cleaned);
};
// Basic shape check only; the backend (Pydantic EmailStr) is the final judge.
const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

// Backend: Decimal, >= 0, max 12 digits with at most 2 decimals.
const PRICE_PATTERN = /^\d{1,10}(\.\d{1,2})?$/;
// Prices stay Decimal strings end to end: never converted to a JS number.
const parsePrice = (value: string): string | null | 'invalid' => {
  const v = value.trim();
  if (!v) return null;
  return PRICE_PATTERN.test(v) ? v : 'invalid';
};
// Compares two money strings by value without floats ("5", "5.0", "5.00").
const moneyKey = (value: string | null): string | null =>
  value === null
    ? null
    : value.replace(/^0+(?=\d)/, '').replace(/(\.\d*?)0+$/, '$1').replace(/\.$/, '');
const parsePositiveInt = (value: string): number | null => {
  const v = value.trim();
  return /^\d+$/.test(v) && Number(v) >= 1 ? Number(v) : null;
};

// The API has no booking code; a shortened id is shown and labelled as an id.
const shortId = (id: string) => id.slice(0, 8);
const priceText = (value: string | null) => (value === null ? '—' : formatMoney(value));

export const BookingsPage: React.FC = () => {
  // Route is ADMIN/STAFF only. Backend: both may list, view, create, update
  // and change status; the API enforces it.
  const { toast } = useToast();

  const [bookings, setBookings] = useState<Booking[]>([]);
  const [total, setTotal] = useState(0);
  const [isLoading, setIsLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [kpi, setKpi] = useState<{ total: number | null; pending: number | null }>({ total: null, pending: null });
  const [knownStatuses, setKnownStatuses] = useState<string[]>([INITIAL_STATUS]);

  const [search, setSearch] = useState('');
  const [debouncedSearch, setDebouncedSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('ALL');
  const [page, setPage] = useState(0);

  // Create / edit
  const [formOpen, setFormOpen] = useState(false);
  const [editing, setEditing] = useState<Booking | null>(null);
  const [form, setForm] = useState<FormState>(emptyForm);
  const [errors, setErrors] = useState<FormErrors>({});
  const [isSaving, setIsSaving] = useState(false);

  // Customer picker (create only): the user always picks explicitly.
  const [customerQuery, setCustomerQuery] = useState('');
  const [customerResults, setCustomerResults] = useState<Customer[] | null>(null);
  const [customerTotal, setCustomerTotal] = useState(0);
  const [customerSearching, setCustomerSearching] = useState(false);
  const [customerSearchError, setCustomerSearchError] = useState<string | null>(null);
  const [selectedCustomer, setSelectedCustomer] = useState<Customer | null>(null);
  const [newCustomerOpen, setNewCustomerOpen] = useState(false);
  const [newCustomer, setNewCustomer] = useState<NewCustomerForm>(emptyNewCustomer);
  const [newCustomerErrors, setNewCustomerErrors] = useState<NewCustomerErrors>({});
  const [creatingCustomer, setCreatingCustomer] = useState(false);

  // Detail
  const [detailOpen, setDetailOpen] = useState(false);
  const [detail, setDetail] = useState<Booking | null>(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [detailError, setDetailError] = useState<string | null>(null);
  const [trips, setTrips] = useState<BookingTrip[] | null>(null);
  const [tripsError, setTripsError] = useState<string | null>(null);

  // Status
  const [statusTarget, setStatusTarget] = useState<Booking | null>(null);
  const [statusValue, setStatusValue] = useState('');
  const [statusError, setStatusError] = useState<string | null>(null);
  const [statusSaving, setStatusSaving] = useState(false);

  useEffect(() => {
    const id = window.setTimeout(() => setDebouncedSearch(search.trim()), 300);
    return () => window.clearTimeout(id);
  }, [search]);

  useEffect(() => { setPage(0); }, [debouncedSearch, statusFilter]);

  const rememberStatuses = useCallback((items: Booking[]) => {
    setKnownStatuses(prev => {
      const next = new Set(prev);
      items.forEach(b => { if (b.status) next.add(b.status); });
      return next.size === prev.length ? prev : Array.from(next).sort();
    });
  }, []);

  const loadData = useCallback(async () => {
    setIsLoading(true);
    setLoadError(null);
    try {
      const response = await bookingService.getBookings({
        status: statusFilter !== 'ALL' ? statusFilter : undefined,
        search: debouncedSearch || undefined,
        skip: page * PAGE_SIZE,
        limit: PAGE_SIZE,
      });
      setBookings(response.items);
      setTotal(response.total);
      rememberStatuses(response.items);
    } catch (err: unknown) {
      setLoadError(getErrorMessage(err, 'Không thể tải danh sách đơn đặt xe'));
    } finally {
      setIsLoading(false);
    }
  }, [debouncedSearch, statusFilter, page, rememberStatuses]);

  // KPI cards use API totals for all bookings, independent of filters/page.
  const loadKpi = useCallback(async () => {
    const totalOf = (status?: string) =>
      bookingService.getBookings({ status, limit: 1 }).then(r => r.total).catch(() => null);
    const [all, pending] = await Promise.all([totalOf(), totalOf(INITIAL_STATUS)]);
    setKpi({ total: all, pending });
  }, []);

  useEffect(() => { void loadData(); }, [loadData]);
  useEffect(() => { void loadKpi(); }, [loadKpi]);

  const refreshAll = () => { void loadData(); void loadKpi(); };

  const kpiValue = (n: number | null) => (n === null ? '—' : `${n} đơn`);
  const otherCount = kpi.total !== null && kpi.pending !== null ? kpi.total - kpi.pending : null;

  // ---------- Customer picker ----------

  const resetCustomerPicker = () => {
    setCustomerQuery('');
    setCustomerResults(null);
    setCustomerTotal(0);
    setCustomerSearchError(null);
    setSelectedCustomer(null);
    setNewCustomerOpen(false);
    setNewCustomer(emptyNewCustomer);
    setNewCustomerErrors({});
  };

  const searchCustomers = async () => {
    const q = customerQuery.trim();
    if (!q) { setCustomerSearchError('Nhập tên hoặc số điện thoại để tìm'); return; }
    setCustomerSearching(true);
    setCustomerSearchError(null);
    try {
      const r = await customerService.getCustomers({ search: q, limit: CUSTOMER_RESULTS_LIMIT });
      setCustomerResults(r.items);
      setCustomerTotal(r.total);
    } catch (err: unknown) {
      setCustomerResults(null);
      setCustomerSearchError(getErrorMessage(err, 'Không tìm được khách hàng'));
    } finally {
      setCustomerSearching(false);
    }
  };

  const openNewCustomer = () => {
    const q = customerQuery.trim();
    // Prefill only what the user typed: a phone-like query goes to phone, else to name.
    setNewCustomer(isValidPhone(q) ? { ...emptyNewCustomer, phone: q } : { ...emptyNewCustomer, fullName: q });
    setNewCustomerErrors({});
    setNewCustomerOpen(true);
  };

  const createCustomer = async () => {
    const e: NewCustomerErrors = {};
    const name = newCustomer.fullName.trim();
    const phone = newCustomer.phone.trim();
    const email = newCustomer.email.trim();
    if (name.length < 2 || name.length > 255) e.fullName = 'Họ tên phải có từ 2 đến 255 ký tự';
    if (!phone) e.phone = 'Vui lòng nhập số điện thoại';
    else if (!isValidPhone(phone)) e.phone = 'Số điện thoại không hợp lệ (0xxxxxxxxx hoặc +84xxxxxxxxx)';
    if (email && !EMAIL_PATTERN.test(email)) e.email = 'Email không hợp lệ';
    setNewCustomerErrors(e);
    if (Object.keys(e).length > 0) return;
    setCreatingCustomer(true);
    try {
      // Only what the user typed is sent: no loyalty class or other defaults.
      const created = await customerService.createCustomer({ fullName: name, phone: normalizePhone(phone), email: email || null });
      setSelectedCustomer(created);
      setNewCustomerOpen(false);
      setErrors(prev => ({ ...prev, customer: undefined }));
      toast('success', `Đã tạo khách hàng ${created.fullName}`);
    } catch (err: unknown) {
      if (err instanceof ApiError && err.isValidationError) {
        setNewCustomerErrors({
          fullName: err.fieldErrors.fullName, phone: err.fieldErrors.phone, email: err.fieldErrors.email,
        });
      }
      toast('error', getErrorMessage(err, 'Không tạo được khách hàng'));
    } finally {
      setCreatingCustomer(false);
    }
  };

  const pickCustomer = (c: Customer) => {
    setSelectedCustomer(c);
    setErrors(prev => ({ ...prev, customer: undefined }));
  };

  // ---------- Create / edit ----------

  const openCreate = () => {
    setEditing(null);
    setForm(emptyForm);
    setErrors({});
    resetCustomerPicker();
    setFormOpen(true);
  };

  const openEdit = (b: Booking) => {
    setEditing(b);
    setForm({
      pickupAddress: b.pickupAddress,
      destination: b.destination,
      departureTime: isoToBusinessInput(b.departureTime),
      returnTime: isoToBusinessInput(b.returnTime),
      passengerCount: String(b.passengerCount),
      requestedSeatCapacity: String(b.requestedSeatCapacity),
      quotedPrice: b.quotedPrice ?? '',
      confirmedPrice: b.confirmedPrice ?? '',
      notes: b.notes ?? '',
    });
    setErrors({});
    setFormOpen(true);
  };

  const validate = (): boolean => {
    const e: FormErrors = {};
    const pickup = form.pickupAddress.trim();
    const destination = form.destination.trim();
    if (!editing && !selectedCustomer) e.customer = 'Chọn hoặc tạo khách hàng cho đơn này';
    if (pickup.length < 2 || pickup.length > 2000) e.pickupAddress = 'Điểm đón phải có từ 2 đến 2000 ký tự';
    if (destination.length < 2 || destination.length > 2000) e.destination = 'Điểm đến phải có từ 2 đến 2000 ký tự';
    const departure = businessInputToIso(form.departureTime);
    if (!departure) e.departureTime = 'Vui lòng chọn ngày giờ khởi hành';
    const ret = form.returnTime ? businessInputToIso(form.returnTime) : null;
    if (form.returnTime && !ret) e.returnTime = 'Giờ về không hợp lệ';
    // Same rule as the backend: return_time must not be earlier than departure_time.
    if (departure && ret && ret < departure) e.returnTime = 'Giờ về không được sớm hơn giờ khởi hành';
    if (parsePositiveInt(form.passengerCount) === null) e.passengerCount = 'Số khách phải là số nguyên ≥ 1';
    if (parsePositiveInt(form.requestedSeatCapacity) === null) e.requestedSeatCapacity = 'Số chỗ yêu cầu phải là số nguyên ≥ 1';
    if (parsePrice(form.quotedPrice) === 'invalid') e.quotedPrice = 'Giá phải ≥ 0, tối đa 2 chữ số thập phân';
    if (parsePrice(form.confirmedPrice) === 'invalid') e.confirmedPrice = 'Giá phải ≥ 0, tối đa 2 chữ số thập phân';
    if (form.notes.length > 5000) e.notes = 'Ghi chú tối đa 5000 ký tự';
    setErrors(e);
    return Object.keys(e).length === 0;
  };

  const applyServerErrors = (err: unknown) => {
    if (!(err instanceof ApiError) || !err.isValidationError) return;
    const keys: (keyof FormState)[] = [
      'pickupAddress', 'destination', 'departureTime', 'returnTime', 'passengerCount',
      'requestedSeatCapacity', 'quotedPrice', 'confirmedPrice', 'notes',
    ];
    const next: FormErrors = {};
    keys.forEach(k => { if (err.fieldErrors[k]) next[k] = err.fieldErrors[k]; });
    if (Object.keys(next).length > 0) setErrors(next);
  };

  // Only fields that differ from the loaded booking are sent.
  const buildChanges = (b: Booking): BookingUpdateInput => {
    const c: BookingUpdateInput = {};
    const pickup = form.pickupAddress.trim();
    const destination = form.destination.trim();
    const notes = form.notes.trim() || null;
    const quoted = parsePrice(form.quotedPrice) as string | null;
    const confirmed = parsePrice(form.confirmedPrice) as string | null;
    if (pickup !== b.pickupAddress) c.pickupAddress = pickup;
    if (destination !== b.destination) c.destination = destination;
    if (form.departureTime !== isoToBusinessInput(b.departureTime)) {
      c.departureTime = businessInputToIso(form.departureTime) as string;
    }
    if (form.returnTime !== isoToBusinessInput(b.returnTime)) {
      c.returnTime = form.returnTime ? businessInputToIso(form.returnTime) : null;
    }
    if (Number(form.passengerCount) !== b.passengerCount) c.passengerCount = Number(form.passengerCount);
    if (Number(form.requestedSeatCapacity) !== b.requestedSeatCapacity) c.requestedSeatCapacity = Number(form.requestedSeatCapacity);
    if (moneyKey(quoted) !== moneyKey(b.quotedPrice)) c.quotedPrice = quoted;
    if (moneyKey(confirmed) !== moneyKey(b.confirmedPrice)) c.confirmedPrice = confirmed;
    if (notes !== b.notes) c.notes = notes;
    return c;
  };

  const handleSave = async () => {
    if (!validate()) return;
    setIsSaving(true);
    try {
      if (editing) {
        const changes = buildChanges(editing);
        if (Object.keys(changes).length === 0) {
          toast('info', 'Không có thay đổi nào để lưu');
          setFormOpen(false);
          return;
        }
        const updated = await bookingService.updateBooking(editing.id, changes);
        setBookings(bs => bs.map(b => (b.id === updated.id ? updated : b)));
        toast('success', `Đã cập nhật đơn #${shortId(updated.id)}`);
      } else if (selectedCustomer) {
        const created = await bookingService.createBooking({
          customerId: selectedCustomer.id,
          pickupAddress: form.pickupAddress,
          destination: form.destination,
          departureTime: businessInputToIso(form.departureTime) as string,
          returnTime: form.returnTime ? businessInputToIso(form.returnTime) : null,
          passengerCount: Number(form.passengerCount),
          requestedSeatCapacity: Number(form.requestedSeatCapacity),
          quotedPrice: parsePrice(form.quotedPrice) as string | null,
          confirmedPrice: parsePrice(form.confirmedPrice) as string | null,
          notes: form.notes,
        });
        toast('success', `Đã tạo đơn #${shortId(created.id)} (trạng thái ${created.status})`);
        refreshAll();
      }
      setFormOpen(false);
    } catch (err: unknown) {
      applyServerErrors(err);
      toast('error', getErrorMessage(err, 'Lỗi khi lưu đơn đặt xe'));
    } finally {
      setIsSaving(false);
    }
  };

  // ---------- Detail ----------

  const openDetail = async (b: Booking) => {
    setDetail(b);
    setDetailOpen(true);
    setDetailError(null);
    setTrips(null);
    setTripsError(null);
    setDetailLoading(true);
    const [fresh, tripPage] = await Promise.allSettled([
      bookingService.getBooking(b.id),
      tripService.getTrips({ bookingId: b.id, limit: 100 }),
    ]);
    if (fresh.status === 'fulfilled') {
      setDetail(fresh.value);
      setBookings(bs => bs.map(x => (x.id === fresh.value.id ? fresh.value : x)));
    } else {
      setDetailError(getErrorMessage(fresh.reason, 'Không tải được đơn mới nhất'));
    }
    if (tripPage.status === 'fulfilled') {
      setTrips(tripPage.value.items.map(t => ({
        id: t.id,
        plate: t.vehiclePlate || null,
        driver: t.driverName || null,
        status: t.status,
      })));
    } else {
      setTripsError(getErrorMessage(tripPage.reason, 'Không tải được chuyến đi của đơn'));
    }
    setDetailLoading(false);
  };

  // ---------- Status ----------

  const openStatus = (b: Booking) => {
    setStatusTarget(b);
    setStatusValue(b.status);
    setStatusError(null);
  };

  const handleStatusSave = async () => {
    if (!statusTarget) return;
    const value = statusValue.trim();
    if (!value) { setStatusError('Vui lòng nhập trạng thái'); return; }
    if (value.length > 20) { setStatusError('Trạng thái tối đa 20 ký tự'); return; }
    if (value === statusTarget.status) { setStatusError('Trạng thái mới trùng với trạng thái hiện tại'); return; }
    setStatusSaving(true);
    try {
      const updated = await bookingService.updateBookingStatus(statusTarget.id, value);
      setBookings(bs => bs.map(b => (b.id === updated.id ? updated : b)));
      rememberStatuses([updated]);
      toast('success', `Đơn #${shortId(updated.id)} đã chuyển sang ${updated.status}`);
      setStatusTarget(null);
      void loadKpi();
      if (statusFilter !== 'ALL') void loadData();
    } catch (err: unknown) {
      setStatusError(getErrorMessage(err, 'Không thể cập nhật trạng thái đơn'));
    } finally {
      setStatusSaving(false);
    }
  };

  const hasFilters = Boolean(debouncedSearch) || statusFilter !== 'ALL';

  const fieldProps = (id: keyof FormState) => ({
    'aria-invalid': errors[id] ? true : undefined,
    'aria-describedby': errors[id] ? `f-bookings-${id}-error` : undefined,
    className: errors[id] ? 'border-rose-500' : '',
  });
  const fieldError = (id: keyof FormState) =>
    errors[id] ? <p id={`f-bookings-${id}-error`} className="text-xs text-rose-600 mt-1">{errors[id]}</p> : null;

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold tracking-tight flex items-center gap-2">
            <Clock className="w-5 h-5 text-primary" aria-hidden="true" /> Đơn đặt xe
          </h1>
          <p className="text-xs text-muted-foreground mt-0.5">Tiếp nhận, cập nhật và theo dõi đơn đặt xe · Giờ theo Asia/Ho_Chi_Minh</p>
        </div>
        <div className="flex items-center gap-2">
          <Button variant="outline" size="sm" onClick={refreshAll} disabled={isLoading} className="gap-1.5 h-9 text-xs">
            <RefreshCw className={cn('w-3.5 h-3.5', isLoading && 'animate-spin')} aria-hidden="true" />
            Làm mới
          </Button>
          <Button onClick={openCreate} className="gap-2 shrink-0 h-9">
            <Plus className="w-4 h-4" aria-hidden="true" /> Tạo đơn mới
          </Button>
        </div>
      </div>

      {/* KPI: API totals */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <StatCard title="Tổng đơn" value={kpiValue(kpi.total)} icon={Clock} variant="primary" />
        <StatCard title={`Trạng thái ${INITIAL_STATUS}`} value={kpiValue(kpi.pending)} icon={Clock} variant="warning" />
        <StatCard title="Trạng thái khác" value={kpiValue(otherCount)} icon={Clock} variant="default" />
      </div>

      {/* Filters */}
      <Card>
        <CardContent className="p-4">
          <div className="flex flex-col sm:flex-row gap-3">
            <div className="relative flex-1">
              <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-muted-foreground" aria-hidden="true" />
              <Input
                type="search"
                aria-label="Tìm đơn theo tên, SĐT, email khách, điểm đón, điểm đến hoặc ghi chú"
                placeholder="Tìm theo khách (tên, SĐT, email), điểm đón/đến, ghi chú..."
                value={search}
                maxLength={100}
                onChange={e => setSearch(e.target.value)}
                className="pl-9"
              />
            </div>
            <Select aria-label="Lọc theo trạng thái" value={statusFilter} onChange={e => setStatusFilter(e.target.value)} className="sm:w-48">
              <option value="ALL">Tất cả trạng thái</option>
              {knownStatuses.map(s => <option key={s} value={s}>{s}</option>)}
            </Select>
          </div>
        </CardContent>
      </Card>

      {/* List */}
      {isLoading ? (
        <CardGridSkeleton cards={4} className="space-y-3" label="Đang tải danh sách đơn đặt xe..." />
      ) : loadError ? (
        <ErrorState title="Không tải được danh sách đơn đặt xe" message={loadError} onRetry={() => void loadData()} />
      ) : bookings.length === 0 ? (
        <EmptyState
          icon={Clock}
          title={hasFilters ? 'Không có đơn phù hợp bộ lọc' : 'Chưa có đơn đặt xe nào'}
          description={hasFilters ? 'Thử đổi từ khóa hoặc trạng thái.' : 'Tạo đơn mới cho khách hàng.'}
        />
      ) : (
        <ul className="space-y-3" aria-label={`Danh sách đơn đặt xe, trang ${page + 1}`}>
          {bookings.map(b => (
            <li key={b.id}>
              <Card className="hover:shadow-md transition-shadow">
                <CardContent className="p-4">
                  <div className="flex flex-col sm:flex-row sm:items-start gap-3">
                    <div className="flex-1 space-y-2 min-w-0">
                      <div className="flex items-center gap-2 flex-wrap">
                        <span className="font-mono text-xs font-bold text-primary" title={`ID đơn: ${b.id}`}>#{shortId(b.id)}</span>
                        <BookingStatusBadge status={b.status} />
                        <span className="text-xs text-muted-foreground">· tạo {formatDateTime(b.createdAt)}</span>
                      </div>
                      <div className="flex flex-col sm:flex-row gap-4">
                        <div className="flex-1 min-w-0">
                          <p className={cn('font-semibold text-sm break-words', b.customerName ? 'text-foreground' : 'text-muted-foreground italic')}>
                            {b.customerName ?? 'Chưa có tên khách'}
                          </p>
                          <p className="text-xs text-muted-foreground flex items-center gap-1">
                            <Phone className="w-3 h-3" aria-hidden="true" /> {b.customerPhone ?? '—'}
                          </p>
                        </div>
                        <div className="flex-1 min-w-0">
                          <p className="text-xs text-muted-foreground">Tuyến đường</p>
                          <p className="text-sm font-medium text-foreground break-words">
                            {b.pickupAddress} <ArrowRight className="w-3 h-3 inline shrink-0 text-muted-foreground" aria-label="đến" /> {b.destination}
                          </p>
                        </div>
                        <div className="sm:text-right">
                          <p className="text-xs text-muted-foreground">Khởi hành</p>
                          <p className="text-sm font-medium text-foreground">{formatDateTime(b.departureTime)}</p>
                          {b.returnTime && <p className="text-xs text-muted-foreground">Về {formatDateTime(b.returnTime)}</p>}
                          <p className="text-xs text-muted-foreground">{b.requestedSeatCapacity} chỗ · {b.passengerCount} khách</p>
                        </div>
                      </div>
                      {b.notes && <p className="text-xs text-muted-foreground italic border-l-2 pl-2 border-muted break-words">{b.notes}</p>}
                    </div>
                    <div className="flex flex-col items-end gap-2 shrink-0">
                      <div className="text-right">
                        <p className="text-xs text-muted-foreground">Giá báo</p>
                        <p className="font-mono font-bold text-sm text-foreground">{priceText(b.quotedPrice)}</p>
                        <p className="text-xs text-muted-foreground mt-0.5">Giá xác nhận</p>
                        <p className="font-mono font-bold text-sm text-foreground">{priceText(b.confirmedPrice)}</p>
                      </div>
                      <div className="flex gap-1 flex-wrap justify-end">
                        <Button size="sm" variant="ghost" className="h-7 text-xs gap-1" onClick={() => void openDetail(b)} aria-label={`Chi tiết đơn ${shortId(b.id)}`}>
                          <Eye className="w-3 h-3" aria-hidden="true" /> Chi tiết
                        </Button>
                        <Button size="sm" variant="outline" className="h-7 text-xs gap-1" onClick={() => openEdit(b)} aria-label={`Sửa đơn ${shortId(b.id)}`}>
                          <Edit2 className="w-3 h-3" aria-hidden="true" /> Sửa
                        </Button>
                        <Button size="sm" variant="outline" className="h-7 text-xs gap-1" onClick={() => openStatus(b)} aria-label={`Đổi trạng thái đơn ${shortId(b.id)}`}>
                          <ToggleRight className="w-3 h-3" aria-hidden="true" /> Trạng thái
                        </Button>
                      </div>
                    </div>
                  </div>
                </CardContent>
              </Card>
            </li>
          ))}
        </ul>
      )}

      {!loadError && (
        <Pagination page={page} pageSize={PAGE_SIZE} total={total} onPageChange={setPage} disabled={isLoading} itemLabel="đơn" />
      )}

      {/* Create / Edit dialog */}
      <Dialog open={formOpen} onOpenChange={open => { if (!isSaving) setFormOpen(open); }}>
        <DialogContent className="max-w-xl max-h-[90vh] overflow-y-auto">
          <DialogHeader>
            <DialogTitle>{editing ? `Sửa đơn #${shortId(editing.id)}` : 'Tạo đơn đặt xe mới'}</DialogTitle>
          </DialogHeader>

          {/* Customer */}
          {editing ? (
            <div className="p-3 rounded-lg bg-muted/40 text-sm">
              <p className="text-xs text-muted-foreground">Khách hàng (API không cho đổi khách của đơn)</p>
              <p className="font-medium break-words">{editing.customerName ?? '—'} · {editing.customerPhone ?? '—'}</p>
            </div>
          ) : (
            <fieldset className="space-y-2 rounded-lg border p-3">
              <legend className="text-xs font-medium px-1">Khách hàng *</legend>
              {selectedCustomer ? (
                <div className="flex items-center justify-between gap-2 text-sm">
                  <div className="min-w-0">
                    <p className="font-medium break-words flex items-center gap-1">
                      <Check className="w-4 h-4 text-emerald-600" aria-hidden="true" />{selectedCustomer.fullName}
                    </p>
                    <p className="text-xs text-muted-foreground break-all">
                      {selectedCustomer.phone}{selectedCustomer.email ? ` · ${selectedCustomer.email}` : ''}
                    </p>
                  </div>
                  <Button size="sm" variant="ghost" className="h-7 text-xs" onClick={() => setSelectedCustomer(null)}>Đổi khách</Button>
                </div>
              ) : newCustomerOpen ? (
                <div className="space-y-2">
                  <div className="grid grid-cols-2 gap-2">
                    <div>
                      <label htmlFor="f-bookings-nc-name" className="block text-xs font-medium mb-1">Họ tên *</label>
                      <Input id="f-bookings-nc-name" maxLength={255} value={newCustomer.fullName} onChange={e => setNewCustomer(c => ({ ...c, fullName: e.target.value }))} className={newCustomerErrors.fullName ? 'border-rose-500' : ''} />
                      {newCustomerErrors.fullName && <p className="text-xs text-rose-600 mt-1">{newCustomerErrors.fullName}</p>}
                    </div>
                    <div>
                      <label htmlFor="f-bookings-nc-phone" className="block text-xs font-medium mb-1">Số điện thoại *</label>
                      <Input id="f-bookings-nc-phone" type="tel" value={newCustomer.phone} onChange={e => setNewCustomer(c => ({ ...c, phone: e.target.value }))} className={newCustomerErrors.phone ? 'border-rose-500' : ''} />
                      {newCustomerErrors.phone && <p className="text-xs text-rose-600 mt-1">{newCustomerErrors.phone}</p>}
                    </div>
                  </div>
                  <div>
                    <label htmlFor="f-bookings-nc-email" className="block text-xs font-medium mb-1">Email</label>
                    <Input id="f-bookings-nc-email" type="email" maxLength={255} placeholder="Không bắt buộc" value={newCustomer.email} onChange={e => setNewCustomer(c => ({ ...c, email: e.target.value }))} className={newCustomerErrors.email ? 'border-rose-500' : ''} />
                    {newCustomerErrors.email && <p className="text-xs text-rose-600 mt-1">{newCustomerErrors.email}</p>}
                  </div>
                  <div className="flex justify-end gap-2">
                    <Button size="sm" variant="ghost" onClick={() => setNewCustomerOpen(false)} disabled={creatingCustomer}>Quay lại tìm</Button>
                    <Button size="sm" onClick={() => void createCustomer()} isLoading={creatingCustomer}>Tạo khách hàng</Button>
                  </div>
                </div>
              ) : (
                <div className="space-y-2">
                  <div className="flex gap-2">
                    <Input
                      aria-label="Tìm khách theo tên hoặc số điện thoại"
                      placeholder="Tên hoặc số điện thoại khách"
                      value={customerQuery}
                      maxLength={100}
                      onChange={e => setCustomerQuery(e.target.value)}
                      onKeyDown={e => { if (e.key === 'Enter') { e.preventDefault(); void searchCustomers(); } }}
                    />
                    <Button variant="outline" onClick={() => void searchCustomers()} isLoading={customerSearching} className="shrink-0">Tìm</Button>
                  </div>
                  {customerSearchError && <p className="text-xs text-rose-600" role="alert">{customerSearchError}</p>}
                  {customerResults && (
                    customerResults.length === 0 ? (
                      <p className="text-xs text-muted-foreground">Không tìm thấy khách hàng phù hợp.</p>
                    ) : (
                      <div className="space-y-1">
                        <p className="text-xs text-muted-foreground">
                          {customerTotal} kết quả
                          {customerTotal > customerResults.length ? ` (hiển thị ${customerResults.length} đầu tiên, hãy nhập cụ thể hơn)` : ''}.
                          {' '}Chọn đúng khách:
                        </p>
                        <ul className="max-h-48 overflow-y-auto divide-y rounded-md border">
                          {customerResults.map(c => (
                            <li key={c.id}>
                              <button
                                type="button"
                                onClick={() => pickCustomer(c)}
                                className="w-full text-left px-3 py-2 text-sm hover:bg-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                              >
                                <span className="font-medium">{c.fullName}</span>
                                <span className="text-xs text-muted-foreground"> · {c.phone}{c.email ? ` · ${c.email}` : ''}</span>
                              </button>
                            </li>
                          ))}
                        </ul>
                      </div>
                    )
                  )}
                  <Button size="sm" variant="ghost" className="h-7 text-xs gap-1" onClick={openNewCustomer}>
                    <UserPlus className="w-3 h-3" aria-hidden="true" /> Khách mới
                  </Button>
                </div>
              )}
              {errors.customer && <p className="text-xs text-rose-600" role="alert">{errors.customer}</p>}
            </fieldset>
          )}

          <div className="grid grid-cols-2 gap-4 py-2">
            <div className="col-span-2 sm:col-span-1">
              <label htmlFor="f-bookings-pickupAddress" className="block text-xs font-medium mb-1">Điểm đón *</label>
              <Input id="f-bookings-pickupAddress" maxLength={2000} value={form.pickupAddress} onChange={e => setForm(f => ({ ...f, pickupAddress: e.target.value }))} {...fieldProps('pickupAddress')} />
              {fieldError('pickupAddress')}
            </div>
            <div className="col-span-2 sm:col-span-1">
              <label htmlFor="f-bookings-destination" className="block text-xs font-medium mb-1">Điểm đến *</label>
              <Input id="f-bookings-destination" maxLength={2000} value={form.destination} onChange={e => setForm(f => ({ ...f, destination: e.target.value }))} {...fieldProps('destination')} />
              {fieldError('destination')}
            </div>
            <div>
              <label htmlFor="f-bookings-departureTime" className="block text-xs font-medium mb-1">
                Giờ khởi hành * <span className="text-muted-foreground font-normal">(giờ VN)</span>
              </label>
              <Input id="f-bookings-departureTime" type="datetime-local" value={form.departureTime} onChange={e => setForm(f => ({ ...f, departureTime: e.target.value }))} {...fieldProps('departureTime')} />
              {fieldError('departureTime')}
            </div>
            <div>
              <label htmlFor="f-bookings-returnTime" className="block text-xs font-medium mb-1">
                Giờ về <span className="text-muted-foreground font-normal">(giờ VN, nếu có)</span>
              </label>
              <Input id="f-bookings-returnTime" type="datetime-local" value={form.returnTime} onChange={e => setForm(f => ({ ...f, returnTime: e.target.value }))} {...fieldProps('returnTime')} />
              {fieldError('returnTime')}
            </div>
            <div>
              <label htmlFor="f-bookings-passengerCount" className="block text-xs font-medium mb-1">Số hành khách *</label>
              <Input id="f-bookings-passengerCount" type="number" min={1} step={1} value={form.passengerCount} onChange={e => setForm(f => ({ ...f, passengerCount: e.target.value }))} {...fieldProps('passengerCount')} />
              {fieldError('passengerCount')}
            </div>
            <div>
              <label htmlFor="f-bookings-requestedSeatCapacity" className="block text-xs font-medium mb-1">Số chỗ yêu cầu *</label>
              <Input id="f-bookings-requestedSeatCapacity" type="number" min={1} step={1} value={form.requestedSeatCapacity} onChange={e => setForm(f => ({ ...f, requestedSeatCapacity: e.target.value }))} {...fieldProps('requestedSeatCapacity')} />
              {fieldError('requestedSeatCapacity')}
            </div>
            <div>
              <label htmlFor="f-bookings-quotedPrice" className="block text-xs font-medium mb-1">Giá báo (₫)</label>
              <Input id="f-bookings-quotedPrice" inputMode="decimal" placeholder="Chưa báo giá" value={form.quotedPrice} onChange={e => setForm(f => ({ ...f, quotedPrice: e.target.value }))} {...fieldProps('quotedPrice')} />
              {fieldError('quotedPrice')}
            </div>
            <div>
              <label htmlFor="f-bookings-confirmedPrice" className="block text-xs font-medium mb-1">Giá xác nhận (₫)</label>
              <Input id="f-bookings-confirmedPrice" inputMode="decimal" placeholder="Chưa xác nhận" value={form.confirmedPrice} onChange={e => setForm(f => ({ ...f, confirmedPrice: e.target.value }))} {...fieldProps('confirmedPrice')} />
              {fieldError('confirmedPrice')}
            </div>
            <div className="col-span-2">
              <label htmlFor="f-bookings-notes" className="block text-xs font-medium mb-1">Ghi chú</label>
              <Textarea id="f-bookings-notes" rows={2} maxLength={5000} value={form.notes} onChange={e => setForm(f => ({ ...f, notes: e.target.value }))} {...fieldProps('notes')} />
              {fieldError('notes')}
            </div>
            <p className="col-span-2 text-xs text-muted-foreground">
              {editing
                ? 'Chỉ các trường thay đổi được gửi đi. Xóa giờ về, giá hoặc ghi chú để bỏ giá trị đó. Đổi giờ có thể bị từ chối nếu làm trùng lịch các chuyến đã phân.'
                : `Máy chủ tự đặt trạng thái ban đầu (${INITIAL_STATUS}). Giá chỉ được lưu khi bạn nhập; hệ thống không tự tính giá.`}
            </p>
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={() => setFormOpen(false)} disabled={isSaving}>Hủy</Button>
            <Button onClick={() => void handleSave()} isLoading={isSaving}>{editing ? 'Lưu thay đổi' : 'Tạo đơn'}</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      {/* Detail dialog */}
      <Dialog open={detailOpen} onOpenChange={setDetailOpen}>
        <DialogContent className="max-w-lg max-h-[90vh] overflow-y-auto">
          <DialogHeader><DialogTitle>Chi tiết đơn {detail ? `#${shortId(detail.id)}` : ''}</DialogTitle></DialogHeader>
          {detail && (
            <div className="space-y-3 text-sm">
              {detailLoading && <p className="text-xs text-muted-foreground" role="status">Đang tải dữ liệu mới nhất...</p>}
              {detailError && <ErrorState variant="inline" title="Không làm mới được đơn" message={detailError} onRetry={() => void openDetail(detail)} />}
              <div className="flex items-center gap-2 flex-wrap">
                <BookingStatusBadge status={detail.status} />
                <span className="text-xs text-muted-foreground">Tạo {formatDateTime(detail.createdAt)} · Cập nhật {formatDateTime(detail.updatedAt)}</span>
              </div>
              <dl className="grid grid-cols-2 gap-2">
                {([
                  ['Khách hàng', detail.customerName ?? '—'],
                  ['SĐT', detail.customerPhone ?? '—'],
                  ['Email', detail.customerEmail ?? '—'],
                  ['ID đơn', detail.id],
                  ['Điểm đón', detail.pickupAddress],
                  ['Điểm đến', detail.destination],
                  ['Khởi hành', formatDateTime(detail.departureTime)],
                  ['Giờ về', formatDateTime(detail.returnTime)],
                  ['Số khách', `${detail.passengerCount} người`],
                  ['Số chỗ yêu cầu', `${detail.requestedSeatCapacity} chỗ`],
                  ['Giá báo', priceText(detail.quotedPrice)],
                  ['Giá xác nhận', priceText(detail.confirmedPrice)],
                ] as const).map(([label, value]) => (
                  <div key={label} className="p-2 rounded-lg bg-muted/40 min-w-0">
                    <dt className="text-xs text-muted-foreground">{label}</dt>
                    <dd className="font-medium text-foreground break-words">{value}</dd>
                  </div>
                ))}
              </dl>
              <div className="p-2 rounded-lg bg-muted/40">
                <p className="text-xs text-muted-foreground">Ghi chú</p>
                <p className="text-sm whitespace-pre-wrap break-words">{detail.notes ?? '—'}</p>
              </div>
              <div>
                <p className="text-xs font-medium mb-1 flex items-center gap-1">
                  <Bus className="w-3.5 h-3.5" aria-hidden="true" /> Chuyến đi của đơn
                </p>
                {tripsError ? (
                  <ErrorState variant="inline" title="Không tải được chuyến đi" message={tripsError} onRetry={() => void openDetail(detail)} />
                ) : trips === null ? (
                  <p className="text-xs text-muted-foreground" role="status">Đang tải...</p>
                ) : trips.length === 0 ? (
                  <p className="text-xs text-muted-foreground">Chưa có chuyến nào được phân cho đơn này.</p>
                ) : (
                  <ul className="divide-y rounded-md border text-xs">
                    {trips.map(t => (
                      <li key={t.id} className="px-3 py-2 flex flex-wrap gap-x-3 gap-y-1">
                        <span className="font-mono" title={t.id}>#{shortId(t.id)}</span>
                        <span>Xe: {t.plate ?? '—'}</span>
                        <span>Tài xế: {t.driver ?? '—'}</span>
                        <span className="font-mono">{t.status}</span>
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            </div>
          )}
          <DialogFooter>
            <Button variant="outline" onClick={() => setDetailOpen(false)}>Đóng</Button>
            <Button onClick={() => { setDetailOpen(false); if (detail) openEdit(detail); }} disabled={!detail}>Sửa đơn</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      {/* Status dialog */}
      <Dialog open={!!statusTarget} onOpenChange={open => { if (!open && !statusSaving) setStatusTarget(null); }}>
        <DialogContent className="max-w-sm">
          <DialogHeader>
            <DialogTitle className="flex items-center gap-2">
              <ToggleRight className="w-5 h-5" aria-hidden="true" /> Đổi trạng thái đơn
            </DialogTitle>
          </DialogHeader>
          {statusTarget && (
            <div className="space-y-3">
              <p className="text-sm text-muted-foreground">
                Đơn <span className="font-mono font-semibold text-foreground">#{shortId(statusTarget.id)}</span>, hiện tại:{' '}
                <BookingStatusBadge status={statusTarget.status} showIcon={false} />
              </p>
              <div>
                <label htmlFor="f-bookings-new-status" className="block text-xs font-medium mb-1">Trạng thái mới *</label>
                <Input
                  id="f-bookings-new-status"
                  list="booking-status-options"
                  maxLength={20}
                  value={statusValue}
                  onChange={e => { setStatusValue(e.target.value); setStatusError(null); }}
                  className={statusError ? 'border-rose-500' : ''}
                />
                <p className="text-xs text-muted-foreground mt-1">
                  Danh sách và luồng trạng thái đơn chưa được nghiệp vụ chốt (D-10); gợi ý lấy từ dữ liệu hiện có.
                  Đổi trạng thái không tự thay đổi các chuyến đi đã phân.
                </p>
                {statusError && <p className="text-xs text-rose-600 mt-1" role="alert">{statusError}</p>}
              </div>
            </div>
          )}
          <DialogFooter>
            <Button variant="outline" onClick={() => setStatusTarget(null)} disabled={statusSaving}>Hủy</Button>
            <Button onClick={() => void handleStatusSave()} isLoading={statusSaving}>Xác nhận</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      <datalist id="booking-status-options">
        {knownStatuses.map(s => <option key={s} value={s} />)}
      </datalist>
    </div>
  );
};
