import { afterEach, describe, expect, it, vi } from 'vitest';
import { cleanup, render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { AdminLayout } from './AdminLayout';
import { TooltipProvider } from '@/components/ui/tooltip';

// Staging validation: with the DEMO banner on top, the sidebar must start below the
// banner + header block instead of a fixed 4rem (it used to cover the menu button on
// mobile and push its own bottom off screen on desktop).
vi.mock('@/context/AuthContext', () => ({
  useAuth: () => ({
    user: { fullName: 'Demo Admin', email: 'demo@example.com', role: 'ADMIN', organizationIsDemo: true },
    logout: vi.fn(),
  }),
}));

afterEach(cleanup);

describe('AdminLayout with the DEMO banner', () => {
  it('keeps the banner and the header in one sticky block and sizes the sidebar from it', () => {
    vi.spyOn(HTMLElement.prototype, 'getBoundingClientRect').mockReturnValue({ height: 104 } as DOMRect);
    render(<TooltipProvider><MemoryRouter initialEntries={['/admin/dashboard']}><AdminLayout /></MemoryRouter></TooltipProvider>);
    const banner = screen.getByRole('status');
    expect(banner.textContent).toContain('DEMO');
    const block = banner.parentElement as HTMLElement;
    expect(block.className).toContain('sticky');
    expect(block.querySelector('header')).not.toBeNull();
    const sidebar = document.getElementById(screen.getByRole('complementary', { name: 'Điều hướng quản trị' }).id) as HTMLElement;
    expect(sidebar.style.top).toBe('104px');
    expect(sidebar.style.height.replace(/\s/g, '')).toMatch(/^calc\((100vh-104px|-104px\+100vh)\)$/);
    expect(sidebar.className).not.toContain('top-16');
  });
});
