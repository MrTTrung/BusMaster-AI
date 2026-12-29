import { afterEach, describe, expect, it, vi } from 'vitest';
import {
  ApiError, MAX_PARALLEL_READS, NETWORK_ERROR_MESSAGE, READ_SLOT_LEASE_MS, UNCERTAIN_WRITE_NOTE, apiClient, getAccessToken, getErrorMessage, setAccessToken, setUnauthorizedHandler,
} from './api-client';

const reply = (status: number, body: unknown) =>
  vi.spyOn(globalThis, 'fetch').mockResolvedValue(new Response(JSON.stringify(body), {
    status, headers: { 'Content-Type': 'application/json' },
  }));

const fail = async (): Promise<ApiError> => {
  try { await apiClient.get('/api/v1/x', { auth: false }); } catch (e) { return e as ApiError; }
  throw new Error('expected an error');
};

afterEach(() => vi.restoreAllMocks());

describe('API errors (SM-K)', () => {
  it('shows the Vietnamese message, keeps the code and the original detail', async () => {
    reply(409, { detail: 'Demo data cannot be booked', code: 'DEMO_NOT_BOOKABLE', message: 'Đây là dữ liệu demo: không thể đặt vé hay giao dịch.' });
    const err = await fail();
    expect(err.status).toBe(409);
    expect(err.code).toBe('DEMO_NOT_BOOKABLE');
    expect(err.details).toBe('Demo data cannot be booked');
    expect(getErrorMessage(err, 'x')).toBe('Đây là dữ liệu demo: không thể đặt vé hay giao dịch.');
  });

  it('uses msg_vi for field errors', async () => {
    reply(422, {
      code: 'VALIDATION_ERROR', message: 'Dữ liệu gửi lên không hợp lệ: name: Bắt buộc nhập.',
      detail: [{ loc: ['body', 'name'], msg: 'Field required', type: 'missing', msg_vi: 'Bắt buộc nhập.' }],
    });
    const err = await fail();
    expect(err.message).toBe('Dữ liệu gửi lên không hợp lệ: name: Bắt buộc nhập.');
    expect(err.fieldErrors.name).toBe('Bắt buộc nhập.');
    expect(err.validationIssues[0].type).toBe('missing');
  });

  it('still works with an older response that has only detail', async () => {
    reply(409, { detail: 'License plate already exists' });
    const err = await fail();
    expect(err.code).toBeNull();
    expect(getErrorMessage(err, 'x')).toBe('Xung đột dữ liệu: License plate already exists');
  });
});

describe('401/403/404 envelope (full product integration)', () => {
  it('shows the Vietnamese message of a 404 and of a 403, keeping detail for debugging', async () => {
    reply(404, { detail: 'Vehicle not found', code: 'VEHICLE_NOT_FOUND', message: 'Không tìm thấy xe, hoặc xe nằm ngoài phạm vi bạn được xem.' });
    const err = (await apiClient.get('/api/v1/vehicles/x', { auth: false }).catch((e: ApiError) => e)) as ApiError;
    expect(getErrorMessage(err, 'x')).toBe('Không tìm thấy xe, hoặc xe nằm ngoài phạm vi bạn được xem.');
    expect(err.details).toBe('Vehicle not found');
    reply(403, { detail: 'Insufficient permissions', code: 'FORBIDDEN', message: 'Bạn không có quyền thực hiện thao tác này.' });
    const denied = await apiClient.get('/api/v1/users', { auth: false }).catch((e: ApiError) => e);
    expect(getErrorMessage(denied, 'x')).toBe('Bạn không có quyền thực hiện thao tác này.');
  });

  it('still explains a 403 from an older API without code', async () => {
    reply(403, { detail: 'Insufficient permissions' });
    const err = await apiClient.get('/api/v1/users', { auth: false }).catch((e: ApiError) => e);
    expect(getErrorMessage(err, 'x')).toBe('Không đủ quyền thực hiện thao tác này (Insufficient permissions).');
  });
});

describe('No HTTP answer (staging validation)', () => {
  it('turns the browser "Failed to fetch" into a Vietnamese message, keeping the original', async () => {
    vi.spyOn(globalThis, 'fetch').mockRejectedValue(new TypeError('Failed to fetch'));
    const err = await fail();
    expect(err).toBeInstanceOf(ApiError);
    expect(err.status).toBe(0);
    expect(err.code).toBe('NETWORK_ERROR');
    expect(getErrorMessage(err, 'x')).toBe(NETWORK_ERROR_MESSAGE);
    expect(err.details).toBe('Failed to fetch');
  });

  it('leaves a cancelled request as an AbortError', async () => {
    vi.spyOn(globalThis, 'fetch').mockRejectedValue(new DOMException('aborted', 'AbortError'));
    await expect(apiClient.get('/api/v1/x', { auth: false })).rejects.toMatchObject({ name: 'AbortError' });
  });
});

const page = (status: number, body: string, type: string) =>
  vi.spyOn(globalThis, 'fetch').mockResolvedValue(new Response(body, { status, headers: { 'Content-Type': type } }));

