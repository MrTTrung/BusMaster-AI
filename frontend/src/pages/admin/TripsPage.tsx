import React, { useState, useEffect, useCallback } from 'react';
import {
  AlertTriangle, Navigation, Bus, UserCheck, RefreshCw, Plus, Search, Eye, Edit2,
  ToggleRight, Siren, ArrowRight, Check, MapPin,
} from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Card, CardContent } from '@/components/ui/card';
import { Input } from '@/components/ui/input';
import { CardGridSkeleton } from '@/components/ui/skeleton';
import { EmptyState } from '@/components/ui/empty-state';
import { ErrorState } from '@/components/ui/error-state';
import { Pagination } from '@/components/ui/pagination';
import { useToast } from '@/components/ui/toast';
import { PageHeader } from '@/components/layout/PageHeader';
import { KpiStrip } from '@/components/domain/kpi-strip';
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from '@/components/ui/dialog';
import { Select } from '@/components/ui/select';
import { Textarea } from '@/components/ui/textarea';
import { NO_TRIP_END, TRIP_STATUS_LABELS } from '@/lib/status-labels';
import { formatDateTime, cn, businessInputToIso, isoToBusinessInput } from '@/lib/utils';
import { ApiError, getErrorMessage } from '@/lib/api-client';
import type { Booking, Trip } from '@/types';
import {
  tripService, TRIP_STATUSES, NEW_TRIP_STATUSES, nextTripStatuses, INCIDENT_TYPES, INCIDENT_CATEGORIES,
  type TripStop, type TripUpdateInput, type IncidentType, type IncidentCategory,
} from '@/services/trips';
import { bookingService, CHARTER_STATUS_LABELS } from '@/services/bookings';
import { vehicleService } from '@/services/vehicles';
import { driverService } from '@/services/drivers';

const PAGE_SIZE = 20;
const CLOSED_BOOKING = ['COMPLETED', 'REJECTED', 'CANCELLED']; // the backend refuses new trips for these
const BOOKING_RESULTS_LIMIT = 10;
const OPTION_LIMIT = 1000; // API maximum page size

const STATUS_STYLES: Record<string, string> = {
  PLANNED: 'bg-info-subtle border-info-border text-info-text',
  STARTED: 'bg-active-subtle border-active-border text-active-text',
  ARRIVED_PICKUP: 'bg-warning-subtle border-warning-border text-warning-text',
  COMPLETED: 'bg-success-subtle border-success-border text-success-text',
  INCIDENT: 'bg-danger-subtle border-danger-border text-danger-text',
  CANCELLED: 'bg-danger-subtle border-danger-border text-danger-text line-through',
};

const INCIDENT_TYPE_LABELS: Record<IncidentType, string> = {
  VEHICLE: 'Xe', DRIVER: 'Tài xế', PASSENGER: 'Hành khách', ROUTE: 'Lộ trình', OTHER: 'Khác',
};
const INCIDENT_CATEGORY_LABELS: Record<IncidentCategory, string> = {
  COLLISION: 'Va chạm', BREAKDOWN: 'Hỏng xe', SEVERE_TRAFFIC: 'Kẹt xe nghiêm trọng',
  CUSTOMER_LATE: 'Khách đến muộn', OTHER: 'Khác',
};

type Option = { id: string; label: string };

type FormState = {
  vehicleId: string;
  driverId: string;
  status: string;
  plannedEnd: string; // the booking's return time, asked for when the booking has none
  actualStart: string; // datetime-local, Asia/Ho_Chi_Minh wall time
  actualEnd: string;
  distanceKm: string;
};
type FormErrors = Partial<Record<keyof FormState | 'bookingId', string>>;
const emptyForm: FormState = { vehicleId: '', driverId: '', status: '', plannedEnd: '', actualStart: '', actualEnd: '', distanceKm: '' };

type IncidentForm = { incidentType: string; category: string; description: string; occurredAt: string };
const emptyIncident: IncidentForm = { incidentType: '', category: '', description: '', occurredAt: '' };

// Backend: Decimal >= 0, max 10 digits with 2 decimals.
const DISTANCE_PATTERN = /^\d{1,8}(\.\d{1,2})?$/;
const parseDistance = (value: string): number | null | 'invalid' => {
  const v = value.trim();
  if (!v) return null;
  return DISTANCE_PATTERN.test(v) ? Number(v) : 'invalid';
};

const shortId = (id: string) => id.slice(0, 8);
const statusLabel = (status: string) => TRIP_STATUS_LABELS[status] ?? status;

const StatusBadge: React.FC<{ status: string }> = ({ status }) => (
  <span className={cn('inline-flex items-center px-2 py-1 rounded-full text-xs font-medium border', STATUS_STYLES[status] ?? 'bg-muted border-border text-foreground')}>
    {status === 'STARTED' && <span aria-hidden="true" className="w-2 h-2 rounded-full bg-emerald-500 animate-pulse mr-1.5" />}
    {statusLabel(status)}
  </span>
);

// The booking's return time is when the vehicle and driver are free again. The
// backend refuses a trip without it (422 TRIP_END_REQUIRED) and never guesses it.
const hasValidEnd = (b: Booking) =>
  b.returnTime !== null && new Date(b.returnTime).getTime() > new Date(b.departureTime).getTime();

/** The trip's end as it is known; a missing one is said to be missing, never replaced. */
const TripEnd: React.FC<{ trip: Trip; booking: Booking }> = ({ trip, booking }) => {
  if (hasValidEnd(booking)) return <> · Về {formatDateTime(booking.returnTime)}</>;
  // Same rule as the backend: only an unfinished, uncancelled trip still holds them.
  const held = trip.status !== 'COMPLETED' && trip.status !== 'CANCELLED';
  return (
    <>
      {' · '}{NO_TRIP_END}
      {held && (
        <span className="mt-1 flex gap-1.5 text-amber-800 dark:text-amber-300">
          <AlertTriangle className="w-3.5 h-3.5 shrink-0 mt-0.5" aria-hidden="true" />
          <span>Xe và tài xế vẫn được giữ lịch cho đến khi đơn có giờ về hợp lệ. Bổ sung giờ về ở màn hình Đơn đặt xe.</span>
        </span>
      )}
    </>
  );
};

