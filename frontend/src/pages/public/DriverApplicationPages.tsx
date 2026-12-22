import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { ArrowLeft, IdCard, Plus } from 'lucide-react';
import { Badge } from '@/components/ui/badge';
import { Button, buttonVariants } from '@/components/ui/button';
import { Card, CardContent } from '@/components/ui/card';
import { Dialog, DialogContent, DialogFooter, DialogHeader, DialogTitle } from '@/components/ui/dialog';
import { EmptyState } from '@/components/ui/empty-state';
import { ErrorState } from '@/components/ui/error-state';
import { Input } from '@/components/ui/input';
import { CardGridSkeleton } from '@/components/ui/skeleton';
import { Textarea } from '@/components/ui/textarea';
import { useToast } from '@/components/ui/toast';
import { useAuth } from '@/context/AuthContext';
import { getErrorMessage } from '@/lib/api-client';
import { cn } from '@/lib/utils';
import { formatVnDateTime } from '@/services/ai';
import {
  APPLICATION_STATUS_LABELS,
  driverApplicationService,
  type DriverApplication,
} from '@/services/driver-applications';

/**
 * Driver membership (TASK 21). A CUSTOMER applies with licence details; the
 * name and phone come from the account. No document upload is asked for (not
 * approved). Only an ADMIN decides; approval makes the account a DRIVER whose
 * driver profile starts INACTIVE until the operator activates it.
 */

const STATUS_VARIANT: Record<string, 'warning' | 'success' | 'destructive' | 'secondary'> = {
  PENDING: 'warning',
  APPROVED: 'success',
  REJECTED: 'destructive',
  CANCELLED: 'secondary',
};

export const ApplicationStatusBadge: React.FC<{ status: string }> = ({ status }) => (
  <Badge variant={STATUS_VARIANT[status] ?? 'secondary'}>{APPLICATION_STATUS_LABELS[status] ?? status}</Badge>
);

const formatDate = (iso: string) => {
  const [y, m, d] = iso.slice(0, 10).split('-');
  return d && m && y ? `${d}/${m}/${y}` : iso;
};

const tomorrow = () => {
  const d = new Date();
  d.setDate(d.getDate() + 1);
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
};

type Field = 'licenseNumber' | 'licenseClass' | 'licenseExpiry' | 'experienceYears' | 'note';

