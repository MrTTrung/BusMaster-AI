import { apiClient } from '@/lib/api-client';
import { publicReview, type PublicReview } from '@/services/reviews';

/* Public showcase (SM-E1), contract §16.7: approved profiles only, no plate,
 * no contact data. Ids are profile ids. */

export interface ShowcaseVehicle {
  id: string; headline: string; description: string | null; amenities: string[]; vehicleType: string; seatCapacity: number;
  brand: string | null; model: string | null; manufactureYear: number | null; ratingAvg: number | null; ratingCount: number;
  /** Demo companies only: the page may show a labelled drawing. */
  isDemo: boolean;
}
export interface ShowcaseDriver {
  id: string; displayName: string; bio: string | null; yearsExperience: number | null; languages: string[];
  ratingAvg: number | null; ratingCount: number; isDemo: boolean; avatar: string | null;
}
export type WithReviews<T> = T & { reviews: PublicReview[] };

/* eslint-disable @typescript-eslint/no-explicit-any -- wire objects mapped field by field */
const vehicle = (w: any): ShowcaseVehicle => ({
  id: w.id, headline: w.headline, description: w.description ?? null, amenities: w.amenities ?? [], vehicleType: w.vehicle_type,
  seatCapacity: w.seat_capacity, brand: w.brand ?? null, model: w.model ?? null, manufactureYear: w.manufacture_year ?? null,
  ratingAvg: w.rating_avg ?? null, ratingCount: w.rating_count ?? 0, isDemo: w.is_demo ?? false,
});
const driver = (w: any): ShowcaseDriver => ({
  id: w.id, displayName: w.display_name, bio: w.bio ?? null, yearsExperience: w.years_experience ?? null, languages: w.languages ?? [],
  ratingAvg: w.rating_avg ?? null, ratingCount: w.rating_count ?? 0, isDemo: w.is_demo ?? false, avatar: w.avatar ?? null,
});
const reviews = (w: any): PublicReview[] => (w.reviews ?? []).map(publicReview);
/* eslint-enable @typescript-eslint/no-explicit-any */

const BASE = '/api/v1/showcase';
const enc = encodeURIComponent;
const PUBLIC = { auth: false }; // public data: a stale session must not log the visitor out

export const showcaseService = {
  async vehicles(filters: { seatsMin?: number; q?: string } = {}) {
    const p = new URLSearchParams();
    if (filters.seatsMin) p.set('seats_min', String(filters.seatsMin));
    if (filters.q?.trim()) p.set('q', filters.q.trim());
    const qs = p.toString();
    return ((await apiClient.get(`${BASE}/vehicles${qs ? `?${qs}` : ''}`, PUBLIC)) as unknown[]).map(vehicle);
  },
  async vehicle(id: string): Promise<WithReviews<ShowcaseVehicle>> {
    const w = await apiClient.get(`${BASE}/vehicles/${enc(id)}`, PUBLIC);
    return { ...vehicle(w), reviews: reviews(w) };
  },
  async drivers() { return ((await apiClient.get(`${BASE}/drivers`, PUBLIC)) as unknown[]).map(driver); },
  async driver(id: string): Promise<WithReviews<ShowcaseDriver>> {
    const w = await apiClient.get(`${BASE}/drivers/${enc(id)}`, PUBLIC);
    return { ...driver(w), reviews: reviews(w) };
  },
};
