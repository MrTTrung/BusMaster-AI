import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Link, useLocation, useSearchParams } from 'react-router-dom';
import { ArrowRight, CheckCircle2, IdCard, KeyRound, Phone, UserRound } from 'lucide-react';
import * as TabsPrimitive from '@radix-ui/react-tabs';
import { Button, buttonVariants } from '@/components/ui/button';
import { ErrorState } from '@/components/ui/error-state';
import { FormAlert, FormField } from '@/components/ui/form-field';
import { Input } from '@/components/ui/input';
import { PasswordInput, PasswordStrength } from '@/components/ui/password-input';
import { CardGridSkeleton, Skeleton } from '@/components/ui/skeleton';
import { useToast } from '@/components/ui/toast';
import { ApplicationStatusBadge, ApplicationTimeline } from '@/components/domain/driver-application';
import { FadeIn, MotionScope, SwapFade } from '@/components/motion/motion';
import { useAuth } from '@/context/AuthContext';
import { getErrorMessage } from '@/lib/api-client';
import { useMediaQuery } from '@/lib/use-media-query';
import { cn } from '@/lib/utils';
import { formatVnDateTime } from '@/services/ai';
import { ROLE_LABELS } from '@/services/users';
import { PHONE_PATTERN, accountService, normalizePhoneInput, passwordProblem, type MyProfile } from '@/services/account';
import { driverApplicationService, type DriverApplication } from '@/services/driver-applications';

/**
 * Own account (TASK 21, redesigned TASK 22). Sections are synced to `?tab=`.
 * A CUSTOMER edits name and phone; e-mail and role are read-only for everyone
 * (the role is managed by the company and is never offered as a choice).
 */

type TabKey = 'personal' | 'contact' | 'security' | 'membership';
const TAB_META: Record<TabKey, { label: string; icon: React.ComponentType<{ className?: string }> }> = {
  personal: { label: 'Thông tin cá nhân', icon: UserRound },
  contact: { label: 'Thông tin liên hệ', icon: Phone },
  security: { label: 'Bảo mật', icon: KeyRound },
  membership: { label: 'Gia nhập nhà xe', icon: IdCard },
};

const initials = (name: string) =>
  name.trim().split(/\s+/).filter(Boolean).slice(-2).map((w) => w[0]?.toUpperCase()).join('') || '?';

const Section: React.FC<{ title: string; description?: string; children: React.ReactNode }> = ({ title, description, children }) => (
  <section className="rounded-xl border bg-card p-5 sm:p-6">
    <header className="mb-5">
      <h2 className="text-base font-semibold text-foreground">{title}</h2>
      {description && <p className="mt-0.5 text-sm text-muted-foreground">{description}</p>}
    </header>
    {children}
  </section>
);

