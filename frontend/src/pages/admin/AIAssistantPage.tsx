import React, { useEffect, useMemo, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Sparkles, Bus, UserCheck, AlertTriangle, CheckCircle2, RefreshCw, ChevronDown, Info, ExternalLink,
  HelpCircle, MessageSquareText, Loader2, XCircle, Plus,
} from 'lucide-react';
import { Button, buttonVariants } from '@/components/ui/button';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Input } from '@/components/ui/input';
import { Select } from '@/components/ui/select';
import { Textarea } from '@/components/ui/textarea';
import { ErrorState } from '@/components/ui/error-state';
import { EmptyState } from '@/components/ui/empty-state';
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter, DialogDescription } from '@/components/ui/dialog';
import { useToast } from '@/components/ui/toast';
import { useAuth } from '@/context/AuthContext';
import { getErrorMessage } from '@/lib/api-client';
import { cn } from '@/lib/utils';
import { NO_TRIP_END, TRIP_STATUS_LABELS } from '@/lib/status-labels';
import { NEW_TRIP_STATUSES } from '@/services/trips';
import {
  aiService, describeAIError, formatVnDateTime, isoToVn, vnToIso,
  type AIAvailability, type AIConfirmRequest, type AIConfirmResponse, type AIErrorInfo,
  type AIExcludedResource, type AIParseResponse, type AIDraftContext, type AITimeSlot, type AIVehicleCandidate,
} from '@/services/ai';
import { customerService, type Customer } from '@/services/customers';
import { PageHeader } from '@/components/layout/PageHeader';

/**
 * TASK 17 – AI booking assistant (Phase 3).
 *
 * 1. POST /ai/parse-booking  – AI reads the request; backend checks real vehicles/drivers. No write.
 * 2. POST /ai/availability   – re-check after the operator edits time or seats. No AI, no write.
 * 3. POST /ai/confirm        – the only write: the backend re-checks everything and creates
 *                              Booking (PENDING) + Trip in one transaction.
 * The page never invents ids, statuses or results: it only shows what the backend returned.
 *
 * TASK 20: follow-up messages refine the same draft, vehicles show the backend's
 * ranking score and breakdown, and nearby free time slots are offered when no
 * vehicle or driver is free. Picking a slot only edits the form; confirm re-checks.
 */

const AI_ROLES = ['ADMIN', 'STAFF'];
const MAX_AVAILABILITY_SEATS = 100; // AIAvailabilityRequest.required_seats le=100

const EXAMPLES = [
  'Tạo chuyến Thái Nguyên đi Hà Nội ngày mai lúc 7 giờ sáng, 25 khách.',
  'Thứ Bảy này đoàn 40 khách đi Hạ Long, đón ở Bắc Ninh lúc 6h, về lúc 20h cùng ngày.',
];

// Allowed trip statuses are enforced by the backend (trip_guard.TRIP_STATUSES);
// a new trip starts as PLANNED and cannot be created CANCELLED.
const TRIP_STATUS_OPTIONS: string[] = [...NEW_TRIP_STATUSES];
const DEFAULT_TRIP_STATUS = 'PLANNED';

type FormState = {
  pickupAddress: string;
  destination: string;
  departureDate: string;
  departureTime: string;
  returnDate: string;
  returnTime: string;
  passengerCount: string;
  seats: string;
  notes: string;
  customerId: string;
  vehicleId: string;
  driverId: string;
  tripStatus: string;
};

const EMPTY_FORM: FormState = {
  pickupAddress: '', destination: '', departureDate: '', departureTime: '', returnDate: '', returnTime: '',
  passengerCount: '', seats: '', notes: '', customerId: '', vehicleId: '', driverId: '', tripStatus: DEFAULT_TRIP_STATUS,
};

type ConfirmDraft = { payload: AIConfirmRequest; customerLabel: string; vehicleLabel: string; driverLabel: string };

const isCustomerField = (label: string) => label.startsWith('Khách hàng');

/** Counts of backend exclusion reasons, by the wording availability.py uses. */
const summarizeReasons = (items: AIExcludedResource[]) => {
  const has = (item: AIExcludedResource, needle: string) => item.reasons.some((r) => r.includes(needle));
  return {
    seats: items.filter((i) => has(i, 'chỗ, cần')).length,
    busy: items.filter((i) => has(i, 'trùng giờ')).length,
    status: items.filter((i) => has(i, 'Trạng thái')).length,
    license: items.filter((i) => has(i, 'Bằng lái')).length,
  };
};

