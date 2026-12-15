import React, { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from 'react';
import { apiClient, setAccessToken, setUnauthorizedHandler } from '@/lib/api-client';
import {
  clearSession,
  isStoredSessionExpired,
  readStoredExpiresAt,
  readStoredToken,
  writeSession,
} from '@/lib/auth-storage';
import {
  mapAuthUser,
  mapLoginResponse,
  type AuthUser,
  type AuthUserWire,
  type LoginResponseWire,
} from '@/types/auth';

type AuthStatus = 'loading' | 'authenticated' | 'unauthenticated';

interface AuthContextValue {
  status: AuthStatus;
  user: AuthUser | null;
  isAuthenticated: boolean;
  login: (email: string, password: string) => Promise<AuthUser>;
  logout: () => void;
  refresh: () => Promise<void>;
  hasRole: (roles: string[]) => boolean;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [status, setStatus] = useState<AuthStatus>('loading');
  const [user, setUser] = useState<AuthUser | null>(null);
  const expiryTimerRef = useRef<number | null>(null);

  const clearExpiryTimer = useCallback(() => {
    if (expiryTimerRef.current !== null) {
      window.clearTimeout(expiryTimerRef.current);
      expiryTimerRef.current = null;
    }
  }, []);

  const expireSession = useCallback(() => {
    clearExpiryTimer();
    clearSession();
    setAccessToken(null);
    setUser(null);
    setStatus('unauthenticated');
  }, [clearExpiryTimer]);

  const scheduleExpiry = useCallback(
    (expiresAt: number | null) => {
      clearExpiryTimer();
      if (!expiresAt) return;
      const delayMs = expiresAt - Date.now();
      if (delayMs <= 0) {
        expireSession();
        return;
      }
      // Cap single setTimeout delay to ~24.8 days to satisfy 32-bit timer limits.
      const clampedDelay = Math.min(delayMs, 2_147_483_647);
      expiryTimerRef.current = window.setTimeout(() => {
        if (isStoredSessionExpired()) {
          expireSession();
        }
      }, clampedDelay);
    },
    [clearExpiryTimer, expireSession],
  );

  const refresh = useCallback(async () => {
    const token = readStoredToken();
    if (!token || isStoredSessionExpired()) {
      expireSession();
      return;
    }

    setAccessToken(token);
    try {
      const wire = await apiClient.get<AuthUserWire>('/api/v1/auth/me');
      const authenticatedUser = mapAuthUser(wire);
      const expiresAt = readStoredExpiresAt();
      writeSession(token, authenticatedUser, expiresAt);
      setUser(authenticatedUser);
      setStatus('authenticated');
      scheduleExpiry(expiresAt);
    } catch {
      expireSession();
    }
  }, [expireSession, scheduleExpiry]);

  useEffect(() => {
    setUnauthorizedHandler(expireSession);
    void refresh();
    return () => {
      clearExpiryTimer();
      setUnauthorizedHandler(null);
    };
  }, [clearExpiryTimer, expireSession, refresh]);

  const login = useCallback(
    async (email: string, password: string) => {
      const response = await apiClient.post<LoginResponseWire>(
        '/api/v1/auth/login',
        { email, password },
        { auth: false },
      );
      const session = mapLoginResponse(response);
      const expiresAt =
        session.expiresIn > 0 ? Date.now() + session.expiresIn * 1000 : null;
      setAccessToken(session.accessToken);
      writeSession(session.accessToken, session.user, expiresAt);
      setUser(session.user);
      setStatus('authenticated');
      scheduleExpiry(expiresAt);
      return session.user;
    },
    [scheduleExpiry],
  );

  const logout = useCallback(() => {
    expireSession();
  }, [expireSession]);

  const hasRole = useCallback(
    (roles: string[]) => {
      if (!user) return false;
      const normalized = roles.map((role) => role.trim().toUpperCase());
      return normalized.includes(user.role.trim().toUpperCase());
    },
    [user],
  );

  const value = useMemo<AuthContextValue>(
    () => ({
      status,
      user,
      isAuthenticated: status === 'authenticated' && user !== null,
      login,
      logout,
      refresh,
      hasRole,
    }),
    [status, user, login, logout, refresh, hasRole],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
};

export const useAuth = (): AuthContextValue => {
  const context = useContext(AuthContext);
  if (!context) throw new Error('useAuth must be used inside AuthProvider');
  return context;
};
