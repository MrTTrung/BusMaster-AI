import React, { useCallback, useEffect, useState } from 'react';
import { Ticket } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Pagination } from '@/components/ui/pagination';
import { useToast } from '@/components/ui/toast';
import { getErrorMessage } from '@/lib/api-client';
import { GuestLine } from '@/components/domain/guest-booking';
import { LoadState, RideBookingStatusBadge, Section, nativeSelect } from '@/components/domain/ride-parts';
import { BOOKING_STATUS_LABELS, formatTime, formatVnd, mobilityService, type RideBooking, type RideBookingStatus } from '@/services/mobility';

/* Every Shared Ride ticket in scope (SM-H2): ADMIN all branches, STAFF its
 * branch (enforced by the backend). Staff cancel a BOOKED ticket with a reason. */

const PAGE = 20;

export const BookingsTab: React.FC = () => {
  const { toast } = useToast();
  const [status, setStatus] = useState<RideBookingStatus | ''>('');
  const [pageNo, setPageNo] = useState(0);
  const [data, setData] = useState<{ items: RideBooking[] | null; total: number }>({ items: null, total: 0 });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [cancelId, setCancelId] = useState<string | null>(null);
  const [reason, setReason] = useState('');
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    setLoading(true); setError(null);
    try {
      const r = await mobilityService.listBookings({ status, skip: pageNo * PAGE, limit: PAGE });
      setData({ items: r.items, total: r.total });
    } catch (err: unknown) {
      setError(getErrorMessage(err, 'Không tải được danh sách vé.'));
    } finally { setLoading(false); }
  }, [status, pageNo]);
  useEffect(() => { void load(); }, [load]);

  const cancel = async (id: string) => {
    setBusy(true);
    try {
      await mobilityService.cancelBooking(id, reason);
      toast('success', 'Đã huỷ vé và trả ghế.');
      setCancelId(null); setReason('');
      await load();
    } catch (err: unknown) {
      toast('error', getErrorMessage(err, 'Không huỷ được vé.'));
    } finally { setBusy(false); }
  };

  return (
    <Section id="ride-bookings" title="Vé đi chung" actions={
      <select aria-label="Lọc trạng thái vé" className={nativeSelect} value={status} onChange={(e) => { setStatus(e.target.value as RideBookingStatus | ''); setPageNo(0); }}>
        <option value="">Mọi trạng thái</option>
        {(Object.keys(BOOKING_STATUS_LABELS) as RideBookingStatus[]).map((s) => <option key={s} value={s}>{BOOKING_STATUS_LABELS[s]}</option>)}
      </select>}>
      <LoadState items={data.items} loading={loading} error={error} onRetry={() => void load()} empty={{ icon: Ticket, title: 'Không có vé phù hợp' }}>
        {(items) => (
          <>
            <ul className="divide-y">
              {items.map((b) => (
                <li key={b.id} className="space-y-2 px-5 py-3 text-sm">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-medium">{b.pickupName} → {b.dropoffName}</span>
                    <RideBookingStatusBadge status={b.status} />
                    <span className="ml-auto tabular-nums">{formatVnd(b.totalAmount)}</span>
                  </div>
                  <p className="text-xs text-muted-foreground">
                    {b.seats} ghế{b.seatNumbers.length ? ` · số ${b.seatNumbers.join(', ')}` : ''} · đón {formatTime(b.pickupTime)} · đặt {formatTime(b.createdAt)}
                    {b.cancelReason && ` · lý do huỷ: ${b.cancelReason}`}
                  </p>
                  <GuestLine guest={b.guest} />
                  {b.status === 'BOOKED' && (cancelId === b.id ? (
                    <div className="flex flex-col gap-2 sm:flex-row">
                      <Input aria-label="Lý do huỷ vé" placeholder="Lý do huỷ (≥ 5 ký tự)" value={reason} onChange={(e) => setReason(e.target.value)} />
                      <div className="flex gap-2">
                        <Button size="sm" variant="destructive" isLoading={busy} disabled={reason.trim().length < 5} onClick={() => void cancel(b.id)}>Xác nhận huỷ</Button>
                        <Button size="sm" variant="outline" onClick={() => setCancelId(null)}>Thôi</Button>
                      </div>
                    </div>
                  ) : (
                    <Button size="sm" variant="ghost" className="h-8 px-2" onClick={() => { setCancelId(b.id); setReason(''); }}>Huỷ vé</Button>
                  ))}
                </li>
              ))}
            </ul>
            <Pagination className="border-t px-5 py-3" page={pageNo} pageSize={PAGE} total={data.total} onPageChange={setPageNo} disabled={loading} itemLabel="vé" />
          </>
        )}
      </LoadState>
    </Section>
  );
};
