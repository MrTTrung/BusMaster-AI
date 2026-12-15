import type { AuthUser } from '@/types/auth';

const TOKEN_KEY = 'ai-smart-bus.access-token';
const USER_KEY = 'ai-smart-bus.auth-user';
const EXPIRES_AT_KEY = 'ai-smart-bus.expires-at';

export const readStoredToken = (): string | null => {
  try {
    return sessionStorage.getItem(TOKEN_KEY);
  } catch {
    return null;
  }
};

export const readStoredUser = (): AuthUser | null => {
  try {
    const raw = sessionStorage.getItem(USER_KEY);
    if (!raw) return null;
    return JSON.parse(raw) as AuthUser;
  } catch {
    return null;
  }
};

export const readStoredExpiresAt = (): number | null => {
  try {
    const raw = sessionStorage.getItem(EXPIRES_AT_KEY);
    if (!raw) return null;
    const parsed = Number(raw);
    return Number.isFinite(parsed) && parsed > 0 ? parsed : null;
  } catch {
    return null;
  }
};

export const isStoredSessionExpired = (now: number = Date.now()): boolean => {
  const expiresAt = readStoredExpiresAt();
  return expiresAt !== null && now >= expiresAt;
};

export const writeSession = (token: string, user: AuthUser, expiresAt?: number | null): void => {
  try {
    sessionStorage.setItem(TOKEN_KEY, token);
    sessionStorage.setItem(USER_KEY, JSON.stringify(user));
    if (expiresAt !== undefined) {
      if (expiresAt !== null && Number.isFinite(expiresAt) && expiresAt > 0) {
        sessionStorage.setItem(EXPIRES_AT_KEY, String(expiresAt));
      } else {
        sessionStorage.removeItem(EXPIRES_AT_KEY);
      }
    }
  } catch {
    // Storage can be unavailable in hardened browser modes. The in-memory
    // session still works for the current page lifetime.
  }
};

export const clearSession = (): void => {
  try {
    sessionStorage.removeItem(TOKEN_KEY);
    sessionStorage.removeItem(USER_KEY);
    sessionStorage.removeItem(EXPIRES_AT_KEY);
  } catch {
    // Nothing else to do.
  }
};
