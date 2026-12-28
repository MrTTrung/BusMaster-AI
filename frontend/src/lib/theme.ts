import { useSyncExternalStore } from 'react';

/**
 * Light / dark / follow-the-system theme. Light is the default. The choice is a
 * display preference kept in localStorage; public/theme-init.js applies the same
 * rules before first paint, so keep the key and the logic in step.
 */
export type ThemePreference = 'light' | 'dark' | 'system';

export const THEME_KEY = 'ai-smart-bus.ui.theme';
export const THEME_LABELS: Record<ThemePreference, string> = { light: 'Sáng', dark: 'Tối', system: 'Theo hệ thống' };

const listeners = new Set<() => void>();
let preference: ThemePreference = read();

function read(): ThemePreference {
  try {
    const stored = localStorage.getItem(THEME_KEY);
    return stored === 'dark' || stored === 'system' ? stored : 'light';
  } catch {
    return 'light';
  }
}

const systemQuery = () => (typeof window.matchMedia === 'function' ? window.matchMedia('(prefers-color-scheme: dark)') : null);

const isDark = () => preference === 'dark' || (preference === 'system' && systemQuery()?.matches === true);

function apply() {
  document.documentElement.classList.toggle('dark', isDark());
  listeners.forEach((notify) => notify());
}

export function setThemePreference(next: ThemePreference) {
  preference = next;
  try {
    localStorage.setItem(THEME_KEY, next);
  } catch {
    /* storage unavailable: the theme still changes for this visit */
  }
  apply();
}

/** Follow the system setting and changes made in other tabs. Call once at start-up. */
export function startThemeSync(): () => void {
  const onStorage = (event: StorageEvent) => {
    if (event.key !== THEME_KEY && event.key !== null) return;
    preference = read();
    apply();
  };
  const query = systemQuery();
  preference = read();
  apply();
  query?.addEventListener('change', apply);
  window.addEventListener('storage', onStorage);
  return () => {
    query?.removeEventListener('change', apply);
    window.removeEventListener('storage', onStorage);
  };
}

const subscribe = (notify: () => void) => {
  listeners.add(notify);
  return () => listeners.delete(notify);
};

export function useTheme() {
  const current = useSyncExternalStore(subscribe, () => preference);
  const dark = useSyncExternalStore(subscribe, isDark);
  return { preference: current, isDark: dark, setPreference: setThemePreference };
}
