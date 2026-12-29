import { ApiError, apiClient } from '@/lib/api-client';

/**
 * Wire types for /api/v1/ai (TASK 17), mirrored from backend/app/schemas/ai.py.
 * parse-booking and availability are read-only. confirm is the only write path:
 * the backend re-checks everything and creates Booking (PENDING) + Trip in one
 * transaction.
 */

export interface AIScoreComponent {
  criterion: 'capacity_fit' | 'documents' | 'preference';
  label: string;
  weight: number;
  /** 0..1 */
  value: number;
  note: string;
}

export interface AIVehicleCandidate {
  id: string;
  license_plate: string;
  vehicle_type: string;
  seat_capacity: number;
  status: string;
  registration_expiry: string | null;
  insurance_expiry: string | null;
  warnings: string[];
  /** 0..100 ranking among vehicles that already pass every hard rule (TASK 20). */
  score: number;
  score_breakdown: AIScoreComponent[];
}

export interface AITimeSlot {
  departure_time: string;
  return_time: string | null;
  offset_hours: number;
  vehicle_count: number;
  driver_count: number;
  best_vehicle_score: number;
}

export interface AITimeSlotsResponse {
  requested_departure: string;
  requested_return: string | null;
  slots: AITimeSlot[];
  notes: string[];
}

/**
 * The draft the user currently sees, sent back with a follow-up message so the
 * model only changes what the new message mentions (TASK 20). Clock = HH:MM VN time.
 */
export interface AIDraftContext {
  origin?: string | null;
  destination?: string | null;
  departure_date?: string | null;
  departure_clock?: string | null;
  return_date?: string | null;
  return_clock?: string | null;
  passenger_count?: number | null;
  vehicle_capacity?: number | null;
  vehicle_class?: string | null;
  customer_name?: string | null;
  customer_phone?: string | null;
  notes?: string | null;
}

export interface AIDriverCandidate {
  id: string;
  full_name: string;
  license_class: string;
  license_expiry: string;
  status: string;
}

export interface AIExcludedResource {
  id: string;
  label: string;
  reasons: string[];
}

export interface AIAvailability {
  window_start: string;
  /** null: no return time was given, only the departure was checked. */
  window_end: string | null;
  required_seats: number;
  vehicle_candidates: AIVehicleCandidate[];
  driver_candidates: AIDriverCandidate[];
  excluded_vehicles: AIExcludedResource[];
  excluded_drivers: AIExcludedResource[];
  notes: string[];
}

export interface AIExtractedBooking {
  origin: string | null;
  pickup_address: string | null;
  destination: string | null;
  /** YYYY-MM-DD, Asia/Ho_Chi_Minh. */
  departure_date: string | null;
  /** HH:MM, Asia/Ho_Chi_Minh. */
  departure_clock: string | null;
  /** Full datetime with +07:00 offset, composed by the backend. */
  departure_time: string | null;
  return_time: string | null;
  /** TASK 23: return clock (HH:MM) read without a return date; customers are asked for the date. */
  return_clock?: string | null;
  passenger_count: number | null;
  vehicle_capacity: number | null;
  requested_seat_capacity: number | null;
  vehicle_class: string | null;
  customer_name: string | null;
  customer_phone: string | null;
  notes: string | null;
}

export interface AICustomerMatch {
  id: string;
  full_name: string;
  phone: string;
  matched_by: 'phone' | 'name';
}

export interface AIRecommendation {
  vehicle_id: string | null;
  driver_id: string | null;
  reasoning: string;
  source: 'ai' | 'rule';
}

export interface AIParseResponse {
  input_text: string;
  is_booking_request: boolean;
  clarification: string | null;
  extracted: AIExtractedBooking;
  missing_fields: string[];
  clarification_questions: string[];
  warnings: string[];
  availability: AIAvailability | null;
  customer_matches: AICustomerMatch[];
  recommendation: AIRecommendation | null;
  alternative_slots: AITimeSlot[];
  model: string;
  requires_confirmation: boolean;
}

/** Customer conversation turn: only the caller's own draft, no fleet data. */
export interface AICustomerDraftResponse {
  is_booking_request: boolean;
  clarification: string | null;
  extracted: AIExtractedBooking;
  missing_fields: string[];
  clarification_questions: string[];
  warnings: string[];
  model: string;
  requires_confirmation: boolean;
}

