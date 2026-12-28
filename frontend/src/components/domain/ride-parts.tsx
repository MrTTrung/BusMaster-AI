import React from 'react';
import { Badge } from '@/components/ui/badge';
import { EmptyState } from '@/components/ui/empty-state';
import { ErrorState } from '@/components/ui/error-state';
import { Skeleton } from '@/components/ui/skeleton';
import { getErrorMessage } from '@/lib/api-client';
import {
  BOOKING_STATUS_LABELS, STOP_STATUS_LABELS, TRIP_STATUS_LABELS,
  type RideBookingStatus, type RideTripStatus, type StopStatus,
} from '@/services/mobility';

/* Shared Ride UI pieces: status badges (label + colour, never colour alone)
 * and one loading / error / empty / content switch used by every list. */

// One meaning per colour everywhere: running is `active`, done is `success`.
type Tone = 'success' | 'warning' | 'danger' | 'info' | 'active' | 'neutral';

const STOP_TONE: Record<StopStatus, Tone> = { PENDING_APPROVAL: 'warning', APPROVED: 'success', INACTIVE: 'neutral' };
const TRIP_TONE: Record<RideTripStatus, Tone> = {
  SCHEDULED: 'neutral', OPEN: 'info', IN_PROGRESS: 'active', COMPLETED: 'success', CANCELLED: 'danger',
};
const BOOKING_TONE: Record<RideBookingStatus, Tone> = {
  BOOKED: 'info', BOARDED: 'active', COMPLETED: 'success', CANCELLED: 'danger', NO_SHOW: 'warning',
};

export const StopStatusBadge = ({ status }: { status: StopStatus }) => (
  <Badge variant={STOP_TONE[status]}>{STOP_STATUS_LABELS[status] ?? status}</Badge>
);
export const TripStatusBadge = ({ status }: { status: RideTripStatus }) => (
  <Badge variant={TRIP_TONE[status]}>{TRIP_STATUS_LABELS[status] ?? status}</Badge>
);
export const RideBookingStatusBadge = ({ status }: { status: RideBookingStatus }) => (
  <Badge variant={BOOKING_TONE[status]}>{BOOKING_STATUS_LABELS[status] ?? status}</Badge>
);

export interface LoadStateProps<T> {
  items: T[] | null;
  loading: boolean;
  error: string | null;
  onRetry: () => void;
  empty: { icon?: React.ComponentType<{ className?: string }>; title: string; description?: React.ReactNode };
  children: (items: T[]) => React.ReactNode;
}

export function LoadState<T>({ items, loading, error, onRetry, empty, children }: LoadStateProps<T>) {
  if (error) return <div className="p-4"><ErrorState message={error} onRetry={onRetry} /></div>;
  if (loading && items === null) {
    return <div className="space-y-3 p-4" role="status" aria-label="Đang tải">{[0, 1, 2].map((i) => <Skeleton key={i} className="h-12 w-full" />)}</div>;
  }
  if (!items || items.length === 0) return <EmptyState className="border-0" {...empty} />;
  return <>{children(items)}</>;
}

/** Load a list once and on demand; keeps the last good list while reloading. */
export function useList<T>(load: () => Promise<T[]>, fallback: string) {
  const [items, setItems] = React.useState<T[] | null>(null);
  const [loading, setLoading] = React.useState(true);
  const [error, setError] = React.useState<string | null>(null);
  const loadRef = React.useRef(load);
  loadRef.current = load;
  const reload = React.useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      setItems(await loadRef.current());
    } catch (err: unknown) {
      setError(getErrorMessage(err, fallback));
    } finally {
      setLoading(false);
    }
  }, [fallback]);
  return { items, loading, error, reload };
}

export const Section = ({ title, actions, children, id }: { title: string; actions?: React.ReactNode; children: React.ReactNode; id: string }) => (
  <section aria-labelledby={id} className="rounded-xl border bg-card shadow-xs">
    <div className="flex flex-col gap-3 border-b px-5 py-4 sm:flex-row sm:items-center sm:justify-between">
      <h2 id={id} className="text-sm font-semibold">{title}</h2>
      {actions && <div className="flex flex-wrap gap-2">{actions}</div>}
    </div>
    {children}
  </section>
);

export const nativeSelect = 'h-9 rounded-md border border-input bg-card px-2 text-sm focus:outline-none focus:ring-2 focus:ring-ring';
