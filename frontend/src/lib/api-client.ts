const env = import.meta.env;

const configuredBaseUrl = (env.VITE_API_BASE_URL ?? '').trim();
const API_BASE_URL = configuredBaseUrl.replace(/\/+$/, '');

let currentAccessToken: string | null = null;
let unauthorizedHandler: (() => void) | null = null;

export interface ValidationIssue {
  loc: Array<string | number>;
  msg: string;
  type: string;
}

const SNAKE_TO_CAMEL_FIELD: Record<string, string> = {
  license_plate: 'licensePlate',
  vehicle_type: 'vehicleType',
  seat_capacity: 'seatCapacity',
  manufacture_year: 'manufactureYear',
  fuel_consumption: 'fuelConsumption',
  registration_expiry: 'registrationExpiry',
  insurance_expiry: 'insuranceExpiry',
  current_odometer: 'currentOdometer',
  user_id: 'userId',
  license_number: 'licenseNumber',
  license_class: 'licenseClass',
  license_expiry: 'licenseExpiry',
  full_name: 'fullName',
  loyalty_class: 'loyaltyTier',
  customer_id: 'customerId',
  pickup_address: 'pickupAddress',
  departure_time: 'departureTime',
  return_time: 'returnTime',
  passenger_count: 'passengerCount',
  requested_seat_capacity: 'requestedSeatCapacity',
  quoted_price: 'quotedPrice',
  confirmed_price: 'confirmedPrice',
};

export const setAccessToken = (token: string | null): void => {
  currentAccessToken = token && token.trim() ? token.trim() : null;
};

export const setUnauthorizedHandler = (handler: (() => void) | null): void => {
  unauthorizedHandler = handler;
};

export const getAccessToken = (): string | null => currentAccessToken;

const parseValidationIssues = (details: unknown): ValidationIssue[] => {
  if (!Array.isArray(details)) return [];
  return details
    .filter((item): item is Record<string, unknown> => Boolean(item && typeof item === 'object'))
    .map((item) => ({
      loc: Array.isArray(item.loc)
        ? item.loc.filter((part): part is string | number => typeof part === 'string' || typeof part === 'number')
        : [],
      // SM-K: the backend adds a Vietnamese msg_vi next to the original msg.
      msg: typeof item.msg_vi === 'string' && item.msg_vi.trim() ? item.msg_vi.trim()
        : typeof item.msg === 'string' && item.msg.trim() ? item.msg.trim() : 'Dữ liệu không hợp lệ',
      type: typeof item.type === 'string' ? item.type : 'validation_error',
    }));
};

const toCamelCase = (key: string): string =>
  SNAKE_TO_CAMEL_FIELD[key] ??
  key.replace(/_([a-z])/g, (_, letter: string) => letter.toUpperCase());

const extractFieldErrors = (issues: ValidationIssue[]): Record<string, string> => {
  const fieldErrors: Record<string, string> = {};
  for (const issue of issues) {
    const rawKey = issue.loc
      .filter((part): part is string => typeof part === 'string' && part !== 'body' && part !== 'query' && part !== 'path')
      .pop();
    if (!rawKey) continue;
    const camelKey = toCamelCase(rawKey);
    if (!fieldErrors[rawKey]) {
      fieldErrors[rawKey] = issue.msg;
    }
    if (!fieldErrors[camelKey]) {
      fieldErrors[camelKey] = issue.msg;
    }
  }
  return fieldErrors;
};

export const NETWORK_ERROR_MESSAGE = 'Không kết nối được máy chủ. Vui lòng kiểm tra mạng rồi thử lại.';

export class ApiError extends Error {
  readonly status: number;
  readonly details: unknown;
  readonly validationIssues: ValidationIssue[];
  readonly fieldErrors: Record<string, string>;
  /** SM-K: stable error code of a 409/422 (e.g. DEMO_NOT_BOOKABLE); null when the API sent none. */
  readonly code: string | null;

  constructor(message: string, status: number, details?: unknown, code: string | null = null) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.details = details;
    this.code = code;
    this.validationIssues = parseValidationIssues(details);
    this.fieldErrors = extractFieldErrors(this.validationIssues);
  }

  get isUnauthorized(): boolean {
    return this.status === 401;
  }

  get isForbidden(): boolean {
    return this.status === 403;
  }

  get isConflict(): boolean {
    return this.status === 409;
  }

  get isValidationError(): boolean {
    return this.status === 422;
  }
}

export const getErrorMessage = (err: unknown, fallback: string): string => {
  if (err instanceof ApiError) {
    // The API sends a Vietnamese `message` with a stable `code` for 401/403/404/409/422/429.
    if (err.code && err.message) return err.message;
    if (err.isForbidden) {
      return err.message && !err.message.startsWith('Request failed')
        ? `Không đủ quyền thực hiện thao tác này (${err.message}).`
        : 'Bạn không có quyền thực hiện thao tác này (HTTP 403).';
    }
    if (err.isConflict) {
      return err.message && !err.message.startsWith('Request failed')
        ? `Xung đột dữ liệu: ${err.message}`
        : 'Dữ liệu đang bị xung đột hoặc đã tồn tại (HTTP 409).';
    }
    return err.message;
  }
  return err instanceof Error ? err.message : fallback;
};

