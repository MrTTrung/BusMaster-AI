import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { StaffBranchField } from './staff-branch-field';
import { organizationService } from '@/services/organization';
import { userService, type ManagedUser } from '@/services/users';
import { ApiError } from '@/lib/api-client';

vi.mock('@/services/organization', async (orig) => ({
  ...(await orig<typeof import('@/services/organization')>()),
  organizationService: { listBranches: vi.fn() },
}));
vi.mock('@/services/users', async (orig) => ({
  ...(await orig<typeof import('@/services/users')>()),
  userService: { setBranch: vi.fn() },
}));

const staff: ManagedUser = {
  id: 'u1', fullName: 'NV', email: 'nv@example.com', phone: null, role: 'STAFF', isActive: true,
  branchId: null, driverId: null, customerId: null, createdAt: '', updatedAt: '',
};
const branches = [
  { id: 'b1', code: 'HN01', name: 'Hà Nội', address: null, phone: null, isActive: true, updatedAt: '' },
  { id: 'b2', code: 'SG01', name: 'Sài Gòn', address: null, phone: null, isActive: true, updatedAt: '' },
];

beforeEach(() => {
  vi.mocked(organizationService.listBranches).mockResolvedValue({ items: branches, total: 2, skip: 0, limit: 500 });
  vi.mocked(userService.setBranch).mockReset();
});
afterEach(cleanup);

describe('StaffBranchField', () => {
  it('lists active branches from the API and saves the chosen one', async () => {
    const onSaved = vi.fn();
    vi.mocked(userService.setBranch).mockResolvedValue({ ...staff, branchId: 'b2' });
    render(<StaffBranchField user={staff} onSaved={onSaved} />);
    const select = await screen.findByLabelText('Chi nhánh phụ trách');
    expect(vi.mocked(organizationService.listBranches)).toHaveBeenCalledWith({ isActive: true });
    expect(screen.getByText(/chưa có chi nhánh không truy cập/)).toBeTruthy();
    const save = screen.getByRole('button', { name: 'Lưu' });
    expect((save as HTMLButtonElement).disabled).toBe(true);
    fireEvent.change(select, { target: { value: 'b2' } });
    fireEvent.click(save);
    await waitFor(() => expect(onSaved).toHaveBeenCalledWith(expect.objectContaining({ branchId: 'b2' })));
    expect(vi.mocked(userService.setBranch)).toHaveBeenCalledWith('u1', 'b2');
  });

  it('clears the branch with null and shows the server error', async () => {
    vi.mocked(userService.setBranch).mockRejectedValue(new ApiError('The branch is inactive', 409));
    render(<StaffBranchField user={{ ...staff, branchId: 'b1' }} onSaved={vi.fn()} />);
    fireEvent.change(await screen.findByLabelText('Chi nhánh phụ trách'), { target: { value: '' } });
    fireEvent.click(screen.getByRole('button', { name: 'Lưu' }));
    expect(await screen.findByRole('alert')).toBeTruthy();
    expect(vi.mocked(userService.setBranch)).toHaveBeenCalledWith('u1', null);
  });
});
