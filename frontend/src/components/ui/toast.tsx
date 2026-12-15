import * as React from 'react';
import { CheckCircle2, X, XCircle, Info } from 'lucide-react';
import { cn } from '@/lib/utils';

/**
 * Lightweight toast system with no extra dependency.
 * - Success/info messages go to a polite live region, errors to an assertive one
 *   (docs/UI_GUIDELINES.md §8: dynamic alerts must be announced).
 * - Toasts report the real outcome of a user action; never use them to
 *   simulate a result the backend did not return.
 */
export type ToastVariant = 'success' | 'error' | 'info';

interface ToastItem {
  id: number;
  variant: ToastVariant;
  message: string;
}

interface ToastContextValue {
  toast: (variant: ToastVariant, message: string) => void;
}

const ToastContext = React.createContext<ToastContextValue | null>(null);

const AUTO_DISMISS_MS = 5000;

const variantStyles: Record<ToastVariant, string> = {
  success:
    'border-emerald-200 bg-emerald-50 text-emerald-800 dark:border-emerald-800 dark:bg-emerald-950 dark:text-emerald-200',
  error: 'border-rose-200 bg-rose-50 text-rose-800 dark:border-rose-800 dark:bg-rose-950 dark:text-rose-200',
  info: 'border-border bg-popover text-popover-foreground',
};

const variantIcon: Record<ToastVariant, React.ComponentType<{ className?: string }>> = {
  success: CheckCircle2,
  error: XCircle,
  info: Info,
};

function ToastProvider({ children }: { children: React.ReactNode }) {
  const [items, setItems] = React.useState<ToastItem[]>([]);
  const nextId = React.useRef(0);
  const timers = React.useRef(new Map<number, number>());

  const dismiss = React.useCallback((id: number) => {
    setItems((current) => current.filter((item) => item.id !== id));
    const timer = timers.current.get(id);
    if (timer !== undefined) {
      window.clearTimeout(timer);
      timers.current.delete(id);
    }
  }, []);

  const toast = React.useCallback(
    (variant: ToastVariant, message: string) => {
      const id = ++nextId.current;
      setItems((current) => [...current.slice(-2), { id, variant, message }]);
      timers.current.set(
        id,
        window.setTimeout(() => dismiss(id), AUTO_DISMISS_MS)
      );
    },
    [dismiss]
  );

  React.useEffect(() => {
    const pending = timers.current;
    return () => pending.forEach((timer) => window.clearTimeout(timer));
  }, []);

  const value = React.useMemo(() => ({ toast }), [toast]);

  const renderRegion = (politeness: 'polite' | 'assertive') => {
    const visible = items.filter((item) => (item.variant === 'error') === (politeness === 'assertive'));
    return (
      <div aria-live={politeness} aria-atomic="false" className="flex flex-col gap-2">
        {visible.map((item) => {
          const Icon = variantIcon[item.variant];
          return (
            <div
              key={item.id}
              className={cn(
                'pointer-events-auto flex w-full items-start gap-2 rounded-lg border p-3 text-sm shadow-lg',
                'motion-safe:animate-in motion-safe:fade-in-0 motion-safe:slide-in-from-bottom-2',
                variantStyles[item.variant]
              )}
            >
              <Icon className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
              <p className="flex-1 font-medium">{item.message}</p>
              <button
                type="button"
                onClick={() => dismiss(item.id)}
                aria-label="Đóng thông báo"
                className="rounded-sm opacity-70 hover:opacity-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
              >
                <X className="h-4 w-4" aria-hidden="true" />
              </button>
            </div>
          );
        })}
      </div>
    );
  };

  return (
    <ToastContext.Provider value={value}>
      {children}
      <div className="pointer-events-none fixed bottom-4 right-4 z-[100] flex w-[calc(100%-2rem)] max-w-sm flex-col gap-2">
        {renderRegion('assertive')}
        {renderRegion('polite')}
      </div>
    </ToastContext.Provider>
  );
}

function useToast(): ToastContextValue {
  const context = React.useContext(ToastContext);
  if (!context) {
    throw new Error('useToast must be used inside <ToastProvider>');
  }
  return context;
}

export { ToastProvider, useToast };
