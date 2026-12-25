import { afterEach, describe, expect, it, vi } from 'vitest';
import { ApiError, NETWORK_ERROR_MESSAGE, apiClient, getErrorMessage } from './api-client';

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
