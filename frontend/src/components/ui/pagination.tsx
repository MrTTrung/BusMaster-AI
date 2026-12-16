import { ChevronLeft, ChevronRight } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { cn } from '@/lib/utils';

export interface PaginationProps {
  /** Zero-based page index. */
  page: number;
  pageSize: number;
  /** Total rows reported by the API for the current filters. */
  total: number;
  onPageChange: (page: number) => void;
  disabled?: boolean;
  /** Noun for the counted rows, e.g. "xe", "tài xế". */
  itemLabel?: string;
  className?: string;
}

/** Server-side pagination bar driven by the API's skip/limit/total. */
function Pagination({ page, pageSize, total, onPageChange, disabled, itemLabel = 'mục', className }: PaginationProps) {
  if (total <= 0) return null;
  const pageCount = Math.max(1, Math.ceil(total / pageSize));
  const from = page * pageSize + 1;
  const to = Math.min(total, (page + 1) * pageSize);

  return (
    <nav aria-label="Phân trang" className={cn('flex flex-col sm:flex-row items-center justify-between gap-2 text-xs text-muted-foreground', className)}>
      <p aria-live="polite">
        {from}–{to} / {total} {itemLabel}
      </p>
      {pageCount > 1 && (
        <div className="flex items-center gap-2">
          <Button variant="outline" size="sm" className="h-8 gap-1" disabled={disabled || page === 0}
            onClick={() => onPageChange(page - 1)} aria-label="Trang trước">
            <ChevronLeft className="h-3.5 w-3.5" aria-hidden="true" /> Trước
          </Button>
          <span>Trang {page + 1}/{pageCount}</span>
          <Button variant="outline" size="sm" className="h-8 gap-1" disabled={disabled || page >= pageCount - 1}
            onClick={() => onPageChange(page + 1)} aria-label="Trang sau">
            Sau <ChevronRight className="h-3.5 w-3.5" aria-hidden="true" />
          </Button>
        </div>
      )}
    </nav>
  );
}

export { Pagination };
