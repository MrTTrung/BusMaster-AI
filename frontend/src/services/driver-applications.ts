import { apiClient } from '@/lib/api-client';
import type { PaginatedResponse } from '@/types/api';

// Driver membership applications (TASK 21). A CUSTOMER applies; only an ADMIN
// reviews. Approval makes the account DRIVER with an INACTIVE driver profile
// that ADMIN/STAFF activate later.

export type ApplicationStatus = 'PENDING' | 'APPROVED' | 'REJECTED' | 'CANCELLED';

export const APPLICATION_STATUS_LABELS: Record<string, string> = {
  PENDING: 'Chờ duyệt',
  APPROVED: 'Đã duyệt',
  REJECTED: 'Bị từ chối',
  CANCELLED: 'Đã hủy',
};

export interface DriverApplication {
  id: string;
  userId: string;
  fullName: string;
  phone: string;
  licenseNumber: string;
  licenseClass: string;
  licenseExpiry: string;
  experienceYears: number;
  note: string | null;
  status: ApplicationStatus;
  decisionReason: string | null;
  reviewedAt: string | null;
  driverId: string | null;
  createdAt: string;
  updatedAt: string;
  // ADMIN view only.
  applicantEmail: string | null;
  applicantRole: string | null;
  reviewerName: string | null;
}

interface DriverApplicationWire {
  id: string;
  user_id: string;
  full_name: string;
  phone: string;
  license_number: string;
  license_class: string;
  license_expiry: string;
  experience_years: number;
  note: string | null;
  status: ApplicationStatus;
  decision_reason: string | null;
  reviewed_at: string | null;
  driver_id: string | null;
  created_at: string;
  updated_at: string;
  applicant_email?: string | null;
  applicant_role?: string | null;
  reviewer_name?: string | null;
}

const mapApplication = (w: DriverApplicationWire): DriverApplication => ({
  id: w.id,
  userId: w.user_id,
  fullName: w.full_name,
  phone: w.phone,
  licenseNumber: w.license_number,
  licenseClass: w.license_class,
  licenseExpiry: w.license_expiry,
  experienceYears: w.experience_years,
  note: w.note ?? null,
  status: w.status,
  decisionReason: w.decision_reason ?? null,
  reviewedAt: w.reviewed_at ?? null,
  driverId: w.driver_id ?? null,
  createdAt: w.created_at,
  updatedAt: w.updated_at,
  applicantEmail: w.applicant_email ?? null,
  applicantRole: w.applicant_role ?? null,
  reviewerName: w.reviewer_name ?? null,
});

export interface ApplicationInput {
  licenseNumber: string;
  licenseClass: string;
  licenseExpiry: string; // YYYY-MM-DD
  experienceYears: number;
  note: string;
}

export const driverApplicationService = {
  async submit(input: ApplicationInput): Promise<DriverApplication> {
    const raw = await apiClient.post<DriverApplicationWire>('/api/v1/driver-applications', {
      license_number: input.licenseNumber.trim(),
      license_class: input.licenseClass,
      license_expiry: input.licenseExpiry,
      experience_years: input.experienceYears,
      note: input.note.trim() || null,
    });
    return mapApplication(raw);
  },

  async listMine(): Promise<DriverApplication[]> {
    const raw = await apiClient.get<DriverApplicationWire[]>('/api/v1/driver-applications/me');
    return (raw || []).map(mapApplication);
  },

  async cancel(id: string): Promise<DriverApplication> {
    return mapApplication(await apiClient.post<DriverApplicationWire>(`/api/v1/driver-applications/${id}/cancel`, {}));
  },

  async list(params: { status?: string; search?: string; skip?: number; limit?: number }): Promise<PaginatedResponse<DriverApplication>> {
    const q = new URLSearchParams();
    if (params.status) q.set('status', params.status);
    if (params.search) q.set('search', params.search);
    if (params.skip !== undefined) q.set('skip', String(params.skip));
    if (params.limit !== undefined) q.set('limit', String(params.limit));
    const query = q.toString();
    const raw = await apiClient.get<PaginatedResponse<DriverApplicationWire>>(
      `/api/v1/admin/driver-applications${query ? `?${query}` : ''}`,
    );
    return {
      items: (raw.items || []).map(mapApplication),
      total: raw.total ?? 0,
      skip: raw.skip ?? 0,
      limit: raw.limit ?? params.limit ?? 50,
    };
  },

  async approve(id: string, note: string): Promise<DriverApplication> {
    return mapApplication(await apiClient.post<DriverApplicationWire>(
      `/api/v1/admin/driver-applications/${id}/approve`, { note: note.trim() || null },
    ));
  },

  async reject(id: string, reason: string): Promise<DriverApplication> {
    return mapApplication(await apiClient.post<DriverApplicationWire>(
      `/api/v1/admin/driver-applications/${id}/reject`, { reason: reason.trim() },
    ));
  },
};