describe('Server failures (redesign Phase 2)', () => {
  it.each([
    [500, 'Máy chủ gặp lỗi khi xử lý yêu cầu. Vui lòng thử lại sau.'],
    [502, 'Máy chủ đang bận hoặc tạm ngưng. Vui lòng thử lại sau ít phút.'],
    [504, 'Máy chủ đang bận hoặc tạm ngưng. Vui lòng thử lại sau ít phút.'],
  ])('explains an HTTP %i without a JSON body in Vietnamese', async (status, message) => {
    page(status, '<html>Bad Gateway</html>', 'text/html');
    const err = await fail();
    expect(err.status).toBe(status);
    expect(getErrorMessage(err, 'x')).toBe(message);
  });

  it('hides an English 5xx detail but keeps a Vietnamese one', async () => {
    reply(503, { detail: 'Service is not configured' });
    expect((await fail()).message).toBe('Máy chủ đang bận hoặc tạm ngưng. Vui lòng thử lại sau ít phút.');
    reply(504, { detail: 'Dịch vụ AI không phản hồi kịp (timeout)' });
    expect((await fail()).message).toBe('Dịch vụ AI không phản hồi kịp (timeout)');
  });

  it('warns that a write without an answer may have been saved, and never sends it twice', async () => {
    const spy = vi.spyOn(globalThis, 'fetch').mockRejectedValue(new TypeError('Failed to fetch'));
    const err = (await apiClient.post('/api/v1/x', {}).catch((e: ApiError) => e)) as ApiError;
    expect(err.message).toBe(`${NETWORK_ERROR_MESSAGE} ${UNCERTAIN_WRITE_NOTE}`);
    expect(spy).toHaveBeenCalledTimes(1);
  });

  it('refuses an HTML page or broken JSON sent with HTTP 200 instead of returning null', async () => {
    page(200, '<html>login to wifi</html>', 'text/html');
    expect((await fail()).code).toBe('INVALID_RESPONSE');
    page(200, '{"items": [', 'application/json');
    expect((await fail()).code).toBe('INVALID_RESPONSE');
  });

  it('does not show a programming error to the user', () => {
    expect(getErrorMessage(new TypeError("Cannot read properties of null (reading 'items')"), 'Không tải được.')).toBe('Không tải được.');
  });
});

describe('401 and the session', () => {
  afterEach(() => { setUnauthorizedHandler(null); setAccessToken(null); });

  it('ends the session once when many requests are refused together', async () => {
    const ended = vi.fn();
    setUnauthorizedHandler(ended);
    setAccessToken('a');
    vi.spyOn(globalThis, 'fetch').mockImplementation(async () => new Response('{}', { status: 401, headers: { 'Content-Type': 'application/json' } }));
    const all = await Promise.allSettled([...Array.from({ length: 12 }, (_, i) => apiClient.get(`/r${i}`)), apiClient.post('/w', {})]);
    expect(all.every((r) => r.status === 'rejected')).toBe(true);
    expect(ended).toHaveBeenCalledTimes(1);
    expect(getAccessToken()).toBeNull();
  });

  it.each([
    ['FORBIDDEN', false], ['OTHER_BRANCH', false], ['NO_ACCESS', false], ['BOOKING_ADMIN_CANCEL_ONLY', false],
    ['ACCOUNT_INACTIVE', true], ['ORGANIZATION_INACTIVE', true], ['DEMO_NOT_HERE', true],
  ])('403 %s ends the session: %s', async (code, ends) => {
    const ended = vi.fn();
    setUnauthorizedHandler(ended);
    setAccessToken('a');
    reply(403, { detail: 'x', code, message: 'Lý do' });
    await expect(apiClient.get('/x')).rejects.toMatchObject({ code, message: 'Lý do' });
    expect(ended).toHaveBeenCalledTimes(ends ? 1 : 0);
    expect(getAccessToken()).toBe(ends ? null : 'a');
  });

  it('a refused sign-in does not touch the session', async () => {
    const ended = vi.fn();
    setUnauthorizedHandler(ended);
    setAccessToken('a');
    reply(403, { detail: 'x', code: 'ACCOUNT_INACTIVE', message: 'Lý do' });
    await apiClient.post('/login', {}, { auth: false }).catch(() => undefined);
    expect(ended).not.toHaveBeenCalled();
  });

  it('ends the session on 401 only, not on 403 or 500', async () => {
    const ended = vi.fn();
    setUnauthorizedHandler(ended);
    setAccessToken('a');
    for (const status of [403, 500, 503]) { reply(status, {}); await apiClient.get('/x').catch(() => undefined); }
    expect(ended).not.toHaveBeenCalled();
    reply(401, {});
    await apiClient.get('/x').catch(() => undefined);
    expect(ended).toHaveBeenCalledTimes(1);
  });

  it('ignores a late 401 of the previous session', async () => {
    const ended = vi.fn();
    setUnauthorizedHandler(ended);
    setAccessToken('old');
    let answer: (r: Response) => void = () => undefined;
    vi.spyOn(globalThis, 'fetch').mockReturnValue(new Promise((r) => { answer = r; }));
    const late = apiClient.get('/x').catch(() => undefined);
    await vi.waitFor(() => expect(fetch).toHaveBeenCalled());
    setAccessToken('new');
    answer(new Response('{}', { status: 401, headers: { 'Content-Type': 'application/json' } }));
    await late;
    expect(ended).not.toHaveBeenCalled();
    expect(getAccessToken()).toBe('new');
  });
});

