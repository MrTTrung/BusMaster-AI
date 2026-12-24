import { apiClient } from '@/lib/api-client';

/* Public site facts (SM-K): whether the public company's data is demo data.
 * Asked once per page load; a failure means "not demo" (no banner). */

let cached: Promise<boolean> | null = null;

export const siteService = {
  isDemo(): Promise<boolean> {
    cached ??= apiClient
      .get<{ is_demo: boolean }>('/api/v1/site', { auth: false })
      .then((w) => w.is_demo === true)
      .catch(() => { cached = null; return false; });
    return cached;
  },
  /** Tests only. */
  reset() { cached = null; },
};
