import React from 'react';
import { AlertTriangle, ShieldAlert } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { cn } from '@/lib/utils';

export interface ConflictAlertBannerProps {
  type: 'VEHICLE_OVERLAP' | 'DRIVER_OVERLAP' | 'MAINTENANCE_BLOCKED' | 'LICENSE_INVALID' | 'INSUFFICIENT_REST';
  message: string;
  conflictingEntityName: string;
  timeRange?: { start: string; end: string };
  onResolve?: () => void;
  className?: string;
}

export const ConflictAlertBanner: React.FC<ConflictAlertBannerProps> = ({
  type,
  message,
  conflictingEntityName,
  timeRange,
  onResolve,
  className,
}) => {
  const isHardBlock = type === 'VEHICLE_OVERLAP' || type === 'DRIVER_OVERLAP' || type === 'MAINTENANCE_BLOCKED';

  return (
    <div
      role="alert"
      className={cn(
        'flex flex-col sm:flex-row items-start sm:items-center justify-between gap-3 p-4 rounded-lg border shadow-xs transition-all',
        isHardBlock
          ? 'bg-rose-50/90 border-rose-200 text-rose-900 dark:bg-rose-950/40 dark:border-rose-800 dark:text-rose-200'
          : 'bg-amber-50/90 border-amber-200 text-amber-900 dark:bg-amber-950/40 dark:border-amber-800 dark:text-amber-200',
        className
      )}
    >
      <div className="flex items-start gap-3">
        {isHardBlock ? (
          <ShieldAlert className="w-5 h-5 text-rose-600 dark:text-rose-400 mt-0.5 shrink-0" />
        ) : (
          <AlertTriangle className="w-5 h-5 text-amber-600 dark:text-amber-400 mt-0.5 shrink-0" />
        )}
        <div className="space-y-0.5">
          <p className="text-sm font-semibold">
            {isHardBlock ? 'Phát hiện xung đột lịch trình bất khả thi' : 'Cảnh báo thời gian nghỉ / đệm vận hành'}
          </p>
          <p className="text-xs opacity-90">
            <span className="font-medium underline mr-1">{conflictingEntityName}</span>
            {message}
          </p>
          {timeRange && (
            <p className="text-xs font-mono opacity-80">
              Khung giờ trùng lặp: {timeRange.start} – {timeRange.end}
            </p>
          )}
        </div>
      </div>

      {onResolve && (
        <Button
          size="sm"
          variant={isHardBlock ? 'destructive' : 'secondary'}
          onClick={onResolve}
          className="shrink-0 text-xs h-8"
        >
          {isHardBlock ? 'Đổi phương tiện / tài xế' : 'Xem chi tiết cảnh báo'}
        </Button>
      )}
    </div>
  );
};
