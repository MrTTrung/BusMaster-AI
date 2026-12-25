import React, { lazy, Suspense, useEffect, useRef, useState } from 'react';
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
  Sparkles,
  KeyRound,
  BarChart3,
  IdCard, Activity, MessagesSquare, Building2, Waypoints, FileCheck2, BadgeCheck, Star, Newspaper, Fuel, Flag } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { SimpleTooltip } from '@/components/ui/tooltip';
import { AdminTriggerFace, adminTriggerClass } from './account-trigger';
import { cn } from '@/lib/utils';
import { useAuth } from '@/context/AuthContext';
import { DemoBanner } from '@/components/layout/DemoBanner';
import { ROLE_LABELS } from '@/services/users';

// Radix menu is only needed once the page is up: keep it out of the main bundle.
const AdminAccountMenu = lazy(() => import('./account-menus').then((m) => ({ default: m.AdminAccountMenu })));

const SIDEBAR_ID = 'admin-sidebar';
const MAIN_ID = 'main-content';
// A display preference only; nothing sensitive is stored.
const COLLAPSE_KEY = 'ai-smart-bus.ui.sidebar-collapsed';

interface NavItem {
  title: string;
  href: string;
  icon: React.ComponentType<{ className?: string }>;
}
interface NavGroup {
  label: string;
  items: NavItem[];
}

const readCollapsed = () => {
  try {
    return localStorage.getItem(COLLAPSE_KEY) === '1';
  } catch {
    return false;
  }
};

