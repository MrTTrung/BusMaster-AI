import { cleanup, fireEvent, render, screen, within } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { DriverLayout } from './DriverLayout';

const logout = vi.fn();
vi.mock('@/context/AuthContext', () => ({
  useAuth: () => ({ user: { fullName: 'Nguyễn Hoàng Phương Anh', email: 'driver@example.com', role: 'DRIVER' }, logout }),
}));

afterEach(() => { cleanup(); logout.mockClear(); });

const open = (path: string) => render(
  <MemoryRouter initialEntries={[path]}>
    <Routes>
      <Route path="/driver" element={<DriverLayout />}>
        <Route path="*" element={<p>Nội dung trang</p>} />
      </Route>
      <Route path="/profile" element={<p>Trang hồ sơ</p>} />
    </Routes>
  </MemoryRouter>
);
const openMenu = async () => {
  await vi.waitFor(() => expect(screen.getByRole('button', { name: /^Tài khoản/ }).getAttribute('aria-haspopup')).toBe('menu'));
  fireEvent.keyDown(screen.getByRole('button', { name: /^Tài khoản/ }), { key: 'Enter' });
  return screen.findByRole('menu');
};

describe('DriverLayout', () => {
  it('keeps every driver destination and marks the current one', () => {
    open('/driver/rides');
    const nav = screen.getByRole('navigation', { name: 'Điều hướng tài xế' });
    const links = within(nav).getAllByRole('link');
    expect(links.map((a) => [a.getAttribute('aria-label'), a.getAttribute('href')])).toEqual([
      ['Chuyến của tôi', '/driver/trips'],
      ['Chuyến đi chung', '/driver/rides'],
      ['Hồ sơ công khai', '/driver/my-profile'],
      ['Trợ lý AI', '/driver/copilot'],
    ]);
    expect(links.filter((a) => a.getAttribute('aria-current') === 'page').map((a) => a.getAttribute('href'))).toEqual(['/driver/rides']);
    expect(screen.getByText('Nội dung trang')).toBeTruthy();
  });

  it('marks the public profile while writing Journal posts, which are opened from it', () => {
    open('/driver/blog');
    expect(screen.getByRole('link', { name: 'Hồ sơ công khai' }).getAttribute('aria-current')).toBe('page');
  });

  it('shows the full name in one truncated line', () => {
    open('/driver/trips');
    const name = screen.getByText('Nguyễn Hoàng Phương Anh');
    expect(name.className).toContain('truncate');
    expect(name.getAttribute('title')).toBe('Nguyễn Hoàng Phương Anh');
  });

  it('opens the account page and signs out from the account menu', async () => {
    open('/driver/trips');
    let menu = await openMenu();
    expect(within(menu).getAllByRole('menuitemradio').map((i) => i.textContent?.trim())).toEqual(['Sáng', 'Tối', 'Theo hệ thống']);
    fireEvent.click(within(menu).getByRole('menuitem', { name: 'Đăng xuất' }));
    expect(logout).toHaveBeenCalledTimes(1);
    menu = await openMenu();
    fireEvent.click(within(menu).getByRole('menuitem', { name: 'Hồ sơ của tôi' }));
    expect(await screen.findByText('Trang hồ sơ')).toBeTruthy();
  });
});
