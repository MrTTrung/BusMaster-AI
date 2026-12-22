import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Link, useLocation } from 'react-router-dom';
import { CheckCircle2, IdCard } from 'lucide-react';
import { Button, buttonVariants } from '@/components/ui/button';
import { Card, CardContent } from '@/components/ui/card';
import { Input } from '@/components/ui/input';
import { ErrorState } from '@/components/ui/error-state';
import { CardGridSkeleton } from '@/components/ui/skeleton';
import { useToast } from '@/components/ui/toast';
import { useAuth } from '@/context/AuthContext';
import { getErrorMessage } from '@/lib/api-client';
import { cn } from '@/lib/utils';
import { ROLE_LABELS } from '@/services/users';
import {
  PHONE_PATTERN,
  accountService,
  normalizePhoneInput,
  passwordProblem,
  type MyProfile,
} from '@/services/account';

/**
 * Own account (TASK 21). A CUSTOMER edits name and phone; e-mail and role
 * are read-only here for everyone. Every role can change its password.
 */
export const ProfilePage: React.FC = () => {
  const { user, refresh } = useAuth();
  const isCustomer = user?.role?.toUpperCase() === 'CUSTOMER';
  const justRegistered = Boolean((useLocation().state as { registered?: boolean } | null)?.registered);

  return (
    <div className="max-w-2xl mx-auto py-10 px-4 space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-foreground">Tài khoản của tôi</h1>
        <p className="text-sm text-muted-foreground">Thông tin đăng nhập và hồ sơ liên hệ.</p>
      </div>
      {justRegistered && (
        <div role="status" className="flex items-start gap-2 rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-sm text-emerald-800 dark:border-emerald-900 dark:bg-emerald-950/30 dark:text-emerald-300">
          <CheckCircle2 className="h-4 w-4 mt-0.5 shrink-0" aria-hidden />
          Đăng ký thành công. Quý khách đã được đăng nhập.
        </div>
      )}
      {isCustomer ? <CustomerProfileCard onSaved={refresh} /> : user && (
        <Card>
          <CardContent className="p-6">
            <dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-2.5 text-sm">
              <dt className="text-muted-foreground">Họ tên</dt><dd>{user.fullName}</dd>
              <dt className="text-muted-foreground">Email</dt><dd className="break-all">{user.email}</dd>
              <dt className="text-muted-foreground">Điện thoại</dt><dd>{user.phone || '—'}</dd>
              <dt className="text-muted-foreground">Vai trò</dt><dd>{ROLE_LABELS[user.role] ?? user.role}</dd>
            </dl>
            <p className="mt-4 text-xs text-muted-foreground">Thông tin tài khoản nội bộ do quản trị viên cập nhật.</p>
          </CardContent>
        </Card>
      )}
      {user?.role?.toUpperCase() === 'DRIVER' && (
        <Link to="/my-driver-application" className={cn(buttonVariants({ variant: 'outline' }), 'gap-1.5')}>
          <IdCard className="h-4 w-4" aria-hidden /> Xem đơn đăng ký tài xế
        </Link>
      )}
      <ChangePasswordCard />
    </div>
  );
};

