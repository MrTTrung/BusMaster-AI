import React from 'react';
import { Outlet, NavLink } from 'react-router-dom';
import { Bus, Phone, LogOut } from 'lucide-react';
import { cn } from '@/lib/utils';
import { useAuth } from '@/context/AuthContext';

export const DriverLayout: React.FC = () => {
  const { user, logout } = useAuth();

  const driverTabs = [
    { title: 'Chuyến đi', href: '/driver/trips', icon: Bus },
  ];

  const getInitials = () => {
    if (user?.fullName) {
      const parts = user.fullName.trim().split(/\s+/);
      if (parts.length >= 2) {
        return (parts[0][0] + parts[parts.length - 1][0]).toUpperCase();
      }
      return user.fullName.slice(0, 2).toUpperCase();
    }
    return 'TX';
  };

  return (
    <div className="min-h-screen bg-slate-900 text-slate-100 flex justify-center antialiased">
      {/* Mobile Screen Shell */}
      <div className="w-full max-w-md min-h-screen bg-background text-foreground flex flex-col shadow-2xl relative border-x border-border">
        {/* Driver Top Header */}
        <header className="sticky top-0 z-30 h-14 bg-card border-b px-4 flex items-center justify-between shadow-xs">
          <div className="flex items-center gap-2.5">
            <div className="h-8 w-8 rounded-lg bg-primary text-primary-foreground flex items-center justify-center font-bold text-xs uppercase">
              {getInitials()}
            </div>
            <div>
              <p className="text-xs font-bold leading-tight">{user?.fullName || user?.email || 'Tài xế'}</p>
              <div className="flex items-center gap-1.5">
                <span className="font-mono text-[10px] bg-muted px-1 rounded text-muted-foreground">
                  {user?.role || 'DRIVER'}
                </span>
              </div>
            </div>
          </div>

          <div className="flex items-center gap-1.5">
            {user?.phone ? (
              <a
                href={`tel:${user.phone}`}
                className="h-8 w-8 rounded-full bg-emerald-50 dark:bg-emerald-950/40 text-emerald-600 flex items-center justify-center border border-emerald-200 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                title="Gọi số của tài khoản"
                aria-label="Gọi số điện thoại của tài khoản"
              >
                <Phone className="w-3.5 h-3.5" aria-hidden="true" />
              </a>
            ) : null}
            <button
              onClick={logout}
              title="Đăng xuất"
              aria-label="Đăng xuất"
              type="button"
              className="h-8 w-8 rounded-md bg-muted text-muted-foreground hover:text-destructive flex items-center justify-center focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
            >
              <LogOut className="w-3.5 h-3.5" aria-hidden="true" />
            </button>
          </div>
        </header>

        {/* Driver Main Viewport */}
        <main className="flex-1 overflow-y-auto p-4 pb-20">
          <Outlet />
        </main>

        {/* Fixed Bottom Navigation (Drive-Safe Touch Targets >= 48px) */}
        <nav className="fixed bottom-0 left-0 right-0 z-40 bg-card border-t max-w-md mx-auto h-16 flex items-center justify-around px-2 shadow-lg">
          {driverTabs.map((tab) => {
            const Icon = tab.icon;
            return (
              <NavLink
                key={tab.href}
                to={tab.href}
                className={({ isActive }) =>
                  cn(
                    'flex flex-col items-center justify-center flex-1 h-full py-1 text-[11px] font-medium transition-colors',
                    isActive ? 'text-primary font-bold' : 'text-muted-foreground hover:text-foreground'
                  )
                }
              >
                {({ isActive }) => (
                  <>
                    <Icon className={cn('h-5 w-5 mb-1', isActive ? 'text-primary' : 'text-muted-foreground')} />
                    <span>{tab.title}</span>
                  </>
                )}
              </NavLink>
            );
          })}
        </nav>
      </div>
    </div>
  );
};
