import React, { useState, useMemo, useEffect, useCallback } from 'react';
import {
  Bus, Plus, Search, Edit2, Eye, AlertTriangle,
  CheckCircle2, Wrench, XCircle, Info, Loader2, PowerOff, RefreshCw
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
import { VEHICLE_STATUS_LABELS } from '@/lib/mock-data';
import { formatDate, isExpiringSoon, isExpired, cn } from '@/lib/utils';
import type { Vehicle, VehicleStatus } from '@/types';
import { vehicleService } from '@/services/vehicles';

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
  manufactureYear: new Date().getFullYear().toString(),
  fuelConsumption: '12',
  registrationExpiry: '',
  insuranceExpiry: '',
  currentOdometer: '0',
  status: 'AVAILABLE',
};

export const VehiclesPage: React.FC = () => {
  const [vehicles, setVehicles] = useState<Vehicle[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);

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
  const [deactivateConfirm, setDeactivateConfirm] = useState<Vehicle | null>(null);

  const loadData = useCallback(async () => {
    setIsLoading(true);
    setLoadError(null);
    try {
      const response = await vehicleService.getVehicles({
        status: statusFilter !== 'ALL' ? statusFilter : undefined,
        search: search.trim() ? search.trim() : undefined,
      });
      setVehicles(response.items);
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : 'Không thể tải danh sách xe từ máy chủ';
      setLoadError(msg);
    } finally {
      setIsLoading(false);
    }
  }, [search, statusFilter]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  // KPIs
  const kpi = useMemo(() => ({
    total: vehicles.length,
    available: vehicles.filter(v => v.status === 'AVAILABLE').length,
    inTrip: vehicles.filter(v => v.status === 'IN_TRIP').length,
    maintenance: vehicles.filter(v => v.status === 'MAINTENANCE').length,
  }), [vehicles]);

  // Filtered list (capacity filter applied client side)
  const filtered = useMemo(() => {
    return vehicles.filter(v => {
      const matchCap = capacityFilter === 'ALL' || String(v.seatCapacity) === capacityFilter;
      return matchCap;
    });
  }, [vehicles, capacityFilter]);

  const showAlert = (type: 'success' | 'error', msg: string) => {
    setAlert({ type, msg });
    setTimeout(() => setAlert(null), 4000);
  };

  const validate = (): boolean => {
    const e: Partial<FormState> = {};
    if (!form.licensePlate.trim()) e.licensePlate = 'Vui lòng nhập biển số';
    if (!form.vehicleType.trim()) e.vehicleType = 'Vui lòng nhập loại xe';
    if (!form.brand.trim()) e.brand = 'Vui lòng nhập hãng xe';
    const seats = Number(form.seatCapacity);
    if (!form.seatCapacity || Number.isNaN(seats) || seats <= 0) e.seatCapacity = 'Sức chứa phải lớn hơn 0';
    const year = Number(form.manufactureYear);
    if (!form.manufactureYear || isNaN(year) || year < 1990 || year > 2030) {
      e.manufactureYear = 'Năm sản xuất từ 1990 đến 2030';
    }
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

  const handleSave = async () => {
    if (!validate()) return;
    setIsSaving(true);
    try {
      if (editingId) {
        const updated = await vehicleService.updateVehicle(editingId, {
          licensePlate: form.licensePlate,
          vehicleType: form.vehicleType.trim(),
          seatCapacity: Number(form.seatCapacity),
          brand: form.brand,
          manufactureYear: Number(form.manufactureYear),
          fuelConsumption: form.fuelConsumption.trim() ? Number(form.fuelConsumption) : undefined,
          status: form.status,
          registrationExpiry: form.registrationExpiry,
          insuranceExpiry: form.insuranceExpiry,
          currentOdometer: Number(form.currentOdometer) || 0,
        });
        setVehicles(vs => vs.map(v => v.id === editingId ? updated : v));
        showAlert('success', `Đã cập nhật xe ${updated.licensePlate}`);
      } else {
        const created = await vehicleService.createVehicle({
          licensePlate: form.licensePlate,
          vehicleType: form.vehicleType.trim(),
          seatCapacity: Number(form.seatCapacity),
          brand: form.brand,
          manufactureYear: Number(form.manufactureYear),
          fuelConsumption: form.fuelConsumption.trim() ? Number(form.fuelConsumption) : undefined,
          status: form.status,
          registrationExpiry: form.registrationExpiry,
          insuranceExpiry: form.insuranceExpiry,
          currentOdometer: Number(form.currentOdometer) || 0,
        });
        setVehicles(vs => [created, ...vs]);
        showAlert('success', `Đã thêm xe mới: ${created.licensePlate}`);
      }
      setDialogOpen(false);
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : 'Lỗi khi lưu thông tin xe';
      showAlert('error', msg);
    } finally {
      setIsSaving(false);
    }
  };

  const handleStatusChange = async (id: string, status: VehicleStatus) => {
    try {
      const updated = await vehicleService.updateVehicleStatus(id, status);
      setVehicles(vs => vs.map(v => v.id === id ? updated : v));
      showAlert('success', `Đã cập nhật trạng thái: ${VEHICLE_STATUS_LABELS[status] || status}`);
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : 'Không thể cập nhật trạng thái';
      showAlert('error', msg);
    }
  };

  const handleDeactivate = async () => {
    if (!deactivateConfirm) return;
    try {
      const targetStatus: VehicleStatus = deactivateConfirm.status === 'INACTIVE' ? 'AVAILABLE' : 'INACTIVE';
      const updated = await vehicleService.updateVehicleStatus(deactivateConfirm.id, targetStatus);
      setVehicles(vs => vs.map(v => v.id === deactivateConfirm.id ? updated : v));
      setDeactivateConfirm(null);
      showAlert(
        'success',
        targetStatus === 'INACTIVE'
          ? `Đã ngừng hoạt động xe ${updated.licensePlate} (Theo D-12)`
          : `Đã kích hoạt lại xe ${updated.licensePlate}`
      );
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : 'Không thể thay đổi trạng thái xe';
      showAlert('error', msg);
    }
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
      {/* Alert Banner */}
      {alert && (
        <div className={cn(
          'flex items-center gap-2 px-4 py-3 rounded-lg border text-sm font-medium',
          alert.type === 'success'
            ? 'bg-emerald-50 dark:bg-emerald-950/40 border-emerald-200 dark:border-emerald-800 text-emerald-800 dark:text-emerald-300'
            : 'bg-rose-50 dark:bg-rose-950/40 border-rose-200 dark:border-rose-800 text-rose-800 dark:text-rose-300'
        )}>
          {alert.type === 'success' ? <CheckCircle2 className="w-4 h-4 shrink-0" /> : <XCircle className="w-4 h-4 shrink-0" />}
          <span>{alert.msg}</span>
        </div>
      )}

      {/* Error Banner when load fails */}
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
            <Bus className="w-5 h-5 text-primary" /> Quản lý đội xe
          </h1>
          <p className="text-xs text-muted-foreground mt-0.5">
            Xe 29, 35, 45 chỗ — Kết nối API thực `/api/v1/vehicles/`
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Button variant="outline" size="sm" onClick={() => void loadData()} disabled={isLoading} className="gap-1.5 h-9 text-xs">
            <RefreshCw className={cn('w-3.5 h-3.5', isLoading && 'animate-spin')} />
            Làm mới
          </Button>
          <Button onClick={openAdd} className="gap-2 shrink-0 h-9">
            <Plus className="w-4 h-4" /> Thêm xe mới
          </Button>
        </div>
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

      {/* Loading State */}
      {isLoading ? (
        <div className="flex flex-col items-center justify-center py-20 text-center space-y-3">
          <Loader2 className="w-8 h-8 animate-spin text-primary" />
          <p className="text-sm text-muted-foreground">Đang tải danh sách đội xe từ máy chủ...</p>
        </div>
      ) : filtered.length === 0 ? (
        <div className="flex flex-col items-center justify-center py-16 text-center border rounded-xl bg-card">
          <Bus className="w-12 h-12 text-muted-foreground/40 mb-3" />
          <p className="font-medium text-foreground">Không tìm thấy xe nào</p>
          <p className="text-xs text-muted-foreground mt-1">Thay đổi bộ lọc tìm kiếm hoặc thêm xe mới</p>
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
                <div className="flex items-center gap-1 pt-1 border-t flex-wrap">
                  <span className="text-xs text-muted-foreground mr-auto">Đổi trạng thái:</span>
                  {(['AVAILABLE', 'MAINTENANCE', 'INACTIVE'] as VehicleStatus[])
                    .filter(s => s !== v.status)
                    .map(s => (
                      <button
                        key={s}
                        onClick={() => void handleStatusChange(v.id, s)}
                        className="text-[10px] px-1.5 py-0.5 rounded border hover:bg-muted transition-colors text-muted-foreground font-medium"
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
                    <Edit2 className="w-3.5 h-3.5" /> Sửa
                  </Button>
                  <Button
                    size="sm"
                    variant={v.status === 'INACTIVE' ? 'outline' : 'destructive'}
                    className="gap-1 h-8 text-xs"
                    title={v.status === 'INACTIVE' ? 'Kích hoạt lại' : 'Ngừng hoạt động (D-12)'}
                    onClick={() => setDeactivateConfirm(v)}
                  >
                    <PowerOff className="w-3.5 h-3.5" />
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
              <label className="block text-xs font-medium mb-1">Loại xe *</label>
              <Input
                placeholder="VD: Xe khách"
                value={form.vehicleType}
                onChange={e => setForm(f => ({ ...f, vehicleType: e.target.value }))}
                className={errors.vehicleType ? 'border-rose-500' : ''}
              />
              {errors.vehicleType && <p className="text-xs text-rose-600 mt-1">{errors.vehicleType}</p>}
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
              <label className="block text-xs font-medium mb-1">Trạng thái ban đầu</label>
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
            <Button onClick={() => void handleSave()} isLoading={isSaving}>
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
                <Info className="w-4 h-4 text-muted-foreground shrink-0" />
                <p className="text-xs text-muted-foreground">
                  Trạng thái hiện tại: <span className="font-semibold text-foreground">{VEHICLE_STATUS_LABELS[selectedVehicle.status]}</span>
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

      {/* Deactivate Confirm Dialog (Decision D-12: No Hard Delete) */}
      <Dialog open={!!deactivateConfirm} onOpenChange={() => setDeactivateConfirm(null)}>
        <DialogContent className="max-w-sm">
          <DialogHeader>
            <DialogTitle className="flex items-center gap-2 text-amber-600">
              <PowerOff className="w-5 h-5" />
              {deactivateConfirm?.status === 'INACTIVE' ? 'Kích hoạt lại xe' : 'Ngừng hoạt động xe'}
            </DialogTitle>
          </DialogHeader>
          <div className="space-y-2 text-sm text-muted-foreground">
            <p>
              Theo quy định hệ thống (Quyết định D-12), xe không được xóa hoàn toàn để bảo toàn dữ liệu chuyến đi và lịch sử vận hành.
            </p>
            <p>
              Bạn có chắc muốn {deactivateConfirm?.status === 'INACTIVE' ? 'kích hoạt lại' : 'chuyển trạng thái xe'} <span className="font-mono font-bold text-foreground">{deactivateConfirm?.licensePlate}</span> sang <span className="font-semibold">{deactivateConfirm?.status === 'INACTIVE' ? 'SẴN SÀNG' : 'NGỪNG HOẠT ĐỘNG'}</span>?
            </p>
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={() => setDeactivateConfirm(null)}>Hủy</Button>
            <Button
              variant={deactivateConfirm?.status === 'INACTIVE' ? 'default' : 'destructive'}
              onClick={() => void handleDeactivate()}
            >
              {deactivateConfirm?.status === 'INACTIVE' ? 'Kích hoạt' : 'Xác nhận ngừng'}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
};
