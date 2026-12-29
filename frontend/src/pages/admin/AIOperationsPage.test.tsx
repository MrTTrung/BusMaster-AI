import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { aiOperationsService, type OperationsSnapshot, type SchedulingItem, type SchedulingReport } from '@/services/ai-operations';
import { AIOperationsPage } from './AIOperationsPage';

vi.mock('@/services/ai-operations', async (importOriginal) => ({
  ...(await importOriginal<typeof import('@/services/ai-operations')>()),
  aiOperationsService: { snapshot: vi.fn(), schedulingReport: vi.fn(), ask: vi.fn() },
}));

const DEP = '2027-01-28T07:00:00Z'; // 14:00 in Vietnam
const END = '2027-01-28T10:00:00Z'; // 17:00
const HELD = 'Chưa xác định giờ kết thúc: xe và tài xế vẫn được giữ lịch cho đến khi đơn có giờ về hợp lệ';

const snapshot = (end: string | null): OperationsSnapshot => ({
  generated_at: DEP, timezone: 'Asia/Ho_Chi_Minh', horizon_days: 7, window_start: DEP, window_end: '2027-02-04T07:00:00Z', incidents_since: DEP,
  metrics: [], vehicles_by_status: [], drivers_by_status: [], trips_by_status: [], bookings_by_status: [], vehicle_issues: [], maintenance: [],
  incidents: [], driver_issues: [], conflicts: [], vehicle_load: [], notes: [],
  trip_issues: [{
    trip_id: 't0000001-aaaa', booking_id: 'b1', trip_status: 'PLANNED', departure_time: DEP, return_time: end, end_time: end,
    license_plate: '51B-1', driver_name: 'Tài xế Một', reasons: end ? ['Xe đang ở trạng thái MAINTENANCE'] : [HELD],
  }],
});
const report = (end: string | null): SchedulingReport => {
  const item: SchedulingItem = {
    kind: 'resource_status', conflict: null, reasons: end ? ['Tài xế đang ở trạng thái INACTIVE'] : ['Tài xế đang ở trạng thái INACTIVE', HELD],
    resolution: {
      trip_id: 't0000001-aaaa', booking_id: 'b1', departure_time: DEP, end_time: end, required_seats: 29, replace: 'driver',
      vehicle_alternatives: [], driver_alternatives: [], notes: end ? [] : ['Bổ sung giờ về hợp lệ cho đơn #b1 trước'],
    },
  };
  return { generated_at: DEP, horizon_days: 7, window_start: DEP, window_end: '2027-02-04T07:00:00Z', items: [item], notes: [], requires_human_action: true };
};

async function open(tab: RegExp, end: string | null) {
  const service = vi.mocked(aiOperationsService);
  service.snapshot.mockResolvedValue(snapshot(end));
  service.schedulingReport.mockResolvedValue(report(end));
  render(<MemoryRouter><AIOperationsPage /></MemoryRouter>);
  const trigger = await screen.findByRole('tab', { name: tab });
  fireEvent.mouseDown(trigger);
  fireEvent.click(trigger);
}

beforeEach(() => vi.clearAllMocks());
afterEach(cleanup);

describe('AIOperationsPage: the end of a trip (Phase 2.7)', () => {
  it('scheduling: a known end is shown, with the alternatives section', async () => {
    await open(/Xung đột/, END);
    expect((await screen.findByText(/^Chuyến 28\/01\/2027/)).textContent).toMatch(/14:00.*–.*17:00/);
    expect(screen.getByText('Không có tài xế trống phù hợp.')).toBeTruthy();
    expect(screen.queryByText(/bổ sung giờ về/)).toBeNull();
  });

  it('scheduling: an unknown end is named, with its cause and the way to fix it, and no false "nobody is free"', async () => {
    await open(/Xung đột/, null);
    const title = await screen.findByText(/Chuyến .*Chưa xác định giờ kết thúc/);
    expect(title.textContent?.match(/14:00/g)).toHaveLength(1);
    expect(screen.getByText(HELD)).toBeTruthy();
    expect(screen.queryByText('Không có tài xế trống phù hợp.')).toBeNull();
    expect(screen.getByRole('link', { name: /bổ sung giờ về/ }).getAttribute('href')).toBe('/admin/bookings');
  });

  it('trips: shows the end, or that it is unknown', async () => {
    await open(/^Chuyến$/, END);
    expect((await screen.findByText(/14:00.*–.*17:00/)).textContent).toContain('51B-1');
    cleanup();
    await open(/^Chuyến$/, null);
    expect((await screen.findByText(/–.*Chưa xác định giờ kết thúc/)).textContent?.match(/14:00/g)).toHaveLength(1);
    expect(screen.getByText(HELD)).toBeTruthy();
  });
});
