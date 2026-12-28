import React from 'react';
import { Navigate, useLocation } from 'react-router-dom';
import { useAuth } from '@/context/AuthContext';
import { SessionUnavailable } from '@/components/auth/session-unavailable';
import { loginPath } from '@/lib/redirect';
import { Loader2, ShieldAlert } from 'lucide-react';
import { Button } from '@/components/ui/button';

interface ProtectedRouteProps {
  children: React.ReactNode;
  allowedRoles?: string[];
}

export const ProtectedRoute: React.FC<ProtectedRouteProps> = ({
  children,
  allowedRoles,
}) => {
  const { status, user, isAuthenticated, hasRole, logout } = useAuth();
  const location = useLocation();

  if (status === 'loading') {
    return (
      <div className="min-h-screen flex flex-col items-center justify-center bg-background text-foreground space-y-4">
        <Loader2 className="w-8 h-8 animate-spin text-primary" />
        <p className="text-sm text-muted-foreground">Đang xác thực thông tin tài khoản...</p>
      </div>
    );
  }

  if (status === 'unavailable') return <SessionUnavailable />;

  if (!isAuthenticated || !user) {
    return <Navigate to={loginPath(location)} replace />;
  }

  if (allowedRoles && allowedRoles.length > 0 && !hasRole(allowedRoles)) {
    return (
      <div className="min-h-screen flex items-center justify-center p-6 bg-background text-foreground">
        <div className="max-w-md w-full p-6 rounded-xl border bg-card text-center space-y-4 shadow-sm">
          <div className="w-12 h-12 rounded-full bg-rose-100 text-rose-600 dark:bg-rose-950/40 dark:text-rose-400 flex items-center justify-center mx-auto">
            <ShieldAlert className="w-6 h-6" />
          </div>
          <h2 className="text-lg font-bold text-foreground">Không có quyền truy cập</h2>
          <p className="text-xs text-muted-foreground leading-relaxed">
            Tài khoản <span className="font-semibold text-foreground">{user.email}</span> (Vai trò: <span className="font-mono font-semibold text-primary">{user.role}</span>) không có quyền truy cập vào phân hệ này.
          </p>
          <div className="pt-2 flex flex-col sm:flex-row items-center justify-center gap-2">
            <Button
              variant="outline"
              size="sm"
              onClick={() => window.history.back()}
              className="w-full sm:w-auto text-xs"
            >
              Quay lại
            </Button>
            <Button
              variant="destructive"
              size="sm"
              onClick={logout}
              className="w-full sm:w-auto text-xs"
            >
              Đăng xuất
            </Button>
          </div>
        </div>
      </div>
    );
  }

  return <>{children}</>;
};
