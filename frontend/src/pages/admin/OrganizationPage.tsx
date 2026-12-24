import React, { useCallback, useEffect, useState } from 'react';
import { Building2, Search } from 'lucide-react';
import { PageHeader } from '@/components/layout/PageHeader';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { Input } from '@/components/ui/input';
import { FormAlert, FormField } from '@/components/ui/form-field';
import { EmptyState } from '@/components/ui/empty-state';
import { ErrorState } from '@/components/ui/error-state';
import { Skeleton } from '@/components/ui/skeleton';
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from '@/components/ui/dialog';
import { useToast } from '@/components/ui/toast';
import { useAuth } from '@/context/AuthContext';
import { getErrorMessage } from '@/lib/api-client';
import {
  organizationService,
  validateBranch,
  type Branch,
  type BranchInput,
  type Organization,
} from '@/services/organization';

/*
 * Company and branches (enterprise Q-01). ADMIN and STAFF see their own
 * company; only ADMIN renames it and manages branches. Branches are never
 * deleted, only deactivated (D-12).
 */

type StatusFilter = 'all' | 'active' | 'inactive';
const EMPTY_BRANCH: BranchInput = { code: '', name: '', address: '', phone: '' };

export const OrganizationPage: React.FC = () => {
  const { user } = useAuth();
  const isAdmin = user?.role?.toUpperCase() === 'ADMIN';
  const { toast } = useToast();

  const [organization, setOrganization] = useState<Organization | null>(null);
  const [orgError, setOrgError] = useState<string | null>(null);
  const [orgName, setOrgName] = useState('');
  const [savingName, setSavingName] = useState(false);

  const [branches, setBranches] = useState<Branch[] | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [search, setSearch] = useState('');
  const [status, setStatus] = useState<StatusFilter>('all');

  const [form, setForm] = useState<BranchInput>(EMPTY_BRANCH);
  const [touched, setTouched] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  const [editing, setEditing] = useState<Branch | null>(null);
  const [editForm, setEditForm] = useState<BranchInput>(EMPTY_BRANCH);
  const [editError, setEditError] = useState<string | null>(null);
  const [savingEdit, setSavingEdit] = useState(false);
  const [togglingId, setTogglingId] = useState<string | null>(null);

  const loadOrganization = useCallback(async () => {
    setOrgError(null);
    try {
      const org = await organizationService.current();
      setOrganization(org);
      setOrgName(org.name);
    } catch (err: unknown) {
      setOrgError(getErrorMessage(err, 'Không tải được thông tin công ty.'));
    }
  }, []);

  const loadBranches = useCallback(async () => {
    setLoading(true);
    setLoadError(null);
    try {
      const page = await organizationService.listBranches({
        search,
        isActive: status === 'all' ? undefined : status === 'active',
      });
      setBranches(page.items);
    } catch (err: unknown) {
      setLoadError(getErrorMessage(err, 'Không tải được danh sách chi nhánh.'));
    } finally {
      setLoading(false);
    }
  }, [search, status]);

  useEffect(() => { void loadOrganization(); }, [loadOrganization]);
  useEffect(() => {
    const timer = window.setTimeout(() => { void loadBranches(); }, 250);
    return () => window.clearTimeout(timer);
  }, [loadBranches]);

  const nameError = !orgName.trim() ? 'Nhập tên công ty.' : orgName.trim().length > 255 ? 'Tên tối đa 255 ký tự.' : undefined;

  const saveName = async () => {
    if (nameError || !organization) return;
    setSavingName(true);
    try {
      const updated = await organizationService.rename(orgName);
      setOrganization(updated);
      setOrgName(updated.name);
      toast('success', 'Đã cập nhật tên công ty.');
    } catch (err: unknown) {
      toast('error', getErrorMessage(err, 'Không cập nhật được tên công ty.'));
    } finally {
      setSavingName(false);
    }
  };

  const errors = validateBranch(form);
  const createBranch = async () => {
    setTouched(true);
    if (Object.keys(errors).length) return;
    setSaving(true);
    setFormError(null);
    try {
      await organizationService.createBranch(form);
      toast('success', 'Đã thêm chi nhánh.');
      setForm(EMPTY_BRANCH);
      setTouched(false);
      await loadBranches();
    } catch (err: unknown) {
      setFormError(getErrorMessage(err, 'Không thêm được chi nhánh.'));
    } finally {
      setSaving(false);
    }
  };

  const openEdit = (branch: Branch) => {
    setEditing(branch);
    setEditError(null);
    setEditForm({ code: branch.code, name: branch.name, address: branch.address ?? '', phone: branch.phone ?? '' });
  };
  const editErrors = validateBranch(editForm);
  const saveEdit = async () => {
    if (!editing || Object.keys(editErrors).length) return;
    setSavingEdit(true);
    setEditError(null);
    try {
      await organizationService.updateBranch(editing.id, {
        name: editForm.name, address: editForm.address, phone: editForm.phone,
      });
      toast('success', 'Đã lưu chi nhánh.');
      setEditing(null);
      await loadBranches();
    } catch (err: unknown) {
      setEditError(getErrorMessage(err, 'Không lưu được chi nhánh.'));
    } finally {
      setSavingEdit(false);
    }
  };

  const toggleBranch = async (branch: Branch) => {
    setTogglingId(branch.id);
    try {
      await organizationService.updateBranch(branch.id, { isActive: !branch.isActive });
      await loadBranches();
    } catch (err: unknown) {
      toast('error', getErrorMessage(err, 'Không đổi được trạng thái chi nhánh.'));
    } finally {
      setTogglingId(null);
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Công ty & chi nhánh"
        breadcrumb={[{ label: 'Tài nguyên' }]}
        description="Dữ liệu của mỗi công ty được tách riêng; bạn chỉ thấy công ty của tài khoản mình."
      />

      <section aria-labelledby="org-info" className="rounded-xl border bg-card p-5 shadow-xs">
        <h2 id="org-info" className="text-sm font-semibold">Thông tin công ty</h2>
        {orgError ? (
          <div className="mt-3"><ErrorState message={orgError} onRetry={() => void loadOrganization()} /></div>
        ) : !organization ? (
          <Skeleton className="mt-3 h-10 w-full max-w-md" />
        ) : (
          <div className="mt-3 flex flex-col gap-3 sm:flex-row sm:items-end">
            <dl className="min-w-32">
              <dt className="text-xs text-muted-foreground">Mã công ty</dt>
              <dd className="font-mono text-sm">{organization.code}</dd>
            </dl>
            {isAdmin ? (
              <form className="flex flex-1 flex-col gap-2 sm:flex-row sm:items-end" noValidate onSubmit={(e) => { e.preventDefault(); void saveName(); }}>
                <FormField id="org-name" label="Tên công ty" required error={nameError} className="flex-1">
                  {({ error: _e, ...c }) => <Input {...c} value={orgName} onChange={(e) => setOrgName(e.target.value)} />}
                </FormField>
                <Button type="submit" isLoading={savingName} disabled={!!nameError || orgName.trim() === organization.name}>Lưu tên</Button>
              </form>
            ) : (
              <dl>
                <dt className="text-xs text-muted-foreground">Tên công ty</dt>
                <dd className="text-sm font-medium">{organization.name}</dd>
              </dl>
            )}
          </div>
        )}
      </section>

      <div className="grid gap-6 xl:grid-cols-[minmax(0,2fr)_minmax(0,1fr)]">
        <section aria-labelledby="branch-list" className="rounded-xl border bg-card shadow-xs">
          <div className="flex flex-col gap-3 border-b px-5 py-4 sm:flex-row sm:items-center">
            <h2 id="branch-list" className="text-sm font-semibold">Chi nhánh</h2>
            <div className="flex flex-1 flex-col gap-2 sm:flex-row sm:justify-end">
              <div className="relative sm:w-64">
                <Search className="pointer-events-none absolute left-2.5 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" aria-hidden />
                <Input aria-label="Tìm chi nhánh" placeholder="Tìm theo mã hoặc tên" className="pl-8" value={search} onChange={(e) => setSearch(e.target.value)} />
              </div>
              <select
                aria-label="Lọc trạng thái"
                className="h-9 rounded-md border bg-background px-2 text-sm"
                value={status}
                onChange={(e) => setStatus(e.target.value as StatusFilter)}
              >
                <option value="all">Tất cả</option>
                <option value="active">Đang hoạt động</option>
                <option value="inactive">Ngừng hoạt động</option>
              </select>
            </div>
          </div>
          {loading && branches === null ? (
            <div className="space-y-3 p-4">{Array.from({ length: 3 }).map((_, i) => <Skeleton key={i} className="h-12 w-full" />)}</div>
          ) : loadError ? (
            <div className="p-4"><ErrorState message={loadError} onRetry={() => void loadBranches()} /></div>
          ) : !branches || branches.length === 0 ? (
            <EmptyState
              icon={Building2}
              title={search || status !== 'all' ? 'Không có chi nhánh phù hợp' : 'Chưa có chi nhánh'}
              description={isAdmin ? 'Dùng biểu mẫu “Thêm chi nhánh” để tạo chi nhánh đầu tiên.' : 'Quản trị viên chưa thêm chi nhánh nào.'}
            />
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead className="bg-muted/40 text-left text-xs text-muted-foreground">
                  <tr>
                    <th scope="col" className="px-5 py-2 font-medium">Mã</th>
                    <th scope="col" className="px-3 py-2 font-medium">Tên</th>
                    <th scope="col" className="hidden px-3 py-2 font-medium md:table-cell">Địa chỉ</th>
                    <th scope="col" className="hidden px-3 py-2 font-medium sm:table-cell">Điện thoại</th>
                    <th scope="col" className="px-3 py-2 font-medium">Trạng thái</th>
                    {isAdmin && <th scope="col" className="px-5 py-2 text-right font-medium"><span className="sr-only">Thao tác</span></th>}
                  </tr>
                </thead>
                <tbody className="divide-y">
                  {branches.map((branch) => (
                    <tr key={branch.id}>
                      <td className="px-5 py-3 font-mono text-xs">{branch.code}</td>
                      <td className="px-3 py-3 font-medium">{branch.name}</td>
                      <td className="hidden px-3 py-3 text-muted-foreground md:table-cell">{branch.address || '—'}</td>
                      <td className="hidden px-3 py-3 text-muted-foreground sm:table-cell">{branch.phone || '—'}</td>
                      <td className="px-3 py-3">
                        <Badge variant={branch.isActive ? 'success' : 'secondary'}>{branch.isActive ? 'Đang hoạt động' : 'Ngừng hoạt động'}</Badge>
                      </td>
                      {isAdmin && (
                        <td className="px-5 py-3">
                          <div className="flex justify-end gap-2">
                            <Button size="sm" variant="outline" className="h-8" onClick={() => openEdit(branch)} aria-label={`Sửa chi nhánh ${branch.code}`}>Sửa</Button>
                            <Button size="sm" variant="outline" className="h-8" isLoading={togglingId === branch.id} onClick={() => void toggleBranch(branch)}>
                              {branch.isActive ? 'Ngừng' : 'Kích hoạt'}
                            </Button>
                          </div>
                        </td>
                      )}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>

        <section aria-labelledby="branch-form" className="h-fit rounded-xl border bg-card p-5 shadow-xs">
          <h2 id="branch-form" className="text-sm font-semibold">Thêm chi nhánh</h2>
          {isAdmin ? (
            <form className="mt-4 space-y-4" noValidate onSubmit={(e) => { e.preventDefault(); void createBranch(); }}>
              {formError && <FormAlert tone="error">{formError}</FormAlert>}
              <FormField id="branch-code" label="Mã chi nhánh" required hint="Không đổi được sau khi tạo." error={touched ? errors.code : undefined}>
                {({ error: _e, ...c }) => <Input {...c} placeholder="Ví dụ: HN01" value={form.code} onChange={(e) => setForm((f) => ({ ...f, code: e.target.value }))} />}
              </FormField>
              <FormField id="branch-name" label="Tên chi nhánh" required error={touched ? errors.name : undefined}>
                {({ error: _e, ...c }) => <Input {...c} value={form.name} onChange={(e) => setForm((f) => ({ ...f, name: e.target.value }))} />}
              </FormField>
              <FormField id="branch-address" label="Địa chỉ" error={touched ? errors.address : undefined}>
                {({ error: _e, ...c }) => <Input {...c} value={form.address} onChange={(e) => setForm((f) => ({ ...f, address: e.target.value }))} />}
              </FormField>
              <FormField id="branch-phone" label="Điện thoại" error={touched ? errors.phone : undefined}>
                {({ error: _e, ...c }) => <Input {...c} inputMode="tel" value={form.phone} onChange={(e) => setForm((f) => ({ ...f, phone: e.target.value }))} />}
              </FormField>
              <Button type="submit" className="w-full" isLoading={saving}>Thêm chi nhánh</Button>
            </form>
          ) : (
            <p className="mt-2 text-sm text-muted-foreground">Nhân viên xem được chi nhánh. Chỉ quản trị viên thêm và sửa.</p>
          )}
        </section>
      </div>

      <Dialog open={editing !== null} onOpenChange={(open) => { if (!open) setEditing(null); }}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Sửa chi nhánh {editing?.code}</DialogTitle>
            <DialogDescription>Mã chi nhánh giữ nguyên.</DialogDescription>
          </DialogHeader>
          <form id="branch-edit" className="space-y-4" noValidate onSubmit={(e) => { e.preventDefault(); void saveEdit(); }}>
            {editError && <FormAlert tone="error">{editError}</FormAlert>}
            <FormField id="edit-name" label="Tên chi nhánh" required error={editErrors.name}>
              {({ error: _e, ...c }) => <Input {...c} value={editForm.name} onChange={(e) => setEditForm((f) => ({ ...f, name: e.target.value }))} />}
            </FormField>
            <FormField id="edit-address" label="Địa chỉ" error={editErrors.address}>
              {({ error: _e, ...c }) => <Input {...c} value={editForm.address} onChange={(e) => setEditForm((f) => ({ ...f, address: e.target.value }))} />}
            </FormField>
            <FormField id="edit-phone" label="Điện thoại" error={editErrors.phone}>
              {({ error: _e, ...c }) => <Input {...c} inputMode="tel" value={editForm.phone} onChange={(e) => setEditForm((f) => ({ ...f, phone: e.target.value }))} />}
            </FormField>
          </form>
          <DialogFooter>
            <Button variant="outline" onClick={() => setEditing(null)}>Huỷ</Button>
            <Button type="submit" form="branch-edit" isLoading={savingEdit}>Lưu</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
};
