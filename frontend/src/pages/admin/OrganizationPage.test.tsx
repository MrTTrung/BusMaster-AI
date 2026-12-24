import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { OrganizationPage } from './OrganizationPage';
import { organizationService, type Branch } from '@/services/organization';

let role = 'ADMIN';
const toast = vi.fn();

vi.mock('@/context/AuthContext', () => ({ useAuth: () => ({ user: { role } }) }));
vi.mock('@/components/ui/toast', () => ({ useToast: () => ({ toast }) }));
vi.mock('@/services/organization', async (importOriginal) => {
  const actual = await importOriginal<typeof import('@/services/organization')>();
  return {
    ...actual,
    organizationService: {
      current: vi.fn(), rename: vi.fn(), listBranches: vi.fn(), createBranch: vi.fn(), updateBranch: vi.fn(),
    },
  };
});

const svc = vi.mocked(organizationService);
const branch: Branch = { id: 'b1', code: 'HN01', name: 'Hà Nội', address: null, phone: null, isActive: true, updatedAt: '' };
const page = (items: Branch[]) => ({ items, total: items.length, skip: 0, limit: 500 });

beforeEach(() => {
  role = 'ADMIN';
  toast.mockReset();
  svc.current.mockResolvedValue({ id: 'o1', code: 'default', name: 'Nhà xe A', isActive: true });
  svc.listBranches.mockResolvedValue(page([branch]));
});
afterEach(cleanup);

describe('OrganizationPage', () => {
  it('shows the company and its branches from the API', async () => {
    render(<OrganizationPage />);
    expect(await screen.findByText('HN01')).toBeTruthy();
    expect(screen.getByText('Hà Nội')).toBeTruthy();
    expect((screen.getByLabelText(/Tên công ty/) as HTMLInputElement).value).toBe('Nhà xe A');
  });

  it('shows an empty state when there is no branch', async () => {
    svc.listBranches.mockResolvedValue(page([]));
    render(<OrganizationPage />);
    expect(await screen.findByText('Chưa có chi nhánh')).toBeTruthy();
  });

  it('shows an error with retry when loading fails', async () => {
    svc.listBranches.mockRejectedValueOnce(new Error('network'));
    render(<OrganizationPage />);
    const retry = await screen.findByRole('button', { name: /thử lại/i });
    fireEvent.click(retry);
    expect(await screen.findByText('HN01')).toBeTruthy();
  });

  it('validates the branch form before calling the API', async () => {
    render(<OrganizationPage />);
    await screen.findByText('HN01');
    fireEvent.click(screen.getByRole('button', { name: 'Thêm chi nhánh' }));
    expect(await screen.findByText('Nhập mã chi nhánh.')).toBeTruthy();
    expect(screen.getByText('Nhập tên chi nhánh.')).toBeTruthy();
    expect(svc.createBranch).not.toHaveBeenCalled();
  });

  it('creates a branch and reloads the list', async () => {
    svc.createBranch.mockResolvedValue({ ...branch, id: 'b2', code: 'HCM01', name: 'HCM' });
    render(<OrganizationPage />);
    await screen.findByText('HN01');
    fireEvent.change(screen.getByLabelText(/Mã chi nhánh/), { target: { value: 'HCM01' } });
    fireEvent.change(screen.getByLabelText(/^Tên chi nhánh/), { target: { value: 'HCM' } });
    fireEvent.click(screen.getByRole('button', { name: 'Thêm chi nhánh' }));
    await waitFor(() => expect(svc.createBranch).toHaveBeenCalledWith({ code: 'HCM01', name: 'HCM', address: '', phone: '' }));
    await waitFor(() => expect(svc.listBranches.mock.calls.length).toBeGreaterThanOrEqual(2));
    expect(toast).toHaveBeenCalledWith('success', 'Đã thêm chi nhánh.');
  });

  it('shows the API error when creating fails', async () => {
    svc.createBranch.mockRejectedValue(new Error('A branch with this code already exists'));
    render(<OrganizationPage />);
    await screen.findByText('HN01');
    fireEvent.change(screen.getByLabelText(/Mã chi nhánh/), { target: { value: 'HN01' } });
    fireEvent.change(screen.getByLabelText(/^Tên chi nhánh/), { target: { value: 'Dup' } });
    fireEvent.click(screen.getByRole('button', { name: 'Thêm chi nhánh' }));
    expect(await screen.findByRole('alert')).toBeTruthy();
  });

  it('deactivates a branch', async () => {
    svc.updateBranch.mockResolvedValue({ ...branch, isActive: false });
    render(<OrganizationPage />);
    await screen.findByText('HN01');
    fireEvent.click(screen.getByRole('button', { name: 'Ngừng' }));
    await waitFor(() => expect(svc.updateBranch).toHaveBeenCalledWith('b1', { isActive: false }));
  });

  it('is read-only for STAFF', async () => {
    role = 'STAFF';
    render(<OrganizationPage />);
    await screen.findByText('HN01');
    expect(screen.queryByRole('button', { name: 'Thêm chi nhánh' })).toBeNull();
    expect(screen.queryByRole('button', { name: 'Ngừng' })).toBeNull();
    expect(screen.queryByLabelText(/Tên công ty/)).toBeNull();
    expect(screen.getByText('Nhà xe A')).toBeTruthy();
  });
});
