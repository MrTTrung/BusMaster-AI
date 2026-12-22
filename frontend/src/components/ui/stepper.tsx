import { Check } from 'lucide-react';
import { cn } from '@/lib/utils';

export interface StepperProps {
  steps: string[];
  /** Zero-based index of the current step. */
  current: number;
  className?: string;
}

/** Progress indicator for multi-step forms (TASK 22). Read-only: steps are changed by the form's own buttons. */
export function Stepper({ steps, current, className }: StepperProps) {
  return (
    <ol className={cn('flex items-center gap-2', className)} aria-label={`Bước ${current + 1} trên ${steps.length}`}>
      {steps.map((label, i) => {
        const done = i < current;
        const active = i === current;
        return (
          <li key={label} className="flex min-w-0 flex-1 items-center gap-2" aria-current={active ? 'step' : undefined}>
            <span className={cn(
              'flex h-7 w-7 shrink-0 items-center justify-center rounded-full text-xs font-semibold transition-colors duration-300',
              done && 'bg-brand-navy text-white',
              active && 'bg-brand-blue text-white ring-4 ring-brand-blue/15',
              !done && !active && 'border border-slate-300 bg-white text-slate-500 dark:bg-card',
            )}>
              {done ? <Check className="h-3.5 w-3.5" aria-hidden="true" /> : i + 1}
            </span>
            <span className={cn('truncate text-xs font-medium sm:text-sm', active ? 'text-foreground' : 'text-muted-foreground', !active && 'hidden sm:inline')}>
              {label}
              {done && <span className="sr-only"> (đã xong)</span>}
            </span>
            {i < steps.length - 1 && <span aria-hidden="true" className={cn('h-px flex-1 transition-colors duration-300', done ? 'bg-brand-navy' : 'bg-slate-200 dark:bg-border')} />}
          </li>
        );
      })}
    </ol>
  );
}
