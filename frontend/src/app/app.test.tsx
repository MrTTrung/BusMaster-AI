import { act, cleanup, fireEvent, render, screen } from '@testing-library/react';
import { createMemoryRouter, Link, Outlet, RouterProvider, type RouteObject } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { router } from '@/routes';
import { AppRoot, titled } from './app-root';
import { isMissingPageFile, mayReloadOnce, RouteError } from './route-error';

const reload = vi.fn();
const Boom = ({ error }: { error: Error }) => { throw error; };
const missing = new TypeError('Failed to fetch dynamically imported module: https://x/assets/P-1.js');
const open = (error: Error, at = '/bad') => {
  const r = createMemoryRouter([{ element: <AppRoot />, children: [{
    path: '/', element: <><nav>menu <Link to="/ok">ok</Link></nav><Outlet /></>,
    children: [{ errorElement: <RouteError reload={reload} />, children: [
      { path: 'bad', element: <Boom error={error} /> },
      { path: 'ok', handle: titled('Trang tốt'), element: <p>fine</p> },
    ] }],
  }] }], { initialEntries: [at] });
  render(<RouterProvider router={r} />);
  return r;
};

// These errors are thrown on purpose: keep them out of the test output.
const quiet = (e: ErrorEvent) => e.preventDefault();
beforeEach(() => { window.addEventListener('error', quiet); vi.spyOn(console, 'error').mockImplementation(() => undefined); vi.spyOn(window, 'scrollTo').mockImplementation(() => undefined); });
afterEach(() => { cleanup(); window.removeEventListener('error', quiet); vi.restoreAllMocks(); reload.mockClear(); sessionStorage.clear(); });

describe('a page that fails', () => {
  it('keeps the menu, shows no technical text and lets the user move on', async () => {
    open(new Error('secret stack detail'));
    expect(screen.getByRole('alert').textContent).toContain('Trang này gặp lỗi');
    expect(document.body.textContent).not.toContain('secret stack detail');
    expect(reload).not.toHaveBeenCalled();
    fireEvent.click(screen.getByText('ok'));
    expect(await screen.findByText('fine')).toBeTruthy();
    expect(document.title).toBe('Trang tốt | AI Smart Bus');
  });

  it('reloads once by itself when the page file is gone, then asks', () => {
    open(missing);
    expect(reload).toHaveBeenCalledTimes(1);
    cleanup();
    open(missing);
    expect(reload).toHaveBeenCalledTimes(1);
    expect(screen.getByRole('alert').textContent).toContain('Không tải được trang');
    fireEvent.click(screen.getByRole('button', { name: /Tải lại trang/ }));
    expect(reload).toHaveBeenCalledTimes(2);
  });

  it('does not reload while offline', () => {
    vi.spyOn(navigator, 'onLine', 'get').mockReturnValue(false);
    expect(mayReloadOnce()).toBe(false);
  });

  it('recognises the message of each browser', () => {
    for (const m of ['Failed to fetch dynamically imported module: x', 'error loading dynamically imported module: x', 'Importing a module script failed.', 'Unable to preload CSS for /a.css']) {
      expect(isMissingPageFile(new TypeError(m))).toBe(true);
    }
    expect(isMissingPageFile(new TypeError('Failed to fetch'))).toBe(false);
  });
});

describe('scroll', () => {
  it('goes to the top on a new page, not on a filter change or going back', async () => {
    const r = open(missing, '/ok');
    vi.mocked(window.scrollTo).mockClear();
    await act(() => r.navigate('/ok?tab=2'));
    expect(window.scrollTo).not.toHaveBeenCalled();
    await act(() => r.navigate('/bad'));
    expect(window.scrollTo).toHaveBeenCalledTimes(1);
    await act(() => r.navigate(-1));
    expect(window.scrollTo).toHaveBeenCalledTimes(1);
  });
});

describe('application routes', () => {
  type Flat = { path: string; route: RouteObject; boundaries: number };
  const walk = (routes: RouteObject[], base = '', boundaries = 0): Flat[] => routes.flatMap((route) => {
    const path = route.path?.startsWith('/') ? route.path : [base, route.path].filter(Boolean).join('/').replace('//', '/');
    const inside = boundaries + (route.errorElement || route.hasErrorBoundary ? 1 : 0);
    return route.children ? walk(route.children, path, inside) : [{ path, route, boundaries: inside }];
  });
  const pages = walk(router.routes as RouteObject[]);

  it('gives every page a title and an error boundary inside its layout', () => {
    expect(pages.length).toBe(59);
    const redirects = ['/', '/admin', '/driver'];
    for (const p of pages) {
      if (!redirects.includes(p.path)) expect((p.route.handle as { title?: string } | undefined)?.title, p.path).toBeTruthy();
      expect(p.boundaries, p.path).toBe(['/login', '/register', '*', '/*'].includes(p.path) ? 1 : 2);
    }
  });
});
