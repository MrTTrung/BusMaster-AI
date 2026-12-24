import React, { useCallback, useEffect, useRef, useState } from 'react';
import { CheckCircle2, Circle, Radio, SignalLow, WifiOff } from 'lucide-react';
import { Badge } from '@/components/ui/badge';
import { ErrorState } from '@/components/ui/error-state';
import { Skeleton } from '@/components/ui/skeleton';
import { getErrorMessage } from '@/lib/api-client';
import { cn } from '@/lib/utils';
import { formatTime, type Freshness, type LiveTrip } from '@/services/mobility';

/*
 * Live Trip view (SM-C2). Shows only what the backend returns: the last real
 * position with its age, never an interpolated one; ETA is labelled with how
 * it was estimated. No map service is approved (Q-05), so no map is drawn.
 */

export const POLL_MS = 15_000;

const FRESHNESS: Record<Freshness, { label: string; tone: 'success' | 'warning' | 'secondary'; icon: React.ComponentType<{ className?: string }> }> = {
  LIVE: { label: 'Đang cập nhật', tone: 'success', icon: Radio },
  STALE: { label: 'Tín hiệu cũ', tone: 'warning', icon: SignalLow },
  NO_SIGNAL: { label: 'Chưa có tín hiệu', tone: 'secondary', icon: WifiOff },
};

const ago = (seconds: number | null) => {
  if (seconds == null) return '';
  if (seconds < 60) return `${seconds} giây trước`;
  if (seconds < 3600) return `${Math.floor(seconds / 60)} phút trước`;
  return `${Math.floor(seconds / 3600)} giờ trước`;
};

export const FreshnessBadge: React.FC<{ freshness: Freshness; ageSeconds: number | null }> = ({ freshness, ageSeconds }) => {
  const f = FRESHNESS[freshness];
  const Icon = f.icon;
  return (
    <Badge variant={f.tone} className="gap-1">
      <Icon className="h-3 w-3" aria-hidden />
      {f.label}{ageSeconds != null ? ` · ${ago(ageSeconds)}` : ''}
    </Badge>
  );
};

export const LiveTripPanel: React.FC<{ load: () => Promise<LiveTrip>; pollMs?: number }> = ({ load, pollMs = POLL_MS }) => {
  const [data, setData] = useState<LiveTrip | null>(null);
  const [error, setError] = useState<string | null>(null);
  const loadRef = useRef(load);
  loadRef.current = load;

  const refresh = useCallback(async () => {
    try {
      setData(await loadRef.current());
      setError(null);
    } catch (err: unknown) {
      setError(getErrorMessage(err, 'Không tải được trạng thái chuyến.'));
    }
  }, []);

  useEffect(() => {
    void refresh();
    const timer = window.setInterval(() => { if (!document.hidden) void refresh(); }, pollMs);
    return () => window.clearInterval(timer);
  }, [refresh, pollMs]);

  if (error && !data) return <ErrorState message={error} onRetry={() => void refresh()} />;
  if (!data) return <div className="space-y-2" role="status" aria-label="Đang tải"><Skeleton className="h-6 w-40" /><Skeleton className="h-24 w-full" /></div>;

  const next = data.stops.find((s) => !s.arrivedAt);
  return (
    <div className="space-y-4" aria-live="polite">
      <div className="flex flex-wrap items-center gap-2">
        <FreshnessBadge freshness={data.freshness} ageSeconds={data.locationAgeSeconds} />
        {data.delayMinutes != null && data.delayMinutes !== 0 && (
          <span className="text-xs text-muted-foreground">
            {data.delayMinutes > 0 ? `Trễ khoảng ${data.delayMinutes} phút` : `Sớm khoảng ${-data.delayMinutes} phút`} so với lịch
          </span>
        )}
        {error && <span className="text-xs text-rose-600">Lần cập nhật gần nhất lỗi, đang thử lại.</span>}
      </div>

      {data.location ? (
        <p className="text-xs text-muted-foreground">
          Vị trí xe lúc {formatTime(data.location.recordedAt)}: {Number(data.location.lat).toFixed(5)}, {Number(data.location.lng).toFixed(5)}
          {data.location.accuracyM ? ` (sai số ~${Math.round(Number(data.location.accuracyM))} m)` : ''}
        </p>
      ) : (
        <p className="text-xs text-muted-foreground">Tài xế chưa gửi vị trí. Tiến độ bên dưới theo xác nhận tại từng điểm.</p>
      )}

      <ol className="relative space-y-3 border-l pl-5">
        {data.stops.map((s) => {
          const done = Boolean(s.departedAt);
          const here = Boolean(s.arrivedAt) && !s.departedAt;
          const mine = s.stopOrder === data.pickupOrder || s.stopOrder === data.dropoffOrder;
          return (
            <li key={s.stopOrder} className="relative">
              <span className={cn('absolute -left-[27px] top-0.5 flex h-4 w-4 items-center justify-center rounded-full bg-background',
                here && 'ring-4 ring-primary/20')} aria-hidden>
                {done ? <CheckCircle2 className="h-4 w-4 text-emerald-600" /> : <Circle className={cn('h-4 w-4', here ? 'fill-primary text-primary' : 'text-muted-foreground')} />}
              </span>
              <div className="flex flex-wrap items-baseline gap-x-2">
                <span className={cn('text-sm', mine && 'font-semibold', done && 'text-muted-foreground')}>{s.stopName}</span>
                {s.stopOrder === data.pickupOrder && <Badge variant="info">Điểm đón</Badge>}
                {s.stopOrder === data.dropoffOrder && <Badge variant="info">Điểm xuống</Badge>}
                {here && <Badge variant="warning">Xe đang ở đây</Badge>}
              </div>
              <p className="text-xs tabular-nums text-muted-foreground">
                {s.departedAt ? `Đã rời ${formatTime(s.departedAt)}`
                  : s.arrivedAt ? `Đã đến ${formatTime(s.arrivedAt)}`
                    : `Dự kiến ${formatTime(s.eta ?? s.plannedTime)}${s.eta && s.eta !== s.plannedTime ? ` (lịch ${formatTime(s.plannedTime)})` : ''}`}
                {next?.stopOrder === s.stopOrder ? ' · điểm kế tiếp' : ''}
              </p>
            </li>
          );
        })}
      </ol>
      <p className="text-xs text-muted-foreground">
        {data.estimateBasis === 'schedule'
          ? 'Giờ dự kiến theo lịch tuyến; chưa có điểm nào xác nhận rời.'
          : 'Giờ dự kiến = lịch tuyến + độ trễ đo được ở điểm vừa rời. Không tính theo bản đồ.'}
      </p>
    </div>
  );
};