const CustomerProfileCard: React.FC<{ onSaved: () => Promise<void> }> = ({ onSaved }) => {
  const { toast } = useToast();
  const [profile, setProfile] = useState<MyProfile | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [fullName, setFullName] = useState('');
  const [phone, setPhone] = useState('');
  const [errors, setErrors] = useState<{ fullName?: string; phone?: string }>({});
  const [saving, setSaving] = useState(false);
  const inFlight = useRef(false);

  const load = useCallback(async () => {
    setLoading(true);
    setLoadError(null);
    try {
      const p = await accountService.getMyProfile();
      setProfile(p);
      setFullName(p.fullName);
      setPhone(p.phone ?? '');
    } catch (err) {
      setLoadError(getErrorMessage(err, 'Không tải được hồ sơ.'));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { void load(); }, [load]);

  if (loading) return <CardGridSkeleton cards={1} label="Đang tải hồ sơ" />;
  if (loadError || !profile) return <ErrorState message={loadError ?? 'Không tải được hồ sơ.'} onRetry={() => void load()} />;

  const changes: { fullName?: string; phone?: string } = {};
  if (fullName.trim().replace(/\s+/g, ' ') !== profile.fullName) changes.fullName = fullName;
  if (normalizePhoneInput(phone) !== (profile.phone ?? '')) changes.phone = phone;
  const dirty = Object.keys(changes).length > 0;

  const save = async (event: React.FormEvent) => {
    event.preventDefault();
    if (inFlight.current || !dirty) return;
    const found: typeof errors = {};
    if (fullName.trim().replace(/\s+/g, ' ').length < 2) found.fullName = 'Họ tên tối thiểu 2 ký tự';
    if (!PHONE_PATTERN.test(normalizePhoneInput(phone))) found.phone = 'Số điện thoại không hợp lệ';
    setErrors(found);
    if (Object.keys(found).length) return;
    inFlight.current = true;
    setSaving(true);
    try {
      const updated = await accountService.updateMyProfile(changes);
      setProfile(updated);
      setFullName(updated.fullName);
      setPhone(updated.phone ?? '');
      toast('success', 'Đã lưu hồ sơ');
      await onSaved();
    } catch (err) {
      const message = getErrorMessage(err, 'Không lưu được hồ sơ');
      if (message.toLowerCase().includes('điện thoại')) setErrors({ phone: message });
      else toast('error', message);
    } finally {
      inFlight.current = false;
      setSaving(false);
    }
  };

  return (
    <Card>
      <CardContent className="p-6">
        <form onSubmit={save} noValidate className="space-y-4">
          <div className="grid gap-4 sm:grid-cols-2">
            <div className="space-y-1.5 sm:col-span-2">
              <label htmlFor="pf-name" className="text-xs font-medium">Họ và tên</label>
              <Input id="pf-name" autoComplete="name" maxLength={255} value={fullName} error={Boolean(errors.fullName)}
                onChange={(e) => { setFullName(e.target.value); setErrors((x) => ({ ...x, fullName: undefined })); }} />
              {errors.fullName && <p className="text-xs text-rose-600">{errors.fullName}</p>}
            </div>
            <div className="space-y-1.5">
              <label htmlFor="pf-phone" className="text-xs font-medium">Số điện thoại</label>
              <Input id="pf-phone" type="tel" inputMode="tel" autoComplete="tel" maxLength={20} value={phone} error={Boolean(errors.phone)}
                onChange={(e) => { setPhone(e.target.value); setErrors((x) => ({ ...x, phone: undefined })); }} />
              {errors.phone && <p className="text-xs text-rose-600">{errors.phone}</p>}
            </div>
            <div className="space-y-1.5">
              <label htmlFor="pf-email" className="text-xs font-medium">Email (không đổi được)</label>
              <Input id="pf-email" value={profile.email} readOnly disabled />
            </div>
          </div>
          <div className="flex flex-wrap items-center justify-between gap-3">
            <Link to="/my-driver-application" className="text-sm font-medium text-primary hover:underline">
              Đăng ký làm tài xế
            </Link>
            <Button type="submit" isLoading={saving} disabled={saving || !dirty}>{!saving && 'Lưu thay đổi'}</Button>
          </div>
        </form>
      </CardContent>
    </Card>
  );
};

const ChangePasswordCard: React.FC = () => {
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
    <Card>
      <CardContent className="p-6">
        <h2 className="text-base font-semibold mb-4">Đổi mật khẩu</h2>
        <form onSubmit={submit} noValidate className="space-y-3">
          {error && <p role="alert" className="rounded-md border border-rose-300 bg-rose-50 px-3 py-2 text-xs text-rose-700 dark:border-rose-900 dark:bg-rose-950/30 dark:text-rose-300">{error}</p>}
          <div className="grid gap-3 sm:grid-cols-3">
            <div className="space-y-1.5">
              <label htmlFor="pw-current" className="text-xs font-medium">Mật khẩu hiện tại</label>
              <Input id="pw-current" type="password" autoComplete="current-password" value={current} onChange={(e) => setCurrent(e.target.value)} />
            </div>
            <div className="space-y-1.5">
              <label htmlFor="pw-new" className="text-xs font-medium">Mật khẩu mới</label>
              <Input id="pw-new" type="password" autoComplete="new-password" value={next} onChange={(e) => setNext(e.target.value)} />
            </div>
            <div className="space-y-1.5">
              <label htmlFor="pw-confirm" className="text-xs font-medium">Nhập lại</label>
              <Input id="pw-confirm" type="password" autoComplete="new-password" value={confirm} onChange={(e) => setConfirm(e.target.value)} />
            </div>
          </div>
          <div className="flex justify-end">
            <Button type="submit" variant="outline" isLoading={saving} disabled={saving}>{!saving && 'Đổi mật khẩu'}</Button>
          </div>
        </form>
      </CardContent>
    </Card>
  );
};
