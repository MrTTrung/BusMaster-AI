import * as React from 'react';
import { CircleDashed, Clock3, Send, ShieldCheck, X, XCircle } from 'lucide-react';
import { Badge } from '@/components/ui/badge';
import { cn } from '@/lib/utils';
import { formatVnDateTime } from '@/services/ai';
import { APPLICATION_STATUS_LABELS, type DriverApplication } from '@/services/driver-applications';

/** Shared pieces for driver-membership screens (TASK 22). */

const STATUS_VARIANT: Record<string, 'warning' | 'success' | 'destructive' | 'secondary'> = {
  PENDING: 'warning',
  APPROVED: 'success',
  REJECTED: 'destructive',
  CANCELLED: 'secondary',
};

export const ApplicationStatusBadge: React.FC<{ status: string; className?: string }> = ({ status, className }) => (
  <Badge variant={STATUS_VARIANT[status] ?? 'secondary'} className={className}>{APPLICATION_STATUS_LABELS[status] ?? status}</Badge>
);

export const formatIsoDate = (iso: string) => {
  const [y, m, d] = iso.slice(0, 10).split('-');
  return d && m && y ? `${d}/${m}/${y}` : iso;
};

type StepState = 'done' | 'current' | 'upcoming' | 'failed' | 'skipped';
interface Step { key: string; title: string; detail?: React.ReactNode; state: StepState; icon: React.ComponentType<{ className?: string }> }

/**
 * Progress of one application, built only from what the backend returned.
 * After approval the driver profile still has to be activated by the company;
 * the applicant cannot see that status, so it is shown as the next step, never
 * as done.
 */
export const stepsFor = (a: DriverApplication): Step[] => {
  const submitted: Step = { key: 'submitted', title: 'Đã gửi đơn', detail: formatVnDateTime(a.createdAt), state: 'done', icon: Send };
  switch (a.status) {
    case 'PENDING':
      return [
        submitted,
        { key: 'review', title: 'Đang chờ quản trị viên xét duyệt', detail: 'Vai trò tài khoản vẫn là Khách hàng trong thời gian này.', state: 'current', icon: Clock3 },
        { key: 'result', title: 'Kết quả xét duyệt', state: 'upcoming', icon: CircleDashed },
      ];
    case 'APPROVED':
      return [
        submitted,
        { key: 'review', title: 'Đã duyệt – tài khoản được chuyển sang vai trò Tài xế', detail: a.reviewedAt ? formatVnDateTime(a.reviewedAt) : undefined, state: 'done', icon: ShieldCheck },
        { key: 'activate', title: 'Nhà xe kích hoạt hồ sơ tài xế', detail: 'Bước tiếp theo, trước khi được phân công chuyến.', state: 'upcoming', icon: CircleDashed },
      ];
    case 'REJECTED':
      return [
        submitted,
        { key: 'review', title: 'Không được duyệt', detail: a.reviewedAt ? formatVnDateTime(a.reviewedAt) : undefined, state: 'failed', icon: XCircle },
      ];
    default:
      return [
        submitted,
        { key: 'cancel', title: 'Đơn đã hủy', detail: a.updatedAt ? formatVnDateTime(a.updatedAt) : undefined, state: 'skipped', icon: X },
      ];
  }
};

const DOT: Record<StepState, string> = {
  done: 'bg-emerald-600 text-white',
  current: 'bg-amber-500 text-white ring-4 ring-amber-100 dark:ring-amber-900/40',
  upcoming: 'border-2 border-dashed border-slate-300 bg-white text-slate-400 dark:bg-card',
  failed: 'bg-rose-600 text-white',
  skipped: 'bg-slate-400 text-white',
};

export const ApplicationTimeline: React.FC<{ application: DriverApplication; className?: string }> = ({ application, className }) => {
  const steps = stepsFor(application);
  return (
    <ol className={cn('relative space-y-5', className)} aria-label="Tiến trình xét duyệt">
      {steps.map((s, i) => {
        const Icon = s.icon;
        const last = i === steps.length - 1;
        return (
          <li key={s.key} className="relative flex gap-3" aria-current={s.state === 'current' ? 'step' : undefined}>
            {!last && <span aria-hidden="true" className={cn('absolute left-[13px] top-7 h-[calc(100%-4px)] w-0.5', s.state === 'done' ? 'bg-emerald-200 dark:bg-emerald-900' : 'bg-slate-200 dark:bg-border')} />}
            <span className={cn('relative z-10 flex h-7 w-7 shrink-0 items-center justify-center rounded-full', DOT[s.state])}>
              <Icon className="h-3.5 w-3.5" aria-hidden="true" />
            </span>
            <div className="min-w-0 pt-0.5">
              <p className={cn('text-sm font-medium', s.state === 'upcoming' ? 'text-muted-foreground' : 'text-foreground')}>
                {s.title}
                <span className="sr-only"> ({ { done: 'đã xong', current: 'đang diễn ra', upcoming: 'chưa đến', failed: 'không đạt', skipped: 'đã hủy' }[s.state] })</span>
              </p>
              {s.detail && <p className="mt-0.5 text-xs text-muted-foreground">{s.detail}</p>}
            </div>
          </li>
        );
      })}
    </ol>
  );
};
