import React, { useEffect, useRef, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { ArrowRight } from 'lucide-react';
import { AuthShell } from '@/components/auth/AuthShell';
import { Button } from '@/components/ui/button';
import { FormAlert, FormField } from '@/components/ui/form-field';
import { Input } from '@/components/ui/input';
import { PasswordInput, PasswordStrength } from '@/components/ui/password-input';
import { useAuth } from '@/context/AuthContext';
import { ApiError, getErrorMessage } from '@/lib/api-client';
import { PHONE_PATTERN, accountService, normalizePhoneInput, passwordProblem } from '@/services/account';

/**
 * Public customer registration (TASK 21, redesigned TASK 22). Every account
 * created here is a CUSTOMER: the form has no role field and the backend
 * refuses one. After registering, the customer is signed in with the same
 * credentials and taken to /profile, which confirms the result.
 */

type Field = 'fullName' | 'email' | 'phone' | 'password' | 'confirm';
type Form = Record<Field, string>;
type Errors = Partial<Record<Field, string>>;

const EMPTY: Form = { fullName: '', email: '', phone: '', password: '', confirm: '' };

const checkField = (field: Field, f: Form): string | undefined => {
  switch (field) {
    case 'fullName':
      return f.fullName.trim().replace(/\s+/g, ' ').length < 2 ? 'Vui lòng nhập họ tên (ít nhất 2 ký tự)' : undefined;
    case 'email':
      return /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(f.email.trim()) ? undefined : 'Email không hợp lệ';
    case 'phone':
      return PHONE_PATTERN.test(normalizePhoneInput(f.phone)) ? undefined : 'Số điện thoại không hợp lệ (ví dụ 0912345678)';
    case 'password':
      return passwordProblem(f.password) ?? undefined;
    case 'confirm':
      return f.confirm !== f.password ? 'Mật khẩu nhập lại không khớp' : undefined;
  }
};
const FIELDS: Field[] = ['fullName', 'email', 'phone', 'password', 'confirm'];

export const RegisterPage: React.FC = () => {
  const [form, setForm] = useState<Form>(EMPTY);
  const [errors, setErrors] = useState<Errors>({});
  const [touched, setTouched] = useState<Partial<Record<Field, boolean>>>({});
  const [formError, setFormError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  // Synchronous guard: two clicks in one tick both see the old state.
  const inFlight = useRef(false);
  const navigate = useNavigate();
  const { login, isAuthenticated } = useAuth();

  useEffect(() => {
    if (isAuthenticated && !submitting) navigate('/profile', { replace: true });
  }, [isAuthenticated, submitting, navigate]);

  const update = (field: Field) => (event: React.ChangeEvent<HTMLInputElement>) => {
    const next = { ...form, [field]: event.target.value };
    setForm(next);
    // Live validation once a field has been left (or after a submit attempt).
    if (touched[field]) setErrors((e) => ({ ...e, [field]: checkField(field, next) }));
    if (field === 'password' && touched.confirm) setErrors((e) => ({ ...e, confirm: checkField('confirm', next) }));
  };
  const blur = (field: Field) => () => {
    setTouched((t) => ({ ...t, [field]: true }));
    setErrors((e) => ({ ...e, [field]: checkField(field, form) }));
  };

  const handleSubmit = async (event: React.FormEvent) => {
    event.preventDefault();
    if (inFlight.current) return;
    setFormError(null);
    const found: Errors = {};
    FIELDS.forEach((f) => { const m = checkField(f, form); if (m) found[f] = m; });
    setErrors(found);
    setTouched({ fullName: true, email: true, phone: true, password: true, confirm: true });
    if (Object.keys(found).length > 0) {
      document.getElementById(`reg-${Object.keys(found)[0]}`)?.focus();
      return;
    }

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

  return (
    <AuthShell
      title="Tạo tài khoản khách hàng"
      description="Dùng để gửi và theo dõi yêu cầu thuê xe, hoặc đăng ký làm tài xế."
      footer={<>Đã có tài khoản? <Link to="/login" className="font-semibold text-brand-blue hover:underline">Đăng nhập</Link></>}
    >
      <form onSubmit={handleSubmit} noValidate className="space-y-4">
        {formError && <FormAlert>{formError}</FormAlert>}
        <FormField id="reg-fullName" label="Họ và tên" required error={errors.fullName}>
          {(c) => <Input {...c} autoComplete="name" maxLength={255} value={form.fullName} onChange={update('fullName')} onBlur={blur('fullName')} className="h-11" />}
        </FormField>
        <FormField id="reg-email" label="Email" required error={errors.email} hint="Dùng để đăng nhập.">
          {(c) => <Input {...c} type="email" autoComplete="email" inputMode="email" maxLength={255} value={form.email} onChange={update('email')} onBlur={blur('email')} className="h-11" />}
        </FormField>
        <FormField id="reg-phone" label="Số điện thoại" required error={errors.phone} hint="Mỗi số điện thoại chỉ dùng cho một tài khoản.">
          {(c) => <Input {...c} type="tel" inputMode="tel" autoComplete="tel" maxLength={20} placeholder="0912345678" value={form.phone} onChange={update('phone')} onBlur={blur('phone')} className="h-11" />}
        </FormField>
        <FormField id="reg-password" label="Mật khẩu" required error={errors.password} hint="Tối thiểu 8 ký tự.">
          {(c) => (
            <div className="space-y-2">
              <PasswordInput {...c} autoComplete="new-password" value={form.password} onChange={update('password')} onBlur={blur('password')} className="h-11" />
              <PasswordStrength value={form.password} />
            </div>
          )}
        </FormField>
        <FormField id="reg-confirm" label="Nhập lại mật khẩu" required error={errors.confirm}>
          {(c) => <PasswordInput {...c} autoComplete="new-password" value={form.confirm} onChange={update('confirm')} onBlur={blur('confirm')} className="h-11" />}
        </FormField>
        <Button type="submit" className="h-11 w-full bg-brand-blue font-semibold hover:bg-brand-blue/90" isLoading={submitting} disabled={submitting}>
          {!submitting && <>Tạo tài khoản <ArrowRight className="ml-1.5 h-4 w-4" aria-hidden="true" /></>}
        </Button>
      </form>
    </AuthShell>
  );
};
