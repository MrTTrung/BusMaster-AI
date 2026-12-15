import { ApiError, apiClient } from '@/lib/api-client';

/**
 * Wire types for /api/v1/ai (TASK 17), mirrored from backend/app/schemas/ai.py.
 * parse-booking and availability are read-only. confirm is the only write path:
 * the backend re-checks everything and creates Booking (PENDING) + Trip in one
 * transaction.
 */

export interface AIVehicleCandidate {
  id: string;
  license_plate: string;
  vehicle_type: string;
  seat_capacity: number;
  status: string;
  registration_expiry: string | null;
  insurance_expiry: string | null;
  warnings: string[];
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
  window_end: string;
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
  model: string;
  requires_confirmation: boolean;
}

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

export const aiService = {
  parseBooking(text: string): Promise<AIParseResponse> {
    return apiClient.post<AIParseResponse>('/api/v1/ai/parse-booking', { text });
  },

  checkAvailability(input: { departureTime: string; returnTime?: string | null; requiredSeats: number }): Promise<AIAvailability> {
    return apiClient.post<AIAvailability>('/api/v1/ai/availability', {
      departure_time: input.departureTime,
      return_time: input.returnTime || null,
      required_seats: input.requiredSeats,
    });
  },

  confirm(body: AIConfirmRequest): Promise<AIConfirmResponse> {
    return apiClient.post<AIConfirmResponse>('/api/v1/ai/confirm', body);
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
  if (!(err instanceof ApiError)) {
    return {
      kind: 'network', status: null, retryable: true,
      title: 'Không kết nối được Backend',
      message: 'Không gửi được yêu cầu tới máy chủ. Kiểm tra Backend đang chạy và kết nối mạng, rồi thử lại.',
    };
  }
  const detail = err.message && !err.message.startsWith('Request failed') ? err.message : '';
  switch (err.status) {
    case 401:
      return { kind: 'unauthorized', status: 401, retryable: false, title: 'Phiên đăng nhập đã hết hạn', message: 'Vui lòng đăng nhập lại.' };
    case 403:
      return { kind: 'forbidden', status: 403, retryable: false, title: 'Không đủ quyền', message: 'Chỉ ADMIN hoặc STAFF được dùng Trợ lý AI và xác nhận tạo đơn.' };
    case 404:
      return { kind: 'not_found', status: 404, retryable: false, title: 'Không tìm thấy dữ liệu', message: detail || 'Khách hàng, xe hoặc tài xế không còn tồn tại.' };
    case 409:
      return { kind: 'conflict', status: 409, retryable: false, title: 'Hệ thống từ chối', message: detail || 'Dữ liệu bị xung đột.' };
    case 422:
      return { kind: 'validation', status: 422, retryable: false, title: 'Dữ liệu chưa hợp lệ', message: detail || 'Vui lòng kiểm tra lại các trường đã nhập.' };
    case 429:
      return { kind: 'rate_limit', status: 429, retryable: true, title: 'AI đang quá tải', message: 'Đã vượt giới hạn số yêu cầu tới Gemini. Vui lòng đợi khoảng một phút rồi thử lại.' };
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
