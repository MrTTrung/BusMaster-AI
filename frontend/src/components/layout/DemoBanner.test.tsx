import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { cleanup, render, screen } from '@testing-library/react';
import { DemoBanner } from './DemoBanner';
import { siteService } from '@/services/site';
import { mapAuthUser } from '@/types/auth';

const auth = { user: null as null | { organizationIsDemo?: boolean } };
vi.mock('@/context/AuthContext', () => ({ useAuth: () => auth }));
vi.mock('@/services/site', () => ({ siteService: { isDemo: vi.fn() } }));
const site = vi.mocked(siteService);

beforeEach(() => { vi.clearAllMocks(); auth.user = null; site.isDemo.mockResolvedValue(false); });
afterEach(cleanup);

describe('DemoBanner (SM-K)', () => {
  it('is shown for an account of a demo organization', () => {
    auth.user = { organizationIsDemo: true };
    render(<DemoBanner />);
    expect(screen.getByRole('status').textContent).toContain('Không thể đặt vé');
    expect(site.isDemo).not.toHaveBeenCalled(); // admin/driver screens do not ask the public site
  });

  it('is not shown for a real company', async () => {
    auth.user = { organizationIsDemo: false };
    render(<DemoBanner checkPublicSite />);
    await vi.waitFor(() => expect(site.isDemo).toHaveBeenCalled());
    expect(screen.queryByRole('status')).toBeNull();
  });

  it('is shown on the public site when the public company is a demo one', async () => {
    site.isDemo.mockResolvedValue(true);
    render(<DemoBanner checkPublicSite />);
    expect(await screen.findByText('DEMO')).toBeTruthy();
  });

  it('maps the flag from the API and treats a missing one as real', () => {
    const wire = { id: '1', full_name: 'A', email: 'a@x.vn', role: 'ADMIN', is_active: true, created_at: '', updated_at: '' };
    expect(mapAuthUser({ ...wire, organization_is_demo: true }).organizationIsDemo).toBe(true);
    expect(mapAuthUser(wire).organizationIsDemo).toBe(false);
  });
});
