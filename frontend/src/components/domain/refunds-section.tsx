import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Undo2, RefreshCw, Plus, Search, Eye, Check, Filter, X } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Card, CardContent } from '@/components/ui/card';
import { Input } from '@/components/ui/input';
import { Select } from '@/components/ui/select';
import { CardGridSkeleton } from '@/components/ui/skeleton';
import { EmptyState } from '@/components/ui/empty-state';
import { ErrorState } from '@/components/ui/error-state';
import { Pagination } from '@/components/ui/pagination';
import { useToast } from '@/components/ui/toast';
import { StatCard } from '@/components/domain/stat-card';
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter, DialogDescription } from '@/components/ui/dialog';
import { useAuth } from '@/context/AuthContext';
import { formatDateTime, formatMoney, decimalToCents, cn } from '@/lib/utils';
import { ApiError, getErrorMessage } from '@/lib/api-client';
import {
  paymentService,
  refundService,
  allowedRefundActions,
  REFUND_STATUSES,
  type PaymentRecord,
  type RefundRecord,
  type RefundTargetStatus,
} from '@/services/payments';

const PAGE_SIZE = 20;
const PAYMENT_RESULTS_LIMIT = 10;
// RefundCreate: Decimal, > 0, max_digits=12, decimal_places=2.
const AMOUNT_PATTERN = /^\d{1,10}(\.\d{1,2})?$/;
const UUID_PATTERN = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

const STATUS_LABEL: Record<string, string> = {
  PENDING: 'Chờ duyệt',
  APPROVED: 'Đã duyệt, chờ hoàn',
  REJECTED: 'Đã từ chối',
  SUCCEEDED: 'Đã hoàn tiền',
  FAILED: 'Hoàn thất bại',
};
const STATUS_STYLE: Record<string, string> = {
  PENDING: 'bg-amber-50 text-amber-800 border-amber-200 dark:bg-amber-950/40 dark:text-amber-200 dark:border-amber-800',
  APPROVED: 'bg-sky-50 text-sky-800 border-sky-200 dark:bg-sky-950/40 dark:text-sky-200 dark:border-sky-800',
  REJECTED: 'bg-muted text-muted-foreground',
  SUCCEEDED: 'bg-emerald-50 text-emerald-800 border-emerald-200 dark:bg-emerald-950/40 dark:text-emerald-200 dark:border-emerald-800',
  FAILED: 'bg-rose-50 text-rose-800 border-rose-200 dark:bg-rose-950/40 dark:text-rose-200 dark:border-rose-800',
};
const ACTION_LABEL: Record<RefundTargetStatus, string> = {
  APPROVED: 'Duyệt',
  REJECTED: 'Từ chối',
  SUCCEEDED: 'Đánh dấu đã hoàn',
  FAILED: 'Đánh dấu thất bại',
};
// What the backend does on each transition (refund service), stated for the
// confirmation step. Nothing here moves money: there is no payment gateway.
const ACTION_EFFECT: Record<RefundTargetStatus, string> = {
  APPROVED: 'Yêu cầu chuyển sang APPROVED. Số tiền tiếp tục được giữ và chưa tính là đã hoàn.',
  REJECTED: 'Yêu cầu chuyển sang REJECTED (trạng thái kết thúc, không đổi lại được). Số tiền đang giữ được giải phóng.',
  SUCCEEDED: 'Yêu cầu chuyển sang SUCCEEDED (trạng thái kết thúc). Chỉ xác nhận khi đã hoàn tiền thực tế cho khách: hệ thống không tự chuyển tiền. Máy chủ sẽ cộng vào “Đã hoàn” và tự cập nhật trạng thái thanh toán.',
  FAILED: 'Yêu cầu chuyển sang FAILED (trạng thái kết thúc, không đổi lại được). Số tiền đang giữ được giải phóng.',
};

const shortId = (id: string) => id.slice(0, 8);

const StatusBadge: React.FC<{ status: string }> = ({ status }) => {
  const key = status.toUpperCase();
  return (
    <span className={cn('inline-flex px-2 py-0.5 rounded-full text-xs border break-all', STATUS_STYLE[key] ?? 'bg-muted')}>
      {STATUS_LABEL[key] ? `${STATUS_LABEL[key]} · ${status}` : status}
    </span>
  );
};

