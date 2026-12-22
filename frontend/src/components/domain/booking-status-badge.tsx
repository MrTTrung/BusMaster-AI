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
          {showIcon && <Clock className="w-3 h-3 text-amber-600 dark:text-amber-400" aria-hidden="true" />}
          Chờ xác nhận
        </Badge>
      );
    case 'QUOTED':
      return (
        <Badge variant="info" className="gap-1 font-medium">
          {showIcon && <FileText className="w-3 h-3 text-sky-600 dark:text-sky-400" aria-hidden="true" />}
          Đã báo giá
        </Badge>
      );
    case 'CONFIRMED':
      return (
        <Badge variant="default" className="gap-1 font-medium shadow-none">
          {showIcon && <Lock className="w-3 h-3 text-white" aria-hidden="true" />}
          Đã chốt giá
        </Badge>
      );
    case 'ASSIGNED':
      return (
        <Badge variant="info" className="gap-1 font-medium">
          {showIcon && <ShieldCheck className="w-3 h-3" aria-hidden="true" />}
          Đã xếp xe
        </Badge>
      );
    case 'IN_TRIP':
      return (
        <Badge variant="ai" className="gap-1 font-medium">
          {showIcon && <PlayCircle className="w-3 h-3" aria-hidden="true" />}
          Đang chạy
        </Badge>
      );
    case 'COMPLETED':
      return (
        <Badge variant="success" className="gap-1 font-medium">
          {showIcon && <CheckCircle className="w-3 h-3 text-emerald-600" aria-hidden="true" />}
          Hoàn thành
        </Badge>
      );
    case 'CANCELLED':
      return (
        <Badge variant="danger" className="gap-1 font-medium">
          {showIcon && <XCircle className="w-3 h-3 text-rose-600" aria-hidden="true" />}
          Đã hủy
        </Badge>
      );
    default:
      return <Badge variant="outline">{status}</Badge>;
  }
};

/**
 * One-line meaning of each existing booking status, for customers and staff.
 * Describes the label only; it does not define transitions (D-10 open).
 */
export const BOOKING_STATUS_HINT: Record<string, string> = {
  PENDING: 'Nhà xe đang kiểm tra lịch và sẽ xác nhận đơn.',
  QUOTED: 'Nhà xe đã đưa ra báo giá cho đơn.',
  CONFIRMED: 'Đơn đã được nhà xe xác nhận và chốt giá.',
  ASSIGNED: 'Nhà xe đã xếp xe và tài xế cho đơn.',
  IN_TRIP: 'Chuyến đi đang diễn ra.',
  COMPLETED: 'Chuyến đi đã kết thúc.',
  CANCELLED: 'Đơn đã bị hủy.',
};
