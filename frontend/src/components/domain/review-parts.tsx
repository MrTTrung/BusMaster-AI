import { Star } from 'lucide-react';
import { cn } from '@/lib/utils';

/* Star rating, shown with the number so it never relies on colour alone. */

export const Stars = ({ value, count, className }: { value: number | null; count?: number; className?: string }) => {
  if (value === null) return <span className={cn('text-sm text-muted-foreground', className)}>Chưa có đánh giá</span>;
  const full = Math.round(value);
  return (
    <span className={cn('inline-flex items-center gap-1 text-sm', className)} aria-label={`${value.toFixed(1)} trên 5 sao${count !== undefined ? `, ${count} đánh giá` : ''}`}>
      <span className="flex" aria-hidden>
        {[1, 2, 3, 4, 5].map((i) => <Star key={i} className={cn('h-4 w-4', i <= full ? 'fill-amber-400 text-amber-400' : 'text-muted-foreground/40')} />)}
      </span>
      <span className="font-medium tabular-nums" aria-hidden>{value.toFixed(1)}</span>
      {count !== undefined && <span className="text-muted-foreground" aria-hidden>({count})</span>}
    </span>
  );
};

export const StarInput = ({ value, onChange, label }: { value: number; onChange: (v: number) => void; label: string }) => (
  <div role="radiogroup" aria-label={label} className="flex gap-1">
    {[1, 2, 3, 4, 5].map((i) => (
      <button key={i} type="button" role="radio" aria-checked={value === i} aria-label={`${i} sao`} onClick={() => onChange(i)}
        className="rounded p-1 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring">
        <Star className={cn('h-7 w-7 transition-colors', i <= value ? 'fill-amber-400 text-amber-400' : 'text-muted-foreground/40')} aria-hidden />
      </button>
    ))}
  </div>
);