export const AdminLayout: React.FC = () => {
  const [collapsed, setCollapsed] = useState(readCollapsed);
  const [mobileOpen, setMobileOpen] = useState(false);
  // Height of the sticky top block (DEMO banner + header). The sidebar starts right
  // below it, so a demo organization's banner never pushes the sidebar off screen.
  const topRef = useRef<HTMLDivElement>(null);
  const [topHeight, setTopHeight] = useState(64);
  useEffect(() => {
    const el = topRef.current;
    if (!el) return;
    const measure = () => setTopHeight(Math.round(el.getBoundingClientRect().height) || 64);
    measure();
    if (typeof ResizeObserver === 'undefined') return;
    const observer = new ResizeObserver(measure);
    observer.observe(el);
    return () => observer.disconnect();
  }, []);
  const [isDarkMode, setIsDarkMode] = useState(() => document.documentElement.classList.contains('dark'));
  const location = useLocation();
  const { user, logout } = useAuth();
  const isAdmin = user?.role?.toUpperCase() === 'ADMIN';

  const toggleDarkMode = () => {
    const next = !isDarkMode;
    setIsDarkMode(next);
    document.documentElement.classList.toggle('dark', next);
  };

  const toggleCollapsed = () => {
    const next = !collapsed;
    setCollapsed(next);
    try {
      localStorage.setItem(COLLAPSE_KEY, next ? '1' : '0');
    } catch {
      /* storage unavailable: the preference is simply not remembered */
    }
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

  // Menu groups mirror the route guards; the backend still enforces every role.
  const groups: NavGroup[] = [
    {
      label: 'Tổng quan',
      items: [
        { title: 'Dashboard', href: '/admin/dashboard', icon: LayoutDashboard },
        { title: 'Phân tích đặt xe', href: '/admin/booking-analytics', icon: BarChart3 },
      ],
    },
    {
      label: 'Vận hành',
      items: [
        { title: 'Đơn thuê xe', href: '/admin/bookings', icon: Clock },
        { title: 'Trợ lý AI', href: '/admin/ai-assistant', icon: Sparkles },
        { title: 'Trợ lý đa năng', href: '/admin/copilot', icon: MessagesSquare },
        { title: 'Copilot vận hành', href: '/admin/ai-operations', icon: Activity },
        { title: 'Lịch điều hành', href: '/admin/schedule', icon: CalendarDays },
        { title: 'Chuyến đi', href: '/admin/trips', icon: Route },
        { title: 'Đi chung theo tuyến', href: '/admin/shared-ride', icon: Waypoints },
      ],
    },
    {
      label: 'Tài nguyên',
      items: [
        { title: 'Quản lý đội xe', href: '/admin/vehicles', icon: Bus },
        { title: 'Giấy tờ xe', href: '/admin/vehicle-documents', icon: FileCheck2 },
        { title: 'Chi phí xe', href: '/admin/vehicle-costs', icon: Fuel },
        { title: 'Hồ sơ công khai', href: '/admin/profiles', icon: BadgeCheck },
        { title: 'Đánh giá', href: '/admin/reviews', icon: Star },
        { title: 'BusMaster Journal', href: '/admin/blog', icon: Newspaper },
        { title: 'Kiểm duyệt bình luận', href: '/admin/social', icon: Flag },
        { title: 'Đội ngũ tài xế', href: '/admin/drivers', icon: UserCheck },
        { title: 'Khách hàng', href: '/admin/customers', icon: Users },
        { title: 'Công ty & chi nhánh', href: '/admin/organization', icon: Building2 },
      ],
    },
    {
      label: 'Tài chính & an toàn',
      items: [
        { title: 'Thanh toán & giá', href: '/admin/finance', icon: CircleDollarSign },
        { title: 'Sự cố & bảo dưỡng', href: '/admin/operations', icon: Shield },
      ],
    },
    ...(isAdmin
      ? [
          {
            label: 'Quản trị',
            items: [
              { title: 'Tài khoản & phân quyền', href: '/admin/users', icon: KeyRound },
              { title: 'Đơn đăng ký tài xế', href: '/admin/driver-applications', icon: IdCard },
            ],
          },
        ]
      : []),
  ];

  // Only real account data is shown; no placeholder name or role.
  const displayName = user?.fullName?.trim() || user?.email || '';
  const roleLabel = user?.role ? ROLE_LABELS[user.role.toUpperCase()] ?? user.role : '';
  const getInitials = () => {
    const parts = displayName.split(/[\s@.]+/).filter(Boolean);
    if (parts.length >= 2) return (parts[0][0] + parts[parts.length - 1][0]).toUpperCase();
    return displayName.slice(0, 2).toUpperCase();
  };
  const iconOnly = collapsed && !mobileOpen;

  return (
    <div className="min-h-screen bg-slate-50 dark:bg-background flex flex-col antialiased">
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
          className="fixed inset-0 z-40 bg-slate-900/50 lg:hidden"
          onClick={() => setMobileOpen(false)}
        />
      )}

      <div ref={topRef} className="sticky top-0 z-30">
      <DemoBanner />
      {/* Top Header */}
      <header className="h-16 border-b bg-background/95 backdrop-blur-md px-4 lg:px-6 flex items-center justify-between">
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
            className="flex items-center gap-2.5 rounded-md focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2"
            aria-label="AI Smart Bus – về Dashboard"
          >
            <div className="h-9 w-9 rounded-lg bg-brand-navy flex items-center justify-center text-white shadow-sm">
              <Bus className="h-5 w-5" aria-hidden="true" />
            </div>
            <div className="hidden sm:block leading-tight" aria-hidden="true">
              <span className="block font-semibold text-[15px] tracking-tight text-foreground">AI Smart Bus</span>
              <span className="block text-xs text-muted-foreground">Điều hành vận tải</span>
            </div>
          </Link>
        </div>

        {/* Global search and notifications are intentionally absent until their APIs exist. */}
        <div className="flex items-center gap-1.5 sm:gap-2">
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

          <Suspense
            fallback={
              <button type="button" aria-label={`Tài khoản: ${displayName}${roleLabel ? ` (${roleLabel})` : ''}`} className={adminTriggerClass}>
                <AdminTriggerFace displayName={displayName} roleLabel={roleLabel} initials={getInitials()} />
              </button>
            }
          >
            <AdminAccountMenu displayName={displayName} email={user?.email} role={user?.role?.toUpperCase() ?? ''} roleLabel={roleLabel} initials={getInitials()} onLogout={logout} />
          </Suspense>
        </div>
      </header>
      </div>

      <div className="flex flex-1">
        {/* Sidebar */}
        <aside
          id={SIDEBAR_ID}
          aria-label="Điều hướng quản trị"
          style={{ top: topHeight, height: `calc(100vh - ${topHeight}px)` }}
          className={cn(
            'fixed lg:sticky z-40 border-r bg-background flex flex-col',
            'transition-[width,transform] duration-200 ease-out motion-reduce:transition-none',
            collapsed ? 'lg:w-[72px] w-64' : 'w-64',
            // Off-canvas on mobile: hidden from the tab order when closed.
            mobileOpen ? 'translate-x-0 shadow-xl' : '-translate-x-full lg:translate-x-0 max-lg:invisible'
          )}
        >
          <nav className="flex-1 overflow-y-auto py-4 px-3">
            {groups.map((group, gi) => (
              <div key={group.label} className={cn(gi > 0 && 'mt-5')}>
                {iconOnly ? (
                  gi > 0 && <div className="mx-2 mb-3 h-px bg-border" aria-hidden="true" />
                ) : (
                  <p className="px-3 pb-1.5 text-[11px] font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
                    {group.label}
                  </p>
                )}
                <ul className="space-y-0.5" aria-label={group.label}>
                  {group.items.map((item) => {
                    const Icon = item.icon;
                    const isActive = location.pathname.startsWith(item.href);
                    return (
                      <li key={item.href}>
                        <SimpleTooltip label={item.title} side="right" disabled={!iconOnly}>
                          <NavLink
                            to={item.href}
                            onClick={() => setMobileOpen(false)}
                            aria-label={iconOnly ? item.title : undefined}
                            className={cn(
                              'group relative flex items-center gap-3 rounded-md px-3 py-2 text-sm font-medium transition-colors',
                              'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring',
                              iconOnly && 'justify-center px-0',
                              isActive
                                ? 'bg-primary/10 text-primary'
                                : 'text-slate-600 dark:text-slate-300 hover:bg-muted hover:text-foreground'
                            )}
                          >
                            {isActive && !iconOnly && (
                              <span className="absolute left-0 top-1.5 bottom-1.5 w-0.5 rounded-full bg-primary" aria-hidden="true" />
                            )}
                            <Icon
                              className={cn('h-4 w-4 shrink-0', isActive ? 'text-primary' : 'text-muted-foreground group-hover:text-foreground')}
                              aria-hidden="true"
                            />
                            {!iconOnly && <span className="truncate">{item.title}</span>}
                          </NavLink>
                        </SimpleTooltip>
                      </li>
                    );
                  })}
                </ul>
              </div>
            ))}
          </nav>

          {/* Collapse toggle (desktop only) */}
          <div className={cn('hidden lg:flex items-center border-t p-3', iconOnly ? 'justify-center' : 'justify-end')}>
            <SimpleTooltip label={collapsed ? 'Mở rộng thanh bên' : 'Thu gọn thanh bên'} side="right">
              <Button
                variant="ghost"
                size="icon"
                className="h-8 w-8 text-muted-foreground"
                aria-label="Thu gọn thanh bên"
                aria-expanded={!collapsed}
                aria-controls={SIDEBAR_ID}
                onClick={toggleCollapsed}
              >
                {collapsed ? <ChevronRight className="h-4 w-4" aria-hidden="true" /> : <ChevronLeft className="h-4 w-4" aria-hidden="true" />}
              </Button>
            </SimpleTooltip>
          </div>
        </aside>

        {/* Main Viewport */}
        <main id={MAIN_ID} tabIndex={-1} className="flex-1 min-w-0 overflow-x-hidden p-4 sm:p-6 lg:p-8 focus:outline-none">
          <div className="mx-auto w-full max-w-[1600px] space-y-6">
            <Outlet />
          </div>
        </main>
      </div>
    </div>
  );
};
