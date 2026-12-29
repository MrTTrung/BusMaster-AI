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

/**
 * Reads running at the same time from this tab. A dashboard asks for 16 lists at
 * once and the backend has 15 database connections for everybody
 * (docs/frontend-redesign/STAGING_CONNECTION_AUDIT.md): the rest wait here instead.
 * Writes are never queued.
 */
export const MAX_PARALLEL_READS = 4;
let activeReads = 0;
const waitingReads: Array<() => void> = [];
/** A read the server never answers gives its place away after this long, so it cannot block the others for ever. */
export const READ_SLOT_LEASE_MS = 30_000;

const takeReadSlot = (signal?: AbortSignal | null): Promise<void> => {
  if (activeReads < MAX_PARALLEL_READS) {
    activeReads += 1;
    return Promise.resolve();
  }
  return new Promise((resolve, reject) => {
    const start = () => { signal?.removeEventListener('abort', cancel); resolve(); };
    const cancel = () => {
      const at = waitingReads.indexOf(start);
      if (at >= 0) waitingReads.splice(at, 1);
      reject(new DOMException('Request cancelled', 'AbortError'));
    };
    if (signal?.aborted) { cancel(); return; }
    signal?.addEventListener('abort', cancel, { once: true });
    waitingReads.push(start);
  });
};

const freeReadSlot = (): void => {
  const next = waitingReads.shift(); // the slot goes straight to the next one waiting
  if (next) next(); else activeReads -= 1;
};

/** Returns the function that gives the slot back, once: at the end of the read or when the lease runs out. */
const leaseReadSlot = (): (() => void) => {
  let held = true;
  const release = () => {
    if (!held) return;
    held = false;
    clearTimeout(lease);
    freeReadSlot();
  };
  const lease = setTimeout(release, READ_SLOT_LEASE_MS);
  return release;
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
export const INVALID_RESPONSE_MESSAGE = 'Máy chủ trả về dữ liệu không đọc được. Vui lòng thử lại sau.';
/** Added when a write got no clear answer: it may have been saved, so a blind resend could duplicate it. */
export const UNCERTAIN_WRITE_NOTE = 'Nếu bạn vừa gửi dữ liệu, hãy kiểm tra xem đã được lưu chưa trước khi gửi lại.';

const isRead = (method: string | undefined): boolean => !method || method.toUpperCase() === 'GET';
const withWriteNote = (message: string, method: string | undefined): string =>
  isRead(method) ? message : `${message} ${UNCERTAIN_WRITE_NOTE}`;

/** 403 codes about the account itself (backend api/deps/auth.py, services/demo.py): every request is refused, not one action. */
const ACCOUNT_REFUSED = new Set(['ACCOUNT_INACTIVE', 'ORGANIZATION_INACTIVE', 'DEMO_NOT_HERE']);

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

  /** The account can no longer be used: signed out (401) or locked (403 with an account code). Any other 403 is one missing permission. */
  get endsSession(): boolean {
    return this.status === 401 || (this.status === 403 && this.code !== null && ACCOUNT_REFUSED.has(this.code));
  }
}

export const getErrorMessage = (err: unknown, fallback: string): string => {
  if (err instanceof ApiError) {
    // The API sends a Vietnamese `message` with a stable `code` for 401/403/404/409/422/429.
    if (err.code && err.message) return err.message;
    if (err.isForbidden) {
      return err.details
        ? `Không đủ quyền thực hiện thao tác này (${err.message}).`
        : 'Bạn không có quyền thực hiện thao tác này (HTTP 403).';
    }
    if (err.isConflict) {
      return err.details
        ? `Xung đột dữ liệu: ${err.message}`
        : 'Dữ liệu đang bị xung đột hoặc đã tồn tại (HTTP 409).';
    }
    return err.message;
  }
  // A programming error ("Cannot read properties of null") means nothing to a user.
  if (err instanceof TypeError || err instanceof SyntaxError || err instanceof RangeError) return fallback;
  return err instanceof Error && err.message ? err.message : fallback;
};

interface ApiRequestOptions extends RequestInit {
  auth?: boolean;
  /** Skip the read queue: only for the request the whole screen waits for (the session check). */
  urgent?: boolean;
}

