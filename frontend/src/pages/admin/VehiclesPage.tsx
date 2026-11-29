import React, { useState, useMemo } from 'react';
import {
  Bus, Plus, Search, Edit2, Trash2, Eye, AlertTriangle,
  CheckCircle2, Wrench, XCircle, Info
} from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Card, CardContent } from '@/components/ui/card';
import { Input } from '@/components/ui/input';
import { VehicleStatusBadge } from '@/components/domain/vehicle-status-badge';
import { StatCard } from '@/components/domain/stat-card';
import {
  Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter
} from '@/components/ui/dialog';
import { Select } from '@/components/ui/select';
import { mockVehicles, VEHICLE_STATUS_LABELS } from '@/lib/mock-data';
import { formatDate, isExpiringSoon, isExpired, cn } from '@/lib/utils';
import type { Vehicle, VehicleStatus } from '@/types';

type FormState = {
  licensePlate: string;
  vehicleType: string;
  seatCapacity: string;
  brand: string;
  manufactureYear: string;
  fuelConsumption: string;
  registrationExpiry: string;
  insuranceExpiry: string;
  currentOdometer: string;
  status: VehicleStatus;
};

const emptyForm: FormState = {
  licensePlate: '',
  vehicleType: '',
  seatCapacity: '29',
  brand: '',
  manufactureYear: '',
  fuelConsumption: '',
  registrationExpiry: '',
  insuranceExpiry: '',
  currentOdometer: '0',
  status: 'AVAILABLE',
};

