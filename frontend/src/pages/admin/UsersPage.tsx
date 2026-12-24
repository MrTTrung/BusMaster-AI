import React, { useCallback, useEffect, useRef, useState } from 'react';
import { PageHeader } from '@/components/layout/PageHeader';
import { AlertTriangle, ArrowRight, ChevronRight, Plus, Search, Edit2, UserX, UserCheck, Users } from 'lucide-react';
import { Card, CardContent } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Select } from '@/components/ui/select';
import { Textarea } from '@/components/ui/textarea';
import { Table, TableHeader, TableBody, TableRow, TableHead, TableCell } from '@/components/ui/table';
import { TableSkeleton } from '@/components/ui/skeleton';
import { EmptyState } from '@/components/ui/empty-state';
import { ErrorState } from '@/components/ui/error-state';
import { Pagination } from '@/components/ui/pagination';
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle, DialogFooter } from '@/components/ui/dialog';
import { Sheet, SheetContent, SheetDescription, SheetTitle } from '@/components/ui/sheet';
import { useToast } from '@/components/ui/toast';
import { useAuth } from '@/context/AuthContext';
import { useMediaQuery } from '@/lib/use-media-query';
import { ApiError, getErrorMessage } from '@/lib/api-client';
import { cn, formatDateTime } from '@/lib/utils';
import {
  ASSIGNABLE_ROLES,
  ALL_ROLES,
  ROLE_LABELS,
  userService,
  type ManagedUser,
  type UserUpdateInput,
} from '@/services/users';
import { StaffBranchField } from '@/components/domain/staff-branch-field';

// User management (TASK 19, D-14). ADMIN only: the route is guarded and the
// backend returns 403 for any other role. CUSTOMER accounts are not created
// here (customers register themselves, TASK 21), but any other account's role
// can be changed, CUSTOMER included, with a reason and a confirmation step.
const MIN_REASON = 5;

const PAGE_SIZE = 20;
const MIN_PASSWORD = 8;
const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
const normalizePhone = (value: string): string => value.replace(/[\s.\-()]/g, '');
const isValidPhone = (value: string): boolean => {
  const cleaned = normalizePhone(value);
  return /^0\d{9,10}$/.test(cleaned) || /^\+84\d{9,10}$/.test(cleaned);
};

type FormState = { fullName: string; email: string; phone: string; role: string; password: string; confirm: string; reason: string };
type FormErrors = Partial<Record<keyof FormState, string>>;
const emptyForm: FormState = { fullName: '', email: '', phone: '', role: 'STAFF', password: '', confirm: '', reason: '' };

// What a role change does to linked profiles (backend rules, TASK 21).
const roleChangeEffects = (u: ManagedUser, to: string): string[] => {
  const effects: string[] = ['Quyền truy cập thay đổi ngay ở lần gọi tiếp theo của tài khoản.'];
  if (u.role === 'DRIVER' && u.driverId) {
    effects.push('Hồ sơ tài xế được giữ lại (lịch sử chuyến) và chuyển sang Ngưng hoạt động. Bị từ chối nếu tài xế còn chuyến chưa kết thúc.');
  }
  if (to === 'DRIVER' && u.driverId) effects.push('Hồ sơ tài xế cũ được kích hoạt lại.');
  if (to === 'CUSTOMER' && !u.customerId) effects.push('Hồ sơ khách hàng được tạo từ họ tên, email, số điện thoại (bắt buộc có số điện thoại).');
  if (u.role === 'CUSTOMER') effects.push('Hồ sơ khách hàng và lịch sử đặt xe được giữ nguyên; đơn đăng ký tài xế đang chờ (nếu có) bị hủy.');
  return effects;
};

const ROLE_STYLES: Record<string, string> = {
  ADMIN: 'bg-slate-900 text-white border-slate-900 dark:bg-slate-100 dark:text-slate-900 dark:border-slate-100',
  STAFF: 'bg-sky-50 text-sky-700 border-sky-200 dark:bg-sky-950/40 dark:text-sky-300 dark:border-sky-900',
  DRIVER: 'bg-amber-50 text-amber-700 border-amber-200 dark:bg-amber-950/40 dark:text-amber-300 dark:border-amber-900',
  CUSTOMER: 'bg-muted text-foreground border-border',
};

