import { type ClassValue, clsx } from 'clsx';
import { extendTailwindMerge } from 'tailwind-merge';

// The named text styles in tailwind.config.ts are sizes. Without this,
// tailwind-merge would read `text-h1` as a colour and drop it next to `text-foreground`.
const twMerge = extendTailwindMerge({
  extend: {
    classGroups: {
      'font-size': [{ text: ['display', 'h1', 'h2', 'h3', 'body', 'label', 'caption', 'stat'] }],
    },
  },
});

/**
 * Combines tailwind and conditional class names safely
 */
export function cn(...inputs: ClassValue[]): string {
  return twMerge(clsx(inputs));
}

/**
 * Formats a numeric amount to Vietnamese Dong standard currency string
 * Example: 7500000 -> "7.500.000 ₫"
 */
export function formatVND(amount: number | null | undefined): string {
  if (amount === null || amount === undefined || isNaN(amount)) {
    return '0 ₫';
  }
  return new Intl.NumberFormat('vi-VN').format(amount) + ' ₫';
}

/**
 * Formats an API money value (Decimal string such as "1500000.50", or a
 * number) as VND without going through floating point: "1.500.000,5 ₫".
 * null/undefined/empty -> "—" (never "0 ₫"). Trailing zero decimals are
 * dropped; non-zero decimals are kept exactly. Unparseable input is shown as-is.
 */
export function formatMoney(value: string | number | null | undefined): string {
  if (value === null || value === undefined) return '—';
  const text = String(value).trim();
  if (!text) return '—';
  const m = /^(-?)(\d+)(?:\.(\d+))?$/.exec(text);
  if (!m) return text;
  const intPart = m[2].replace(/^0+(?=\d)/, '').replace(/\B(?=(\d{3})+(?!\d))/g, '.');
  const fraction = (m[3] ?? '').replace(/0+$/, '');
  return `${m[1]}${intPart}${fraction ? `,${fraction}` : ''} ₫`;
}

/**
 * Formats and standardizes vehicle license plate
 */
export function formatPlate(plate: string): string {
  if (!plate) return '';
  return plate.toUpperCase().trim();
}

/**
 * Formats Vietnamese phone number to readable spacing
 * Example: "0912345678" -> "0912 345 678"
 */
export function formatPhone(phone: string): string {
  if (!phone) return '';
  const cleaned = phone.replace(/\D/g, '');
  if (cleaned.length === 10) {
    return `${cleaned.slice(0, 4)} ${cleaned.slice(4, 7)} ${cleaned.slice(7)}`;
  }
  return phone;
}

/** Business timezone (BUSINESS_DECISION_MATRIX D-09): display in Asia/Ho_Chi_Minh. */
export const BUSINESS_TIME_ZONE = 'Asia/Ho_Chi_Minh';

const VN_PARTS = new Intl.DateTimeFormat('en-GB', {
  timeZone: BUSINESS_TIME_ZONE,
  year: 'numeric',
  month: '2-digit',
  day: '2-digit',
  hour: '2-digit',
  minute: '2-digit',
  hourCycle: 'h23',
});

function vnParts(iso: string): Record<string, string> | null {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return null;
  return Object.fromEntries(VN_PARTS.formatToParts(d).map((p) => [p.type, p.value]));
}

/** Offset (ms) of the business timezone at an instant, from the IANA database. */
function businessOffsetMs(instantMs: number): number {
  const p = Object.fromEntries(VN_PARTS.formatToParts(new Date(instantMs)).map((x) => [x.type, x.value]));
  const wallAsUtc = Date.UTC(+p.year, +p.month - 1, +p.day, +p.hour, +p.minute);
  return wallAsUtc - Math.floor(instantMs / 60000) * 60000;
}

/**
 * Interprets a datetime-local value ("YYYY-MM-DDTHH:mm") as wall-clock time in
 * the business timezone (D-09) and returns the UTC ISO instant. The browser's
 * own timezone is ignored. Returns null for an empty or malformed value.
 */
