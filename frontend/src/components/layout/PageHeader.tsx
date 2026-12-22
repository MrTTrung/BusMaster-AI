import React from 'react';
import { Link } from 'react-router-dom';
import { ChevronRight } from 'lucide-react';
import { cn } from '@/lib/utils';

export interface Crumb {
  label: string;
  to?: string;
}

interface PageHeaderProps {
  title: React.ReactNode;
  description?: React.ReactNode;
  /** Trail before the current page; the title is appended as the current item. */
  breadcrumb?: Crumb[];
  actions?: React.ReactNode;
  className?: string;
}

/**
 * The one page header used by every admin page: breadcrumb, h1, description
 * and an actions slot that wraps under the title on narrow screens.
 */
export const PageHeader: React.FC<PageHeaderProps> = ({ title, description, breadcrumb, actions, className }) => (
  <header className={cn('flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between', className)}>
    <div className="min-w-0 space-y-1.5 sm:min-w-[16rem] sm:flex-1">
      {breadcrumb && breadcrumb.length > 0 && (
        <nav aria-label="Breadcrumb">
          <ol className="flex flex-wrap items-center gap-1 text-xs text-muted-foreground">
            {breadcrumb.map((c) => (
              <li key={c.label} className="flex items-center gap-1">
                {c.to ? (
                  <Link to={c.to} className="rounded-sm hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring">
                    {c.label}
                  </Link>
                ) : (
                  <span>{c.label}</span>
                )}
                <ChevronRight className="h-3 w-3" aria-hidden="true" />
              </li>
            ))}
            <li aria-current="page" className="font-medium text-foreground">
              {typeof title === 'string' ? title : null}
            </li>
          </ol>
        </nav>
      )}
      <h1 className="text-2xl font-semibold tracking-tight text-foreground">{title}</h1>
      {description && <p className="max-w-3xl text-sm text-muted-foreground">{description}</p>}
    </div>
    {actions && <div className="flex min-w-0 flex-wrap items-center gap-2 sm:justify-end">{actions}</div>}
  </header>
);