export const VehiclesPage: React.FC = () => {
  const [vehicles, setVehicles] = useState<Vehicle[]>(mockVehicles);
  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState<string>('ALL');
  const [capacityFilter, setCapacityFilter] = useState<string>('ALL');
  const [dialogOpen, setDialogOpen] = useState(false);
  const [detailOpen, setDetailOpen] = useState(false);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [selectedVehicle, setSelectedVehicle] = useState<Vehicle | null>(null);
  const [form, setForm] = useState<FormState>(emptyForm);
  const [errors, setErrors] = useState<Partial<FormState>>({});
  const [isSaving, setIsSaving] = useState(false);
  const [alert, setAlert] = useState<{ type: 'success' | 'error'; msg: string } | null>(null);
  const [deleteConfirm, setDeleteConfirm] = useState<string | null>(null);

  // KPIs
  const kpi = useMemo(() => ({
    total: vehicles.length,
    available: vehicles.filter(v => v.status === 'AVAILABLE').length,
    inTrip: vehicles.filter(v => v.status === 'IN_TRIP').length,
    maintenance: vehicles.filter(v => v.status === 'MAINTENANCE').length,
  }), [vehicles]);

  // Filtered list
  const filtered = useMemo(() => {
    return vehicles.filter(v => {
      const matchSearch = !search ||
        v.licensePlate.toLowerCase().includes(search.toLowerCase()) ||
        v.brand.toLowerCase().includes(search.toLowerCase());
      const matchStatus = statusFilter === 'ALL' || v.status === statusFilter;
      const matchCap = capacityFilter === 'ALL' || String(v.seatCapacity) === capacityFilter;
      return matchSearch && matchStatus && matchCap;
    });
  }, [vehicles, search, statusFilter, capacityFilter]);

  const showAlert = (type: 'success' | 'error', msg: string) => {
    setAlert({ type, msg });
    setTimeout(() => setAlert(null), 3500);
  };

  const validate = (): boolean => {
    const e: Partial<FormState> = {};
    if (!form.licensePlate.trim()) e.licensePlate = 'Vui lòng nhập biển số';
    if (!form.brand.trim()) e.brand = 'Vui lòng nhập hãng xe';
    if (!form.manufactureYear || isNaN(Number(form.manufactureYear))) e.manufactureYear = 'Năm không hợp lệ';
    if (!form.registrationExpiry) e.registrationExpiry = 'Vui lòng chọn ngày';
    if (!form.insuranceExpiry) e.insuranceExpiry = 'Vui lòng chọn ngày';
    setErrors(e);
    return Object.keys(e).length === 0;
  };

  const openAdd = () => {
    setEditingId(null);
    setForm(emptyForm);
    setErrors({});
    setDialogOpen(true);
  };

  const openEdit = (v: Vehicle) => {
    setEditingId(v.id);
    setForm({
      licensePlate: v.licensePlate,
      vehicleType: v.vehicleType,
      seatCapacity: String(v.seatCapacity),
      brand: v.brand,
      manufactureYear: String(v.manufactureYear),
      fuelConsumption: String(v.fuelConsumption),
      registrationExpiry: v.registrationExpiry,
      insuranceExpiry: v.insuranceExpiry,
      currentOdometer: String(v.currentOdometer),
      status: v.status,
    });
    setErrors({});
    setDialogOpen(true);
  };

  const handleSave = () => {
    if (!validate()) return;
    setIsSaving(true);
    setTimeout(() => {
      const data: Vehicle = {
        id: editingId || `v-${Date.now()}`,
        licensePlate: form.licensePlate.toUpperCase().trim(),
        vehicleType: form.vehicleType || 'Xe khách',
        seatCapacity: Number(form.seatCapacity) as 29 | 35 | 45,
        brand: form.brand,
        manufactureYear: Number(form.manufactureYear),
        fuelConsumption: Number(form.fuelConsumption) || 12,
        status: form.status,
        registrationExpiry: form.registrationExpiry,
        insuranceExpiry: form.insuranceExpiry,
        currentOdometer: Number(form.currentOdometer) || 0,
      };
      if (editingId) {
        setVehicles(vs => vs.map(v => v.id === editingId ? data : v));
        showAlert('success', `Đã cập nhật xe ${data.licensePlate}`);
      } else {
        setVehicles(vs => [data, ...vs]);
        showAlert('success', `Đã thêm xe ${data.licensePlate}`);
      }
      setIsSaving(false);
      setDialogOpen(false);
    }, 800);
  };

  const handleDelete = (id: string) => {
    setVehicles(vs => vs.filter(v => v.id !== id));
    setDeleteConfirm(null);
    showAlert('success', 'Đã xóa xe khỏi hệ thống');
  };

  const handleStatusChange = (id: string, status: VehicleStatus) => {
    setVehicles(vs => vs.map(v => v.id === id ? { ...v, status } : v));
    showAlert('success', `Đã cập nhật trạng thái: ${VEHICLE_STATUS_LABELS[status]}`);
  };

  const expiryClass = (date: string) => {
    if (isExpired(date)) return 'text-rose-600 font-semibold';
    if (isExpiringSoon(date, 60)) return 'text-amber-600 font-semibold';
    return 'text-muted-foreground';
  };

  const expiryIcon = (date: string) => {
    if (isExpired(date)) return <XCircle className="w-3 h-3 text-rose-500 inline mr-1" />;
    if (isExpiringSoon(date, 60)) return <AlertTriangle className="w-3 h-3 text-amber-500 inline mr-1" />;
    return <CheckCircle2 className="w-3 h-3 text-emerald-500 inline mr-1" />;
  };

  return (
    <div className="space-y-6">
      {/* Alert */}
      {alert && (
        <div className={cn(
          'flex items-center gap-2 px-4 py-3 rounded-lg border text-sm font-medium',
          alert.type === 'success'
            ? 'bg-emerald-50 dark:bg-emerald-950/40 border-emerald-200 dark:border-emerald-800 text-emerald-800 dark:text-emerald-300'
            : 'bg-rose-50 dark:bg-rose-950/40 border-rose-200 dark:border-rose-800 text-rose-800 dark:text-rose-300'
        )}>
          {alert.type === 'success' ? <CheckCircle2 className="w-4 h-4" /> : <XCircle className="w-4 h-4" />}
          {alert.msg}
        </div>
      )}

      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold tracking-tight flex items-center gap-2">
            <Bus className="w-5 h-5 text-primary" /> Quản lý đội xe
          </h1>
          <p className="text-xs text-muted-foreground mt-0.5">
            Xe 29, 35, 45 chỗ — Đăng kiểm, bảo hiểm và tình trạng hoạt động
          </p>
        </div>
        <Button onClick={openAdd} className="gap-2 shrink-0">
          <Plus className="w-4 h-4" /> Thêm xe mới
        </Button>
      </div>

      {/* KPIs */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <StatCard title="Tổng số xe" value={`${kpi.total} xe`} icon={Bus} variant="primary" />
        <StatCard title="Sẵn sàng" value={`${kpi.available} xe`} icon={CheckCircle2} variant="success" />
        <StatCard title="Đang chạy" value={`${kpi.inTrip} xe`} icon={Bus} variant="primary" />
        <StatCard title="Bảo dưỡng" value={`${kpi.maintenance} xe`} icon={Wrench} variant="warning" />
      </div>

      {/* Filters */}
      <Card>
        <CardContent className="p-4">
          <div className="flex flex-col sm:flex-row gap-3">
            <div className="relative flex-1">
              <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-muted-foreground" />
              <Input
                placeholder="Tìm biển số, hãng xe..."
                value={search}
                onChange={e => setSearch(e.target.value)}
                className="pl-9"
              />
            </div>
            <Select value={statusFilter} onChange={e => setStatusFilter(e.target.value)} className="sm:w-48">
              <option value="ALL">Tất cả trạng thái</option>
              {Object.entries(VEHICLE_STATUS_LABELS).map(([k, v]) => (
                <option key={k} value={k}>{v}</option>
              ))}
            </Select>
            <Select value={capacityFilter} onChange={e => setCapacityFilter(e.target.value)} className="sm:w-36">
              <option value="ALL">Tất cả loại xe</option>
              <option value="29">29 chỗ</option>
              <option value="35">35 chỗ</option>
              <option value="45">45 chỗ</option>
            </Select>
          </div>
        </CardContent>
      </Card>

      {/* Vehicle Cards Grid */}
      {filtered.length === 0 ? (
        <div className="flex flex-col items-center justify-center py-16 text-center">
          <Bus className="w-12 h-12 text-muted-foreground/40 mb-3" />
          <p className="font-medium text-muted-foreground">Không tìm thấy xe nào</p>
          <p className="text-xs text-muted-foreground mt-1">Thay đổi bộ lọc hoặc thêm xe mới</p>
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
          {filtered.map(v => (
            <Card key={v.id} className="hover:shadow-md transition-shadow">
              <CardContent className="p-5 space-y-4">
                {/* Plate & Status */}
                <div className="flex items-start justify-between">
                  <div>
                    <p className="font-mono font-bold text-lg tracking-wider text-foreground">{v.licensePlate}</p>
                    <p className="text-xs text-muted-foreground">{v.brand} · {v.manufactureYear}</p>
                  </div>
                  <VehicleStatusBadge status={v.status} />
                </div>

                {/* Specs */}
                <div className="grid grid-cols-3 gap-2 text-center">
                  <div className="p-2 rounded-lg bg-muted/40">
                    <p className="text-xs text-muted-foreground">Chỗ ngồi</p>
                    <p className="font-bold text-foreground">{v.seatCapacity}</p>
                  </div>
                  <div className="p-2 rounded-lg bg-muted/40">
                    <p className="text-xs text-muted-foreground">Nhiên liệu</p>
                    <p className="font-bold text-foreground">{v.fuelConsumption}L</p>
                  </div>
                  <div className="p-2 rounded-lg bg-muted/40">
                    <p className="text-xs text-muted-foreground">Odometer</p>
                    <p className="font-bold text-foreground font-mono text-xs">{v.currentOdometer.toLocaleString()}</p>
                  </div>
                </div>

                {/* Expiry */}
                <div className="space-y-1 text-xs">
                  <div className="flex items-center justify-between">
                    <span className="text-muted-foreground">Đăng kiểm:</span>
                    <span className={expiryClass(v.registrationExpiry)}>
                      {expiryIcon(v.registrationExpiry)}{formatDate(v.registrationExpiry)}
                    </span>
                  </div>
                  <div className="flex items-center justify-between">
                    <span className="text-muted-foreground">Bảo hiểm:</span>
                    <span className={expiryClass(v.insuranceExpiry)}>
                      {expiryIcon(v.insuranceExpiry)}{formatDate(v.insuranceExpiry)}
                    </span>
                  </div>
                </div>

                {/* Change status */}
                <div className="flex items-center gap-1 pt-1 border-t">
                  <span className="text-xs text-muted-foreground mr-auto">Đổi trạng thái:</span>
                  {(['AVAILABLE', 'MAINTENANCE', 'INACTIVE'] as VehicleStatus[])
                    .filter(s => s !== v.status)
                    .map(s => (
                      <button
                        key={s}
                        onClick={() => handleStatusChange(v.id, s)}
                        className="text-[10px] px-1.5 py-0.5 rounded border hover:bg-muted transition-colors text-muted-foreground"
                      >
                        {VEHICLE_STATUS_LABELS[s]}
                      </button>
                    ))}
                </div>

                {/* Actions */}
                <div className="flex gap-2">
                  <Button size="sm" variant="outline" className="flex-1 gap-1 h-8 text-xs"
                    onClick={() => { setSelectedVehicle(v); setDetailOpen(true); }}>
                    <Eye className="w-3.5 h-3.5" /> Chi tiết
                  </Button>
                  <Button size="sm" variant="outline" className="gap-1 h-8 text-xs"
                    onClick={() => openEdit(v)}>
                    <Edit2 className="w-3.5 h-3.5" />
                  </Button>
                  <Button size="sm" variant="destructive" className="gap-1 h-8 text-xs"
                    onClick={() => setDeleteConfirm(v.id)}>
                    <Trash2 className="w-3.5 h-3.5" />
                  </Button>
                </div>
              </CardContent>
            </Card>
          ))}
        </div>
      )}

      {/* Add/Edit Dialog */}
      <Dialog open={dialogOpen} onOpenChange={setDialogOpen}>
        <DialogContent className="max-w-lg max-h-[90vh] overflow-y-auto">
          <DialogHeader>
            <DialogTitle>{editingId ? 'Chỉnh sửa thông tin xe' : 'Thêm xe mới'}</DialogTitle>
          </DialogHeader>
          <div className="grid grid-cols-2 gap-4 py-2">
            <div className="col-span-2">
              <label className="block text-xs font-medium mb-1">Biển số xe *</label>
              <Input
                placeholder="VD: 29B-123.45"
                value={form.licensePlate}
                onChange={e => setForm(f => ({ ...f, licensePlate: e.target.value }))}
                className={errors.licensePlate ? 'border-rose-500' : ''}
              />
              {errors.licensePlate && <p className="text-xs text-rose-600 mt-1">{errors.licensePlate}</p>}
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Hãng xe *</label>
              <Input
                placeholder="VD: Hyundai Universe"
                value={form.brand}
                onChange={e => setForm(f => ({ ...f, brand: e.target.value }))}
                className={errors.brand ? 'border-rose-500' : ''}
              />
              {errors.brand && <p className="text-xs text-rose-600 mt-1">{errors.brand}</p>}
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Loại xe</label>
              <Input
                placeholder="VD: Xe khách VIP"
                value={form.vehicleType}
                onChange={e => setForm(f => ({ ...f, vehicleType: e.target.value }))}
              />
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Số chỗ ngồi</label>
              <Select value={form.seatCapacity} onChange={e => setForm(f => ({ ...f, seatCapacity: e.target.value }))}>
                <option value="29">29 chỗ</option>
                <option value="35">35 chỗ</option>
                <option value="45">45 chỗ</option>
              </Select>
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Năm sản xuất *</label>
              <Input
                type="number" placeholder="2022"
                value={form.manufactureYear}
                onChange={e => setForm(f => ({ ...f, manufactureYear: e.target.value }))}
                className={errors.manufactureYear ? 'border-rose-500' : ''}
              />
              {errors.manufactureYear && <p className="text-xs text-rose-600 mt-1">{errors.manufactureYear}</p>}
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Tiêu hao nhiên liệu (L/100km)</label>
              <Input
                type="number" step="0.1" placeholder="12.0"
                value={form.fuelConsumption}
                onChange={e => setForm(f => ({ ...f, fuelConsumption: e.target.value }))}
              />
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Số km hiện tại</label>
              <Input
                type="number" placeholder="0"
                value={form.currentOdometer}
                onChange={e => setForm(f => ({ ...f, currentOdometer: e.target.value }))}
              />
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Trạng thái</label>
              <Select value={form.status} onChange={e => setForm(f => ({ ...f, status: e.target.value as VehicleStatus }))}>
                {Object.entries(VEHICLE_STATUS_LABELS).map(([k, v]) => (
                  <option key={k} value={k}>{v}</option>
                ))}
              </Select>
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Hạn đăng kiểm *</label>
              <Input
                type="date"
                value={form.registrationExpiry}
                onChange={e => setForm(f => ({ ...f, registrationExpiry: e.target.value }))}
                className={errors.registrationExpiry ? 'border-rose-500' : ''}
              />
              {errors.registrationExpiry && <p className="text-xs text-rose-600 mt-1">{errors.registrationExpiry}</p>}
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Hạn bảo hiểm *</label>
              <Input
                type="date"
                value={form.insuranceExpiry}
                onChange={e => setForm(f => ({ ...f, insuranceExpiry: e.target.value }))}
                className={errors.insuranceExpiry ? 'border-rose-500' : ''}
              />
              {errors.insuranceExpiry && <p className="text-xs text-rose-600 mt-1">{errors.insuranceExpiry}</p>}
            </div>
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={() => setDialogOpen(false)} disabled={isSaving}>Hủy</Button>
            <Button onClick={handleSave} isLoading={isSaving}>
              {editingId ? 'Lưu thay đổi' : 'Thêm xe'}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      {/* Detail Dialog */}
      <Dialog open={detailOpen} onOpenChange={setDetailOpen}>
        <DialogContent className="max-w-lg">
          <DialogHeader>
            <DialogTitle className="font-mono">
              {selectedVehicle?.licensePlate} — Chi tiết xe
            </DialogTitle>
          </DialogHeader>
          {selectedVehicle && (
            <div className="space-y-4">
              <div className="grid grid-cols-2 gap-3 text-sm">
                {[
                  ['Hãng xe', selectedVehicle.brand],
                  ['Loại xe', selectedVehicle.vehicleType],
                  ['Số chỗ', `${selectedVehicle.seatCapacity} chỗ`],
                  ['Năm SX', String(selectedVehicle.manufactureYear)],
                  ['Tiêu hao', `${selectedVehicle.fuelConsumption} L/100km`],
                  ['Odometer', `${selectedVehicle.currentOdometer.toLocaleString()} km`],
                  ['Đăng kiểm', formatDate(selectedVehicle.registrationExpiry)],
                  ['Bảo hiểm', formatDate(selectedVehicle.insuranceExpiry)],
                ].map(([label, val]) => (
                  <div key={label} className="p-3 rounded-lg bg-muted/40">
                    <p className="text-xs text-muted-foreground">{label}</p>
                    <p className="font-medium text-foreground mt-0.5">{val}</p>
                  </div>
                ))}
              </div>
              <div className="flex items-center gap-2 p-3 rounded-lg bg-muted/40">
                <Info className="w-4 h-4 text-muted-foreground" />
                <p className="text-xs text-muted-foreground">
                  Lịch sử bảo dưỡng sẽ được tích hợp khi kết nối backend API
                </p>
              </div>
            </div>
          )}
          <DialogFooter>
            <Button variant="outline" onClick={() => setDetailOpen(false)}>Đóng</Button>
            <Button onClick={() => { setDetailOpen(false); if (selectedVehicle) openEdit(selectedVehicle); }}>
              Chỉnh sửa
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      {/* Delete Confirm Dialog */}
      <Dialog open={!!deleteConfirm} onOpenChange={() => setDeleteConfirm(null)}>
        <DialogContent className="max-w-sm">
          <DialogHeader>
            <DialogTitle className="text-rose-600 flex items-center gap-2">
              <Trash2 className="w-5 h-5" /> Xác nhận xóa xe
            </DialogTitle>
          </DialogHeader>
          <p className="text-sm text-muted-foreground">
            Bạn có chắc muốn xóa xe này? Thao tác này không thể hoàn tác.
          </p>
          <DialogFooter>
            <Button variant="outline" onClick={() => setDeleteConfirm(null)}>Hủy</Button>
            <Button variant="destructive" onClick={() => deleteConfirm && handleDelete(deleteConfirm)}>
              Xóa xe
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
};
