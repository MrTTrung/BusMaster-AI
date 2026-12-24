import { apiClient } from '@/lib/api-client';

/* Trip reviews (SM-E2), contract §16.6. Only the customer of a completed trip
 * can review it, once per subject (vehicle, driver). ADMIN hides or restores. */

export type ReviewSource = 'ride' | 'charter';
export type ReviewSubject = 'VEHICLE' | 'DRIVER';
export type ReviewStatus = 'VISIBLE' | 'HIDDEN';
export const SUBJECT_LABELS: Record<ReviewSubject, string> = { VEHICLE: 'Xe', DRIVER: 'Tài xế' };

export interface EligibleTrip {
  source: ReviewSource; sourceId: string; title: string; completedAt: string | null;
  vehicleReviewed: boolean; driverReviewed: boolean;
}
export interface Review {
  id: string; subjectType: ReviewSubject; subjectLabel: string; source: ReviewSource; sourceId: string;
  rating: number; comment: string | null; status: ReviewStatus; hiddenReason: string | null; createdAt: string;
}
export interface PublicReview { rating: number; comment: string | null; createdAt: string }

/* eslint-disable @typescript-eslint/no-explicit-any -- wire objects mapped field by field */
const eligible = (w: any): EligibleTrip => ({
  source: w.source, sourceId: w.source_id, title: w.title, completedAt: w.completed_at ?? null,
  vehicleReviewed: Boolean(w.vehicle_reviewed), driverReviewed: Boolean(w.driver_reviewed),
});
const review = (w: any): Review => ({
  id: w.id, subjectType: w.subject_type, subjectLabel: w.subject_label, source: w.source, sourceId: w.source_id,
  rating: w.rating, comment: w.comment ?? null, status: w.status, hiddenReason: w.hidden_reason ?? null, createdAt: w.created_at,
});
export const publicReview = (w: any): PublicReview => ({ rating: w.rating, comment: w.comment ?? null, createdAt: w.created_at });
/* eslint-enable @typescript-eslint/no-explicit-any */

const BASE = '/api/v1/reviews';

export const reviewService = {
  async eligible() { return ((await apiClient.get(`${BASE}/eligible`)) as unknown[]).map(eligible); },
  async mine() { return ((await apiClient.get(`${BASE}/mine`)) as unknown[]).map(review); },
  async create(trip: EligibleTrip, subject: ReviewSubject, rating: number, comment: string) {
    return review(await apiClient.post(BASE, {
      source: trip.source, source_id: trip.sourceId, subject, rating, comment: comment.trim() || null,
    }));
  },
  async list(status?: ReviewStatus) { return ((await apiClient.get(`${BASE}${status ? `?status=${status}` : ''}`)) as unknown[]).map(review); },
  async hide(id: string, reason: string) { return review(await apiClient.post(`${BASE}/${encodeURIComponent(id)}/hide`, { reason: reason.trim() })); },
  async unhide(id: string) { return review(await apiClient.post(`${BASE}/${encodeURIComponent(id)}/unhide`, {})); },
};
