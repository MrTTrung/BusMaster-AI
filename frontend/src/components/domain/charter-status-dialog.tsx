import React, { useCallback, useEffect, useState } from 'react';
import { AlertTriangle, ToggleRight } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Dialog, DialogContent, DialogFooter, DialogHeader, DialogTitle } from '@/components/ui/dialog';
import { ErrorState } from '@/components/ui/error-state';
import { Input } from '@/components/ui/input';
import { Textarea } from '@/components/ui/textarea';
import { BookingStatusBadge } from '@/components/domain/booking-status-badge';
import { cn } from '@/lib/utils';
import { getErrorMessage } from '@/lib/api-client';
import {
  bookingService, CHARTER_STATUS_LABELS,
  type BookingStatusChange, type BookingTransitionOption, type BookingTransitions,
} from '@/services/bookings';
import type { Booking } from '@/types';

const ACTION_LABELS: Record<string, string> = {
  QUOTED: 'Ghi nhận báo giá', CONFIRMED: 'Xác nhận đơn', COMPLETED: 'Hoàn thành đơn',
  REJECTED: 'Từ chối đơn', CANCELLED: 'Huỷ đơn',
};
const ACTION_HINTS: Record<string, string> = {
  QUOTED: 'Đã gửi giá báo cho khách, chờ khách trả lời.',
  CONFIRMED: 'Khách đã đồng ý và giá đã chốt.',
  COMPLETED: 'Chuyến đã chạy xong, có giờ thực tế.',
  REJECTED: 'Nhà xe không nhận đơn này.',
  CANCELLED: 'Đơn không thực hiện nữa.',
};
const PRICE_PATTERN = /^\d{1,10}(\.\d{1,2})?$/;

interface Props {
  booking: Booking | null;
  onClose: () => void;
  onChanged: (updated: Booking) => void;
}

/**
 * Charter status dialog (D-10). The backend decides which steps exist for this
 * booking and this user; nothing is listed here that the API did not offer.
 */