export const AIAssistantPage: React.FC = () => {
  const { toast } = useToast();
  const { hasRole } = useAuth();
  const canUse = hasRole(AI_ROLES);

  const [text, setText] = useState('');
  const [isParsing, setIsParsing] = useState(false);
  const [parseError, setParseError] = useState<AIErrorInfo | null>(null);
  const [result, setResult] = useState<AIParseResponse | null>(null);
  const [form, setForm] = useState<FormState>(EMPTY_FORM);
  const [availability, setAvailability] = useState<AIAvailability | null>(null);
  const [availabilityStale, setAvailabilityStale] = useState(false);
  const [isChecking, setIsChecking] = useState(false);
  const [checkError, setCheckError] = useState<AIErrorInfo | null>(null);
  const [customers, setCustomers] = useState<Customer[]>([]);
  const [customersError, setCustomersError] = useState<string | null>(null);
  const [formError, setFormError] = useState<string | null>(null);
  const [confirmOpen, setConfirmOpen] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [confirmError, setConfirmError] = useState<AIErrorInfo | null>(null);
  const [created, setCreated] = useState<AIConfirmResponse | null>(null);
  // The exact draft shown in the dialog is the one sent: later list refreshes cannot change it.
  const [draft, setDraft] = useState<ConfirmDraft | null>(null);
  // Follow-up messages in the same draft conversation (TASK 20).
  const [followUp, setFollowUp] = useState('');
  const [history, setHistory] = useState<string[]>([]);
  // Synchronous guard: a second click in the same frame must not send a second request.
  const submittingRef = useRef(false);

  useEffect(() => {
    if (!canUse) return;
    customerService.getCustomers({ limit: 100 })
      .then((res) => setCustomers(res.items))
      .catch((err: unknown) => setCustomersError(getErrorMessage(err, 'Không tải được danh sách khách hàng')));
  }, [canUse]);

  const update = (patch: Partial<FormState>, affectsAvailability = false) => {
    setForm((f) => ({ ...f, ...patch }));
    setFormError(null);
    setConfirmError(null);
    if (affectsAvailability && availability) setAvailabilityStale(true);
  };

  const passengers = Number(form.passengerCount) || 0;
  const seats = Number(form.seats) || 0;
  const requiredSeats = Math.max(passengers, seats);
  const departureIso = form.departureDate && form.departureTime ? vnToIso(form.departureDate, form.departureTime) : '';
  const returnIso = form.returnDate && form.returnTime ? vnToIso(form.returnDate, form.returnTime) : '';
  const vehicles = availability?.vehicle_candidates ?? [];
  const drivers = availability?.driver_candidates ?? [];
  const selectedVehicle = vehicles.find((v) => v.id === form.vehicleId);
  const selectedDriver = drivers.find((d) => d.id === form.driverId);
  const selectedCustomer = customers.find((c) => c.id === form.customerId);

  const customerOptions = useMemo(() => {
    const matchIds = new Set(result?.customer_matches.map((m) => m.id) ?? []);
    return [...customers].sort((a, b) => Number(matchIds.has(b.id)) - Number(matchIds.has(a.id)));
  }, [customers, result]);

  const reset = () => {
    setResult(null);
    setAvailability(null);
    setAvailabilityStale(false);
    setForm(EMPTY_FORM);
    setFormError(null);
    setCheckError(null);
    setConfirmError(null);
    setCreated(null);
    setDraft(null);
    setParseError(null);
  };

  // ---- Step 1: parse ------------------------------------------------------
  const handleParse = async () => {
    if (isParsing) return;
    if (text.trim().length < 5) {
      setParseError({ kind: 'validation', status: null, retryable: false, title: 'Chưa có yêu cầu', message: 'Vui lòng nhập yêu cầu (ít nhất 5 ký tự).' });
      return;
    }
    reset();
    await runParse(text.trim(), null);
  };

  /**
   * One parse turn. A follow-up sends the current form (which the operator may
   * have edited) as context; the backend merges and re-validates (TASK 20).
   */
  const runParse = async (message: string, previous: FormState | null) => {
    setIsParsing(true);
    setParseError(null);
    try {
      const context: AIDraftContext | null = previous ? {
        origin: previous.pickupAddress, destination: previous.destination,
        departure_date: previous.departureDate || null, departure_clock: previous.departureTime || null,
        return_date: previous.returnDate || null, return_clock: previous.returnTime || null,
        passenger_count: Number(previous.passengerCount) || null, vehicle_capacity: Number(previous.seats) || null,
        vehicle_class: result?.extracted.vehicle_class ?? null, notes: previous.notes,
      } : null;
      const res = await aiService.parseBooking(message, context);
      const e = res.extracted;
      const ret = isoToVn(e.return_time);
      const candidates = res.availability;
      const rec = res.recommendation;
      const keepCustomer = previous?.customerId && !res.customer_matches.length ? previous.customerId : '';
      setResult(res);
      setAvailability(candidates);
      setAvailabilityStale(false);
      setForm({
        pickupAddress: e.origin ?? e.pickup_address ?? '',
        destination: e.destination ?? '',
        departureDate: e.departure_date ?? '',
        departureTime: e.departure_clock ?? '',
        returnDate: ret.date,
        // A clock without a day stays in the form; the day is asked for, not assumed.
        returnTime: ret.time || (e.return_clock ?? ''),
        passengerCount: e.passenger_count ? String(e.passenger_count) : '',
        seats: e.requested_seat_capacity ? String(e.requested_seat_capacity) : '',
        notes: e.notes ?? '',
        customerId: res.customer_matches.length === 1 ? res.customer_matches[0].id : keepCustomer,
        // Only ids the backend listed as eligible are preselected.
        vehicleId: rec?.vehicle_id && candidates?.vehicle_candidates.some((v) => v.id === rec.vehicle_id) ? rec.vehicle_id : '',
        driverId: rec?.driver_id && candidates?.driver_candidates.some((d) => d.id === rec.driver_id) ? rec.driver_id : '',
        tripStatus: previous?.tripStatus ?? DEFAULT_TRIP_STATUS,
      });
      if (previous) setHistory((h) => [...h, message]);
      else setHistory([message]);
    } catch (err: unknown) {
      setParseError(describeAIError(err));
    } finally {
      setIsParsing(false);
    }
  };

  const handleFollowUp = async () => {
    const message = followUp.trim();
    if (!message || isParsing || !result) return;
    await runParse(message, form);
    setFollowUp('');
  };

  // ---- alternative time slot (TASK 20) ---------------------------------------
  const applySlot = (slot: AITimeSlot) => {
    const dep = isoToVn(slot.departure_time);
    const ret = isoToVn(slot.return_time);
    update({ departureDate: dep.date, departureTime: dep.time, returnDate: ret.date, returnTime: ret.time, vehicleId: '', driverId: '' }, true);
  };

  // ---- Step 3: availability recheck ----------------------------------------
  const recheck = async (): Promise<AIAvailability | null> => {
    if (!departureIso) {
      setFormError('Cần ngày và giờ khởi hành để kiểm tra xe, tài xế.');
      return null;
    }
    if (requiredSeats < 1) {
      setFormError('Cần số khách để kiểm tra xe, tài xế.');
      return null;
    }
    if (requiredSeats > MAX_AVAILABILITY_SEATS) {
      setFormError(`Hệ thống chỉ kiểm tra được tối đa ${MAX_AVAILABILITY_SEATS} chỗ cho một xe.`);
      return null;
    }
    if (returnIso && returnIso <= departureIso) {
      setFormError('Giờ về phải sau giờ khởi hành.');
      return null;
    }
    setIsChecking(true);
    setFormError(null);
    setCheckError(null);
    try {
      const res = await aiService.checkAvailability({
        departureTime: departureIso, returnTime: returnIso || null, requiredSeats,
        vehicleClass: result?.extracted.vehicle_class, preferredSeatCapacity: seats || null,
      });
      setAvailability(res);
      setAvailabilityStale(false);
      setForm((f) => ({
        ...f,
        vehicleId: res.vehicle_candidates.some((v) => v.id === f.vehicleId) ? f.vehicleId : '',
        driverId: res.driver_candidates.some((d) => d.id === f.driverId) ? f.driverId : '',
      }));
      return res;
    } catch (err: unknown) {
      setCheckError(describeAIError(err));
      return null;
    } finally {
      setIsChecking(false);
    }
  };

  // ---- Step 4: confirm -----------------------------------------------------
  const validationMessage = (): string | null => {
    if (!form.customerId) return 'Chọn khách hàng cho đơn đặt.';
    if (form.pickupAddress.trim().length < 2) return 'Nhập điểm đón.';
    if (form.destination.trim().length < 2) return 'Nhập điểm đến.';
    if (!departureIso) return 'Nhập ngày và giờ khởi hành.';
    // The backend refuses a trip without it: it is when the vehicle and driver are free again.
    if (!returnIso) return 'Nhập ngày và giờ về (giờ kết thúc dự kiến) trước khi tạo chuyến.';
    if (returnIso <= departureIso) return 'Giờ về phải sau giờ khởi hành.';
    if (!(passengers >= 1)) return 'Nhập số khách.';
    if (!(seats >= 1)) return 'Nhập số chỗ xe yêu cầu.';
    if (availabilityStale || !availability) return 'Thông tin đã đổi: bấm "Kiểm tra lại" trước khi xác nhận.';
    if (!form.vehicleId) return 'Chọn xe trong danh sách hợp lệ.';
    if (!form.driverId) return 'Chọn tài xế trong danh sách hợp lệ.';
    if (!TRIP_STATUS_OPTIONS.includes(form.tripStatus)) return 'Chọn trạng thái chuyến hợp lệ.';
    return null;
  };

  const buildPayload = (): AIConfirmRequest => ({
    customer_id: form.customerId,
    pickup_address: form.pickupAddress.trim(),
    destination: form.destination.trim(),
    departure_time: departureIso,
    return_time: returnIso || null,
    passenger_count: passengers,
    requested_seat_capacity: seats,
    notes: form.notes.trim() || null,
    vehicle_id: form.vehicleId,
    driver_id: form.driverId,
    trip_status: form.tripStatus.trim(),
  });

  const openConfirm = () => {
    const message = validationMessage();
    if (message) {
      setFormError(message);
      return;
    }
    setConfirmError(null);
    setDraft({
      payload: buildPayload(),
      customerLabel: selectedCustomer ? `${selectedCustomer.fullName} · ${selectedCustomer.phone}` : form.customerId,
      vehicleLabel: selectedVehicle ? `${selectedVehicle.license_plate} (${selectedVehicle.seat_capacity} chỗ)` : form.vehicleId,
      driverLabel: selectedDriver?.full_name ?? form.driverId,
    });
    setConfirmOpen(true);
  };

  const handleConfirm = async () => {
    if (submittingRef.current || created || !draft) return;
    submittingRef.current = true;
    setIsSubmitting(true);
    setConfirmError(null);
    try {
      const res = await aiService.confirm(draft.payload);
      setCreated(res);
      setConfirmOpen(false);
      toast('success', `Đã tạo đơn đặt và chuyến đi (${res.vehicle_license_plate}).`);
    } catch (err: unknown) {
      const info = describeAIError(err);
      setConfirmError(info);
      // Vehicle/driver may have just become unavailable: refresh the lists from the backend.
      if (info.kind === 'conflict' || info.kind === 'not_found') void recheck();
    } finally {
      submittingRef.current = false;
      setIsSubmitting(false);
    }
  };

  if (!canUse) {
    return (
      <EmptyState
        icon={XCircle}
        title="Không đủ quyền"
        description="Chỉ tài khoản ADMIN hoặc STAFF được dùng Trợ lý AI và xác nhận tạo đơn."
      />
    );
  }

  const blockingMissing = result ? result.missing_fields.filter((f) => !isCustomerField(f)) : [];
  const noVehicle = !!availability && availability.vehicle_candidates.length === 0;
  const noDriver = !!availability && availability.driver_candidates.length === 0;

  return (
    <div className="space-y-6">
      <PageHeader
        title="Trợ lý AI điều hành"
        breadcrumb={[{ label: 'Vận hành' }]}
        description="Nhập yêu cầu bằng tiếng Việt. AI đọc yêu cầu, hệ thống kiểm tra xe và tài xế thực tế, AI đề xuất phương án. Không có dữ liệu nào được tạo cho tới khi bạn xác nhận. Giờ theo giờ Việt Nam (GMT+7)."
      />

      {/* Step 1 – input */}
      <Card className="border-teal-200 dark:border-teal-900">
        <CardContent className="p-4 space-y-3">
          <label htmlFor="ai-request" className="text-sm font-medium">Yêu cầu của bạn</label>
          <Textarea
            id="ai-request"
            rows={3}
            maxLength={2000}
            value={text}
            disabled={isParsing}
            onChange={(e) => setText(e.target.value)}
            onKeyDown={(e) => { if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) void handleParse(); }}
            placeholder="Ví dụ: Tạo chuyến Thái Nguyên đi Hà Nội ngày mai lúc 7 giờ sáng, 25 khách."
          />
          <div className="flex flex-col sm:flex-row sm:items-center gap-2 justify-between">
            <div className="flex flex-wrap gap-1.5" aria-label="Câu mẫu">
              {EXAMPLES.map((ex) => (
                <button
                  key={ex}
                  type="button"
                  disabled={isParsing}
                  onClick={() => setText(ex)}
                  className="text-xs px-2 py-1 rounded-md border bg-muted/40 hover:bg-muted text-muted-foreground text-left focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:opacity-50"
                >
                  {ex}
                </button>
              ))}
            </div>
            <Button variant="ai" onClick={() => void handleParse()} isLoading={isParsing} disabled={isParsing} className="gap-1.5 shrink-0">
              {!isParsing && <Sparkles className="w-4 h-4" aria-hidden="true" />}
              Phân tích bằng AI
            </Button>
          </div>
        </CardContent>
      </Card>

      {/* Page states */}
      {!result && !isParsing && !parseError && !created && (
        <EmptyState
          icon={MessageSquareText}
          title="Chưa có yêu cầu"
          description="Nhập yêu cầu hoặc chọn một câu mẫu, rồi bấm “Phân tích bằng AI”."
          className="py-10"
        />
      )}

      {isParsing && (
        <Card role="status" aria-live="polite">
          <CardContent className="p-6 flex items-center gap-3 text-sm text-muted-foreground">
            <Loader2 className="w-5 h-5 animate-spin text-teal-600 motion-reduce:animate-none" aria-hidden="true" />
            AI đang đọc yêu cầu, hệ thống đang kiểm tra xe và tài xế thực tế...
          </CardContent>
        </Card>
      )}

      {parseError && !isParsing && (
        <ErrorState
          title={parseError.title}
          message={parseError.message}
          onRetry={parseError.retryable ? () => void handleParse() : undefined}
        />
      )}

      {created && <CreatedCard created={created} onNew={() => { reset(); setText(''); }} />}

      {result && !result.is_booking_request && history.length <= 1 && !created && (
        <Card>
          <CardContent className="p-4 text-sm flex gap-2">
            <Info className="w-4 h-4 mt-0.5 text-blue-600 shrink-0" aria-hidden="true" />
            <span>{result.clarification || 'Yêu cầu này không phải là đặt/tạo chuyến xe.'}</span>
          </CardContent>
        </Card>
      )}

      {result && !created && (
        <Card>
          <CardContent className="p-4 space-y-2">
            {history.length > 1 && (
              <ol className="text-xs text-muted-foreground space-y-0.5" aria-label="Các tin nhắn đã gửi">
                {history.map((h, i) => <li key={`${i}-${h}`}>{i + 1}. {h}</li>)}
              </ol>
            )}
            <form className="flex gap-2" onSubmit={(e) => { e.preventDefault(); void handleFollowUp(); }}>
              <label htmlFor="ai-follow-up" className="sr-only">Bổ sung hoặc sửa yêu cầu</label>
              <Input id="ai-follow-up" value={followUp} maxLength={2000} disabled={isParsing}
                placeholder='Bổ sung hoặc sửa bằng lời, ví dụ: "đổi sang 8h30", "thêm 5 khách", "về lúc 18h"'
                onChange={(e) => setFollowUp(e.target.value)} />
              <Button type="submit" variant="outline" disabled={isParsing || followUp.trim().length < 2} isLoading={isParsing} className="shrink-0">
                Gửi bổ sung
              </Button>
            </form>
            <p className="text-[11px] text-muted-foreground">Bản nháp hiện tại (kể cả phần bạn đã sửa tay) được gửi kèm; AI chỉ đổi phần bạn nhắc tới.</p>
            {history.length > 1 && !result.is_booking_request && result.clarification && (
              <p className="text-xs text-foreground flex gap-1.5"><Info className="w-3.5 h-3.5 mt-0.5 text-blue-600 shrink-0" aria-hidden="true" />{result.clarification}</p>
            )}
          </CardContent>
        </Card>
      )}

      {result && (result.is_booking_request || history.length > 1) && !created && (
        <>
          <ResultSummary
            result={result}
            blockingMissing={blockingMissing}
            availability={availability}
            noVehicle={noVehicle}
            noDriver={noDriver}
          />

          <div className="grid grid-cols-1 xl:grid-cols-2 gap-6">
            {/* Step 2 – extracted data, editable */}
            <Card>
              <CardHeader className="p-4 pb-2">
                <CardTitle className="text-sm">1. AI hiểu yêu cầu như sau (bạn có thể sửa)</CardTitle>
              </CardHeader>
              <CardContent className="p-4 pt-1 space-y-3 text-sm">
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                  <Field id="ai-pickup" label="Điểm đi / điểm đón *">
                    <Input id="ai-pickup" value={form.pickupAddress} onChange={(e) => update({ pickupAddress: e.target.value })} />
                  </Field>
                  <Field id="ai-destination" label="Điểm đến *">
                    <Input id="ai-destination" value={form.destination} onChange={(e) => update({ destination: e.target.value })} />
                  </Field>
                  <Field id="ai-dep-date" label="Ngày khởi hành *">
                    <Input id="ai-dep-date" type="date" value={form.departureDate} onChange={(e) => update({ departureDate: e.target.value }, true)} />
                  </Field>
                  <Field id="ai-dep-time" label="Giờ khởi hành *">
                    <Input id="ai-dep-time" type="time" value={form.departureTime} onChange={(e) => update({ departureTime: e.target.value }, true)} />
                  </Field>
                  <Field id="ai-ret-date" label="Ngày về *">
                    <Input id="ai-ret-date" type="date" value={form.returnDate} onChange={(e) => update({ returnDate: e.target.value }, true)} />
                  </Field>
                  <Field id="ai-ret-time" label="Giờ về *">
                    <Input id="ai-ret-time" type="time" value={form.returnTime} onChange={(e) => update({ returnTime: e.target.value }, true)} />
                  </Field>
                  <Field id="ai-passengers" label="Số khách *">
                    <Input id="ai-passengers" type="number" min={1} value={form.passengerCount} onChange={(e) => update({ passengerCount: e.target.value }, true)} />
                  </Field>
                  <Field id="ai-seats" label="Số chỗ xe yêu cầu *" hint={result.extracted.vehicle_class ? `AI đọc được loại xe: ${result.extracted.vehicle_class}` : undefined}>
                    <div className="flex gap-2">
                      <Input id="ai-seats" type="number" min={1} value={form.seats} onChange={(e) => update({ seats: e.target.value }, true)} />
                      {selectedVehicle && String(selectedVehicle.seat_capacity) !== form.seats && (
                        <Button type="button" variant="outline" size="sm" className="h-9 shrink-0 text-xs"
                          onClick={() => update({ seats: String(selectedVehicle.seat_capacity) }, true)}>
                          = xe đã chọn ({selectedVehicle.seat_capacity})
                        </Button>
                      )}
                    </div>
                  </Field>
                </div>
                <Field id="ai-customer" label="Khách hàng *">
                  <Select id="ai-customer" value={form.customerId} onChange={(e) => update({ customerId: e.target.value })}>
                    <option value="">— Chọn khách hàng —</option>
                    {customerOptions.map((c) => {
                      const match = result.customer_matches.find((m) => m.id === c.id);
                      return <option key={c.id} value={c.id}>{c.fullName} · {c.phone}{match ? ` (khớp theo ${match.matched_by === 'phone' ? 'SĐT' : 'tên'})` : ''}</option>;
                    })}
                  </Select>
                  {(result.extracted.customer_name || result.extracted.customer_phone) && (
                    <p className="text-xs text-muted-foreground">
                      AI đọc được: {[result.extracted.customer_name, result.extracted.customer_phone].filter(Boolean).join(' · ')}
                      {result.customer_matches.length === 0 && ' — chưa có khách hàng trùng khớp.'}
                    </p>
                  )}
                  {!customersError && customers.length === 0 && (
                    <p className="text-xs text-amber-800 dark:text-amber-300">
                      Hệ thống chưa có khách hàng nào. <Link to="/admin/customers" className="underline">Tạo khách hàng</Link> trước khi xác nhận.
                    </p>
                  )}
                  {customersError && <p className="text-xs text-rose-700 dark:text-rose-400" role="alert">{customersError}</p>}
                </Field>
                <Field id="ai-notes" label="Ghi chú">
                  <Textarea id="ai-notes" rows={2} value={form.notes} onChange={(e) => update({ notes: e.target.value })} />
                </Field>
                <p className="text-[11px] text-muted-foreground">Model: {result.model}</p>
              </CardContent>
            </Card>

            {/* Step 2/3 – recommendation and availability */}
            <Card className="border-teal-200 dark:border-teal-900">
              <CardHeader className="p-4 pb-2 flex flex-row items-center justify-between space-y-0">
                <CardTitle className="text-sm">2. Đề xuất phương án</CardTitle>
                <Button variant="outline" size="sm" className="h-8 text-xs gap-1" onClick={() => void recheck()} isLoading={isChecking} disabled={isChecking}>
                  {!isChecking && <RefreshCw className="w-3.5 h-3.5" aria-hidden="true" />} {availability ? 'Kiểm tra lại' : 'Kiểm tra xe & tài xế'}
                </Button>
              </CardHeader>
              <CardContent className="p-4 pt-1 space-y-3 text-sm">
                {result.recommendation ? (
                  <div className="rounded-md bg-teal-50 dark:bg-teal-950/30 border border-teal-200 dark:border-teal-900 p-3 space-y-1">
                    <p className="text-xs font-semibold text-teal-800 dark:text-teal-300 flex items-center gap-1.5">
                      <Sparkles className="w-3.5 h-3.5" aria-hidden="true" />
                      {result.recommendation.source === 'ai' ? 'AI đề xuất' : 'Đề xuất theo quy tắc dự phòng (AI không đưa ra phương án hợp lệ)'}
                    </p>
                    <RecommendedPair result={result} />
                    <p className="text-sm text-foreground"><span className="text-muted-foreground">Lý do: </span>{result.recommendation.reasoning}</p>
                  </div>
                ) : (
                  <p className="text-xs text-muted-foreground">
                    Chưa có đề xuất: cần đủ ngày giờ khởi hành, số khách và ít nhất một xe, một tài xế hợp lệ.
                  </p>
                )}

                {availabilityStale && (
                  <p className="text-xs text-amber-800 dark:text-amber-300 flex gap-1.5" role="status">
                    <AlertTriangle className="w-3.5 h-3.5 shrink-0 mt-0.5" aria-hidden="true" />
                    Thời gian hoặc số chỗ đã thay đổi. Bấm "Kiểm tra lại" để cập nhật danh sách xe và tài xế.
                  </p>
                )}

                {checkError && (
                  <ErrorState variant="inline" title={checkError.title} message={checkError.message}
                    onRetry={checkError.retryable ? () => void recheck() : undefined} />
                )}

                {availability && (
                  <>
                    <p className="text-xs text-muted-foreground">
                      Khung giờ kiểm tra: {formatVnDateTime(availability.window_start)} → {availability.window_end ? formatVnDateTime(availability.window_end) : NO_TRIP_END} · cần ≥ {availability.required_seats} chỗ
                    </p>
                    {!availability.window_end && (
                      <p className="text-xs text-amber-700 dark:text-amber-400 flex gap-1.5">
                        <AlertTriangle className="w-3.5 h-3.5 shrink-0 mt-0.5" aria-hidden="true" />
                        Danh sách dưới đây chỉ được kiểm tra tại thời điểm khởi hành. Nhập ngày và giờ về rồi bấm "Kiểm tra lại" trước khi xác nhận.
                      </p>
                    )}
                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                      <div className="space-y-1">
                        <label htmlFor="ai-vehicle" className="text-xs font-medium flex items-center gap-1"><Bus className="w-3.5 h-3.5" aria-hidden="true" /> Xe ({vehicles.length} hợp lệ)</label>
                        <Select id="ai-vehicle" value={form.vehicleId} onChange={(e) => update({ vehicleId: e.target.value })} disabled={vehicles.length === 0}>
                          <option value="">{vehicles.length ? '— Chọn xe —' : 'Không có xe hợp lệ'}</option>
                          {vehicles.map((v) => (
                            <option key={v.id} value={v.id}>
                              {v.license_plate} · {v.seat_capacity} chỗ · {v.score} điểm{v.id === result.recommendation?.vehicle_id ? ' (đề xuất)' : ''}{v.warnings.length ? ' ⚠' : ''}
                            </option>
                          ))}
                        </Select>
                        {selectedVehicle?.warnings.map((w) => (
                          <p key={w} className="text-xs text-amber-800 dark:text-amber-300">⚠ {w}</p>
                        ))}
                        {selectedVehicle && <ScoreBreakdown vehicle={selectedVehicle} />}
                      </div>
                      <div className="space-y-1">
                        <label htmlFor="ai-driver" className="text-xs font-medium flex items-center gap-1"><UserCheck className="w-3.5 h-3.5" aria-hidden="true" /> Tài xế ({drivers.length} hợp lệ)</label>
                        <Select id="ai-driver" value={form.driverId} onChange={(e) => update({ driverId: e.target.value })} disabled={drivers.length === 0}>
                          <option value="">{drivers.length ? '— Chọn tài xế —' : 'Không có tài xế hợp lệ'}</option>
                          {drivers.map((d) => (
                            <option key={d.id} value={d.id}>
                              {d.full_name} · hạng {d.license_class}{d.id === result.recommendation?.driver_id ? ' (đề xuất)' : ''}
                            </option>
                          ))}
                        </Select>
                      </div>
                    </div>

                    {result.alternative_slots.length > 0 && (
                      <div className="rounded-md border border-sky-200 bg-sky-50/60 p-3 dark:border-sky-900 dark:bg-sky-950/30">
                        <p className="text-xs font-semibold text-foreground">Khung giờ gần nhất còn xe và tài xế</p>
                        <p className="text-[11px] text-muted-foreground">Dời nguyên khung giờ, giữ thời lượng chuyến. Chọn một khung chỉ sửa biểu mẫu; hệ thống kiểm tra lại trước khi tạo.</p>
                        <ul className="mt-2 space-y-1.5">
                          {result.alternative_slots.map((s) => (
                            <li key={s.departure_time} className="flex flex-wrap items-center justify-between gap-2 text-xs">
                              <span>
                                {formatVnDateTime(s.departure_time)}{s.return_time ? ` → ${formatVnDateTime(s.return_time)}` : ''}
                                <span className="text-muted-foreground"> ({s.offset_hours > 0 ? '+' : ''}{s.offset_hours} giờ · {s.vehicle_count} xe, {s.driver_count} tài xế)</span>
                              </span>
                              <Button type="button" size="sm" variant="outline" className="h-7 text-xs" onClick={() => applySlot(s)}>Dùng khung này</Button>
                            </li>
                          ))}
                        </ul>
                      </div>
                    )}

                    <ExcludedList title="Xe bị loại" items={availability.excluded_vehicles} />
                    <ExcludedList title="Tài xế bị loại" items={availability.excluded_drivers} />

                    <ul className="text-[11px] text-muted-foreground list-disc pl-4 space-y-0.5">
                      {availability.notes.map((n) => <li key={n}>{n}</li>)}
                    </ul>
                  </>
                )}

                <div className="space-y-1">
                  <label htmlFor="ai-trip-status" className="text-xs font-medium">Trạng thái chuyến khi tạo *</label>
                  <select id="ai-trip-status" value={form.tripStatus}
                    onChange={(e) => update({ tripStatus: e.target.value })}
                    className="h-9 w-full sm:w-48 rounded-md border bg-background px-2 text-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring">
                    {TRIP_STATUS_OPTIONS.map((s) => <option key={s} value={s}>{TRIP_STATUS_LABELS[s]}</option>)}
                  </select>
                  <p className="text-[11px] text-muted-foreground">
                    Chuyến mới mặc định là "{TRIP_STATUS_LABELS[DEFAULT_TRIP_STATUS]}". Backend chỉ nhận các trạng thái trong danh sách.
                  </p>
                </div>

                {formError && <p className="text-sm text-rose-700 dark:text-rose-400" role="alert">{formError}</p>}

                <Button className="w-full" onClick={openConfirm} disabled={isChecking || isSubmitting}>
                  Xem lại và xác nhận tạo đơn + chuyến
                </Button>
              </CardContent>
            </Card>
          </div>
        </>
      )}

      {/* Step 4 – human confirmation */}
      <Dialog open={confirmOpen} onOpenChange={(open) => { if (!isSubmitting) { setConfirmOpen(open); if (!open) setConfirmError(null); } }}>
        <DialogContent className="max-w-md">
          <DialogHeader>
            <DialogTitle>Xác nhận tạo dữ liệu</DialogTitle>
            <DialogDescription>
              Hệ thống sẽ kiểm tra lại toàn bộ điều kiện, rồi tạo 1 đơn đặt (PENDING) và 1 chuyến đi trong cùng một giao dịch.
              AI không tự thực hiện bước này.
            </DialogDescription>
          </DialogHeader>
          {draft && (
            <dl className="grid grid-cols-[auto,1fr] gap-x-3 gap-y-1.5 text-sm">
              <dt className="text-muted-foreground">Khách hàng</dt><dd>{draft.customerLabel}</dd>
              <dt className="text-muted-foreground">Lộ trình</dt><dd>{draft.payload.pickup_address} → {draft.payload.destination}</dd>
              <dt className="text-muted-foreground">Khởi hành</dt><dd>{formatVnDateTime(draft.payload.departure_time)}</dd>
              <dt className="text-muted-foreground">Giờ về</dt><dd>{draft.payload.return_time ? formatVnDateTime(draft.payload.return_time) : 'Chưa có'}</dd>
              <dt className="text-muted-foreground">Số khách / chỗ</dt><dd>{draft.payload.passenger_count} khách · yêu cầu {draft.payload.requested_seat_capacity} chỗ</dd>
              <dt className="text-muted-foreground">Xe</dt><dd>{draft.vehicleLabel}</dd>
              <dt className="text-muted-foreground">Tài xế</dt><dd>{draft.driverLabel}</dd>
              <dt className="text-muted-foreground">Trạng thái chuyến</dt><dd className="font-mono text-xs">{draft.payload.trip_status}</dd>
            </dl>
          )}
          {isSubmitting && (
            <p className="text-xs text-muted-foreground flex items-center gap-1.5" role="status">
              <Loader2 className="w-3.5 h-3.5 animate-spin motion-reduce:animate-none" aria-hidden="true" /> Đang xác nhận với hệ thống...
            </p>
          )}
          {confirmError && (
            <div role="alert" className="rounded-md border border-rose-200 bg-rose-50 dark:bg-rose-950/30 dark:border-rose-900 p-3 text-sm text-rose-800 dark:text-rose-200 space-y-1">
              <p className="font-semibold flex items-center gap-1.5"><XCircle className="w-4 h-4" aria-hidden="true" /> Xác nhận thất bại: {confirmError.title}</p>
              <p>{confirmError.message}</p>
              {(confirmError.kind === 'conflict' || confirmError.kind === 'not_found') && (
                <p className="text-xs">Danh sách xe và tài xế đã được kiểm tra lại. Bấm "Quay lại" để chọn phương án khác. Chưa có dữ liệu nào được tạo.</p>
              )}
            </div>
          )}
          <DialogFooter className="gap-2">
            <Button variant="outline" onClick={() => { setConfirmOpen(false); setConfirmError(null); }} disabled={isSubmitting}>Quay lại</Button>
            <Button
              onClick={() => void handleConfirm()}
              isLoading={isSubmitting}
              disabled={isSubmitting || !!created || (!!confirmError && !confirmError.retryable)}
            >
              {confirmError?.retryable ? 'Thử xác nhận lại' : 'Xác nhận tạo'}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
};

