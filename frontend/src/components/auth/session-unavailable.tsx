import { useState } from 'react';
import { WifiOff } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { useAuth } from '@/context/AuthContext';

/* The stored session could not be checked (offline, server error). It is kept:
 * the user retries instead of signing in again. */

const useRetry = () => {
  const { refresh } = useAuth();
  const [checking, setChecking] = useState(false);
  const retry = async () => {
    setChecking(true);
    try { await refresh(); } finally { setChecking(false); }
  };
  return { checking, retry: () => void retry() };
};

/** Replaces a page that needs a role: its content stays hidden until the server confirms the account. */
export const SessionUnavailable = () => {
  const { logout } = useAuth();
  const { checking, retry } = useRetry();
  return (
    <div data-session-card className="flex min-h-[60vh] items-center justify-center bg-background p-6 text-foreground">
      <div role="alert" className="w-full max-w-md space-y-4 rounded-xl border bg-card p-6 text-center shadow-sm">
        <WifiOff className="mx-auto h-10 w-10 text-warning-text" aria-hidden="true" />
        <h1 className="text-lg font-semibold">Không kết nối được máy chủ</h1>
        <p className="text-sm text-muted-foreground">
          Chưa kiểm tra được phiên đăng nhập của bạn. Bạn vẫn đang đăng nhập; hãy thử lại sau ít phút.
        </p>
        <div className="flex flex-col justify-center gap-2 sm:flex-row">
          <Button onClick={retry} isLoading={checking} disabled={checking}>Thử lại</Button>
          <Button variant="outline" onClick={logout}>Đăng xuất</Button>
        </div>
      </div>
    </div>
  );
};

/** Public pages keep working as for a visitor; this explains why the account menu is missing.
 * Hidden when the page itself already shows the message above. */
export const SessionNotice = () => {
  const { status } = useAuth();
  const { checking, retry } = useRetry();
  if (status !== 'unavailable') return null;
  return (
    <div role="status" className="flex flex-wrap items-center justify-center gap-x-3 gap-y-1 [body:has([data-session-card])_&]:hidden border-b border-warning-border bg-warning-subtle px-4 py-2 text-center text-sm text-warning-text">
      Chưa kiểm tra được phiên đăng nhập vì không kết nối được máy chủ.
      <button type="button" onClick={retry} disabled={checking}
        className="rounded font-semibold underline underline-offset-4 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:opacity-60">
        {checking ? 'Đang thử lại…' : 'Thử lại'}
      </button>
    </div>
  );
};
