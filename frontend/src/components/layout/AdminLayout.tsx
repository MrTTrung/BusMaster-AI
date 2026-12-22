import React, { useEffect, useState } from 'react';
import { Link, Outlet, NavLink, useLocation } from 'react-router-dom';
import {
  LayoutDashboard,
  CalendarDays,
  Bus,
  Users,
  Route,
  Clock,
  CircleDollarSign,
  UserCheck,
  Shield,
  ChevronLeft,
  ChevronRight,
  Sun,
  Moon,
  Menu,
  LogOut,
  Sparkles,
  KeyRound,
  BarChart3,
  IdCard,
} from 'lucide-react';
import { Button } from '@/components/ui/button';
import { SimpleTooltip } from '@/components/ui/tooltip';
import { cn } from '@/lib/utils';
import { useAuth } from '@/context/AuthContext';

const SIDEBAR_ID = 'admin-sidebar';
const MAIN_ID = 'main-content';

export const AdminLayout: React.FC = () => {
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [isDarkMode, setIsDarkMode] = useState(() => document.documentElement.classList.contains('dark'));
  const location = useLocation();
  const { user, logout } = useAuth();

  const toggleDarkMode = () => {
    const next = !isDarkMode;
    setIsDarkMode(next);
    document.documentElement.classList.toggle('dark', next);
  };

  // Close the mobile drawer with Escape, as expected of a modal-like panel.
  useEffect(() => {
    if (!mobileOpen) return;
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') setMobileOpen(false);
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [mobileOpen]);

  const navItems = [
    { title: 'Dashboard', href: '/admin/dashboard', icon: LayoutDashboard },
    { title: 'Đơn đặt xe', href: '/admin/bookings', icon: Clock },
    { title: 'Phân tích đặt xe', href: '/admin/booking-analytics', icon: BarChart3 },
    { title: 'Trợ lý AI', href: '/admin/ai-assistant', icon: Sparkles },
    { title: 'Lịch điều hành', href: '/admin/schedule', icon: CalendarDays },
    { title: 'Chuyến đi', href: '/admin/trips', icon: Route },
    { title: 'Quản lý đội xe', href: '/admin/vehicles', icon: Bus },
    { title: 'Đội ngũ tài xế', href: '/admin/drivers', icon: UserCheck },
    { title: 'Khách hàng', href: '/admin/customers', icon: Users },
    { title: 'Thanh toán & giá', href: '/admin/finance', icon: CircleDollarSign },
    { title: 'Sự cố & bảo dưỡng', href: '/admin/operations', icon: Shield },
    // ADMIN only (the backend refuses other roles; this only hides the link).
    ...(user?.role?.toUpperCase() === 'ADMIN'
      ? [
          { title: 'Tài khoản & phân quyền', href: '/admin/users', icon: KeyRound },
          { title: 'Đơn đăng ký tài xế', href: '/admin/driver-applications', icon: IdCard },
        ]
      : []),
  ];

  // Only real account data is shown; no placeholder name or role.
  const displayName = user?.fullName?.trim() || user?.email || '';
  const getInitials = () => {
    const parts = displayName.split(/[\s@.]+/).filter(Boolean);
    if (parts.length >= 2) return (parts[0][0] + parts[parts.length - 1][0]).toUpperCase();
    return displayName.slice(0, 2).toUpperCase();
  };

  return (
    <div className="min-h-screen bg-muted/20 flex flex-col antialiased">
      <a
        href={`#${MAIN_ID}`}
        className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-[60] focus:rounded-md focus:bg-primary focus:px-4 focus:py-2 focus:text-sm focus:font-medium focus:text-primary-foreground"
      >
        Bỏ qua tới nội dung chính
      </a>

      {/* Mobile backdrop: pointer affordance only; Escape and the menu button also close it. */}
      {mobileOpen && (
        <div
          aria-hidden="true"
          className="fixed inset-0 z-40 bg-black/50 lg:hidden"
          onClick={() => setMobileOpen(false)}
        />
      )}

      {/* Top Header */}
      <header className="sticky top-0 z-30 h-16 border-b bg-background/95 backdrop-blur-md px-4 lg:px-6 flex items-center justify-between">
        <div className="flex items-center gap-3">
          <Button
            variant="ghost"
            size="icon"
            className="lg:hidden"
            aria-label={mobileOpen ? 'Đóng menu điều hướng' : 'Mở menu điều hướng'}
            aria-expanded={mobileOpen}
            aria-controls={SIDEBAR_ID}
            onClick={() => setMobileOpen(!mobileOpen)}
          >
            <Menu className="h-5 w-5" aria-hidden="true" />
          </Button>

          <Link
            to="/admin/dashboard"
            className="flex items-center gap-2 rounded-md focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2"
            aria-label="AI Smart Bus – về Dashboard"
          >
            <div className="h-9 w-9 rounded-lg bg-primary flex items-center justify-center text-primary-foreground shadow-xs">
              <Bus className="h-5 w-5" aria-hidden="true" />
            </div>
            <div className="hidden sm:block" aria-hidden="true">
              <span className="font-bold text-base tracking-tight text-foreground">AI SMART BUS</span>
              <span className="block text-xs text-muted-foreground font-medium">Hệ điều hành vận tải</span>
            </div>
          </Link>
        </div>

        {/* Header actions. Global search and notifications are intentionally absent
            until their APIs exist (no decorative controls). */}
        <div className="flex items-center gap-2 sm:gap-3">
          <SimpleTooltip label={isDarkMode ? 'Chế độ sáng' : 'Chế độ tối'}>
            <Button
              variant="ghost"
              size="icon"
              onClick={toggleDarkMode}
              aria-label="Chế độ tối"
              aria-pressed={isDarkMode}
              className="h-9 w-9 text-muted-foreground"
            >
              {isDarkMode ? <Sun className="h-4 w-4" aria-hidden="true" /> : <Moon className="h-4 w-4" aria-hidden="true" />}
            </Button>
          </SimpleTooltip>

          {/* Account */}
          <div className="flex items-center gap-2 pl-2 border-l">
            <div
              aria-hidden="true"
              className="h-8 w-8 shrink-0 rounded-full bg-primary/10 border border-primary/20 text-primary flex items-center justify-center font-bold text-xs uppercase"
            >
              {getInitials()}
            </div>
            <div className="hidden xl:block text-left text-xs">
              <p className="font-semibold leading-tight">{displayName}</p>
              {user?.role && <p className="text-xs text-muted-foreground font-mono">{user.role}</p>}
            </div>
            <span className="sr-only xl:hidden">
              Đang đăng nhập: {displayName}
              {user?.role ? ` (${user.role})` : ''}
            </span>
            <SimpleTooltip label="Đăng xuất">
              <Button
                variant="ghost"
                size="icon"
                className="h-8 w-8 text-muted-foreground hover:text-destructive hover:bg-destructive/10 ml-1"
                aria-label="Đăng xuất"
                onClick={logout}
              >
                <LogOut className="h-4 w-4" aria-hidden="true" />
              </Button>
            </SimpleTooltip>
          </div>
        </div>
      </header>

      <div className="flex flex-1">
        {/* Sidebar */}
        <aside
          id={SIDEBAR_ID}
          aria-label="Điều hướng quản trị"
          className={cn(
            'fixed lg:sticky top-16 z-40 h-[calc(100vh-4rem)] border-r bg-background flex flex-col',
            'transition-[width,transform] duration-200 ease-out motion-reduce:transition-none',
            collapsed ? 'lg:w-[72px] w-64' : 'w-64',
            // Off-canvas on mobile: hidden from the tab order when closed.
            mobileOpen ? 'translate-x-0' : '-translate-x-full lg:translate-x-0 max-lg:invisible'
          )}
        >
          <nav className="flex-1 overflow-y-auto py-4 px-3 space-y-1">
            {navItems.map((item) => {
              const Icon = item.icon;
              const isActive = location.pathname.startsWith(item.href);
              const iconOnly = collapsed && !mobileOpen;

              return (
                <SimpleTooltip key={item.href} label={item.title} side="right" disabled={!iconOnly}>
                  <NavLink
                    to={item.href}
                    onClick={() => setMobileOpen(false)}
                    aria-label={iconOnly ? item.title : undefined}
                    className={cn(
                      'flex items-center gap-3 px-3 py-2.5 rounded-md text-sm font-medium transition-colors relative',
                      'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring',
                      isActive
                        ? 'bg-primary/10 text-primary font-semibold'
                        : 'text-muted-foreground hover:bg-muted hover:text-foreground'
                    )}
                  >
                    <Icon className={cn('h-4 w-4 shrink-0', isActive && 'text-primary')} aria-hidden="true" />
                    {!iconOnly && <span className="truncate">{item.title}</span>}
                  </NavLink>
                </SimpleTooltip>
              );
            })}
          </nav>

          {/* Quick links & Sidebar footer */}
          <div className="p-3 border-t space-y-2">
            <SimpleTooltip label="Xem Web khách hàng (tab mới)" side="right" disabled={!collapsed || mobileOpen}>
              <a
                href="/"
                target="_blank"
                rel="noopener noreferrer"
                className={cn(
                  'flex items-center gap-3 px-3 py-2 rounded-md text-xs text-muted-foreground hover:bg-muted transition-colors',
                  'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring',
                  collapsed && !mobileOpen && 'justify-center'
                )}
              >
                <Bus className="h-4 w-4" aria-hidden="true" />
                {collapsed && !mobileOpen ? (
                  <span className="sr-only">Xem Web khách hàng (mở trong tab mới)</span>
                ) : (
                  <span>
                    Xem Web khách hàng<span className="sr-only"> (mở trong tab mới)</span>
                  </span>
                )}
              </a>
            </SimpleTooltip>

            {/* Collapse toggle (desktop only) */}
            <div className="hidden lg:flex items-center justify-end pt-2">
              <SimpleTooltip label={collapsed ? 'Mở rộng thanh bên' : 'Thu gọn thanh bên'} side="right">
                <Button
                  variant="ghost"
                  size="icon"
                  className="h-7 w-7 text-muted-foreground"
                  aria-label="Thu gọn thanh bên"
                  aria-expanded={!collapsed}
                  aria-controls={SIDEBAR_ID}
                  onClick={() => setCollapsed(!collapsed)}
                >
                  {collapsed ? <ChevronRight className="h-4 w-4" aria-hidden="true" /> : <ChevronLeft className="h-4 w-4" aria-hidden="true" />}
                </Button>
              </SimpleTooltip>
            </div>
          </div>
        </aside>

        {/* Main Viewport */}
        <main id={MAIN_ID} tabIndex={-1} className="flex-1 overflow-x-hidden p-4 lg:p-6 space-y-6 focus:outline-none">
          <Outlet />
        </main>
      </div>
    </div>
  );
};
