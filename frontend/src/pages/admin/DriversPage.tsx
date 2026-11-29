import React, { useState, useMemo } from 'react';
import {
  UserCheck, Plus, Search, Edit2, Trash2, Eye,
  CheckCircle2, AlertTriangle, XCircle, Phone, Award
} from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Card, CardContent } from '@/components/ui/card';

import { Input } from '@/components/ui/input';
import { StatCard } from '@/components/domain/stat-card';
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from '@/components/ui/dialog';
import { Select } from '@/components/ui/select';
import { mockDrivers } from '@/lib/mock-data';
import { formatDate, isExpiringSoon, isExpired, cn } from '@/lib/utils';
import type { Driver } from '@/types';

type DriverStatus = 'ACTIVE' | 'ON_TRIP' | 'OFF_DUTY';

type FormState = {
  fullName: string;
  phone: string;
  licenseNumber: string;
  licenseClass: 'D' | 'E';
  licenseExpiry: string;
  status: DriverStatus;
};

const emptyForm: FormState = {
  fullName: '',
  phone: '',
  licenseNumber: '',
  licenseClass: 'D',
  licenseExpiry: '',
  status: 'ACTIVE',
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

export const DriversPage: React.FC = () => {
  const [drivers, setDrivers] = useState<Driver[]>(mockDrivers);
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
  const [deleteConfirm, setDeleteConfirm] = useState<string | null>(null);

  const kpi = useMemo(() => ({
    total: drivers.length,
    active: drivers.filter(d => d.status === 'ACTIVE').length,
    onTrip: drivers.filter(d => d.status === 'ON_TRIP').length,
    offDuty: drivers.filter(d => d.status === 'OFF_DUTY').length,
  }), [drivers]);

  const filtered = useMemo(() => drivers.filter(d => {
    const q = search.toLowerCase();
    const matchSearch = !search || d.fullName.toLowerCase().includes(q) || d.phone.includes(q) || d.licenseNumber.toLowerCase().includes(q);
    const matchStatus = statusFilter === 'ALL' || d.status === statusFilter;
    const matchClass = classFilter === 'ALL' || d.licenseClass === classFilter;
    return matchSearch && matchStatus && matchClass;
  }), [drivers, search, statusFilter, classFilter]);

  const showAlert = (type: 'success' | 'error', msg: string) => {
    setAlert({ type, msg });
    setTimeout(() => setAlert(null), 3500);
  };

  const validate = (): boolean => {
    const e: Partial<FormState> = {};
    if (!form.fullName.trim()) e.fullName = 'Vui lòng nhập họ tên';
    if (!form.phone.trim()) e.phone = 'Vui lòng nhập số điện thoại';
    if (!form.licenseNumber.trim()) e.licenseNumber = 'Vui lòng nhập số bằng lái';
    if (!form.licenseExpiry) e.licenseExpiry = 'Vui lòng chọn ngày';
    setErrors(e);
    return Object.keys(e).length === 0;
  };

  const openAdd = () => { setEditingId(null); setForm(emptyForm); setErrors({}); setDialogOpen(true); };
  const openEdit = (d: Driver) => {
    setEditingId(d.id);
    setForm({
      fullName: d.fullName, phone: d.phone, licenseNumber: d.licenseNumber,
      licenseClass: d.licenseClass as 'D' | 'E', licenseExpiry: d.licenseExpiry,
      status: d.status as DriverStatus,
    });
    setErrors({}); setDialogOpen(true);
  };

  const handleSave = () => {
    if (!validate()) return;
    setIsSaving(true);
    setTimeout(() => {
      const data: Driver = {
        id: editingId || `d-${Date.now()}`,
        userId: `u-${Date.now()}`,
        fullName: form.fullName,
        phone: form.phone,
        licenseNumber: form.licenseNumber.toUpperCase(),
        licenseClass: form.licenseClass,
        licenseExpiry: form.licenseExpiry,
        status: form.status,
        completedTripsCount: editingId ? (drivers.find(d => d.id === editingId)?.completedTripsCount ?? 0) : 0,
      };
      if (editingId) {
        setDrivers(ds => ds.map(d => d.id === editingId ? data : d));
        showAlert('success', `Đã cập nhật tài xế ${data.fullName}`);
      } else {
        setDrivers(ds => [data, ...ds]);
        showAlert('success', `Đã thêm tài xế ${data.fullName}`);
      }
      setIsSaving(false); setDialogOpen(false);
    }, 800);
  };

  const handleDelete = (id: string) => {
    setDrivers(ds => ds.filter(d => d.id !== id));
    setDeleteConfirm(null);
    showAlert('success', 'Đã xóa tài xế');
  };

  const licenseExpiryBadge = (d: Driver) => {
    if (isExpired(d.licenseExpiry)) return <span className="text-rose-600 font-semibold flex items-center gap-1"><XCircle className="w-3 h-3" />Hết hạn</span>;
    if (isExpiringSoon(d.licenseExpiry, 60)) return <span className="text-amber-600 font-semibold flex items-center gap-1"><AlertTriangle className="w-3 h-3" />Sắp hết</span>;
    return <span className="text-emerald-600 flex items-center gap-1"><CheckCircle2 className="w-3 h-3" />Còn hạn</span>;
  };

  return (
    <div className="space-y-6">
      {alert && (
        <div className={cn('flex items-center gap-2 px-4 py-3 rounded-lg border text-sm font-medium',
          alert.type === 'success'
            ? 'bg-emerald-50 dark:bg-emerald-950/40 border-emerald-200 dark:border-emerald-800 text-emerald-800 dark:text-emerald-300'
            : 'bg-rose-50 dark:bg-rose-950/40 border-rose-200 dark:border-rose-800 text-rose-800 dark:text-rose-300')}>
          {alert.type === 'success' ? <CheckCircle2 className="w-4 h-4" /> : <XCircle className="w-4 h-4" />}
          {alert.msg}
        </div>
      )}

      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold tracking-tight flex items-center gap-2">
            <UserCheck className="w-5 h-5 text-primary" /> Đội ngũ tài xế
          </h1>
          <p className="text-xs text-muted-foreground mt-0.5">Hồ sơ, bằng lái, trạng thái và lịch sử chuyến đi</p>
        </div>
        <Button onClick={openAdd} className="gap-2 shrink-0"><Plus className="w-4 h-4" /> Thêm tài xế</Button>
      </div>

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

      {/* Table */}
      {filtered.length === 0 ? (
        <div className="flex flex-col items-center justify-center py-16 text-center">
          <UserCheck className="w-12 h-12 text-muted-foreground/40 mb-3" />
          <p className="font-medium text-muted-foreground">Không tìm thấy tài xế nào</p>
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
                            <Phone className="w-3 h-3" />{d.phone}
                          </p>
                        </div>
                      </div>
                    </td>
                    <td className="px-4 py-3">
                      <p className="font-mono text-xs">{d.licenseNumber}</p>
                      <span className="text-xs px-1.5 py-0.5 rounded bg-primary/10 text-primary font-semibold">Hạng {d.licenseClass}</span>
                    </td>
                    <td className="px-4 py-3 text-xs">
                      <p>{formatDate(d.licenseExpiry)}</p>
                      {licenseExpiryBadge(d)}
                    </td>
                    <td className="px-4 py-3">
                      <span className={cn('inline-flex items-center px-2.5 py-1 rounded-full text-xs font-medium border', STATUS_COLORS[d.status as DriverStatus])}>
                        {STATUS_LABELS[d.status as DriverStatus]}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-center">
                      <span className="flex items-center justify-center gap-1 text-sm font-semibold">
                        <Award className="w-3.5 h-3.5 text-amber-500" />{d.completedTripsCount}
                      </span>
                    </td>
                    <td className="px-4 py-3">
                      <div className="flex items-center justify-end gap-1">
                        <Button size="sm" variant="ghost" className="h-7 w-7 p-0" onClick={() => { setSelectedDriver(d); setDetailOpen(true); }}>
                          <Eye className="w-3.5 h-3.5" />
                        </Button>
                        <Button size="sm" variant="ghost" className="h-7 w-7 p-0" onClick={() => openEdit(d)}>
                          <Edit2 className="w-3.5 h-3.5" />
                        </Button>
                        <Button size="sm" variant="ghost" className="h-7 w-7 p-0 text-rose-500 hover:text-rose-600 hover:bg-rose-50 dark:hover:bg-rose-950/40"
                          onClick={() => setDeleteConfirm(d.id)}>
                          <Trash2 className="w-3.5 h-3.5" />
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
            <div className="col-span-2">
              <label className="block text-xs font-medium mb-1">Họ và tên *</label>
              <Input placeholder="Nguyễn Văn A" value={form.fullName} onChange={e => setForm(f => ({ ...f, fullName: e.target.value }))} className={errors.fullName ? 'border-rose-500' : ''} />
              {errors.fullName && <p className="text-xs text-rose-600 mt-1">{errors.fullName}</p>}
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Số điện thoại *</label>
              <Input placeholder="0912 345 678" value={form.phone} onChange={e => setForm(f => ({ ...f, phone: e.target.value }))} className={errors.phone ? 'border-rose-500' : ''} />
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
            <div>
              <label className="block text-xs font-medium mb-1">Trạng thái</label>
              <Select value={form.status} onChange={e => setForm(f => ({ ...f, status: e.target.value as DriverStatus }))}>
                {Object.entries(STATUS_LABELS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
              </Select>
            </div>
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={() => setDialogOpen(false)} disabled={isSaving}>Hủy</Button>
            <Button onClick={handleSave} isLoading={isSaving}>{editingId ? 'Lưu thay đổi' : 'Thêm tài xế'}</Button>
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
                  <span className={cn('inline-flex items-center px-2 py-0.5 rounded-full text-xs font-medium border mt-1', STATUS_COLORS[selectedDriver.status as DriverStatus])}>
                    {STATUS_LABELS[selectedDriver.status as DriverStatus]}
                  </span>
                </div>
              </div>
              <div className="grid grid-cols-2 gap-2 text-sm">
                {[
                  ['Số bằng lái', selectedDriver.licenseNumber],
                  ['Hạng bằng', `Hạng ${selectedDriver.licenseClass}`],
                  ['Hạn bằng', formatDate(selectedDriver.licenseExpiry)],
                  ['Chuyến HT', `${selectedDriver.completedTripsCount} chuyến`],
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

      {/* Delete Confirm */}
      <Dialog open={!!deleteConfirm} onOpenChange={() => setDeleteConfirm(null)}>
        <DialogContent className="max-w-sm">
          <DialogHeader>
            <DialogTitle className="text-rose-600">Xác nhận xóa tài xế?</DialogTitle>
          </DialogHeader>
          <p className="text-sm text-muted-foreground">Dữ liệu tài xế sẽ bị xóa. Thao tác không thể hoàn tác.</p>
          <DialogFooter>
            <Button variant="outline" onClick={() => setDeleteConfirm(null)}>Hủy</Button>
            <Button variant="destructive" onClick={() => deleteConfirm && handleDelete(deleteConfirm)}>Xóa</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
};
