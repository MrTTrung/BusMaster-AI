import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { QueryWrapper } from '@/test/query-wrapper';
import { cleanup, fireEvent, render, screen, within } from '@testing-library/react';
import { VehicleDocumentsPage } from './VehicleDocumentsPage';
import { validateDocument, vehicleDocumentService, type VehicleDocument } from '@/services/vehicle-documents';
import { vehicleService } from '@/services/vehicles';

let role = 'ADMIN';
const toast = vi.fn();
vi.mock('@/context/AuthContext', () => ({ useAuth: () => ({ user: { role } }) }));
vi.mock('@/components/ui/toast', () => ({ useToast: () => ({ toast }) }));
vi.mock('@/services/vehicles', () => ({ vehicleService: { getVehicles: vi.fn() } }));
vi.mock('@/services/vehicle-documents', async (importOriginal) => ({
  ...(await importOriginal<typeof import('@/services/vehicle-documents')>()),
  vehicleDocumentService: { list: vi.fn(), create: vi.fn(), update: vi.fn(), verify: vi.fn(), history: vi.fn() },
}));

const svc = vi.mocked(vehicleDocumentService);
const doc = (over: Partial<VehicleDocument> = {}): VehicleDocument => ({
  id: 'd1', vehicleId: 'v1', vehiclePlate: '51B-12345', docType: 'INSURANCE', title: null, documentNumber: 'BH-1',
  issuer: null, issuedOn: null, expiresOn: '2027-03-04', note: null, status: 'PENDING_VERIFICATION', daysLeft: 3,
  alert: 'D7', verifiedByName: null, verifiedAt: null, updatedAt: '', ...over,
});

beforeEach(() => {
  role = 'ADMIN'; toast.mockReset();
  vi.mocked(vehicleService.getVehicles).mockResolvedValue({ items: [], total: 0, skip: 0, limit: 500 });
  svc.list.mockImplementation(async (p) => (p?.alertsOnly ? [doc()] : [doc(), doc({ id: 'd2', docType: 'BADGE', status: 'VALID', alert: null, daysLeft: 200 })]));
  svc.verify.mockResolvedValue(doc({ status: 'EXPIRING' }));
});
afterEach(cleanup);

describe('VehicleDocumentsPage', () => {
  it('shows alerts and documents from the API; ADMIN verifies', async () => {
    render(<VehicleDocumentsPage />, { wrapper: QueryWrapper });
    const alertBox = (await screen.findByText('Cần xử lý')).closest('section') as HTMLElement;
    expect(await within(alertBox).findByText(/51B-12345 · Bảo hiểm · Còn 3 ngày/)).toBeTruthy();
    expect(await screen.findByText('Phù hiệu')).toBeTruthy();
    fireEvent.click(screen.getByRole('button', { name: 'Xác minh' }));
    await vi.waitFor(() => expect(svc.verify).toHaveBeenCalledWith('d1'));
  });

  it('hides verification from STAFF', async () => {
    role = 'STAFF';
    render(<VehicleDocumentsPage />, { wrapper: QueryWrapper });
    expect(await screen.findByText('Phù hiệu')).toBeTruthy();
    expect(screen.queryByRole('button', { name: 'Xác minh' })).toBeNull();
  });

  it('shows an empty list honestly', async () => {
    svc.list.mockResolvedValue([]);
    render(<VehicleDocumentsPage />, { wrapper: QueryWrapper });
    expect(await screen.findByText('Chưa có giấy tờ nào')).toBeTruthy();
    expect(await screen.findByText('Không có giấy tờ nào sắp hết hạn.')).toBeTruthy();
  });
});

describe('validateDocument', () => {
  it('mirrors the backend rules', () => {
    expect(validateDocument({ vehicleId: '', docType: 'INSURANCE' }).vehicleId).toBeTruthy();
    expect(validateDocument({ vehicleId: 'v', docType: 'OTHER', title: ' ' }).title).toBeTruthy();
    expect(validateDocument({ vehicleId: 'v', docType: 'BADGE', issuedOn: '2027-02-01', expiresOn: '2027-01-01' }).expiresOn).toBeTruthy();
    expect(validateDocument({ vehicleId: 'v', docType: 'BADGE', issuedOn: '2027-01-01', expiresOn: '2027-02-01' })).toEqual({});
  });
});