const paymentTotals = (p: PaymentRecord): Array<[string, string]> => [
  ['Số tiền thanh toán', formatMoney(p.amount)],
  ['Trạng thái thanh toán', p.status],
  ['Đã hoàn (SUCCEEDED)', formatMoney(p.refundedAmount)],
  ['Đang giữ cho hoàn tiền', formatMoney(p.committedRefundAmount)],
  ['Còn có thể hoàn', formatMoney(p.remainingRefundableAmount)],
];

const TotalsGrid: React.FC<{ payment: PaymentRecord }> = ({ payment }) => (
  <dl className="grid grid-cols-2 gap-2 text-sm">
    {paymentTotals(payment).map(([k, v]) => (
      <div key={k} className="min-w-0">
        <dt className="text-xs text-muted-foreground">{k}</dt>
        <dd className="break-all tabular-nums">{v}</dd>
      </div>
    ))}
  </dl>
);

export interface RefundsSectionProps {
  /** Called after any refund change the server accepted (totals/status of that payment may have changed). */
  onPaymentChanged?: (paymentId: string) => void;
}

type ConfirmState = { refund: RefundRecord; target: RefundTargetStatus } | null;

export const RefundsSection: React.FC<RefundsSectionProps> = ({ onPaymentChanged }) => {
  // Backend (TASK 18.2): ADMIN and STAFF list, view and create refund requests;
  // only ADMIN changes refund status. DRIVER/CUSTOMER cannot reach this route.
  const { hasRole } = useAuth();
  const canProcess = hasRole(['ADMIN']);
  const { toast } = useToast();

  // ---------- List ----------
  const [items, setItems] = useState<RefundRecord[]>([]);
  const [total, setTotal] = useState(0);
  const [isLoading, setIsLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [counts, setCounts] = useState<Record<string, number | null>>({});
  const [page, setPage] = useState(0);
  const [statusFilter, setStatusFilter] = useState('');
  const [paymentIdInput, setPaymentIdInput] = useState('');
  const [bookingIdInput, setBookingIdInput] = useState('');
  const [paymentIdFilter, setPaymentIdFilter] = useState('');
  const [bookingIdFilter, setBookingIdFilter] = useState('');
  const requestSeq = useRef(0);

  // ---------- Create ----------
  const [formOpen, setFormOpen] = useState(false);
  const [paymentQuery, setPaymentQuery] = useState('');
  const [paymentResults, setPaymentResults] = useState<PaymentRecord[] | null>(null);
  const [paymentResultTotal, setPaymentResultTotal] = useState(0);
  const [paymentSearching, setPaymentSearching] = useState(false);
  const [paymentSearchError, setPaymentSearchError] = useState<string | null>(null);
  const [selectedPayment, setSelectedPayment] = useState<PaymentRecord | null>(null);
  const [selectedLoading, setSelectedLoading] = useState(false);
  const [selectedError, setSelectedError] = useState<string | null>(null);
  const [pickerOpen, setPickerOpen] = useState(true);
  const [amount, setAmount] = useState('');
  const [errors, setErrors] = useState<{ payment?: string; amount?: string }>({});
  const [isSaving, setIsSaving] = useState(false);

  // ---------- Detail ----------
  const [detail, setDetail] = useState<RefundRecord | null>(null);
  const [detailPayment, setDetailPayment] = useState<PaymentRecord | null>(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [detailErrors, setDetailErrors] = useState<string[]>([]);
  const openDetailId = useRef<string | null>(null);
  useEffect(() => { openDetailId.current = detail?.id ?? null; }, [detail]);

  // ---------- Status change ----------
  const [confirm, setConfirm] = useState<ConfirmState>(null);
  const [isProcessing, setIsProcessing] = useState(false);
  const [confirmError, setConfirmError] = useState<string | null>(null);

  // ID filters apply only once they are complete UUIDs (the API returns 422 otherwise).
  useEffect(() => {
    const id = window.setTimeout(() => {
      const p = paymentIdInput.trim();
      const b = bookingIdInput.trim();
      setPaymentIdFilter(UUID_PATTERN.test(p) ? p : '');
      setBookingIdFilter(UUID_PATTERN.test(b) ? b : '');
    }, 300);
    return () => window.clearTimeout(id);
  }, [paymentIdInput, bookingIdInput]);

  useEffect(() => { setPage(0); }, [statusFilter, paymentIdFilter, bookingIdFilter]);

  const loadData = useCallback(async () => {
    const seq = ++requestSeq.current;
    setIsLoading(true);
    setLoadError(null);
    setItems([]);
    try {
      const r = await refundService.list({
        status: statusFilter || undefined,
        paymentId: paymentIdFilter || undefined,
        bookingId: bookingIdFilter || undefined,
        skip: page * PAGE_SIZE,
        limit: PAGE_SIZE,
      });
      if (seq !== requestSeq.current) return;
      setItems(r.items);
      setTotal(r.total);
    } catch (err: unknown) {
      if (seq !== requestSeq.current) return;
      setLoadError(getErrorMessage(err, 'Không thể tải danh sách hoàn tiền'));
    } finally {
      if (seq === requestSeq.current) setIsLoading(false);
    }
  }, [statusFilter, paymentIdFilter, bookingIdFilter, page]);

  // Counts are API totals (limit=1), never summed money.
  const loadCounts = useCallback(async () => {
    const keys = ['ALL', 'PENDING', 'APPROVED'];
    const values = await Promise.all(keys.map(k =>
      refundService.list({ status: k === 'ALL' ? undefined : k, limit: 1 }).then(r => r.total).catch(() => null)));
    setCounts(Object.fromEntries(keys.map((k, i) => [k, values[i]])));
  }, []);

  useEffect(() => { void loadData(); }, [loadData]);
  useEffect(() => { void loadCounts(); }, [loadCounts]);

  const countText = (key: string) => (counts[key] === undefined || counts[key] === null ? '—' : `${counts[key]} yêu cầu`);
  const hasFilters = Boolean(statusFilter || paymentIdFilter || bookingIdFilter);
  const paymentIdInvalid = paymentIdInput.trim() !== '' && !UUID_PATTERN.test(paymentIdInput.trim());
  const bookingIdInvalid = bookingIdInput.trim() !== '' && !UUID_PATTERN.test(bookingIdInput.trim());

  const clearFilters = () => {
    setStatusFilter('');
    setPaymentIdInput('');
    setBookingIdInput('');
  };

  // ---------- Detail ----------

  const loadDetail = useCallback(async (id: string, paymentId: string) => {
    setDetailLoading(true);
    const [fresh, payment] = await Promise.allSettled([refundService.get(id), paymentService.get(paymentId)]);
    if (openDetailId.current !== id) return;
    const problems: string[] = [];
    if (fresh.status === 'fulfilled') {
      setDetail(fresh.value);
      setItems(list => list.map(x => (x.id === fresh.value.id ? fresh.value : x)));
    } else problems.push(getErrorMessage(fresh.reason, 'Không tải được yêu cầu hoàn tiền mới nhất'));
    if (payment.status === 'fulfilled') setDetailPayment(payment.value);
    else problems.push(getErrorMessage(payment.reason, 'Không tải được thanh toán liên quan'));
    setDetailErrors(problems);
    setDetailLoading(false);
  }, []);

  const openDetail = (r: RefundRecord) => {
    openDetailId.current = r.id;
    setDetail(r);
    setDetailPayment(null);
    setDetailErrors([]);
    void loadDetail(r.id, r.paymentId);
  };

  // ---------- Create ----------

  const openCreate = () => {
    setPaymentQuery('');
    setPaymentResults(null);
    setPaymentResultTotal(0);
    setPaymentSearchError(null);
    setSelectedPayment(null);
    setSelectedError(null);
    setPickerOpen(true);
    setAmount('');
    setErrors({});
    setFormOpen(true);
  };

  const searchPayments = async () => {
    const q = paymentQuery.trim();
    if (!q) { setPaymentSearchError('Nhập phương thức, loại, trạng thái, điểm đón/đến hoặc thông tin khách để tìm'); return; }
    setPaymentSearching(true);
    setPaymentSearchError(null);
    try {
      const r = await paymentService.list({ search: q, limit: PAYMENT_RESULTS_LIMIT });
      setPaymentResults(r.items);
      setPaymentResultTotal(r.total);
    } catch (err: unknown) {
      setPaymentResults(null);
      setPaymentSearchError(getErrorMessage(err, 'Không tìm được thanh toán'));
    } finally {
      setPaymentSearching(false);
    }
  };

  /** Re-reads the payment so the limits shown are the server's latest. */
  const refreshSelected = useCallback(async (id: string) => {
    setSelectedLoading(true);
    setSelectedError(null);
    try {
      const fresh = await paymentService.get(id);
      setSelectedPayment(prev => (prev && prev.id !== id ? prev : fresh));
    } catch (err: unknown) {
      setSelectedError(getErrorMessage(err, 'Không tải được số liệu mới nhất của thanh toán'));
    } finally {
      setSelectedLoading(false);
    }
  }, []);

  const pickPayment = (p: PaymentRecord) => {
    setSelectedPayment(p);
    setPickerOpen(false);
    setErrors(e => ({ ...e, payment: undefined }));
    void refreshSelected(p.id);
  };

  const remainingCents = selectedPayment ? decimalToCents(selectedPayment.remainingRefundableAmount) : null;
  const exhausted = remainingCents !== null && remainingCents <= 0n;

  const validate = (): boolean => {
    const e: { payment?: string; amount?: string } = {};
    if (!selectedPayment) e.payment = 'Chọn thanh toán cần hoàn';
    const a = amount.trim();
    const cents = AMOUNT_PATTERN.test(a) ? decimalToCents(a) : null;
    if (!a) e.amount = 'Nhập số tiền cần hoàn';
    else if (cents === null) {
      e.amount = 'Số tiền chỉ gồm chữ số, tối đa 10 chữ số phần nguyên và 2 chữ số thập phân (dùng dấu chấm, không dùng dấu phân cách hàng nghìn)';
    } else if (cents <= 0n) e.amount = 'Số tiền hoàn phải lớn hơn 0';
    else if (remainingCents !== null && cents > remainingCents) {
      e.amount = `Vượt số tiền còn có thể hoàn (${formatMoney(selectedPayment?.remainingRefundableAmount)})`;
    }
    setErrors(e);
    return !e.payment && !e.amount;
  };

  const handleCreate = async () => {
    if (!validate() || !selectedPayment) return;
    const paymentId = selectedPayment.id;
    setIsSaving(true);
    try {
      const created = await refundService.create(paymentId, amount.trim());
      toast('success', `Đã tạo yêu cầu hoàn ${formatMoney(created.amount)} (PENDING) cho thanh toán #${shortId(paymentId)}`);
      setFormOpen(false);
      void loadData();
      void loadCounts();
      onPaymentChanged?.(paymentId);
    } catch (err: unknown) {
      if (err instanceof ApiError && err.isConflict) {
        // Another request may have reserved part of the amount meanwhile.
        setErrors({ amount: 'Máy chủ từ chối: số tiền vượt quá số còn có thể hoàn (có thể có yêu cầu khác vừa được tạo). Số liệu bên trên đã được tải lại, hãy kiểm tra và nhập lại.' });
        void refreshSelected(paymentId);
      } else if (err instanceof ApiError && err.status === 404) {
        setErrors({ payment: 'Không tìm thấy thanh toán này trên máy chủ. Hãy chọn lại.' });
      } else if (err instanceof ApiError && err.isValidationError) {
        setErrors({
          payment: err.fieldErrors.paymentId ?? err.fieldErrors.payment_id,
          amount: err.fieldErrors.amount,
        });
      }
      toast('error', getErrorMessage(err, 'Không tạo được yêu cầu hoàn tiền'));
    } finally {
      setIsSaving(false);
    }
  };

  // ---------- Status change (ADMIN) ----------

  const askConfirm = (refund: RefundRecord, target: RefundTargetStatus) => {
    setConfirmError(null);
    setConfirm({ refund, target });
  };

  const handleConfirm = async () => {
    if (!confirm) return;
    const { refund, target } = confirm;
    setIsProcessing(true);
    setConfirmError(null);
    try {
      // No optimistic update: everything shown afterwards is re-read from the API.
      await refundService.updateStatus(refund.id, target);
      toast('success', `Yêu cầu hoàn #${shortId(refund.id)} đã chuyển sang ${target}`);
      setConfirm(null);
      void loadData();
      void loadCounts();
      if (openDetailId.current === refund.id) void loadDetail(refund.id, refund.paymentId);
      onPaymentChanged?.(refund.paymentId);
    } catch (err: unknown) {
      const stale = err instanceof ApiError && (err.isConflict || err.status === 404);
      if (stale) {
        // The refund changed or disappeared on the server: show its real state.
        toast('error', err.status === 404
          ? 'Yêu cầu hoàn tiền không còn tồn tại. Danh sách đã được tải lại.'
          : `${getErrorMessage(err, 'Không đổi được trạng thái')} Dữ liệu đã được tải lại.`);
        setConfirm(null);
        void loadData();
        void loadCounts();
        if (openDetailId.current === refund.id) void loadDetail(refund.id, refund.paymentId);
      } else if (err instanceof ApiError && err.isForbidden) {
        setConfirmError('Chỉ ADMIN được duyệt hoặc xử lý yêu cầu hoàn tiền (HTTP 403).');
      } else {
        setConfirmError(getErrorMessage(err, 'Không đổi được trạng thái hoàn tiền'));
      }
    } finally {
      setIsProcessing(false);
    }
  };

  const actionButtons = (r: RefundRecord, size: 'sm' | 'default' = 'sm') => {
    return allowedRefundActions(r.status, canProcess).map(target => (
      <Button
        key={target}
        size={size}
        variant={target === 'REJECTED' || target === 'FAILED' ? 'outline' : 'default'}
        className={size === 'sm' ? 'h-7 text-xs' : undefined}
        onClick={() => askConfirm(r, target)}
        aria-label={`${ACTION_LABEL[target]} yêu cầu hoàn ${shortId(r.id)}`}
      >
        {ACTION_LABEL[target]}
      </Button>
    ));
  };

  const amountPreview = AMOUNT_PATTERN.test(amount.trim()) ? formatMoney(amount.trim()) : null;

  return (
    <section className="space-y-4" aria-labelledby="refunds-heading">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h2 id="refunds-heading" className="text-base font-semibold flex items-center gap-2">
            <Undo2 className="w-4 h-4 text-primary" aria-hidden="true" /> Hoàn tiền
          </h2>
          <p className="text-xs text-muted-foreground mt-0.5">
            Quy trình: PENDING → APPROVED hoặc REJECTED; APPROVED → SUCCEEDED hoặc FAILED. Giờ theo Asia/Ho_Chi_Minh.
            {canProcess
              ? ' Bạn (ADMIN) có thể duyệt và xử lý yêu cầu.'
              : ' Bạn có thể tạo yêu cầu và theo dõi trạng thái; chỉ ADMIN duyệt và xử lý.'}
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Button variant="outline" size="sm" onClick={() => { void loadData(); void loadCounts(); }} disabled={isLoading} className="gap-1.5 h-9 text-xs">
            <RefreshCw className={cn('w-3.5 h-3.5', isLoading && 'animate-spin')} aria-hidden="true" /> Làm mới
          </Button>
          <Button onClick={openCreate} className="gap-2 h-9">
            <Plus className="w-4 h-4" aria-hidden="true" /> Tạo yêu cầu hoàn tiền
          </Button>
        </div>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <StatCard title="Tổng yêu cầu hoàn tiền" value={countText('ALL')} icon={Undo2} variant="primary" />
        <StatCard title="Chờ duyệt (PENDING)" value={countText('PENDING')} icon={Undo2} />
        <StatCard title="Đã duyệt, chờ hoàn (APPROVED)" value={countText('APPROVED')} icon={Undo2} />
      </div>

      <Card>
        <CardContent className="p-4 grid gap-3 sm:grid-cols-[12rem_1fr_1fr_auto] sm:items-start">
          <Select aria-label="Lọc theo trạng thái hoàn tiền" value={statusFilter} onChange={e => setStatusFilter(e.target.value)}>
            <option value="">Tất cả trạng thái</option>
            {REFUND_STATUSES.map(s => <option key={s} value={s}>{STATUS_LABEL[s]} ({s})</option>)}
          </Select>
          <div>
            <Input aria-label="Lọc theo mã thanh toán (UUID đầy đủ)" placeholder="Mã thanh toán (UUID đầy đủ)" value={paymentIdInput}
              onChange={e => setPaymentIdInput(e.target.value)} aria-invalid={paymentIdInvalid || undefined}
              className={cn('font-mono text-xs', paymentIdInvalid && 'border-rose-500')} />
            {paymentIdInvalid && <p className="text-xs text-rose-600 mt-1">Chưa phải UUID đầy đủ nên chưa áp dụng.</p>}
          </div>
          <div>
            <Input aria-label="Lọc theo mã đơn đặt xe (UUID đầy đủ)" placeholder="Mã đơn đặt xe (UUID đầy đủ)" value={bookingIdInput}
              onChange={e => setBookingIdInput(e.target.value)} aria-invalid={bookingIdInvalid || undefined}
              className={cn('font-mono text-xs', bookingIdInvalid && 'border-rose-500')} />
            {bookingIdInvalid && <p className="text-xs text-rose-600 mt-1">Chưa phải UUID đầy đủ nên chưa áp dụng.</p>}
          </div>
          <Button variant="ghost" size="sm" className="h-9 gap-1 text-xs" onClick={clearFilters} disabled={!statusFilter && !paymentIdInput && !bookingIdInput}>
            <X className="w-3.5 h-3.5" aria-hidden="true" /> Xóa lọc
          </Button>
        </CardContent>
      </Card>

      {isLoading ? (
        <CardGridSkeleton cards={3} className="space-y-3" label="Đang tải danh sách hoàn tiền..." />
      ) : loadError ? (
        <ErrorState title="Không tải được danh sách hoàn tiền" message={loadError} onRetry={() => void loadData()} />
      ) : items.length === 0 ? (
        <EmptyState
          icon={Undo2}
          title={hasFilters ? 'Không có yêu cầu hoàn tiền phù hợp bộ lọc' : 'Chưa có yêu cầu hoàn tiền nào'}
          description={hasFilters ? 'Thử đổi hoặc xóa bộ lọc.' : 'Tạo yêu cầu bằng cách chọn một thanh toán và nhập số tiền cần hoàn.'}
        />
      ) : (
        <ul className="space-y-3" aria-label={`Danh sách hoàn tiền, trang ${page + 1}`}>
          {items.map(r => (
            <li key={r.id}>
              <Card>
                <CardContent className="p-4 flex flex-col sm:flex-row gap-3">
                  <div className="sm:w-48 shrink-0 space-y-1">
                    <p className="text-base font-semibold tabular-nums">{formatMoney(r.amount)}</p>
                    <StatusBadge status={r.status} />
                    <span className="font-mono text-xs text-muted-foreground block" title={`ID hoàn tiền: ${r.id}`}>#{shortId(r.id)}</span>
                  </div>
                  <div className="flex-1 min-w-0 space-y-1 text-sm">
                    <p className="flex flex-wrap items-center gap-x-2 gap-y-1">
                      <span><span className="text-xs text-muted-foreground">Thanh toán </span><span className="font-mono text-xs" title={r.paymentId}>#{shortId(r.paymentId)}</span></span>
                      <Button size="sm" variant="ghost" className="h-6 px-1.5 text-xs gap-1" onClick={() => setPaymentIdInput(r.paymentId)} aria-label={`Lọc hoàn tiền theo thanh toán ${shortId(r.paymentId)}`}>
                        <Filter className="w-3 h-3" aria-hidden="true" /> Lọc
                      </Button>
                      <span><span className="text-xs text-muted-foreground">Đơn </span><span className="font-mono text-xs" title={r.bookingId}>#{shortId(r.bookingId)}</span></span>
                      <Button size="sm" variant="ghost" className="h-6 px-1.5 text-xs gap-1" onClick={() => setBookingIdInput(r.bookingId)} aria-label={`Lọc hoàn tiền theo đơn ${shortId(r.bookingId)}`}>
                        <Filter className="w-3 h-3" aria-hidden="true" /> Lọc
                      </Button>
                    </p>
                    <p className="text-xs text-muted-foreground">Tạo lúc {formatDateTime(r.createdAt)} · Cập nhật {formatDateTime(r.updatedAt)}</p>
                  </div>
                  <div className="flex flex-wrap gap-2 sm:self-start sm:justify-end">
                    {actionButtons(r)}
                    <Button size="sm" variant="ghost" className="h-7 text-xs gap-1" onClick={() => openDetail(r)} aria-label={`Chi tiết hoàn tiền ${shortId(r.id)}`}>
                      <Eye className="w-3 h-3" aria-hidden="true" /> Chi tiết
                    </Button>
                  </div>
                </CardContent>
              </Card>
            </li>
          ))}
        </ul>
      )}

      {!loadError && (
        <Pagination page={page} pageSize={PAGE_SIZE} total={total} onPageChange={setPage} disabled={isLoading} itemLabel="yêu cầu hoàn tiền" />
      )}

      {/* Create dialog */}
      <Dialog open={formOpen} onOpenChange={open => { if (!isSaving) setFormOpen(open); }}>
        <DialogContent className="max-w-xl max-h-[90vh] overflow-y-auto">
          <DialogHeader>
            <DialogTitle>Tạo yêu cầu hoàn tiền</DialogTitle>
            <DialogDescription>Yêu cầu luôn được tạo ở trạng thái PENDING; ADMIN duyệt và xử lý sau.</DialogDescription>
          </DialogHeader>

          <fieldset className="space-y-2 rounded-lg border p-3">
            <legend className="text-xs font-medium px-1">Thanh toán cần hoàn *</legend>
            {!pickerOpen && selectedPayment ? (
              <div className="space-y-2">
                <div className="flex items-start justify-between gap-2 text-sm">
                  <p className="font-medium break-words flex items-center gap-1 min-w-0">
                    <Check className="w-4 h-4 text-emerald-600 shrink-0" aria-hidden="true" />
                    #{shortId(selectedPayment.id)} · {selectedPayment.paymentMethod} · {selectedPayment.paymentType} · {formatDateTime(selectedPayment.paymentDate)}
                  </p>
                  <Button size="sm" variant="ghost" className="h-7 text-xs shrink-0" onClick={() => setPickerOpen(true)} disabled={isSaving}>Đổi</Button>
                </div>
                <p className="text-xs text-muted-foreground">Đơn #{shortId(selectedPayment.bookingId)}</p>
                <TotalsGrid payment={selectedPayment} />
                {selectedLoading && <p className="text-xs text-muted-foreground" role="status">Đang tải số liệu mới nhất...</p>}
                {selectedError && <ErrorState variant="inline" title="Không cập nhật được số liệu" message={selectedError} onRetry={() => void refreshSelected(selectedPayment.id)} />}
                {exhausted && <p className="text-xs text-rose-600" role="alert">Thanh toán này không còn số tiền có thể hoàn.</p>}
              </div>
            ) : (
              <div className="space-y-2">
                <div className="flex gap-2">
                  <Input
                    aria-label="Tìm thanh toán"
                    placeholder="Phương thức, loại, trạng thái, điểm đón/đến, khách..."
                    value={paymentQuery}
                    maxLength={100}
                    onChange={e => setPaymentQuery(e.target.value)}
                    onKeyDown={e => { if (e.key === 'Enter') { e.preventDefault(); void searchPayments(); } }}
                  />
                  <Button variant="outline" onClick={() => void searchPayments()} isLoading={paymentSearching} className="shrink-0 gap-1">
                    <Search className="w-4 h-4" aria-hidden="true" /> Tìm
                  </Button>
                  {selectedPayment && <Button variant="ghost" onClick={() => setPickerOpen(false)} className="shrink-0">Hủy</Button>}
                </div>
                {paymentSearchError && <p className="text-xs text-rose-600" role="alert">{paymentSearchError}</p>}
                {paymentResults && (paymentResults.length === 0 ? (
                  <p className="text-xs text-muted-foreground">Không tìm thấy thanh toán phù hợp.</p>
                ) : (
                  <div className="space-y-1">
                    <p className="text-xs text-muted-foreground">
                      {paymentResultTotal} kết quả{paymentResultTotal > paymentResults.length ? ` (hiển thị ${paymentResults.length} đầu tiên, hãy nhập cụ thể hơn)` : ''}. Chọn đúng thanh toán:
                    </p>
                    <ul className="max-h-56 overflow-y-auto divide-y rounded-md border">
                      {paymentResults.map(p => (
                        <li key={p.id}>
                          <button type="button" onClick={() => pickPayment(p)}
                            className="w-full text-left px-3 py-2 text-sm hover:bg-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring">
                            <span className="font-mono text-xs">#{shortId(p.id)}</span>{' '}
                            <span className="font-medium tabular-nums">{formatMoney(p.amount)}</span>{' '}
                            <span className="text-xs">· {p.status}</span>
                            <span className="block text-xs text-muted-foreground">
                              {p.paymentMethod} · {p.paymentType} · {formatDateTime(p.paymentDate)} · Đơn #{shortId(p.bookingId)} · Còn có thể hoàn {formatMoney(p.remainingRefundableAmount)}
                            </span>
                          </button>
                        </li>
                      ))}
                    </ul>
                  </div>
                ))}
              </div>
            )}
            {errors.payment && <p id="f-refund-payment-error" className="text-xs text-rose-600" role="alert">{errors.payment}</p>}
          </fieldset>

          <div className="py-2">
            <label htmlFor="f-refund-amount" className="block text-xs font-medium mb-1">Số tiền cần hoàn (VND) *</label>
            <Input id="f-refund-amount" inputMode="decimal" placeholder="Ví dụ: 500000" value={amount}
              onChange={e => setAmount(e.target.value)} disabled={exhausted}
              aria-invalid={errors.amount ? true : undefined}
              aria-describedby={errors.amount ? 'f-refund-amount-error' : undefined}
              className={errors.amount ? 'border-rose-500' : ''} />
            {amountPreview && <p className="text-xs text-muted-foreground mt-1">= {amountPreview}</p>}
            {errors.amount && <p id="f-refund-amount-error" className="text-xs text-rose-600 mt-1" role="alert">{errors.amount}</p>}
            <p className="text-xs text-muted-foreground mt-2">
              Cho phép hoàn một phần và nhiều lần. Tổng các yêu cầu PENDING, APPROVED và SUCCEEDED không được vượt số tiền thanh toán;
              máy chủ kiểm tra lại khi lưu vì có thể có yêu cầu khác được tạo cùng lúc.
            </p>
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={() => setFormOpen(false)} disabled={isSaving}>Hủy</Button>
            <Button onClick={() => void handleCreate()} isLoading={isSaving} disabled={exhausted || selectedLoading}>Gửi yêu cầu</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      {/* Detail dialog */}
      <Dialog open={detail !== null} onOpenChange={open => { if (!open) setDetail(null); }}>
        <DialogContent className="max-w-lg max-h-[90vh] overflow-y-auto">
          <DialogHeader><DialogTitle>Chi tiết hoàn tiền {detail ? `#${shortId(detail.id)}` : ''}</DialogTitle></DialogHeader>
          {detail && (
            <div className="space-y-3 text-sm">
              {detailLoading && <p className="text-xs text-muted-foreground" role="status">Đang tải dữ liệu mới nhất...</p>}
              {detailErrors.map(msg => (
                <ErrorState key={msg} variant="inline" title="Không tải đủ dữ liệu" message={msg} onRetry={() => void loadDetail(detail.id, detail.paymentId)} />
              ))}
              <dl className="grid grid-cols-2 gap-2">
                {([
                  ['Số tiền hoàn', formatMoney(detail.amount)],
                  ['Trạng thái', detail.status],
                  ['Tạo lúc', formatDateTime(detail.createdAt)],
                  ['Cập nhật lúc', formatDateTime(detail.updatedAt)],
                  ['ID hoàn tiền', detail.id],
                  ['ID thanh toán', detail.paymentId],
                  ['ID đơn đặt xe', detail.bookingId],
                ] as const).map(([k, v]) => (
                  <div key={k} className="min-w-0">
                    <dt className="text-xs text-muted-foreground">{k}</dt>
                    <dd className="break-all">{k === 'Trạng thái' ? <StatusBadge status={v} /> : v}</dd>
                  </div>
                ))}
              </dl>
              <div className="rounded-lg border p-3 space-y-2">
                <p className="text-xs font-medium">Thanh toán #{shortId(detail.paymentId)} (số liệu do máy chủ tính)</p>
                {detailPayment ? <TotalsGrid payment={detailPayment} /> : <p className="text-xs text-muted-foreground">{detailLoading ? 'Đang tải...' : '—'}</p>}
              </div>
              {canProcess ? (
                allowedRefundActions(detail.status, canProcess).length > 0
                  ? <div className="flex flex-wrap gap-2">{actionButtons(detail, 'default')}</div>
                  : <p className="text-xs text-muted-foreground">Yêu cầu đã ở trạng thái kết thúc, không còn thao tác.</p>
              ) : (
                <p className="text-xs text-muted-foreground">Chỉ ADMIN được duyệt hoặc xử lý yêu cầu hoàn tiền.</p>
              )}
            </div>
          )}
          <DialogFooter><Button variant="outline" onClick={() => setDetail(null)}>Đóng</Button></DialogFooter>
        </DialogContent>
      </Dialog>

      {/* Status confirmation (ADMIN) */}
      <Dialog open={confirm !== null} onOpenChange={open => { if (!open && !isProcessing) setConfirm(null); }}>
        <DialogContent className="max-w-md">
          <DialogHeader>
            <DialogTitle>{confirm ? `${ACTION_LABEL[confirm.target]} yêu cầu hoàn tiền?` : ''}</DialogTitle>
            <DialogDescription>
              {confirm ? `#${shortId(confirm.refund.id)} · ${formatMoney(confirm.refund.amount)} · ${confirm.refund.status} → ${confirm.target}` : ''}
            </DialogDescription>
          </DialogHeader>
          {confirm && <p className="text-sm">{ACTION_EFFECT[confirm.target]}</p>}
          {isProcessing && <p className="text-xs text-muted-foreground" role="status">Đang gửi tới máy chủ...</p>}
          {confirmError && <p className="text-sm text-rose-600" role="alert">{confirmError}</p>}
          <DialogFooter>
            <Button variant="outline" onClick={() => setConfirm(null)} disabled={isProcessing}>Hủy</Button>
            <Button
              variant={confirm?.target === 'REJECTED' || confirm?.target === 'FAILED' ? 'destructive' : 'default'}
              onClick={() => void handleConfirm()}
              isLoading={isProcessing}
            >
              Xác nhận
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </section>
  );
};