export const ProfilePage: React.FC = () => {
  const { user, refresh } = useAuth();
  const role = user?.role?.toUpperCase() ?? '';
  const isCustomer = role === 'CUSTOMER';
  const justRegistered = Boolean((useLocation().state as { registered?: boolean } | null)?.registered);
  const [params, setParams] = useSearchParams();
  const wide = useMediaQuery('(min-width: 1024px)');

  const tabs: TabKey[] = isCustomer ? ['personal', 'contact', 'security', 'membership']
    : role === 'DRIVER' ? ['personal', 'security', 'membership'] : ['personal', 'security'];
  const requested = params.get('tab') as TabKey | null;
  const tab: TabKey = requested && tabs.includes(requested) ? requested : 'personal';
  // Keep the active tab visible in the horizontally scrolling list on phones.
  const tabListRef = useRef<HTMLDivElement>(null);
  useEffect(() => {
    tabListRef.current?.querySelector<HTMLElement>('[data-state=active]')?.scrollIntoView({ block: 'nearest', inline: 'nearest' });
  }, [tab]);
  const setTab = (next: string) => setParams((p) => { const n = new URLSearchParams(p); n.set('tab', next); return n; }, { replace: true });

  // Customers: the editable profile from /customers/me.
  const [profile, setProfile] = useState<MyProfile | null>(null);
  const [loading, setLoading] = useState(isCustomer);
  const [loadError, setLoadError] = useState<string | null>(null);
  const load = useCallback(async () => {
    if (!isCustomer) return;
    setLoading(true);
    setLoadError(null);
    try {
      setProfile(await accountService.getMyProfile());
    } catch (err) {
      setLoadError(getErrorMessage(err, 'Không tải được hồ sơ.'));
    } finally {
      setLoading(false);
    }
  }, [isCustomer]);
  useEffect(() => { void load(); }, [load]);

  const onSaved = async (updated: MyProfile) => { setProfile(updated); await refresh(); };
  const displayName = profile?.fullName ?? user?.fullName ?? '';

  return (
    <MotionScope>
      <div className="mx-auto max-w-5xl space-y-6 px-4 py-8 sm:py-10">
        {justRegistered && (
          <FormAlert tone="success">
            <span className="inline-flex items-center gap-2"><CheckCircle2 className="h-4 w-4" aria-hidden="true" />Đăng ký thành công. Quý khách đã được đăng nhập.</span>
          </FormAlert>
        )}

        {/* Identity header */}
        <FadeIn>
          <div className="flex flex-col gap-4 rounded-xl border bg-card p-5 sm:flex-row sm:items-center sm:p-6">
            <div aria-hidden="true" className="flex h-14 w-14 shrink-0 items-center justify-center rounded-full bg-brand-navy text-lg font-semibold text-white">
              {initials(displayName)}
            </div>
            <div className="min-w-0 flex-1">
              {loading ? <Skeleton className="h-6 w-48" /> : <h1 className="truncate text-xl font-semibold text-foreground">{displayName}</h1>}
              <p className="truncate text-sm text-muted-foreground">{user?.email}</p>
            </div>
            <dl className="flex flex-wrap gap-x-6 gap-y-2 text-sm">
              <div><dt className="text-xs text-muted-foreground">Vai trò</dt><dd className="font-medium">{ROLE_LABELS[role] ?? role}</dd></div>
              <div><dt className="text-xs text-muted-foreground">Trạng thái</dt>
                <dd className="inline-flex items-center gap-1.5 font-medium"><span className={cn('h-2 w-2 rounded-full', user?.isActive ? 'bg-emerald-500' : 'bg-rose-500')} aria-hidden="true" />{user?.isActive ? 'Đang hoạt động' : 'Đã khóa'}</dd></div>
              {user?.createdAt && <div><dt className="text-xs text-muted-foreground">Thành viên từ</dt><dd className="font-medium">{new Date(user.createdAt).toLocaleDateString('vi-VN')}</dd></div>}
            </dl>
          </div>
        </FadeIn>

        <TabsPrimitive.Root value={tab} onValueChange={setTab} orientation={wide ? 'vertical' : 'horizontal'} className="grid gap-6 lg:grid-cols-[220px_minmax(0,1fr)]">
          <TabsPrimitive.List ref={tabListRef} aria-label="Mục tài khoản" className="-mx-4 flex gap-1 overflow-x-auto px-4 pb-1 lg:mx-0 lg:flex-col lg:overflow-visible lg:px-0">
            {tabs.map((key) => {
              const { label, icon: Icon } = TAB_META[key];
              return (
                <TabsPrimitive.Trigger key={key} value={key}
                  className="inline-flex shrink-0 items-center gap-2 whitespace-nowrap rounded-lg px-3 py-2 text-sm font-medium text-muted-foreground transition-colors hover:bg-muted hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring data-[state=active]:bg-brand-navy data-[state=active]:text-white">
                  <Icon className="h-4 w-4" aria-hidden="true" />{label}
                </TabsPrimitive.Trigger>
              );
            })}
          </TabsPrimitive.List>

          <div className="min-w-0">
            {isCustomer && loading ? (
              <CardGridSkeleton cards={1} label="Đang tải hồ sơ" />
            ) : isCustomer && (loadError || !profile) ? (
              <ErrorState message={loadError ?? 'Không tải được hồ sơ.'} onRetry={() => void load()} />
            ) : (
              <SwapFade swapKey={tab}>
                <TabsPrimitive.Content value="personal" className="focus-visible:outline-none">
                  {isCustomer && profile ? <PersonalForm profile={profile} onSaved={onSaved} /> : (
                    <Section title="Thông tin cá nhân" description="Thông tin tài khoản nội bộ do quản trị viên cập nhật.">
                      <dl className="grid gap-x-6 gap-y-3 text-sm sm:grid-cols-[160px_1fr]">
                        <dt className="text-muted-foreground">Họ tên</dt><dd>{user?.fullName}</dd>
                        <dt className="text-muted-foreground">Email</dt><dd className="break-all">{user?.email}</dd>
                        <dt className="text-muted-foreground">Điện thoại</dt><dd>{user?.phone || '—'}</dd>
                      </dl>
                    </Section>
                  )}
                </TabsPrimitive.Content>
                {isCustomer && profile && (
                  <TabsPrimitive.Content value="contact" className="focus-visible:outline-none">
                    <ContactForm profile={profile} onSaved={onSaved} />
                  </TabsPrimitive.Content>
                )}
                <TabsPrimitive.Content value="security" className="focus-visible:outline-none">
                  <ChangePasswordForm />
                </TabsPrimitive.Content>
                {tabs.includes('membership') && (
                  <TabsPrimitive.Content value="membership" className="focus-visible:outline-none">
                    <MembershipSummary isCustomer={isCustomer} />
                  </TabsPrimitive.Content>
                )}
              </SwapFade>
            )}
          </div>
        </TabsPrimitive.Root>
      </div>
    </MotionScope>
  );
};