const bookingSummary = (b: Booking) =>
  `${b.customerName ?? 'Chưa có tên khách'} · ${b.pickupAddress} → ${b.destination}`;

export const TripsPage: React.FC = () => {
  // Route is ADMIN/STAFF only. Backend: create/update/status are ADMIN/STAFF;
  // incident reporting also allows DRIVER (own trips, see DriverTripsPage).
  const { toast } = useToast();

  const [trips, setTrips] = useState<Trip[]>([]);
  const [total, setTotal] = useState(0);
  const [isLoading, setIsLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [kpi, setKpi] = useState<Record<string, number | null>>({});
  // Booking data for the trips on screen (route, customer, time window).
  const [bookingMap, setBookingMap] = useState<Record<string, Booking | null>>({});

  const [search, setSearch] = useState('');
  const [debouncedSearch, setDebouncedSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('ALL');
  const [page, setPage] = useState(0);

  // Create / edit
  const [formOpen, setFormOpen] = useState(false);
  const [editing, setEditing] = useState<Trip | null>(null);
  const [form, setForm] = useState<FormState>(emptyForm);
  const [errors, setErrors] = useState<FormErrors>({});
  const [saveError, setSaveError] = useState<string | null>(null);
  const [isSaving, setIsSaving] = useState(false);
  const [vehicleOptions, setVehicleOptions] = useState<Option[] | null>(null);
  const [driverOptions, setDriverOptions] = useState<Option[] | null>(null);
  const [optionsError, setOptionsError] = useState<string | null>(null);

  // Booking picker: the user always picks explicitly.
  const [selectedBooking, setSelectedBooking] = useState<Booking | null>(null);
  const [bookingPickerOpen, setBookingPickerOpen] = useState(false);
  const [bookingQuery, setBookingQuery] = useState('');
  const [bookingResults, setBookingResults] = useState<Booking[] | null>(null);
  const [bookingResultTotal, setBookingResultTotal] = useState(0);
  const [bookingSearching, setBookingSearching] = useState(false);
  const [bookingSearchError, setBookingSearchError] = useState<string | null>(null);

  // Detail
  const [detailOpen, setDetailOpen] = useState(false);
  const [detail, setDetail] = useState<Trip | null>(null);
  const [detailBooking, setDetailBooking] = useState<Booking | null>(null);
  const [detailStops, setDetailStops] = useState<TripStop[] | null>(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [detailErrors, setDetailErrors] = useState<string[]>([]);

  // Status
  const [statusTarget, setStatusTarget] = useState<Trip | null>(null);
  const [statusValue, setStatusValue] = useState('');
  const [statusReason, setStatusReason] = useState('');
  const [statusError, setStatusError] = useState<string | null>(null);
  const [statusSaving, setStatusSaving] = useState(false);

  // Incident
  const [incidentTarget, setIncidentTarget] = useState<Trip | null>(null);
  const [incident, setIncident] = useState<IncidentForm>(emptyIncident);
  const [incidentErrors, setIncidentErrors] = useState<Partial<Record<keyof IncidentForm, string>>>({});
  const [incidentSaving, setIncidentSaving] = useState(false);

  useEffect(() => {
    const id = window.setTimeout(() => setDebouncedSearch(search.trim()), 300);
    return () => window.clearTimeout(id);
  }, [search]);

  useEffect(() => { setPage(0); }, [debouncedSearch, statusFilter]);

  // Fetch the linked bookings of the trips on screen (one request each, cached).
  const loadBookingsFor = useCallback(async (items: Trip[], force = false) => {
    const ids = Array.from(new Set(items.map(t => t.bookingId)));
    const missing = force ? ids : ids.filter(id => !(id in bookingMap));
    if (missing.length === 0) return;
    const results = await Promise.allSettled(missing.map(id => bookingService.getBooking(id)));
    setBookingMap(prev => {
      const next = { ...prev };
      results.forEach((r, i) => { next[missing[i]] = r.status === 'fulfilled' ? r.value : null; });
      return next;
    });
  }, [bookingMap]);

  const loadData = useCallback(async () => {
    setIsLoading(true);
    setLoadError(null);
    try {
      const response = await tripService.getTrips({
        status: statusFilter !== 'ALL' ? statusFilter : undefined,
        search: debouncedSearch || undefined,
        skip: page * PAGE_SIZE,
        limit: PAGE_SIZE,
      });
      setTrips(response.items);
      setTotal(response.total);
      void loadBookingsFor(response.items);
    } catch (err: unknown) {
      setLoadError(getErrorMessage(err, 'Không thể tải danh sách chuyến đi từ máy chủ'));
    } finally {
      setIsLoading(false);
    }
    // loadBookingsFor is intentionally not a dependency: it only fills a cache,
    // and a stale cache view at worst re-fetches a booking.
  }, [debouncedSearch, statusFilter, page]);

  // KPI cards use API totals (all trips and per backend status), never page counts.
  const loadKpi = useCallback(async () => {
    const totalOf = (status?: string) =>
      tripService.getTrips({ status, limit: 1 }).then(r => r.total).catch(() => null);
    const keys = ['ALL', ...TRIP_STATUSES];
    const values = await Promise.all(keys.map(k => totalOf(k === 'ALL' ? undefined : k)));
    setKpi(Object.fromEntries(keys.map((k, i) => [k, values[i]])));
  }, []);

  useEffect(() => { void loadData(); }, [loadData]);
  useEffect(() => { void loadKpi(); }, [loadKpi]);

  const refreshAll = () => {
    setBookingMap({});
    void loadData();
    void loadKpi();
  };

  const kpiCount = (key: string) => (key in kpi ? kpi[key] ?? null : undefined);

  // ---------- Options & booking picker ----------

  const loadOptions = async () => {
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
  };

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
    setBookingPickerOpen(false);
    setSaveError(null);
    setForm(f => ({ ...f, plannedEnd: '' }));
    setErrors(prev => ({ ...prev, bookingId: undefined, plannedEnd: undefined }));
  };

  // ---------- Create / edit ----------

  const resetPicker = (open: boolean) => {
    setBookingPickerOpen(open);
    setBookingQuery('');
    setBookingResults(null);
    setBookingResultTotal(0);
    setBookingSearchError(null);
  };

  const openCreate = () => {
    setEditing(null);
    setForm(emptyForm);
    setErrors({});
    setSaveError(null);
    setSelectedBooking(null);
    resetPicker(true);
    setFormOpen(true);
    void loadOptions();
  };

  const openEdit = (t: Trip) => {
    setEditing(t);
    setForm({
      vehicleId: t.vehicleId,
      driverId: t.driverId,
      status: t.status,
      plannedEnd: '',
      actualStart: isoToBusinessInput(t.actualStart),
      actualEnd: isoToBusinessInput(t.actualEnd),
      distanceKm: t.distanceKm === null ? '' : String(t.distanceKm),
    });
    setErrors({});
    setSaveError(null);
    setSelectedBooking(bookingMap[t.bookingId] ?? null);
    resetPicker(false);
    setFormOpen(true);
    void loadOptions();
    if (!bookingMap[t.bookingId]) {
      bookingService.getBooking(t.bookingId).then(setSelectedBooking).catch(() => undefined);
    }
  };

  const needsEnd = selectedBooking !== null && !hasValidEnd(selectedBooking);
  // An old trip without an end stays editable, except for who and what it uses.
  const endRequired = !editing || form.vehicleId !== editing.vehicleId || form.driverId !== editing.driverId
    || (selectedBooking !== null && selectedBooking.id !== editing.bookingId);

  const validate = (): boolean => {
    const e: FormErrors = {};
    if (selectedBooking && needsEnd && (endRequired || form.plannedEnd)) {
      const plannedEnd = businessInputToIso(form.plannedEnd);
      if (!plannedEnd) e.plannedEnd = 'Nhập giờ kết thúc dự kiến của đơn';
      else if (new Date(plannedEnd).getTime() <= new Date(selectedBooking.departureTime).getTime()) {
        e.plannedEnd = 'Giờ kết thúc phải sau giờ khởi hành';
      }
    }
    if (!editing && !selectedBooking) e.bookingId = 'Chọn đơn đặt xe cho chuyến';
    if (!form.vehicleId) e.vehicleId = 'Chọn xe';
    if (!form.driverId) e.driverId = 'Chọn tài xế';
    if (!editing && !(NEW_TRIP_STATUSES as readonly string[]).includes(form.status)) e.status = 'Chọn trạng thái';
    const start = form.actualStart ? businessInputToIso(form.actualStart) : null;
    const end = form.actualEnd ? businessInputToIso(form.actualEnd) : null;
    if (form.actualStart && !start) e.actualStart = 'Thời gian không hợp lệ';
    if (form.actualEnd && !end) e.actualEnd = 'Thời gian không hợp lệ';
    // Same rule as the backend: actual_end must not be earlier than actual_start.
    if (start && end && end < start) e.actualEnd = 'Giờ kết thúc không được sớm hơn giờ bắt đầu';
    if (parseDistance(form.distanceKm) === 'invalid') e.distanceKm = 'Quãng đường phải ≥ 0, tối đa 2 chữ số thập phân';
    setErrors(e);
    return Object.keys(e).length === 0;
  };

  const applyServerErrors = (err: unknown) => {
    if (!(err instanceof ApiError) || !err.isValidationError) return;
    const keys: (keyof FormErrors)[] = ['bookingId', 'vehicleId', 'driverId', 'status', 'actualStart', 'actualEnd', 'distanceKm'];
    const next: FormErrors = {};
    keys.forEach(k => { if (err.fieldErrors[k]) next[k] = err.fieldErrors[k]; });
    if (Object.keys(next).length > 0) setErrors(next);
  };

  // Only fields that differ from the loaded trip are sent.
  const buildChanges = (t: Trip): TripUpdateInput => {
    const c: TripUpdateInput = {};
    if (selectedBooking && selectedBooking.id !== t.bookingId) c.bookingId = selectedBooking.id;
    if (form.vehicleId !== t.vehicleId) c.vehicleId = form.vehicleId;
    if (form.driverId !== t.driverId) c.driverId = form.driverId;
    if (form.actualStart !== isoToBusinessInput(t.actualStart)) c.actualStart = form.actualStart ? businessInputToIso(form.actualStart) : null;
    if (form.actualEnd !== isoToBusinessInput(t.actualEnd)) c.actualEnd = form.actualEnd ? businessInputToIso(form.actualEnd) : null;
    const distance = parseDistance(form.distanceKm) as number | null;
    if (distance !== t.distanceKm) c.distanceKm = distance;
    return c;
  };

  const handleSave = async () => {
    if (!validate()) return;
    setIsSaving(true);
    setSaveError(null);
    let endSaved = false;
    try {
      if (selectedBooking && needsEnd && form.plannedEnd) {
        // It belongs to the booking, so it is saved there first and stays even
        // if the trip is then refused.
        const booking = await bookingService.updateBooking(selectedBooking.id, { returnTime: businessInputToIso(form.plannedEnd) });
        endSaved = true;
        setSelectedBooking(booking);
        setBookingMap(m => ({ ...m, [booking.id]: booking }));
        setForm(f => ({ ...f, plannedEnd: '' }));
      }
      if (editing) {
        const changes = buildChanges(editing);
        if (Object.keys(changes).length === 0 && endSaved) {
          toast('success', `Đã lưu giờ kết thúc dự kiến vào đơn #${shortId(editing.bookingId)}`);
          setFormOpen(false);
          return;
        }
        if (Object.keys(changes).length === 0) {
          toast('info', 'Không có thay đổi nào để lưu');
          setFormOpen(false);
          return;
        }
        const updated = await tripService.updateTrip(editing.id, changes);
        setTrips(ts => ts.map(t => (t.id === updated.id ? updated : t)));
        void loadBookingsFor([updated]);
        toast('success', `Đã cập nhật chuyến #${shortId(updated.id)}`);
      } else if (selectedBooking) {
        const created = await tripService.createTrip({
          bookingId: selectedBooking.id,
          vehicleId: form.vehicleId,
          driverId: form.driverId,
          status: form.status,
          actualStart: form.actualStart ? businessInputToIso(form.actualStart) : null,
          actualEnd: form.actualEnd ? businessInputToIso(form.actualEnd) : null,
          distanceKm: parseDistance(form.distanceKm) as number | null,
        });
        toast('success', `Đã tạo chuyến #${shortId(created.id)} (${statusLabel(created.status)})`);
        void loadData();
        void loadKpi();
      }
      setFormOpen(false);
    } catch (err: unknown) {
      applyServerErrors(err);
      const reason = getErrorMessage(err, 'Lỗi khi lưu chuyến');
      setSaveError(endSaved ? `${reason.replace(/\.$/, '')}. Giờ kết thúc dự kiến vừa nhập đã được lưu vào đơn.` : reason);
      if (selectedBooking && err instanceof ApiError && err.code === 'TRIP_END_REQUIRED') {
        // The booking on screen is out of date: read it again so the field appears.
        bookingService.getBooking(selectedBooking.id).then(setSelectedBooking).catch(() => undefined);
      }
    } finally {
      setIsSaving(false);
    }
  };

  // ---------- Detail ----------

  const openDetail = async (t: Trip) => {
    setDetail(t);
    setDetailBooking(bookingMap[t.bookingId] ?? null);
    setDetailStops(null);
    setDetailErrors([]);
    setDetailOpen(true);
    setDetailLoading(true);
    const [fresh, booking, stops] = await Promise.allSettled([
      tripService.getTrip(t.id),
      bookingService.getBooking(t.bookingId),
      tripService.getTripStops(t.id),
    ]);
    const problems: string[] = [];
    if (fresh.status === 'fulfilled') {
      setDetail(fresh.value);
      setTrips(ts => ts.map(x => (x.id === fresh.value.id ? fresh.value : x)));
    } else problems.push(getErrorMessage(fresh.reason, 'Không tải được chuyến mới nhất'));
    if (booking.status === 'fulfilled') {
      setDetailBooking(booking.value);
      setBookingMap(m => ({ ...m, [booking.value.id]: booking.value }));
    } else problems.push(getErrorMessage(booking.reason, 'Không tải được đơn đặt xe liên kết'));
    if (stops.status === 'fulfilled') setDetailStops(stops.value);
    else problems.push(getErrorMessage(stops.reason, 'Không tải được điểm dừng'));
    setDetailErrors(problems);
    setDetailLoading(false);
  };

  // ---------- Status ----------

  const openStatus = (t: Trip) => {
    setStatusTarget(t);
    setStatusValue(t.status);
    setStatusReason('');
    setStatusError(null);
  };

  const handleStatusSave = async () => {
    if (!statusTarget) return;
    if (!(TRIP_STATUSES as readonly string[]).includes(statusValue)) { setStatusError('Chọn trạng thái'); return; }
    if (statusValue === statusTarget.status) { setStatusError('Trạng thái mới trùng với trạng thái hiện tại'); return; }
    const cancelling = statusValue === 'CANCELLED';
    if (cancelling && statusReason.trim().length < 3) { setStatusError('Nhập lý do hủy chuyến (ít nhất 3 ký tự)'); return; }
    setStatusSaving(true);
    try {
      const updated = await tripService.updateTripStatus(statusTarget.id, statusValue, cancelling ? statusReason.trim() : undefined);
      setTrips(ts => ts.map(t => (t.id === updated.id ? updated : t)));
      toast('success', `Chuyến #${shortId(updated.id)}: ${statusLabel(updated.status)}`);
      setStatusTarget(null);
      void loadKpi();
      if (statusFilter !== 'ALL') void loadData();
    } catch (err: unknown) {
      setStatusError(getErrorMessage(err, 'Không thể cập nhật trạng thái chuyến'));
    } finally {
      setStatusSaving(false);
    }
  };

  // ---------- Incident ----------

  const openIncident = (t: Trip) => {
    setIncidentTarget(t);
    setIncident(emptyIncident);
    setIncidentErrors({});
  };

  const handleIncident = async () => {
    if (!incidentTarget) return;
    const e: Partial<Record<keyof IncidentForm, string>> = {};
    if (!(INCIDENT_TYPES as readonly string[]).includes(incident.incidentType)) e.incidentType = 'Chọn loại sự cố';
    if (!(INCIDENT_CATEGORIES as readonly string[]).includes(incident.category)) e.category = 'Chọn nhóm sự cố';
    const description = incident.description.trim();
    if (!description || description.length > 5000) e.description = 'Mô tả bắt buộc, tối đa 5000 ký tự';
    const occurredAt = incident.occurredAt ? businessInputToIso(incident.occurredAt) : null;
    if (incident.occurredAt && !occurredAt) e.occurredAt = 'Thời gian không hợp lệ';
    setIncidentErrors(e);
    if (Object.keys(e).length > 0) return;
    setIncidentSaving(true);
    try {
      await tripService.reportIncident(incidentTarget.id, {
        incidentType: incident.incidentType as IncidentType,
        category: incident.category as IncidentCategory,
        description,
        occurredAt: occurredAt ?? undefined,
      });
      toast('success', `Đã ghi nhận sự cố cho chuyến #${shortId(incidentTarget.id)}. Trạng thái chuyến không tự đổi.`);
      setIncidentTarget(null);
    } catch (err: unknown) {
      if (err instanceof ApiError && err.isValidationError) {
        setIncidentErrors({
          incidentType: err.fieldErrors.incidentType, category: err.fieldErrors.category,
          description: err.fieldErrors.description, occurredAt: err.fieldErrors.occurredAt,
        });
      }
      toast('error', getErrorMessage(err, 'Lỗi khi gửi báo cáo sự cố'));
    } finally {
      setIncidentSaving(false);
    }
  };

  const hasFilters = Boolean(debouncedSearch) || statusFilter !== 'ALL';

  const fieldProps = (id: keyof FormErrors) => ({
    'aria-invalid': errors[id] ? true : undefined,
    'aria-describedby': errors[id] ? `f-trips-${id}-error` : undefined,
    className: errors[id] ? 'border-rose-500' : '',
  });
  const fieldError = (id: keyof FormErrors) =>
    errors[id] ? <p id={`f-trips-${id}-error`} className="text-xs text-rose-600 mt-1" role="alert">{errors[id]}</p> : null;

  const optionsFor = (options: Option[] | null, currentId: string) => {
    if (!options) return null;
    // Keep the current value selectable even if it is not in the loaded page.
    if (currentId && !options.some(o => o.id === currentId)) return [{ id: currentId, label: `#${shortId(currentId)}` }, ...options];
    return options;
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Chuyến xe"
        breadcrumb={[{ label: 'Vận hành' }]}
        description="Phân xe, tài xế cho đơn và theo dõi trạng thái chuyến. Giờ theo Asia/Ho_Chi_Minh."
        actions={
          <>
            <Button variant="outline" size="sm" onClick={refreshAll} disabled={isLoading}>
              <RefreshCw className={cn('mr-1.5 h-4 w-4', isLoading && 'animate-spin')} aria-hidden="true" />
              Làm mới
            </Button>
            <Button size="sm" onClick={openCreate}>
              <Plus className="mr-1.5 h-4 w-4" aria-hidden="true" /> Tạo chuyến
            </Button>
          </>
        }
      />

      <KpiStrip
        label="Tổng quan chuyến"
        items={[
          { label: 'Tổng chuyến', value: kpiCount('ALL'), icon: Navigation },
          ...TRIP_STATUSES.map((s) => ({
            label: statusLabel(s),
            value: kpiCount(s),
            icon: Navigation,
            tone: (s === 'INCIDENT' && kpi[s] ? 'danger' : s === 'COMPLETED' ? 'success' : 'default') as 'danger' | 'success' | 'default',
          })),
        ]}
      />

      {/* Filters */}
      <Card>
        <CardContent className="p-4">
          <div className="flex flex-col sm:flex-row gap-3">
            <div className="relative flex-1">
              <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-muted-foreground" aria-hidden="true" />
              <Input
                type="search"
                aria-label="Tìm chuyến theo điểm đón, điểm đến, biển số, tên hoặc SĐT tài xế"
                placeholder="Tìm theo điểm đón/đến, biển số, tài xế (tên, SĐT)..."
                value={search}
                maxLength={100}
                onChange={e => setSearch(e.target.value)}
                className="pl-9"
              />
            </div>
            <Select aria-label="Lọc theo trạng thái" value={statusFilter} onChange={e => setStatusFilter(e.target.value)} className="sm:w-48">
              <option value="ALL">Tất cả trạng thái</option>
              {TRIP_STATUSES.map(s => <option key={s} value={s}>{statusLabel(s)}</option>)}
            </Select>
          </div>
        </CardContent>
      </Card>

      {/* List */}
      {isLoading ? (
        <CardGridSkeleton cards={4} className="space-y-3" label="Đang tải dữ liệu chuyến đi..." />
      ) : loadError ? (
        <ErrorState title="Không tải được danh sách chuyến" message={loadError} onRetry={() => void loadData()} />
      ) : trips.length === 0 ? (
        <EmptyState
          icon={Navigation}
          title={hasFilters ? 'Không có chuyến phù hợp bộ lọc' : 'Chưa có chuyến nào'}
          description={hasFilters ? 'Thử đổi từ khóa hoặc trạng thái.' : 'Tạo chuyến bằng cách chọn đơn đặt xe, xe và tài xế.'}
        />
      ) : (
        <ul className="space-y-3" aria-label={`Danh sách chuyến, trang ${page + 1}`}>
          {trips.map(t => {
            const booking = bookingMap[t.bookingId];
            return (
              <li key={t.id}>
                <Card className={cn(t.status === 'INCIDENT' && 'border-rose-300 dark:border-rose-700')}>
                  <CardContent className="p-4">
                    <div className="flex flex-col sm:flex-row gap-3">
                      <div className="flex items-start justify-between sm:block sm:w-36 shrink-0 space-y-1">
                        <StatusBadge status={t.status} />
                        <span className="font-mono text-xs text-muted-foreground block" title={`ID chuyến: ${t.id}`}>#{shortId(t.id)}</span>
                      </div>

                      <div className="flex-1 space-y-2 min-w-0">
                        <div className="flex flex-wrap items-center gap-3">
                          <span className="flex items-center gap-1 text-sm font-semibold">
                            <Bus className="w-3.5 h-3.5 text-primary" aria-hidden="true" /> {t.vehiclePlate ?? '—'}
                          </span>
                          <span className="flex items-center gap-1 text-sm text-muted-foreground">
                            <UserCheck className="w-3.5 h-3.5" aria-hidden="true" /> {t.driverName ?? '—'}
                          </span>
                        </div>
                        <div className="text-sm text-foreground break-words">
                          <span className="text-xs text-muted-foreground">Đơn #{shortId(t.bookingId)}: </span>
                          {booking === undefined ? (
                            <span className="text-xs text-muted-foreground">đang tải...</span>
                          ) : booking === null ? (
                            <span className="text-xs text-muted-foreground">không tải được thông tin đơn</span>
                          ) : (
                            <>
                              {booking.pickupAddress} <ArrowRight className="w-3 h-3 inline text-muted-foreground" aria-label="đến" /> {booking.destination}
                              <span className="block text-xs text-muted-foreground">
                                {booking.customerName ?? 'Chưa có tên khách'} · Khởi hành {formatDateTime(booking.departureTime)}
                                <TripEnd trip={t} booking={booking} />
                              </span>
                            </>
                          )}
                        </div>
                        <div className="flex flex-wrap gap-4 text-xs text-muted-foreground">
                          <span>Bắt đầu thực tế: {formatDateTime(t.actualStart)}</span>
                          <span>Kết thúc thực tế: {formatDateTime(t.actualEnd)}</span>
                          <span>Quãng đường: {t.distanceKm === null ? '—' : `${t.distanceKm} km`}</span>
                        </div>
                      </div>

                      <div className="flex gap-1 flex-wrap justify-end sm:w-52 shrink-0 sm:self-start">
                        <Button size="sm" variant="ghost" className="h-7 text-xs gap-1" onClick={() => void openDetail(t)} aria-label={`Chi tiết chuyến ${shortId(t.id)}`}>
                          <Eye className="w-3 h-3" aria-hidden="true" /> Chi tiết
                        </Button>
                        <Button size="sm" variant="outline" className="h-7 text-xs gap-1" onClick={() => openEdit(t)} aria-label={`Sửa chuyến ${shortId(t.id)}`}>
                          <Edit2 className="w-3 h-3" aria-hidden="true" /> Sửa
                        </Button>
                        <Button size="sm" variant="outline" className="h-7 text-xs gap-1" onClick={() => openStatus(t)} disabled={t.status === 'CANCELLED'} aria-label={`Đổi trạng thái chuyến ${shortId(t.id)}`}>
                          <ToggleRight className="w-3 h-3" aria-hidden="true" /> Trạng thái
                        </Button>
                        <Button size="sm" variant="destructive" className="h-7 text-xs gap-1" onClick={() => openIncident(t)} aria-label={`Báo sự cố chuyến ${shortId(t.id)}`}>
                          <Siren className="w-3 h-3" aria-hidden="true" /> Sự cố
                        </Button>
                      </div>
                    </div>
                  </CardContent>
                </Card>
              </li>
            );
          })}
        </ul>
      )}

      {!loadError && (
        <Pagination page={page} pageSize={PAGE_SIZE} total={total} onPageChange={setPage} disabled={isLoading} itemLabel="chuyến" />
      )}

      {/* Create / Edit dialog */}
      <Dialog open={formOpen} onOpenChange={open => { if (!isSaving) setFormOpen(open); }}>
        <DialogContent className="max-w-xl max-h-[90vh] overflow-y-auto">
          <DialogHeader>
            <DialogTitle>{editing ? `Sửa chuyến #${shortId(editing.id)}` : 'Tạo chuyến'}</DialogTitle>
          </DialogHeader>

          {/* Booking */}
          <fieldset className="space-y-2 rounded-lg border p-3">
            <legend className="text-xs font-medium px-1">Đơn đặt xe *</legend>
            {!bookingPickerOpen && (selectedBooking || editing) ? (
              <div className="flex items-start justify-between gap-2 text-sm">
                <div className="min-w-0">
                  {selectedBooking ? (
                    <>
                      <p className="font-medium break-words flex items-center gap-1">
                        <Check className="w-4 h-4 text-emerald-600 shrink-0" aria-hidden="true" />#{shortId(selectedBooking.id)} · {bookingSummary(selectedBooking)}
                      </p>
                      <p className="text-xs text-muted-foreground">
                        Khởi hành {formatDateTime(selectedBooking.departureTime)}
                        {selectedBooking.returnTime ? ` · Về ${formatDateTime(selectedBooking.returnTime)}` : ''}
                        {` · ${selectedBooking.passengerCount} khách · yêu cầu ${selectedBooking.requestedSeatCapacity} chỗ · ${CHARTER_STATUS_LABELS[selectedBooking.status] ?? selectedBooking.status}`}
                      </p>
                    </>
                  ) : (
                    <p className="text-xs text-muted-foreground">Đơn #{editing ? shortId(editing.bookingId) : ''} (đang tải thông tin...)</p>
                  )}
                </div>
                <Button size="sm" variant="ghost" className="h-7 text-xs shrink-0" onClick={() => resetPicker(true)}>Đổi đơn</Button>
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
                  {(selectedBooking || editing) && (
                    <Button variant="ghost" onClick={() => setBookingPickerOpen(false)} className="shrink-0">Hủy</Button>
                  )}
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
                          <button type="button" onClick={() => pickBooking(b)} disabled={CLOSED_BOOKING.includes(b.status)}
                            className="disabled:opacity-50 disabled:cursor-not-allowed w-full text-left px-3 py-2 text-sm hover:bg-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring">
                            <span className="font-mono text-xs">#{shortId(b.id)}</span> <span className="font-medium">{bookingSummary(b)}</span>
                            <span className="block text-xs text-muted-foreground">
                              Khởi hành {formatDateTime(b.departureTime)} · yêu cầu {b.requestedSeatCapacity} chỗ · {CHARTER_STATUS_LABELS[b.status] ?? b.status}
                              {CLOSED_BOOKING.includes(b.status) ? ' (không nhận thêm chuyến)' : ''}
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
            {!bookingPickerOpen && needsEnd && (
              <div className="border-t pt-2">
                <label htmlFor="f-trips-plannedEnd" className="block text-xs font-medium mb-1">
                  Giờ kết thúc dự kiến{endRequired ? ' *' : ''} <span className="text-muted-foreground font-normal">(giờ về của đơn, giờ VN)</span>
                </label>
                <Input id="f-trips-plannedEnd" type="datetime-local" value={form.plannedEnd} min={isoToBusinessInput(selectedBooking?.departureTime)}
                  onChange={e => setForm(f => ({ ...f, plannedEnd: e.target.value }))} {...fieldProps('plannedEnd')} />
                {fieldError('plannedEnd')}
                <p className="mt-1 text-xs text-muted-foreground">Đơn này chưa có giờ về. Đây là lúc xe và tài xế rảnh trở lại, và sẽ được lưu vào đơn.</p>
              </div>
            )}
          </fieldset>

          {optionsError && <ErrorState variant="inline" title="Không tải được lựa chọn" message={optionsError} onRetry={() => void loadOptions()} />}

          <div className="grid grid-cols-2 gap-4 py-2">
            <div className="col-span-2 sm:col-span-1">
              <label htmlFor="f-trips-vehicleId" className="block text-xs font-medium mb-1">Xe *</label>
              <Select id="f-trips-vehicleId" value={form.vehicleId} onChange={e => setForm(f => ({ ...f, vehicleId: e.target.value }))} disabled={!vehicleOptions} {...fieldProps('vehicleId')}>
                <option value="">{vehicleOptions ? 'Chọn xe' : 'Đang tải...'}</option>
                {optionsFor(vehicleOptions, form.vehicleId)?.map(o => <option key={o.id} value={o.id}>{o.label}</option>)}
              </Select>
              {fieldError('vehicleId')}
            </div>
            <div className="col-span-2 sm:col-span-1">
              <label htmlFor="f-trips-driverId" className="block text-xs font-medium mb-1">Tài xế *</label>
              <Select id="f-trips-driverId" value={form.driverId} onChange={e => setForm(f => ({ ...f, driverId: e.target.value }))} disabled={!driverOptions} {...fieldProps('driverId')}>
                <option value="">{driverOptions ? 'Chọn tài xế' : 'Đang tải...'}</option>
                {optionsFor(driverOptions, form.driverId)?.map(o => <option key={o.id} value={o.id}>{o.label}</option>)}
              </Select>
              {fieldError('driverId')}
            </div>
            {!editing && (
              <div className="col-span-2">
                <label htmlFor="f-trips-status" className="block text-xs font-medium mb-1">Trạng thái *</label>
                <Select id="f-trips-status" value={form.status} onChange={e => setForm(f => ({ ...f, status: e.target.value }))} {...fieldProps('status')}>
                  <option value="">Chọn trạng thái</option>
                  {NEW_TRIP_STATUSES.map(s => <option key={s} value={s}>{statusLabel(s)} ({s})</option>)}
                </Select>
                {fieldError('status')}
              </div>
            )}
            <div>
              <label htmlFor="f-trips-actualStart" className="block text-xs font-medium mb-1">Bắt đầu thực tế <span className="text-muted-foreground font-normal">(giờ VN)</span></label>
              <Input id="f-trips-actualStart" type="datetime-local" value={form.actualStart} onChange={e => setForm(f => ({ ...f, actualStart: e.target.value }))} {...fieldProps('actualStart')} />
              {fieldError('actualStart')}
            </div>
            <div>
              <label htmlFor="f-trips-actualEnd" className="block text-xs font-medium mb-1">Kết thúc thực tế <span className="text-muted-foreground font-normal">(giờ VN)</span></label>
              <Input id="f-trips-actualEnd" type="datetime-local" value={form.actualEnd} onChange={e => setForm(f => ({ ...f, actualEnd: e.target.value }))} {...fieldProps('actualEnd')} />
              {fieldError('actualEnd')}
            </div>
            <div>
              <label htmlFor="f-trips-distanceKm" className="block text-xs font-medium mb-1">Quãng đường (km)</label>
              <Input id="f-trips-distanceKm" inputMode="decimal" placeholder="Chưa có" value={form.distanceKm} onChange={e => setForm(f => ({ ...f, distanceKm: e.target.value }))} {...fieldProps('distanceKm')} />
              {fieldError('distanceKm')}
            </div>
            <p className="col-span-2 text-xs text-muted-foreground">
              Máy chủ chặn trùng lịch xe hoặc tài xế trong khung giờ của đơn (khởi hành → giờ về); chuyến sau được bắt đầu đúng lúc chuyến trước kết thúc. Xe, tài xế không tự được chọn; hệ thống không tự kiểm tra số chỗ hay tình trạng xe.
              {editing ? ' Chỉ các trường thay đổi được gửi; xóa thời gian hoặc quãng đường để bỏ giá trị. Đổi trạng thái bằng nút “Trạng thái”.' : ''}
            </p>
          </div>
          {saveError && <ErrorState variant="inline" title={editing ? 'Chưa lưu được chuyến' : 'Chưa tạo được chuyến'} message={saveError} className="[overflow-wrap:anywhere]" />}
          <DialogFooter>
            <Button variant="outline" onClick={() => setFormOpen(false)} disabled={isSaving}>Hủy</Button>
            <Button onClick={() => void handleSave()} isLoading={isSaving}>{editing ? 'Lưu thay đổi' : 'Tạo chuyến'}</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      {/* Detail dialog */}
      <Dialog open={detailOpen} onOpenChange={setDetailOpen}>
        <DialogContent className="max-w-lg max-h-[90vh] overflow-y-auto">
          <DialogHeader><DialogTitle>Chi tiết chuyến {detail ? `#${shortId(detail.id)}` : ''}</DialogTitle></DialogHeader>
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
                  ['Xe', detail.vehiclePlate ?? '—'],
                  ['Tài xế', detail.driverName ?? '—'],
                  ['Bắt đầu thực tế', formatDateTime(detail.actualStart)],
                  ['Kết thúc thực tế', formatDateTime(detail.actualEnd)],
                  ['Quãng đường', detail.distanceKm === null ? '—' : `${detail.distanceKm} km`],
                  ['ID chuyến', detail.id],
                ] as const).map(([label, value]) => (
                  <div key={label} className="p-2 rounded-lg bg-muted/40 min-w-0">
                    <dt className="text-xs text-muted-foreground">{label}</dt>
                    <dd className="font-medium text-foreground break-words">{value}</dd>
                  </div>
                ))}
              </dl>
              <div className="p-3 rounded-lg border space-y-1">
                <p className="text-xs font-medium">Đơn đặt xe liên kết #{shortId(detail.bookingId)}</p>
                {detailBooking ? (
                  <>
                    <p className="break-words">{detailBooking.pickupAddress} → {detailBooking.destination}</p>
                    <p className="text-xs text-muted-foreground">
                      {detailBooking.customerName ?? 'Chưa có tên khách'} · {detailBooking.customerPhone ?? '—'}
                    </p>
                    <p className="text-xs text-muted-foreground">
                      {`${detailBooking.passengerCount} khách · yêu cầu ${detailBooking.requestedSeatCapacity} chỗ · ${detailBooking.status}`}
                    </p>
                    <p className="text-xs text-muted-foreground">
                      Khởi hành {formatDateTime(detailBooking.departureTime)}<TripEnd trip={detail} booking={detailBooking} />
                    </p>
                  </>
                ) : (
                  <p className="text-xs text-muted-foreground">—</p>
                )}
              </div>
              <div>
                <p className="text-xs font-medium mb-1 flex items-center gap-1"><MapPin className="w-3.5 h-3.5" aria-hidden="true" /> Điểm dừng</p>
                {detailStops === null ? (
                  <p className="text-xs text-muted-foreground">{detailLoading ? 'Đang tải...' : '—'}</p>
                ) : detailStops.length === 0 ? (
                  <p className="text-xs text-muted-foreground">Chuyến chưa có điểm dừng.</p>
                ) : (
                  <ol className="divide-y rounded-md border text-xs">
                    {detailStops.map(s => (
                      <li key={s.id} className="px-3 py-2">
                        <span className="font-semibold">{s.stopOrder}.</span> <span className="font-mono">{s.stopType}</span> — {s.address}
                        <span className="block text-muted-foreground">Dự kiến: {formatDateTime(s.plannedTime)}</span>
                      </li>
                    ))}
                  </ol>
                )}
              </div>
            </div>
          )}
          <DialogFooter>
            <Button variant="outline" onClick={() => setDetailOpen(false)}>Đóng</Button>
            <Button onClick={() => { setDetailOpen(false); if (detail) openEdit(detail); }} disabled={!detail}>Sửa chuyến</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      {/* Status dialog */}
      <Dialog open={!!statusTarget} onOpenChange={open => { if (!open && !statusSaving) setStatusTarget(null); }}>
        <DialogContent className="max-w-sm">
          <DialogHeader>
            <DialogTitle className="flex items-center gap-2"><ToggleRight className="w-5 h-5" aria-hidden="true" /> Đổi trạng thái chuyến</DialogTitle>
          </DialogHeader>
          {statusTarget && (
            <div className="space-y-3">
              <p className="text-sm text-muted-foreground">
                Chuyến <span className="font-mono font-semibold text-foreground">#{shortId(statusTarget.id)}</span>, hiện tại: <StatusBadge status={statusTarget.status} />
              </p>
              <div>
                <label htmlFor="f-trips-new-status" className="block text-xs font-medium mb-1">Trạng thái mới *</label>
                <Select id="f-trips-new-status" value={statusValue} onChange={e => { setStatusValue(e.target.value); setStatusError(null); }} className={statusError ? 'border-rose-500' : ''}>
                  {nextTripStatuses(statusTarget.status).map(s => <option key={s} value={s}>{statusLabel(s)} ({s})</option>)}
                </Select>
                <p className="text-xs text-muted-foreground mt-1">
                  Đổi trạng thái không tự ghi giờ bắt đầu/kết thúc thực tế. Chỉ hủy được chuyến đã lên lịch hoặc gặp sự cố.
                </p>
                {statusValue === 'CANCELLED' && (
                  <div className="mt-3">
                    <label htmlFor="f-trips-cancel-reason" className="block text-xs font-medium mb-1">Lý do hủy *</label>
                    <Textarea id="f-trips-cancel-reason" rows={2} maxLength={500} value={statusReason}
                      onChange={e => { setStatusReason(e.target.value); setStatusError(null); }} />
                    <p className="text-xs text-muted-foreground mt-1">
                      Xe và tài xế được giải phóng, lịch gắn với chuyến cũng bị hủy. Chuyến đã hủy không mở lại được.
                    </p>
                  </div>
                )}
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

      {/* Incident dialog */}
      <Dialog open={!!incidentTarget} onOpenChange={open => { if (!open && !incidentSaving) setIncidentTarget(null); }}>
        <DialogContent className="max-w-sm">
          <DialogHeader>
            <DialogTitle className="text-rose-600 flex items-center gap-2"><Siren className="w-5 h-5" aria-hidden="true" /> Báo cáo sự cố</DialogTitle>
          </DialogHeader>
          {incidentTarget && (
            <div className="space-y-3 py-1">
              <p className="text-sm text-muted-foreground">
                Chuyến <strong className="text-foreground font-mono">#{shortId(incidentTarget.id)}</strong> ({incidentTarget.vehiclePlate ?? '—'})
              </p>
              <div className="grid grid-cols-2 gap-2">
                <div>
                  <label htmlFor="f-trips-inc-type" className="block text-xs font-medium mb-1">Loại *</label>
                  <Select id="f-trips-inc-type" value={incident.incidentType} onChange={e => setIncident(i => ({ ...i, incidentType: e.target.value }))} className={incidentErrors.incidentType ? 'border-rose-500' : ''}>
                    <option value="">Chọn loại</option>
                    {INCIDENT_TYPES.map(v => <option key={v} value={v}>{INCIDENT_TYPE_LABELS[v]}</option>)}
                  </Select>
                  {incidentErrors.incidentType && <p className="text-xs text-rose-600 mt-1">{incidentErrors.incidentType}</p>}
                </div>
                <div>
                  <label htmlFor="f-trips-inc-category" className="block text-xs font-medium mb-1">Nhóm *</label>
                  <Select id="f-trips-inc-category" value={incident.category} onChange={e => setIncident(i => ({ ...i, category: e.target.value }))} className={incidentErrors.category ? 'border-rose-500' : ''}>
                    <option value="">Chọn nhóm</option>
                    {INCIDENT_CATEGORIES.map(v => <option key={v} value={v}>{INCIDENT_CATEGORY_LABELS[v]}</option>)}
                  </Select>
                  {incidentErrors.category && <p className="text-xs text-rose-600 mt-1">{incidentErrors.category}</p>}
                </div>
              </div>
              <div>
                <label htmlFor="f-trips-inc-desc" className="block text-xs font-medium mb-1">Mô tả *</label>
                <Textarea id="f-trips-inc-desc" rows={4} maxLength={5000} value={incident.description} onChange={e => setIncident(i => ({ ...i, description: e.target.value }))} className={incidentErrors.description ? 'border-rose-500' : ''} />
                {incidentErrors.description && <p className="text-xs text-rose-600 mt-1">{incidentErrors.description}</p>}
              </div>
              <div>
                <label htmlFor="f-trips-inc-at" className="block text-xs font-medium mb-1">Thời điểm xảy ra <span className="text-muted-foreground font-normal">(giờ VN; để trống = giờ máy chủ ghi nhận)</span></label>
                <Input id="f-trips-inc-at" type="datetime-local" value={incident.occurredAt} onChange={e => setIncident(i => ({ ...i, occurredAt: e.target.value }))} className={incidentErrors.occurredAt ? 'border-rose-500' : ''} />
                {incidentErrors.occurredAt && <p className="text-xs text-rose-600 mt-1">{incidentErrors.occurredAt}</p>}
              </div>
              <p className="text-xs text-muted-foreground">Báo sự cố không tự đổi trạng thái chuyến.</p>
            </div>
          )}
          <DialogFooter>
            <Button variant="outline" onClick={() => setIncidentTarget(null)} disabled={incidentSaving}>Hủy</Button>
            <Button variant="destructive" onClick={() => void handleIncident()} isLoading={incidentSaving}>Gửi báo cáo</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
};
