import React, { useEffect, useState } from 'react';
import { Link, useLocation } from 'react-router-dom';
import { Bell } from 'lucide-react';
import { socialService } from '@/services/social';

export const BELL_POLL_MS = 60_000;
/** Fired by the notifications page after reading, so the badge updates at once. */
export const NOTIFICATIONS_READ_EVENT = 'notifications-read';

export const NotificationBell: React.FC = () => {
  const [unread, setUnread] = useState(0);
  const { pathname } = useLocation();
  useEffect(() => {
    let alive = true;
    // A failed count is not worth an alert: keep the last number and try again.
    const refresh = () => { if (!document.hidden) socialService.unreadCount().then((n) => { if (alive) setUnread(n); }).catch(() => undefined); };
    refresh();
    const timer = window.setInterval(refresh, BELL_POLL_MS);
    window.addEventListener(NOTIFICATIONS_READ_EVENT, refresh);
    return () => { alive = false; window.clearInterval(timer); window.removeEventListener(NOTIFICATIONS_READ_EVENT, refresh); };
  }, [pathname]);
  return (
    <Link to="/notifications" aria-label={unread > 0 ? `Thông báo, ${unread} chưa đọc` : 'Thông báo'}
      className="relative flex h-9 w-9 items-center justify-center rounded-md text-muted-foreground hover:bg-muted hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring">
      <Bell className="h-5 w-5" aria-hidden="true" />
      {unread > 0 && (
        <span aria-hidden="true" className="absolute -right-0.5 -top-0.5 flex h-4 min-w-4 items-center justify-center rounded-full bg-danger px-1 text-[10px] font-bold text-danger-foreground">
          {unread > 99 ? '99+' : unread}
        </span>
      )}
    </Link>
  );
};
