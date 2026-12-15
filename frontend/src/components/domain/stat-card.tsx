import React from 'react';
import { Card, CardContent } from '@/components/ui/card';
import { cn } from '@/lib/utils';
import { TrendingUp, TrendingDown, Minus } from 'lucide-react';

export interface StatCardProps {
  title: string;
  value: string | number;
  change?: {
    value: number;
    trend: 'up' | 'down' | 'neutral';
    label: string;
  };
  icon: React.ComponentType<{ className?: string }>;
  variant?: 'default' | 'success' | 'warning' | 'danger' | 'primary';
  subtitle?: string;
  className?: string;
}

export const StatCard: React.FC<StatCardProps> = ({
  title,
  value,
  change,
  icon: Icon,
  variant = 'default',
  subtitle,
  className,
}) => {
  const getIconContainerStyle = () => {
    switch (variant) {
      case 'success':
        return 'bg-emerald-50 text-emerald-600 dark:bg-emerald-950/40 dark:text-emerald-400 border-emerald-200 dark:border-emerald-800';
      case 'warning':
        return 'bg-amber-50 text-amber-600 dark:bg-amber-950/40 dark:text-amber-400 border-amber-200 dark:border-amber-800';
      case 'danger':
        return 'bg-rose-50 text-rose-600 dark:bg-rose-950/40 dark:text-rose-400 border-rose-200 dark:border-rose-800';
      case 'primary':
        return 'bg-blue-50 text-blue-600 dark:bg-blue-950/40 dark:text-blue-400 border-blue-200 dark:border-blue-800';
      default:
        return 'bg-muted text-muted-foreground border-border';
    }
  };

  return (
    <Card className={cn('relative overflow-hidden transition-shadow duration-200 hover:shadow-md', className)}>
      <CardContent className="p-5">
        <div className="flex items-center justify-between">
          <p className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">{title}</p>
          <div className={cn('flex h-10 w-10 items-center justify-center rounded-lg border shadow-xs', getIconContainerStyle())}>
            <Icon className="h-5 w-5" />
          </div>
        </div>

        <div className="mt-2 flex items-baseline gap-2">
          <span className="font-tabular text-2xl font-bold tracking-tight text-foreground">{value}</span>
        </div>

        {change && (
          <div className="mt-2 flex items-center text-xs">
            {change.trend === 'up' && <TrendingUp className="mr-1 h-3.5 w-3.5 text-emerald-600" />}
            {change.trend === 'down' && <TrendingDown className="mr-1 h-3.5 w-3.5 text-rose-600" />}
            {change.trend === 'neutral' && <Minus className="mr-1 h-3.5 w-3.5 text-muted-foreground" />}
            <span
              className={cn(
                'font-medium mr-1',
                change.trend === 'up' && 'text-emerald-600 dark:text-emerald-400',
                change.trend === 'down' && 'text-rose-600 dark:text-rose-400',
                change.trend === 'neutral' && 'text-muted-foreground'
              )}
            >
              {change.trend === 'up' ? '+' : ''}
              {change.value}%
            </span>
            <span className="text-muted-foreground">{change.label}</span>
          </div>
        )}

        {subtitle && !change && (
          <p className="mt-2 text-xs text-muted-foreground">{subtitle}</p>
        )}
      </CardContent>
    </Card>
  );
};
