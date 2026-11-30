import React, { useState, useMemo, useEffect, useCallback } from 'react';
import {
  UserCheck, Plus, Search, Edit2, Eye,
  CheckCircle2, AlertTriangle, XCircle, Phone,
  Loader2, RefreshCw, PowerOff
} from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Card, CardContent } from '@/components/ui/card';
import { Input } from '@/components/ui/input';
import { StatCard } from '@/components/domain/stat-card';
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from '@/components/ui/dialog';
import { Select } from '@/components/ui/select';
import { formatDate, isExpiringSoon, isExpired, cn } from '@/lib/utils';
import type { Driver } from '@/types';
import { driverService } from '@/services/drivers';
import { useAuth } from '@/context/AuthContext';

type DriverStatus = 'ACTIVE' | 'ON_TRIP' | 'OFF_DUTY';

type FormState = {
  fullName: string;
  phone: string;
  licenseNumber: string;
  licenseClass: 'D' | 'E';
  licenseExpiry: string;
  status: DriverStatus;
  userId?: string;
};

const emptyForm: FormState = {
  fullName: '',
  phone: '',
  licenseNumber: '',
  licenseClass: 'D',
  licenseExpiry: '',
  status: 'ACTIVE',
  userId: '',
};

const STATUS_LABELS: Record<DriverStatus, string> = {
  ACTIVE: 'Sẵn sàng',
  ON_TRIP: 'Đang chạy',
  OFF_DUTY: 'Nghỉ phép',
};

const STATUS_COLORS: Record<DriverStatus, string> = {
  ACTIVE: 'bg-emerald-50 dark:bg-emerald-950/40 border-emerald-200 dark:border-emerald-800 text-emerald-700 dark:text-emerald-300',
  ON_TRIP: 'bg-blue-50 dark:bg-blue-950/40 border-blue-200 dark:border-blue-800 text-blue-700 dark:text-blue-300',
  OFF_DUTY: 'bg-muted border-border text-muted-foreground',
};

