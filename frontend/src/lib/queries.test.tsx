import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { act, cleanup, render, screen, waitFor } from '@testing-library/react';
import { focusManager, onlineManager, useMutation } from '@tanstack/react-query';
import { QueryProvider } from '@/app/query-provider';
import { getAccessToken, setAccessToken, setUnauthorizedHandler } from '@/lib/api-client';
import { useFeedFilters, usePublicStops, useVehicleOptions, useVehiclesChanged } from './queries';

// The real services and API client; only fetch and the signed-in user are replaced.
let user: { id: string; role: string } | null = null;
vi.mock('@/context/AuthContext', () => ({ useAuth: () => ({ user, isAuthenticated: Boolean(user), status: user ? 'authenticated' : 'unauthenticated' }) }));

const json = (status: number, body: unknown) => new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } });
const plate = (name: string) => json(200, { items: [{ id: name, license_plate: name }], total: 1, skip: 0, limit: 500 });
let answer: () => Promise<Response>;
let calls: string[];

const Vehicles = () => <p>xe: {useVehicleOptions().map((v) => v.licensePlate).join()}</p>;
const Stops = () => { const q = usePublicStops(); return <p>{q.isPending ? 'đang tải' : q.error ? 'lỗi' : `điểm: ${q.data.length}`}</p>; };
const Filters = () => { useFeedFilters(); return null; };
let changed: () => void;
const Editor = () => { const c = useVehiclesChanged(); return <button onClick={c} ref={() => { changed = c; }}>sửa</button>; };
const app = (ui: React.ReactNode) => <QueryProvider>{ui}</QueryProvider>;
const settle = () => act(async () => { await new Promise((r) => setTimeout(r, 20)); });

beforeEach(() => {
  user = { id: 'u1', role: 'ADMIN' }; setAccessToken('t1'); calls = [];
  answer = async () => plate('51B-1');
  vi.spyOn(globalThis, 'fetch').mockImplementation((url) => { calls.push(String(url)); return answer(); });
});
afterEach(() => {
  cleanup(); vi.useRealTimers(); setAccessToken(null); setUnauthorizedHandler(null); focusManager.setFocused(undefined); onlineManager.setOnline(true);
});

describe('shared cached reads', () => {
  it('asks once for several users of a list and again only after it is a minute old', async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    const { rerender } = render(app(<><Vehicles /><Vehicles /></>));
    await waitFor(() => expect(screen.getAllByText('xe: 51B-1')).toHaveLength(2));
    rerender(app(null));
    await act(() => vi.advanceTimersByTimeAsync(50_000));
    rerender(app(<Vehicles />));
    expect(screen.getByText('xe: 51B-1')).toBeTruthy(); // no loading state
    expect(calls).toHaveLength(1);
    rerender(app(null));
    await act(() => vi.advanceTimersByTimeAsync(11_000));
    rerender(app(<Vehicles />));
    await waitFor(() => expect(calls).toHaveLength(2));
  });

  it('sends nothing on focus or when the network returns, even when the data is old', async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    render(app(<><Vehicles /><Filters /></>));
    await waitFor(() => expect(calls).toHaveLength(2));
    await act(() => vi.advanceTimersByTimeAsync(10 * 60_000));
    await act(async () => { focusManager.setFocused(false); focusManager.setFocused(true); onlineManager.setOnline(false); onlineManager.setOnline(true); });
    await act(() => vi.advanceTimersByTimeAsync(5_000));
    expect(calls).toHaveLength(2);
  });

  it.each([401, 403, 409, 422, 429, 500, 503])('does not repeat a read that failed with HTTP %i', async (status) => {
    answer = async () => json(status, {});
    render(app(<Stops />));
    await screen.findByText('lỗi');
    await settle();
    expect(calls).toHaveLength(1);
  });

  it('keeps the token on 403, 5xx and no network', async () => {
    const ended = vi.fn(); setUnauthorizedHandler(ended);
    for (const bad of [async () => json(403, { code: 'FORBIDDEN' }), async () => json(503, {}), () => Promise.reject(new TypeError('Failed to fetch'))]) {
      answer = bad; calls = [];
      const { unmount } = render(app(<Vehicles />));
      await waitFor(() => expect(calls).toHaveLength(1));
      await settle(); unmount();
    }
    expect(ended).not.toHaveBeenCalled();
    expect(getAccessToken()).toBe('t1');
  });

  it('fails at once when the browser is offline instead of waiting to send later', async () => {
    onlineManager.setOnline(false);
    answer = () => Promise.reject(new TypeError('Failed to fetch'));
    render(app(<Stops />));
    await screen.findByText('lỗi');
    onlineManager.setOnline(true);
    await settle();
    expect(calls).toHaveLength(1);
  });

  it('never sends a failed write again', async () => {
    const send = vi.fn().mockRejectedValue(new Error('503'));
    const Write = () => { const m = useMutation({ mutationFn: send }); return <button onClick={() => m.mutate()}>gửi {m.status}</button>; };
    render(app(<Write />));
    act(() => screen.getByRole('button').click());
    await screen.findByText('gửi error');
    await settle();
    expect(send).toHaveBeenCalledTimes(1);
  });

  it('reads the vehicles again after one was changed', async () => {
    render(app(<><Vehicles /><Editor /></>));
    await screen.findByText('xe: 51B-1');
    answer = async () => plate('51B-2');
    act(() => changed());
    await screen.findByText('xe: 51B-2');
    expect(calls).toHaveLength(2);
  });
});

describe('cache and accounts', () => {
  it('never shows the answer of one account to the next, also when it arrives late', async () => {
    const { rerender } = render(app(<Vehicles />));
    await screen.findByText('xe: 51B-1');
    let late: (r: Response) => void = () => undefined;
    user = { id: 'u2', role: 'STAFF' }; setAccessToken('t2');
    answer = () => new Promise((r) => { late = r; });
    rerender(app(<Vehicles />));
    expect(screen.getByText('xe:')).toBeTruthy();
    await waitFor(() => expect(calls).toHaveLength(2));
    user = { id: 'u3', role: 'STAFF' }; setAccessToken('t3');
    answer = async () => plate('51B-3');
    rerender(app(<Vehicles />));
    await screen.findByText('xe: 51B-3');
    await act(async () => { late(plate('51B-LATE')); });
    await settle();
    expect(screen.getByText('xe: 51B-3')).toBeTruthy();
    // Back to the first account: its old answer is gone, so it is asked again.
    user = { id: 'u1', role: 'ADMIN' }; setAccessToken('t1');
    answer = () => new Promise(() => undefined);
    rerender(app(<Vehicles />));
    expect(screen.getByText('xe:')).toBeTruthy();
    await waitFor(() => expect(calls).toHaveLength(4));
  });
});
