import React from 'react';
import { Badge } from '@/components/ui/badge';
import { BookingStatus } from '@/types';
import { Clock, FileText, Lock, ShieldCheck, PlayCircle, CheckCircle, XCircle } from 'lucide-react';

interface BookingStatusBadgeProps {
  // Booking status is a free string in the API (D-10 open); unknown values
  // fall through to the default branch and are shown as-is.
  status: BookingStatus | string;
  showIcon?: boolean;
}

export const BookingStatusBadge: React.FC<BookingStatusBadgeProps> = ({ status, showIcon = true }) => {
  switch (status) {
    case 'PENDING':
      return (
        <Badge variant="warning" className="gap-1 font-medium">
          {showIcon && <Clock className="w-3 h-3 text-amber-600 dark:text-amber-400" />}
          Chờ xác nhận
        </Badge>
      );
    case 'QUOTED':
      return (
        <Badge variant="info" className="gap-1 font-medium">
          {showIcon && <FileText className="w-3 h-3 text-sky-600 dark:text-sky-400" />}
          Đã báo giá
        </Badge>
      );
    case 'CONFIRMED':
      return (
        <Badge variant="default" className="gap-1 font-medium bg-indigo-600 hover:bg-indigo-700 text-white border-transparent">
          {showIcon && <Lock className="w-3 h-3 text-white" />}
          Đã chốt giá
        </Badge>
      );
    case 'ASSIGNED':
      return (
        <Badge variant="info" className="gap-1 font-medium">
          {showIcon && <ShieldCheck className="w-3 h-3" />}
          Đã xếp xe
        </Badge>
      );
    case 'IN_TRIP':
      return (
        <Badge variant="ai" className="gap-1 font-medium">
          {showIcon && <PlayCircle className="w-3 h-3" />}
          Đang chạy
        </Badge>
      );
    case 'COMPLETED':
      return (
        <Badge variant="success" className="gap-1 font-medium">
          {showIcon && <CheckCircle className="w-3 h-3 text-emerald-600" />}
          Hoàn thành
        </Badge>
      );
    case 'CANCELLED':
      return (
        <Badge variant="danger" className="gap-1 font-medium">
          {showIcon && <XCircle className="w-3 h-3 text-rose-600" />}
          Đã hủy
        </Badge>
      );
    default:
      return <Badge variant="outline">{status}</Badge>;
  }
};
