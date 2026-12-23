import { apiClient } from '@/lib/api-client';

/**
 * Wire types for GET /api/v1/bookings/analytics and POST /api/v1/ai/booking-analytics/ask
 * (TASK 20), mirrored from backend/app/schemas/booking_analytics.py.
 * Money values are Decimal strings; dates are Asia/Ho_Chi_Minh calendar dates.
 */

export type DateBasis = 'created' | 'departure';

export interface CountItem { key: string; label: string; count: number }
export interface DayCount { date: string; count: number }

export interface PriceByStatus {
  status: string;
  quoted_count: number;
  quoted_sum: string;
  confirmed_count: number;
  confirmed_sum: string;
}

export interface BookingBrief {
  id: string;
  status: string;
  created_at: string;
  departure_time: string;
  pickup_address: string;
  destination: string;
  passenger_count: number;
  requested_seat_capacity: number;
}

export interface ConflictPair {
  trip_id: string;
  other_trip_id: string;
  shared: 'vehicle' | 'driver' | 'vehicle+driver';
  departure_time: string;
}

export interface AnalyticsFlag {
  kind: string;
  label: string;
  count: number;
  explanation: string;
  booking_ids: string[];
}

export interface BookingAnalytics {
  date_from: string;
  date_to: string;
  basis: DateBasis;
  timezone: string;
  generated_at: string;
  total_bookings: number;
  passengers_total: number;
  passengers_avg: string | null;
  by_status: CountItem[];
  by_day: DayCount[];
  by_weekday: CountItem[];
  by_departure_hour: CountItem[];
  seat_demand: CountItem[];
  vehicle_type_demand: CountItem[];
  price_by_status: PriceByStatus[];
  confirmed_price_sum_excluding_cancelled: string;
  pending_total: number;
  pending_oldest: BookingBrief[];
  upcoming_without_trip_total: number;
  upcoming_without_trip: BookingBrief[];
  trip_conflicts: ConflictPair[];
  flags: AnalyticsFlag[];
  notes: string[];
}

export interface CitedMetric { key: string; label: string; value: string }

export interface BookingAnalyticsAnswer {
  question: string;
  answer: string;
  answerable: boolean;
  cited_metrics: CitedMetric[];
  unverified_numbers: string[];
  follow_up_questions: string[];
  analytics: BookingAnalytics;
  /** TASK 23: previous period of the same length and basis (real counts). */
  previous_period?: PeriodComparison | null;
  model: string;
}

export interface PeriodComparison {
  date_from: string;
  date_to: string;
  basis: DateBasis;
  total_bookings: number;
  passengers_total: number;
  by_status: CountItem[];
  total_change: number;
  /** Decimal string; null when the previous period has no booking. */
  total_percent_change: string | null;
}

export interface AnalyticsPeriodInput {
  dateFrom?: string;
  dateTo?: string;
  basis: DateBasis;
}

export const bookingAnalyticsService = {
  get(period: AnalyticsPeriodInput): Promise<BookingAnalytics> {
    const params = new URLSearchParams({ basis: period.basis });
    if (period.dateFrom) params.set('date_from', period.dateFrom);
    if (period.dateTo) params.set('date_to', period.dateTo);
    return apiClient.get<BookingAnalytics>(`/api/v1/bookings/analytics?${params.toString()}`);
  },

  ask(question: string, period: AnalyticsPeriodInput): Promise<BookingAnalyticsAnswer> {
    const body: Record<string, string> = { question, basis: period.basis };
    if (period.dateFrom) body.date_from = period.dateFrom;
    if (period.dateTo) body.date_to = period.dateTo;
    return apiClient.post<BookingAnalyticsAnswer>('/api/v1/ai/booking-analytics/ask', body);
  },
};
