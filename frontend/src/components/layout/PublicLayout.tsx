import React, { lazy, Suspense } from 'react';
import { Link, Outlet, NavLink, useLocation, useNavigate } from 'react-router-dom';
import { Bus, PhoneCall, MessageCircle } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { PublicTriggerFace, publicTriggerClass } from './account-trigger';
import { useAuth } from '@/context/AuthContext';
import { NotificationBell } from '@/components/social/notification-bell';
import { ThemeSwitch } from '@/components/layout/theme-switch';
import { DemoBanner } from '@/components/layout/DemoBanner';
import { SessionNotice } from '@/components/auth/session-unavailable';
import { supportContact, hasSupportContact } from '@/lib/support-contact';
import { ROLE_LABELS } from '@/services/users';
import { cn } from '@/lib/utils';

// Radix menu is only needed once the page is up: keep it out of the main bundle.
const PublicAccountMenu = lazy(() => import('./account-menus').then((m) => ({ default: m.PublicAccountMenu })));

const navClass = ({ isActive }: { isActive: boolean }) =>
  cn(
    'rounded-md px-1 py-1 transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring',
    isActive ? 'text-primary font-semibold' : 'text-muted-foreground hover:text-foreground'
  );

export const PublicLayout: React.FC = () => {
  const navigate = useNavigate();
  const { pathname } = useLocation();
  const { user, isAuthenticated, logout } = useAuth();
  const role = user?.role?.toUpperCase() ?? '';
  const isCustomer = isAuthenticated && role === 'CUSTOMER';
  const displayName = user?.fullName?.trim() || user?.email || '';
  // Floating contact buttons covered form controls on phones (TASK 21 BUG-03,
  // TASK 22); on those pages they only show from the sm breakpoint.
  const hideFloatingOnMobile = ['/book', '/profile', '/driver-application', '/my-driver-application'].includes(pathname);

  return (
    <div className="min-h-screen flex flex-col bg-background text-foreground antialiased">
      <a
        href="#public-main"
        className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-[60] focus:rounded-md focus:bg-primary focus:px-4 focus:py-2 focus:text-sm focus:font-medium focus:text-primary-foreground"
      >
        Bỏ qua tới nội dung chính
      </a>
      <DemoBanner checkPublicSite />
      <SessionNotice />

      <header className="sticky top-0 z-30 border-b bg-card/95 backdrop-blur-md">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between gap-3">
          <Link
            to="/"
            aria-label="AI Smart Bus – Trang chủ"
            className="flex items-center gap-2.5 rounded-md focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2"
          >
            <div className="h-9 w-9 rounded-lg bg-brand-navy flex items-center justify-center text-white shadow-sm">
              <Bus className="h-5 w-5" aria-hidden="true" />
            </div>
            <span className="hidden sm:block whitespace-nowrap font-semibold text-[15px] tracking-tight text-foreground">AI Smart Bus</span>
          </Link>

          <nav aria-label="Điều hướng chính" className="hidden lg:flex items-center gap-5 text-sm font-medium whitespace-nowrap">
            <NavLink to="/" end className={navClass}>Trang chủ</NavLink>
            <NavLink to="/book" className={navClass}>Đặt xe</NavLink>
            <NavLink to="/rides" className={navClass}>Đi chung</NavLink>
            <NavLink to="/fleet" className={navClass}>Đội xe</NavLink>
            <NavLink to="/blog" className={navClass}>Journal</NavLink>
            <NavLink to="/lookup" className={navClass}>Tra cứu đơn</NavLink>
          </nav>

          <div className="flex items-center gap-2">
            {/* A signed-in user on a phone gets the account menu instead of the booking button. */}
            <Button size="sm" onClick={() => navigate('/book')} className={cn('font-semibold', isAuthenticated && 'hidden sm:inline-flex')}>
              Đặt xe
            </Button>

            {isAuthenticated && <NotificationBell />}
            {isAuthenticated ? (
              <Suspense
                fallback={
                  <button type="button" aria-label="Tài khoản của tôi" className={publicTriggerClass}>
                    <PublicTriggerFace displayName={displayName} />
                  </button>
                }
              >
                <PublicAccountMenu displayName={displayName} email={user?.email} role={role} roleLabel={ROLE_LABELS[role] ?? role} initials="" onLogout={logout} />
              </Suspense>
            ) : (
              <>
                <Button variant="ghost" size="sm" onClick={() => navigate('/login')} className="text-muted-foreground">
                  Đăng nhập
                </Button>
                <Button variant="outline" size="sm" onClick={() => navigate('/register')} className="hidden sm:inline-flex">
                  Đăng ký
                </Button>
              </>
            )}
          </div>
        </div>

        {/* Secondary navigation: every link below lg (the main nav is hidden there); from lg on only a
            customer's own links, because all ten links plus the bell do not fit on one row. */}
        <nav aria-label="Điều hướng nhanh" className={cn('border-t', !isCustomer && 'lg:hidden')}>
          <div className="max-w-7xl mx-auto flex gap-5 overflow-x-auto px-4 sm:px-6 py-2 text-sm font-medium whitespace-nowrap">
            <div className="contents lg:hidden">
              <NavLink to="/" end className={navClass}>Trang chủ</NavLink>
              <NavLink to="/book" className={navClass}>Đặt xe</NavLink>
              <NavLink to="/rides" className={navClass}>Đi chung</NavLink>
              <NavLink to="/fleet" className={navClass}>Đội xe</NavLink>
              <NavLink to="/blog" className={navClass}>Journal</NavLink>
              <NavLink to="/lookup" className={navClass}>Tra cứu</NavLink>
            </div>
            {isCustomer && <NavLink to="/my-bookings" className={navClass}>Đơn thuê xe</NavLink>}
            {isCustomer && <NavLink to="/my-rides" className={navClass}>Vé đi chung</NavLink>}
            {isCustomer && <NavLink to="/my-reviews" className={navClass}>Đánh giá</NavLink>}
            {isCustomer && <NavLink to="/copilot" className={navClass}>Trợ lý AI</NavLink>}
          </div>
        </nav>
      </header>

      <main id="public-main" tabIndex={-1} className="flex-1 focus:outline-none">
        <Outlet />
      </main>

      {/* Contact shortcuts appear only when real contact details are configured. */}
      {hasSupportContact && (
        <div className={cn('fixed bottom-5 right-5 z-40 flex-col gap-2', hideFloatingOnMobile ? 'hidden sm:flex' : 'flex')}>
          {supportContact.zaloUrl && (
            <a
              href={supportContact.zaloUrl}
              target="_blank"
              rel="noopener noreferrer"
              className="flex items-center gap-2 rounded-full bg-primary px-4 py-2.5 text-sm font-semibold text-primary-foreground shadow-lg hover:bg-primary/90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2"
            >
              <MessageCircle className="h-4 w-4" aria-hidden="true" />
              Chat Zalo<span className="sr-only"> (mở trong tab mới)</span>
            </a>
          )}
          {supportContact.phoneHref && (
            <a
              href={supportContact.phoneHref}
              className="flex items-center gap-2 rounded-full bg-success px-4 py-2.5 text-sm font-semibold text-success-foreground shadow-lg hover:bg-success/90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2"
            >
              <PhoneCall className="h-4 w-4" aria-hidden="true" />
              Gọi {supportContact.phone}
            </a>
          )}
        </div>
      )}

      <footer className="border-t bg-muted/50 text-sm text-muted-foreground">
        <div className="max-w-7xl mx-auto grid gap-8 px-4 sm:px-6 lg:px-8 py-10 md:grid-cols-3">
          <div className="space-y-2">
            <div className="flex items-center gap-2 font-semibold text-foreground">
              <Bus className="h-4 w-4 text-primary" aria-hidden="true" />
              AI Smart Bus
            </div>
            <p className="leading-relaxed">Nền tảng đặt xe khách và điều hành đội xe. Cho thuê xe 29, 35 và 45 chỗ.</p>
          </div>
          <div className="space-y-2">
            <h2 className="font-semibold text-foreground">Cách đặt xe</h2>
            <p className="leading-relaxed">
              Yêu cầu đặt xe được gửi tới nhà xe để kiểm tra lịch và xác nhận. Đơn chỉ được chốt khi nhà xe xác nhận.
            </p>
          </div>
          <div className="space-y-2">
            <h2 className="font-semibold text-foreground">Tài khoản</h2>
            <ul className="space-y-1">
              {!isAuthenticated && <li><Link to="/register" className="hover:text-foreground hover:underline">Đăng ký tài khoản khách hàng</Link></li>}
              {isCustomer && <li><Link to="/my-bookings" className="hover:text-foreground hover:underline">Theo dõi đơn của tôi</Link></li>}
              {(!isAuthenticated || role === 'CUSTOMER') && (
                <li><Link to={isAuthenticated ? '/driver-application' : '/login'} className="hover:text-foreground hover:underline">Đăng ký làm tài xế</Link></li>
              )}
              {supportContact.phoneHref && (
                <li><a href={supportContact.phoneHref} className="hover:text-foreground hover:underline">Hỗ trợ: {supportContact.phone}</a></li>
              )}
            </ul>
          </div>
        </div>
        <div className="border-t">
          <div className="max-w-7xl mx-auto flex flex-wrap items-center justify-between gap-3 px-4 sm:px-6 lg:px-8 py-4">
            <p className="text-xs">© {new Date().getFullYear()} AI Smart Bus</p>
            <ThemeSwitch />
          </div>
        </div>
      </footer>
    </div>
  );
};
