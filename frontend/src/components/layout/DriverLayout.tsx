import React, { lazy, Suspense } from 'react';
import { Link, Outlet, useLocation } from 'react-router-dom';
import { BadgeCheck, Bus, ClipboardList, MessagesSquare, Waypoints } from 'lucide-react';
import { useAuth } from '@/context/AuthContext';
import { DemoBanner } from '@/components/layout/DemoBanner';
import { cn } from '@/lib/utils';
import { DriverTriggerFace, driverTriggerClass } from './account-trigger';

// Radix menu is only needed once the page is up: keep it out of the main bundle.
const DriverAccountMenu = lazy(() => import('./account-menus').then((m) => ({ default: m.DriverAccountMenu })));

/** `short` is what fits a quarter of a 320px screen; `label` is shown from `sm` and is always the accessible name. */
const NAV = [
  { label: 'Chuyến của tôi', short: 'Chuyến', to: '/driver/trips', icon: ClipboardList, paths: ['/driver/trips'] },
  { label: 'Chuyến đi chung', short: 'Đi chung', to: '/driver/rides', icon: Waypoints, paths: ['/driver/rides'] },
  // Journal posts are opened from the public profile page, so it stays marked there.
  { label: 'Hồ sơ công khai', short: 'Hồ sơ', to: '/driver/my-profile', icon: BadgeCheck, paths: ['/driver/my-profile', '/driver/blog'] },
  { label: 'Trợ lý AI', short: 'Trợ lý AI', to: '/driver/copilot', icon: MessagesSquare, paths: ['/driver/copilot'] },
];

/**
 * Driver shell: full width on phones, a centred readable column on larger
 * screens (no phone mock-up frame). The header has two rows: who is signed in
 * plus the account menu, then the four destinations in equal columns. Six icon
 * buttons used to share one row with the name and squeezed it to a few pixels
 * on phones (UX-01). Every control is at least 44px high.
 */
export const DriverLayout: React.FC = () => {
  const { user, logout } = useAuth();
  const { pathname } = useLocation();
  const name = user?.fullName?.trim() || user?.email || '';

  const initials = (() => {
    const parts = name.split(/\s+/).filter(Boolean);
    if (parts.length >= 2) return (parts[0][0] + parts[parts.length - 1][0]).toUpperCase();
    return name.slice(0, 2).toUpperCase();
  })();

  return (
    <div className="min-h-screen bg-background text-foreground antialiased">
      <a
        href="#driver-main"
        className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-[60] focus:rounded-md focus:bg-primary focus:px-4 focus:py-2 focus:text-sm focus:font-medium focus:text-primary-foreground"
      >
        Bỏ qua tới nội dung chính
      </a>
      <DemoBanner />
      {/* On a phone held sideways the header scrolls away instead of taking a third of the screen. */}
      <header className="sticky top-0 z-30 bg-brand-navy text-white shadow-sm [@media(max-height:480px)]:static">
        <div className="mx-auto flex h-16 max-w-3xl items-center justify-between gap-3 px-4">
          <div className="flex min-w-0 items-center gap-3">
            <Link
              to="/driver/trips"
              aria-label="AI Smart Bus – về chuyến của tôi"
              className="flex h-11 w-11 shrink-0 items-center justify-center rounded-lg bg-white/10 transition-colors hover:bg-white/20 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-white"
            >
              <Bus className="h-5 w-5" aria-hidden="true" />
            </Link>
            <div className="min-w-0 leading-tight">
              <p className="truncate text-sm font-semibold" title={name}>{name}</p>
              <p className="truncate text-xs text-white/75">Tài xế · AI Smart Bus</p>
            </div>
          </div>
          <Suspense
            fallback={
              <button type="button" aria-label={`Tài khoản: ${name}`} className={driverTriggerClass}>
                <DriverTriggerFace initials={initials} />
              </button>
            }
          >
            <DriverAccountMenu displayName={name} email={user?.email} role="DRIVER" roleLabel="Tài xế" initials={initials} onLogout={logout} />
          </Suspense>
        </div>
        <nav aria-label="Điều hướng tài xế" className="border-t border-white/10">
          <ul className="mx-auto grid max-w-3xl grid-cols-4 px-2 sm:px-4">
            {NAV.map(({ label, short, to, icon: Icon, paths }) => {
              const active = paths.some((path) => pathname === path || pathname.startsWith(`${path}/`));
              return (
                <li key={to} className="min-w-0">
                  <Link
                    to={to}
                    aria-label={label}
                    aria-current={active ? 'page' : undefined}
                    className={cn(
                      'relative flex h-14 flex-col items-center justify-center gap-1 rounded-md px-1 text-xs font-medium transition-colors sm:h-12 sm:flex-row sm:gap-2 sm:text-sm',
                      'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-white',
                      active ? 'text-white' : 'text-white/75 hover:bg-white/10 hover:text-white'
                    )}
                  >
                    <Icon className="h-5 w-5 shrink-0" aria-hidden="true" />
                    <span className="whitespace-nowrap sm:hidden">{short}</span>
                    <span className="hidden truncate sm:inline">{label}</span>
                    <span
                      aria-hidden="true"
                      className={cn(
                        'absolute inset-x-3 bottom-0 h-[3px] rounded-t-full bg-brand-sky transition-[transform,opacity] duration-base',
                        active ? 'scale-x-100 opacity-100' : 'scale-x-50 opacity-0'
                      )}
                    />
                  </Link>
                </li>
              );
            })}
          </ul>
        </nav>
      </header>

      <main id="driver-main" tabIndex={-1} className="mx-auto w-full max-w-3xl p-4 pb-10 focus:outline-none">
        <Outlet />
      </main>
    </div>
  );
};
