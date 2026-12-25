import React, { useState } from 'react';
import { Bus, Maximize2 } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from '@/components/ui/dialog';
import { cn } from '@/lib/utils';
import { formatTime } from '@/services/mobility';
import type { PostStop, TripPost } from '@/services/social';

/*
 * Schematic route: approved stops in order, with progress confirmed by the
 * driver at each stop. It is a diagram, not a map: no map service is approved
 * (Q-05) and exact coordinates are not public. The bus marker sits at the last
 * confirmed stop; it is never moved by an estimate.
 */

const lastConfirmed = (stops: PostStop[]) => stops.reduce((last, s, i) => (s.arrivedAt || s.departedAt ? i : last), -1);

const stopTime = (s: PostStop, status: TripPost['status']) => {
  if (s.departedAt) return `Đã rời ${formatTime(s.departedAt)}`;
  if (s.arrivedAt) return `Đã đến ${formatTime(s.arrivedAt)}`;
  if (status === 'IN_PROGRESS' && s.eta) return `Dự kiến ${formatTime(s.eta)}`;
  return `Lịch ${formatTime(s.plannedTime)}`;
};

export const RouteDiagram: React.FC<{ post: TripPost; large?: boolean; simulatedAt?: number | null }> = ({ post, large = false, simulatedAt = null }) => {
  const simulated = simulatedAt !== null;
  const at = simulated ? simulatedAt : post.status === 'IN_PROGRESS' ? lastConfirmed(post.stops) : -1;
  return (
    <ol className={cn('relative ml-3 border-l-2 border-dashed border-border', large ? 'space-y-7 pl-8' : 'space-y-4 pl-6')}>
      {post.stops.map((s, i) => {
        const passed = simulated ? i < at : Boolean(s.departedAt);
        return (
          <li key={s.stopOrder} className="relative">
            <span aria-hidden="true" className={cn('absolute top-0 flex items-center justify-center rounded-full border-2 bg-background',
              large ? '-left-[47px] h-7 w-7' : '-left-[36px] h-5 w-5',
              i === at ? (simulated ? 'border-amber-500 bg-amber-500 text-amber-950' : 'border-emerald-600 bg-emerald-600 text-white') : passed ? 'border-emerald-600' : 'border-muted-foreground/40')}>
              {i === at && <Bus className={large ? 'h-4 w-4' : 'h-3 w-3'} />}
            </span>
            <p className={cn('font-medium leading-5', large ? 'text-base' : 'text-sm', passed && i !== at && 'text-muted-foreground')}>{s.name}</p>
            {large && s.address && <p className="text-sm text-muted-foreground">{s.address}</p>}
            <p className="text-xs tabular-nums text-muted-foreground">
              {simulated ? (i === at ? 'Vị trí mô phỏng (DEMO)' : `Lịch ${formatTime(s.plannedTime)}`) : stopTime(s, post.status)}
              {!s.allowPickup && ' · chỉ trả khách'}{!s.allowDropoff && ' · chỉ đón khách'}
            </p>
          </li>
        );
      })}
    </ol>
  );
};

export const RouteFullscreen: React.FC<{ post: TripPost }> = ({ post }) => {
  const [open, setOpen] = useState(false);
  return (
    <>
      <Button size="sm" variant="outline" onClick={() => setOpen(true)}>
        <Maximize2 className="mr-1.5 h-4 w-4" aria-hidden="true" /> Xem toàn màn hình
      </Button>
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent className="flex h-dvh max-w-none flex-col overflow-y-auto rounded-none p-6 sm:p-10">
          <DialogHeader>
            <DialogTitle>{post.route.name}</DialogTitle>
            <DialogDescription>Sơ đồ tuyến theo điểm dừng đã duyệt. Vị trí xe là điểm dừng gần nhất tài xế đã xác nhận, không phải tọa độ GPS.</DialogDescription>
          </DialogHeader>
          <div className="mx-auto w-full max-w-xl py-6"><RouteDiagram post={post} large /></div>
        </DialogContent>
      </Dialog>
    </>
  );
};
