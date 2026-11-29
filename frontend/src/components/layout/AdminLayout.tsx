import React, { useState } from 'react';
import { Outlet, NavLink, useLocation, useNavigate } from 'react-router-dom';
import {
  LayoutDashboard,
  CalendarDays,
  Bus,
  Users,
  Route,
  Clock,
  Sparkles,
  CircleDollarSign,
  UserCheck,
  BarChart3,
  Shield,
  ChevronLeft,
  ChevronRight,
  Search,
  Bell,
  Sun,
  Moon,
  Menu,
} from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { cn } from '@/lib/utils';

export const AdminLayout: React.FC = () => {
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [isDarkMode, setIsDarkMode] = useState(false);
  const location = useLocation();
  const navigate = useNavigate();

  const toggleDarkMode = () => {
    setIsDarkMode(!isDarkMode);
    document.documentElement.classList.toggle('dark');
  };

  const navItems = [
    { title: 'Dashboard', href: '/admin/dashboard', icon: LayoutDashboard },
    { title: 'Đơn đặt xe', href: '/admin/bookings', icon: Clock, badge: 3 },
    { title: 'Lịch điều hành', href: '/admin/schedule', icon: CalendarDays },
    { title: 'Chuyến đang chạy', href: '/admin/trips', icon: Route },
    { title: 'Quản lý đội xe', href: '/admin/vehicles', icon: Bus },
    { title: 'Đội ngũ tài xế', href: '/admin/drivers', icon: UserCheck },
    { title: 'Khách hàng CRM', href: '/admin/customers', icon: Users },
    { title: 'Tài chính & Giá', href: '/admin/finance', icon: CircleDollarSign },
    { title: 'Trợ lý AI', href: '/admin/ai-assistant', icon: Sparkles, isAi: true },
    { title: 'Báo cáo & Thống kê', href: '/admin/reports', icon: BarChart3 },
    { title: 'Tài khoản & Phân quyền', href: '/admin/users', icon: Shield },
  ];

  return (
    <div className="min-h-screen bg-muted/20 flex flex-col antialiased">
      {/* Mobile Backdrop */}
      {mobileOpen && (
        <div
          className="fixed inset-0 z-40 bg-black/50 lg:hidden backdrop-blur-xs"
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
            onClick={() => setMobileOpen(!mobileOpen)}
          >
            <Menu className="h-5 w-5" />
          </Button>

          <div className="flex items-center gap-2 cursor-pointer" onClick={() => navigate('/admin/dashboard')}>
            <div className="h-9 w-9 rounded-lg bg-primary flex items-center justify-center text-primary-foreground shadow-xs">
              <Bus className="h-5 w-5" />
            </div>
            <div className="hidden sm:block">
              <span className="font-bold text-base tracking-tight text-foreground">AI SMART BUS</span>
              <span className="block text-[10px] text-muted-foreground font-medium uppercase tracking-wider">
                Hệ điều hành vận tải
              </span>
            </div>
          </div>
        </div>

        {/* Global Search & Action Ribbon */}
        <div className="flex items-center gap-2 sm:gap-3">
          {/* Quick Search trigger */}
          <div className="hidden md:flex items-center gap-2 px-3 py-1.5 rounded-md border bg-muted/40 text-muted-foreground text-xs hover:bg-muted/70 cursor-pointer w-64">
            <Search className="h-3.5 w-3.5" />
            <span>Tìm xe, tài xế, mã đơn...</span>
            <kbd className="ml-auto pointer-events-none inline-flex h-4 select-none items-center gap-1 rounded border bg-muted px-1.5 font-mono text-[10px] font-medium text-muted-foreground">
              ⌘K
            </kbd>
          </div>

          {/* Quick Conflict status indicator */}
          <div className="hidden lg:flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-emerald-50 dark:bg-emerald-950/40 border border-emerald-200 dark:border-emerald-800 text-emerald-700 dark:text-emerald-300 text-xs font-medium">
            <span className="h-2 w-2 rounded-full bg-emerald-500 animate-pulse" />
            <span>Lịch an toàn (Không xung đột)</span>
          </div>

          {/* Fast AI Intake Button */}
          <Button
            size="sm"
            variant="ai"
            className="text-xs h-8 gap-1.5 hidden sm:inline-flex"
            onClick={() => navigate('/admin/ai-assistant')}
          >
            <Sparkles className="h-3.5 w-3.5" />
            <span>Nhập đơn bằng AI</span>
          </Button>

          {/* Dark Mode toggle */}
          <Button variant="ghost" size="icon" onClick={toggleDarkMode} className="h-9 w-9 text-muted-foreground">
            {isDarkMode ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
          </Button>

          {/* Notifications */}
          <Button variant="ghost" size="icon" className="h-9 w-9 text-muted-foreground relative">
            <Bell className="h-4 w-4" />
            <span className="absolute top-1.5 right-1.5 h-2 w-2 rounded-full bg-rose-500" />
          </Button>

          {/* Profile / Role badge */}
          <div className="flex items-center gap-2 pl-2 border-l">
            <div className="h-8 w-8 rounded-full bg-primary/10 border border-primary/20 text-primary flex items-center justify-center font-bold text-xs">
              AD
            </div>
            <div className="hidden xl:block text-left text-xs">
              <p className="font-semibold leading-tight">Admin Quản Trị</p>
              <p className="text-[10px] text-muted-foreground">Chủ xe điều hành</p>
            </div>
          </div>
        </div>
      </header>

      <div className="flex flex-1">
        {/* Sidebar */}
        <aside
          className={cn(
            'fixed lg:sticky top-16 z-40 h-[calc(100vh-4rem)] border-r bg-background transition-all duration-300 flex flex-col',
            collapsed ? 'w-[72px]' : 'w-64',
            mobileOpen ? 'translate-x-0' : '-translate-x-full lg:translate-x-0'
          )}
        >
          {/* Navigation Items */}
          <div className="flex-1 overflow-y-auto py-4 px-3 space-y-1">
            {navItems.map((item) => {
              const Icon = item.icon;
              const isActive = location.pathname.startsWith(item.href);

              return (
                <NavLink
                  key={item.href}
                  to={item.href}
                  onClick={() => setMobileOpen(false)}
                  className={cn(
                    'flex items-center gap-3 px-3 py-2.5 rounded-md text-sm font-medium transition-colors relative group',
                    isActive
                      ? 'bg-primary/10 text-primary font-semibold'
                      : 'text-muted-foreground hover:bg-muted hover:text-foreground',
                    item.isAi && !isActive && 'text-violet-600 dark:text-violet-400 hover:bg-violet-50 dark:hover:bg-violet-950/30'
                  )}
                  title={collapsed ? item.title : undefined}
                >
                  <Icon className={cn('h-4 w-4 shrink-0', isActive && 'text-primary', item.isAi && 'text-violet-600')} />
                  {!collapsed && <span className="truncate">{item.title}</span>}

                  {!collapsed && item.badge && (
                    <Badge variant="warning" className="ml-auto h-5 px-1.5 text-[10px]">
                      {item.badge}
                    </Badge>
                  )}
                  {collapsed && item.badge && (
                    <span className="absolute top-1 right-1 h-2 w-2 rounded-full bg-amber-500" />
                  )}
                </NavLink>
              );
            })}
          </div>

          {/* Quick links & Sidebar footer */}
          <div className="p-3 border-t space-y-2">
            <NavLink
              to="/"
              target="_blank"
              className={cn(
                'flex items-center gap-3 px-3 py-2 rounded-md text-xs text-muted-foreground hover:bg-muted transition-colors',
                collapsed && 'justify-center'
              )}
              title="Mở Cổng đặt xe cho khách"
            >
              <Bus className="h-4 w-4" />
              {!collapsed && <span>Xem Web khách hàng</span>}
            </NavLink>

            <NavLink
              to="/driver"
              className={cn(
                'flex items-center gap-3 px-3 py-2 rounded-md text-xs text-muted-foreground hover:bg-muted transition-colors',
                collapsed && 'justify-center'
              )}
              title="Giao diện tài xế"
            >
              <UserCheck className="h-4 w-4" />
              {!collapsed && <span>Cổng tài xế (PWA)</span>}
            </NavLink>

            {/* Collapse toggle */}
            <div className="hidden lg:flex items-center justify-end pt-2">
              <Button
                variant="ghost"
                size="icon"
                className="h-7 w-7 text-muted-foreground"
                onClick={() => setCollapsed(!collapsed)}
              >
                {collapsed ? <ChevronRight className="h-4 w-4" /> : <ChevronLeft className="h-4 w-4" />}
              </Button>
            </div>
          </div>
        </aside>

        {/* Main Viewport */}
        <main className="flex-1 overflow-x-hidden p-4 lg:p-6 space-y-6">
          <Outlet />
        </main>
      </div>
    </div>
  );
};
