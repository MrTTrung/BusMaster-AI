import * as React from 'react';
import { cn } from '@/lib/utils';

export interface EmptyStateProps {
  icon?: React.ComponentType<{ className?: string }>;
  title: string;
  description?: React.ReactNode;
  /** Optional next action, e.g. a Button. */
  action?: React.ReactNode;
  className?: string;
}

/** Shown only when a request succeeded and returned no rows. Never use it for failures. */
function EmptyState({ icon: Icon, title, description, action, className }: EmptyStateProps) {
  return (
    <div className={cn('flex flex-col items-center justify-center rounded-lg border bg-card px-6 py-16 text-center', className)}>
      {Icon && <Icon className="mb-3 h-10 w-10 text-muted-foreground/50" aria-hidden="true" />}
      <p className="font-medium text-foreground">{title}</p>
      {description && <div className="mt-1 max-w-md text-sm text-muted-foreground">{description}</div>}
      {action && <div className="mt-4">{action}</div>}
    </div>
  );
}

export { EmptyState };
