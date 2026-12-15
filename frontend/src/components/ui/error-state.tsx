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
      className="gap-1.5 border-rose-300 text-rose-800 hover:bg-rose-100 dark:border-rose-800 dark:text-rose-200 dark:hover:bg-rose-950"
    >
      <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" /> {retryLabel}
    </Button>
  );

  if (variant === 'inline') {
    return (
      <div
        role="alert"
        className={cn(
          'flex flex-col gap-3 rounded-lg border border-rose-200 bg-rose-50 p-4 text-sm text-rose-800 sm:flex-row sm:items-center sm:justify-between dark:border-rose-800 dark:bg-rose-950/40 dark:text-rose-300',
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
        'flex flex-col items-center justify-center rounded-lg border border-rose-200 bg-rose-50/60 px-6 py-14 text-center dark:border-rose-800 dark:bg-rose-950/30',
        className
      )}
    >
      <AlertTriangle className="mb-3 h-10 w-10 text-rose-600 dark:text-rose-400" aria-hidden="true" />
      <p className="font-medium text-rose-900 dark:text-rose-200">{title}</p>
      <p className="mt-1 max-w-md text-sm text-rose-800 dark:text-rose-300">{message}</p>
      {retry && <div className="mt-4">{retry}</div>}
    </div>
  );
}

export { ErrorState };
