import React, { useCallback, useEffect, useMemo, useState } from 'react';
import {
  CalendarDays, Bus, UserCheck, RefreshCw, Plus, Search, Eye, Edit2, ToggleRight,
  AlertTriangle, Check, Link2, Unlink, ArrowRight,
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
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from '@/components/ui/dialog';
import { Select } from '@/components/ui/select';
import { formatDateTime, cn, businessInputToIso, isoToBusinessInput } from '@/lib/utils';
import { ApiError, getErrorMessage } from '@/lib/api-client';
import type { Booking, Trip } from '@/types';
import {
  scheduleService, NON_OCCUPYING_SCHEDULE_STATUS,
  type ScheduleRecord, type ScheduleUpdateInput,
} from '@/services/schedules';
import { tripService } from '@/services/trips';
import { bookingService } from '@/services/bookings';
import { vehicleService } from '@/services/vehicles';
import { driverService } from '@/services/drivers';

const PAGE_SIZE = 20;
const PICKER_LIMIT = 10;
const OPTION_LIMIT = 1000; // API maximum page size
const STATUS_MAX = 20;     // backend: 1–20 characters, free text

type Option = { id: string; label: string };

type FormState = {
  vehicleId: string;
  driverId: string;
  start: string; // datetime-local, Asia/Ho_Chi_Minh wall time
  end: string;
  status: string;
  includeDeadhead: boolean;
};
type FormErrors = Partial<Record<keyof FormState | 'tripId' | 'bookingId', string>>;
const emptyForm: FormState = { vehicleId: '', driverId: '', start: '', end: '', status: '', includeDeadhead: false };

const shortId = (id: string) => id.slice(0, 8);
const isCancelled = (status: string) => status.trim().toUpperCase() === NON_OCCUPYING_SCHEDULE_STATUS;

const StatusBadge: React.FC<{ status: string }> = ({ status }) => (
  <span className={cn(
    'inline-flex items-center px-2 py-1 rounded-full text-xs font-medium border break-all',
    isCancelled(status) ? 'bg-muted border-border text-muted-foreground line-through' : 'bg-blue-50 dark:bg-blue-950/40 border-blue-200 text-blue-700 dark:text-blue-300',
  )}>
    {status}
  </span>
);

const bookingSummary = (b: Booking) =>
  `${b.customerName ?? 'Chưa có tên khách'} · ${b.pickupAddress} → ${b.destination}`;
const tripSummary = (t: Trip) =>
  `${t.vehiclePlate ?? '—'} · ${t.driverName ?? '—'} · ${t.status}`;

/** Search-then-pick list. Nothing is ever selected automatically. */
function LinkPicker<T extends { id: string }>(props: {
  label: string;
  placeholder: string;
  search: (q: string) => Promise<{ items: T[]; total: number }>;
  render: (item: T) => React.ReactNode;
  onPick: (item: T) => void;
  onCancel: () => void;
}) {
  const [query, setQuery] = useState('');
  const [results, setResults] = useState<T[] | null>(null);
  const [total, setTotal] = useState(0);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const run = async () => {
    const q = query.trim();
    if (!q) { setError('Nhập từ khóa để tìm'); return; }
    setBusy(true);
    setError(null);
    try {
      const r = await props.search(q);
      setResults(r.items);
      setTotal(r.total);
    } catch (err: unknown) {
      setResults(null);
      setError(getErrorMessage(err, 'Không tìm được dữ liệu'));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-2">
      <div className="flex gap-2">
        <Input
          aria-label={props.label}
          placeholder={props.placeholder}
          value={query}
          maxLength={100}
          onChange={e => setQuery(e.target.value)}
          onKeyDown={e => { if (e.key === 'Enter') { e.preventDefault(); void run(); } }}
        />
        <Button variant="outline" onClick={() => void run()} isLoading={busy} className="shrink-0">Tìm</Button>
        <Button variant="ghost" onClick={props.onCancel} className="shrink-0">Hủy</Button>
      </div>
      {error && <p className="text-xs text-rose-600" role="alert">{error}</p>}
      {results && (results.length === 0 ? (
        <p className="text-xs text-muted-foreground">Không tìm thấy kết quả phù hợp.</p>
      ) : (
        <div className="space-y-1">
          <p className="text-xs text-muted-foreground">
            {total} kết quả{total > results.length ? ` (hiển thị ${results.length} đầu tiên, hãy nhập cụ thể hơn)` : ''}. Chọn đúng mục:
          </p>
          <ul className="max-h-48 overflow-y-auto divide-y rounded-md border">
            {results.map(item => (
              <li key={item.id}>
                <button type="button" onClick={() => props.onPick(item)}
                  className="w-full text-left px-3 py-2 text-sm hover:bg-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring">
                  {props.render(item)}
                </button>
              </li>
            ))}
          </ul>
        </div>
      ))}
    </div>
  );
}

export const SchedulePage: React.FC = () => {
  // Route is ADMIN/STAFF only; backend: view and manage are ADMIN/STAFF,
  // DRIVER/CUSTOMER get 403. There is no DELETE endpoint.
  const { toast } = useToast();

  const [items, setItems] = useState<ScheduleRecord[]>([]);
  const [total, setTotal] = useState(0);
  const [isLoading, setIsLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [kpi, setKpi] = useState<{ all: number | null; cancelled: number | null }>({ all: null, cancelled: null });
  const [seenStatuses, setSeenStatuses] = useState<string[]>([]);

  const [search, setSearch] = useState('');
  const [debouncedSearch, setDebouncedSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [debouncedStatus, setDebouncedStatus] = useState('');
  const [vehicleFilter, setVehicleFilter] = useState('');
  const [driverFilter, setDriverFilter] = useState('');
  const [page, setPage] = useState(0);

  const [vehicleOptions, setVehicleOptions] = useState<Option[] | null>(null);
  const [driverOptions, setDriverOptions] = useState<Option[] | null>(null);
  const [optionsError, setOptionsError] = useState<string | null>(null);

  // Create / edit
  const [formOpen, setFormOpen] = useState(false);
  const [editing, setEditing] = useState<ScheduleRecord | null>(null);
  const [form, setForm] = useState<FormState>(emptyForm);
  const [errors, setErrors] = useState<FormErrors>({});
  const [isSaving, setIsSaving] = useState(false);
  // Links: undefined = unchanged/loading, null = no link.
  const [linkTrip, setLinkTrip] = useState<{ id: string; trip: Trip | null } | null>(null);
  const [linkBooking, setLinkBooking] = useState<{ id: string; booking: Booking | null } | null>(null);
  const [tripPickerOpen, setTripPickerOpen] = useState(false);
  const [bookingPickerOpen, setBookingPickerOpen] = useState(false);

  // Detail
  const [detailOpen, setDetailOpen] = useState(false);
  const [detail, setDetail] = useState<ScheduleRecord | null>(null);
  const [detailTrip, setDetailTrip] = useState<Trip | null>(null);
  const [detailBooking, setDetailBooking] = useState<Booking | null>(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [detailErrors, setDetailErrors] = useState<string[]>([]);

  // Status
  const [statusTarget, setStatusTarget] = useState<ScheduleRecord | null>(null);
  const [statusValue, setStatusValue] = useState('');
  const [statusError, setStatusError] = useState<string | null>(null);
  const [statusSaving, setStatusSaving] = useState(false);

  useEffect(() => {
    const id = window.setTimeout(() => {
      setDebouncedSearch(search.trim());
      setDebouncedStatus(statusFilter.trim());
    }, 300);
    return () => window.clearTimeout(id);
  }, [search, statusFilter]);

  useEffect(() => { setPage(0); }, [debouncedSearch, debouncedStatus, vehicleFilter, driverFilter]);

  const loadData = useCallback(async () => {
    setIsLoading(true);
    setLoadError(null);
    try {
      const r = await scheduleService.list({
        search: debouncedSearch || undefined,
        status: debouncedStatus || undefined,
        vehicleId: vehicleFilter || undefined,
        driverId: driverFilter || undefined,
        skip: page * PAGE_SIZE,
        limit: PAGE_SIZE,
      });
      setItems(r.items);
      setTotal(r.total);
      // Status suggestions come only from values seen in real data.
      setSeenStatuses(prev => Array.from(new Set([...prev, ...r.items.map(s => s.status)])).sort());
    } catch (err: unknown) {
      setLoadError(getErrorMessage(err, 'Không thể tải danh sách lịch từ máy chủ'));
    } finally {
      setIsLoading(false);
    }
  }, [debouncedSearch, debouncedStatus, vehicleFilter, driverFilter, page]);

  // KPI: API totals only (all schedules, and CANCELLED — the only status the backend interprets).
  const loadKpi = useCallback(async () => {
    const totalOf = (status?: string) =>
      scheduleService.list({ status, limit: 1 }).then(r => r.total).catch(() => null);
    const [all, cancelled] = await Promise.all([totalOf(), totalOf(NON_OCCUPYING_SCHEDULE_STATUS)]);
    setKpi({ all, cancelled });
  }, []);

  const loadOptions = useCallback(async () => {
    setOptionsError(null);
    const [vehicles, drivers] = await Promise.allSettled([
      vehicleService.getVehicles({ limit: OPTION_LIMIT }),
      driverService.getDrivers({ limit: OPTION_LIMIT }),
    ]);
    if (vehicles.status === 'fulfilled') {
      setVehicleOptions(vehicles.value.items.map(v => ({ id: v.id, label: `${v.licensePlate} · ${v.seatCapacity} chỗ · ${v.status}` })));
    }
    if (drivers.status === 'fulfilled') {
      setDriverOptions(drivers.value.items.map(d => ({ id: d.id, label: `${d.fullName ?? 'Chưa có họ tên'} · ${d.licenseNumber} · ${d.status}` })));
    }
    const failed = [vehicles, drivers].find(r => r.status === 'rejected') as PromiseRejectedResult | undefined;
    if (failed) setOptionsError(getErrorMessage(failed.reason, 'Không tải được danh sách xe hoặc tài xế'));
  }, []);

  useEffect(() => { void loadData(); }, [loadData]);
  useEffect(() => { void loadKpi(); }, [loadKpi]);
  useEffect(() => { void loadOptions(); }, [loadOptions]);

  const refreshAll = () => {
    void loadData();
    void loadKpi();
  };

  const kpiText = (v: number | null) => (v === null ? '—' : `${v} lịch`);
  const occupying = kpi.all !== null && kpi.cancelled !== null ? kpi.all - kpi.cancelled : null;

  // ---------- Create / edit ----------

  const openCreate = () => {
    setEditing(null);
    setForm(emptyForm);
    setErrors({});
    setLinkTrip(null);
    setLinkBooking(null);
    setTripPickerOpen(false);
    setBookingPickerOpen(false);
    setFormOpen(true);
    if (!vehicleOptions || !driverOptions) void loadOptions();
  };

  const loadLinks = (tripId: string | null, bookingId: string | null) => {
    setLinkTrip(tripId ? { id: tripId, trip: null } : null);
    setLinkBooking(bookingId ? { id: bookingId, booking: null } : null);
    if (tripId) tripService.getTrip(tripId).then(trip => setLinkTrip(cur => (cur?.id === tripId ? { id: tripId, trip } : cur))).catch(() => undefined);
    if (bookingId) bookingService.getBooking(bookingId).then(booking => setLinkBooking(cur => (cur?.id === bookingId ? { id: bookingId, booking } : cur))).catch(() => undefined);
  };

  const openEdit = (s: ScheduleRecord) => {
    setEditing(s);
    setForm({
      vehicleId: s.vehicleId,
      driverId: s.driverId,
      start: isoToBusinessInput(s.startTime),
      end: isoToBusinessInput(s.endTime),
      status: s.status,
      includeDeadhead: s.includeDeadhead,
    });
    setErrors({});
    setTripPickerOpen(false);
    setBookingPickerOpen(false);
    loadLinks(s.tripId, s.bookingId);
    setFormOpen(true);
    if (!vehicleOptions || !driverOptions) void loadOptions();
  };

  const validate = (): boolean => {
    const e: FormErrors = {};
    if (!form.vehicleId) e.vehicleId = 'Chọn xe';
    if (!form.driverId) e.driverId = 'Chọn tài xế';
    const start = form.start ? businessInputToIso(form.start) : null;
    const end = form.end ? businessInputToIso(form.end) : null;
    if (!form.start) e.start = 'Nhập giờ bắt đầu';
    else if (!start) e.start = 'Thời gian không hợp lệ';
    if (!form.end) e.end = 'Nhập giờ kết thúc';
    else if (!end) e.end = 'Thời gian không hợp lệ';
    // Same rule as the backend: end_time must be later than start_time.
    if (start && end && end <= start) e.end = 'Giờ kết thúc phải sau giờ bắt đầu';
    if (!editing) {
      const st = form.status.trim();
      if (!st) e.status = 'Nhập trạng thái';
      else if (st.length > STATUS_MAX) e.status = `Tối đa ${STATUS_MAX} ký tự`;
    }
    setErrors(e);
    return Object.keys(e).length === 0;
  };

  const applyServerErrors = (err: unknown) => {
    if (!(err instanceof ApiError) || !err.isValidationError) return;
    const map: Record<string, keyof FormErrors> = {
      vehicleId: 'vehicleId', driverId: 'driverId', tripId: 'tripId', bookingId: 'bookingId',
      startTime: 'start', endTime: 'end', status: 'status', includeDeadhead: 'includeDeadhead',
    };
    const next: FormErrors = {};
    Object.entries(map).forEach(([api, field]) => { if (err.fieldErrors[api]) next[field] = err.fieldErrors[api]; });
    if (Object.keys(next).length > 0) setErrors(next);
  };

  // Only fields that differ from the loaded schedule are sent.
  const buildChanges = (s: ScheduleRecord): ScheduleUpdateInput => {
    const c: ScheduleUpdateInput = {};
    if (form.vehicleId !== s.vehicleId) c.vehicleId = form.vehicleId;
    if (form.driverId !== s.driverId) c.driverId = form.driverId;
    if (form.start !== isoToBusinessInput(s.startTime)) c.startTime = businessInputToIso(form.start) ?? undefined;
    if (form.end !== isoToBusinessInput(s.endTime)) c.endTime = businessInputToIso(form.end) ?? undefined;
    if (form.includeDeadhead !== s.includeDeadhead) c.includeDeadhead = form.includeDeadhead;
    const tripId = linkTrip?.id ?? null;
    if (tripId !== s.tripId) c.tripId = tripId;
    const bookingId = linkBooking?.id ?? null;
    if (bookingId !== s.bookingId) c.bookingId = bookingId;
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
        const updated = await scheduleService.update(editing.id, changes);
        setItems(list => list.map(x => (x.id === updated.id ? updated : x)));
        toast('success', `Đã cập nhật lịch #${shortId(updated.id)}`);
      } else {
        const created = await scheduleService.create({
          vehicleId: form.vehicleId,
          driverId: form.driverId,
          tripId: linkTrip?.id ?? null,
          bookingId: linkBooking?.id ?? null,
          startTime: businessInputToIso(form.start) as string,
          endTime: businessInputToIso(form.end) as string,
          status: form.status.trim(),
          includeDeadhead: form.includeDeadhead,
        });
        toast('success', `Đã tạo lịch #${shortId(created.id)}`);
        void loadData();
        void loadKpi();
      }
      setFormOpen(false);
    } catch (err: unknown) {
      applyServerErrors(err);
      toast('error', getErrorMessage(err, 'Lỗi khi lưu lịch'));
    } finally {
      setIsSaving(false);
    }
  };

  // ---------- Detail ----------

  const openDetail = async (s: ScheduleRecord) => {
    setDetail(s);
    setDetailTrip(null);
    setDetailBooking(null);
    setDetailErrors([]);
    setDetailOpen(true);
    setDetailLoading(true);
    const fresh = await scheduleService.get(s.id).then(
      v => ({ ok: true as const, v }), e => ({ ok: false as const, e }),
    );
    const current = fresh.ok ? fresh.v : s;
    const problems: string[] = [];
    if (fresh.ok) {
      setDetail(fresh.v);
      setItems(list => list.map(x => (x.id === fresh.v.id ? fresh.v : x)));
    } else problems.push(getErrorMessage(fresh.e, 'Không tải được lịch mới nhất'));
    const [trip, booking] = await Promise.allSettled([
      current.tripId ? tripService.getTrip(current.tripId) : Promise.resolve(null),
      current.bookingId ? bookingService.getBooking(current.bookingId) : Promise.resolve(null),
    ]);
    if (trip.status === 'fulfilled') setDetailTrip(trip.value);
    else problems.push(getErrorMessage(trip.reason, 'Không tải được chuyến liên kết'));
    if (booking.status === 'fulfilled') setDetailBooking(booking.value);
    else problems.push(getErrorMessage(booking.reason, 'Không tải được đơn đặt xe liên kết'));
    setDetailErrors(problems);
    setDetailLoading(false);
  };

  // ---------- Status ----------

  const openStatus = (s: ScheduleRecord) => {
    setStatusTarget(s);
    setStatusValue('');
    setStatusError(null);
  };

  const handleStatusSave = async () => {
    if (!statusTarget) return;
    const next = statusValue.trim();
    if (!next) { setStatusError('Nhập trạng thái mới'); return; }
    if (next.length > STATUS_MAX) { setStatusError(`Tối đa ${STATUS_MAX} ký tự`); return; }
    if (next === statusTarget.status) { setStatusError('Trạng thái mới trùng với trạng thái hiện tại'); return; }
    setStatusSaving(true);
    try {
      const updated = await scheduleService.updateStatus(statusTarget.id, next);
      setItems(list => list.map(x => (x.id === updated.id ? updated : x)));
      setSeenStatuses(prev => Array.from(new Set([...prev, updated.status])).sort());
      toast('success', `Lịch #${shortId(updated.id)}: ${updated.status}`);
      setStatusTarget(null);
      void loadKpi();
      if (debouncedStatus) void loadData();
    } catch (err: unknown) {
      if (err instanceof ApiError && err.isValidationError && err.fieldErrors.status) setStatusError(err.fieldErrors.status);
      else setStatusError(getErrorMessage(err, 'Không thể cập nhật trạng thái lịch'));
    } finally {
      setStatusSaving(false);
    }
  };

  // ---------- Render helpers ----------

  const statusSuggestions = useMemo(
    () => Array.from(new Set([...seenStatuses, NON_OCCUPYING_SCHEDULE_STATUS])).sort(),
    [seenStatuses],
  );
  const hasFilters = Boolean(debouncedSearch || debouncedStatus || vehicleFilter || driverFilter);

  const fieldProps = (id: keyof FormErrors) => ({
    'aria-invalid': errors[id] ? true : undefined,
    'aria-describedby': errors[id] ? `f-sched-${id}-error` : undefined,
    className: errors[id] ? 'border-rose-500' : '',
  });
  const fieldError = (id: keyof FormErrors) =>
    errors[id] ? <p id={`f-sched-${id}-error`} className="text-xs text-rose-600 mt-1" role="alert">{errors[id]}</p> : null;

  const optionsFor = (options: Option[] | null, currentId: string) => {
    if (!options) return null;
    // Keep the current value selectable even if it is not in the loaded list.
    if (currentId && !options.some(o => o.id === currentId)) return [{ id: currentId, label: `#${shortId(currentId)}` }, ...options];
    return options;
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold tracking-tight flex items-center gap-2">
            <CalendarDays className="w-5 h-5 text-primary" aria-hidden="true" /> Lịch điều hành
          </h1>
          <p className="text-xs text-muted-foreground mt-0.5">Lịch chiếm dụng xe và tài xế · Giờ theo Asia/Ho_Chi_Minh</p>
        </div>
        <div className="flex items-center gap-2">
          <Button variant="outline" size="sm" onClick={refreshAll} disabled={isLoading} className="gap-1.5 h-9 text-xs">
            <RefreshCw className={cn('w-3.5 h-3.5', isLoading && 'animate-spin')} aria-hidden="true" />
            Làm mới
          </Button>
          <Button onClick={openCreate} className="gap-2 shrink-0 h-9">
            <Plus className="w-4 h-4" aria-hidden="true" /> Tạo lịch
          </Button>
        </div>
      </div>

      {/* Honest notice about what the server checks */}
      <div className="flex gap-2 rounded-lg border border-amber-300 bg-amber-50 dark:bg-amber-950/30 px-3 py-2 text-xs text-amber-900 dark:text-amber-200" role="note">
        <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" aria-hidden="true" />
        <p>
          Máy chủ tự động kiểm tra xung đột thời gian giữa lịch điều hành và chuyến xe khi tạo, chỉnh sửa hoặc kích hoạt lại lịch.
          Nếu phát hiện trùng xe hoặc tài xế trong cùng khoảng thời gian, hệ thống sẽ từ chối thao tác.
        </p>
      </div>

      {/* KPI: API totals */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <StatCard title="Tổng lịch" value={kpiText(kpi.all)} icon={CalendarDays} variant="primary" />
        <StatCard title={`Khác ${NON_OCCUPYING_SCHEDULE_STATUS} (chặn tạo chuyến)`} value={kpiText(occupying)} icon={CalendarDays} />
        <StatCard title={NON_OCCUPYING_SCHEDULE_STATUS} value={kpiText(kpi.cancelled)} icon={CalendarDays} />
      </div>

      {/* Filters */}
      <Card>
        <CardContent className="p-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <div className="relative sm:col-span-2 lg:col-span-1">
            <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-muted-foreground" aria-hidden="true" />
            <Input
              type="search"
              aria-label="Tìm lịch theo biển số, tên hoặc SĐT tài xế, điểm đón hoặc điểm đến của đơn"
              placeholder="Biển số, tài xế (tên, SĐT), điểm đón/đến..."
              value={search}
              maxLength={100}
              onChange={e => setSearch(e.target.value)}
              className="pl-9"
            />
          </div>
          <Input
            aria-label="Lọc theo trạng thái (khớp chính xác, không phân biệt hoa thường)"
            placeholder="Trạng thái (khớp chính xác)"
            list="schedule-status-options"
            value={statusFilter}
            maxLength={STATUS_MAX}
            onChange={e => setStatusFilter(e.target.value)}
          />
          <Select aria-label="Lọc theo xe" value={vehicleFilter} onChange={e => setVehicleFilter(e.target.value)} disabled={!vehicleOptions}>
            <option value="">Tất cả xe</option>
            {vehicleOptions?.map(o => <option key={o.id} value={o.id}>{o.label}</option>)}
          </Select>
          <Select aria-label="Lọc theo tài xế" value={driverFilter} onChange={e => setDriverFilter(e.target.value)} disabled={!driverOptions}>
            <option value="">Tất cả tài xế</option>
            {driverOptions?.map(o => <option key={o.id} value={o.id}>{o.label}</option>)}
          </Select>
          {optionsError && (
            <div className="sm:col-span-2 lg:col-span-4">
              <ErrorState variant="inline" title="Không tải được danh sách xe/tài xế" message={optionsError} onRetry={() => void loadOptions()} />
            </div>
          )}
        </CardContent>
      </Card>

      {/* List */}
      {isLoading ? (
        <CardGridSkeleton cards={4} className="space-y-3" label="Đang tải lịch điều hành..." />
      ) : loadError ? (
        <ErrorState title="Không tải được danh sách lịch" message={loadError} onRetry={() => void loadData()} />
      ) : items.length === 0 ? (
        <EmptyState
          icon={CalendarDays}
          title={hasFilters ? 'Không có lịch phù hợp bộ lọc' : 'Chưa có lịch nào'}
          description={hasFilters ? 'Thử đổi từ khóa, trạng thái, xe hoặc tài xế.' : 'Tạo lịch bằng cách chọn xe, tài xế và khung giờ.'}
        />
      ) : (
        <ul className="space-y-3" aria-label={`Danh sách lịch, trang ${page + 1}`}>
          {items.map(s => (
            <li key={s.id}>
              <Card className={cn(isCancelled(s.status) && 'opacity-70')}>
                <CardContent className="p-4">
                  <div className="flex flex-col sm:flex-row gap-3">
                    <div className="flex items-start justify-between sm:block sm:w-36 shrink-0 space-y-1">
                      <StatusBadge status={s.status} />
                      <span className="font-mono text-xs text-muted-foreground block" title={`ID lịch: ${s.id}`}>#{shortId(s.id)}</span>
                    </div>
                    <div className="flex-1 space-y-2 min-w-0">
                      <div className="flex flex-wrap items-center gap-3">
                        <span className="flex items-center gap-1 text-sm font-semibold">
                          <Bus className="w-3.5 h-3.5 text-primary" aria-hidden="true" /> {s.vehicleLicensePlate ?? '—'}
                        </span>
                        <span className="flex items-center gap-1 text-sm text-muted-foreground">
                          <UserCheck className="w-3.5 h-3.5" aria-hidden="true" /> {s.driverName ?? '—'}
                        </span>
                      </div>
                      <p className="text-sm">
                        {formatDateTime(s.startTime)} <ArrowRight className="w-3 h-3 inline text-muted-foreground" aria-label="đến" /> {formatDateTime(s.endTime)}
                      </p>
                      <div className="flex flex-wrap gap-4 text-xs text-muted-foreground">
                        <span>Chuyến: {s.tripId ? `#${shortId(s.tripId)}` : '—'}</span>
                        <span>Đơn: {s.bookingId ? `#${shortId(s.bookingId)}` : '—'}</span>
                        <span>Deadhead: {s.includeDeadhead ? 'có' : 'không'}</span>
                      </div>
                    </div>
                    <div className="flex gap-1 flex-wrap justify-end sm:w-52 shrink-0 sm:self-start">
                      <Button size="sm" variant="ghost" className="h-7 text-xs gap-1" onClick={() => void openDetail(s)} aria-label={`Chi tiết lịch ${shortId(s.id)}`}>
                        <Eye className="w-3 h-3" aria-hidden="true" /> Chi tiết
                      </Button>
                      <Button size="sm" variant="outline" className="h-7 text-xs gap-1" onClick={() => openEdit(s)} aria-label={`Sửa lịch ${shortId(s.id)}`}>
                        <Edit2 className="w-3 h-3" aria-hidden="true" /> Sửa
                      </Button>
                      <Button size="sm" variant="outline" className="h-7 text-xs gap-1" onClick={() => openStatus(s)} aria-label={`Đổi trạng thái lịch ${shortId(s.id)}`}>
                        <ToggleRight className="w-3 h-3" aria-hidden="true" /> Trạng thái
                      </Button>
                    </div>
                  </div>
                </CardContent>
              </Card>
            </li>
          ))}
        </ul>
      )}

      {!loadError && (
        <Pagination page={page} pageSize={PAGE_SIZE} total={total} onPageChange={setPage} disabled={isLoading} itemLabel="lịch" />
      )}

      <datalist id="schedule-status-options">
        {statusSuggestions.map(s => <option key={s} value={s} />)}
      </datalist>

      {/* Create / Edit dialog */}
      <Dialog open={formOpen} onOpenChange={open => { if (!isSaving) setFormOpen(open); }}>
        <DialogContent className="max-w-xl max-h-[90vh] overflow-y-auto">
          <DialogHeader>
            <DialogTitle>{editing ? `Sửa lịch #${shortId(editing.id)}` : 'Tạo lịch'}</DialogTitle>
          </DialogHeader>

          {optionsError && <ErrorState variant="inline" title="Không tải được lựa chọn" message={optionsError} onRetry={() => void loadOptions()} />}

          <div className="grid grid-cols-2 gap-4 py-2">
            <div className="col-span-2 sm:col-span-1">
              <label htmlFor="f-sched-vehicleId" className="block text-xs font-medium mb-1">Xe *</label>
              <Select id="f-sched-vehicleId" value={form.vehicleId} onChange={e => setForm(f => ({ ...f, vehicleId: e.target.value }))} disabled={!vehicleOptions} {...fieldProps('vehicleId')}>
                <option value="">{vehicleOptions ? 'Chọn xe' : 'Đang tải...'}</option>
                {optionsFor(vehicleOptions, form.vehicleId)?.map(o => <option key={o.id} value={o.id}>{o.label}</option>)}
              </Select>
              {fieldError('vehicleId')}
            </div>
            <div className="col-span-2 sm:col-span-1">
              <label htmlFor="f-sched-driverId" className="block text-xs font-medium mb-1">Tài xế *</label>
              <Select id="f-sched-driverId" value={form.driverId} onChange={e => setForm(f => ({ ...f, driverId: e.target.value }))} disabled={!driverOptions} {...fieldProps('driverId')}>
                <option value="">{driverOptions ? 'Chọn tài xế' : 'Đang tải...'}</option>
                {optionsFor(driverOptions, form.driverId)?.map(o => <option key={o.id} value={o.id}>{o.label}</option>)}
              </Select>
              {fieldError('driverId')}
            </div>
            <div>
              <label htmlFor="f-sched-start" className="block text-xs font-medium mb-1">Bắt đầu * <span className="text-muted-foreground font-normal">(giờ VN)</span></label>
              <Input id="f-sched-start" type="datetime-local" value={form.start} onChange={e => setForm(f => ({ ...f, start: e.target.value }))} {...fieldProps('start')} />
              {fieldError('start')}
            </div>
            <div>
              <label htmlFor="f-sched-end" className="block text-xs font-medium mb-1">Kết thúc * <span className="text-muted-foreground font-normal">(giờ VN)</span></label>
              <Input id="f-sched-end" type="datetime-local" value={form.end} onChange={e => setForm(f => ({ ...f, end: e.target.value }))} {...fieldProps('end')} />
              {fieldError('end')}
            </div>
            {!editing && (
              <div className="col-span-2">
                <label htmlFor="f-sched-status" className="block text-xs font-medium mb-1">Trạng thái * <span className="text-muted-foreground font-normal">(tự nhập, tối đa {STATUS_MAX} ký tự)</span></label>
                <Input id="f-sched-status" list="schedule-status-options" value={form.status} maxLength={STATUS_MAX}
                  placeholder="Chưa có danh sách trạng thái chuẩn" onChange={e => setForm(f => ({ ...f, status: e.target.value }))} {...fieldProps('status')} />
                {fieldError('status')}
              </div>
            )}
            <label className="col-span-2 flex items-center gap-2 text-sm">
              <input type="checkbox" checked={form.includeDeadhead} onChange={e => setForm(f => ({ ...f, includeDeadhead: e.target.checked }))} />
              Bao gồm chạy rỗng (deadhead)
            </label>
          </div>

          {/* Optional links */}
          <fieldset className="space-y-2 rounded-lg border p-3">
            <legend className="text-xs font-medium px-1">Chuyến liên kết (tùy chọn)</legend>
            {tripPickerOpen ? (
              <LinkPicker<Trip>
                label="Tìm chuyến"
                placeholder="Điểm đón/đến, biển số, tài xế"
                search={q => tripService.getTrips({ search: q, limit: PICKER_LIMIT })}
                render={t => <><span className="font-mono text-xs">#{shortId(t.id)}</span> {tripSummary(t)}</>}
                onPick={t => { setLinkTrip({ id: t.id, trip: t }); setTripPickerOpen(false); }}
                onCancel={() => setTripPickerOpen(false)}
              />
            ) : (
              <div className="flex items-center justify-between gap-2 text-sm">
                <span className="min-w-0 break-words">
                  {linkTrip ? (
                    <><Check className="w-4 h-4 inline text-emerald-600" aria-hidden="true" /> #{shortId(linkTrip.id)} {linkTrip.trip ? `· ${tripSummary(linkTrip.trip)}` : ''}</>
                  ) : <span className="text-muted-foreground">Không liên kết</span>}
                </span>
                <span className="flex gap-1 shrink-0">
                  <Button size="sm" variant="ghost" className="h-7 text-xs gap-1" onClick={() => setTripPickerOpen(true)}><Link2 className="w-3 h-3" aria-hidden="true" />{linkTrip ? 'Đổi' : 'Chọn'}</Button>
                  {linkTrip && <Button size="sm" variant="ghost" className="h-7 text-xs gap-1" onClick={() => setLinkTrip(null)}><Unlink className="w-3 h-3" aria-hidden="true" />Bỏ</Button>}
                </span>
              </div>
            )}
            {fieldError('tripId')}
          </fieldset>

          <fieldset className="space-y-2 rounded-lg border p-3">
            <legend className="text-xs font-medium px-1">Đơn đặt xe liên kết (tùy chọn)</legend>
            {bookingPickerOpen ? (
              <LinkPicker<Booking>
                label="Tìm đơn đặt xe"
                placeholder="Tên/SĐT khách, điểm đón hoặc điểm đến"
                search={q => bookingService.getBookings({ search: q, limit: PICKER_LIMIT })}
                render={b => (
                  <>
                    <span className="font-mono text-xs">#{shortId(b.id)}</span> <span className="font-medium">{bookingSummary(b)}</span>
                    <span className="block text-xs text-muted-foreground">Khởi hành {formatDateTime(b.departureTime)}{b.returnTime ? ` · Về ${formatDateTime(b.returnTime)}` : ''} · {b.status}</span>
                  </>
                )}
                onPick={b => { setLinkBooking({ id: b.id, booking: b }); setBookingPickerOpen(false); }}
                onCancel={() => setBookingPickerOpen(false)}
              />
            ) : (
              <div className="flex items-center justify-between gap-2 text-sm">
                <span className="min-w-0 break-words">
                  {linkBooking ? (
                    <><Check className="w-4 h-4 inline text-emerald-600" aria-hidden="true" /> #{shortId(linkBooking.id)} {linkBooking.booking ? `· ${bookingSummary(linkBooking.booking)}` : ''}</>
                  ) : <span className="text-muted-foreground">Không liên kết</span>}
                </span>
                <span className="flex gap-1 shrink-0">
                  <Button size="sm" variant="ghost" className="h-7 text-xs gap-1" onClick={() => setBookingPickerOpen(true)}><Link2 className="w-3 h-3" aria-hidden="true" />{linkBooking ? 'Đổi' : 'Chọn'}</Button>
                  {linkBooking && <Button size="sm" variant="ghost" className="h-7 text-xs gap-1" onClick={() => setLinkBooking(null)}><Unlink className="w-3 h-3" aria-hidden="true" />Bỏ</Button>}
                </span>
              </div>
            )}
            {fieldError('bookingId')}
          </fieldset>

          <p className="text-xs text-muted-foreground">
            Máy chủ kiểm tra xung đột thời gian với các lịch điều hành và chuyến xe khác khi tạo hoặc chỉnh sửa lịch. Tuy nhiên, hệ thống chưa đối chiếu tính nhất quán giữa chuyến/đơn được liên kết với xe và tài xế của lịch.
            {editing ? ' Chỉ các trường thay đổi được gửi. Đổi trạng thái bằng nút “Trạng thái”.' : ''}
          </p>
          <DialogFooter>
            <Button variant="outline" onClick={() => setFormOpen(false)} disabled={isSaving}>Hủy</Button>
            <Button onClick={() => void handleSave()} isLoading={isSaving}>{editing ? 'Lưu thay đổi' : 'Tạo lịch'}</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      {/* Detail dialog */}
      <Dialog open={detailOpen} onOpenChange={setDetailOpen}>
        <DialogContent className="max-w-lg max-h-[90vh] overflow-y-auto">
          <DialogHeader><DialogTitle>Chi tiết lịch {detail ? `#${shortId(detail.id)}` : ''}</DialogTitle></DialogHeader>
          {detail && (
            <div className="space-y-3 text-sm">
              {detailLoading && <p className="text-xs text-muted-foreground" role="status">Đang tải dữ liệu mới nhất...</p>}
              {detailErrors.map(msg => <ErrorState key={msg} variant="inline" title="Không tải đủ dữ liệu" message={msg} onRetry={() => void openDetail(detail)} />)}
              <div className="flex items-center gap-2 flex-wrap">
                <StatusBadge status={detail.status} />
                <span className="text-xs text-muted-foreground">Tạo {formatDateTime(detail.createdAt)} · Cập nhật {formatDateTime(detail.updatedAt)}</span>
              </div>
              <dl className="grid grid-cols-2 gap-2">
                {([
                  ['Xe', detail.vehicleLicensePlate ?? '—'],
                  ['Tài xế', detail.driverName ?? '—'],
                  ['Bắt đầu', formatDateTime(detail.startTime)],
                  ['Kết thúc', formatDateTime(detail.endTime)],
                  ['Deadhead', detail.includeDeadhead ? 'Có' : 'Không'],
                  ['ID', detail.id],
                ] as const).map(([k, v]) => (
                  <div key={k} className="min-w-0">
                    <dt className="text-xs text-muted-foreground">{k}</dt>
                    <dd className="break-all">{v}</dd>
                  </div>
                ))}
              </dl>
              <div className="rounded-lg border p-3 space-y-1">
                <p className="text-xs font-medium">Chuyến liên kết</p>
                {!detail.tripId ? <p className="text-xs text-muted-foreground">—</p>
                  : detailTrip ? <p className="break-words">#{shortId(detailTrip.id)} · {tripSummary(detailTrip)}</p>
                  : <p className="text-xs text-muted-foreground">#{shortId(detail.tripId)}</p>}
              </div>
              <div className="rounded-lg border p-3 space-y-1">
                <p className="text-xs font-medium">Đơn đặt xe liên kết</p>
                {!detail.bookingId ? <p className="text-xs text-muted-foreground">—</p>
                  : detailBooking ? (
                    <>
                      <p className="break-words">#{shortId(detailBooking.id)} · {bookingSummary(detailBooking)}</p>
                      <p className="text-xs text-muted-foreground">
                        Khởi hành {formatDateTime(detailBooking.departureTime)}{detailBooking.returnTime ? ` · Về ${formatDateTime(detailBooking.returnTime)}` : ''} · {detailBooking.status}
                      </p>
                    </>
                  ) : <p className="text-xs text-muted-foreground">#{shortId(detail.bookingId)}</p>}
              </div>
            </div>
          )}
          <DialogFooter>
            <Button variant="outline" onClick={() => setDetailOpen(false)}>Đóng</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      {/* Status dialog */}
      <Dialog open={statusTarget !== null} onOpenChange={open => { if (!open && !statusSaving) setStatusTarget(null); }}>
        <DialogContent className="max-w-md">
          <DialogHeader><DialogTitle>Đổi trạng thái lịch {statusTarget ? `#${shortId(statusTarget.id)}` : ''}</DialogTitle></DialogHeader>
          {statusTarget && (
            <div className="space-y-3 text-sm">
              <p>Hiện tại: <StatusBadge status={statusTarget.status} /></p>
              <div>
                <label htmlFor="f-sched-new-status" className="block text-xs font-medium mb-1">Trạng thái mới *</label>
                <Input id="f-sched-new-status" list="schedule-status-options" value={statusValue} maxLength={STATUS_MAX}
                  onChange={e => { setStatusValue(e.target.value); setStatusError(null); }}
                  aria-invalid={statusError ? true : undefined} aria-describedby={statusError ? 'f-sched-new-status-error' : undefined} />
                {statusError && <p id="f-sched-new-status-error" className="text-xs text-rose-600 mt-1" role="alert">{statusError}</p>}
              </div>
              <p className="text-xs text-muted-foreground">
                Trạng thái lịch chưa được chuẩn hóa: máy chủ nhận mọi giá trị 1–{STATUS_MAX} ký tự và không ràng buộc thứ tự chuyển.
                Chỉ lịch có trạng thái {NON_OCCUPYING_SCHEDULE_STATUS} mới không chiếm xe và tài xế, đồng thời không chặn việc tạo chuyến khác.
                Khi kích hoạt lại lịch {NON_OCCUPYING_SCHEDULE_STATUS}, máy chủ sẽ kiểm tra xung đột; nếu phát hiện trùng, thao tác sẽ bị từ chối.
              </p>
            </div>
          )}
          <DialogFooter>
            <Button variant="outline" onClick={() => setStatusTarget(null)} disabled={statusSaving}>Hủy</Button>
            <Button onClick={() => void handleStatusSave()} isLoading={statusSaving}>Lưu trạng thái</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
};
