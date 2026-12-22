import React from 'react';
import { Link } from 'react-router-dom';
import { cn } from '@/lib/utils';

export interface KpiItem {
  label: string;
  /** null = failed to load (shown as "—"); undefined = still loading. */
  value: number | string | null | undefined;
  hint?: string;
  icon?: React.ComponentType<{ className?: string }>;
  tone?: 'default' | 'warning' | 'danger' | 'success';
  to?: string;
}

const COLUMNS: Record<number, string> = {
  2: '',
  3: 'sm:grid-cols-3',
  4: 'lg:grid-cols-4',
  5: 'sm:grid-cols-3 xl:grid-cols-5',
  6: 'sm:grid-cols-3 xl:grid-cols-6',
};

const TONE: Record<NonNullable<KpiItem['tone']>, string> = {
  default: 'text-slate-500 bg-slate-100 dark:bg-muted',
  warning: 'text-amber-700 bg-amber-50 dark:bg-amber-950/40 dark:text-amber-300',
  danger: 'text-rose-700 bg-rose-50 dark:bg-rose-950/40 dark:text-rose-300',
  success: 'text-emerald-700 bg-emerald-50 dark:bg-emerald-950/40 dark:text-emerald-300',
};

/**
 * One bordered row of compact figures instead of a grid of separate cards.
 * Items with `to` are links to the list behind the number.
 */
export const KpiStrip: React.FC<{ items: KpiItem[]; className?: string; label?: string }> = ({ items, className, label }) => (
  <div
    role="group"
    aria-label={label}
    className={cn(
      // gap-px over a border-coloured background draws the inner dividers for any column count.
      'grid grid-cols-2 gap-px overflow-hidden rounded-xl border bg-border shadow-xs',
      COLUMNS[items.length] ?? 'lg:grid-cols-4',
      className
    )}
  >
    {items.map(({ label: l, value, hint, icon: Icon, tone = 'default', to }, i) => {
      const body = (
        <>
          <p className="flex items-center gap-2 text-xs font-medium text-muted-foreground">
            {Icon && (
              <span className={cn('flex h-6 w-6 items-center justify-center rounded-md', TONE[tone])}>
                <Icon className="h-3.5 w-3.5" aria-hidden="true" />
              </span>
            )}
            {l}
          </p>
          <p className="mt-2 text-2xl font-semibold tracking-tight text-foreground font-tabular">
            {value === undefined ? <span className="inline-block h-7 w-10 animate-pulse rounded bg-muted align-middle" aria-label="Đang tải" /> : value === null ? '—' : value}
          </p>
          {hint && <p className="mt-0.5 text-xs text-muted-foreground">{hint}</p>}
        </>
      );
      const cell = cn(
        'block bg-card p-4 sm:p-5',
        // An odd last item fills the row on the 2-column phone grid.
        items.length % 2 === 1 && i === items.length - 1 && 'col-span-2 sm:col-span-1'
      );
      return to ? (
        <Link key={l} to={to} className={cn(cell, 'transition-colors hover:bg-slate-50 dark:hover:bg-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-ring')}>
          {body}
        </Link>
      ) : (
        <div key={l} className={cell}>{body}</div>
      );
    })}
  </div>
);