describe('Read queue', () => {
  const held = () => {
    const answers: Array<() => void> = [];
    const spy = vi.spyOn(globalThis, 'fetch').mockImplementation(() => new Promise((r) => {
      answers.push(() => r(new Response('{}', { status: 200, headers: { 'Content-Type': 'application/json' } })));
    }));
    return { answers, spy };
  };
  const settle = () => new Promise((r) => setTimeout(r, 0));
  afterEach(() => setAccessToken(null));

  it('runs a few reads at a time and finishes all of them; writes and the session check do not wait', async () => {
    const { answers, spy } = held();
    const reads = Array.from({ length: 16 }, (_, i) => apiClient.get(`/r${i}`));
    await settle();
    expect(spy).toHaveBeenCalledTimes(MAX_PARALLEL_READS);
    const write = apiClient.post('/w', {});
    const check = apiClient.get('/me', { urgent: true });
    await settle();
    expect(spy).toHaveBeenCalledTimes(MAX_PARALLEL_READS + 2);
    while (answers.length) { answers.shift()?.(); await settle(); }
    await Promise.all([...reads, write, check]);
    expect(spy).toHaveBeenCalledTimes(18);
  });

  it('gives the slot back after failures and cancelled waits', async () => {
    const { answers, spy } = held();
    const running = Array.from({ length: MAX_PARALLEL_READS }, (_, i) => apiClient.get(`/r${i}`));
    const stop = new AbortController();
    const waiting = apiClient.get('/cancelled', { signal: stop.signal });
    await settle();
    stop.abort();
    await expect(waiting).rejects.toMatchObject({ name: 'AbortError' });
    while (answers.length) { answers.shift()?.(); await settle(); }
    await Promise.all(running);
    spy.mockRejectedValue(new TypeError('down'));
    await Promise.allSettled(Array.from({ length: 10 }, () => apiClient.get('/f')));
    reply(200, { ok: true });
    await expect(apiClient.get('/after')).resolves.toEqual({ ok: true });
  });

  it('serves waiting reads in the order they were asked, whatever is asked later', async () => {
    const { answers, spy } = held();
    const reads = Array.from({ length: MAX_PARALLEL_READS + 2 }, (_, i) => apiClient.get(`/r${i}`));
    await settle();
    reads.push(apiClient.get('/later'));
    while (answers.length) { answers.shift()?.(); await settle(); }
    await Promise.all(reads);
    expect(spy.mock.calls.map(([url]) => url)).toEqual(['/r0', '/r1', '/r2', '/r3', '/r4', '/r5', '/later']);
  });

  it('reads that are never answered do not block the others for ever, and return their slot only once', async () => {
    vi.useFakeTimers();
    try {
      const { answers, spy } = held();
      const stuck = Array.from({ length: MAX_PARALLEL_READS }, (_, i) => apiClient.get(`/stuck${i}`));
      const rest = Array.from({ length: MAX_PARALLEL_READS + 3 }, (_, i) => apiClient.get(`/r${i}`));
      await vi.advanceTimersByTimeAsync(READ_SLOT_LEASE_MS - 1);
      expect(spy).toHaveBeenCalledTimes(MAX_PARALLEL_READS);
      await vi.advanceTimersByTimeAsync(1);
      expect(spy).toHaveBeenCalledTimes(MAX_PARALLEL_READS * 2);
      answers.slice(0, MAX_PARALLEL_READS).forEach((a) => a()); // the late answers must not free a second slot
      await Promise.all(stuck);
      await vi.advanceTimersByTimeAsync(0);
      expect(spy).toHaveBeenCalledTimes(MAX_PARALLEL_READS * 2);
      answers.splice(0, MAX_PARALLEL_READS);
      while (answers.length) { answers.shift()?.(); await vi.advanceTimersByTimeAsync(0); }
      await Promise.all(rest);
      expect(vi.getTimerCount()).toBe(0);
    } finally { vi.useRealTimers(); }
  });

  it('never runs a waiting read of one account with the token of another', async () => {
    const { answers, spy } = held();
    setAccessToken('first');
    const running = Array.from({ length: MAX_PARALLEL_READS }, (_, i) => apiClient.get(`/r${i}`));
    const waiting = apiClient.get('/private');
    waiting.catch(() => undefined);
    await settle();
    setAccessToken('second');
    while (answers.length) { answers.shift()?.(); await settle(); }
    await Promise.all(running);
    await expect(waiting).rejects.toMatchObject({ name: 'AbortError' });
    expect(spy).toHaveBeenCalledTimes(MAX_PARALLEL_READS);
  });
});
