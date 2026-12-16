import React, { useState, useEffect, useCallback } from 'react';
import {
  UserCheck, Plus, Search, Edit2, Eye,
  CheckCircle2, AlertTriangle, XCircle, Phone,
  RefreshCw, ToggleRight, Users,
} from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Card, CardContent } from '@/components/ui/card';
import { Input } from '@/components/ui/input';
import { Table, TableHeader, TableBody, TableRow, TableHead, TableCell } from '@/components/ui/table';
import { TableSkeleton } from '@/components/ui/skeleton';
import { EmptyState } from '@/components/ui/empty-state';
import { ErrorState } from '@/components/ui/error-state';
import { Pagination } from '@/components/ui/pagination';
import { useToast } from '@/components/ui/toast';
import { StatCard } from '@/components/domain/stat-card';
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from '@/components/ui/dialog';
import { Select } from '@/components/ui/select';
import { formatDate, formatDateTime, isExpiringSoon, isExpired, cn } from '@/lib/utils';
import { ApiError, getErrorMessage } from '@/lib/api-client';
import type { Driver } from '@/types';
import { driverService, type DriverUpdateInput } from '@/services/drivers';
import { useAuth } from '@/context/AuthContext';

const PAGE_SIZE = 50;

// Driver status is a free string in the API and its values are not finalized
// (DATABASE.md §9). Only the backend default "ACTIVE" is known; other values
// are discovered from real data and shown as-is.
const DEFAULT_STATUS = 'ACTIVE';

type FormState = {
  userId: string;
  phone: string;
  licenseNumber: string;
  licenseClass: string;
  licenseExpiry: string;
  status: string;
};

type FormErrors = Partial<Record<keyof FormState, string>>;

const emptyForm: FormState = {
  userId: '',
  phone: '',
  licenseNumber: '',
  licenseClass: '',
  licenseExpiry: '',
  status: '',
};

const UUID_PATTERN = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

// Mirrors backend app/schemas/validators.py normalize_phone.
const normalizePhone = (value: string): string => value.replace(/[\s.\-()]/g, '');
const isValidPhone = (value: string): boolean => {
  const cleaned = normalizePhone(value);
  return /^0\d{9,10}$/.test(cleaned) || /^\+84\d{9,10}$/.test(cleaned);
};

const displayName = (d: Driver): string => d.fullName ?? 'Chưa có họ tên';
const initialOf = (d: Driver): string =>
  d.fullName?.trim().split(/\s+/).pop()?.charAt(0).toUpperCase() ?? '?';

const statusBadgeClass = (status: string) =>
  status === DEFAULT_STATUS
    ? 'bg-emerald-50 dark:bg-emerald-950/40 border-emerald-200 dark:border-emerald-800 text-emerald-700 dark:text-emerald-300'
    : 'bg-muted border-border text-foreground';

const StatusBadge: React.FC<{ status: string; className?: string }> = ({ status, className }) => (
  <span className={cn('inline-flex items-center px-2.5 py-1 rounded-full text-xs font-medium border font-mono', statusBadgeClass(status), className)}>
    {status}
  </span>
);

const LicenseExpiryBadge: React.FC<{ date: string }> = ({ date }) => {
  if (isExpired(date)) return <span className="text-rose-700 dark:text-rose-400 font-semibold flex items-center gap-1"><XCircle className="w-3 h-3" aria-hidden="true" />Hết hạn</span>;
  if (isExpiringSoon(date, 60)) return <span className="text-amber-700 dark:text-amber-400 font-semibold flex items-center gap-1"><AlertTriangle className="w-3 h-3" aria-hidden="true" />Sắp hết hạn</span>;
  return <span className="text-emerald-700 dark:text-emerald-400 flex items-center gap-1"><CheckCircle2 className="w-3 h-3" aria-hidden="true" />Còn hạn</span>;
};

