import React, { useState } from 'react';
import { Outlet, NavLink, useLocation, useNavigate } from 'react-router-dom';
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
  Search,
  Bell,
  Sun,
  Moon,
  Menu,
  LogOut,
} from 'lucide-react';
import { Button } from '@/components/ui/button';
import { cn } from '@/lib/utils';
import { useAuth } from '@/context/AuthContext';

export const AdminLayout: React.FC = () => {
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [isDarkMode, setIsDarkMode] = useState(false);
  const location = useLocation();
  const navigate = useNavigate();
  const { user, logout } = useAuth();

  const toggleDarkMode = () => {
    setIsDarkMode(!isDarkMode);
    document.documentElement.classList.toggle('dark');
  };

  const navItems = [
    { title: 'Dashboard', href: '/admin/dashboard', icon: LayoutDashboard },
    { title: 'Đơn đặt xe', href: '/admin/bookings', icon: Clock },
    { title: 'Lịch điều hành', href: '/admin/schedule', icon: CalendarDays },
    { title: 'Chuyến đi', href: '/admin/trips', icon: Route },
    { title: 'Quản lý đội xe', href: '/admin/vehicles', icon: Bus },
    { title: 'Đội ngũ tài xế', href: '/admin/drivers', icon: UserCheck },
    { title: 'Khách hàng', href: '/admin/customers', icon: Users },
    { title: 'Thanh toán & giá', href: '/admin/finance', icon: CircleDollarSign },
    { title: 'Sự cố & bảo dưỡng', href: '/admin/operations', icon: Shield },
  ];

  const getInitials = () => {
    if (user?.fullName) {
      const parts = user.fullName.trim().split(/\s+/);
      if (parts.length >= 2) {
        return (parts[0][0] + parts[parts.length - 1][0]).toUpperCase();
      }
      return user.fullName.slice(0, 2).toUpperCase();
    }
    return user?.role?.slice(0, 2) || 'AD';
  };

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

          {/* Dark Mode toggle */}
          <Button variant="ghost" size="icon" onClick={toggleDarkMode} className="h-9 w-9 text-muted-foreground">
            {isDarkMode ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
          </Button>

          {/* Notifications */}
          <Button variant="ghost" size="icon" className="h-9 w-9 text-muted-foreground" title="Thông báo chưa có API" disabled>
            <Bell className="h-4 w-4" />
          </Button>

          {/* Profile / Role badge & Logout */}
          <div className="flex items-center gap-2 pl-2 border-l">
            <div className="h-8 w-8 rounded-full bg-primary/10 border border-primary/20 text-primary flex items-center justify-center font-bold text-xs uppercase">
              {getInitials()}
            </div>
            <div className="hidden xl:block text-left text-xs">
              <p className="font-semibold leading-tight">{user?.fullName || user?.email || 'Quản Trị Viên'}</p>
              <p className="text-[10px] text-muted-foreground font-mono">{user?.role || 'ADMIN'}</p>
            </div>
            <Button
              variant="ghost"
              size="icon"
              className="h-8 w-8 text-muted-foreground hover:text-destructive hover:bg-destructive/10 ml-1"
              title="Đăng xuất"
              onClick={logout}
            >
              <LogOut className="h-4 w-4" />
            </Button>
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
                    ''
                  )}
                  title={collapsed ? item.title : undefined}
                >
                  <Icon className={cn('h-4 w-4 shrink-0', isActive && 'text-primary')} />
                  {!collapsed && <span className="truncate">{item.title}</span>}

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