export interface AIUsageRow {
  feature: string;
  model: string;
  calls: number;
  failures: number;
  failure_statuses: Record<string, number>;
  prompt_tokens: number;
  output_tokens: number;
  thinking_tokens: number;
  total_tokens: number;
  calls_without_usage: number;
  /** TASK 23: identical requests answered from the duplicate cache (no provider call, no tokens). */
  reused_calls?: number;
}

export interface AIUsageResponse {
  since: string;
  rows: AIUsageRow[];
  total_tokens: number;
  rate_limit_per_user: number;
  rate_limit_per_ip?: number;
  rate_limit_window_seconds: number;
  /** TASK 23 cost limits in force (technical settings). */
  max_output_tokens?: number;
  thinking_budget?: number;
  max_prompt_chars?: number;
  dedup_ttl_seconds?: number;
  note: string;
}

/** Drop empty values so the backend's extra="forbid" schema gets only real fields. */
const compactContext = (ctx: AIDraftContext | null | undefined): AIDraftContext | undefined => {
  if (!ctx) return undefined;
  const out: Record<string, unknown> = {};
  for (const [key, value] of Object.entries(ctx)) {
    if (value === null || value === undefined) continue;
    if (typeof value === 'string' && !value.trim()) continue;
    out[key] = typeof value === 'string' ? value.trim() : value;
  }
  return Object.keys(out).length ? (out as AIDraftContext) : undefined;
};

/** Body of POST /api/v1/ai/confirm (AIConfirmRequest, extra fields are refused). */
export interface AIConfirmRequest {
  customer_id: string;
  pickup_address: string;
  destination: string;
  departure_time: string;
  return_time: string | null;
  passenger_count: number;
  requested_seat_capacity: number;
  notes: string | null;
  vehicle_id: string;
  driver_id: string;
  trip_status: string;
}

export interface AIConfirmResponse {
  booking_id: string;
  booking_status: string;
  trip_id: string;
  trip_status: string;
  vehicle_id: string;
  vehicle_license_plate: string;
  driver_id: string;
  driver_name: string | null;
  departure_time: string;
  return_time: string | null;
}

export interface AvailabilityInput {
  departureTime: string;
  returnTime?: string | null;
  requiredSeats: number;
  vehicleClass?: string | null;
  preferredSeatCapacity?: number | null;
}

const availabilityBody = (input: AvailabilityInput) => {
  const body: Record<string, unknown> = {
    departure_time: input.departureTime,
    return_time: input.returnTime || null,
    required_seats: input.requiredSeats,
  };
  if (input.vehicleClass?.trim()) body.vehicle_class = input.vehicleClass.trim();
  if (input.preferredSeatCapacity && input.preferredSeatCapacity <= 100) body.preferred_seat_capacity = input.preferredSeatCapacity;
  return body;
};

export const aiService = {
  /** First message, or a follow-up when `previous` (the current draft) is given. */
  parseBooking(text: string, previous?: AIDraftContext | null): Promise<AIParseResponse> {
    const ctx = compactContext(previous);
    return apiClient.post<AIParseResponse>('/api/v1/ai/parse-booking', ctx ? { text, previous: ctx } : { text });
  },

  customerDraft(text: string, previous?: AIDraftContext | null): Promise<AICustomerDraftResponse> {
    const ctx = compactContext(previous);
    return apiClient.post<AICustomerDraftResponse>('/api/v1/ai/customer/booking-draft', ctx ? { text, previous: ctx } : { text });
  },

  checkAvailability(input: AvailabilityInput): Promise<AIAvailability> {
    return apiClient.post<AIAvailability>('/api/v1/ai/availability', availabilityBody(input));
  },

  timeSlots(input: AvailabilityInput): Promise<AITimeSlotsResponse> {
    return apiClient.post<AITimeSlotsResponse>('/api/v1/ai/time-slots', availabilityBody(input));
  },

  confirm(body: AIConfirmRequest): Promise<AIConfirmResponse> {
    return apiClient.post<AIConfirmResponse>('/api/v1/ai/confirm', body);
  },

  usage(): Promise<AIUsageResponse> {
    return apiClient.get<AIUsageResponse>('/api/v1/ai/usage');
  },
};

export type AIErrorKind =
  | 'network' | 'unauthorized' | 'forbidden' | 'conflict' | 'validation'
  | 'not_found' | 'rate_limit' | 'provider' | 'unavailable' | 'timeout' | 'unknown';