const Field: React.FC<{ id: string; label: string; hint?: string; children: React.ReactNode }> = ({ id, label, hint, children }) => (
  <div className="space-y-1">
    <label htmlFor={id} className="text-xs font-medium">{label}</label>
    {children}
    {hint && <p className="text-[11px] text-muted-foreground">{hint}</p>}
  </div>
);

/** Overall state of the analysis: needs info / no vehicle / no driver / plan available. */
const ResultSummary: React.FC<{
  result: AIParseResponse;
  blockingMissing: string[];
  availability: AIAvailability | null;
  noVehicle: boolean;
  noDriver: boolean;
}> = ({ result, blockingMissing, availability, noVehicle, noDriver }) => {
  const vehicleReasons = availability ? summarizeReasons(availability.excluded_vehicles) : null;
  const driverReasons = availability ? summarizeReasons(availability.excluded_drivers) : null;
  const ok = availability && !noVehicle && !noDriver;

  return (
    <div className="space-y-3">
      {ok && (
        <div role="status" className="rounded-md border border-emerald-200 bg-emerald-50 dark:bg-emerald-950/30 dark:border-emerald-900 p-3 text-sm text-emerald-800 dark:text-emerald-200 flex gap-2">
          <CheckCircle2 className="w-4 h-4 mt-0.5 shrink-0" aria-hidden="true" />
          <span>Có phương án phù hợp: {availability.vehicle_candidates.length} xe và {availability.driver_candidates.length} tài xế hợp lệ trong khung giờ này.</span>
        </div>
      )}

      {(noVehicle || noDriver) && (
        <div role="alert" className="rounded-md border border-rose-200 bg-rose-50 dark:bg-rose-950/30 dark:border-rose-900 p-3 text-sm text-rose-800 dark:text-rose-200 space-y-1">
          {noVehicle && (
            <p className="flex gap-2"><Bus className="w-4 h-4 mt-0.5 shrink-0" aria-hidden="true" />
              <span><strong>Không có xe phù hợp.</strong>{vehicleReasons && <ReasonCounts counts={vehicleReasons} />}</span></p>
          )}
          {noDriver && (
            <p className="flex gap-2"><UserCheck className="w-4 h-4 mt-0.5 shrink-0" aria-hidden="true" />
              <span><strong>Không có tài xế phù hợp.</strong>{driverReasons && <ReasonCounts counts={driverReasons} />}</span></p>
          )}
        </div>
      )}

      {ok && vehicleReasons && (vehicleReasons.seats > 0 || vehicleReasons.busy > 0 || (driverReasons?.busy ?? 0) > 0) && (
        <p className="text-xs text-muted-foreground">
          Đã loại: {[
            vehicleReasons.seats ? `${vehicleReasons.seats} xe không đủ chỗ` : '',
            vehicleReasons.busy ? `${vehicleReasons.busy} xe đã bận` : '',
            driverReasons?.busy ? `${driverReasons.busy} tài xế đã bận` : '',
          ].filter(Boolean).join(' · ')}. Xem chi tiết ở mục "Xe bị loại" / "Tài xế bị loại".
        </p>
      )}

      {(blockingMissing.length > 0 || result.clarification_questions.length > 0) && (
        <div className="rounded-md border border-blue-200 bg-blue-50 dark:bg-blue-950/30 dark:border-blue-900 p-3 text-sm text-blue-900 dark:text-blue-200 space-y-2">
          <p className="font-semibold flex items-center gap-1.5"><HelpCircle className="w-4 h-4" aria-hidden="true" /> Cần bổ sung thông tin</p>
          {result.missing_fields.length > 0 && (
            <div className="flex flex-wrap gap-1.5" aria-label="Thông tin còn thiếu">
              {result.missing_fields.map((f) => (
                <span key={f} className="text-xs rounded-full border border-blue-300 dark:border-blue-800 px-2 py-0.5">{f}</span>
              ))}
            </div>
          )}
          {result.clarification_questions.length > 0 && (
            <ul className="list-disc pl-5 space-y-0.5 text-sm">
              {result.clarification_questions.map((q) => <li key={q}>{q}</li>)}
            </ul>
          )}
          <p className="text-xs">Điền thông tin vào biểu mẫu bên dưới rồi bấm "Kiểm tra xe & tài xế", hoặc viết lại yêu cầu đầy đủ hơn.</p>
        </div>
      )}

      {result.warnings.length > 0 && (
        <ul aria-label="Cảnh báo" className="space-y-1 rounded-md border border-amber-200 bg-amber-50 dark:bg-amber-950/30 dark:border-amber-900 p-3 text-xs text-amber-800 dark:text-amber-300">
          {result.warnings.map((w) => (
            <li key={w} className="flex gap-1.5"><AlertTriangle className="w-3.5 h-3.5 shrink-0 mt-0.5" aria-hidden="true" />{w}</li>
          ))}
        </ul>
      )}
    </div>
  );
};

