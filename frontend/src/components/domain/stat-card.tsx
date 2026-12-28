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
        return 'bg-success-subtle text-success-text border-success-border';
      case 'warning':
        return 'bg-warning-subtle text-warning-text border-warning-border';
      case 'danger':
        return 'bg-danger-subtle text-danger-text border-danger-border';
      case 'primary':
        return 'bg-primary/10 text-primary border-primary/20';
      default:
        return 'bg-muted text-muted-foreground border-border';
    }
  };

  return (
    <Card className={cn('relative overflow-hidden transition-shadow duration-fast hover:shadow-md', className)}>
      <CardContent className="p-5">
        <div className="flex items-center justify-between">
          <p className="text-xs font-medium text-muted-foreground">{title}</p>
          <div className={cn('flex h-10 w-10 items-center justify-center rounded-lg border shadow-xs', getIconContainerStyle())}>
            <Icon className="h-5 w-5" aria-hidden="true" />
          </div>
        </div>

        <div className="mt-2 flex items-baseline gap-2">
          <span className="font-tabular text-2xl font-bold tracking-tight text-foreground">{value}</span>
        </div>

        {change && (
          <div className="mt-2 flex items-center text-xs">
            {change.trend === 'up' && <TrendingUp className="mr-1 h-3.5 w-3.5 text-success-text" />}
            {change.trend === 'down' && <TrendingDown className="mr-1 h-3.5 w-3.5 text-danger-text" />}
            {change.trend === 'neutral' && <Minus className="mr-1 h-3.5 w-3.5 text-muted-foreground" />}
            <span
              className={cn(
                'font-medium mr-1',
                change.trend === 'up' && 'text-success-text',
                change.trend === 'down' && 'text-danger-text',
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
