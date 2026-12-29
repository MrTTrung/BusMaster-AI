// Display labels for backend status values (moved out of lib/mock-data.ts in
// TASK 18 BUG-07; the values are unchanged).

export const VEHICLE_STATUS_LABELS: Record<string, string> = {
  AVAILABLE: 'Sẵn sàng',
  RESERVED: 'Đã đặt',
  IN_TRIP: 'Đang chạy',
  MAINTENANCE: 'Bảo dưỡng',
  INACTIVE: 'Ngừng HĐ',
};

/** Shown instead of a trip's end when the booking has no valid return time. */
export const NO_TRIP_END = 'Chưa xác định giờ kết thúc';

export const TRIP_STATUS_LABELS: Record<string, string> = {
  PLANNED: 'Đã lên lịch',
  STARTED: 'Đang chạy',
  ARRIVED_PICKUP: 'Đến điểm đón',
  COMPLETED: 'Hoàn thành',
  INCIDENT: 'Sự cố',
  CANCELLED: 'Đã hủy',
};

// Backend app/schemas/incident.py literals (same values as services/trips.ts).
export const INCIDENT_TYPE_LABELS: Record<string, string> = {
  VEHICLE: 'Xe',
  DRIVER: 'Tài xế',
  PASSENGER: 'Hành khách',
  ROUTE: 'Lộ trình',
  OTHER: 'Khác',
};

export const INCIDENT_CATEGORY_LABELS: Record<string, string> = {
  COLLISION: 'Va chạm',
  BREAKDOWN: 'Hỏng xe',
  SEVERE_TRAFFIC: 'Kẹt xe nghiêm trọng',
  CUSTOMER_LATE: 'Khách đến muộn',
  OTHER: 'Khác',
};

// Trip stop_type is free text (pickup / drop / intermediate recommended);
// unknown values are shown as stored.
export const STOP_TYPE_LABELS: Record<string, string> = {
  PICKUP: 'Điểm đón',
  DROP: 'Điểm trả',
  DROPOFF: 'Điểm trả',
  INTERMEDIATE: 'Điểm dừng',
};
