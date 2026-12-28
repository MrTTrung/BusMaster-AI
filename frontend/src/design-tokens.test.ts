import { readFileSync } from 'node:fs';
import { describe, expect, it } from 'vitest';
import { cn } from '@/lib/utils';

// Contrast of every text/background pair in the design tokens, read from the real CSS.
const css = readFileSync('src/index.css', 'utf8').replace(/\r\n/g, '\n');
const block = (selector: string) => {
  const start = css.indexOf(`  ${selector} {`);
  return css.slice(start, css.indexOf('\n  }', start));
};
type Rgb = [number, number, number];
const tokens = (source: string) => {
  const out: Record<string, Rgb> = {};
  for (const [, name, h, s, l] of source.matchAll(/--([\w-]+): ([\d.]+) ([\d.]+)% ([\d.]+)%;/g)) {
    const [hue, sat, light] = [Number(h), Number(s) / 100, Number(l) / 100];
    const f = (n: number) => {
      const k = (n + hue / 30) % 12;
      return light - sat * Math.min(light, 1 - light) * Math.max(-1, Math.min(k - 3, 9 - k, 1));
    };
    out[name] = [f(0), f(8), f(4)];
  }
  return out;
};
const luminance = (rgb: Rgb) => {
  const [r, g, b] = rgb.map((v) => (v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4));
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
};
const contrast = (a: Rgb, b: Rgb) => {
  const [x, y] = [luminance(a), luminance(b)];
  return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05);
};

const TONES = ['success', 'warning', 'danger', 'info', 'active', 'ai', 'neutral'];
const SURFACES = ['background', 'card', 'popover', 'muted'];
const TEXT_PAIRS = [
  ...SURFACES.flatMap((s) => [['foreground', s], ['muted-foreground', s], ['primary', s]]),
  ['card-foreground', 'card'], ['popover-foreground', 'popover'], ['secondary-foreground', 'secondary'],
  ['accent-foreground', 'accent'], ['primary-foreground', 'primary'], ['destructive-foreground', 'destructive'],
  ...TONES.flatMap((t) => [[`${t}-foreground`, t], [`${t}-text`, `${t}-subtle`], [`${t}-text`, 'card'], [`${t}-text`, 'background']]),
];

describe.each([['light', ':root'], ['dark', '.dark']])('design tokens, %s theme', (_name, selector) => {
  const t = tokens(block(selector));

  it.each(TEXT_PAIRS)('text %s on %s is at least 4.5:1', (fg, bg) => {
    expect(contrast(t[fg], t[bg])).toBeGreaterThanOrEqual(4.5);
  });

  it.each([['input', 'card'], ['input', 'background'], ['ring', 'card'], ['ring', 'background']])('%s on %s is at least 3:1', (a, b) => {
    expect(contrast(t[a], t[b])).toBeGreaterThanOrEqual(3);
  });
});

it('defines the same tokens in both themes', () => {
  expect(Object.keys(tokens(block('.dark'))).sort()).toEqual(Object.keys(tokens(block(':root'))).sort());
});

it('keeps the brand blue #1E40AF as the primary colour', () => {
  expect(tokens(block(':root')).primary.map((v) => Math.round(v * 255))).toEqual([0x1e, 0x40, 0xaf]);
});

it('loads fonts from our own origin only', () => {
  const sources = [readFileSync('index.html', 'utf8'), css, readFileSync('src/styles/fonts.css', 'utf8')].join('\n');
  expect(sources).not.toMatch(/https?:\/\//);
});

it('merges a named text style as a size, not as a colour', () => {
  expect(cn('text-sm text-foreground', 'text-h1')).toBe('text-foreground text-h1');
});
