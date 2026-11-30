import React, { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react';
import { apiClient, setAccessToken, setUnauthorizedHandler } from '@/lib/api-client';
import { clearSession, readStoredToken, writeSession } from '@/lib/auth-storage';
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

  const refresh = useCallback(async () => {
    const token = readStoredToken();
    if (!token) {
      setAccessToken(null);
      setUser(null);
      setStatus('unauthenticated');
      return;
    }

    setAccessToken(token);
    try {
      const wire = await apiClient.get<AuthUserWire>('/api/v1/auth/me');
      const authenticatedUser = mapAuthUser(wire);
      writeSession(token, authenticatedUser);
      setUser(authenticatedUser);
      setStatus('authenticated');
    } catch {
      clearSession();
      setAccessToken(null);
      setUser(null);
      setStatus('unauthenticated');
    }
  }, []);

  useEffect(() => {
    setUnauthorizedHandler(() => {
      clearSession();
      setAccessToken(null);
      setUser(null);
      setStatus('unauthenticated');
    });
    void refresh();
    return () => setUnauthorizedHandler(null);
  }, [refresh]);

  const login = useCallback(async (email: string, password: string) => {
    const response = await apiClient.post<LoginResponseWire>(
      '/api/v1/auth/login',
      { email, password },
      { auth: false },
    );
    const session = mapLoginResponse(response);
    setAccessToken(session.accessToken);
    writeSession(session.accessToken, session.user);
    setUser(session.user);
    setStatus('authenticated');
    return session.user;
  }, []);

  const logout = useCallback(() => {
    clearSession();
    setAccessToken(null);
    setUser(null);
    setStatus('unauthenticated');
  }, []);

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
