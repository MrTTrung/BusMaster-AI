import type { AuthUser } from '@/types/auth';

const TOKEN_KEY = 'ai-smart-bus.access-token';
const USER_KEY = 'ai-smart-bus.auth-user';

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

export const writeSession = (token: string, user: AuthUser): void => {
  try {
    sessionStorage.setItem(TOKEN_KEY, token);
    sessionStorage.setItem(USER_KEY, JSON.stringify(user));
  } catch {
    // Storage can be unavailable in hardened browser modes. The in-memory
    // session still works for the current page lifetime.
  }
};

export const clearSession = (): void => {
  try {
    sessionStorage.removeItem(TOKEN_KEY);
    sessionStorage.removeItem(USER_KEY);
  } catch {
    // Nothing else to do.
  }
};
