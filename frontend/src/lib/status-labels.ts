// Display labels for backend status values (moved out of lib/mock-data.ts in
// TASK 18 BUG-07; the values are unchanged).

export const VEHICLE_STATUS_LABELS: Record<string, string> = {
  AVAILABLE: 'Sẵn sàng',
  RESERVED: 'Đã đặt',
  IN_TRIP: 'Đang chạy',
  MAINTENANCE: 'Bảo dưỡng',
  INACTIVE: 'Ngừng HĐ',
};

export const TRIP_STATUS_LABELS: Record<string, string> = {
  PLANNED: 'Đã lên lịch',
  STARTED: 'Đang chạy',
  ARRIVED_PICKUP: 'Đến điểm đón',
  COMPLETED: 'Hoàn thành',
  INCIDENT: 'Sự cố',
};
