import { useLayoutEffect } from 'react';
import { act, cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter, Route, Routes, useLocation } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { ProtectedRoute } from '@/components/auth/ProtectedRoute';
import { SessionNotice } from '@/components/auth/session-unavailable';
import { getAccessToken } from '@/lib/api-client';
import { AuthProvider, useAuth } from './AuthContext';

const TOKEN = 'ai-smart-bus.access-token';
const EXPIRES = 'ai-smart-bus.expires-at';
const me = { id: '1', full_name: 'Mẫu', email: 'a@example.com', phone: null, role: 'ADMIN', is_active: true };
const json = (status: number, body: unknown = {}) => new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } });

const Login = () => { const l = useLocation(); return <p>login{l.search}</p>; };
let auth: ReturnType<typeof useAuth>;
const Grab = () => {
  const value = useAuth();
  useLayoutEffect(() => { auth = value; });
  return <p data-testid="status">{value.status}</p>;
};
const open = (path = '/admin/x?tab=2') => render(
  <AuthProvider>
    <MemoryRouter initialEntries={[path]}>
      <Grab /><SessionNotice />
      <Routes>
        <Route path="/login" element={<Login />} />
        <Route path="/public" element={<p>public page</p>} />
        <Route path="*" element={<ProtectedRoute allowedRoles={['ADMIN']}><p>secret</p></ProtectedRoute>} />
      </Routes>
    </MemoryRouter>
  </AuthProvider>,
);
const status = () => screen.getByTestId('status').textContent;

beforeEach(() => { sessionStorage.setItem(TOKEN, 'tok'); sessionStorage.setItem(EXPIRES, String(Date.now() + 3_600_000)); });
afterEach(() => { cleanup(); vi.restoreAllMocks(); vi.useRealTimers(); sessionStorage.clear(); });

describe('session restore', () => {
  it.each([
    ['HTTP 500', () => Promise.resolve(json(500))],
    ['HTTP 503', () => Promise.resolve(json(503))],
    ['a 403 that is not about the account', () => Promise.resolve(json(403))],
    ['no network', () => Promise.reject(new TypeError('Failed to fetch'))],
    ['an HTML page', () => Promise.resolve(new Response('<html>', { status: 200, headers: { 'Content-Type': 'text/html' } }))],
  ])('keeps the session on %s, hides the page and recovers with a retry', async (_name, answer) => {
    const spy = vi.spyOn(globalThis, 'fetch').mockImplementation(answer);
    open();
    await screen.findByText('Không kết nối được máy chủ');
    expect(screen.queryByText('secret')).toBeNull();
    expect(sessionStorage.getItem(TOKEN)).toBe('tok');
    expect(spy).toHaveBeenCalledTimes(1); // no automatic resend to a server in trouble
    spy.mockResolvedValue(json(200, me));
    fireEvent.click(screen.getAllByRole('button', { name: 'Thử lại' })[0]);
    await screen.findByText('secret');
  });

  it.each([
    ['HTTP 401', 401, {}],
    ['a locked account', 403, { detail: 'Account is inactive', code: 'ACCOUNT_INACTIVE', message: 'Tài khoản đã bị vô hiệu hoá.' }],
    ['an inactive company', 403, { detail: 'Organization is inactive', code: 'ORGANIZATION_INACTIVE', message: 'Công ty đang tạm ngưng.' }],
  ])('ends the session on %s and comes back with the full address', async (_name, code, body) => {
    vi.spyOn(globalThis, 'fetch').mockResolvedValue(json(code, body));
    open();
    await screen.findByText('login?redirect=%2Fadmin%2Fx%3Ftab%3D2');
    expect(sessionStorage.getItem(TOKEN)).toBeNull();
    expect(getAccessToken()).toBeNull();
  });

  it('does not ask the server when the stored session has expired', async () => {
    sessionStorage.setItem(EXPIRES, String(Date.now() - 1));
    const spy = vi.spyOn(globalThis, 'fetch');
    open();
    await waitFor(() => expect(status()).toBe('unauthenticated'));
    expect(spy).not.toHaveBeenCalled();
  });

  it('gives up waiting for a server that never answers, keeping the session', async () => {
    vi.useFakeTimers();
    vi.spyOn(globalThis, 'fetch').mockImplementation((_u, init) => new Promise((_r, reject) => {
      init?.signal?.addEventListener('abort', () => reject(new DOMException('aborted', 'AbortError')));
    }));
    open();
    expect(status()).toBe('loading');
    await act(async () => { await vi.advanceTimersByTimeAsync(15_100); });
    expect(status()).toBe('unavailable');
    expect(sessionStorage.getItem(TOKEN)).toBe('tok');
  });

  it('checks again when the browser is back online', async () => {
    const spy = vi.spyOn(globalThis, 'fetch').mockRejectedValue(new TypeError('x'));
    open('/public');
    await waitFor(() => expect(status()).toBe('unavailable'));
    expect(screen.getByText('public page')).toBeTruthy();
    spy.mockResolvedValue(json(200, me));
    act(() => { window.dispatchEvent(new Event('online')); });
    await waitFor(() => expect(status()).toBe('authenticated'));
  });

  it('a failed re-check does not sign out a confirmed user; signing out does', async () => {
    const spy = vi.spyOn(globalThis, 'fetch').mockResolvedValue(json(200, me));
    open();
    await screen.findByText('secret');
    spy.mockResolvedValue(json(500));
    await act(async () => { await auth.refresh(); });
    expect(screen.getByText('secret')).toBeTruthy();
    act(() => auth.logout());
    expect(status()).toBe('unauthenticated');
    expect(sessionStorage.getItem(TOKEN)).toBeNull();
  });

  it('ignores the answer of a check that ends after signing out', async () => {
    let answer: (r: Response) => void = () => undefined;
    vi.spyOn(globalThis, 'fetch').mockReturnValue(new Promise((r) => { answer = r; }));
    open('/public');
    act(() => auth.logout());
    await act(async () => { answer(json(200, me)); await Promise.resolve(); });
    expect(status()).toBe('unauthenticated');
    expect(sessionStorage.getItem(TOKEN)).toBeNull();
  });
});