const ReasonCounts: React.FC<{ counts: ReturnType<typeof summarizeReasons> }> = ({ counts }) => {
  const parts = [
    counts.seats ? `${counts.seats} không đủ chỗ` : '',
    counts.busy ? `${counts.busy} đã bận (trùng giờ)` : '',
    counts.status ? `${counts.status} trạng thái không cho phép` : '',
    counts.license ? `${counts.license} bằng lái hết hạn` : '',
  ].filter(Boolean);
  return parts.length ? <> Lý do: {parts.join(' · ')}.</> : <> Hệ thống chưa có dữ liệu phù hợp.</>;
};

/** The recommended vehicle and driver, looked up in the backend's candidate lists. */
const RecommendedPair: React.FC<{ result: AIParseResponse }> = ({ result }) => {
  const rec = result.recommendation;
  const vehicle = result.availability?.vehicle_candidates.find((v) => v.id === rec?.vehicle_id);
  const driver = result.availability?.driver_candidates.find((d) => d.id === rec?.driver_id);
  return (
    <dl className="grid grid-cols-[auto,1fr] gap-x-3 gap-y-0.5 text-sm">
      <dt className="text-muted-foreground flex items-center gap-1"><Bus className="w-3.5 h-3.5" aria-hidden="true" /> Xe</dt>
      <dd className="font-medium">{vehicle ? `${vehicle.license_plate} · ${vehicle.seat_capacity} chỗ · ${vehicle.vehicle_type}` : '—'}</dd>
      <dt className="text-muted-foreground flex items-center gap-1"><UserCheck className="w-3.5 h-3.5" aria-hidden="true" /> Tài xế</dt>
      <dd className="font-medium">{driver ? `${driver.full_name} · hạng ${driver.license_class}` : '—'}</dd>
    </dl>
  );
};

