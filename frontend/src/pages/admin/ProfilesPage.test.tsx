import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { cleanup, fireEvent, render, screen, within } from '@testing-library/react';
import { ProfilesPage } from './ProfilesPage';
import { hasContactData, profileService, type Profile, type VehicleContent } from '@/services/profiles';
import { vehicleService } from '@/services/vehicles';
import { driverService } from '@/services/drivers';

let role = 'ADMIN';
const toast = vi.fn();
vi.mock('@/context/AuthContext', () => ({ useAuth: () => ({ user: { role } }) }));
vi.mock('@/components/ui/toast', () => ({ useToast: () => ({ toast }) }));
vi.mock('@/services/vehicles', () => ({ vehicleService: { getVehicles: vi.fn() } }));
vi.mock('@/services/drivers', () => ({ driverService: { getDrivers: vi.fn() } }));
vi.mock('@/services/profiles', async (importOriginal) => ({
  ...(await importOriginal<typeof import('@/services/profiles')>()),
  profileService: { listVehicles: vi.fn(), listDrivers: vi.fn(), saveVehicle: vi.fn(), saveDriver: vi.fn(), action: vi.fn() },
}));

const svc = vi.mocked(profileService);
const pending: Profile<VehicleContent> = {
  id: 'p1', subjectId: 'v1', subjectLabel: '51B-1', status: 'PENDING_REVIEW', publishedAt: null, reviewNote: null,
  content: { headline: 'Limousine VIP', description: null, amenities: [] }, hasUnpublishedChanges: true, updatedAt: '',
  published: { headline: 'Limousine 9 chỗ', description: null, amenities: [] },
};

beforeEach(() => {
  role = 'ADMIN'; toast.mockReset();
  vi.mocked(vehicleService.getVehicles).mockResolvedValue({
    items: [{ id: 'v1', licensePlate: '51B-1', vehicleType: 'Limousine', seatCapacity: 9 }, { id: 'v2', licensePlate: '51B-2', vehicleType: 'Ghế ngồi', seatCapacity: 29 }] as never,
    total: 2, skip: 0, limit: 500,
  });
  vi.mocked(driverService.getDrivers).mockResolvedValue({ items: [], total: 0, skip: 0, limit: 500 });
  svc.listVehicles.mockResolvedValue([pending]);
  svc.listDrivers.mockResolvedValue([]);
  svc.action.mockResolvedValue(pending);
});
afterEach(cleanup);

describe('ProfilesPage', () => {
  it('ADMIN sees the review queue with the version still public, and approves', async () => {
    render(<ProfilesPage />);
    expect(await screen.findByText(/đang công khai: “Limousine 9 chỗ”/)).toBeTruthy();
    expect(screen.queryByText('51B-2')).toBeNull(); // filtered to pending
    fireEvent.click(screen.getByRole('button', { name: /Duyệt/ }));
    await vi.waitFor(() => expect(svc.action).toHaveBeenCalledWith('vehicles', 'v1', 'approve', undefined));
  });

  it('rejecting needs a reason', async () => {
    render(<ProfilesPage />);
    fireEvent.click(await screen.findByRole('button', { name: 'Từ chối' }));
    const dialog = await screen.findByRole('dialog');
    const confirm = within(dialog).getByRole('button', { name: 'Từ chối' }) as HTMLButtonElement;
    expect(confirm.disabled).toBe(true);
    fireEvent.change(within(dialog).getByLabelText('Lý do từ chối'), { target: { value: 'Ảnh chưa đúng xe' } });
    fireEvent.click(confirm);
    await vi.waitFor(() => expect(svc.action).toHaveBeenCalledWith('vehicles', 'v1', 'reject', 'Ảnh chưa đúng xe'));
  });

  it('STAFF cannot approve and sees every vehicle by default', async () => {
    role = 'STAFF';
    render(<ProfilesPage />);
    expect(await screen.findByText('51B-2')).toBeTruthy();
    expect(screen.getByText('Chưa tạo hồ sơ')).toBeTruthy();
    expect(screen.queryByRole('button', { name: /^Duyệt$/ })).toBeNull();
  });
});

describe('hasContactData', () => {
  it('flags phone numbers and e-mails like the backend', () => {
    expect(hasContactData('Gọi 0901 234 567')).toBe(true);
    expect(hasContactData('a@b.vn')).toBe(true);
    expect(hasContactData('12 năm kinh nghiệm, xe 29 chỗ')).toBe(false);
  });
});
