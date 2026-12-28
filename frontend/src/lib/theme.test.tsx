import { readFileSync } from 'node:fs';
import { act, cleanup, fireEvent, render, screen } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { ThemeSwitch } from '@/components/layout/theme-switch';
import { THEME_KEY, setThemePreference, startThemeSync } from './theme';

const isDark = () => document.documentElement.classList.contains('dark');
let systemDark = false;
let systemListeners: (() => void)[] = [];
let stop = () => {};

beforeEach(() => {
  systemDark = false;
  systemListeners = [];
  vi.stubGlobal('matchMedia', () => ({
    get matches() { return systemDark; },
    addEventListener: (_: string, f: () => void) => systemListeners.push(f),
    removeEventListener: (_: string, f: () => void) => { systemListeners = systemListeners.filter((x) => x !== f); },
  }));
  localStorage.clear();
  stop = startThemeSync();
});
afterEach(() => { stop(); cleanup(); vi.unstubAllGlobals(); document.documentElement.classList.remove('dark'); });

describe('theme', () => {
  it('is light by default, even when the system is dark', () => {
    systemDark = true;
    startThemeSync()();
    expect(isDark()).toBe(false);
  });

  it('applies and remembers the choice', () => {
    render(<ThemeSwitch />);
    expect((screen.getByRole('radio', { name: 'Sáng' }) as HTMLInputElement).checked).toBe(true);
    fireEvent.click(screen.getByRole('radio', { name: 'Tối' }));
    expect(isDark()).toBe(true);
    expect(localStorage.getItem(THEME_KEY)).toBe('dark');
    expect((screen.getByRole('radio', { name: 'Tối' }) as HTMLInputElement).checked).toBe(true);
  });

  it('follows the system only when asked to', () => {
    act(() => setThemePreference('system'));
    expect(isDark()).toBe(false);
    systemDark = true;
    act(() => systemListeners.forEach((f) => f()));
    expect(isDark()).toBe(true);
  });

  it('follows a change made in another tab', () => {
    localStorage.setItem(THEME_KEY, 'dark');
    act(() => { window.dispatchEvent(new StorageEvent('storage', { key: THEME_KEY })); });
    expect(isDark()).toBe(true);
  });

  // The pre-paint script duplicates the rules above; this keeps the two in step.
  it.each([
    [null, false, false], ['light', true, false], ['dark', false, true], ['system', false, false], ['system', true, true], ['junk', true, false],
  ])('theme-init.js: stored %s, system dark %s -> dark %s', (stored, system, expected) => {
    systemDark = system;
    if (stored) localStorage.setItem(THEME_KEY, stored);
    new Function(readFileSync('public/theme-init.js', 'utf8'))();
    expect(isDark()).toBe(expected);
    startThemeSync()();
    expect(isDark()).toBe(expected);
  });
});