export const DriversPage: React.FC = () => {
  const { user } = useAuth();
  // Backend: create is ADMIN only; list/detail/update/status are ADMIN and STAFF.
  // Hiding the button is convenience only; the API enforces the rule.
  const canCreate = user?.role?.toUpperCase() === 'ADMIN';
  const { toast } = useToast();

  const [drivers, setDrivers] = useState<Driver[]>([]);
  const [total, setTotal] = useState(0);
  const [isLoading, setIsLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [kpi, setKpi] = useState<{ total: number | null; active: number | null }>({ total: null, active: null });
  const [knownStatuses, setKnownStatuses] = useState<string[]>([DEFAULT_STATUS]);

  const [search, setSearch] = useState('');
  const [debouncedSearch, setDebouncedSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState<string>('ALL');
  const [page, setPage] = useState(0);

  const [dialogOpen, setDialogOpen] = useState(false);
  const [editing, setEditing] = useState<Driver | null>(null);
  const [form, setForm] = useState<FormState>(emptyForm);
  const [errors, setErrors] = useState<FormErrors>({});
  const [isSaving, setIsSaving] = useState(false);

  const [detailOpen, setDetailOpen] = useState(false);
  const [detail, setDetail] = useState<Driver | null>(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [detailError, setDetailError] = useState<string | null>(null);

  const [statusTarget, setStatusTarget] = useState<Driver | null>(null);
  const [statusValue, setStatusValue] = useState('');
  const [statusError, setStatusError] = useState<string | null>(null);
  const [statusSaving, setStatusSaving] = useState(false);

  useEffect(() => {
    const id = window.setTimeout(() => setDebouncedSearch(search.trim()), 300);
    return () => window.clearTimeout(id);
  }, [search]);

  useEffect(() => { setPage(0); }, [debouncedSearch, statusFilter]);

  const rememberStatuses = useCallback((items: Driver[]) => {
    setKnownStatuses(prev => {
      const next = new Set(prev);
      items.forEach(d => { if (d.status) next.add(d.status); });
      return next.size === prev.length ? prev : Array.from(next).sort();
    });
  }, []);

  const loadData = useCallback(async () => {
    setIsLoading(true);
    setLoadError(null);
    try {
      const response = await driverService.getDrivers({
        status: statusFilter !== 'ALL' ? statusFilter : undefined,
        search: debouncedSearch || undefined,
        skip: page * PAGE_SIZE,
        limit: PAGE_SIZE,
      });
      setDrivers(response.items);
      setTotal(response.total);
      rememberStatuses(response.items);
    } catch (err: unknown) {
      setLoadError(getErrorMessage(err, 'Không thể tải danh sách tài xế từ máy chủ'));
    } finally {
      setIsLoading(false);
    }
  }, [debouncedSearch, statusFilter, page, rememberStatuses]);

  // KPI cards use API totals for all drivers, independent of filters and of
  // the current page. A failed count shows "—", never a guess.
  const loadKpi = useCallback(async () => {
    const totalOf = (status?: string) =>
      driverService.getDrivers({ status, limit: 1 }).then(r => r.total).catch(() => null);
    const [all, active] = await Promise.all([totalOf(), totalOf(DEFAULT_STATUS)]);
    setKpi({ total: all, active });
  }, []);

  useEffect(() => { void loadData(); }, [loadData]);
  useEffect(() => { void loadKpi(); }, [loadKpi]);

  const refreshAll = () => {
    void loadData();
    void loadKpi();
  };

  const kpiValue = (count: number | null) => (count === null ? '—' : `${count} người`);
  const otherCount = kpi.total !== null && kpi.active !== null ? kpi.total - kpi.active : null;

  // ---------- Create / edit ----------

  const validate = (): boolean => {
    const e: FormErrors = {};
    const licenseNumber = form.licenseNumber.trim();
    const licenseClass = form.licenseClass.trim();
    const phone = form.phone.trim();

    if (!editing && !UUID_PATTERN.test(form.userId.trim())) {
      e.userId = 'Cần user_id (UUID) của một tài khoản đã tồn tại';
    }
    if (licenseNumber.length < 3 || licenseNumber.length > 50) {
      e.licenseNumber = 'Số bằng lái phải có từ 3 đến 50 ký tự';
    }
    if (licenseClass.length < 1 || licenseClass.length > 10) {
      e.licenseClass = 'Hạng bằng phải có từ 1 đến 10 ký tự';
    }
    if (!form.licenseExpiry) e.licenseExpiry = 'Vui lòng chọn ngày hết hạn';
    if (phone && !isValidPhone(phone)) {
      e.phone = 'Số điện thoại không hợp lệ (0xxxxxxxxx hoặc +84xxxxxxxxx)';
    }
    if (!phone && editing?.phone) {
      e.phone = 'API hiện chưa hỗ trợ xóa số điện thoại';
    }
    if (!editing && form.status.trim().length > 20) {
      e.status = 'Trạng thái tối đa 20 ký tự';
    }
    setErrors(e);
    return Object.keys(e).length === 0;
  };

  const openAdd = () => {
    setEditing(null);
    setForm(emptyForm);
    setErrors({});
    setDialogOpen(true);
  };

  const openEdit = (d: Driver) => {
    setEditing(d);
    setForm({
      userId: d.userId,
      phone: d.phone ?? '',
      licenseNumber: d.licenseNumber,
      licenseClass: d.licenseClass,
      licenseExpiry: d.licenseExpiry,
      status: d.status,
    });
    setErrors({});
    setDialogOpen(true);
  };

  const applyServerErrors = (err: unknown) => {
    if (!(err instanceof ApiError) || !err.isValidationError) return;
    const keys: (keyof FormState)[] = ['userId', 'phone', 'licenseNumber', 'licenseClass', 'licenseExpiry', 'status'];
    const next: FormErrors = {};
    keys.forEach(k => { if (err.fieldErrors[k]) next[k] = err.fieldErrors[k]; });
    if (Object.keys(next).length > 0) setErrors(next);
  };

  const handleSave = async () => {
    if (!validate()) return;
    setIsSaving(true);
    try {
      if (editing) {
        // Send only changed fields: the backend ignores nulls and cannot clear values.
        const changes: DriverUpdateInput = {};
        const phone = normalizePhone(form.phone.trim());
        if (form.licenseNumber.trim().toUpperCase() !== editing.licenseNumber) changes.licenseNumber = form.licenseNumber;
        if (form.licenseClass.trim() !== editing.licenseClass) changes.licenseClass = form.licenseClass;
        if (form.licenseExpiry !== editing.licenseExpiry) changes.licenseExpiry = form.licenseExpiry;
        if (phone && phone !== (editing.phone ? normalizePhone(editing.phone) : '')) changes.phone = phone;

        if (Object.keys(changes).length === 0) {
          toast('info', 'Không có thay đổi nào để lưu');
          setDialogOpen(false);
          return;
        }
        const updated = await driverService.updateDriver(editing.id, changes);
        setDrivers(ds => ds.map(d => (d.id === updated.id ? updated : d)));
        toast('success', `Đã cập nhật tài xế ${displayName(updated)}`);
      } else {
        const created = await driverService.createDriver({
          userId: form.userId,
          phone: form.phone.trim() ? normalizePhone(form.phone.trim()) : null,
          licenseNumber: form.licenseNumber,
          licenseClass: form.licenseClass,
          licenseExpiry: form.licenseExpiry,
          status: form.status.trim() || undefined,
        });
        toast('success', `Đã thêm tài xế ${displayName(created)}`);
        refreshAll();
      }
      setDialogOpen(false);
    } catch (err: unknown) {
      applyServerErrors(err);
      toast('error', getErrorMessage(err, 'Lỗi khi lưu thông tin tài xế'));
    } finally {
      setIsSaving(false);
    }
  };

  // ---------- Detail ----------

  const openDetail = async (d: Driver) => {
    setDetail(d);
    setDetailError(null);
    setDetailOpen(true);
    setDetailLoading(true);
    try {
      const fresh = await driverService.getDriver(d.id);
      setDetail(fresh);
      setDrivers(ds => ds.map(x => (x.id === fresh.id ? fresh : x)));
    } catch (err: unknown) {
      setDetailError(getErrorMessage(err, 'Không tải được hồ sơ tài xế mới nhất'));
    } finally {
      setDetailLoading(false);
    }
  };

  // ---------- Status ----------

  const openStatus = (d: Driver) => {
    setStatusTarget(d);
    setStatusValue(d.status);
    setStatusError(null);
  };

  const handleStatusSave = async () => {
    if (!statusTarget) return;
    const value = statusValue.trim();
    if (!value) { setStatusError('Vui lòng nhập trạng thái'); return; }
    if (value.length > 20) { setStatusError('Trạng thái tối đa 20 ký tự'); return; }
    if (value === statusTarget.status) { setStatusError('Trạng thái mới trùng với trạng thái hiện tại'); return; }
    setStatusSaving(true);
    try {
      const updated = await driverService.updateDriverStatus(statusTarget.id, value);
      setDrivers(ds => ds.map(d => (d.id === updated.id ? updated : d)));
      rememberStatuses([updated]);
      toast('success', `Đã đổi trạng thái ${displayName(updated)} sang ${updated.status}`);
      setStatusTarget(null);
      void loadKpi();
      // The row may no longer match the active status filter.
      if (statusFilter !== 'ALL') void loadData();
    } catch (err: unknown) {
      setStatusError(getErrorMessage(err, 'Không thể cập nhật trạng thái tài xế'));
    } finally {
      setStatusSaving(false);
    }
  };

  const hasFilters = Boolean(debouncedSearch) || statusFilter !== 'ALL';

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold tracking-tight flex items-center gap-2">
            <UserCheck className="w-5 h-5 text-primary" aria-hidden="true" /> Đội ngũ tài xế
          </h1>
          <p className="text-xs text-muted-foreground mt-0.5">Danh sách, hồ sơ, bằng lái và trạng thái tài xế</p>
        </div>
        <div className="flex items-center gap-2">
          <Button variant="outline" size="sm" onClick={refreshAll} disabled={isLoading} className="gap-1.5 h-9 text-xs">
            <RefreshCw className={cn('w-3.5 h-3.5', isLoading && 'animate-spin')} aria-hidden="true" />
            Làm mới
          </Button>
          {canCreate && (
            <Button onClick={openAdd} className="gap-2 shrink-0 h-9">
              <Plus className="w-4 h-4" aria-hidden="true" /> Thêm tài xế
            </Button>
          )}
        </div>
      </div>

      {/* KPI: API totals for all drivers */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <StatCard title="Tổng tài xế" value={kpiValue(kpi.total)} icon={Users} variant="primary" />
        <StatCard title={`Trạng thái ${DEFAULT_STATUS}`} value={kpiValue(kpi.active)} icon={CheckCircle2} variant="success" />
        <StatCard title="Trạng thái khác" value={kpiValue(otherCount)} icon={UserCheck} variant="default" />
      </div>

      {/* Filters */}
      <Card>
        <CardContent className="p-4">
          <div className="flex flex-col sm:flex-row gap-3">
            <div className="relative flex-1">
              <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-muted-foreground" aria-hidden="true" />
              <Input
                type="search"
                aria-label="Tìm tài xế theo tên, số điện thoại, email, số bằng hoặc hạng bằng"
                placeholder="Tìm theo tên, SĐT, email, số/hạng bằng..."
                value={search}
                maxLength={100}
                onChange={e => setSearch(e.target.value)}
                className="pl-9"
              />
            </div>
            <Select aria-label="Lọc theo trạng thái" value={statusFilter} onChange={e => setStatusFilter(e.target.value)} className="sm:w-48">
              <option value="ALL">Tất cả trạng thái</option>
              {knownStatuses.map(s => <option key={s} value={s}>{s}</option>)}
            </Select>
          </div>
        </CardContent>
      </Card>

      {/* Content */}
      {isLoading ? (
        <TableSkeleton columns={5} label="Đang tải danh sách tài xế..." />
      ) : loadError ? (
        <ErrorState title="Không tải được danh sách tài xế" message={loadError} onRetry={() => void loadData()} />
      ) : drivers.length === 0 ? (
        <EmptyState
          icon={UserCheck}
          title={hasFilters ? 'Không có tài xế phù hợp bộ lọc' : 'Chưa có tài xế nào'}
          description={hasFilters ? 'Thử đổi từ khóa hoặc bộ lọc trạng thái.' : canCreate ? 'Thêm tài xế từ một tài khoản người dùng đã có.' : 'Chưa có hồ sơ tài xế trong hệ thống.'}
        />
      ) : (
        <Card>
          <CardContent className="p-0">
            <Table>
              <caption className="sr-only">Danh sách tài xế, trang {page + 1}</caption>
              <TableHeader>
                <TableRow className="hover:bg-transparent">
                  <TableHead>Tài xế</TableHead>
                  <TableHead>Bằng lái</TableHead>
                  <TableHead>Hạn bằng</TableHead>
                  <TableHead>Trạng thái</TableHead>
                  <TableHead className="text-right">Thao tác</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {drivers.map(d => (
                  <TableRow key={d.id}>
                    <TableCell>
                      <div className="flex items-center gap-3">
                        <div aria-hidden="true" className="h-9 w-9 rounded-full bg-primary/10 flex items-center justify-center font-bold text-xs text-primary shrink-0">
                          {initialOf(d)}
                        </div>
                        <div className="min-w-0">
                          <p className={cn('font-semibold break-words', d.fullName ? 'text-foreground' : 'text-muted-foreground italic')}>{displayName(d)}</p>
                          <p className="text-xs text-muted-foreground flex items-center gap-1">
                            <Phone className="w-3 h-3" aria-hidden="true" />{d.phone ?? '—'}
                          </p>
                        </div>
                      </div>
                    </TableCell>
                    <TableCell>
                      <p className="font-mono text-xs font-semibold">{d.licenseNumber}</p>
                      <span className="text-xs px-1.5 py-0.5 rounded bg-primary/10 text-primary font-semibold">Hạng {d.licenseClass}</span>
                    </TableCell>
                    <TableCell className="text-xs">
                      <p>{formatDate(d.licenseExpiry)}</p>
                      <LicenseExpiryBadge date={d.licenseExpiry} />
                    </TableCell>
                    <TableCell>
                      <StatusBadge status={d.status} />
                    </TableCell>
                    <TableCell>
                      <div className="flex items-center justify-end gap-1">
                        <Button size="sm" variant="ghost" className="h-8 w-8 p-0" title="Chi tiết" aria-label={`Xem hồ sơ ${displayName(d)}`} onClick={() => void openDetail(d)}>
                          <Eye className="w-3.5 h-3.5" aria-hidden="true" />
                        </Button>
                        <Button size="sm" variant="ghost" className="h-8 w-8 p-0" title="Chỉnh sửa" aria-label={`Chỉnh sửa ${displayName(d)}`} onClick={() => openEdit(d)}>
                          <Edit2 className="w-3.5 h-3.5" aria-hidden="true" />
                        </Button>
                        <Button size="sm" variant="ghost" className="h-8 w-8 p-0" title="Đổi trạng thái" aria-label={`Đổi trạng thái ${displayName(d)}`} onClick={() => openStatus(d)}>
                          <ToggleRight className="w-3.5 h-3.5" aria-hidden="true" />
                        </Button>
                      </div>
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </CardContent>
        </Card>
      )}

      {!loadError && (
        <Pagination page={page} pageSize={PAGE_SIZE} total={total} onPageChange={setPage} disabled={isLoading} itemLabel="tài xế" />
      )}

      {/* Add / Edit dialog */}
      <Dialog open={dialogOpen} onOpenChange={setDialogOpen}>
        <DialogContent className="max-w-md">
          <DialogHeader>
            <DialogTitle>{editing ? 'Chỉnh sửa tài xế' : 'Thêm tài xế mới'}</DialogTitle>
          </DialogHeader>
          <div className="grid grid-cols-2 gap-4 py-2">
            {!editing ? (
              <div className="col-span-2">
                <label htmlFor="f-drivers-user" className="block text-xs font-medium mb-1">user_id tài khoản đã có *</label>
                <Input id="f-drivers-user" placeholder="UUID của tài khoản người dùng" value={form.userId} onChange={e => setForm(f => ({ ...f, userId: e.target.value }))} className={errors.userId ? 'border-rose-500' : ''} />
                <p className="text-xs text-muted-foreground mt-1">Hệ thống chưa có API tạo tài khoản; họ tên và email lấy từ tài khoản này.</p>
                {errors.userId && <p className="text-xs text-rose-600 mt-1">{errors.userId}</p>}
              </div>
            ) : (
              <div className="col-span-2">
                <label htmlFor="f-drivers-name" className="block text-xs font-medium mb-1">Họ tên (từ tài khoản, không sửa tại đây)</label>
                <Input id="f-drivers-name" value={editing.fullName ?? '—'} readOnly />
              </div>
            )}
            <div>
              <label htmlFor="f-drivers-phone" className="block text-xs font-medium mb-1">Số điện thoại</label>
              <Input id="f-drivers-phone" type="tel" placeholder="Không bắt buộc" value={form.phone} onChange={e => setForm(f => ({ ...f, phone: e.target.value }))} className={errors.phone ? 'border-rose-500' : ''} />
              {errors.phone && <p className="text-xs text-rose-600 mt-1">{errors.phone}</p>}
            </div>
            <div>
              <label htmlFor="f-drivers-class" className="block text-xs font-medium mb-1">Hạng bằng lái *</label>
              <Input id="f-drivers-class" maxLength={10} value={form.licenseClass} onChange={e => setForm(f => ({ ...f, licenseClass: e.target.value }))} className={errors.licenseClass ? 'border-rose-500' : ''} />
              {errors.licenseClass && <p className="text-xs text-rose-600 mt-1">{errors.licenseClass}</p>}
            </div>
            <div>
              <label htmlFor="f-drivers-number" className="block text-xs font-medium mb-1">Số bằng lái *</label>
              <Input id="f-drivers-number" maxLength={50} value={form.licenseNumber} onChange={e => setForm(f => ({ ...f, licenseNumber: e.target.value }))} className={errors.licenseNumber ? 'border-rose-500' : ''} />
              {errors.licenseNumber && <p className="text-xs text-rose-600 mt-1">{errors.licenseNumber}</p>}
            </div>
            <div>
              <label htmlFor="f-drivers-expiry" className="block text-xs font-medium mb-1">Hạn sử dụng bằng *</label>
              <Input id="f-drivers-expiry" type="date" value={form.licenseExpiry} onChange={e => setForm(f => ({ ...f, licenseExpiry: e.target.value }))} className={errors.licenseExpiry ? 'border-rose-500' : ''} />
              {errors.licenseExpiry && <p className="text-xs text-rose-600 mt-1">{errors.licenseExpiry}</p>}
            </div>
            {!editing && (
              <div className="col-span-2">
                <label htmlFor="f-drivers-status" className="block text-xs font-medium mb-1">Trạng thái ban đầu</label>
                <Input id="f-drivers-status" list="driver-status-options" maxLength={20} placeholder={`Để trống: máy chủ dùng mặc định (${DEFAULT_STATUS})`} value={form.status} onChange={e => setForm(f => ({ ...f, status: e.target.value }))} className={errors.status ? 'border-rose-500' : ''} />
                {errors.status && <p className="text-xs text-rose-600 mt-1">{errors.status}</p>}
              </div>
            )}
            {editing && (
              <p className="col-span-2 text-xs text-muted-foreground">Đổi trạng thái bằng nút “Đổi trạng thái” trong danh sách.</p>
            )}
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={() => setDialogOpen(false)} disabled={isSaving}>Hủy</Button>
            <Button onClick={() => void handleSave()} isLoading={isSaving}>{editing ? 'Lưu thay đổi' : 'Thêm tài xế'}</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      {/* Detail dialog */}
      <Dialog open={detailOpen} onOpenChange={setDetailOpen}>
        <DialogContent className="max-w-md">
          <DialogHeader>
            <DialogTitle>Hồ sơ tài xế</DialogTitle>
          </DialogHeader>
          {detail && (
            <div className="space-y-3">
              {detailLoading && <p className="text-xs text-muted-foreground" role="status">Đang tải dữ liệu mới nhất...</p>}
              {detailError && <ErrorState variant="inline" title="Không làm mới được hồ sơ" message={detailError} onRetry={() => void openDetail(detail)} />}
              <div className="flex items-center gap-4">
                <div aria-hidden="true" className="h-14 w-14 rounded-full bg-primary/10 flex items-center justify-center font-bold text-xl text-primary">
                  {initialOf(detail)}
                </div>
                <div className="min-w-0">
                  <p className="font-bold text-foreground break-words">{displayName(detail)}</p>
                  <StatusBadge status={detail.status} className="mt-1" />
                </div>
              </div>
              <dl className="grid grid-cols-2 gap-2 text-sm">
                {([
                  ['Số điện thoại', detail.phone ?? '—'],
                  ['Email', detail.email ?? '—'],
                  ['Số bằng lái', detail.licenseNumber],
                  ['Hạng bằng', detail.licenseClass],
                  ['Hạn bằng', formatDate(detail.licenseExpiry)],
                  ['Tạo lúc', formatDateTime(detail.createdAt)],
                  ['Cập nhật lúc', formatDateTime(detail.updatedAt)],
                  ['user_id', detail.userId],
                ] as const).map(([label, value]) => (
                  <div key={label} className="p-2 rounded-lg bg-muted/40 min-w-0">
                    <dt className="text-xs text-muted-foreground">{label}</dt>
                    <dd className="font-medium text-foreground break-all">{value}</dd>
                  </div>
                ))}
              </dl>
              <div className="text-xs"><LicenseExpiryBadge date={detail.licenseExpiry} /></div>
            </div>
          )}
          <DialogFooter>
            <Button variant="outline" onClick={() => setDetailOpen(false)}>Đóng</Button>
            <Button onClick={() => { setDetailOpen(false); if (detail) openEdit(detail); }} disabled={!detail}>Chỉnh sửa</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      {/* Status dialog */}
      <Dialog open={!!statusTarget} onOpenChange={open => { if (!open && !statusSaving) setStatusTarget(null); }}>
        <DialogContent className="max-w-sm">
          <DialogHeader>
            <DialogTitle className="flex items-center gap-2">
              <ToggleRight className="w-5 h-5" aria-hidden="true" /> Đổi trạng thái tài xế
            </DialogTitle>
          </DialogHeader>
          {statusTarget && (
            <div className="space-y-3">
              <p className="text-sm text-muted-foreground">
                Tài xế <span className="font-semibold text-foreground">{displayName(statusTarget)}</span>, trạng thái hiện tại: <StatusBadge status={statusTarget.status} />
              </p>
              <div>
                <label htmlFor="f-drivers-new-status" className="block text-xs font-medium mb-1">Trạng thái mới *</label>
                <Input
                  id="f-drivers-new-status"
                  list="driver-status-options"
                  maxLength={20}
                  value={statusValue}
                  onChange={e => { setStatusValue(e.target.value); setStatusError(null); }}
                  className={statusError ? 'border-rose-500' : ''}
                />
                <p className="text-xs text-muted-foreground mt-1">Danh sách trạng thái tài xế chưa được nghiệp vụ chốt; gợi ý lấy từ dữ liệu hiện có.</p>
                {statusError && <p className="text-xs text-rose-600 mt-1" role="alert">{statusError}</p>}
              </div>
            </div>
          )}
          <DialogFooter>
            <Button variant="outline" onClick={() => setStatusTarget(null)} disabled={statusSaving}>Hủy</Button>
            <Button onClick={() => void handleStatusSave()} isLoading={statusSaving}>Xác nhận</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      <datalist id="driver-status-options">
        {knownStatuses.map(s => <option key={s} value={s} />)}
      </datalist>
    </div>
  );
};
