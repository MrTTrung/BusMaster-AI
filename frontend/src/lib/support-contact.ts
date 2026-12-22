/**
 * Public support contact details come from build configuration only
 * (VITE_SUPPORT_PHONE, VITE_SUPPORT_ZALO_URL). Nothing is shown when they are
 * not set: the previous hardcoded hotline and generic Zalo link were
 * placeholders presented as real (TASK 16 open item, full UI audit P0).
 */
const env = import.meta.env;

const rawPhone = (env.VITE_SUPPORT_PHONE ?? '').trim();
const rawZalo = (env.VITE_SUPPORT_ZALO_URL ?? '').trim();

export interface SupportContact {
  /** Display form, as configured. */
  phone: string | null;
  /** `tel:` href with spaces and dots removed. */
  phoneHref: string | null;
  zaloUrl: string | null;
}

export const supportContact: SupportContact = {
  phone: rawPhone || null,
  phoneHref: rawPhone ? `tel:${rawPhone.replace(/[^\d+]/g, '')}` : null,
  zaloUrl: /^https:\/\//.test(rawZalo) ? rawZalo : null,
};

export const hasSupportContact = Boolean(supportContact.phone || supportContact.zaloUrl);
