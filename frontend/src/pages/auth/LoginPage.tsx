import React, { useEffect, useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { Bus, ArrowRight, ShieldCheck } from 'lucide-react';
import { Input } from '@/components/ui/input';
import { Button } from '@/components/ui/button';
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
  const normalized = role.trim().toUpperCase();
  if ((normalized === 'ADMIN' || normalized === 'STAFF') && redirect.startsWith('/admin')) {
    return redirect;
  }
  if (normalized === 'DRIVER' && redirect.startsWith('/driver')) return redirect;
  // Customers return to the booking page or their own bookings (TASK 20).
  if (normalized === 'CUSTOMER' && (redirect === '/book' || redirect === '/my-bookings' || redirect.startsWith('/my-bookings/')
    || redirect === '/profile' || redirect === '/driver-application' || redirect === '/my-driver-application')) {
    return redirect;
  }
  return home;
};

export const LoginPage: React.FC = () => {
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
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
    setError(null);
    setSubmitting(true);

    try {
      const authenticatedUser = await login(email, password);
      navigate(safeDestination(authenticatedUser.role, redirect), { replace: true });
    } catch (err) {
      setError(loginErrorMessage(err));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen grid grid-cols-1 md:grid-cols-2 antialiased">
      {/* Brand Hero Side (Desktop) */}
      <div className="hidden md:flex flex-col justify-between p-12 bg-gradient-to-br from-primary to-slate-900 text-white">
        <div className="flex items-center gap-3">
          <div className="h-10 w-10 rounded-xl bg-white/10 backdrop-blur-md flex items-center justify-center border border-white/20">
            <Bus className="h-6 w-6 text-white" />
          </div>
          <span className="font-bold text-lg tracking-tight">AI SMART BUS</span>
        </div>

        <div className="space-y-4 max-w-md">
          <h2 className="text-3xl font-extrabold leading-tight">
            Nền Tảng Điều Hành & Đặt Xe Du Lịch Thông Minh
          </h2>
          <p className="text-sm text-blue-100/80 leading-relaxed">
            Tối ưu hóa quản lý 1–3 xe. Chống trùng lịch bằng giao dịch bảo đảm. Hỗ trợ nhập đơn thông minh qua AI Assistant.
          </p>
        </div>

        <div className="flex items-center gap-2 text-xs text-blue-200/80">
          <ShieldCheck className="w-4 h-4 text-emerald-400" />
          <span>Bảo mật phân quyền RBAC & Mã hóa an toàn</span>
        </div>
      </div>

      {/* Login Form Side */}
      <div className="flex items-center justify-center p-6 bg-background">
        <div className="w-full max-w-sm space-y-6">
          <div className="space-y-1 text-center md:text-left">
            <h1 className="text-2xl font-bold tracking-tight text-foreground">Đăng Nhập Hệ Thống</h1>
            <p className="text-xs text-muted-foreground">
              Dành cho Khách hàng, Tài xế và Nhân viên nhà xe
            </p>
          </div>

          {error && (
            <div className="rounded-md border border-rose-300 bg-rose-50 px-3 py-2 text-xs text-rose-700 dark:border-rose-900 dark:bg-rose-950/30 dark:text-rose-300">
              {error}
            </div>
          )}

          <form onSubmit={handleLogin} className="space-y-4">
            <div className="space-y-1.5">
              <label htmlFor="f-login-1" className="text-xs font-medium text-foreground">Email</label>
              <Input id="f-login-1"
                type="email"
                required
                autoComplete="username"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="admin@aismartbus.vn"
                error={Boolean(error)}
              />
            </div>

            <div className="space-y-1.5">
              <div className="flex justify-between items-center text-xs">
                <label htmlFor="f-login-2" className="font-medium text-foreground">Mật khẩu</label>
                <span className="text-[11px] text-muted-foreground">Quên mật khẩu? Liên hệ quản trị viên</span>
              </div>
              <Input id="f-login-2"
                type="password"
                required
                autoComplete="current-password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="••••••••"
                error={Boolean(error)}
              />
            </div>

            <Button type="submit" className="w-full font-semibold" isLoading={submitting}>
              {!submitting && (
                <>
                  <span>Đăng nhập vào bảng điều hành</span>
                  <ArrowRight className="w-4 h-4 ml-2" />
                </>
              )}
            </Button>
          </form>

          <div className="pt-4 border-t text-center space-y-2">
            <p className="text-xs text-muted-foreground">
              Khách hàng chưa có tài khoản?{' '}
              <a href="/register" className="font-semibold text-primary hover:underline">Đăng ký</a>
            </p>
            <div className="flex items-center justify-center gap-4 text-xs font-semibold text-primary">
              <a href="/" className="hover:underline">Về trang chủ</a>
              <span>•</span>
              <a href="/lookup" className="hover:underline">Tra cứu đơn</a>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};
