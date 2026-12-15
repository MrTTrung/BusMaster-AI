import * as React from 'react';
import { cn } from '@/lib/utils';

/** Placeholder block shown while data loads. Decorative: hidden from assistive tech. */
function Skeleton({ className, ...props }: React.HTMLAttributes<HTMLDivElement>) {
  return <div aria-hidden="true" className={cn('animate-pulse rounded-md bg-muted', className)} {...props} />;
}

export interface TableSkeletonProps {
  rows?: number;
  columns?: number;
  /** Announced to screen readers while loading. */
  label?: string;
  className?: string;
}

/** Loading state for data tables: announces progress once, renders placeholder rows. */
function TableSkeleton({ rows = 5, columns = 5, label = 'Đang tải dữ liệu...', className }: TableSkeletonProps) {
  return (
    <div role="status" aria-live="polite" className={cn('rounded-lg border bg-card', className)}>
      <span className="sr-only">{label}</span>
      <div className="border-b bg-muted/30 px-4 py-3">
        <Skeleton className="h-3 w-1/3" />
      </div>
      <div className="divide-y">
        {Array.from({ length: rows }).map((_, r) => (
          <div key={r} className="flex items-center gap-4 px-4 py-3.5">
            {Array.from({ length: columns }).map((__, c) => (
              <Skeleton key={c} className={cn('h-4', c === 0 ? 'w-1/4' : 'flex-1')} />
            ))}
          </div>
        ))}
      </div>
    </div>
  );
}

export interface CardGridSkeletonProps {
  cards?: number;
  /** Announced to screen readers while loading. */
  label?: string;
  /** Grid classes of the real list, so the layout does not jump when data arrives. */
  className?: string;
}

/** Loading state for card-grid lists (vehicles, bookings, trips). */
function CardGridSkeleton({
  cards = 6,
  label = 'Đang tải dữ liệu...',
  className = 'grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4',
}: CardGridSkeletonProps) {
  return (
    <div role="status" aria-live="polite" className={className}>
      <span className="sr-only">{label}</span>
      {Array.from({ length: cards }).map((_, i) => (
        <div key={i} className="rounded-lg border bg-card p-5 space-y-4">
          <div className="flex items-start justify-between gap-4">
            <Skeleton className="h-5 w-1/2" />
            <Skeleton className="h-5 w-16 rounded-full" />
          </div>
          <Skeleton className="h-3 w-2/3" />
          <Skeleton className="h-3 w-full" />
          <Skeleton className="h-3 w-5/6" />
        </div>
      ))}
    </div>
  );
}

export { Skeleton, TableSkeleton, CardGridSkeleton };
