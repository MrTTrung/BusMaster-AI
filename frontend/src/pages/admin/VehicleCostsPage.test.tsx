import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { QueryWrapper } from '@/test/query-wrapper';
import { cleanup, fireEvent, render, screen, within } from '@testing-library/react';
import { VehicleCostsPage } from './VehicleCostsPage';
import { vehicleCostService, type VehicleCost } from '@/services/vehicle-costs';

let role = 'ADMIN';
const toast = vi.fn();
vi.mock('@/context/AuthContext', () => ({ useAuth: () => ({ user: { role } }) }));
vi.mock('@/components/ui/toast', () => ({ useToast: () => ({ toast }) }));
vi.mock('@/services/vehicles', () => ({ vehicleService: { getVehicles: vi.fn().mockResolvedValue({ items: [{ id: 'v1', licensePlate: '51B-00001' }] }) } }));
vi.mock('@/services/vehicle-costs', async (importOriginal) => ({
  ...(await importOriginal<typeof import('@/services/vehicle-costs')>()),
  vehicleCostService: { list: vi.fn(), summary: vi.fn(), create: vi.fn(), void: vi.fn() },
}));
const svc = vi.mocked(vehicleCostService);
const row = (over: Partial<VehicleCost> = {}): VehicleCost => ({
  id: 'c1', vehicleId: 'v1', vehiclePlate: '51B-00001', category: 'FUEL', amount: '500000.00', incurredOn: '2026-12-20',
  liters: '20.00', odometer: null, charterTripId: null, rideTripId: null, note: 'Đổ dầu', status: 'RECORDED', voidReason: null,
  recordedByName: 'Nhân viên', createdAt: '2026-12-20T01:00:00Z', ...over,
});

beforeEach(() => {
  vi.clearAllMocks();
  svc.list.mockResolvedValue({ items: [row(), row({ id: 'c2', status: 'VOIDED', voidReason: 'Nhập nhầm' })], total: 2 });
  svc.summary.mockResolvedValue([{ vehicleId: 'v1', vehiclePlate: '51B-00001', fuel: '500000.00', toll: '35000.00', other: '0.00', maintenance: '250000.00', total: '785000.00', fuelLiters: '20.00' }]);
});
afterEach(cleanup);

describe('VehicleCostsPage (ERP-1)', () => {
  it('shows totals including maintenance; ADMIN voids a recorded row with a reason', async () => {
    role = 'ADMIN';
    svc.void.mockResolvedValue(row({ status: 'VOIDED' }));
    render(<VehicleCostsPage />, { wrapper: QueryWrapper });
    expect(await screen.findByText(/lý do huỷ: Nhập nhầm/)).toBeTruthy();
    const totals = screen.getByLabelText('Tổng chi phí trong kỳ');
    expect(within(totals).getByText('Bảo dưỡng')).toBeTruthy();
    expect(within(totals).getByText(/785\.000/)).toBeTruthy();
    expect(screen.getAllByRole('button', { name: 'Huỷ dòng' })).toHaveLength(1); // only the RECORDED row
    fireEvent.click(screen.getByRole('button', { name: 'Huỷ dòng' }));
    fireEvent.change(screen.getByLabelText('Lý do huỷ'), { target: { value: 'Ghi trùng' } });
    fireEvent.click(screen.getAllByRole('button', { name: 'Huỷ dòng' }).at(-1)!);
    await vi.waitFor(() => expect(svc.void).toHaveBeenCalledWith('c1', 'Ghi trùng'));
  });

  it('STAFF cannot void; an inverted date range is refused before calling the API', async () => {
    role = 'STAFF';
    render(<VehicleCostsPage />, { wrapper: QueryWrapper });
    await screen.findAllByText('51B-00001');
    expect(screen.queryByRole('button', { name: 'Huỷ dòng' })).toBeNull();
    const calls = svc.list.mock.calls.length;
    fireEvent.change(screen.getByLabelText('Từ ngày'), { target: { value: '2099-01-01' } });
    expect(await screen.findByText(/phải trước hoặc bằng/)).toBeTruthy();
    expect(svc.list.mock.calls.length).toBe(calls);
  });

  it('the form blocks a future date and a zero amount', async () => {
    role = 'STAFF';
    render(<VehicleCostsPage />, { wrapper: QueryWrapper });
    fireEvent.click(screen.getByRole('button', { name: /Ghi chi phí/ }));
    const save = screen.getAllByRole('button', { name: /Ghi chi phí/ }).at(-1) as HTMLButtonElement;
    fireEvent.change(await screen.findByLabelText('Xe *'), { target: { value: 'v1' } });
    fireEvent.change(screen.getByLabelText('Số tiền (VND) *'), { target: { value: '0' } });
    expect(save.disabled).toBe(true);
    fireEvent.change(screen.getByLabelText('Số tiền (VND) *'), { target: { value: '120000' } });
    fireEvent.change(screen.getByLabelText('Ngày phát sinh *'), { target: { value: '2099-01-01' } });
    expect(save.disabled).toBe(true);
    expect(screen.getByText(/tương lai/)).toBeTruthy();
  });
});