const CreatedCard: React.FC<{ created: AIConfirmResponse; onNew: () => void }> = ({ created, onNew }) => (
  <Card className="border-emerald-300 dark:border-emerald-800" role="status">
    <CardContent className="p-4 text-sm space-y-3">
      <p className="flex items-center gap-2 font-semibold text-emerald-800 dark:text-emerald-300">
        <CheckCircle2 className="w-5 h-5" aria-hidden="true" /> Tạo đơn thành công
      </p>
      <dl className="grid grid-cols-[auto,1fr] gap-x-3 gap-y-1">
        <dt className="text-muted-foreground">Mã đơn đặt</dt><dd className="font-mono text-xs break-all">{created.booking_id} · {created.booking_status}</dd>
        <dt className="text-muted-foreground">Mã chuyến đi</dt><dd className="font-mono text-xs break-all">{created.trip_id} · {created.trip_status}</dd>
        <dt className="text-muted-foreground">Xe</dt><dd>{created.vehicle_license_plate}</dd>
        <dt className="text-muted-foreground">Tài xế</dt><dd>{created.driver_name ?? '—'}</dd>
        <dt className="text-muted-foreground">Khởi hành</dt><dd>{formatVnDateTime(created.departure_time)}</dd>
        <dt className="text-muted-foreground">Giờ về</dt><dd>{created.return_time ? formatVnDateTime(created.return_time) : 'Chưa có'}</dd>
      </dl>
      <div className="flex flex-wrap gap-2">
        <Link to="/admin/bookings" className={buttonVariants({ variant: 'outline', size: 'sm' })}>Xem đơn đặt <ExternalLink className="w-3 h-3 ml-1" aria-hidden="true" /></Link>
        <Link to="/admin/trips" className={buttonVariants({ variant: 'outline', size: 'sm' })}>Xem chuyến đi <ExternalLink className="w-3 h-3 ml-1" aria-hidden="true" /></Link>
        <Button size="sm" variant="ai" className="gap-1" onClick={onNew}><Plus className="w-3.5 h-3.5" aria-hidden="true" /> Tạo yêu cầu mới</Button>
      </div>
    </CardContent>
  </Card>
);

