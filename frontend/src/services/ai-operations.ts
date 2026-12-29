import { apiClient } from '@/lib/api-client';

/**
 * Wire types for the TASK 23 operations copilot, mirrored from
 * backend/app/schemas/ai_operations.py. ADMIN/STAFF only; nothing here writes.
 *
 * - GET  /api/v1/ai/operations/snapshot   fixed read-only queries, no AI
 * - POST /api/v1/ai/operations/ask        AI explanation of that snapshot
 * - GET  /api/v1/ai/scheduling/report     conflicts + rule-based alternatives, no AI
 */

export interface OpsMetric { key: string; label: string; value: string }
export interface OpsCount { key: string; count: number }

export interface OpsVehicleIssue {
  vehicle_id: string;
  license_plate: string;
  vehicle_type: string;
  seat_capacity: number;
  status: string;
  reasons: string[];
}

export interface OpsMaintenanceItem {
  vehicle_id: string;
  license_plate: string;
  maintenance_type: string;
  start_date: string;
  end_date: string;
  next_due_date: string | null;
  state: 'ongoing' | 'upcoming' | 'due' | 'overdue';
}

export interface OpsIncidentItem {
  id: string;
  incident_type: string;
  category: string;
  occurred_at: string;
  license_plate: string | null;
  driver_name: string | null;
}

export interface OpsDriverIssue {
  driver_id: string;
  full_name: string | null;
  status: string;
  license_class: string;
  license_expiry: string;
  trips_in_window: number;
  reasons: string[];
}

export interface OpsTripIssue {
  trip_id: string;
  booking_id: string;
  trip_status: string;
  departure_time: string;
  return_time: string | null;
  /** The end that is really known; null = unknown, never filled with another time. */
  end_time: string | null;
  license_plate: string;
  driver_name: string | null;
  reasons: string[];
}

export interface OpsConflict {
  trip_id: string;
  other_trip_id: string;
  shared: 'vehicle' | 'driver' | 'vehicle+driver';
  departure_time: string;
  /** null: the booking has no valid return time, the vehicle and driver stay held. */
  end_time: string | null;
  other_departure_time: string;
  other_end_time: string | null;
  license_plate: string;
  other_license_plate: string;
  driver_name: string | null;
  other_driver_name: string | null;
}

export interface OpsVehicleLoad { vehicle_id: string; license_plate: string; trips_in_window: number }

export interface OperationsSnapshot {
  generated_at: string;
  timezone: string;
  horizon_days: number;
  window_start: string;
  window_end: string;
  incidents_since: string;
  metrics: OpsMetric[];
  vehicles_by_status: OpsCount[];
  drivers_by_status: OpsCount[];
  trips_by_status: OpsCount[];
  bookings_by_status: OpsCount[];
  vehicle_issues: OpsVehicleIssue[];
  maintenance: OpsMaintenanceItem[];
  incidents: OpsIncidentItem[];
  driver_issues: OpsDriverIssue[];
  trip_issues: OpsTripIssue[];
  conflicts: OpsConflict[];
  vehicle_load: OpsVehicleLoad[];
  notes: string[];
}

export interface OpsSuggestion { text: string; reason: string }

export interface OperationsAnswer {
  question: string;
  answer: string;
  answerable: boolean;
  facts: OpsMetric[];
  insights: string[];
  suggestions: OpsSuggestion[];
  insufficient_data: string[];
  unverified_numbers: string[];
  snapshot: OperationsSnapshot;
  model: string;
  requires_human_action: boolean;
}

export interface AltVehicle {
  vehicle_id: string;
  license_plate: string;
  vehicle_type: string;
  seat_capacity: number;
  score: number;
  warnings: string[];
  reason: string;
}

export interface AltDriver {
  driver_id: string;
  full_name: string;
  license_class: string;
  license_expiry: string;
  reason: string;
}

export interface ConflictResolution {
  trip_id: string;
  booking_id: string;
  departure_time: string;
  /** null = unknown end; no alternatives are listed then. */
  end_time: string | null;
  required_seats: number;
  replace: 'vehicle' | 'driver' | 'vehicle+driver';
  vehicle_alternatives: AltVehicle[];
  driver_alternatives: AltDriver[];
  notes: string[];
}

export interface SchedulingItem {
  kind: 'conflict' | 'resource_status';
  conflict: OpsConflict | null;
  reasons: string[];
  resolution: ConflictResolution;
}

export interface SchedulingReport {
  generated_at: string;
  horizon_days: number;
  window_start: string;
  window_end: string;
  items: SchedulingItem[];
  notes: string[];
  requires_human_action: boolean;
}

export const HORIZON_OPTIONS = [1, 3, 7, 14, 31] as const;

export const aiOperationsService = {
  snapshot(horizonDays: number): Promise<OperationsSnapshot> {
    return apiClient.get<OperationsSnapshot>(`/api/v1/ai/operations/snapshot?horizon_days=${horizonDays}`);
  },
  ask(question: string, horizonDays: number): Promise<OperationsAnswer> {
    return apiClient.post<OperationsAnswer>('/api/v1/ai/operations/ask', { question: question.trim(), horizon_days: horizonDays });
  },
  schedulingReport(horizonDays: number): Promise<SchedulingReport> {
    return apiClient.get<SchedulingReport>(`/api/v1/ai/scheduling/report?horizon_days=${horizonDays}`);
  },
};
