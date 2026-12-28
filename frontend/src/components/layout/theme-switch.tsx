import React, { useId } from 'react';
import { Monitor, Moon, Sun } from 'lucide-react';
import { THEME_LABELS, useTheme, type ThemePreference } from '@/lib/theme';
import { cn } from '@/lib/utils';

export const THEME_OPTIONS: { value: ThemePreference; icon: typeof Sun }[] = [
  { value: 'light', icon: Sun },
  { value: 'dark', icon: Moon },
  { value: 'system', icon: Monitor },
];

/** Light / dark / system picker for pages without an account menu. Native radios: arrow keys work as usual. */
export const ThemeSwitch: React.FC<{ className?: string }> = ({ className }) => {
  const name = useId();
  const { preference, setPreference } = useTheme();
  return (
    <fieldset className={cn('inline-flex rounded-lg border bg-muted p-0.5', className)}>
      <legend className="sr-only">Giao diện</legend>
      {THEME_OPTIONS.map(({ value, icon: Icon }) => (
        <label key={value} title={THEME_LABELS[value]} className="cursor-pointer">
          <input
            type="radio"
            name={name}
            value={value}
            checked={preference === value}
            onChange={() => setPreference(value)}
            className="peer sr-only"
          />
          <span className="flex h-9 w-11 items-center justify-center rounded-md text-muted-foreground transition-colors hover:text-foreground peer-checked:bg-card peer-checked:text-foreground peer-checked:shadow-sm peer-focus-visible:ring-2 peer-focus-visible:ring-ring">
            <Icon className="h-4 w-4" aria-hidden="true" />
            <span className="sr-only">{THEME_LABELS[value]}</span>
          </span>
        </label>
      ))}
    </fieldset>
  );
};
