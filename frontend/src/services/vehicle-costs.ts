import { apiClient } from '@/lib/api-client';

/* Vehicle running costs (ERP-1, decision Q-03), contract §17. Recorded data
 * only: no ledger, no tax treatment. A wrong row is voided, never edited. */

export type CostCategory = 'FUEL' | 'TOLL' | 'OTHER';
export const COST_CATEGORY_LABELS: Record<CostCategory, string> = { FUEL: 'Nhiên liệu', TOLL: 'Cầu đường', OTHER: 'Chi phí khác' };

export interface VehicleCost {
  id: string; vehicleId: string; vehiclePlate: string; category: CostCategory; amount: string; incurredOn: string;
  liters: string | null; odometer: string | null; charterTripId: string | null; rideTripId: string | null; note: string | null;
  status: 'RECORDED' | 'VOIDED'; voidReason: string | null; recordedByName: string; createdAt: string;
}
export interface CostSummary {
  vehicleId: string; vehiclePlate: string; fuel: string; toll: string; other: string; maintenance: string; total: string; fuelLiters: string;
}
export interface CostInput {
  vehicleId: string; category: CostCategory; amount: string; incurredOn: string; liters?: string; odometer?: string; note?: string;
}

/* eslint-disable @typescript-eslint/no-explicit-any -- wire objects mapped field by field */
const cost = (w: any): VehicleCost => ({
  id: w.id, vehicleId: w.vehicle_id, vehiclePlate: w.vehicle_plate, category: w.category, amount: w.amount, incurredOn: w.incurred_on,
  liters: w.liters ?? null, odometer: w.odometer ?? null, charterTripId: w.charter_trip_id ?? null, rideTripId: w.ride_trip_id ?? null,
  note: w.note ?? null, status: w.status, voidReason: w.void_reason ?? null, recordedByName: w.recorded_by_name, createdAt: w.created_at,
});
const summary = (w: any): CostSummary => ({
  vehicleId: w.vehicle_id, vehiclePlate: w.vehicle_plate, fuel: w.fuel, toll: w.toll, other: w.other,
  maintenance: w.maintenance, total: w.total, fuelLiters: w.fuel_liters,
});
/* eslint-enable @typescript-eslint/no-explicit-any */

const BASE = '/api/v1/vehicle-costs';
const qs = (params: Record<string, string | number | boolean | undefined>) => {
  const q = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) if (v !== undefined && v !== '') q.set(k, String(v));
  const s = q.toString();
  return s ? `?${s}` : '';
};
const opt = (v?: string) => (v && v.trim() ? v.trim() : null);

export const vehicleCostService = {
  async list(f: { vehicleId?: string; category?: CostCategory | ''; dateFrom?: string; dateTo?: string; includeVoided?: boolean; skip?: number; limit?: number }) {
    const url = `${BASE}${qs({
      vehicle_id: f.vehicleId, category: f.category || undefined, date_from: f.dateFrom, date_to: f.dateTo,
      include_voided: f.includeVoided || undefined, skip: f.skip ?? 0, limit: f.limit ?? 20,
    })}`;
    const raw = (await apiClient.get(url)) as { items: unknown[]; total: number };
    return { items: raw.items.map(cost), total: raw.total };
  },
  async summary(dateFrom: string, dateTo: string, vehicleId?: string) {
    return ((await apiClient.get(`${BASE}/summary${qs({ date_from: dateFrom, date_to: dateTo, vehicle_id: vehicleId })}`)) as unknown[]).map(summary);
  },
  async create(i: CostInput) {
    return cost(await apiClient.post(BASE, {
      vehicle_id: i.vehicleId, category: i.category, amount: i.amount.trim(), incurred_on: i.incurredOn,
      liters: i.category === 'FUEL' ? opt(i.liters) : null, odometer: opt(i.odometer), note: opt(i.note),
    }));
  },
  async void(id: string, reason: string) { return cost(await apiClient.post(`${BASE}/${encodeURIComponent(id)}/void`, { reason: reason.trim() })); },
};
