import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import { StopsTab } from './StopsTab';
import { mobilityService, type Stop } from '@/services/mobility';

const toast = vi.fn();
vi.mock('@/components/ui/toast', () => ({ useToast: () => ({ toast }) }));
vi.mock('@/services/mobility', async (importOriginal) => ({
  ...(await importOriginal<typeof import('@/services/mobility')>()),
  mobilityService: { listStops: vi.fn(), approveStop: vi.fn(), deactivateStop: vi.fn(), createStop: vi.fn() },
}));
const svc = vi.mocked(mobilityService);
const s = (over: Partial<Stop> = {}): Stop => ({
  id: 's1', branchId: 'b', code: 'BX-A', name: 'Bến A', address: 'Địa chỉ A', lat: null, lng: null, status: 'PENDING_APPROVAL',
  approvedAt: null, approvalAuthority: null, approvalReference: null, approvalDocumentDate: null, approvalNote: null, ...over,
});

beforeEach(() => { vi.clearAllMocks(); });
afterEach(cleanup);

describe('StopsTab approval basis (SM-K-Q1)', () => {
  it('requires the authority and reference before approving, then sends the basis', async () => {
    svc.listStops.mockResolvedValue({ items: [s()], total: 1, skip: 0, limit: 200 });
    svc.approveStop.mockResolvedValue(s({ status: 'APPROVED' }));
    render(<StopsTab isAdmin branches={[]} />);
    fireEvent.click(await screen.findByRole('button', { name: 'Duyệt điểm BX-A' }));
    fireEvent.click(screen.getByRole('button', { name: 'Duyệt điểm dừng' }));
    expect(await screen.findByText('Nhập đơn vị hoặc cơ quan phê duyệt.')).toBeTruthy();
    expect(svc.approveStop).not.toHaveBeenCalled();
    fireEvent.change(screen.getByLabelText(/Đơn vị \/ cơ quan phê duyệt/), { target: { value: 'Sở Xây dựng' } });
    fireEvent.change(screen.getByLabelText(/Số văn bản \/ căn cứ/), { target: { value: 'QĐ 12/2026' } });
    fireEvent.change(screen.getByLabelText(/Ngày văn bản/), { target: { value: '2026-01-15' } });
    fireEvent.click(screen.getByRole('button', { name: 'Duyệt điểm dừng' }));
    await vi.waitFor(() => expect(svc.approveStop).toHaveBeenCalledWith('s1',
      { authority: 'Sở Xây dựng', reference: 'QĐ 12/2026', documentDate: '2026-01-15', note: '' }));
  });

  it('shows the recorded basis, or that it was not recorded', async () => {
    svc.listStops.mockResolvedValue({ items: [
      s({ id: 's2', code: 'BX-B', status: 'APPROVED', approvalAuthority: 'Sở Xây dựng', approvalReference: 'QĐ 12', approvalDocumentDate: '2026-01-15' }),
      s({ id: 's3', code: 'BX-C', status: 'APPROVED' }),
    ], total: 2, skip: 0, limit: 200 });
    render(<StopsTab isAdmin branches={[]} />);
    expect(await screen.findByText('Căn cứ: Sở Xây dựng · QĐ 12 (15/01/2026)')).toBeTruthy();
    expect(screen.getByText(/Chưa ghi căn cứ phê duyệt/)).toBeTruthy();
  });
});
