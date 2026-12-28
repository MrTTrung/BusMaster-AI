import React from 'react';
import { Badge } from '@/components/ui/badge';
import type { BookingOperationalStatus, BookingStatus } from '@/types';
import { Clock, FileText, Lock, ShieldCheck, PlayCircle, CheckCircle, XCircle, Ban } from 'lucide-react';

interface BookingStatusBadgeProps {
  // D-10 statuses. A value stored before D-10 falls through to the default
  // branch and is shown as-is.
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
          Đã xác nhận
        </Badge>
      );
    case 'COMPLETED':
      return (
        <Badge variant="success" className="gap-1 font-medium">
          {showIcon && <CheckCircle className="w-3 h-3 text-emerald-600" aria-hidden="true" />}
          Hoàn thành
        </Badge>
      );
    case 'REJECTED':
      return (
        <Badge variant="danger" className="gap-1 font-medium">
          {showIcon && <Ban className="w-3 h-3 text-rose-600" aria-hidden="true" />}
          Đã từ chối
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

/** What the trips of a booking are doing now, derived by the backend. */
export const BookingOperationalBadge: React.FC<{ status: BookingOperationalStatus | null }> = ({ status }) => {
  if (!status) return null;
  return status === 'IN_TRIP' ? (
    <Badge variant="ai" className="gap-1 font-medium"><PlayCircle className="w-3 h-3" aria-hidden="true" /> Đang chạy</Badge>
  ) : (
    <Badge variant="info" className="gap-1 font-medium"><ShieldCheck className="w-3 h-3" aria-hidden="true" /> Đã xếp xe</Badge>
  );
};

/**
 * One-line meaning of each existing booking status, for customers and staff.
 * Describes the label only; transitions are defined by the backend (D-10).
 */
export const BOOKING_STATUS_HINT: Record<string, string> = {
  PENDING: 'Nhà xe đang kiểm tra lịch và sẽ xác nhận đơn.',
  QUOTED: 'Nhà xe đã đưa ra báo giá cho đơn.',
  CONFIRMED: 'Đơn đã được nhà xe xác nhận và chốt giá.',
  COMPLETED: 'Chuyến đi đã kết thúc.',
  REJECTED: 'Nhà xe không thể nhận đơn này.',
  CANCELLED: 'Đơn đã bị hủy.',
};