const errorMessage = (details: unknown, status: number): string => {
  // 5xx details are not translated by the API: show ours (Vietnamese), never an English internal text.
  const text = typeof details === 'string' ? details.trim() : '';
  if (text && (status < 500 || /[^\x20-\x7e]/.test(text))) return text;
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
  if (status === 401) return 'Phiên đăng nhập không còn hiệu lực. Vui lòng đăng nhập lại.';
  if (status === 404) return 'Không tìm thấy dữ liệu yêu cầu';
  if (status === 413) return 'Dữ liệu gửi lên quá lớn';
  if (status === 429) return 'Bạn đã gửi quá nhiều yêu cầu. Vui lòng thử lại sau ít phút.';
  if (status === 502 || status === 503 || status === 504) return 'Máy chủ đang bận hoặc tạm ngưng. Vui lòng thử lại sau ít phút.';
  if (status >= 500) return 'Máy chủ gặp lỗi khi xử lý yêu cầu. Vui lòng thử lại sau.';
  return `Yêu cầu không thực hiện được (HTTP ${status})`;
};

const buildUrl = (path: string): string => {
  const normalizedPath = path.startsWith('/') ? path : `/${path}`;
  return `${API_BASE_URL}${normalizedPath}`;
};

export class ApiClient {
  async request<T>(path: string, options: ApiRequestOptions = {}): Promise<T> {
    if (options.urgent || !isRead(options.method)) return this.send<T>(path, options);
    const askedWith = currentAccessToken;
    await takeReadSlot(options.signal);
    const release = leaseReadSlot();
    try {
      // Signed out or changed account while waiting: never run one account's read as another.
      if (options.auth !== false && askedWith !== null && askedWith !== currentAccessToken) {
        throw new DOMException('Phiên đăng nhập đã thay đổi. Vui lòng tải lại trang.', 'AbortError');
      }
      return await this.send<T>(path, options);
    } finally {
      release();
    }
  }

  private async send<T>(path: string, options: ApiRequestOptions): Promise<T> {
    const { auth = true, urgent: _urgent, headers, ...fetchOptions } = options;
    const sentToken = auth ? currentAccessToken : null;
    const requestHeaders = new Headers(headers);

    // A caller sending raw bytes (audio, documents) sets its own Content-Type.
    if (fetchOptions.body !== undefined && !(fetchOptions.body instanceof FormData) && !requestHeaders.has('Content-Type')) {
      requestHeaders.set('Content-Type', 'application/json');
    }

    if (sentToken) {
      requestHeaders.set('Authorization', `Bearer ${sentToken}`);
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
      throw new ApiError(withWriteNote(NETWORK_ERROR_MESSAGE, fetchOptions.method), 0, err instanceof Error ? err.message : String(err), 'NETWORK_ERROR');
    }

    let payload: unknown = null;
    let unreadable = false;
    const contentType = response.headers.get('content-type') ?? '';
    if (contentType.includes('application/json')) {
      try {
        payload = await response.json();
      } catch (err) {
        if (err instanceof DOMException && err.name === 'AbortError') throw err;
        unreadable = true;
      }
    } else {
      // An HTML page instead of data: a proxy or a captive portal answered, not the API.
      unreadable = contentType.includes('text/html');
    }

    if (!response.ok) {
      const body = payload && typeof payload === 'object' ? (payload as Record<string, unknown>) : null;
      const detail = body && 'detail' in body ? body.detail : null;
      // 401/403/404/409/422/429 carry a Vietnamese `message` and a stable `code`; `detail` stays for debugging.
      const message = typeof body?.message === 'string' && body.message.trim() ? body.message.trim() : null;
      const code = typeof body?.code === 'string' ? body.code : null;

      const error = new ApiError(
        message ?? (detail === null && (response.status === 502 || response.status === 504)
          ? withWriteNote(errorMessage(detail, response.status), fetchOptions.method)
          : errorMessage(detail, response.status)),
        response.status,
        detail,
        code,
      );
      // Everything else (missing permission, 409, 422, 5xx) keeps the login.
      // A late refusal of an earlier token says nothing about the session signed in since,
      // and of many requests refused together only the first one gets here with the token still set.
      if (auth && error.endsSession && sentToken === currentAccessToken) {
        setAccessToken(null);
        unauthorizedHandler?.();
      }
      throw error;
    }

    if (response.status === 204) return undefined as T;
    if (unreadable) throw new ApiError(withWriteNote(INVALID_RESPONSE_MESSAGE, fetchOptions.method), 0, null, 'INVALID_RESPONSE');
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
