import { AlertTriangle, RefreshCw } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { cn } from '@/lib/utils';

export interface ErrorStateProps {
  title?: string;
  message: string;
  onRetry?: () => void;
  retryLabel?: string;
  /** "inline" is a banner row; "block" replaces the content area. */
  variant?: 'inline' | 'block';
  className?: string;
}

/** A failed request. Announced via role="alert"; offers a retry when possible. */
function ErrorState({
  title = 'Không tải được dữ liệu',
  message,
  onRetry,
  retryLabel = 'Thử lại',
  variant = 'block',
  className,
}: ErrorStateProps) {
  const retry = onRetry && (
    <Button
      size="sm"
      variant="outline"
      onClick={onRetry}
      className="gap-1.5 border-danger-border text-danger-text hover:bg-danger-border/40 hover:text-danger-text"
    >
      <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" /> {retryLabel}
    </Button>
  );

  if (variant === 'inline') {
    return (
      <div
        role="alert"
        className={cn(
          'flex flex-col gap-3 rounded-lg border border-danger-border bg-danger-subtle p-4 text-sm text-danger-text sm:flex-row sm:items-center sm:justify-between',
          className
        )}
      >
        <div className="flex items-start gap-2">
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
          <p>
            <span className="font-semibold">{title}.</span> {message}
          </p>
        </div>
        {retry}
      </div>
    );
  }

  return (
    <div
      role="alert"
      className={cn(
        'flex flex-col items-center justify-center rounded-xl border border-danger-border bg-danger-subtle px-6 py-14 text-center',
        className
      )}
    >
      <AlertTriangle className="mb-3 h-10 w-10 text-danger" aria-hidden="true" />
      <p className="font-medium text-danger-text">{title}</p>
      <p className="mt-1 max-w-md text-sm text-danger-text">{message}</p>
      {retry && <div className="mt-4">{retry}</div>}
    </div>
  );
}

export { ErrorState };
