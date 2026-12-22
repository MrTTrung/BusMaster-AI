import React from 'react';
import { Link } from 'react-router-dom';
import { ClipboardList, LogIn, PhoneCall, SearchX } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { useAuth } from '@/context/AuthContext';
import { supportContact } from '@/lib/support-contact';

/**
 * Guest lookup by phone + booking code is not available: there is no lookup
 * API and no booking code yet (Business Decision Matrix D-04, D-05). The page
 * used to show a form that could not search anything; it now explains the
 * real way to follow a booking instead of pretending to search.
 */
export const BookingLookupPage: React.FC = () => {
  const { user, isAuthenticated } = useAuth();
  const isCustomer = isAuthenticated && user?.role?.toUpperCase() === 'CUSTOMER';

  return (
    <div className="mx-auto max-w-2xl px-4 py-12 sm:py-16">
      <div className="rounded-2xl border bg-card p-6 shadow-xs sm:p-10">
        <span className="flex h-12 w-12 items-center justify-center rounded-xl bg-slate-100 text-slate-600 dark:bg-muted">
          <SearchX className="h-6 w-6" aria-hidden="true" />
        </span>
        <h1 className="mt-5 text-2xl font-semibold tracking-tight text-foreground">Tra cứu đơn</h1>
        <p className="mt-2 text-sm leading-relaxed text-muted-foreground">
          Tra cứu bằng số điện thoại và mã đơn chưa được hỗ trợ, vì hệ thống chưa cấp mã đơn cho khách.
          Đơn của bạn được theo dõi trong tài khoản khách hàng đã dùng để đặt.
        </p>

        <div className="mt-6 flex flex-col gap-3 sm:flex-row">
          {isCustomer ? (
            <Button asChild>
              <Link to="/my-bookings"><ClipboardList className="mr-2 h-4 w-4" aria-hidden="true" /> Xem đơn của tôi</Link>
            </Button>
          ) : isAuthenticated ? (
            <p className="text-sm text-muted-foreground">Tài khoản đang đăng nhập không phải tài khoản khách hàng.</p>
          ) : (
            <>
              <Button asChild>
                <Link to="/login?redirect=/my-bookings"><LogIn className="mr-2 h-4 w-4" aria-hidden="true" /> Đăng nhập để xem đơn</Link>
              </Button>
              <Button asChild variant="outline">
                <Link to="/register">Đăng ký tài khoản</Link>
              </Button>
            </>
          )}
        </div>

        {supportContact.phoneHref && (
          <p className="mt-6 border-t pt-5 text-sm text-muted-foreground">
            Đặt xe qua điện thoại?{' '}
            <a href={supportContact.phoneHref} className="inline-flex items-center gap-1 font-medium text-primary hover:underline">
              <PhoneCall className="h-3.5 w-3.5" aria-hidden="true" /> Gọi {supportContact.phone}
            </a>
          </p>
        )}
      </div>
    </div>
  );
};