export const CharterStatusDialog: React.FC<Props> = ({ booking, onClose, onChanged }) => {
  const [data, setData] = useState<BookingTransitions | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [target, setTarget] = useState<BookingTransitionOption | null>(null);
  const [price, setPrice] = useState('');
  const [agreed, setAgreed] = useState(false);
  const [reason, setReason] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const id = booking?.id ?? null;

  const load = useCallback(async () => {
    if (!id) return;
    setData(null); setLoadError(null); setTarget(null); setError(null);
    try {
      setData(await bookingService.getTransitions(id));
    } catch (err: unknown) {
      setLoadError(getErrorMessage(err, 'Không tải được các bước chuyển trạng thái'));
    }
  }, [id]);
  useEffect(() => { void load(); }, [load]);

  if (!booking) return null;

  const choose = (option: BookingTransitionOption) => {
    const stored = option.requiresPrice === 'quoted_price' ? booking.quotedPrice
      : option.requiresPrice === 'confirmed_price' ? booking.confirmedPrice : null;
    setTarget(option); setPrice(stored ?? ''); setAgreed(false); setReason(''); setError(null);
  };

  const save = async () => {
    if (!target) { setError('Chọn trạng thái mới'); return; }
    const change: BookingStatusChange = { status: target.status };
    if (target.requiresPrice) {
      const value = price.trim();
      if (!PRICE_PATTERN.test(value)) { setError('Nhập giá hợp lệ: chỉ gồm chữ số, tối đa 2 chữ số thập phân'); return; }
      if (target.requiresPrice === 'quoted_price') change.quotedPrice = value;
      else change.confirmedPrice = value;
    }
    if (target.requiresCustomerAgreement) {
      if (!agreed) { setError('Cần ghi nhận khách đã đồng ý trước khi xác nhận đơn'); return; }
      change.customerAgreed = true;
    }
    if (target.requiresReason) {
      if (reason.trim().length < 3) { setError('Nhập lý do (ít nhất 3 ký tự)'); return; }
      change.reason = reason.trim();
    }
    setSaving(true); setError(null);
    try {
      onChanged(await bookingService.changeStatus(booking.id, change));
    } catch (err: unknown) {
      setError(getErrorMessage(err, 'Không thể cập nhật trạng thái đơn'));
    } finally {
      setSaving(false);
    }
  };

  const departed = new Date(booking.departureTime).getTime() < Date.now();
  const nothingToDo = data !== null && data.options.length === 0;

  return (
    <Dialog open onOpenChange={open => { if (!open && !saving) onClose(); }}>
      <DialogContent className="max-w-md max-h-[90vh] overflow-y-auto">
        <DialogHeader>
          <DialogTitle className="flex items-center gap-2">
            <ToggleRight className="w-5 h-5" aria-hidden="true" /> Đổi trạng thái đơn
          </DialogTitle>
        </DialogHeader>
        <div className="space-y-4">
          <div className="text-sm text-muted-foreground flex flex-wrap items-center gap-1.5">
            Đơn <span className="font-mono font-semibold text-foreground">#{booking.id.slice(0, 8)}</span>, hiện tại:
            <BookingStatusBadge status={data?.status ?? booking.status} showIcon={false} />
          </div>

          {loadError ? (
            <ErrorState variant="inline" title="Không tải được" message={loadError} onRetry={() => void load()} />
          ) : !data ? (
            <p className="text-sm text-muted-foreground" role="status">Đang tải các bước hợp lệ...</p>
          ) : nothingToDo ? (
            <p className="rounded-lg bg-muted/50 p-3 text-sm">
              {data.isFinal
                ? 'Đây là trạng thái cuối, không mở lại được. Nếu khách cần đi tiếp, hãy tạo đơn mới.'
                : 'Không có bước chuyển nào dành cho bạn ở trạng thái này.'}
            </p>
          ) : (
            <fieldset className="space-y-2">
              <legend className="text-xs font-medium mb-1">Trạng thái mới *</legend>
              {data.options.map(o => (
                <label key={o.status} className={cn(
                  'flex items-start gap-2.5 rounded-lg border p-3 text-sm',
                  o.blocker ? 'opacity-70' : 'cursor-pointer hover:bg-muted/50',
                  target?.status === o.status && 'border-primary bg-primary/5',
                )}>
                  <input type="radio" name="charter-status" className="mt-0.5" value={o.status} disabled={!!o.blocker || saving}
                    checked={target?.status === o.status} onChange={() => choose(o)} />
                  <span className="min-w-0">
                    <span className="font-medium text-foreground">{CHARTER_STATUS_LABELS[o.status] ?? o.status}</span>
                    <span className="block text-xs text-muted-foreground">{o.blocker ?? ACTION_HINTS[o.status]}</span>
                  </span>
                </label>
              ))}
            </fieldset>
          )}

          {departed && data && !data.isFinal && (
            <p className="text-xs text-muted-foreground">
              Đơn đã qua giờ khởi hành. Hệ thống không tự suy ra chuyến đã chạy hay chưa; chỉ ghi nhận điều đã thực sự xảy ra.
            </p>
          )}

          {target?.requiresPrice && (
            <div>
              <label htmlFor="charter-price" className="block text-xs font-medium mb-1">
                {target.requiresPrice === 'quoted_price' ? 'Giá báo (₫) *' : 'Giá chốt (₫) *'}
              </label>
              <Input id="charter-price" inputMode="decimal" value={price} disabled={saving}
                onChange={e => { setPrice(e.target.value); setError(null); }} />
            </div>
          )}
          {target?.requiresCustomerAgreement && (
            <label className="flex items-start gap-2 text-sm">
              <input type="checkbox" className="mt-0.5" checked={agreed} disabled={saving}
                onChange={e => { setAgreed(e.target.checked); setError(null); }} />
              <span>Tôi xác nhận khách đã đồng ý với lịch trình và giá chốt này.
                <span className="block text-xs text-muted-foreground">Tên bạn và thời điểm được lưu vào nhật ký.</span>
              </span>
            </label>
          )}
          {target?.requiresReason && (
            <div>
              <label htmlFor="charter-reason" className="block text-xs font-medium mb-1">Lý do *</label>
              <Textarea id="charter-reason" rows={2} maxLength={500} value={reason} disabled={saving}
                onChange={e => { setReason(e.target.value); setError(null); }} />
              <p className="mt-1 text-xs text-muted-foreground">Sau bước này đơn không mở lại được.</p>
            </div>
          )}
          {target?.warnings.map(w => (
            <p key={w} role="alert" className="flex gap-2 rounded-lg border border-amber-300 bg-amber-50 p-3 text-xs text-amber-900 dark:bg-amber-950/40 dark:text-amber-200">
              <AlertTriangle className="h-4 w-4 shrink-0" aria-hidden="true" /> {w}
            </p>
          ))}
          {error && <p className="text-xs text-rose-600" role="alert">{error}</p>}
        </div>
        <DialogFooter>
          <Button variant="outline" onClick={onClose} disabled={saving}>Đóng</Button>
          {!nothingToDo && (
            <Button onClick={() => void save()} isLoading={saving} disabled={!target}
              variant={target?.requiresReason ? 'destructive' : 'default'}>
              {target ? ACTION_LABELS[target.status] ?? 'Lưu' : 'Lưu'}
            </Button>
          )}
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
};
