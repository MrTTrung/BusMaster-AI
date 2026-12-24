import { apiClient } from '@/lib/api-client';

/* Driver and vehicle public profiles (SM-D2), contract §16.5. The backend runs
 * the workflow and refuses contact data in public text. */

export type ProfileStatus = 'DRAFT' | 'PENDING_REVIEW' | 'APPROVED' | 'REJECTED';
export type ProfileKind = 'vehicles' | 'drivers';
export const PROFILE_STATUS_LABELS: Record<ProfileStatus, string> = {
  DRAFT: 'Bản nháp', PENDING_REVIEW: 'Chờ duyệt', APPROVED: 'Đã duyệt', REJECTED: 'Bị từ chối',
};

export interface VehicleContent { headline: string | null; description: string | null; amenities: string[] }
export interface DriverContent { displayName: string | null; bio: string | null; yearsExperience: number | null; languages: string[] }
export interface Profile<C> {
  id: string; subjectId: string; subjectLabel: string; content: C; published: C | null; status: ProfileStatus;
  publishedAt: string | null; reviewNote: string | null; hasUnpublishedChanges: boolean; updatedAt: string;
}

/* eslint-disable @typescript-eslint/no-explicit-any -- wire objects mapped field by field */
const vehicleContent = (w: any): VehicleContent => ({ headline: w.headline ?? null, description: w.description ?? null, amenities: w.amenities ?? [] });
const driverContent = (w: any): DriverContent => ({
  displayName: w.display_name ?? null, bio: w.bio ?? null, yearsExperience: w.years_experience ?? null, languages: w.languages ?? [],
});
const profile = <C,>(w: any, c: (x: any) => C): Profile<C> => ({
  id: w.id, subjectId: w.subject_id, subjectLabel: w.subject_label, content: c(w.content), published: w.published ? c(w.published) : null,
  status: w.status, publishedAt: w.published_at ?? null, reviewNote: w.review_note ?? null,
  hasUnpublishedChanges: Boolean(w.has_unpublished_changes), updatedAt: w.updated_at,
});
/* eslint-enable @typescript-eslint/no-explicit-any */

const blank = (v: string | null) => (v && v.trim() ? v.trim() : null);
const vehicleBody = (c: VehicleContent) => ({ headline: blank(c.headline), description: blank(c.description), amenities: c.amenities });
const driverBody = (c: DriverContent) => ({
  display_name: blank(c.displayName), bio: blank(c.bio), years_experience: c.yearsExperience, languages: c.languages,
});

// Same checks as the backend (schemas/profile.py): no contact data in public text.
const EMAIL = /[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}/;
const PHONE = /(?:\+?\d[\s.-]?){9,}/;
export const hasContactData = (text: string | null | undefined) => Boolean(text && (EMAIL.test(text) || PHONE.test(text)));

const BASE = '/api/v1/profiles';
const enc = encodeURIComponent;

export const profileService = {
  async listVehicles(status?: ProfileStatus) {
    return ((await apiClient.get(`${BASE}/vehicles${status ? `?status=${status}` : ''}`)) as unknown[]).map((w) => profile(w, vehicleContent));
  },
  async listDrivers(status?: ProfileStatus) {
    return ((await apiClient.get(`${BASE}/drivers${status ? `?status=${status}` : ''}`)) as unknown[]).map((w) => profile(w, driverContent));
  },
  async saveVehicle(vehicleId: string, c: VehicleContent) { return profile(await apiClient.put(`${BASE}/vehicles/${enc(vehicleId)}`, vehicleBody(c)), vehicleContent); },
  async saveDriver(driverId: string, c: DriverContent) { return profile(await apiClient.put(`${BASE}/drivers/${enc(driverId)}`, driverBody(c)), driverContent); },
  async action(kind: ProfileKind, subjectId: string, action: 'submit' | 'approve' | 'reject', reason?: string) {
    const raw = await apiClient.post(`${BASE}/${kind}/${enc(subjectId)}/${action}`, action === 'reject' ? { reason: reason?.trim() } : {});
    return kind === 'vehicles' ? profile(raw, vehicleContent) : profile(raw, driverContent);
  },
  // driver's own profile
  async myProfile() { return profile(await apiClient.get(`${BASE}/me/driver`), driverContent); },
  async saveMyProfile(c: DriverContent) { return profile(await apiClient.put(`${BASE}/me/driver`, driverBody(c)), driverContent); },
  async submitMyProfile() { return profile(await apiClient.post(`${BASE}/me/driver/submit`, {}), driverContent); },
};
