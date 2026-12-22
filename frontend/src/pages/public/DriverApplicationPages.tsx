import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import { AlertTriangle, ArrowLeft, ArrowRight, CheckCircle2, IdCard, Info, Pencil, Plus, Send } from 'lucide-react';
import { Button, buttonVariants } from '@/components/ui/button';
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from '@/components/ui/dialog';
import { EmptyState } from '@/components/ui/empty-state';
import { ErrorState } from '@/components/ui/error-state';
import { FormAlert, FormField } from '@/components/ui/form-field';
import { Input } from '@/components/ui/input';
import { CardGridSkeleton } from '@/components/ui/skeleton';
import { Stepper } from '@/components/ui/stepper';
import { Textarea } from '@/components/ui/textarea';
import { useToast } from '@/components/ui/toast';
import { ApplicationStatusBadge, ApplicationTimeline, formatIsoDate } from '@/components/domain/driver-application';
import { FadeIn, MotionScope, StepTransition } from '@/components/motion/motion';
import { useAuth } from '@/context/AuthContext';
import { getErrorMessage } from '@/lib/api-client';
import { cn } from '@/lib/utils';
import { formatVnDateTime } from '@/services/ai';
import { driverApplicationService, type DriverApplication } from '@/services/driver-applications';

/**
 * Driver membership (TASK 21, redesigned TASK 22). A CUSTOMER applies in three
 * steps; the fields are exactly the API's (licence number, class, expiry,
 * experience, note) — no document upload, which is not approved. Only an
 * ADMIN decides. Approval makes the account a DRIVER whose driver profile
 * starts INACTIVE until the company activates it.
 */

const tomorrow = () => {
  const d = new Date();
  d.setDate(d.getDate() + 1);
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
};

type Field = 'licenseNumber' | 'licenseClass' | 'licenseExpiry' | 'experienceYears' | 'note';
type Form = Record<Field, string>;
const STEPS = ['Thông tin cá nhân', 'Giấy phép lái xe', 'Xác nhận'];

const validateLicence = (f: Form) => {
  const e: Partial<Record<Field, string>> = {};
  if (!f.licenseNumber.trim()) e.licenseNumber = 'Vui lòng nhập số giấy phép lái xe';
  if (!f.licenseClass.trim()) e.licenseClass = 'Vui lòng nhập hạng giấy phép';
  if (!f.licenseExpiry) e.licenseExpiry = 'Vui lòng chọn ngày hết hạn';
  else if (f.licenseExpiry < tomorrow()) e.licenseExpiry = 'Giấy phép phải còn hạn';
  const years = Number(f.experienceYears);
  if (f.experienceYears === '' || !Number.isInteger(years) || years < 0 || years > 60) e.experienceYears = 'Số năm kinh nghiệm từ 0 đến 60';
  return e;
};

const PageHeader: React.FC<{ back: { to: string; label: string }; title: string; description: string }> = ({ back, title, description }) => (
  <div className="space-y-3">
    <Link to={back.to} className={cn(buttonVariants({ variant: 'ghost', size: 'sm' }), '-ml-2 gap-1 text-muted-foreground')}>
      <ArrowLeft className="h-4 w-4" aria-hidden="true" /> {back.label}
    </Link>
    <div>
      <h1 className="text-2xl font-semibold tracking-tight text-foreground">{title}</h1>
      <p className="mt-1 text-sm text-muted-foreground">{description}</p>
    </div>
  </div>
);

const Review: React.FC<{ rows: [string, React.ReactNode][] }> = ({ rows }) => (
  <dl className="grid grid-cols-[110px_minmax(0,1fr)] gap-x-4 gap-y-2.5 text-sm sm:grid-cols-[180px_minmax(0,1fr)] sm:gap-x-6">
    {rows.map(([k, v]) => (
      <React.Fragment key={k}><dt className="text-muted-foreground">{k}</dt><dd className="min-w-0 break-words font-medium text-foreground">{v}</dd></React.Fragment>
    ))}
  </dl>
);

// ---------------------------------------------------------------- /driver-application

