import React from 'react';
import { Outlet, NavLink, useNavigate } from 'react-router-dom';
import { Bus, Calendar, AlertOctagon, User, Phone } from 'lucide-react';
import { cn } from '@/lib/utils';
import { Badge } from '@/components/ui/badge';

export const DriverLayout: React.FC = () => {
  const navigate = useNavigate();

  const driverTabs = [
    { title: 'Chuyến đi', href: '/driver/trips', icon: Bus },
    { title: 'Lịch chạy', href: '/driver/schedule', icon: Calendar },
    { title: 'Báo sự cố', href: '/driver/incident', icon: AlertOctagon },
    { title: 'Cá nhân', href: '/driver/profile', icon: User },
  ];

  return (
    <div className="min-h-screen bg-slate-900 text-slate-100 flex justify-center antialiased">
      {/* Mobile Screen Shell */}
      <div className="w-full max-w-md min-h-screen bg-background text-foreground flex flex-col shadow-2xl relative border-x border-border">
        {/* Driver Top Header */}
        <header className="sticky top-0 z-30 h-14 bg-card border-b px-4 flex items-center justify-between shadow-xs">
          <div className="flex items-center gap-2.5">
            <div className="h-8 w-8 rounded-lg bg-primary text-primary-foreground flex items-center justify-center font-bold text-xs">
              TX
            </div>
            <div>
              <p className="text-xs font-bold leading-tight">Trần Văn Bình</p>
              <div className="flex items-center gap-1.5">
                <span className="font-mono text-[10px] bg-muted px-1 rounded text-muted-foreground">
                  Xe: 29B-123.45
                </span>
                <Badge variant="success" className="text-[9px] px-1 py-0 h-4">
                  Sẵn sàng
                </Badge>
              </div>
            </div>
          </div>

          <div className="flex items-center gap-2">
            <a
              href="tel:0912345678"
              className="h-8 w-8 rounded-full bg-emerald-50 dark:bg-emerald-950/40 text-emerald-600 flex items-center justify-center border border-emerald-200"
              title="Gọi điều hành"
            >
              <Phone className="w-3.5 h-3.5" />
            </a>
            <button
              onClick={() => navigate('/admin/dashboard')}
              className="text-[10px] text-muted-foreground hover:text-foreground px-2 py-1 rounded bg-muted"
            >
              Về Admin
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
