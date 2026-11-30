const env = import.meta.env;

const configuredBaseUrl = (env.VITE_API_BASE_URL ?? '').trim();
const API_BASE_URL = configuredBaseUrl.replace(/\/+$/, '');

let currentAccessToken: string | null = null;
let unauthorizedHandler: (() => void) | null = null;

export const setAccessToken = (token: string | null): void => {
  currentAccessToken = token && token.trim() ? token.trim() : null;
};

export const setUnauthorizedHandler = (handler: (() => void) | null): void => {
  unauthorizedHandler = handler;
};

export const getAccessToken = (): string | null => currentAccessToken;

export class ApiError extends Error {
  readonly status: number;
  readonly details: unknown;

  constructor(message: string, status: number, details?: unknown) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.details = details;
  }
}

interface ApiRequestOptions extends RequestInit {
  auth?: boolean;
}

const errorMessage = (details: unknown, fallback: string): string => {
  if (typeof details === 'string' && details.trim()) return details;
  if (Array.isArray(details)) {
    const messages = details
      .map((item) => {
        if (!item || typeof item !== 'object') return null;
        const message = (item as { msg?: unknown }).msg;
        return typeof message === 'string' && message.trim() ? message : null;
      })
      .filter((message): message is string => message !== null);
    if (messages.length) return messages.join('; ');
  }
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

    if (fetchOptions.body !== undefined && !(fetchOptions.body instanceof FormData)) {
      requestHeaders.set('Content-Type', 'application/json');
    }

    if (auth && currentAccessToken) {
      requestHeaders.set('Authorization', `Bearer ${currentAccessToken}`);
    }

    const response = await fetch(buildUrl(path), {
      ...fetchOptions,
      headers: requestHeaders,
    });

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
      if (auth && response.status === 401) {
      setAccessToken(null);
      unauthorizedHandler?.();
    }

      const detail =
        payload && typeof payload === 'object' && 'detail' in payload
          ? (payload as { detail: unknown }).detail
          : null;

      throw new ApiError(
        errorMessage(detail, `Request failed with status ${response.status}`),
        response.status,
        detail,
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

  getApiHealth<T>(): Promise<T> {
    return this.get<T>('/api/v1/health');
  }
}

export const apiClient = new ApiClient();