export interface AIErrorInfo {
  kind: AIErrorKind;
  status: number | null;
  title: string;
  message: string;
  /** Whether simply sending the same request again can help. */
  retryable: boolean;
}

/**
 * Turn a failed AI call into a message an operator can act on. The backend's
 * own detail is kept whenever it is specific (409 reasons, 503 configuration).
 */
export function describeAIError(err: unknown): AIErrorInfo {
  if (!(err instanceof ApiError) || err.status === 0) {
    return {
      kind: 'network', status: null, retryable: true,
      title: 'Không kết nối được Backend',
      message: 'Không gửi được yêu cầu tới máy chủ. Kiểm tra Backend đang chạy và kết nối mạng, rồi thử lại.',
    };
  }
  const detail = err.details ? err.message : '';
  switch (err.status) {
    case 401:
      return { kind: 'unauthorized', status: 401, retryable: false, title: 'Phiên đăng nhập đã hết hạn', message: 'Vui lòng đăng nhập lại.' };
    case 403:
      return { kind: 'forbidden', status: 403, retryable: false, title: 'Không đủ quyền', message: 'Tài khoản của bạn không được dùng chức năng này.' };
    case 404:
      return { kind: 'not_found', status: 404, retryable: false, title: 'Không tìm thấy dữ liệu', message: detail || 'Khách hàng, xe hoặc tài xế không còn tồn tại.' };
    case 409:
      return { kind: 'conflict', status: 409, retryable: false, title: 'Hệ thống từ chối', message: detail || 'Dữ liệu bị xung đột.' };
    case 422:
      return { kind: 'validation', status: 422, retryable: false, title: 'Dữ liệu chưa hợp lệ', message: detail || 'Vui lòng kiểm tra lại các trường đã nhập.' };
    case 429:
      // Either the per-user AI limit of this system or the provider's own limit.
      return { kind: 'rate_limit', status: 429, retryable: true, title: 'Đã vượt giới hạn yêu cầu AI', message: detail || 'Vui lòng đợi một lúc rồi thử lại.' };
    case 502:
      return { kind: 'provider', status: 502, retryable: true, title: 'Dịch vụ AI trả lỗi', message: detail || 'Gemini trả về lỗi. Vui lòng thử lại sau.' };
    case 503:
      return { kind: 'unavailable', status: 503, retryable: true, title: 'Dịch vụ AI chưa sẵn sàng', message: detail || 'Gemini tạm thời không khả dụng. Vui lòng thử lại sau.' };
    case 504:
      return { kind: 'timeout', status: 504, retryable: true, title: 'AI phản hồi quá lâu', message: 'Gemini không trả lời kịp. Vui lòng thử lại.' };
    default:
      return { kind: 'unknown', status: err.status, retryable: true, title: `Lỗi máy chủ (HTTP ${err.status})`, message: detail || 'Đã có lỗi xảy ra. Vui lòng thử lại.' };
  }
}

// ---- Asia/Ho_Chi_Minh time helpers (the backend works in +07:00, no DST) ----

const VN_OFFSET = '+07:00';

/** "2026-12-16" + "07:00" (Vietnam time) -> "2026-12-16T07:00:00+07:00". */
export function vnToIso(date: string, time: string): string {
  return `${date}T${time}:00${VN_OFFSET}`;
}

/** ISO instant -> { date: YYYY-MM-DD, time: HH:MM } in Vietnam time. */
export function isoToVn(iso: string | null | undefined): { date: string; time: string } {
  if (!iso) return { date: '', time: '' };
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return { date: '', time: '' };
  const vn = new Date(d.getTime() + 7 * 3600 * 1000);
  const pad = (n: number) => String(n).padStart(2, '0');
  return {
    date: `${vn.getUTCFullYear()}-${pad(vn.getUTCMonth() + 1)}-${pad(vn.getUTCDate())}`,
    time: `${pad(vn.getUTCHours())}:${pad(vn.getUTCMinutes())}`,
  };
}

/** ISO instant -> "dd/mm/yyyy HH:MM" in Vietnam time, whatever the browser zone. */
export function formatVnDateTime(iso: string | null | undefined): string {
  const { date, time } = isoToVn(iso);
  if (!date) return '—';
  const [y, m, d] = date.split('-');
  return `${d}/${m}/${y} ${time}`;
}