// ---------------------------------------------------------------- sections

/** Shared save logic for the two customer forms: one field each, synchronous double-submit guard. */
function useProfileSave(onSaved: (p: MyProfile) => Promise<void>) {
  const { toast } = useToast();
  const [saving, setSaving] = useState(false);
  const inFlight = useRef(false);
  const save = async (changes: { fullName?: string; phone?: string }, onFieldError: (m: string) => void) => {
    if (inFlight.current) return;
    inFlight.current = true;
    setSaving(true);
    try {
      const updated = await accountService.updateMyProfile(changes);
      toast('success', 'Đã lưu hồ sơ');
      await onSaved(updated);
    } catch (err) {
      const message = getErrorMessage(err, 'Không lưu được hồ sơ');
      if (err && /điện thoại|họ tên|full_name|phone/i.test(message)) onFieldError(message);
      else toast('error', message);
    } finally {
      inFlight.current = false;
      setSaving(false);
    }
  };
  return { saving, save };
}

const PersonalForm: React.FC<{ profile: MyProfile; onSaved: (p: MyProfile) => Promise<void> }> = ({ profile, onSaved }) => {
  const [fullName, setFullName] = useState(profile.fullName);
  const [error, setError] = useState<string | null>(null);
  const { saving, save } = useProfileSave(onSaved);
  useEffect(() => { setFullName(profile.fullName); }, [profile.fullName]);
  const cleaned = fullName.trim().replace(/\s+/g, ' ');
  const dirty = cleaned !== profile.fullName;

  const submit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!dirty) return;
    if (cleaned.length < 2) { setError('Họ tên tối thiểu 2 ký tự'); return; }
    void save({ fullName }, setError);
  };

  return (
    <Section title="Thông tin cá nhân" description="Tên hiển thị trên yêu cầu đặt xe và đơn đăng ký tài xế.">
      <form onSubmit={submit} noValidate className="space-y-5">
        <FormField id="pf-name" label="Họ và tên" error={error}>
          {(c) => <Input {...c} autoComplete="name" maxLength={255} value={fullName} className="h-10 max-w-md"
            onChange={(e) => { setFullName(e.target.value); setError(null); }} />}
        </FormField>
        <dl className="grid gap-x-6 gap-y-2 text-sm sm:grid-cols-[160px_1fr]">
          <dt className="text-muted-foreground">Vai trò</dt><dd>Khách hàng <span className="text-xs text-muted-foreground">(do nhà xe quản lý)</span></dd>
          <dt className="text-muted-foreground">Ngày tạo tài khoản</dt><dd>{formatVnDateTime(profile.createdAt)}</dd>
        </dl>
        <div className="flex justify-end border-t pt-4">
          <Button type="submit" isLoading={saving} disabled={saving || !dirty}>{!saving && 'Lưu thay đổi'}</Button>
        </div>
      </form>
    </Section>
  );
};

const ContactForm: React.FC<{ profile: MyProfile; onSaved: (p: MyProfile) => Promise<void> }> = ({ profile, onSaved }) => {
  const [phone, setPhone] = useState(profile.phone ?? '');
  const [error, setError] = useState<string | null>(null);
  const { saving, save } = useProfileSave(onSaved);
  useEffect(() => { setPhone(profile.phone ?? ''); }, [profile.phone]);
  const dirty = normalizePhoneInput(phone) !== (profile.phone ?? '');

  const submit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!dirty) return;
    if (!PHONE_PATTERN.test(normalizePhoneInput(phone))) { setError('Số điện thoại không hợp lệ (ví dụ 0912345678)'); return; }
    void save({ phone }, setError);
  };

  return (
    <Section title="Thông tin liên hệ" description="Nhà xe dùng số điện thoại để xác nhận yêu cầu đặt xe.">
      <form onSubmit={submit} noValidate className="space-y-5">
        <div className="grid gap-5 sm:grid-cols-2">
          <FormField id="pf-phone" label="Số điện thoại" error={error} hint="Mỗi số chỉ dùng cho một tài khoản.">
            {(c) => <Input {...c} type="tel" inputMode="tel" autoComplete="tel" maxLength={20} value={phone} className="h-10"
              onChange={(e) => { setPhone(e.target.value); setError(null); }} />}
          </FormField>
          <FormField id="pf-email" label="Email" hint="Email là tên đăng nhập, không đổi được.">
            {(c) => <Input {...c} value={profile.email} readOnly disabled className="h-10" />}
          </FormField>
        </div>
        <div className="flex justify-end border-t pt-4">
          <Button type="submit" isLoading={saving} disabled={saving || !dirty}>{!saving && 'Lưu thay đổi'}</Button>
        </div>
      </form>
    </Section>
  );
};

