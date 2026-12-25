import React, { useEffect, useRef, useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { ArrowRight } from 'lucide-react';
import { AuthShell } from '@/components/auth/AuthShell';
import { Button } from '@/components/ui/button';
import { FormAlert, FormField } from '@/components/ui/form-field';
import { Input } from '@/components/ui/input';
import { PasswordInput } from '@/components/ui/password-input';
import { useAuth } from '@/context/AuthContext';
import { ApiError } from '@/lib/api-client';

// Login errors shown in Vietnamese; other errors keep the backend detail.
const loginErrorMessage = (err: unknown): string => {
  if (err instanceof ApiError) {
    if (err.status === 401) return 'Email hoặc mật khẩu không đúng.';
    if (err.status === 403) return 'Tài khoản đã bị vô hiệu hóa. Vui lòng liên hệ quản trị viên.';
    if (err.status === 429) return 'Bạn đã đăng nhập sai quá nhiều lần. Vui lòng thử lại sau ít phút.';
  }
  return err instanceof Error ? err.message : 'Đăng nhập thất bại';
};

const routeForRole = (role: string): string => {
  const normalized = role.trim().toUpperCase();
  if (normalized === 'ADMIN' || normalized === 'STAFF') return '/admin/dashboard';
  if (normalized === 'DRIVER') return '/driver/trips';
  return '/';
};

const safeDestination = (role: string, redirect: string | null): string => {
  const home = routeForRole(role);
  if (!redirect || !redirect.startsWith('/') || redirect.startsWith('//')) return home;
  // Social pages are open to every role; only these exact shapes are accepted.
  if (/^\/(trips\/[\w-]+|operators?(\/[\w-]+)?|members|notifications|me\/activity)$/.test(redirect)) return redirect;
  const normalized = role.trim().toUpperCase();
  if ((normalized === 'ADMIN' || normalized === 'STAFF') && redirect.startsWith('/admin')) {
    return redirect;
  }
  if (normalized === 'DRIVER' && redirect.startsWith('/driver')) return redirect;
  // Customers return to the booking page or their own bookings (TASK 20).
  if (normalized === 'CUSTOMER' && (redirect === '/book' || redirect === '/my-bookings' || redirect.startsWith('/my-bookings/')
    || redirect === '/profile' || redirect === '/driver-application' || redirect === '/my-driver-application'
    || redirect === '/rides' || redirect.startsWith('/rides?') || redirect === '/my-rides' || redirect === '/my-reviews')) {
    return redirect;
  }
  return home;
};

/**
 * Single sign-in for every role (redesigned TASK 22; same AuthProvider and
 * JWT flow). The API signs in by e-mail. There is no "remember me" (the
 * session lives in sessionStorage) and no password-reset link, because the
 * backend has no reset flow (BUSINESS_DECISION_MATRIX T21-O3).
 */
export const LoginPage: React.FC = () => {
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const inFlight = useRef(false);
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const { login, isAuthenticated, user } = useAuth();
  const redirect = searchParams.get('redirect');

  useEffect(() => {
    if (isAuthenticated && user) {
      navigate(safeDestination(user.role, redirect), { replace: true });
    }
  }, [isAuthenticated, user, navigate, redirect]);

  const handleLogin = async (e: React.FormEvent) => {
    e.preventDefault();
    if (inFlight.current) return;
    setError(null);
    inFlight.current = true;
    setSubmitting(true);

    try {
      const authenticatedUser = await login(email, password);
      navigate(safeDestination(authenticatedUser.role, redirect), { replace: true });
    } catch (err) {
      setError(loginErrorMessage(err));
    } finally {
      inFlight.current = false;
      setSubmitting(false);
    }
  };

  return (
    <AuthShell
      title="Đăng nhập"
      description="Dành cho khách hàng, tài xế và nhân viên nhà xe."
      footer={
        <div className="space-y-2">
          <p>Chưa có tài khoản? <Link to="/register" className="font-semibold text-brand-blue hover:underline">Đăng ký khách hàng</Link></p>
          <p className="text-xs">
            <Link to="/" className="hover:underline">Về trang chủ</Link>
            <span aria-hidden="true"> · </span>
            <Link to="/lookup" className="hover:underline">Tra cứu đơn</Link>
          </p>
        </div>
      }
    >
      <form onSubmit={handleLogin} className="space-y-4">
        {error && <FormAlert>{error}</FormAlert>}
        <FormField id="f-login-1" label="Email">
          {(c) => (
            <Input {...c} error={Boolean(error)} type="email" required autoComplete="username" inputMode="email"
              value={email} onChange={(e) => setEmail(e.target.value)} placeholder="ten@email.com" className="h-11" />
          )}
        </FormField>
        <FormField id="f-login-2" label="Mật khẩu" hint="Quên mật khẩu? Vui lòng liên hệ nhà xe để được hỗ trợ.">
          {(c) => (
            <PasswordInput {...c} error={Boolean(error)} required autoComplete="current-password"
              value={password} onChange={(e) => setPassword(e.target.value)} className="h-11" />
          )}
        </FormField>
        <Button type="submit" className="h-11 w-full bg-brand-blue font-semibold hover:bg-brand-blue/90" isLoading={submitting} disabled={submitting}>
          {!submitting && <>Đăng nhập <ArrowRight className="ml-1.5 h-4 w-4" aria-hidden="true" /></>}
        </Button>
      </form>
    </AuthShell>
  );
};
