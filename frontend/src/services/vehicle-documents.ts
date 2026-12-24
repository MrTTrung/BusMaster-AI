import { apiClient } from '@/lib/api-client';

/* Vehicle documents and expiry alerts (SM-D1), contract §16.4. Status and
 * alert level are computed by the backend; nothing is decided here. */

export type DocType = 'REGISTRATION' | 'INSURANCE' | 'INSPECTION' | 'BADGE' | 'TRANSPORT_LICENSE' | 'OTHER';
export type DocStatus = 'PENDING_VERIFICATION' | 'EXPIRED' | 'EXPIRING' | 'VALID';
export type AlertLevel = 'OVERDUE' | 'D1' | 'D7' | 'D15' | 'D30';

export const DOC_TYPE_LABELS: Record<DocType, string> = {
  REGISTRATION: 'Đăng ký xe', INSURANCE: 'Bảo hiểm', INSPECTION: 'Đăng kiểm', BADGE: 'Phù hiệu',
  TRANSPORT_LICENSE: 'Giấy phép kinh doanh vận tải', OTHER: 'Khác',
};
export const DOC_STATUS_LABELS: Record<DocStatus, string> = {
  PENDING_VERIFICATION: 'Chờ xác minh', EXPIRED: 'Hết hạn', EXPIRING: 'Sắp hết hạn', VALID: 'Còn hạn',
};
export const ALERT_LABELS: Record<AlertLevel, string> = {
  OVERDUE: 'Quá hạn', D1: 'Còn ≤ 1 ngày', D7: 'Còn ≤ 7 ngày', D15: 'Còn ≤ 15 ngày', D30: 'Còn ≤ 30 ngày',
};

export interface VehicleDocument {
  id: string; vehicleId: string; vehiclePlate: string; docType: DocType; title: string | null;
  documentNumber: string | null; issuer: string | null; issuedOn: string | null; expiresOn: string | null;
  note: string | null; status: DocStatus; daysLeft: number | null; alert: AlertLevel | null;
  verifiedByName: string | null; verifiedAt: string | null; updatedAt: string;
}
export interface DocumentHistoryEntry { occurredAt: string; action: string; actorName: string | null; actorRole: string | null; changes: Record<string, unknown> | null }
export interface DocumentInput {
  vehicleId: string; docType: DocType; title?: string; documentNumber?: string; issuer?: string;
  issuedOn?: string; expiresOn?: string; note?: string;
}

/* eslint-disable @typescript-eslint/no-explicit-any -- wire objects mapped field by field */
const map = (w: any): VehicleDocument => ({
  id: w.id, vehicleId: w.vehicle_id, vehiclePlate: w.vehicle_plate, docType: w.doc_type, title: w.title ?? null,
  documentNumber: w.document_number ?? null, issuer: w.issuer ?? null, issuedOn: w.issued_on ?? null,
  expiresOn: w.expires_on ?? null, note: w.note ?? null, status: w.status, daysLeft: w.days_left ?? null,
  alert: w.alert ?? null, verifiedByName: w.verified_by_name ?? null, verifiedAt: w.verified_at ?? null, updatedAt: w.updated_at,
});
/* eslint-enable @typescript-eslint/no-explicit-any */

const blank = (v?: string) => (v && v.trim() ? v.trim() : null);
const BASE = '/api/v1/vehicle-documents';

export const validateDocument = (input: DocumentInput): Partial<Record<keyof DocumentInput, string>> => {
  const e: Partial<Record<keyof DocumentInput, string>> = {};
  if (!input.vehicleId) e.vehicleId = 'Chọn xe.';
  if (input.docType === 'OTHER' && !input.title?.trim()) e.title = 'Nhập tên giấy tờ.';
  if (input.issuedOn && input.expiresOn && input.expiresOn < input.issuedOn) e.expiresOn = 'Ngày hết hạn không được trước ngày cấp.';
  return e;
};

export const vehicleDocumentService = {
  async list(params: { vehicleId?: string; status?: DocStatus; alertsOnly?: boolean } = {}) {
    const q = new URLSearchParams();
    if (params.vehicleId) q.set('vehicle_id', params.vehicleId);
    if (params.status) q.set('status', params.status);
    if (params.alertsOnly) q.set('alerts_only', 'true');
    const s = q.toString();
    return ((await apiClient.get(`${BASE}${s ? `?${s}` : ''}`)) as unknown[]).map(map);
  },
  async create(input: DocumentInput) {
    return map(await apiClient.post(BASE, {
      vehicle_id: input.vehicleId, doc_type: input.docType, title: blank(input.title),
      document_number: blank(input.documentNumber), issuer: blank(input.issuer),
      issued_on: blank(input.issuedOn), expires_on: blank(input.expiresOn), note: blank(input.note),
    }));
  },
  async update(id: string, input: Omit<DocumentInput, 'vehicleId' | 'docType'>) {
    const body: Record<string, unknown> = {
      document_number: blank(input.documentNumber), issuer: blank(input.issuer), issued_on: blank(input.issuedOn),
      expires_on: blank(input.expiresOn), note: blank(input.note),
    };
    if (input.title !== undefined) body.title = blank(input.title);
    return map(await apiClient.patch(`${BASE}/${encodeURIComponent(id)}`, body));
  },
  async verify(id: string) { return map(await apiClient.post(`${BASE}/${encodeURIComponent(id)}/verify`, {})); },
  async history(id: string): Promise<DocumentHistoryEntry[]> {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    return ((await apiClient.get(`${BASE}/${encodeURIComponent(id)}/history`)) as any[]).map((h) => ({
      occurredAt: h.occurred_at, action: h.action, actorName: h.actor_name ?? null, actorRole: h.actor_role ?? null, changes: h.changes ?? null,
    }));
  },
};
