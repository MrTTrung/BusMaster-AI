import * as React from 'react';
import { Eye, EyeOff } from 'lucide-react';
import { Input, type InputProps } from '@/components/ui/input';
import { cn } from '@/lib/utils';

/** Password input with a show/hide toggle (TASK 22). The toggle never submits the form. */
export const PasswordInput = React.forwardRef<HTMLInputElement, Omit<InputProps, 'type'>>(({ className, ...props }, ref) => {
  const [visible, setVisible] = React.useState(false);
  return (
    <div className="relative">
      <Input ref={ref} type={visible ? 'text' : 'password'} className={cn('pr-10', className)} {...props} />
      <button
        type="button"
        onClick={() => setVisible((v) => !v)}
        aria-label={visible ? 'Ẩn mật khẩu' : 'Hiện mật khẩu'}
        aria-pressed={visible}
        aria-controls={props.id}
        className="absolute inset-y-0 right-0 flex w-10 items-center justify-center rounded-r-md text-muted-foreground transition-colors hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
      >
        {visible ? <EyeOff className="h-4 w-4" aria-hidden="true" /> : <Eye className="h-4 w-4" aria-hidden="true" />}
      </button>
    </div>
  );
});
PasswordInput.displayName = 'PasswordInput';

/**
 * Advisory strength meter. It never blocks submission: the only enforced rules
 * are the backend's (≥ 8 characters, ≤ 72 bytes).
 */
export function PasswordStrength({ value, id }: { value: string; id?: string }) {
  if (!value) return null;
  let score = 0;
  if (value.length >= 8) score++;
  if (value.length >= 12) score++;
  if (/[a-z]/.test(value) && /[A-Z]/.test(value)) score++;
  if (/\d/.test(value)) score++;
  if (/[^A-Za-z0-9]/.test(value)) score++;
  const level = value.length < 8 ? 0 : score <= 2 ? 1 : score <= 3 ? 2 : 3;
  const labels = ['Quá ngắn', 'Yếu', 'Khá', 'Mạnh'];
  const colors = ['bg-rose-500', 'bg-amber-500', 'bg-sky-500', 'bg-emerald-600'];
  return (
    <div id={id} className="space-y-1" aria-live="polite">
      <div className="flex gap-1" aria-hidden="true">
        {[0, 1, 2].map((i) => (
          <span key={i} className={cn('h-1 flex-1 rounded-full bg-muted transition-colors duration-300', (level > i || (level === 0 && i === 0)) && colors[level])} />
        ))}
      </div>
      <p className="text-xs text-muted-foreground">Độ mạnh (tham khảo): <span className="font-medium text-foreground">{labels[level]}</span></p>
    </div>
  );
}