interface ApiRequestOptions extends RequestInit {
  auth?: boolean;
}

const errorMessage = (details: unknown, status: number, fallback: string): string => {
  if (typeof details === 'string' && details.trim()) return details.trim();
  const issues = parseValidationIssues(details);
  if (issues.length > 0) {
    return issues
      .map((issue) => {
        const field = issue.loc
          .filter((part): part is string => typeof part === 'string' && part !== 'body')
          .join('.');
        return field ? `${field}: ${issue.msg}` : issue.msg;
      })
      .join('; ');
  }
  if (status === 403) return 'Bạn không có quyền thực hiện thao tác này';
  if (status === 409) return 'Dữ liệu bị xung đột hoặc đã tồn tại';
  if (status === 422) return 'Dữ liệu đầu vào không hợp lệ';
  return fallback;
};

const buildUrl = (path: string): string => {
  const normalizedPath = path.startsWith('/') ? path : `/${path}`;
  return `${API_BASE_URL}${normalizedPath}`;
};

export class ApiClient {
  async request<T>(path: string, options: ApiRequestOptions = {}): Promise<T> {
    const { auth = true, headers, ...fetchOptions } = options;
    const requestHeaders = new Headers(headers);

    // A caller sending raw bytes (audio, documents) sets its own Content-Type.
    if (fetchOptions.body !== undefined && !(fetchOptions.body instanceof FormData) && !requestHeaders.has('Content-Type')) {
      requestHeaders.set('Content-Type', 'application/json');
    }

    if (auth && currentAccessToken) {
      requestHeaders.set('Authorization', `Bearer ${currentAccessToken}`);
    }

    let response: Response;
    try {
      response = await fetch(buildUrl(path), {
        ...fetchOptions,
        headers: requestHeaders,
      });
    } catch (err) {
      // A cancelled request stays an AbortError for the callers that watch their signal.
      if (err instanceof DOMException && err.name === 'AbortError') throw err;
      // No HTTP answer at all (offline, server or proxy unreachable): the browser only says
      // "Failed to fetch". Show Vietnamese text; the original stays in details for debugging.
      throw new ApiError(NETWORK_ERROR_MESSAGE, 0, err instanceof Error ? err.message : String(err), 'NETWORK_ERROR');
    }

    let payload: unknown = null;
    const contentType = response.headers.get('content-type') ?? '';
    if (contentType.includes('application/json')) {
      try {
        payload = await response.json();
      } catch {
        payload = null;
      }
    }

    if (!response.ok) {
      // Only HTTP 401 expires the session; 403/409/422 must preserve the active login.
      if (auth && response.status === 401) {
        setAccessToken(null);
        unauthorizedHandler?.();
      }

      const body = payload && typeof payload === 'object' ? (payload as Record<string, unknown>) : null;
      const detail = body && 'detail' in body ? body.detail : null;
      // 401/403/404/409/422/429 carry a Vietnamese `message` and a stable `code`; `detail` stays for debugging.
      const message = typeof body?.message === 'string' && body.message.trim() ? body.message.trim() : null;
      const code = typeof body?.code === 'string' ? body.code : null;

      throw new ApiError(
        message ?? errorMessage(detail, response.status, `Request failed with status ${response.status}`),
        response.status,
        detail,
        code,
      );
    }

    if (response.status === 204) return undefined as T;
    return payload as T;
  }

  get<T>(path: string, options: ApiRequestOptions = {}): Promise<T> {
    return this.request<T>(path, { ...options, method: 'GET' });
  }

  post<T>(path: string, body: unknown, options: ApiRequestOptions = {}): Promise<T> {
    return this.request<T>(path, {
      ...options,
      method: 'POST',
      body: JSON.stringify(body),
    });
  }

  put<T>(path: string, body: unknown, options: ApiRequestOptions = {}): Promise<T> {
    return this.request<T>(path, {
      ...options,
      method: 'PUT',
      body: JSON.stringify(body),
    });
  }

  patch<T>(path: string, body: unknown, options: ApiRequestOptions = {}): Promise<T> {
    return this.request<T>(path, {
      ...options,
      method: 'PATCH',
      body: JSON.stringify(body),
    });
  }

  delete<T>(path: string, options: ApiRequestOptions = {}): Promise<T> {
    return this.request<T>(path, { ...options, method: 'DELETE' });
  }

  getApiHealth<T>(): Promise<T> {
    return this.get<T>('/api/v1/health');
  }
}

export const apiClient = new ApiClient();
