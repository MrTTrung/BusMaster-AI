import React from 'react';
import { Link, Outlet } from 'react-router-dom';
import { Bus, ClipboardList, LogOut, MessagesSquare, UserRound, Waypoints, BadgeCheck } from 'lucide-react';
import { useAuth } from '@/context/AuthContext';
import { DemoBanner } from '@/components/layout/DemoBanner';

/**
 * Driver shell: full width on phones, a centred readable column on larger
 * screens (no phone mock-up frame). There is one destination today (assigned
 * trips), so no bottom navigation is rendered; profile and sign-out sit in the
 * header with 44px touch targets.
 */
export const DriverLayout: React.FC = () => {
  const { user, logout } = useAuth();
  const name = user?.fullName?.trim() || user?.email || '';

  const initials = (() => {
    const parts = name.split(/\s+/).filter(Boolean);
    if (parts.length >= 2) return (parts[0][0] + parts[parts.length - 1][0]).toUpperCase();
    return name.slice(0, 2).toUpperCase();
  })();

  return (
    <div className="min-h-screen bg-slate-50 dark:bg-background text-foreground antialiased">
      <a
        href="#driver-main"
        className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-[60] focus:rounded-md focus:bg-primary focus:px-4 focus:py-2 focus:text-sm focus:font-medium focus:text-primary-foreground"
      >
        Bỏ qua tới nội dung chính
      </a>
      <DemoBanner />
      <header className="sticky top-0 z-30 bg-brand-navy text-white shadow-sm">
        <div className="mx-auto flex h-16 max-w-3xl items-center justify-between gap-3 px-4">
          <div className="flex min-w-0 items-center gap-3">
            <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-white/10 text-sm font-semibold" aria-hidden="true">
              {initials || <Bus className="h-5 w-5" />}
            </div>
            <div className="min-w-0 leading-tight">
              <p className="truncate text-sm font-semibold">{name}</p>
              <p className="text-xs text-slate-300">Tài xế · AI Smart Bus</p>
            </div>
          </div>
          <div className="flex items-center gap-1">
            <Link to="/driver/trips" aria-label="Chuyến của tôi" title="Chuyến của tôi" className="flex h-11 w-11 items-center justify-center rounded-lg text-slate-200 hover:bg-white/10 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-white">
              <ClipboardList className="h-5 w-5" aria-hidden="true" />
            </Link>
            <Link to="/driver/rides" aria-label="Chuyến đi chung" title="Chuyến đi chung" className="flex h-11 w-11 items-center justify-center rounded-lg text-slate-200 hover:bg-white/10 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-white">
              <Waypoints className="h-5 w-5" aria-hidden="true" />
            </Link>
            <Link to="/driver/my-profile" aria-label="Hồ sơ công khai" title="Hồ sơ công khai" className="flex h-11 w-11 items-center justify-center rounded-lg text-slate-200 hover:bg-white/10 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-white">
              <BadgeCheck className="h-5 w-5" aria-hidden="true" />
            </Link>
            <Link to="/driver/copilot" aria-label="Trợ lý AI" title="Trợ lý AI" className="flex h-11 w-11 items-center justify-center rounded-lg text-slate-200 hover:bg-white/10 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-white">
              <MessagesSquare className="h-5 w-5" aria-hidden="true" />
            </Link>
            <Link
              to="/profile"
              aria-label="Hồ sơ của tôi"
              title="Hồ sơ của tôi"
              className="flex h-11 w-11 items-center justify-center rounded-lg text-slate-200 hover:bg-white/10 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-white"
            >
              <UserRound className="h-5 w-5" aria-hidden="true" />
            </Link>
            <button
              type="button"
              onClick={logout}
              aria-label="Đăng xuất"
              title="Đăng xuất"
              className="flex h-11 w-11 items-center justify-center rounded-lg text-slate-200 hover:bg-white/10 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-white"
            >
              <LogOut className="h-5 w-5" aria-hidden="true" />
            </button>
          </div>
        </div>
      </header>

      <main id="driver-main" tabIndex={-1} className="mx-auto w-full max-w-3xl p-4 pb-10 focus:outline-none">
        <Outlet />
      </main>
    </div>
  );
};