export function businessInputToIso(value: string | null | undefined): string | null {
  const m = /^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2})$/.exec((value ?? '').trim());
  if (!m) return null;
  const wallAsUtc = Date.UTC(+m[1], +m[2] - 1, +m[3], +m[4], +m[5]);
  let instant = wallAsUtc - businessOffsetMs(wallAsUtc);
  instant = wallAsUtc - businessOffsetMs(instant); // settles offset changes, if any
  return new Date(instant).toISOString();
}

/** ISO instant -> "YYYY-MM-DDTHH:mm" in the business timezone, for datetime-local inputs. */
export function isoToBusinessInput(iso: string | null | undefined): string {
  if (!iso) return '';
  const p = vnParts(iso);
  return p ? `${p.year}-${p.month}-${p.day}T${p.hour}:${p.minute}` : '';
}

/**
 * Formats a date-time ISO string in the business timezone (Asia/Ho_Chi_Minh),
 * independent of the browser's timezone.
 * Example: "2026-11-04T23:00:00Z" -> "05/11/2026 06:00"
 */
export function formatDateTime(iso: string | undefined | null): string {
  if (!iso) return '—';
  const p = vnParts(iso);
  return p ? `${p.day}/${p.month}/${p.year} ${p.hour}:${p.minute}` : iso;
}

/**
 * Formats a date ISO string to DD/MM/YYYY
 */
export function formatDate(iso: string | undefined | null): string {
  if (!iso) return '—';
  // A plain calendar date ("2027-12-31") has no time zone: print it as is.
  const plain = /^(\d{4})-(\d{2})-(\d{2})$/.exec(iso);
  if (plain) return `${plain[3]}/${plain[2]}/${plain[1]}`;
  const p = vnParts(iso);
  return p ? `${p.day}/${p.month}/${p.year}` : iso;
}

/**
 * Returns a relative time string for notifications
 */
export function formatRelativeTime(iso: string): string {
  const now = new Date();
  const then = new Date(iso);
  const diffMs = now.getTime() - then.getTime();
  const diffMin = Math.floor(diffMs / 60000);
  if (diffMin < 1) return 'Vừa xong';
  if (diffMin < 60) return `${diffMin} phút trước`;
  const diffH = Math.floor(diffMin / 60);
  if (diffH < 24) return `${diffH} giờ trước`;
  const diffD = Math.floor(diffH / 24);
  return `${diffD} ngày trước`;
}

/**
 * Checks if a date string is within N days from today
 */
export function isExpiringSoon(dateStr: string | null | undefined, withinDays = 30): boolean {
  if (!dateStr) return false; // no date recorded: unknown, not "expiring"
  const today = new Date();
  const target = new Date(dateStr);
  const diffMs = target.getTime() - today.getTime();
  const diffDays = Math.floor(diffMs / (1000 * 60 * 60 * 24));
  return diffDays >= 0 && diffDays <= withinDays;
}

/**
 * Checks if a date string is already expired
 */
export function isExpired(dateStr: string | null | undefined): boolean {
  if (!dateStr) return false; // no date recorded: unknown, not "expired"
  return new Date(dateStr) < new Date();
}

/**
 * Truncates a string to maxLength with ellipsis
 */
export function truncate(str: string, maxLength: number): string {
  if (str.length <= maxLength) return str;
  return str.slice(0, maxLength) + '…';
}

/**
 * Decimal string (e.g. "1500000.50", at most 2 decimals) -> integer cents as
 * bigint, so money can be compared without floating point. Returns null for
 * anything that is not a plain non-negative decimal.
 */
export function decimalToCents(value: string | null | undefined): bigint | null {
  if (value === null || value === undefined) return null;
  const m = /^(\d+)(?:\.(\d{1,2}))?$/.exec(value.trim());
  if (!m) return null;
  return BigInt(m[1]) * 100n + BigInt((m[2] ?? '').padEnd(2, '0'));
}
