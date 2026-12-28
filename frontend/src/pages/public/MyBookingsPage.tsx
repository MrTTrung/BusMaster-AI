import React, { useCallback, useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { ArrowLeft, CalendarClock, ClipboardList, MapPin, Plus, Users } from 'lucide-react';
import { Button, buttonVariants } from '@/components/ui/button';
import { Card, CardContent } from '@/components/ui/card';
import { EmptyState } from '@/components/ui/empty-state';
import { ErrorState } from '@/components/ui/error-state';
import { CardGridSkeleton } from '@/components/ui/skeleton';
import { BookingOperationalBadge, BookingStatusBadge, BOOKING_STATUS_HINT } from '@/components/domain/booking-status-badge';
import { bookingService } from '@/services/bookings';
import { formatVnDateTime } from '@/services/ai';
import { getErrorMessage } from '@/lib/api-client';
import { cn, formatMoney } from '@/lib/utils';
import type { Booking } from '@/types';

/**
 * Customer booking tracking (TASK 20). Uses the existing customer-scoped
 * GET /api/v1/bookings: the backend returns only the caller's own bookings
 * and answers 403 for anyone else's. Nothing here can change a booking.
 */

const PAGE_SIZE = 20;

export const MyBookingsPage: React.FC = () => {
  const { bookingId } = useParams();
  return bookingId ? <BookingDetail id={bookingId} /> : <BookingList />;
};

const BookingList: React.FC = () => {
  const [items, setItems] = useState<Booking[]>([]);
  const [total, setTotal] = useState(0);
  const [skip, setSkip] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async (offset: number) => {
    setLoading(true);
    setError(null);
    try {
      const res = await bookingService.getBookings({ skip: offset, limit: PAGE_SIZE });
      setItems(res.items);
      setTotal(res.total);
      setSkip(offset);
    } catch (err: unknown) {
      setError(getErrorMessage(err, 'Không tải được danh sách đơn.'));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { void load(0); }, [load]);

  return (
    <div className="max-w-4xl mx-auto py-10 px-4 sm:px-6 space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-end sm:justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-foreground">Đơn thuê xe của tôi</h1>
          <p className="mt-1 text-sm text-muted-foreground">
            Các yêu cầu đặt xe đã gửi bằng tài khoản này{!loading && !error ? ` · ${total} đơn` : ''}.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Link to="/my-rides" className={buttonVariants({ variant: 'outline' })}>Vé đi chung</Link>
          <Link to="/book" className={cn(buttonVariants(), 'gap-1.5')}><Plus className="h-4 w-4" aria-hidden /> Đặt chuyến mới</Link>
        </div>
      </div>

      {loading ? (
        <CardGridSkeleton cards={3} label="Đang tải đơn" />
      ) : error ? (
        <ErrorState message={error} onRetry={() => void load(skip)} />
      ) : items.length === 0 ? (
        <EmptyState icon={ClipboardList} title="Chưa có đơn nào" description="Quý khách chưa gửi yêu cầu đặt xe nào."
          action={<Link to="/book" className={cn(buttonVariants())}>Đặt xe ngay</Link>} />
      ) : (
        <>
          <ul className="space-y-3">
            {items.map((b) => (
              <li key={b.id}>
                <Link to={`/my-bookings/${b.id}`} className="block rounded-xl border bg-card p-4 sm:p-5 shadow-xs transition-colors hover:border-primary/40 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring">
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <p className="font-medium text-foreground">{b.pickupAddress} → {b.destination}</p>
                    <span className="flex flex-wrap gap-1"><BookingStatusBadge status={b.status} /><BookingOperationalBadge status={b.operationalStatus} /></span>
                  </div>
                  {BOOKING_STATUS_HINT[b.status] && <p className="mt-1 text-xs text-muted-foreground">{BOOKING_STATUS_HINT[b.status]}</p>}
                  <div className="mt-2 flex flex-wrap gap-x-5 gap-y-1 text-xs text-muted-foreground">
                    <span className="inline-flex items-center gap-1"><CalendarClock className="h-3.5 w-3.5" aria-hidden />{formatVnDateTime(b.departureTime)}</span>
                    <span className="inline-flex items-center gap-1"><Users className="h-3.5 w-3.5" aria-hidden />{b.passengerCount} khách · xe {b.requestedSeatCapacity} chỗ</span>
                    <span>Báo giá: {b.confirmedPrice ? formatMoney(b.confirmedPrice) : b.quotedPrice ? formatMoney(b.quotedPrice) : 'chưa có'}</span>
                  </div>
                </Link>
              </li>
            ))}
          </ul>
          {total > PAGE_SIZE && (
            <div className="flex items-center justify-between text-xs text-muted-foreground">
              <span>{skip + 1}–{Math.min(skip + PAGE_SIZE, total)} / {total}</span>
              <div className="flex gap-2">
                <Button size="sm" variant="outline" disabled={skip === 0} onClick={() => void load(Math.max(0, skip - PAGE_SIZE))}>Trước</Button>
                <Button size="sm" variant="outline" disabled={skip + PAGE_SIZE >= total} onClick={() => void load(skip + PAGE_SIZE)}>Sau</Button>
              </div>
            </div>
          )}
        </>
      )}
    </div>
  );
};

const BookingDetail: React.FC<{ id: string }> = ({ id }) => {
  const [booking, setBooking] = useState<Booking | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      setBooking(await bookingService.getBooking(id));
    } catch (err: unknown) {
      setError(getErrorMessage(err, 'Không tải được đơn.'));
    } finally {
      setLoading(false);
    }
  }, [id]);

  useEffect(() => { void load(); }, [load]);

  return (
    <div className="max-w-2xl mx-auto py-10 px-4 sm:px-6 space-y-5">
      <Link to="/my-bookings" className={cn(buttonVariants({ variant: 'ghost', size: 'sm' }), 'gap-1 -ml-2')}><ArrowLeft className="h-4 w-4" aria-hidden /> Đơn của tôi</Link>
      {loading ? (
        <CardGridSkeleton cards={1} label="Đang tải đơn" />
      ) : error || !booking ? (
        <ErrorState message={error ?? 'Không tìm thấy đơn.'} onRetry={() => void load()} />
      ) : (
        <Card>
          <CardContent className="space-y-5 p-6">
            <div className="flex flex-wrap items-start justify-between gap-2">
              <div>
                <h1 className="text-xl font-semibold tracking-tight text-foreground">Chi tiết đơn</h1>
                <p className="mt-1 font-mono text-xs text-muted-foreground break-all">Mã tham chiếu: {booking.id}</p>
              </div>
              <span className="flex flex-wrap gap-1"><BookingStatusBadge status={booking.status} /><BookingOperationalBadge status={booking.operationalStatus} /></span>
            </div>
            {BOOKING_STATUS_HINT[booking.status] && (
              <p role="status" className="rounded-lg border border-primary/15 bg-primary/5 px-3 py-2.5 text-sm text-foreground">{BOOKING_STATUS_HINT[booking.status]}</p>
            )}
            <dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-2.5 text-sm">
              <dt className="text-muted-foreground inline-flex items-center gap-1"><MapPin className="h-3.5 w-3.5" aria-hidden />Lộ trình</dt>
              <dd>{booking.pickupAddress} → {booking.destination}</dd>
              <dt className="text-muted-foreground">Khởi hành</dt><dd>{formatVnDateTime(booking.departureTime)}</dd>
              <dt className="text-muted-foreground">Giờ về</dt><dd>{booking.returnTime ? formatVnDateTime(booking.returnTime) : '—'}</dd>
              <dt className="text-muted-foreground">Số khách</dt><dd>{booking.passengerCount}</dd>
              <dt className="text-muted-foreground">Xe yêu cầu</dt><dd>{booking.requestedSeatCapacity} chỗ</dd>
              <dt className="text-muted-foreground">Giá báo</dt><dd>{booking.quotedPrice ? formatMoney(booking.quotedPrice) : 'Chưa có'}</dd>
              <dt className="text-muted-foreground">Giá chốt</dt><dd>{booking.confirmedPrice ? formatMoney(booking.confirmedPrice) : 'Chưa có'}</dd>
              <dt className="text-muted-foreground">Ghi chú</dt><dd className="whitespace-pre-line">{booking.notes ?? '—'}</dd>
              <dt className="text-muted-foreground">Gửi lúc</dt><dd>{formatVnDateTime(booking.createdAt)}</dd>
            </dl>
            <p className="rounded-lg bg-muted/40 p-3 text-xs text-muted-foreground">
              Giá do nhân viên nhập sau khi tiếp nhận; hệ thống không tự tính giá. Muốn đổi hoặc hủy đơn, quý khách vui lòng liên hệ điều hành (chưa có chức năng hủy trực tuyến).
            </p>
          </CardContent>
        </Card>
      )}
    </div>
  );
};
