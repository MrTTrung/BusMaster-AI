import { apiClient } from '@/lib/api-client';
import type { PaginatedResponse } from '@/types/api';

export interface PriceRule {
  id: string;
  vehicleType?: string | null;
  seatCapacity?: number | null;
  rulePayload: Record<string, unknown>;
  isActive: boolean;
  effectiveFrom?: string | null;
  effectiveTo?: string | null;
}

interface PriceRuleWire {
  id: string;
  vehicle_type?: string | null;
  seat_capacity?: number | null;
  rule_payload: Record<string, unknown>;
  is_active: boolean;
  effective_from?: string | null;
  effective_to?: string | null;
}

const mapRule = (wire: PriceRuleWire): PriceRule => ({
  id: wire.id,
  vehicleType: wire.vehicle_type,
  seatCapacity: wire.seat_capacity,
  rulePayload: wire.rule_payload ?? {},
  isActive: wire.is_active,
  effectiveFrom: wire.effective_from,
  effectiveTo: wire.effective_to,
});

export const priceRuleService = {
  async list(): Promise<PaginatedResponse<PriceRule>> {
    const raw = await apiClient.get<PaginatedResponse<PriceRuleWire>>('/api/v1/price-rules?limit=100');
    return { items: (raw.items || []).map(mapRule), total: raw.total ?? 0, skip: raw.skip ?? 0, limit: raw.limit ?? 100 };
  },
  async create(input: {
    vehicleType?: string;
    seatCapacity?: number;
    rulePayload: Record<string, unknown>;
    isActive: boolean;
    effectiveFrom?: string;
    effectiveTo?: string;
  }): Promise<PriceRule> {
    const raw = await apiClient.post<PriceRuleWire>('/api/v1/price-rules', {
      vehicle_type: input.vehicleType || null,
      seat_capacity: input.seatCapacity ?? null,
      rule_payload: input.rulePayload,
      is_active: input.isActive,
      effective_from: input.effectiveFrom || null,
      effective_to: input.effectiveTo || null,
    });
    return mapRule(raw);
  },
  async update(id: string, input: {
    rulePayload?: Record<string, unknown>;
    effectiveFrom?: string | null;
    effectiveTo?: string | null;
  }): Promise<PriceRule> {
    const payload: Record<string, unknown> = {};
    if (input.rulePayload !== undefined) payload.rule_payload = input.rulePayload;
    if (input.effectiveFrom !== undefined) payload.effective_from = input.effectiveFrom;
    if (input.effectiveTo !== undefined) payload.effective_to = input.effectiveTo;
    return mapRule(await apiClient.put<PriceRuleWire>(`/api/v1/price-rules/${id}`, payload));
  },
  async setActive(id: string, isActive: boolean): Promise<PriceRule> {
    return mapRule(await apiClient.patch<PriceRuleWire>(`/api/v1/price-rules/${id}/status`, { is_active: isActive }));
  },
};