const UUID_PATTERN = /^[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;

export const DriversPage: React.FC = () => {
  const { user } = useAuth();
  const canCreate = user?.role?.toUpperCase() === 'ADMIN';
  const [drivers, setDrivers] = useState<Driver[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);

  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState<string>('ALL');
  const [classFilter, setClassFilter] = useState<string>('ALL');
  const [dialogOpen, setDialogOpen] = useState(false);
  const [detailOpen, setDetailOpen] = useState(false);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [selectedDriver, setSelectedDriver] = useState<Driver | null>(null);
  const [form, setForm] = useState<FormState>(emptyForm);
  const [errors, setErrors] = useState<Partial<FormState>>({});
  const [isSaving, setIsSaving] = useState(false);
  const [alert, setAlert] = useState<{ type: 'success' | 'error'; msg: string } | null>(null);
  const [offDutyConfirm, setOffDutyConfirm] = useState<Driver | null>(null);

  const loadData = useCallback(async () => {
    setIsLoading(true);
    setLoadError(null);
    try {
      const response = await driverService.getDrivers({
        status: statusFilter !== 'ALL' ? statusFilter : undefined,
        search: search.trim() ? search.trim() : undefined,
      });
      setDrivers(response.items);
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : 'Không thể tải danh sách tài xế từ máy chủ';
      setLoadError(msg);
    } finally {
      setIsLoading(false);
    }
  }, [search, statusFilter]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  const kpi = useMemo(() => ({
    total: drivers.length,
    active: drivers.filter(d => d.status === 'ACTIVE').length,
    onTrip: drivers.filter(d => d.status === 'ON_TRIP').length,
    offDuty: drivers.filter(d => d.status === 'OFF_DUTY').length,
  }), [drivers]);

  const filtered = useMemo(() => drivers.filter(d => {
    const matchClass = classFilter === 'ALL' || d.licenseClass === classFilter;
    return matchClass;
  }), [drivers, classFilter]);

  const showAlert = (type: 'success' | 'error', msg: string) => {
    setAlert({ type, msg });
    setTimeout(() => setAlert(null), 4000);
  };

  const validate = (): boolean => {
    const e: Partial<FormState> = {};
    if (!editingId && !canCreate) e.userId = 'Chỉ ADMIN được tạo tài xế';
    if (!editingId && !UUID_PATTERN.test((form.userId || '').trim())) {
      e.userId = 'Cần user_id của tài khoản đã tồn tại';
    }
    if (editingId && !form.phone.trim()) e.phone = 'Vui lòng nhập số điện thoại';
    if (!form.licenseNumber.trim()) e.licenseNumber = 'Vui lòng nhập số bằng lái';
    if (!form.licenseExpiry) e.licenseExpiry = 'Vui lòng chọn ngày';
    setErrors(e);
    return Object.keys(e).length === 0;
  };

  const openAdd = () => {
    setEditingId(null);
    setForm(emptyForm);
    setErrors({});
    setDialogOpen(true);
  };

  const openEdit = (d: Driver) => {
    setEditingId(d.id);
    setForm({
      fullName: d.fullName,
      phone: d.phone,
      licenseNumber: d.licenseNumber,
      licenseClass: (d.licenseClass as 'D' | 'E') || 'D',
      licenseExpiry: d.licenseExpiry,
      status: (d.status as DriverStatus) || 'ACTIVE',
      userId: d.userId,
    });
    setErrors({});
    setDialogOpen(true);
  };

  const handleSave = async () => {
    if (!validate()) return;
    setIsSaving(true);
    try {
      if (editingId) {
        const updated = await driverService.updateDriver(editingId, {
          licenseNumber: form.licenseNumber,
          licenseClass: form.licenseClass,
          licenseExpiry: form.licenseExpiry,
          status: form.status,
          phone: form.phone,
        });
        setDrivers(ds => ds.map(d => d.id === editingId ? updated : d));
        showAlert('success', `Đã cập nhật tài xế ${updated.fullName}`);
      } else {
        const created = await driverService.createDriver({
          userId: (form.userId || '').trim(),
          phone: form.phone,
          licenseNumber: form.licenseNumber,
          licenseClass: form.licenseClass,
          licenseExpiry: form.licenseExpiry,
          status: form.status,
        });
        setDrivers(ds => [created, ...ds]);
        showAlert('success', `Đã thêm tài xế mới: ${form.fullName}`);
      }
      setDialogOpen(false);
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : 'Lỗi khi lưu thông tin tài xế';
      showAlert('error', msg);
    } finally {
      setIsSaving(false);
    }
  };

  const handleToggleDuty = async () => {
    if (!offDutyConfirm) return;
    try {
      const newStatus = offDutyConfirm.status === 'OFF_DUTY' ? 'ACTIVE' : 'OFF_DUTY';
      const updated = await driverService.updateDriverStatus(offDutyConfirm.id, newStatus);
      setDrivers(ds => ds.map(d => d.id === offDutyConfirm.id ? { ...d, status: updated.status } : d));
      setOffDutyConfirm(null);
      showAlert(
        'success',
        newStatus === 'OFF_DUTY'
          ? `Tài xế ${offDutyConfirm.fullName} đã chuyển sang Nghỉ phép`
          : `Tài xế ${offDutyConfirm.fullName} đã sẵn sàng nhận chuyến`
      );
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : 'Không thể cập nhật trạng thái tài xế';
      showAlert('error', msg);
    }
  };

  const licenseExpiryBadge = (d: Driver) => {
    if (isExpired(d.licenseExpiry)) return <span className="text-rose-600 font-semibold flex items-center gap-1"><XCircle className="w-3 h-3" />Hết hạn</span>;
    if (isExpiringSoon(d.licenseExpiry, 60)) return <span className="text-amber-600 font-semibold flex items-center gap-1"><AlertTriangle className="w-3 h-3" />Sắp hết</span>;
    return <span className="text-emerald-600 flex items-center gap-1"><CheckCircle2 className="w-3 h-3" />Còn hạn</span>;
  };

  return (
    <div className="space-y-6">
      {/* Alert Banner */}
      {alert && (
        <div className={cn('flex items-center gap-2 px-4 py-3 rounded-lg border text-sm font-medium',
          alert.type === 'success'
            ? 'bg-emerald-50 dark:bg-emerald-950/40 border-emerald-200 dark:border-emerald-800 text-emerald-800 dark:text-emerald-300'
            : 'bg-rose-50 dark:bg-rose-950/40 border-rose-200 dark:border-rose-800 text-rose-800 dark:text-rose-300')}>
          {alert.type === 'success' ? <CheckCircle2 className="w-4 h-4 shrink-0" /> : <XCircle className="w-4 h-4 shrink-0" />}
          <span>{alert.msg}</span>
        </div>
      )}

      {/* Error Banner */}
      {loadError && (
        <div className="flex items-center justify-between p-4 rounded-lg border border-rose-200 bg-rose-50 text-rose-800 dark:bg-rose-950/40 dark:border-rose-800 dark:text-rose-300 text-sm">
          <div className="flex items-center gap-2">
            <AlertTriangle className="w-4 h-4 shrink-0" />
            <span>{loadError}</span>
          </div>
          <Button size="sm" variant="outline" onClick={() => void loadData()} className="h-7 text-xs gap-1 border-rose-300 hover:bg-rose-100">
            <RefreshCw className="w-3.5 h-3.5" /> Thử lại
          </Button>
        </div>
      )}

      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold tracking-tight flex items-center gap-2">
            <UserCheck className="w-5 h-5 text-primary" /> Đội ngũ tài xế
          </h1>
          <p className="text-xs text-muted-foreground mt-0.5">Hồ sơ, bằng lái, trạng thái — Kết nối API `/api/v1/drivers`</p>
        </div>
        <div className="flex items-center gap-2">
          <Button variant="outline" size="sm" onClick={() => void loadData()} disabled={isLoading} className="gap-1.5 h-9 text-xs">
            <RefreshCw className={cn('w-3.5 h-3.5', isLoading && 'animate-spin')} />
            Làm mới
          </Button>
          {canCreate && (
            <Button onClick={openAdd} className="gap-2 shrink-0 h-9">
              <Plus className="w-4 h-4" /> Thêm tài xế
            </Button>
          )}
        </div>
      </div>

      {/* KPI Ribbon */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <StatCard title="Tổng tài xế" value={`${kpi.total} người`} icon={UserCheck} variant="primary" />
        <StatCard title="Sẵn sàng" value={`${kpi.active} người`} icon={CheckCircle2} variant="success" />
        <StatCard title="Đang chạy" value={`${kpi.onTrip} người`} icon={UserCheck} variant="primary" />
        <StatCard title="Nghỉ phép" value={`${kpi.offDuty} người`} icon={UserCheck} variant="default" />
      </div>

      {/* Filters */}
      <Card>
        <CardContent className="p-4">
          <div className="flex flex-col sm:flex-row gap-3">
            <div className="relative flex-1">
              <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-muted-foreground" />
              <Input placeholder="Tìm theo tên, SĐT, số bằng..." value={search} onChange={e => setSearch(e.target.value)} className="pl-9" />
            </div>
            <Select value={statusFilter} onChange={e => setStatusFilter(e.target.value)} className="sm:w-44">
              <option value="ALL">Tất cả trạng thái</option>
              {Object.entries(STATUS_LABELS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
            </Select>
            <Select value={classFilter} onChange={e => setClassFilter(e.target.value)} className="sm:w-36">
              <option value="ALL">Tất cả hạng bằng</option>
              <option value="D">Hạng D</option>
              <option value="E">Hạng E</option>
            </Select>
          </div>
        </CardContent>
      </Card>

      {/* Loading & Content */}
      {isLoading ? (
        <div className="flex flex-col items-center justify-center py-20 text-center space-y-3">
          <Loader2 className="w-8 h-8 animate-spin text-primary" />
          <p className="text-sm text-muted-foreground">Đang tải danh sách tài xế từ máy chủ...</p>
        </div>
      ) : filtered.length === 0 ? (
        <div className="flex flex-col items-center justify-center py-16 text-center border rounded-xl bg-card">
          <UserCheck className="w-12 h-12 text-muted-foreground/40 mb-3" />
          <p className="font-medium text-foreground">Không tìm thấy tài xế nào</p>
          <p className="text-xs text-muted-foreground mt-1">Thay đổi bộ lọc tìm kiếm hoặc thêm tài xế mới</p>
        </div>
      ) : (
        <Card>
          <CardContent className="p-0 overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b bg-muted/30 text-xs uppercase text-muted-foreground">
                  <th className="px-4 py-3 text-left font-medium">Tài xế</th>
                  <th className="px-4 py-3 text-left font-medium">Bằng lái</th>
                  <th className="px-4 py-3 text-left font-medium">Hạn bằng</th>
                  <th className="px-4 py-3 text-left font-medium">Trạng thái</th>
                  <th className="px-4 py-3 text-center font-medium">Chuyến HT</th>
                  <th className="px-4 py-3 text-right font-medium">Thao tác</th>
                </tr>
              </thead>
              <tbody className="divide-y">
                {filtered.map(d => (
                  <tr key={d.id} className="hover:bg-muted/30 transition-colors">
                    <td className="px-4 py-3">
                      <div className="flex items-center gap-3">
                        <div className="h-9 w-9 rounded-full bg-primary/10 flex items-center justify-center font-bold text-xs text-primary shrink-0">
                          {d.fullName.split(' ').pop()?.charAt(0).toUpperCase()}
                        </div>
                        <div>
                          <p className="font-semibold text-foreground">{d.fullName}</p>
                          <p className="text-xs text-muted-foreground flex items-center gap-1">
                            <Phone className="w-3 h-3" />{d.phone || 'Chưa cập nhật'}
                          </p>
                        </div>
                      </div>
                    </td>
                    <td className="px-4 py-3">
                      <p className="font-mono text-xs font-semibold">{d.licenseNumber}</p>
                      <span className="text-xs px-1.5 py-0.5 rounded bg-primary/10 text-primary font-semibold">Hạng {d.licenseClass}</span>
                    </td>
                    <td className="px-4 py-3 text-xs">
                      <p>{formatDate(d.licenseExpiry)}</p>
                      {licenseExpiryBadge(d)}
                    </td>
                    <td className="px-4 py-3">
                      <span className={cn('inline-flex items-center px-2.5 py-1 rounded-full text-xs font-medium border', STATUS_COLORS[d.status as DriverStatus] || STATUS_COLORS.ACTIVE)}>
                        {STATUS_LABELS[d.status as DriverStatus] || d.status}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-center">
                      <span className="text-xs text-muted-foreground">—</span>
                    </td>
                    <td className="px-4 py-3">
                      <div className="flex items-center justify-end gap-1">
                        <Button size="sm" variant="ghost" className="h-8 w-8 p-0" title="Chi tiết" onClick={() => { setSelectedDriver(d); setDetailOpen(true); }}>
                          <Eye className="w-3.5 h-3.5" />
                        </Button>
                        <Button size="sm" variant="ghost" className="h-8 w-8 p-0" title="Chỉnh sửa" onClick={() => openEdit(d)}>
                          <Edit2 className="w-3.5 h-3.5" />
                        </Button>
                        <Button
                          size="sm"
                          variant="ghost"
                          className="h-8 w-8 p-0 text-amber-600 hover:bg-amber-50 dark:hover:bg-amber-950/40"
                          title={d.status === 'OFF_DUTY' ? 'Bật sẵn sàng' : 'Chuyển nghỉ phép'}
                          onClick={() => setOffDutyConfirm(d)}
                        >
                          <PowerOff className="w-3.5 h-3.5" />
                        </Button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </CardContent>
        </Card>
      )}

      {/* Add/Edit Dialog */}
      <Dialog open={dialogOpen} onOpenChange={setDialogOpen}>
        <DialogContent className="max-w-md">
          <DialogHeader>
            <DialogTitle>{editingId ? 'Chỉnh sửa tài xế' : 'Thêm tài xế mới'}</DialogTitle>
          </DialogHeader>
          <div className="grid grid-cols-2 gap-4 py-2">
            {!editingId && (
              <div className="col-span-2">
                <label className="block text-xs font-medium mb-1">user_id tài khoản đã có *</label>
                <Input placeholder="UUID của user vai trò DRIVER" value={form.userId || ''} onChange={e => setForm(f => ({ ...f, userId: e.target.value }))} className={errors.userId ? 'border-rose-500' : ''} />
                {errors.userId && <p className="text-xs text-rose-600 mt-1">{errors.userId}</p>}
              </div>
            )}
            {editingId && (
              <div className="col-span-2">
                <label className="block text-xs font-medium mb-1">Họ tên (từ tài khoản, không sửa tại đây)</label>
                <Input value={form.fullName} readOnly />
              </div>
            )}
            <div>
              <label className="block text-xs font-medium mb-1">Số điện thoại *</label>
              <Input placeholder="0912345678" value={form.phone} onChange={e => setForm(f => ({ ...f, phone: e.target.value }))} className={errors.phone ? 'border-rose-500' : ''} />
              {errors.phone && <p className="text-xs text-rose-600 mt-1">{errors.phone}</p>}
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Hạng bằng lái</label>
              <Select value={form.licenseClass} onChange={e => setForm(f => ({ ...f, licenseClass: e.target.value as 'D' | 'E' }))}>
                <option value="D">Hạng D</option>
                <option value="E">Hạng E</option>
              </Select>
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Số bằng lái *</label>
              <Input placeholder="D12345678" value={form.licenseNumber} onChange={e => setForm(f => ({ ...f, licenseNumber: e.target.value }))} className={errors.licenseNumber ? 'border-rose-500' : ''} />
              {errors.licenseNumber && <p className="text-xs text-rose-600 mt-1">{errors.licenseNumber}</p>}
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Hạn sử dụng bằng *</label>
              <Input type="date" value={form.licenseExpiry} onChange={e => setForm(f => ({ ...f, licenseExpiry: e.target.value }))} className={errors.licenseExpiry ? 'border-rose-500' : ''} />
              {errors.licenseExpiry && <p className="text-xs text-rose-600 mt-1">{errors.licenseExpiry}</p>}
            </div>
            <div className="col-span-2">
              <label className="block text-xs font-medium mb-1">Trạng thái làm việc</label>
              <Select value={form.status} onChange={e => setForm(f => ({ ...f, status: e.target.value as DriverStatus }))}>
                {Object.entries(STATUS_LABELS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
              </Select>
            </div>
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={() => setDialogOpen(false)} disabled={isSaving}>Hủy</Button>
            <Button onClick={() => void handleSave()} isLoading={isSaving}>{editingId ? 'Lưu thay đổi' : 'Thêm tài xế'}</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      {/* Detail Dialog */}
      <Dialog open={detailOpen} onOpenChange={setDetailOpen}>
        <DialogContent className="max-w-sm">
          <DialogHeader>
            <DialogTitle>Hồ sơ tài xế</DialogTitle>
          </DialogHeader>
          {selectedDriver && (
            <div className="space-y-3">
              <div className="flex items-center gap-4">
                <div className="h-14 w-14 rounded-full bg-primary/10 flex items-center justify-center font-bold text-xl text-primary">
                  {selectedDriver.fullName.split(' ').pop()?.charAt(0)}
                </div>
                <div>
                  <p className="font-bold text-foreground">{selectedDriver.fullName}</p>
                  <p className="text-sm text-muted-foreground">{selectedDriver.phone}</p>
                  <span className={cn('inline-flex items-center px-2 py-0.5 rounded-full text-xs font-medium border mt-1', STATUS_COLORS[selectedDriver.status as DriverStatus] || STATUS_COLORS.ACTIVE)}>
                    {STATUS_LABELS[selectedDriver.status as DriverStatus] || selectedDriver.status}
                  </span>
                </div>
              </div>
              <div className="grid grid-cols-2 gap-2 text-sm">
                {[
                  ['Số bằng lái', selectedDriver.licenseNumber],
                  ['Hạng bằng', `Hạng ${selectedDriver.licenseClass}`],
                  ['Hạn bằng', formatDate(selectedDriver.licenseExpiry)],
                  ['Chuyến hoàn thành', 'Chưa có API'],
                ].map(([l, v]) => (
                  <div key={l} className="p-2 rounded-lg bg-muted/40">
                    <p className="text-xs text-muted-foreground">{l}</p>
                    <p className="font-medium text-foreground">{v}</p>
                  </div>
                ))}
              </div>
            </div>
          )}
          <DialogFooter>
            <Button variant="outline" onClick={() => setDetailOpen(false)}>Đóng</Button>
            <Button onClick={() => { setDetailOpen(false); if (selectedDriver) openEdit(selectedDriver); }}>Chỉnh sửa</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      {/* Duty Toggle Confirm */}
      <Dialog open={!!offDutyConfirm} onOpenChange={() => setOffDutyConfirm(null)}>
        <DialogContent className="max-w-sm">
          <DialogHeader>
            <DialogTitle className="text-amber-600 flex items-center gap-2">
              <PowerOff className="w-5 h-5" />
              {offDutyConfirm?.status === 'OFF_DUTY' ? 'Bật trạng thái sẵn sàng' : 'Chuyển sang nghỉ phép'}
            </DialogTitle>
          </DialogHeader>
          <p className="text-sm text-muted-foreground">
            Bạn có muốn cập nhật trạng thái làm việc của tài xế <span className="font-semibold text-foreground">{offDutyConfirm?.fullName}</span> sang <span className="font-semibold">{offDutyConfirm?.status === 'OFF_DUTY' ? 'SẴN SÀNG' : 'NGHỈ PHÉP'}</span>?
          </p>
          <DialogFooter>
            <Button variant="outline" onClick={() => setOffDutyConfirm(null)}>Hủy</Button>
            <Button onClick={() => void handleToggleDuty()}>Xác nhận</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
};