export const DriverApplicationPage: React.FC = () => {
  const navigate = useNavigate();
  const { user } = useAuth();
  const [step, setStep] = useState(0);
  const [direction, setDirection] = useState<1 | -1>(1);
  const [form, setForm] = useState<Form>({ licenseNumber: '', licenseClass: '', licenseExpiry: '', experienceYears: '', note: '' });
  const [errors, setErrors] = useState<Partial<Record<Field, string>>>({});
  const [formError, setFormError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  // Synchronous guard: two clicks in one tick both see the old state.
  const inFlight = useRef(false);
  const [checking, setChecking] = useState(true);
  const [pending, setPending] = useState<DriverApplication | null>(null);
  const headingRef = useRef<HTMLHeadingElement>(null);

  useEffect(() => {
    let active = true;
    driverApplicationService.listMine()
      .then((items) => { if (active) setPending(items.find((a) => a.status === 'PENDING') ?? null); })
      .catch(() => undefined) // the submit call reports any real problem
      .finally(() => { if (active) setChecking(false); });
    return () => { active = false; };
  }, []);

  // Move focus to the new step's heading so keyboard and screen-reader users follow the change.
  const first = useRef(true);
  useEffect(() => {
    if (first.current) { first.current = false; return; }
    headingRef.current?.focus();
  }, [step]);

  const go = (next: number) => { setDirection(next > step ? 1 : -1); setStep(next); };

  const set = (field: Field) => (event: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement>) => {
    setForm((f) => ({ ...f, [field]: event.target.value }));
    setErrors((e) => ({ ...e, [field]: undefined }));
  };

  const nextFromLicence = () => {
    const found = validateLicence(form);
    setErrors(found);
    const firstBad = Object.keys(found)[0];
    if (firstBad) { document.getElementById(`da-${firstBad}`)?.focus(); return; }
    go(2);
  };

  const submit = async () => {
    if (inFlight.current) return;
    const found = validateLicence(form);
    if (Object.keys(found).length) { setErrors(found); go(1); return; }
    setFormError(null);
    inFlight.current = true;
    setSubmitting(true);
    try {
      await driverApplicationService.submit({
        licenseNumber: form.licenseNumber,
        licenseClass: form.licenseClass.trim(),
        licenseExpiry: form.licenseExpiry,
        experienceYears: Number(form.experienceYears),
        note: form.note,
      });
      navigate('/my-driver-application', { replace: true, state: { submitted: true } });
    } catch (err) {
      setFormError(getErrorMessage(err, 'Không gửi được đơn'));
    } finally {
      inFlight.current = false;
      setSubmitting(false);
    }
  };

  const hasPhone = Boolean(user?.phone);

  return (
    <MotionScope>
      <div className="mx-auto max-w-2xl space-y-6 px-4 py-8 sm:py-10">
        <PageHeader back={{ to: '/my-driver-application', label: 'Đơn của tôi' }} title="Đăng ký làm tài xế"
          description="Gửi hồ sơ gia nhập nhà xe. Quản trị viên xét duyệt; vai trò của bạn không thay đổi cho đến khi đơn được duyệt." />

        {checking ? (
          <CardGridSkeleton cards={1} label="Đang kiểm tra đơn" />
        ) : pending ? (
          <FadeIn>
            <div className="rounded-xl border bg-card p-6 text-sm">
              <p>Bạn đã có một đơn đang chờ duyệt (gửi lúc {formatVnDateTime(pending.createdAt)}). Mỗi tài khoản chỉ có một đơn đang chờ.</p>
              <Link to="/my-driver-application" className={cn(buttonVariants(), 'mt-4')}>Xem trạng thái đơn</Link>
            </div>
          </FadeIn>
        ) : (
          <FadeIn className="space-y-6">
            <Stepper steps={STEPS} current={step} />
            <div className="overflow-hidden rounded-xl border bg-card p-5 sm:p-6">
              <StepTransition stepKey={step} direction={direction}>
                {step === 0 && (
                  <div className="space-y-5">
                    <h2 ref={headingRef} tabIndex={-1} className="text-base font-semibold outline-none">Bước 1 · Thông tin cá nhân</h2>
                    <p className="text-sm text-muted-foreground">Lấy từ tài khoản của bạn và gửi kèm đơn.</p>
                    <Review rows={[['Họ và tên', user?.fullName ?? '—'], ['Số điện thoại', user?.phone || '—'], ['Email', user?.email ?? '—']]} />
                    {!hasPhone && (
                      <FormAlert>
                        <span className="inline-flex items-start gap-2"><AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
                          Tài khoản chưa có số điện thoại. <Link to="/profile?tab=contact" className="font-semibold underline">Cập nhật số điện thoại</Link> trước khi gửi đơn.</span>
                      </FormAlert>
                    )}
                    <div className="flex flex-wrap items-center justify-between gap-3 border-t pt-4">
                      <Link to="/profile?tab=personal" className="inline-flex items-center gap-1 text-sm font-medium text-brand-blue hover:underline">
                        <Pencil className="h-3.5 w-3.5" aria-hidden="true" /> Sửa thông tin
                      </Link>
                      <Button onClick={() => go(1)} disabled={!hasPhone} className="gap-1.5">Tiếp tục <ArrowRight className="h-4 w-4" aria-hidden="true" /></Button>
                    </div>
                  </div>
                )}

                {step === 1 && (
                  <form noValidate className="space-y-5" onSubmit={(e) => { e.preventDefault(); nextFromLicence(); }}>
                    <h2 ref={headingRef} tabIndex={-1} className="text-base font-semibold outline-none">Bước 2 · Giấy phép & kinh nghiệm</h2>
                    <div className="grid gap-5 sm:grid-cols-2">
                      <FormField id="da-licenseNumber" label="Số giấy phép lái xe" required error={errors.licenseNumber}>
                        {(c) => <Input {...c} maxLength={50} autoComplete="off" value={form.licenseNumber} onChange={set('licenseNumber')} className="h-10" />}
                      </FormField>
                      <FormField id="da-licenseClass" label="Hạng giấy phép" required error={errors.licenseClass} hint="Ghi đúng như trên giấy phép.">
                        {(c) => <Input {...c} maxLength={10} autoComplete="off" value={form.licenseClass} onChange={set('licenseClass')} className="h-10" />}
                      </FormField>
                      <FormField id="da-licenseExpiry" label="Ngày hết hạn" required error={errors.licenseExpiry}>
                        {(c) => <Input {...c} type="date" min={tomorrow()} value={form.licenseExpiry} onChange={set('licenseExpiry')} className="h-10" />}
                      </FormField>
                      <FormField id="da-experienceYears" label="Số năm kinh nghiệm" required error={errors.experienceYears}>
                        {(c) => <Input {...c} type="number" min={0} max={60} step={1} inputMode="numeric" value={form.experienceYears} onChange={set('experienceYears')} className="h-10" />}
                      </FormField>
                      <FormField id="da-note" label="Ghi chú" className="sm:col-span-2" hint={`${form.note.length}/2000 · Loại xe đã lái, tuyến quen thuộc…`}>
                        {({ error: _e, ...c }) => <Textarea {...c} rows={3} maxLength={2000} value={form.note} onChange={set('note')} />}
                      </FormField>
                    </div>
                    <div className="flex items-center justify-between gap-3 border-t pt-4">
                      <Button type="button" variant="ghost" onClick={() => go(0)} className="gap-1"><ArrowLeft className="h-4 w-4" aria-hidden="true" /> Quay lại</Button>
                      <Button type="submit" className="gap-1.5">Xem lại <ArrowRight className="h-4 w-4" aria-hidden="true" /></Button>
                    </div>
                  </form>
                )}

                {step === 2 && (
                  <div className="space-y-5">
                    <h2 ref={headingRef} tabIndex={-1} className="text-base font-semibold outline-none">Bước 3 · Xác nhận</h2>
                    {formError && <FormAlert>{formError}</FormAlert>}
                    <Review rows={[
                      ['Họ và tên', user?.fullName ?? '—'],
                      ['Số điện thoại', user?.phone || '—'],
                      ['Số giấy phép', <span className="font-mono">{form.licenseNumber.trim().toUpperCase()}</span>],
                      ['Hạng', form.licenseClass.trim().toUpperCase()],
                      ['Hết hạn', formatIsoDate(form.licenseExpiry)],
                      ['Kinh nghiệm', `${form.experienceYears} năm`],
                      ['Ghi chú', form.note.trim() || '—'],
                    ]} />
                    <p className="flex items-start gap-2 rounded-lg bg-sky-50 p-3 text-sm text-sky-900 dark:bg-sky-950/30 dark:text-sky-200">
                      <Info className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
                      Sau khi gửi, đơn ở trạng thái Chờ duyệt. Tài khoản vẫn là Khách hàng cho đến khi quản trị viên duyệt.
                    </p>
                    <div className="flex flex-wrap items-center justify-between gap-3 border-t pt-4">
                      <Button type="button" variant="ghost" onClick={() => go(1)} disabled={submitting} className="gap-1"><Pencil className="h-4 w-4" aria-hidden="true" /> Sửa thông tin</Button>
                      <Button type="button" onClick={() => void submit()} isLoading={submitting} disabled={submitting} className="gap-1.5 bg-brand-blue hover:bg-brand-blue/90">
                        {!submitting && <><Send className="h-4 w-4" aria-hidden="true" /> Gửi đơn</>}
                      </Button>
                    </div>
                  </div>
                )}
              </StepTransition>
            </div>
          </FadeIn>
        )}
      </div>
    </MotionScope>
  );
};

// ---------------------------------------------------------------- /my-driver-application

const STATUS_COPY: Record<string, { title: string; text: string }> = {
  PENDING: { title: 'Đơn đang chờ xét duyệt', text: 'Quản trị viên sẽ xem xét đơn. Vai trò tài khoản vẫn là Khách hàng trong thời gian này.' },
  APPROVED: { title: 'Đơn đã được duyệt', text: 'Tài khoản đã chuyển sang vai trò Tài xế. Nhà xe sẽ kích hoạt hồ sơ tài xế trước khi phân công chuyến.' },
  REJECTED: { title: 'Đơn không được duyệt', text: 'Bạn có thể xem lý do bên dưới và gửi đơn mới khi đã đáp ứng yêu cầu.' },
  CANCELLED: { title: 'Đơn đã hủy', text: 'Bạn có thể gửi đơn mới bất cứ lúc nào.' },
};

export const MyDriverApplicationPage: React.FC = () => {
  const { toast } = useToast();
  const { user, refresh } = useAuth();
  const role = user?.role?.toUpperCase();
  const isCustomer = role === 'CUSTOMER';
  const justSubmitted = Boolean((useLocation().state as { submitted?: boolean } | null)?.submitted);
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

  // A just-approved applicant still holds a CUSTOMER session: re-read the role from the backend.
  useEffect(() => {
    if (isCustomer && items.some((a) => a.status === 'APPROVED')) void refresh();
  }, [isCustomer, items, refresh]);

  const latest = items[0];
  const history = items.slice(1);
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
    <MotionScope>
      <div className="mx-auto max-w-3xl space-y-6 px-4 py-8 sm:py-10">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
          <div>
            <h1 className="text-2xl font-semibold tracking-tight text-foreground">Đơn đăng ký tài xế</h1>
            <p className="mt-1 text-sm text-muted-foreground">
              Trạng thái do quản trị viên cập nhật. Vai trò hiện tại của tài khoản: <span className="font-medium text-foreground">{role === 'DRIVER' ? 'Tài xế' : role === 'CUSTOMER' ? 'Khách hàng' : role}</span>.
            </p>
          </div>
          {isCustomer && !hasPending && !loading && !error && items.length > 0 && (
            <Link to="/driver-application" className={cn(buttonVariants(), 'shrink-0 gap-1.5')}><Plus className="h-4 w-4" aria-hidden="true" /> Gửi đơn mới</Link>
          )}
        </div>

        {justSubmitted && (
          <FormAlert tone="success"><span className="inline-flex items-center gap-2"><CheckCircle2 className="h-4 w-4" aria-hidden="true" />Đã gửi đơn đăng ký tài xế.</span></FormAlert>
        )}

        {loading ? (
          <CardGridSkeleton cards={1} label="Đang tải đơn" />
        ) : error ? (
          <ErrorState message={error} onRetry={() => void load()} />
        ) : !latest ? (
          <EmptyState icon={IdCard} title="Chưa có đơn nào" description="Gửi hồ sơ gia nhập nhà xe với thông tin giấy phép lái xe và kinh nghiệm."
            action={isCustomer ? <Link to="/driver-application" className={cn(buttonVariants())}>Đăng ký làm tài xế</Link> : undefined} />
        ) : (
          <FadeIn className="space-y-6">
            {/* Status card for the latest application */}
            <section aria-labelledby="latest-title" className="rounded-xl border bg-card">
              <div className="flex flex-wrap items-start justify-between gap-3 border-b p-5 sm:p-6">
                <div className="min-w-0">
                  <p className="text-xs font-medium uppercase tracking-wide text-muted-foreground">Đơn gần nhất</p>
                  <h2 id="latest-title" className="mt-1 text-lg font-semibold text-foreground">{(STATUS_COPY[latest.status] ?? STATUS_COPY.CANCELLED).title}</h2>
                  <p className="mt-1 max-w-xl text-sm text-muted-foreground">{(STATUS_COPY[latest.status] ?? STATUS_COPY.CANCELLED).text}</p>
                </div>
                <ApplicationStatusBadge status={latest.status} className="text-sm" />
              </div>
              <div className="grid gap-6 p-5 sm:p-6 md:grid-cols-2">
                <ApplicationTimeline application={latest} />
                <div className="space-y-4">
                  <Review rows={[
                    ['Số giấy phép', <span className="font-mono">{latest.licenseNumber}</span>],
                    ['Hạng', latest.licenseClass],
                    ['Hết hạn', formatIsoDate(latest.licenseExpiry)],
                    ['Kinh nghiệm', `${latest.experienceYears} năm`],
                  ]} />
                  {latest.decisionReason && (
                    <div className={cn('rounded-lg p-3 text-sm', latest.status === 'REJECTED' ? 'bg-rose-50 text-rose-900 dark:bg-rose-950/30 dark:text-rose-200' : 'bg-muted/50')}>
                      <p className="font-medium">{latest.status === 'REJECTED' ? 'Lý do từ chối' : 'Ghi chú của quản trị viên'}</p>
                      <p className="mt-1 whitespace-pre-line">{latest.decisionReason}</p>
                    </div>
                  )}
                </div>
              </div>
              {latest.status === 'PENDING' && isCustomer && (
                <div className="flex justify-end border-t p-4 sm:px-6">
                  <Button variant="outline" size="sm" onClick={() => setCancelTarget(latest)}>Hủy đơn</Button>
                </div>
              )}
            </section>

            {history.length > 0 && (
              <section aria-labelledby="history-title" className="space-y-3">
                <h2 id="history-title" className="text-sm font-semibold text-foreground">Đơn trước đây</h2>
                <ul className="divide-y rounded-xl border bg-card">
                  {history.map((a) => (
                    <li key={a.id} className="flex flex-wrap items-center justify-between gap-2 px-4 py-3 text-sm">
                      <span className="min-w-0">GPLX <span className="font-mono">{a.licenseNumber}</span> · gửi {formatVnDateTime(a.createdAt)}</span>
                      <ApplicationStatusBadge status={a.status} />
                    </li>
                  ))}
                </ul>
              </section>
            )}
          </FadeIn>
        )}

        <Dialog open={Boolean(cancelTarget)} onOpenChange={(open) => { if (!open && !cancelling) setCancelTarget(null); }}>
          <DialogContent className="max-w-sm">
            <DialogHeader>
              <DialogTitle>Hủy đơn đăng ký tài xế?</DialogTitle>
              <DialogDescription>Đơn đã hủy không khôi phục được; bạn có thể gửi đơn mới sau.</DialogDescription>
            </DialogHeader>
            <DialogFooter>
              <Button variant="outline" onClick={() => setCancelTarget(null)} disabled={cancelling}>Giữ đơn</Button>
              <Button variant="destructive" onClick={() => void cancel()} isLoading={cancelling} disabled={cancelling}>{!cancelling && 'Hủy đơn'}</Button>
            </DialogFooter>
          </DialogContent>
        </Dialog>
      </div>
    </MotionScope>
  );
};
