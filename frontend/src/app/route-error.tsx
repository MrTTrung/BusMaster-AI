import { useEffect, useState } from 'react';
import { useRouteError } from 'react-router-dom';
import { AlertTriangle, RefreshCw } from 'lucide-react';
import { Button } from '@/components/ui/button';

/* Shown in place of a page that failed to load or crashed while rendering.
 * Inside a layout the menu keeps working; at the root it fills the screen. */

const RELOADED_AT = 'ai-smart-bus.page-reloaded-at';
const RELOAD_AGAIN_AFTER_MS = 5 * 60_000;

/** The page's file could not be downloaded: a new version was deployed, or the network dropped. */
export const isMissingPageFile = (err: unknown): boolean =>
  err instanceof Error
  && /dynamically imported module|importing a module script failed|unable to preload css|module script/i.test(err.message);

/** One automatic reload picks up a new version; a second failure soon after is left to the user. */
export const mayReloadOnce = (now: number = Date.now()): boolean => {
  if (!navigator.onLine) return false;
  try {
    const last = Number(sessionStorage.getItem(RELOADED_AT));
    if (last && now - last < RELOAD_AGAIN_AFTER_MS) return false;
    sessionStorage.setItem(RELOADED_AT, String(now));
    return sessionStorage.getItem(RELOADED_AT) === String(now);
  } catch {
    return false; // cannot remember it: never risk a reload loop
  }
};

export const RouteError = ({ fullScreen = false, reload = () => window.location.reload() }: { fullScreen?: boolean; reload?: () => void }) => {
  const error = useRouteError();
  const missing = isMissingPageFile(error);
  const [reloading, setReloading] = useState(false);
  useEffect(() => {
    if (missing && mayReloadOnce()) { setReloading(true); reload(); }
    // Once per error; `reload` never changes in the app.
  }, [missing]);

  const Frame = fullScreen ? 'main' : 'div';
  return (
    <Frame className={`flex items-center justify-center p-6 text-foreground ${fullScreen ? 'min-h-screen bg-background' : 'min-h-[50vh]'}`}>
      {reloading ? <p role="status" className="text-sm text-muted-foreground">Đang tải lại trang…</p> : (
        <div role="alert" className="max-w-md space-y-4 text-center">
          <AlertTriangle className="mx-auto h-10 w-10 text-danger" aria-hidden="true" />
          <h1 className="text-xl font-semibold tracking-tight">{missing ? 'Không tải được trang' : 'Trang này gặp lỗi'}</h1>
          <p className="text-sm text-muted-foreground">
            {missing
              ? 'Có thể mạng bị gián đoạn hoặc hệ thống vừa cập nhật phiên bản mới. Hãy tải lại trang.'
              : 'Trang không hiển thị được. Bạn có thể tải lại hoặc chuyển sang trang khác; phiên đăng nhập vẫn được giữ.'}
          </p>
          <div className="flex flex-wrap justify-center gap-2">
            <Button onClick={reload}><RefreshCw className="mr-2 h-4 w-4" aria-hidden="true" /> Tải lại trang</Button>
            <Button variant="outline" asChild><a href="/">Về trang chủ</a></Button>
          </div>
        </div>
      )}
    </Frame>
  );
};
