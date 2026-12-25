import { afterEach, describe, expect, it, vi } from 'vitest';
import { cleanup, render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { DriverProfilePage } from './DriverProfilePage';
import { ApiError } from '@/lib/api-client';
import { profileService } from '@/services/profiles';

vi.mock('@/components/ui/toast', () => ({ useToast: () => ({ toast: vi.fn() }) }));
vi.mock('@/services/profiles', async (importOriginal) => ({
  ...(await importOriginal<typeof import('@/services/profiles')>()),
  profileService: { myProfile: vi.fn(), saveMyProfile: vi.fn(), submitMyProfile: vi.fn() },
}));

const svc = vi.mocked(profileService);
const renderPage = () => render(<MemoryRouter><DriverProfilePage /></MemoryRouter>);
afterEach(cleanup);

describe('DriverProfilePage', () => {
  it('no profile yet (404 PROFILE_NOT_FOUND, Vietnamese message): shows the empty form, not an error', async () => {
    svc.myProfile.mockRejectedValue(new ApiError('Hồ sơ chưa được tạo.', 404, 'Profile not created yet', 'PROFILE_NOT_FOUND'));
    renderPage();
    expect(await screen.findByText('Hồ sơ công khai của tôi')).toBeTruthy();
    expect(screen.queryByText('Hồ sơ chưa được tạo.')).toBeNull();
  });

  it('older API without code: still recognised from the English detail', async () => {
    svc.myProfile.mockRejectedValue(new ApiError('Profile not created yet', 404, 'Profile not created yet'));
    renderPage();
    expect(await screen.findByText('Hồ sơ công khai của tôi')).toBeTruthy();
  });

  it('account not linked to a driver (DRIVER_PROFILE_NOT_FOUND): shows the API message as an error', async () => {
    const msg = 'Không tìm thấy hồ sơ tài xế, hoặc hồ sơ tài xế nằm ngoài phạm vi bạn được xem.';
    svc.myProfile.mockRejectedValue(new ApiError(msg, 404, 'Driver profile not found', 'DRIVER_PROFILE_NOT_FOUND'));
    renderPage();
    expect(await screen.findByText(msg)).toBeTruthy();
    expect(screen.queryByText('Hồ sơ công khai của tôi')).toBeNull();
  });
});