const ExcludedList: React.FC<{ title: string; items: AIExcludedResource[] }> = ({ title, items }) => {
  if (items.length === 0) return null;
  return (
    <details className="group rounded-md border text-xs">
      <summary className="cursor-pointer list-none px-3 py-2 flex items-center justify-between text-muted-foreground hover:bg-muted/40 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring rounded-md">
        <span>{title} ({items.length})</span>
        <ChevronDown className={cn('w-3.5 h-3.5 transition-transform group-open:rotate-180 motion-reduce:transition-none')} aria-hidden="true" />
      </summary>
      <ul className="px-3 pb-2 space-y-1">
        {items.map((item) => (
          <li key={item.id}><span className="font-medium text-foreground">{item.label}</span>: {item.reasons.join('; ')}</li>
        ))}
      </ul>
    </details>
  );
};

/** Backend ranking score of the selected vehicle, with its parts (TASK 20). Weights are proposals. */
const ScoreBreakdown: React.FC<{ vehicle: AIVehicleCandidate }> = ({ vehicle }) => (
  <details className="text-xs">
    <summary className="cursor-pointer text-muted-foreground">Điểm phù hợp {vehicle.score}/100 – xem cách tính</summary>
    <ul className="mt-1 space-y-0.5">
      {vehicle.score_breakdown.map((c) => (
        <li key={c.criterion} className="flex justify-between gap-2">
          <span>{c.label} <span className="text-muted-foreground">(trọng số {c.weight}) – {c.note}</span></span>
          <span className="tabular-nums">{Math.round(c.value * 100)}%</span>
        </li>
      ))}
    </ul>
    <p className="mt-1 text-[11px] text-muted-foreground">Chỉ dùng để sắp xếp các xe đã đạt mọi điều kiện; trọng số là đề xuất, chưa phải chính sách.</p>
  </details>
);