const ChangePasswordForm: React.FC = () => {
  const { toast } = useToast();
  const [current, setCurrent] = useState('');
  const [next, setNext] = useState('');
  const [confirm, setConfirm] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const inFlight = useRef(false);

  const submit = async (event: React.FormEvent) => {
    event.preventDefault();
    if (inFlight.current) return;
    if (!current) return setError('Vui lòng nhập mật khẩu hiện tại');
    const problem = passwordProblem(next);
    if (problem) return setError(problem);
    if (next !== confirm) return setError('Mật khẩu nhập lại không khớp');
    if (next === current) return setError('Mật khẩu mới phải khác mật khẩu hiện tại');
    setError(null);
    inFlight.current = true;
    setSaving(true);
    try {
      await accountService.changePassword(current, next);
      setCurrent(''); setNext(''); setConfirm('');
      toast('success', 'Đã đổi mật khẩu');
    } catch (err) {
      setError(getErrorMessage(err, 'Không đổi được mật khẩu'));
    } finally {
      inFlight.current = false;
      setSaving(false);
    }
  };

  return (
    <Section title="Đổi mật khẩu" description="Cần mật khẩu hiện tại. Mật khẩu mới tối thiểu 8 ký tự.">
      <form onSubmit={submit} noValidate className="max-w-md space-y-4">
        {error && <FormAlert>{error}</FormAlert>}
        <FormField id="pw-current" label="Mật khẩu hiện tại">
          {(c) => <PasswordInput {...c} autoComplete="current-password" value={current} onChange={(e) => setCurrent(e.target.value)} className="h-10" />}
        </FormField>
        <FormField id="pw-new" label="Mật khẩu mới">
          {(c) => (
            <div className="space-y-2">
              <PasswordInput {...c} autoComplete="new-password" value={next} onChange={(e) => setNext(e.target.value)} className="h-10" />
              <PasswordStrength value={next} />
            </div>
          )}
        </FormField>
        <FormField id="pw-confirm" label="Nhập lại mật khẩu mới">
          {(c) => <PasswordInput {...c} autoComplete="new-password" value={confirm} onChange={(e) => setConfirm(e.target.value)} className="h-10" />}
        </FormField>
        <div className="flex justify-end border-t pt-4">
          <Button type="submit" isLoading={saving} disabled={saving}>{!saving && 'Đổi mật khẩu'}</Button>
        </div>
      </form>
    </Section>
  );
};

const MembershipSummary: React.FC<{ isCustomer: boolean }> = ({ isCustomer }) => {
  const [latest, setLatest] = useState<DriverApplication | null | undefined>(undefined);
  const [error, setError] = useState<string | null>(null);
  const load = useCallback(async () => {
    setError(null);
    setLatest(undefined);
    try {
      const items = await driverApplicationService.listMine();
      setLatest(items[0] ?? null);
    } catch (err) {
      setError(getErrorMessage(err, 'Không tải được đơn.'));
    }
  }, []);
  useEffect(() => { void load(); }, [load]);

  if (error) return <ErrorState message={error} onRetry={() => void load()} />;
  if (latest === undefined) return <CardGridSkeleton cards={1} label="Đang tải đơn" />;

  return (
    <Section title="Gia nhập nhà xe" description="Đăng ký làm tài xế của nhà xe. Quản trị viên xét duyệt từng đơn.">
      {latest ? (
        <div className="space-y-5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <p className="text-sm">Đơn gần nhất · GPLX <span className="font-mono">{latest.licenseNumber}</span></p>
            <ApplicationStatusBadge status={latest.status} />
          </div>
          <ApplicationTimeline application={latest} />
          <div className="flex flex-wrap justify-end gap-2 border-t pt-4">
            <Link to="/my-driver-application" className={cn(buttonVariants({ variant: 'outline' }))}>Xem chi tiết</Link>
            {isCustomer && latest.status !== 'PENDING' && (
              <Link to="/driver-application" className={cn(buttonVariants(), 'gap-1.5')}>Gửi đơn mới <ArrowRight className="h-4 w-4" aria-hidden="true" /></Link>
            )}
          </div>
        </div>
      ) : isCustomer ? (
        <div className="flex flex-col items-start gap-4 sm:flex-row sm:items-center sm:justify-between">
          <p className="text-sm text-muted-foreground">Bạn chưa gửi đơn nào. Đơn gồm thông tin giấy phép lái xe và kinh nghiệm; không cần tải giấy tờ.</p>
          <Link to="/driver-application" className={cn(buttonVariants(), 'shrink-0 gap-1.5')}>Đăng ký làm tài xế <ArrowRight className="h-4 w-4" aria-hidden="true" /></Link>
        </div>
      ) : (
        <p className="text-sm text-muted-foreground">Tài khoản này không có đơn đăng ký tài xế.</p>
      )}
    </Section>
  );
};
