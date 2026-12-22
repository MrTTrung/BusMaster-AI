import React, { useEffect, useRef, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { Bus } from 'lucide-react';
import { Input } from '@/components/ui/input';
import { Button } from '@/components/ui/button';
import { useAuth } from '@/context/AuthContext';
import { ApiError, getErrorMessage } from '@/lib/api-client';
import { PHONE_PATTERN, normalizePhoneInput, passwordProblem, accountService } from '@/services/account';

/**
 * Public customer registration (TASK 21). Every account created here is a
 * CUSTOMER: the form has no role field and the backend refuses one. After
 * registering, the customer is signed in with the same credentials.
 */

type Field = 'fullName' | 'email' | 'phone' | 'password' | 'confirm';
type Form = Record<Field, string>;

const EMPTY: Form = { fullName: '', email: '', phone: '', password: '', confirm: '' };

const validate = (f: Form): Partial<Record<Field, string>> => {
  const e: Partial<Record<Field, string>> = {};
  if (f.fullName.trim().replace(/\s+/g, ' ').length < 2) e.fullName = 'Vui lòng nhập họ tên (ít nhất 2 ký tự)';
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(f.email.trim())) e.email = 'Email không hợp lệ';
  if (!PHONE_PATTERN.test(normalizePhoneInput(f.phone))) e.phone = 'Số điện thoại không hợp lệ (ví dụ 0912345678)';
  const pw = passwordProblem(f.password);
  if (pw) e.password = pw;
  if (!e.password && f.confirm !== f.password) e.confirm = 'Mật khẩu nhập lại không khớp';
  return e;
};

export const RegisterPage: React.FC = () => {
  const [form, setForm] = useState<Form>(EMPTY);
  const [errors, setErrors] = useState<Partial<Record<Field, string>>>({});
  const [formError, setFormError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  // Synchronous guard: two clicks in one tick both see the old state.
  const inFlight = useRef(false);
  const navigate = useNavigate();
  const { login, isAuthenticated } = useAuth();

  useEffect(() => {
    if (isAuthenticated && !submitting) navigate('/profile', { replace: true });
  }, [isAuthenticated, submitting, navigate]);

  const set = (field: Field) => (event: React.ChangeEvent<HTMLInputElement>) => {
    setForm((f) => ({ ...f, [field]: event.target.value }));
    setErrors((e) => ({ ...e, [field]: undefined }));
  };

  const handleSubmit = async (event: React.FormEvent) => {
    event.preventDefault();
    if (inFlight.current) return;
    setFormError(null);
    const found = validate(form);
    setErrors(found);
    if (Object.keys(found).length > 0) return;

    inFlight.current = true;
    setSubmitting(true);
    try {
      await accountService.register(form);
    } catch (err) {
      if (err instanceof ApiError && err.status === 409) {
        const detail = err.message.toLowerCase();
        if (detail.includes('email')) setErrors({ email: err.message });
        else if (detail.includes('điện thoại')) setErrors({ phone: err.message });
        else setFormError(err.message);
      } else if (err instanceof ApiError && err.status === 429) {
        setFormError('Bạn đã đăng ký quá nhiều lần. Vui lòng thử lại sau.');
      } else {
        setFormError(getErrorMessage(err, 'Không tạo được tài khoản. Vui lòng thử lại.'));
      }
      inFlight.current = false;
      setSubmitting(false);
      return;
    }
    try {
      await login(form.email.trim(), form.password);
      navigate('/profile', { replace: true, state: { registered: true } });
    } catch {
      // The account exists; only the automatic sign-in failed.
      navigate('/login', { replace: true });
    } finally {
      inFlight.current = false;
      setSubmitting(false);
    }
  };

  const fieldProps = (field: Field) => ({
    error: Boolean(errors[field]),
    'aria-invalid': Boolean(errors[field]) || undefined,
    'aria-describedby': errors[field] ? `reg-${field}-error` : undefined,
  });
  const FieldError = ({ field }: { field: Field }) =>
    errors[field] ? <p id={`reg-${field}-error`} className="text-xs text-rose-600 dark:text-rose-400">{errors[field]}</p> : null;

  return (
    <div className="min-h-screen flex items-center justify-center bg-background p-6 antialiased">
      <div className="w-full max-w-sm space-y-6">
        <Link to="/" className="flex items-center gap-2 font-bold text-foreground">
          <span className="h-9 w-9 rounded-xl bg-primary flex items-center justify-center text-primary-foreground"><Bus className="h-5 w-5" aria-hidden /></span>
          AI SMART BUS
        </Link>
        <div className="space-y-1">
          <h1 className="text-2xl font-bold tracking-tight text-foreground">Đăng ký tài khoản khách hàng</h1>
          <p className="text-xs text-muted-foreground">Theo dõi yêu cầu đặt xe và đăng ký làm tài xế.</p>
        </div>

        {formError && (
          <div role="alert" className="rounded-md border border-rose-300 bg-rose-50 px-3 py-2 text-xs text-rose-700 dark:border-rose-900 dark:bg-rose-950/30 dark:text-rose-300">
            {formError}
          </div>
        )}

        <form onSubmit={handleSubmit} noValidate className="space-y-4">
          <div className="space-y-1.5">
            <label htmlFor="reg-fullName" className="text-xs font-medium text-foreground">Họ và tên *</label>
            <Input id="reg-fullName" autoComplete="name" maxLength={255} value={form.fullName} onChange={set('fullName')} {...fieldProps('fullName')} />
            <FieldError field="fullName" />
          </div>
          <div className="space-y-1.5">
            <label htmlFor="reg-email" className="text-xs font-medium text-foreground">Email *</label>
            <Input id="reg-email" type="email" autoComplete="email" maxLength={255} value={form.email} onChange={set('email')} {...fieldProps('email')} />
            <FieldError field="email" />
          </div>
          <div className="space-y-1.5">
            <label htmlFor="reg-phone" className="text-xs font-medium text-foreground">Số điện thoại *</label>
            <Input id="reg-phone" type="tel" inputMode="tel" autoComplete="tel" maxLength={20} value={form.phone} onChange={set('phone')} {...fieldProps('phone')} />
            <FieldError field="phone" />
          </div>
          <div className="space-y-1.5">
            <label htmlFor="reg-password" className="text-xs font-medium text-foreground">Mật khẩu * <span className="font-normal text-muted-foreground">(tối thiểu 8 ký tự)</span></label>
            <Input id="reg-password" type="password" autoComplete="new-password" value={form.password} onChange={set('password')} {...fieldProps('password')} />
            <FieldError field="password" />
          </div>
          <div className="space-y-1.5">
            <label htmlFor="reg-confirm" className="text-xs font-medium text-foreground">Nhập lại mật khẩu *</label>
            <Input id="reg-confirm" type="password" autoComplete="new-password" value={form.confirm} onChange={set('confirm')} {...fieldProps('confirm')} />
            <FieldError field="confirm" />
          </div>
          <Button type="submit" className="w-full font-semibold" isLoading={submitting} disabled={submitting}>
            {!submitting && 'Đăng ký'}
          </Button>
        </form>

        <p className="text-center text-xs text-muted-foreground">
          Đã có tài khoản? <Link to="/login" className="font-semibold text-primary hover:underline">Đăng nhập</Link>
        </p>
      </div>
    </div>
  );
};
