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
  <dl
    aria-label={label}
    className={cn(
      'grid grid-cols-2 overflow-hidden rounded-xl border bg-card shadow-xs',
      items.length >= 4 ? 'lg:grid-cols-4' : 'sm:grid-cols-3',
      className
    )}
  >
    {items.map(({ label: l, value, hint, icon: Icon, tone = 'default', to }, i) => {
      const body = (
        <>
          <dt className="flex items-center gap-2 text-xs font-medium text-muted-foreground">
            {Icon && (
              <span className={cn('flex h-6 w-6 items-center justify-center rounded-md', TONE[tone])}>
                <Icon className="h-3.5 w-3.5" aria-hidden="true" />
              </span>
            )}
            {l}
          </dt>
          <dd className="mt-2 text-2xl font-semibold tracking-tight text-foreground font-tabular">
            {value === undefined ? <span className="inline-block h-7 w-10 animate-pulse rounded bg-muted align-middle" aria-label="Đang tải" /> : value === null ? '—' : value}
          </dd>
          {hint && <dd className="mt-0.5 text-xs text-muted-foreground">{hint}</dd>}
        </>
      );
      const cell = cn(
        'block p-4 sm:p-5 border-border',
        // Inner dividers for a 2-column (phone) and 4-column (desktop) grid.
        i % 2 === 1 && 'border-l',
        i >= 2 && 'border-t lg:border-t-0',
        items.length >= 4 && i % 4 !== 0 && 'lg:border-l'
      );
      return to ? (
        <Link key={l} to={to} className={cn(cell, 'transition-colors hover:bg-muted/50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-ring')}>
          {body}
        </Link>
      ) : (
        <div key={l} className={cell}>{body}</div>
      );
    })}
  </dl>
);
