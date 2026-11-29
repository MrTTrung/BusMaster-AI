import React from 'react';
import { Badge } from '@/components/ui/badge';
import { VehicleStatus } from '@/types';
import { CheckCircle2, CalendarCheck, Bus, Wrench, Ban } from 'lucide-react';

interface VehicleStatusBadgeProps {
  status: VehicleStatus;
  showIcon?: boolean;
}

export const VehicleStatusBadge: React.FC<VehicleStatusBadgeProps> = ({ status, showIcon = true }) => {
  switch (status) {
    case 'AVAILABLE':
      return (
        <Badge variant="success" className="gap-1 font-medium">
          {showIcon && <CheckCircle2 className="w-3 h-3 text-emerald-600 dark:text-emerald-400" />}
          Sẵn sàng
        </Badge>
      );
    case 'RESERVED':
      return (
        <Badge variant="info" className="gap-1 font-medium">
          {showIcon && <CalendarCheck className="w-3 h-3 text-sky-600 dark:text-sky-400" />}
          Đã xếp lịch
        </Badge>
      );
    case 'IN_TRIP':
      return (
        <Badge variant="ai" className="gap-1 font-medium">
          {showIcon && <Bus className="w-3 h-3 text-violet-600 dark:text-violet-400" />}
          Đang chạy
        </Badge>
      );
    case 'MAINTENANCE':
      return (
        <Badge variant="warning" className="gap-1 font-medium">
          {showIcon && <Wrench className="w-3 h-3 text-amber-600 dark:text-amber-400" />}
          Bảo dưỡng
        </Badge>
      );
    case 'INACTIVE':
      return (
        <Badge variant="secondary" className="gap-1 font-medium text-muted-foreground">
          {showIcon && <Ban className="w-3 h-3" />}
          Ngừng hoạt động
        </Badge>
      );
    default:
      return <Badge variant="outline">{status}</Badge>;
  }
};