const RoleBadge: React.FC<{ role: string }> = ({ role }) => (
  <span className={cn('inline-flex items-center px-2 py-0.5 rounded-full text-xs font-medium border', ROLE_STYLES[role] ?? ROLE_STYLES.CUSTOMER)}>
    {ROLE_LABELS[role] ?? role}
  </span>
);

const StatusBadge: React.FC<{ active: boolean }> = ({ active }) => (
  <span className={cn(
    'inline-flex items-center px-2 py-0.5 rounded-full text-xs font-medium border',
    active
      ? 'bg-emerald-50 text-emerald-700 border-emerald-200 dark:bg-emerald-950/40 dark:text-emerald-300 dark:border-emerald-900'
      : 'bg-rose-50 text-rose-700 border-rose-200 dark:bg-rose-950/40 dark:text-rose-300 dark:border-rose-900',
  )}>
    {active ? 'Đang hoạt động' : 'Đã vô hiệu hóa'}
  </span>
);

export const UsersPage: React.FC = () => {
  const { toast } = useToast();
  const { user: me } = useAuth();

  const [users, setUsers] = useState<ManagedUser[]>([]);
  const [total, setTotal] = useState(0);
  const [isLoading, setIsLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);

  const [search, setSearch] = useState('');
  const [debouncedSearch, setDebouncedSearch] = useState('');
  const [roleFilter, setRoleFilter] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [page, setPage] = useState(0);

  const [dialogOpen, setDialogOpen] = useState(false);
  const [editing, setEditing] = useState<ManagedUser | null>(null);
  const [form, setForm] = useState<FormState>(emptyForm);
  const [errors, setErrors] = useState<FormErrors>({});
  const [isSaving, setIsSaving] = useState(false);

  const [roleConfirmOpen, setRoleConfirmOpen] = useState(false);
  const saveInFlight = useRef(false);
  const [confirmTarget, setConfirmTarget] = useState<ManagedUser | null>(null);
  const [isToggling, setIsToggling] = useState(false);
  const toggleInFlight = useRef(false);
  // Detail panel (TASK 22); the table becomes a card list below md.
  const [detail, setDetail] = useState<ManagedUser | null>(null);
  const wide = useMediaQuery('(min-width: 768px)');

  useEffect(() => {
    const id = window.setTimeout(() => setDebouncedSearch(search.trim()), 300);
    return () => window.clearTimeout(id);
  }, [search]);
  useEffect(() => { setPage(0); }, [debouncedSearch, roleFilter, statusFilter]);

  const loadData = useCallback(async () => {
    setIsLoading(true);
    setLoadError(null);
    try {
      const response = await userService.getUsers({
        search: debouncedSearch || undefined,
        role: roleFilter || undefined,
        isActive: statusFilter === '' ? undefined : statusFilter === 'active',
        skip: page * PAGE_SIZE,
        limit: PAGE_SIZE,
      });
      setUsers(response.items);
      setTotal(response.total);
    } catch (err) {
      setLoadError(getErrorMessage(err, 'Không thể tải danh sách tài khoản'));
    } finally {
      setIsLoading(false);
    }
  }, [debouncedSearch, roleFilter, statusFilter, page]);

  useEffect(() => { void loadData(); }, [loadData]);

  const isSelf = (u: ManagedUser) => u.id === me?.id;

  // ---------- Create / edit ----------
  const openAdd = () => {
    setEditing(null);
    setForm(emptyForm);
    setErrors({});
    setDialogOpen(true);
  };

  const openEdit = (u: ManagedUser) => {
    setDetail(null);
    setEditing(u);
    setForm({ fullName: u.fullName, email: u.email, phone: u.phone ?? '', role: u.role, password: '', confirm: '', reason: '' });
    setErrors({});
    setDialogOpen(true);
  };

  const validate = (): boolean => {
    const e: FormErrors = {};
    const fullName = form.fullName.trim();
    const email = form.email.trim();
    const phone = form.phone.trim();
    if (!fullName || fullName.length > 255) e.fullName = 'Vui lòng nhập họ tên (tối đa 255 ký tự)';
    if (!email || !EMAIL_PATTERN.test(email)) e.email = 'Email không hợp lệ';
    if (phone && !isValidPhone(phone)) e.phone = 'Số điện thoại không hợp lệ (0xxxxxxxxx hoặc +84xxxxxxxxx)';
    const allowedRoles: readonly string[] = editing ? ALL_ROLES : ASSIGNABLE_ROLES;
    if (!allowedRoles.includes(form.role)) e.role = 'Vai trò không hợp lệ';
    if (editing && form.role !== editing.role && form.reason.trim().length < MIN_REASON) {
      e.reason = `Vui lòng ghi lý do đổi vai trò (tối thiểu ${MIN_REASON} ký tự)`;
    }
    if (!editing) {
      if (form.password.length < MIN_PASSWORD) e.password = `Mật khẩu tối thiểu ${MIN_PASSWORD} ký tự`;
      else if (!form.password.trim()) e.password = 'Mật khẩu không được chỉ gồm khoảng trắng';
      else if (new TextEncoder().encode(form.password).length > 72) e.password = 'Mật khẩu tối đa 72 byte';
      if (form.confirm !== form.password) e.confirm = 'Mật khẩu nhập lại không khớp';
    }
    setErrors(e);
    return Object.keys(e).length === 0;
  };

  const applyServerErrors = (err: unknown) => {
    if (!(err instanceof ApiError) || !err.isValidationError) return;
    const map: Record<string, keyof FormState> = { fullName: 'fullName', full_name: 'fullName', email: 'email', phone: 'phone', role: 'role', password: 'password' };
    const next: FormErrors = {};
    Object.entries(err.fieldErrors).forEach(([k, v]) => { const key = map[k]; if (key) next[key] = v; });
    if (Object.keys(next).length > 0) setErrors(next);
  };

  const buildChanges = (u: ManagedUser): UserUpdateInput => {
    const c: UserUpdateInput = {};
    const fullName = form.fullName.trim();
    const email = form.email.trim();
    const phone = form.phone.trim() ? normalizePhone(form.phone.trim()) : null;
    if (fullName !== u.fullName) c.fullName = fullName;
    if (email.toLowerCase() !== u.email.toLowerCase()) c.email = email;
    if (phone !== u.phone) c.phone = phone;
    if (form.role !== u.role) {
      c.role = form.role;
      c.roleChangeReason = form.reason;
    }
    return c;
  };

  const handleSave = async (roleConfirmed = false) => {
    if (saveInFlight.current || !validate()) return;
    // A role change is confirmed in a second step that lists its effects.
    if (editing && form.role !== editing.role && !roleConfirmed) {
      setRoleConfirmOpen(true);
      return;
    }
    saveInFlight.current = true;
    setIsSaving(true);
    try {
      if (editing) {
        const changes = buildChanges(editing);
        if (Object.keys(changes).length === 0) {
          toast('info', 'Không có thay đổi nào để lưu');
          setDialogOpen(false);
          return;
        }
        const updated = await userService.updateUser(editing.id, changes);
        setUsers(list => list.map(u => (u.id === updated.id ? updated : u)));
        toast('success', `Đã cập nhật tài khoản ${updated.fullName}`);
      } else {
        const created = await userService.createUser({
          fullName: form.fullName,
          email: form.email,
          phone: form.phone.trim() ? normalizePhone(form.phone.trim()) : null,
          role: form.role,
          password: form.password,
        });
        toast('success', `Đã tạo tài khoản ${created.email} (${ROLE_LABELS[created.role] ?? created.role})`);
        void loadData();
      }
      setDialogOpen(false);
    } catch (err) {
      applyServerErrors(err);
      toast('error', getErrorMessage(err, 'Không lưu được tài khoản'));
    } finally {
      // Back to the edit form on error; both close on success.
      setRoleConfirmOpen(false);
      saveInFlight.current = false;
      setIsSaving(false);
    }
  };

  // ---------- Activate / deactivate ----------
  const confirmToggle = async () => {
    if (!confirmTarget || toggleInFlight.current) return;
    toggleInFlight.current = true;
    setIsToggling(true);
    try {
      const updated = await userService.setActive(confirmTarget.id, !confirmTarget.isActive);
      setUsers(list => list.map(u => (u.id === updated.id ? updated : u)));
      setDetail(d => (d && d.id === updated.id ? updated : d));
      toast('success', updated.isActive ? `Đã kích hoạt ${updated.email}` : `Đã vô hiệu hóa ${updated.email}`);
      setConfirmTarget(null);
    } catch (err) {
      toast('error', getErrorMessage(err, 'Không đổi được trạng thái tài khoản'));
    } finally {
      toggleInFlight.current = false;
      setIsToggling(false);
    }
  };

  const rowActions = (u: ManagedUser) => (
    <div className="flex items-center justify-end gap-1">
      <Button size="sm" variant="ghost" className="h-8 w-8 p-0" title="Chỉnh sửa" aria-label={`Chỉnh sửa ${u.email}`} onClick={(e) => { e.stopPropagation(); openEdit(u); }}>
        <Edit2 className="w-3.5 h-3.5" aria-hidden="true" />
      </Button>
      <Button
        size="sm"
        variant="ghost"
        className="h-8 w-8 p-0"
        disabled={isSelf(u)}
        title={isSelf(u) ? 'Không thể tự khóa tài khoản của mình' : u.isActive ? 'Vô hiệu hóa' : 'Kích hoạt'}
        aria-label={`${u.isActive ? 'Vô hiệu hóa' : 'Kích hoạt'} ${u.email}`}
        onClick={(e) => { e.stopPropagation(); setConfirmTarget(u); }}
      >
        {u.isActive
          ? <UserX className="w-3.5 h-3.5 text-rose-600" aria-hidden="true" />
          : <UserCheck className="w-3.5 h-3.5 text-emerald-600" aria-hidden="true" />}
      </Button>
    </div>
  );

  const field = (id: keyof FormState) => ({
    'aria-invalid': errors[id] ? true : undefined,
    'aria-describedby': errors[id] ? `f-users-${id}-error` : undefined,
    className: errors[id] ? 'border-rose-500' : '',
  });
  const FieldError: React.FC<{ id: keyof FormState }> = ({ id }) =>
    errors[id] ? <p id={`f-users-${id}-error`} className="text-xs text-rose-600 mt-1">{errors[id]}</p> : null;

  const editingSelf = editing ? isSelf(editing) : false;
  const roleLocked = editingSelf;
  const roleChanging = Boolean(editing && form.role !== editing.role);

  return (
    <div className="space-y-6">
      <PageHeader
        title="Tài khoản và phân quyền"
        breadcrumb={[{ label: 'Quản trị' }]}
        description="Tạo tài khoản quản trị, điều hành, tài xế; gán vai trò và khóa/mở khóa tài khoản."
        actions={
          <Button size="sm" onClick={openAdd}>
            <Plus className="mr-1.5 h-4 w-4" aria-hidden="true" /> Thêm tài khoản
          </Button>
        }
      />

      <Card>
        <CardContent className="p-4 grid gap-3 sm:grid-cols-[1fr_180px_180px]">
          <div className="relative">
            <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-muted-foreground" aria-hidden="true" />
            <Input
              type="search"
              aria-label="Tìm tài khoản theo tên, email hoặc số điện thoại"
              placeholder="Tìm theo tên, email, số điện thoại..."
              value={search}
              maxLength={100}
              onChange={e => setSearch(e.target.value)}
              className="pl-9"
            />
          </div>
          <Select aria-label="Lọc theo vai trò" value={roleFilter} onChange={e => setRoleFilter(e.target.value)}>
            <option value="">Mọi vai trò</option>
            {ALL_ROLES.map(r => <option key={r} value={r}>{ROLE_LABELS[r]}</option>)}
          </Select>
          <Select aria-label="Lọc theo trạng thái" value={statusFilter} onChange={e => setStatusFilter(e.target.value)}>
            <option value="">Mọi trạng thái</option>
            <option value="active">Đang hoạt động</option>
            <option value="inactive">Đã vô hiệu hóa</option>
          </Select>
        </CardContent>
      </Card>

      {isLoading ? (
        <TableSkeleton columns={5} label="Đang tải danh sách tài khoản..." />
      ) : loadError ? (
        <ErrorState title="Không tải được danh sách tài khoản" message={loadError} onRetry={() => void loadData()} />
      ) : users.length === 0 ? (
        <EmptyState
          icon={Users}
          title="Không có tài khoản phù hợp"
          description={debouncedSearch || roleFilter || statusFilter ? 'Thử bỏ bớt bộ lọc hoặc đổi từ khóa.' : 'Tạo tài khoản đầu tiên.'}
        />
      ) : !wide ? (
        <ul className="divide-y overflow-hidden rounded-xl border bg-card" aria-label={`Danh sách tài khoản, trang ${page + 1}`}>
          {users.map(u => (
            <li key={u.id} className="flex items-center gap-2 pr-2">
              <button type="button" onClick={() => setDetail(u)} className="flex min-w-0 flex-1 items-start gap-3 px-4 py-3.5 text-left transition-colors hover:bg-muted/40 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-ring">
                <span className="min-w-0 flex-1 space-y-1">
                  <span className="block font-medium text-foreground break-words">{u.fullName}{isSelf(u) && <span className="ml-1.5 text-xs font-normal text-muted-foreground">(bạn)</span>}</span>
                  <span className="block text-xs text-muted-foreground break-all">{u.email}</span>
                  <span className="flex flex-wrap gap-1.5 pt-0.5"><RoleBadge role={u.role} /><StatusBadge active={u.isActive} /></span>
                </span>
                <ChevronRight className="mt-1 h-4 w-4 shrink-0 text-muted-foreground" aria-hidden="true" />
              </button>
              {rowActions(u)}
            </li>
          ))}
        </ul>
      ) : (
        <Card>
          <CardContent className="p-0 overflow-x-auto">
            <Table>
              <caption className="sr-only">Danh sách tài khoản, trang {page + 1}</caption>
              <TableHeader>
                <TableRow className="hover:bg-transparent">
                  <TableHead>Tài khoản</TableHead>
                  <TableHead>Vai trò</TableHead>
                  <TableHead>Trạng thái</TableHead>
                  <TableHead>Cập nhật</TableHead>
                  <TableHead className="text-right">Thao tác</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {users.map(u => (
                  <TableRow key={u.id} onClick={() => setDetail(u)} className="cursor-pointer">
                    <TableCell>
                      <p className="font-semibold text-foreground break-words">
                        <button type="button" onClick={(e) => { e.stopPropagation(); setDetail(u); }} className="rounded-sm text-left hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring" aria-label={`Xem chi tiết ${u.email}`}>{u.fullName}</button>
                        {isSelf(u) && <span className="ml-2 text-xs font-normal text-muted-foreground">(bạn)</span>}
                      </p>
                      <p className="text-xs text-muted-foreground break-all">{u.email}</p>
                      {u.phone && <p className="text-xs text-muted-foreground">{u.phone}</p>}
                    </TableCell>
                    <TableCell>
                      <RoleBadge role={u.role} />
                      {u.driverId && <p className="text-[11px] text-muted-foreground mt-1">Có hồ sơ tài xế</p>}
                    </TableCell>
                    <TableCell><StatusBadge active={u.isActive} /></TableCell>
                    <TableCell className="text-xs text-muted-foreground">{formatDateTime(u.updatedAt)}</TableCell>
                    <TableCell>{rowActions(u)}</TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </CardContent>
        </Card>
      )}

      {!loadError && (
        <Pagination page={page} pageSize={PAGE_SIZE} total={total} onPageChange={setPage} disabled={isLoading} itemLabel="tài khoản" />
      )}

      <Dialog open={dialogOpen && !roleConfirmOpen} onOpenChange={open => { if (!isSaving) setDialogOpen(open); }}>
        <DialogContent className="max-w-md">
          <DialogHeader>
            <DialogTitle>{editing ? 'Chỉnh sửa tài khoản' : 'Thêm tài khoản mới'}</DialogTitle>
          </DialogHeader>
          <div className="space-y-3 py-2">
            <div>
              <label htmlFor="f-users-fullName" className="block text-xs font-medium mb-1">Họ và tên *</label>
              <Input id="f-users-fullName" maxLength={255} value={form.fullName} onChange={e => setForm(f => ({ ...f, fullName: e.target.value }))} {...field('fullName')} />
              <FieldError id="fullName" />
            </div>
            <div>
              <label htmlFor="f-users-email" className="block text-xs font-medium mb-1">Email đăng nhập *</label>
              <Input id="f-users-email" type="email" maxLength={255} autoComplete="off" value={form.email} onChange={e => setForm(f => ({ ...f, email: e.target.value }))} {...field('email')} />
              <FieldError id="email" />
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label htmlFor="f-users-phone" className="block text-xs font-medium mb-1">Số điện thoại</label>
                <Input id="f-users-phone" inputMode="tel" maxLength={20} value={form.phone} onChange={e => setForm(f => ({ ...f, phone: e.target.value }))} {...field('phone')} />
                <FieldError id="phone" />
              </div>
              <div>
                <label htmlFor="f-users-role" className="block text-xs font-medium mb-1">Vai trò *</label>
                <Select id="f-users-role" value={form.role} disabled={roleLocked} onChange={e => setForm(f => ({ ...f, role: e.target.value }))} {...field('role')}>
                  {(editing ? ALL_ROLES : ASSIGNABLE_ROLES).map(r => <option key={r} value={r}>{ROLE_LABELS[r]}</option>)}
                </Select>
                <FieldError id="role" />
              </div>
            </div>
            {editing && roleLocked && (
              <p className="text-xs text-muted-foreground">Bạn không thể tự đổi vai trò của chính mình.</p>
            )}
            {roleChanging && (
              <div>
                <label htmlFor="f-users-reason" className="block text-xs font-medium mb-1">Lý do đổi vai trò *</label>
                <Textarea id="f-users-reason" rows={2} maxLength={500} value={form.reason}
                  onChange={e => { const v = e.target.value; setForm(f => ({ ...f, reason: v })); setErrors(x => ({ ...x, reason: undefined })); }}
                  {...field('reason')} />
                <FieldError id="reason" />
              </div>
            )}
            {!editing && (
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label htmlFor="f-users-password" className="block text-xs font-medium mb-1">Mật khẩu *</label>
                  <Input id="f-users-password" type="password" autoComplete="new-password" value={form.password} onChange={e => setForm(f => ({ ...f, password: e.target.value }))} {...field('password')} />
                  <FieldError id="password" />
                </div>
                <div>
                  <label htmlFor="f-users-confirm" className="block text-xs font-medium mb-1">Nhập lại *</label>
                  <Input id="f-users-confirm" type="password" autoComplete="new-password" value={form.confirm} onChange={e => setForm(f => ({ ...f, confirm: e.target.value }))} {...field('confirm')} />
                  <FieldError id="confirm" />
                </div>
              </div>
            )}
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={() => setDialogOpen(false)} disabled={isSaving}>Hủy</Button>
            <Button onClick={() => void handleSave()} isLoading={isSaving} disabled={isSaving}>{editing ? 'Lưu thay đổi' : 'Tạo tài khoản'}</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      <Dialog open={roleConfirmOpen} onOpenChange={open => { if (!open && !isSaving) setRoleConfirmOpen(false); }}>
        <DialogContent className="max-w-md">
          <DialogHeader>
            <DialogTitle>Xác nhận đổi vai trò</DialogTitle>
            <DialogDescription>Kiểm tra lại trước khi lưu. Thay đổi được ghi vào nhật ký kiểm toán.</DialogDescription>
          </DialogHeader>
          {editing && (
            <div className="space-y-4 text-sm">
              <div className="rounded-lg border bg-muted/40 p-3">
                <p className="font-medium text-foreground break-all">{editing.fullName} · {editing.email}</p>
                <div className="mt-2 flex flex-wrap items-center gap-2">
                  <span className="text-xs text-muted-foreground">Hiện tại</span><RoleBadge role={editing.role} />
                  <ArrowRight className="h-4 w-4 text-muted-foreground" aria-label="chuyển sang" />
                  <span className="text-xs text-muted-foreground">Mới</span><RoleBadge role={form.role} />
                </div>
              </div>
              <div className="rounded-lg border border-amber-200 bg-amber-50 p-3 text-amber-900 dark:border-amber-900 dark:bg-amber-950/30 dark:text-amber-200">
                <p className="flex items-center gap-1.5 font-medium"><AlertTriangle className="h-4 w-4" aria-hidden="true" /> Ảnh hưởng</p>
                <ul className="mt-1.5 list-disc space-y-1 pl-5">
                  {roleChangeEffects(editing, form.role).map(effect => <li key={effect}>{effect}</li>)}
                </ul>
              </div>
              <div>
                <p className="text-xs font-medium text-muted-foreground">Lý do</p>
                <p className="mt-0.5 whitespace-pre-line break-words">{form.reason.trim()}</p>
              </div>
            </div>
          )}
          <DialogFooter>
            <Button variant="outline" onClick={() => setRoleConfirmOpen(false)} disabled={isSaving}>Quay lại</Button>
            <Button onClick={() => void handleSave(true)} isLoading={isSaving} disabled={isSaving}>Xác nhận đổi vai trò</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      <Sheet open={Boolean(detail)} onOpenChange={open => { if (!open) setDetail(null); }}>
        {detail && (
          <SheetContent
            header={<>
              <SheetTitle className="break-words">{detail.fullName}</SheetTitle>
              <SheetDescription className="break-all">{detail.email}</SheetDescription>
            </>}
            footer={
              <div className="flex flex-col-reverse gap-2 sm:flex-row sm:justify-end">
                {!isSelf(detail) && (
                  <Button variant="outline" onClick={() => setConfirmTarget(detail)}>
                    {detail.isActive ? 'Vô hiệu hóa' : 'Kích hoạt'}
                  </Button>
                )}
                <Button onClick={() => openEdit(detail)} className="gap-1.5"><Edit2 className="h-4 w-4" aria-hidden="true" /> Chỉnh sửa</Button>
              </div>
            }
          >
            <dl className="grid grid-cols-[130px_minmax(0,1fr)] gap-x-4 gap-y-3 text-sm">
              <dt className="text-muted-foreground">Vai trò</dt><dd><RoleBadge role={detail.role} /></dd>
              <dt className="text-muted-foreground">Trạng thái</dt><dd><StatusBadge active={detail.isActive} /></dd>
              <dt className="text-muted-foreground">Số điện thoại</dt><dd>{detail.phone ?? '—'}</dd>
              <dt className="text-muted-foreground">Hồ sơ liên kết</dt>
              <dd>{[detail.customerId && 'Khách hàng', detail.driverId && 'Tài xế'].filter(Boolean).join(', ') || 'Không có'}</dd>
              <dt className="text-muted-foreground">Ngày tạo</dt><dd>{formatDateTime(detail.createdAt)}</dd>
              <dt className="text-muted-foreground">Cập nhật</dt><dd>{formatDateTime(detail.updatedAt)}</dd>
            </dl>
            {detail.role === 'STAFF' && (
              <div className="mt-5 border-t pt-4">
                <StaffBranchField
                  user={detail}
                  onSaved={updated => {
                    setDetail(updated);
                    setUsers(list => list.map(u => (u.id === updated.id ? updated : u)));
                    toast('success', 'Đã lưu chi nhánh');
                  }}
                />
              </div>
            )}
            {isSelf(detail) && <p className="mt-5 rounded-lg bg-muted/50 p-3 text-sm text-muted-foreground">Đây là tài khoản của bạn: không thể tự đổi vai trò hoặc tự khóa.</p>}
          </SheetContent>
        )}
      </Sheet>

      <Dialog open={Boolean(confirmTarget)} onOpenChange={open => { if (!open && !isToggling) setConfirmTarget(null); }}>
        <DialogContent className="max-w-sm">
          <DialogHeader>
            <DialogTitle>{confirmTarget?.isActive ? 'Vô hiệu hóa tài khoản?' : 'Kích hoạt tài khoản?'}</DialogTitle>
          </DialogHeader>
          <p className="text-sm text-muted-foreground py-2">
            {confirmTarget?.isActive
              ? `${confirmTarget?.email} sẽ không đăng nhập được và mọi phiên đang mở sẽ bị từ chối ngay.`
              : `${confirmTarget?.email} sẽ đăng nhập lại được.`}
          </p>
          <DialogFooter>
            <Button variant="outline" onClick={() => setConfirmTarget(null)} disabled={isToggling}>Hủy</Button>
            <Button
              variant={confirmTarget?.isActive ? 'destructive' : 'default'}
              onClick={() => void confirmToggle()}
              isLoading={isToggling}
              disabled={isToggling}
            >
              {confirmTarget?.isActive ? 'Vô hiệu hóa' : 'Kích hoạt'}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
};
