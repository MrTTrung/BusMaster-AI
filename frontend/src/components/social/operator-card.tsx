import React, { useCallback, useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Bus, Star } from 'lucide-react';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { ErrorState } from '@/components/ui/error-state';
import { Skeleton } from '@/components/ui/skeleton';
import { useToast } from '@/components/ui/toast';
import { useAuth } from '@/context/AuthContext';
import { getErrorMessage } from '@/lib/api-client';
import { socialService, type OperatorProfile } from '@/services/social';

/** Public operator profile and follow button. All numbers come from the API. */
export const OperatorCard: React.FC<{ titleAs?: 'h1' | 'h2'; children?: React.ReactNode }> = ({ titleAs: Title = 'h2', children }) => {
  const { status, isAuthenticated } = useAuth();
  const { toast } = useToast();
  const navigate = useNavigate();
  const [op, setOp] = useState<OperatorProfile | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const ready = status !== 'loading';
  const load = useCallback(() => {
    setError(null);
    socialService.operator(isAuthenticated).then(setOp).catch((err: unknown) => setError(getErrorMessage(err, 'Không tải được thông tin nhà xe.')));
  }, [isAuthenticated]);
  useEffect(() => { if (ready) load(); }, [ready, load]);

  const follow = async () => {
    if (!op) return;
    if (!isAuthenticated) { navigate('/login?redirect=%2Foperator'); return; }
    setBusy(true);
    try {
      const r = await socialService.follow(!op.isFollowing);
      setOp({ ...op, isFollowing: r.active, followerCount: r.count });
      toast('success', r.active ? 'Đã theo dõi. Bạn sẽ nhận thông báo khi nhà xe mở chuyến hoặc đăng bài mới.' : 'Đã bỏ theo dõi nhà xe.');
    } catch (err: unknown) {
      toast('error', getErrorMessage(err, 'Thao tác không thành công.'));
    } finally { setBusy(false); }
  };

  if (error) return <ErrorState message={error} onRetry={load} />;
  if (!op) return <div role="status" aria-label="Đang tải nhà xe" className="space-y-3 rounded-2xl border bg-card p-5"><Skeleton className="h-10 w-full" /><Skeleton className="h-16 w-full" /></div>;
  const stats = [
    ['Người theo dõi', op.followerCount], ['Đang chạy', op.trips.running], ['Sắp khởi hành', op.trips.upcoming],
    ['Đã hoàn thành', op.trips.completed], ['Xe', op.vehicleCount], ['Tài xế', op.driverCount],
  ] as const;
  return (
    <div className="space-y-4 rounded-2xl border bg-card p-5">
      <div className="flex items-start gap-3">
        <span className="flex h-12 w-12 shrink-0 items-center justify-center rounded-full bg-brand-navy text-white"><Bus className="h-6 w-6" aria-hidden="true" /></span>
        <div className="min-w-0 flex-1">
          <Title className="truncate text-lg font-semibold">{op.name}</Title>
          <p className="flex flex-wrap items-center gap-2 text-sm text-muted-foreground">
            {op.ratingAvg != null && op.ratingCount > 0
              ? <span className="inline-flex items-center gap-1"><Star className="h-3.5 w-3.5 fill-amber-400 text-amber-400" aria-hidden="true" />{op.ratingAvg.toFixed(1)} ({op.ratingCount} đánh giá)</span>
              : 'Chưa có đánh giá'}
            {op.isDemo && <Badge variant="warning">Dữ liệu demo</Badge>}
          </p>
        </div>
      </div>
      <dl className="grid grid-cols-3 gap-3">
        {stats.map(([label, value]) => (
          <div key={label}><dt className="text-xs text-muted-foreground">{label}</dt><dd className="text-lg font-semibold tabular-nums">{value.toLocaleString('vi-VN')}</dd></div>
        ))}
      </dl>
      <div className="flex flex-wrap gap-2">
        <Button size="sm" variant={op.isFollowing ? 'outline' : 'default'} aria-pressed={Boolean(op.isFollowing)} isLoading={busy} onClick={() => void follow()}>
          {op.isFollowing ? 'Đang theo dõi' : 'Theo dõi nhà xe'}
        </Button>
        {children}
      </div>
    </div>
  );
};
