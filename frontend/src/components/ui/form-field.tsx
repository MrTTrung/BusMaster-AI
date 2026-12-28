import * as React from 'react';
import { AlertCircle } from 'lucide-react';
import { cn } from '@/lib/utils';

export interface FieldControlProps {
  id: string;
  'aria-invalid'?: boolean;
  'aria-describedby'?: string;
  error?: boolean;
}

export interface FormFieldProps {
  id: string;
  label: React.ReactNode;
  required?: boolean;
  hint?: React.ReactNode;
  error?: string | null;
  className?: string;
  /** Extra content on the label row (e.g. a link). */
  labelAside?: React.ReactNode;
  /** Render prop receives the props that wire the control to its label, hint and error. */
  children: (control: FieldControlProps) => React.ReactNode;
}

/** Label + control + hint/error with the ARIA wiring done once (TASK 22). */
export function FormField({ id, label, required, hint, error, className, labelAside, children }: FormFieldProps) {
  const hintId = hint ? `${id}-hint` : undefined;
  const errorId = error ? `${id}-error` : undefined;
  const describedBy = [errorId, hintId].filter(Boolean).join(' ') || undefined;
  return (
    <div className={cn('space-y-1.5', className)}>
      <div className="flex items-baseline justify-between gap-2">
        <label htmlFor={id} className="text-sm font-medium text-foreground">
          {label}
          {required && <span className="ml-0.5 text-danger-text" aria-hidden="true">*</span>}
        </label>
        {labelAside}
      </div>
      {children({ id, 'aria-invalid': error ? true : undefined, 'aria-describedby': describedBy, error: Boolean(error) })}
      {error ? (
        <p id={errorId} className="flex items-start gap-1 text-xs text-danger-text">
          <AlertCircle className="mt-px h-3.5 w-3.5 shrink-0" aria-hidden="true" />
          {error}
        </p>
      ) : hint ? (
        <p id={hintId} className="text-xs text-muted-foreground">{hint}</p>
      ) : null}
    </div>
  );
}

/** A form-level message (error or success) announced to screen readers. */
export function FormAlert({ tone = 'error', children }: { tone?: 'error' | 'success' | 'info'; children: React.ReactNode }) {
  const styles = {
    error: 'border-danger-border bg-danger-subtle text-danger-text',
    success: 'border-success-border bg-success-subtle text-success-text',
    info: 'border-info-border bg-info-subtle text-info-text',
  }[tone];
  return (
    <div role={tone === 'error' ? 'alert' : 'status'} className={cn('rounded-lg border px-3.5 py-2.5 text-sm', styles)}>
      {children}
    </div>
  );
}