export const DriverApplicationPage: React.FC = () => {
  const navigate = useNavigate();
  const { toast } = useToast();
  const { user } = useAuth();
  const [form, setForm] = useState<Record<Field, string>>({
    licenseNumber: '', licenseClass: '', licenseExpiry: '', experienceYears: '', note: '',
  });
  const [errors, setErrors] = useState<Partial<Record<Field, string>>>({});
  const [formError, setFormError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  // Synchronous guard: two clicks in one tick both see the old state.
  const inFlight = useRef(false);
  const [checking, setChecking] = useState(true);
  const [pending, setPending] = useState<DriverApplication | null>(null);

  useEffect(() => {
    let active = true;
    driverApplicationService.listMine()
      .then((items) => { if (active) setPending(items.find((a) => a.status === 'PENDING') ?? null); })
      .catch(() => undefined)  // the submit call reports any real problem
      .finally(() => { if (active) setChecking(false); });
    return () => { active = false; };
  }, []);

  const set = (field: Field) => (event: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement>) => {
    setForm((f) => ({ ...f, [field]: event.target.value }));
    setErrors((e) => ({ ...e, [field]: undefined }));
  };

  const submit = async (event: React.FormEvent) => {
    event.preventDefault();
    if (inFlight.current) return;
    const found: Partial<Record<Field, string>> = {};
    if (!form.licenseNumber.trim()) found.licenseNumber = 'Vui lòng nhập số giấy phép lái xe';
    if (!form.licenseClass.trim()) found.licenseClass = 'Vui lòng nhập hạng giấy phép';
    if (!form.licenseExpiry) found.licenseExpiry = 'Vui lòng chọn ngày hết hạn';
    else if (form.licenseExpiry < tomorrow()) found.licenseExpiry = 'Giấy phép phải còn hạn';
    const years = Number(form.experienceYears);
    if (form.experienceYears === '' || !Number.isInteger(years) || years < 0 || years > 60) {
      found.experienceYears = 'Số năm kinh nghiệm từ 0 đến 60';
    }
    setErrors(found);
    if (Object.keys(found).length) return;
    setFormError(null);
    inFlight.current = true;
    setSubmitting(true);
    try {
      await driverApplicationService.submit({
        licenseNumber: form.licenseNumber,
        licenseClass: form.licenseClass.trim(),
        licenseExpiry: form.licenseExpiry,
        experienceYears: years,
        note: form.note,
      });
      toast('success', 'Đã gửi đơn đăng ký tài xế');
      navigate('/my-driver-application', { replace: true });
    } catch (err) {
      setFormError(getErrorMessage(err, 'Không gửi được đơn'));
    } finally {
      inFlight.current = false;
      setSubmitting(false);
    }
  };

  const fieldError = (field: Field) =>
    errors[field] ? <p id={`da-${field}-error`} className="text-xs text-rose-600 dark:text-rose-400">{errors[field]}</p> : null;
  const aria = (field: Field) => ({
    error: Boolean(errors[field]),
    'aria-invalid': Boolean(errors[field]) || undefined,
    'aria-describedby': errors[field] ? `da-${field}-error` : undefined,
  });

  return (
    <div className="max-w-2xl mx-auto py-10 px-4 space-y-5">
      <Link to="/my-driver-application" className={cn(buttonVariants({ variant: 'ghost', size: 'sm' }), 'gap-1 -ml-2')}>
        <ArrowLeft className="h-4 w-4" aria-hidden /> Đơn của tôi
      </Link>
      <div>
        <h1 className="text-2xl font-bold text-foreground">Đăng ký làm tài xế</h1>
        <p className="text-sm text-muted-foreground">Nhà xe sẽ xem xét và liên hệ lại. Đơn chỉ được quản trị viên duyệt.</p>
      </div>
      {checking ? (
        <CardGridSkeleton cards={1} label="Đang kiểm tra đơn" />
      ) : pending ? (
        <Card>
          <CardContent className="p-6 space-y-3 text-sm">
            <p>Quý khách đã có một đơn đang chờ duyệt (gửi lúc {formatVnDateTime(pending.createdAt)}).</p>
            <Link to="/my-driver-application" className={cn(buttonVariants())}>Xem đơn</Link>
          </CardContent>
        </Card>
      ) : (
        <Card>
          <CardContent className="p-6">
            <form onSubmit={submit} noValidate className="space-y-4">
              {formError && <p role="alert" className="rounded-md border border-rose-300 bg-rose-50 px-3 py-2 text-xs text-rose-700 dark:border-rose-900 dark:bg-rose-950/30 dark:text-rose-300">{formError}</p>}
              <div className="rounded-lg bg-muted/40 p-3 text-xs text-muted-foreground">
                Họ tên và số điện thoại lấy từ tài khoản: <span className="font-medium text-foreground">{user?.fullName}</span>
                {user?.phone ? <> · <span className="font-medium text-foreground">{user.phone}</span></> : null}.{' '}
                <Link to="/profile" className="text-primary hover:underline">Sửa hồ sơ</Link>
              </div>
              <div className="grid gap-4 sm:grid-cols-2">
                <div className="space-y-1.5">
                  <label htmlFor="da-licenseNumber" className="text-xs font-medium">Số giấy phép lái xe *</label>
                  <Input id="da-licenseNumber" maxLength={50} autoComplete="off" value={form.licenseNumber} onChange={set('licenseNumber')} {...aria('licenseNumber')} />
                  {fieldError('licenseNumber')}
                </div>
                <div className="space-y-1.5">
                  <label htmlFor="da-licenseClass" className="text-xs font-medium">Hạng giấy phép *</label>
                  <Input id="da-licenseClass" maxLength={10} autoComplete="off" placeholder="Theo giấy phép" value={form.licenseClass} onChange={set('licenseClass')} {...aria('licenseClass')} />
                  {fieldError('licenseClass')}
                </div>
                <div className="space-y-1.5">
                  <label htmlFor="da-licenseExpiry" className="text-xs font-medium">Ngày hết hạn *</label>
                  <Input id="da-licenseExpiry" type="date" min={tomorrow()} value={form.licenseExpiry} onChange={set('licenseExpiry')} {...aria('licenseExpiry')} />
                  {fieldError('licenseExpiry')}
                </div>
                <div className="space-y-1.5">
                  <label htmlFor="da-experienceYears" className="text-xs font-medium">Số năm kinh nghiệm *</label>
                  <Input id="da-experienceYears" type="number" min={0} max={60} step={1} inputMode="numeric" value={form.experienceYears} onChange={set('experienceYears')} {...aria('experienceYears')} />
                  {fieldError('experienceYears')}
                </div>
                <div className="space-y-1.5 sm:col-span-2">
                  <label htmlFor="da-note" className="text-xs font-medium">Ghi chú</label>
                  <Textarea id="da-note" rows={3} maxLength={2000} value={form.note} onChange={set('note')} placeholder="Loại xe đã lái, khu vực quen thuộc…" />
                </div>
              </div>
              <div className="flex justify-end">
                <Button type="submit" isLoading={submitting} disabled={submitting}>{!submitting && 'Gửi đơn'}</Button>
              </div>
            </form>
          </CardContent>
        </Card>
      )}
    </div>
  );
};

export const MyDriverApplicationPage: React.FC = () => {
  const { toast } = useToast();
  const { user, refresh } = useAuth();
  const isCustomer = user?.role?.toUpperCase() === 'CUSTOMER';
  const [items, setItems] = useState<DriverApplication[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [cancelTarget, setCancelTarget] = useState<DriverApplication | null>(null);
  const [cancelling, setCancelling] = useState(false);
  const cancelInFlight = useRef(false);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      setItems(await driverApplicationService.listMine());
    } catch (err) {
      setError(getErrorMessage(err, 'Không tải được đơn.'));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { void load(); }, [load]);

  // A just-approved applicant still holds a CUSTOMER session: re-read the role.
  useEffect(() => {
    if (isCustomer && items.some((a) => a.status === 'APPROVED')) void refresh();
  }, [isCustomer, items, refresh]);

  const hasPending = items.some((a) => a.status === 'PENDING');

  const cancel = async () => {
    if (!cancelTarget || cancelInFlight.current) return;
    cancelInFlight.current = true;
    setCancelling(true);
    try {
      await driverApplicationService.cancel(cancelTarget.id);
      toast('success', 'Đã hủy đơn');
      setCancelTarget(null);
      await load();
    } catch (err) {
      toast('error', getErrorMessage(err, 'Không hủy được đơn'));
    } finally {
      cancelInFlight.current = false;
      setCancelling(false);
    }
  };

  return (
    <div className="max-w-3xl mx-auto py-10 px-4 space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-end sm:justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-foreground">Đơn đăng ký tài xế</h1>
          <p className="text-sm text-muted-foreground">Trạng thái các đơn đã gửi.</p>
        </div>
        {isCustomer && !hasPending && !loading && (
          <Link to="/driver-application" className={cn(buttonVariants(), 'gap-1.5')}><Plus className="h-4 w-4" aria-hidden /> Gửi đơn mới</Link>
        )}
      </div>

      {loading ? (
        <CardGridSkeleton cards={2} label="Đang tải đơn" />
      ) : error ? (
        <ErrorState message={error} onRetry={() => void load()} />
      ) : items.length === 0 ? (
        <EmptyState icon={IdCard} title="Chưa có đơn nào" description="Quý khách có thể đăng ký làm tài xế của nhà xe."
          action={isCustomer ? <Link to="/driver-application" className={cn(buttonVariants())}>Đăng ký làm tài xế</Link> : undefined} />
      ) : (
        <ul className="space-y-3">
          {items.map((a) => (
            <li key={a.id}>
              <Card>
                <CardContent className="p-4 space-y-3">
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <div>
                      <p className="font-medium text-foreground">GPLX {a.licenseNumber} · hạng {a.licenseClass}</p>
                      <p className="text-xs text-muted-foreground">Gửi lúc {formatVnDateTime(a.createdAt)}</p>
                    </div>
                    <ApplicationStatusBadge status={a.status} />
                  </div>
                  <dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-1 text-sm">
                    <dt className="text-muted-foreground">Hết hạn GPLX</dt><dd>{formatDate(a.licenseExpiry)}</dd>
                    <dt className="text-muted-foreground">Kinh nghiệm</dt><dd>{a.experienceYears} năm</dd>
                    {a.reviewedAt && <><dt className="text-muted-foreground">Xử lý lúc</dt><dd>{formatVnDateTime(a.reviewedAt)}</dd></>}
                    {a.decisionReason && <><dt className="text-muted-foreground">{a.status === 'REJECTED' ? 'Lý do' : 'Ghi chú'}</dt><dd className="whitespace-pre-line">{a.decisionReason}</dd></>}
                  </dl>
                  {a.status === 'APPROVED' && (
                    <p className="rounded-lg bg-emerald-50 p-3 text-xs text-emerald-800 dark:bg-emerald-950/30 dark:text-emerald-300">
                      Tài khoản đã chuyển sang vai trò Tài xế. Hồ sơ tài xế sẽ được nhà xe kích hoạt trước khi phân công chuyến.
                    </p>
                  )}
                  {a.status === 'PENDING' && isCustomer && (
                    <div className="flex justify-end">
                      <Button size="sm" variant="outline" onClick={() => setCancelTarget(a)}>Hủy đơn</Button>
                    </div>
                  )}
                </CardContent>
              </Card>
            </li>
          ))}
        </ul>
      )}

      <Dialog open={Boolean(cancelTarget)} onOpenChange={(open) => { if (!open && !cancelling) setCancelTarget(null); }}>
        <DialogContent className="max-w-sm">
          <DialogHeader><DialogTitle>Hủy đơn đăng ký tài xế?</DialogTitle></DialogHeader>
          <p className="text-sm text-muted-foreground">Đơn đã hủy không khôi phục được; quý khách có thể gửi đơn mới sau.</p>
          <DialogFooter>
            <Button variant="outline" onClick={() => setCancelTarget(null)} disabled={cancelling}>Giữ đơn</Button>
            <Button variant="destructive" onClick={() => void cancel()} isLoading={cancelling} disabled={cancelling}>{!cancelling && 'Hủy đơn'}</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
};
