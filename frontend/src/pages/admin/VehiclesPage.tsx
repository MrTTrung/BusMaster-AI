import React, { useState, useMemo, useEffect, useCallback } from 'react';
import {
  Bus, Plus, Search, Edit2, Eye, AlertTriangle,
  CheckCircle2, Wrench, XCircle, Info, PowerOff, RefreshCw
} from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { CardGridSkeleton } from '@/components/ui/skeleton';
import { EmptyState } from '@/components/ui/empty-state';
import { ErrorState } from '@/components/ui/error-state';
import { Pagination } from '@/components/ui/pagination';
import { useToast } from '@/components/ui/toast';
import { VehicleStatusBadge } from '@/components/domain/vehicle-status-badge';
import { KpiStrip } from '@/components/domain/kpi-strip';
import { PageHeader } from '@/components/layout/PageHeader';
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table';
import { SimpleTooltip } from '@/components/ui/tooltip';
import { useVehiclesChanged } from '@/lib/queries';
import { useMediaQuery } from '@/lib/use-media-query';
import {
  Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter
} from '@/components/ui/dialog';
import { Select } from '@/components/ui/select';
import { VEHICLE_STATUS_LABELS } from '@/lib/status-labels';
import { formatDate, isExpiringSoon, isExpired, cn } from '@/lib/utils';
import type { Vehicle, VehicleStatus } from '@/types';
import { vehicleService } from '@/services/vehicles';

const PAGE_SIZE = 50;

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
  fuelConsumption: '',
  registrationExpiry: '',
  insuranceExpiry: '',
  currentOdometer: '',
  status: 'AVAILABLE',
};

export const VehiclesPage: React.FC = () => {
  const vehiclesChanged = useVehiclesChanged();
  const [vehicles, setVehicles] = useState<Vehicle[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);

  const [search, setSearch] = useState('');
  const [debouncedSearch, setDebouncedSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState<string>('ALL');
  const [page, setPage] = useState(0);
  const [total, setTotal] = useState(0);
  const [kpi, setKpi] = useState<Record<'total' | 'available' | 'inTrip' | 'maintenance', number | null>>({
    total: null, available: null, inTrip: null, maintenance: null,
  });
  const [capacityFilter, setCapacityFilter] = useState<string>('ALL');
  const [dialogOpen, setDialogOpen] = useState(false);
  const [detailOpen, setDetailOpen] = useState(false);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [selectedVehicle, setSelectedVehicle] = useState<Vehicle | null>(null);
  const [form, setForm] = useState<FormState>(emptyForm);
  const [errors, setErrors] = useState<Partial<FormState>>({});
  const [isSaving, setIsSaving] = useState(false);
  const { toast } = useToast();
  const [deactivateConfirm, setDeactivateConfirm] = useState<Vehicle | null>(null);
  // A table scans better on wide screens; cards below 1440px (the action column needs the room).
  const isWide = useMediaQuery('(min-width: 1440px)');

  // Wait for the user to stop typing before asking the API.
  useEffect(() => {
    const id = window.setTimeout(() => setDebouncedSearch(search.trim()), 300);
    return () => window.clearTimeout(id);
  }, [search]);

  // A new filter always starts from the first page.
  useEffect(() => { setPage(0); }, [debouncedSearch, statusFilter]);

  const loadData = useCallback(async () => {
    setIsLoading(true);
    setLoadError(null);
    try {
      const response = await vehicleService.getVehicles({
        status: statusFilter !== 'ALL' ? statusFilter : undefined,
        search: debouncedSearch || undefined,
        skip: page * PAGE_SIZE,
        limit: PAGE_SIZE,
      });
      setVehicles(response.items);
      setTotal(response.total);
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : 'Không thể tải danh sách xe từ máy chủ';
      setLoadError(msg);
    } finally {
      setIsLoading(false);
    }
  }, [debouncedSearch, statusFilter, page]);

  // KPI cards use the API totals for the whole fleet, independent of filters
  // and of the current page. A failed count shows "—", never a guess.
  const loadKpi = useCallback(async () => {
    const totalOf = (status?: VehicleStatus) =>
      vehicleService.getVehicles({ status, limit: 1 }).then((r) => r.total).catch(() => null);
    const [all, available, inTrip, maintenance] = await Promise.all([
      totalOf(), totalOf('AVAILABLE'), totalOf('IN_TRIP'), totalOf('MAINTENANCE'),
    ]);
    setKpi({ total: all, available, inTrip, maintenance });
  }, []);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  useEffect(() => {
    void loadKpi();
  }, [loadKpi]);

  const refreshAll = () => {
    void loadData();
    void loadKpi();
  };

  // Seat-capacity filter: the API has no seat filter, so it narrows the current page only.
  const filtered = useMemo(() => {
    return vehicles.filter(v => {
      const matchCap = capacityFilter === 'ALL' || String(v.seatCapacity) === capacityFilter;
      return matchCap;
    });
  }, [vehicles, capacityFilter]);

  const showAlert = (type: 'success' | 'error', msg: string) => toast(type, msg);
  const numberOrDash = (value: number | null, unit: string) =>
    value === null ? '—' : `${value.toLocaleString('vi-VN')}${unit}`;
  const optionalNumber = (value: string) => (value.trim() ? Number(value) : null);

  const validate = (): boolean => {
    const e: Partial<FormState> = {};
    // Same rules as the backend (schemas/vehicle.py): plate, type and seats are
    // required; every other field is optional but must be valid when given.
    if (form.licensePlate.trim().length < 3) e.licensePlate = 'Biển số tối thiểu 3 ký tự';
    if (form.vehicleType.trim().length < 2) e.vehicleType = 'Loại xe tối thiểu 2 ký tự';
    const seats = Number(form.seatCapacity);
    if (!form.seatCapacity || !Number.isInteger(seats) || seats <= 0) e.seatCapacity = 'Số chỗ phải là số nguyên lớn hơn 0';
    if (form.manufactureYear.trim()) {
      const year = Number(form.manufactureYear);
      if (!Number.isInteger(year) || year < 1900 || year > 2100) e.manufactureYear = 'Năm sản xuất từ 1900 đến 2100';
    }
    if (form.fuelConsumption.trim() && !(Number(form.fuelConsumption) >= 0)) e.fuelConsumption = 'Không được âm';
    if (form.currentOdometer.trim() && !(Number(form.currentOdometer) >= 0)) e.currentOdometer = 'Không được âm';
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
      brand: v.brand ?? '',
      manufactureYear: v.manufactureYear === null ? '' : String(v.manufactureYear),
      fuelConsumption: v.fuelConsumption === null ? '' : String(v.fuelConsumption),
      registrationExpiry: v.registrationExpiry ?? '',
      insuranceExpiry: v.insuranceExpiry ?? '',
      currentOdometer: v.currentOdometer === null ? '' : String(v.currentOdometer),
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
          manufactureYear: optionalNumber(form.manufactureYear),
          fuelConsumption: optionalNumber(form.fuelConsumption),
          status: form.status,
          registrationExpiry: form.registrationExpiry || null,
          insuranceExpiry: form.insuranceExpiry || null,
          currentOdometer: optionalNumber(form.currentOdometer),
        });
        setVehicles(vs => vs.map(v => v.id === editingId ? updated : v));
        showAlert('success', `Đã cập nhật xe ${updated.licensePlate}`);
      } else {
        const created = await vehicleService.createVehicle({
          licensePlate: form.licensePlate,
          vehicleType: form.vehicleType.trim(),
          seatCapacity: Number(form.seatCapacity),
          brand: form.brand,
          manufactureYear: optionalNumber(form.manufactureYear),
          fuelConsumption: optionalNumber(form.fuelConsumption),
          status: form.status,
          registrationExpiry: form.registrationExpiry || null,
          insuranceExpiry: form.insuranceExpiry || null,
          currentOdometer: optionalNumber(form.currentOdometer),
        });
        setVehicles(vs => [created, ...vs]);
        setTotal(t => t + 1);
        showAlert('success', `Đã thêm xe mới: ${created.licensePlate}`);
      }
      setDialogOpen(false);
      void loadKpi();
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : 'Lỗi khi lưu thông tin xe';
      showAlert('error', msg);
    } finally {
      vehiclesChanged();
      setIsSaving(false);
    }
  };

  const handleStatusChange = async (id: string, status: VehicleStatus) => {
    try {
      const updated = await vehicleService.updateVehicleStatus(id, status);
      setVehicles(vs => vs.map(v => v.id === id ? updated : v));
      void loadKpi();
      showAlert('success', `Đã cập nhật trạng thái: ${VEHICLE_STATUS_LABELS[status] || status}`);
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : 'Không thể cập nhật trạng thái';
      showAlert('error', msg);
    } finally {
      vehiclesChanged();
    }
  };

  const handleDeactivate = async () => {
    if (!deactivateConfirm) return;
    try {
      const targetStatus: VehicleStatus = deactivateConfirm.status === 'INACTIVE' ? 'AVAILABLE' : 'INACTIVE';
      const updated = await vehicleService.updateVehicleStatus(deactivateConfirm.id, targetStatus);
      setVehicles(vs => vs.map(v => v.id === deactivateConfirm.id ? updated : v));
      setDeactivateConfirm(null);
      void loadKpi();
      showAlert(
        'success',
        targetStatus === 'INACTIVE'
          ? `Đã ngừng hoạt động xe ${updated.licensePlate} (Theo D-12)`
          : `Đã kích hoạt lại xe ${updated.licensePlate}`
      );
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : 'Không thể thay đổi trạng thái xe';
      showAlert('error', msg);
    } finally {
      vehiclesChanged();
    }
  };

  const expiryClass = (date: string | null) => {
    if (!date) return 'text-muted-foreground';
    if (isExpired(date)) return 'text-rose-600 font-semibold';
    if (isExpiringSoon(date, 60)) return 'text-amber-700 dark:text-amber-400 font-semibold';
    return 'text-muted-foreground';
  };

  const expiryIcon = (date: string | null) => {
    if (!date) return null;
    if (isExpired(date)) return <XCircle aria-hidden="true" className="w-3 h-3 text-rose-600 inline mr-1" />;
    if (isExpiringSoon(date, 60)) return <AlertTriangle aria-hidden="true" className="w-3 h-3 text-amber-600 inline mr-1" />;
    return <CheckCircle2 aria-hidden="true" className="w-3 h-3 text-emerald-600 inline mr-1" />;
  };

  const rowActions = (v: Vehicle, compact = false) => (
    <div className={cn('flex items-center gap-1.5', compact ? 'justify-end' : 'w-full')}>
      <Button size="sm" variant="outline" className={cn('h-8 gap-1 whitespace-nowrap text-xs', !compact && 'flex-1')}
        aria-label={`Xem chi tiết xe ${v.licensePlate}`}
        onClick={() => { setSelectedVehicle(v); setDetailOpen(true); }}>
        <Eye className="h-3.5 w-3.5" aria-hidden="true" /> {compact ? <span className="sr-only 2xl:not-sr-only">Chi tiết</span> : 'Chi tiết'}
      </Button>
      <Button size="sm" variant="outline" className="h-8 gap-1 text-xs" aria-label={`Sửa xe ${v.licensePlate}`} onClick={() => openEdit(v)}>
        <Edit2 className="h-3.5 w-3.5" aria-hidden="true" /> {compact ? null : 'Sửa'}
      </Button>
      <SimpleTooltip label={v.status === 'INACTIVE' ? 'Kích hoạt lại' : 'Ngừng hoạt động'}>
        <Button
          size="sm"
          variant="outline"
          className={cn('h-8 w-8 p-0', v.status !== 'INACTIVE' && 'text-rose-700 hover:bg-rose-50 hover:text-rose-800 dark:text-rose-300')}
          aria-label={`${v.status === 'INACTIVE' ? 'Kích hoạt lại' : 'Ngừng hoạt động'} xe ${v.licensePlate}`}
          onClick={() => setDeactivateConfirm(v)}
        >
          <PowerOff className="h-3.5 w-3.5" aria-hidden="true" />
        </Button>
      </SimpleTooltip>
    </div>
  );

  const statusSwitch = (v: Vehicle) => (
    <Select
      aria-label={`Đổi trạng thái xe ${v.licensePlate}`}
      value=""
      onChange={(e) => { if (e.target.value) void handleStatusChange(v.id, e.target.value as VehicleStatus); }}
      className="h-8 w-auto min-w-[9rem] text-xs"
    >
      <option value="">Đổi trạng thái…</option>
      {(['AVAILABLE', 'MAINTENANCE', 'INACTIVE'] as VehicleStatus[]).filter((s) => s !== v.status).map((s) => (
        <option key={s} value={s}>{VEHICLE_STATUS_LABELS[s]}</option>
      ))}
    </Select>
  );

  const expiryCell = (date: string | null) => (
    <span className={cn('inline-flex items-center whitespace-nowrap', expiryClass(date))}>
      {expiryIcon(date)}{formatDate(date)}
    </span>
  );

  return (
    <div className="space-y-6">
      <PageHeader
        title="Quản lý đội xe"
        breadcrumb={[{ label: 'Tài nguyên' }]}
        description="Danh sách xe, thông số, hạn giấy tờ và trạng thái vận hành."
        actions={
          <>
            <Button variant="outline" size="sm" onClick={refreshAll} disabled={isLoading}>
              <RefreshCw className={cn('mr-1.5 h-4 w-4', isLoading && 'animate-spin')} aria-hidden="true" /> Làm mới
            </Button>
            <Button size="sm" onClick={openAdd}>
              <Plus className="mr-1.5 h-4 w-4" aria-hidden="true" /> Thêm xe mới
            </Button>
          </>
        }
      />

      <KpiStrip
        label="Tổng quan đội xe"
        items={[
          { label: 'Tổng số xe', value: kpi.total, icon: Bus },
          { label: 'Sẵn sàng', value: kpi.available, icon: CheckCircle2, tone: 'success' },
          { label: 'Đang chạy', value: kpi.inTrip, icon: Bus },
          { label: 'Bảo dưỡng', value: kpi.maintenance, icon: Wrench, tone: kpi.maintenance ? 'warning' : 'default' },
        ]}
      />

      <section aria-label="Danh sách xe" className="rounded-xl border bg-card shadow-xs">
        <div className="flex flex-col gap-3 border-b p-4 sm:flex-row">
          <div className="relative flex-1">
            <Search className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" aria-hidden="true" />
            <Input
              type="search"
              aria-label="Tìm xe theo biển số hoặc hãng xe"
              placeholder="Tìm biển số, hãng xe..."
              value={search}
              onChange={e => setSearch(e.target.value)}
              className="pl-9"
            />
          </div>
          <Select aria-label="Lọc theo trạng thái xe" value={statusFilter} onChange={e => setStatusFilter(e.target.value)} className="sm:w-48">
            <option value="ALL">Tất cả trạng thái</option>
            {Object.entries(VEHICLE_STATUS_LABELS).map(([k, v]) => (
              <option key={k} value={k}>{v}</option>
            ))}
          </Select>
          <Select aria-label="Lọc theo số chỗ trên trang hiện tại" title="Lọc trên trang đang xem" value={capacityFilter} onChange={e => setCapacityFilter(e.target.value)} className="sm:w-36">
            <option value="ALL">Mọi số chỗ</option>
            <option value="29">29 chỗ</option>
            <option value="35">35 chỗ</option>
            <option value="45">45 chỗ</option>
          </Select>
        </div>

        {isLoading ? (
          <div className="p-4"><CardGridSkeleton label="Đang tải danh sách đội xe..." /></div>
        ) : loadError ? (
          <div className="p-4"><ErrorState title="Không tải được danh sách đội xe" message={loadError} onRetry={() => void loadData()} /></div>
        ) : filtered.length === 0 ? (
          <EmptyState icon={Bus} title="Không tìm thấy xe nào" description="Thay đổi bộ lọc tìm kiếm hoặc thêm xe mới." />
        ) : isWide ? (
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Biển số</TableHead>
                <TableHead>Loại xe</TableHead>
                <TableHead className="whitespace-nowrap text-right">Số chỗ</TableHead>
                <TableHead>Trạng thái</TableHead>
                <TableHead>Đăng kiểm</TableHead>
                <TableHead>Bảo hiểm</TableHead>
                <TableHead className="whitespace-nowrap text-right">Số km</TableHead>
                <TableHead><span className="sr-only">Đổi trạng thái</span></TableHead>
                <TableHead className="text-right"><span className="sr-only">Thao tác</span></TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {filtered.map((v) => (
                <TableRow key={v.id}>
                  <TableCell className="whitespace-nowrap font-mono font-semibold tracking-wide">{v.licensePlate}</TableCell>
                  <TableCell>
                    <p className="text-sm">{v.vehicleType}</p>
                    <p className="text-xs text-muted-foreground">{[v.brand, v.manufactureYear].filter((x) => x !== null && x !== '').join(' · ') || '—'}</p>
                  </TableCell>
                  <TableCell className="text-right font-tabular">{v.seatCapacity}</TableCell>
                  <TableCell className="whitespace-nowrap"><VehicleStatusBadge status={v.status} /></TableCell>
                  <TableCell className="text-xs">{expiryCell(v.registrationExpiry)}</TableCell>
                  <TableCell className="text-xs">{expiryCell(v.insuranceExpiry)}</TableCell>
                  <TableCell className="text-right font-tabular text-xs">{numberOrDash(v.currentOdometer, '')}</TableCell>
                  <TableCell>{statusSwitch(v)}</TableCell>
                  <TableCell>{rowActions(v, true)}</TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        ) : (
          <ul className="grid gap-3 p-4 md:grid-cols-2 xl:grid-cols-3">
            {filtered.map((v) => (
              <li key={v.id} className="space-y-3 rounded-lg border p-4">
                <div className="flex items-start justify-between gap-2">
                  <div className="min-w-0">
                    <p className="font-mono text-base font-semibold tracking-wide text-foreground">{v.licensePlate}</p>
                    <p className="text-xs text-muted-foreground">
                      {[v.vehicleType, v.brand, v.manufactureYear].filter((x) => x !== null && x !== '').join(' · ')}
                    </p>
                  </div>
                  <VehicleStatusBadge status={v.status} />
                </div>
                <dl className="grid grid-cols-3 gap-2 text-center">
                  <div className="rounded-md bg-muted/50 p-2"><dt className="text-[11px] text-muted-foreground">Chỗ ngồi</dt><dd className="font-semibold">{v.seatCapacity}</dd></div>
                  <div className="rounded-md bg-muted/50 p-2"><dt className="text-[11px] text-muted-foreground">Nhiên liệu</dt><dd className="font-semibold">{numberOrDash(v.fuelConsumption, 'L')}</dd></div>
                  <div className="rounded-md bg-muted/50 p-2"><dt className="text-[11px] text-muted-foreground">Số km</dt><dd className="font-tabular text-xs font-semibold leading-6">{numberOrDash(v.currentOdometer, '')}</dd></div>
                </dl>
                <dl className="space-y-1 text-xs">
                  <div className="flex items-center justify-between"><dt className="text-muted-foreground">Đăng kiểm</dt><dd>{expiryCell(v.registrationExpiry)}</dd></div>
                  <div className="flex items-center justify-between"><dt className="text-muted-foreground">Bảo hiểm</dt><dd>{expiryCell(v.insuranceExpiry)}</dd></div>
                </dl>
                <div className="flex items-center justify-between gap-2 border-t pt-3">
                  <span className="text-xs text-muted-foreground">Trạng thái</span>
                  {statusSwitch(v)}
                </div>
                {rowActions(v)}
              </li>
            ))}
          </ul>
        )}

        {!loadError && (
          <div className="border-t px-4 py-3">
            <Pagination page={page} pageSize={PAGE_SIZE} total={total} onPageChange={setPage} disabled={isLoading} itemLabel="xe" />
          </div>
        )}
      </section>

      {/* Add/Edit Dialog */}
      <Dialog open={dialogOpen} onOpenChange={setDialogOpen}>
        <DialogContent className="max-w-lg max-h-[90vh] overflow-y-auto">
          <DialogHeader>
            <DialogTitle>{editingId ? 'Chỉnh sửa thông tin xe' : 'Thêm xe mới'}</DialogTitle>
          </DialogHeader>
          <div className="grid grid-cols-2 gap-4 py-2">
            <div className="col-span-2">
              <label htmlFor="f-vehicles-1" className="block text-xs font-medium mb-1">Biển số xe *</label>
              <Input id="f-vehicles-1"
                placeholder="VD: 29B-123.45"
                value={form.licensePlate}
                onChange={e => setForm(f => ({ ...f, licensePlate: e.target.value }))}
                className={errors.licensePlate ? 'border-rose-500' : ''}
              />
              {errors.licensePlate && <p className="text-xs text-rose-600 mt-1">{errors.licensePlate}</p>}
            </div>
            <div>
              <label htmlFor="f-vehicles-2" className="block text-xs font-medium mb-1">Hãng xe</label>
              <Input id="f-vehicles-2"
                placeholder="VD: Hyundai Universe"
                value={form.brand}
                onChange={e => setForm(f => ({ ...f, brand: e.target.value }))}
                className={errors.brand ? 'border-rose-500' : ''}
              />
              {errors.brand && <p className="text-xs text-rose-600 mt-1">{errors.brand}</p>}
            </div>
            <div>
              <label htmlFor="f-vehicles-3" className="block text-xs font-medium mb-1">Loại xe *</label>
              <Input id="f-vehicles-3"
                placeholder="VD: Xe khách"
                value={form.vehicleType}
                onChange={e => setForm(f => ({ ...f, vehicleType: e.target.value }))}
                className={errors.vehicleType ? 'border-rose-500' : ''}
              />
              {errors.vehicleType && <p className="text-xs text-rose-600 mt-1">{errors.vehicleType}</p>}
            </div>
            <div>
              <label htmlFor="f-vehicles-4" className="block text-xs font-medium mb-1">Số chỗ ngồi *</label>
              <Select id="f-vehicles-4" value={form.seatCapacity} onChange={e => setForm(f => ({ ...f, seatCapacity: e.target.value }))}>
                {!['29', '35', '45'].includes(form.seatCapacity) && form.seatCapacity && (
                  <option value={form.seatCapacity}>{form.seatCapacity} chỗ (hiện tại)</option>
                )}
                <option value="29">29 chỗ</option>
                <option value="35">35 chỗ</option>
                <option value="45">45 chỗ</option>
              </Select>
            </div>
            <div>
              <label htmlFor="f-vehicles-5" className="block text-xs font-medium mb-1">Năm sản xuất</label>
              <Input id="f-vehicles-5"
                type="number" placeholder="2022"
                value={form.manufactureYear}
                onChange={e => setForm(f => ({ ...f, manufactureYear: e.target.value }))}
                className={errors.manufactureYear ? 'border-rose-500' : ''}
              />
              {errors.manufactureYear && <p className="text-xs text-rose-600 mt-1">{errors.manufactureYear}</p>}
            </div>
            <div>
              <label htmlFor="f-vehicles-6" className="block text-xs font-medium mb-1">Tiêu hao nhiên liệu (L/100km)</label>
              <Input id="f-vehicles-6"
                type="number" step="0.1" min={0} placeholder="Chưa có"
                value={form.fuelConsumption}
                onChange={e => setForm(f => ({ ...f, fuelConsumption: e.target.value }))}
                className={errors.fuelConsumption ? 'border-rose-500' : ''}
              />
              {errors.fuelConsumption && <p className="text-xs text-rose-600 mt-1">{errors.fuelConsumption}</p>}
            </div>
            <div>
              <label htmlFor="f-vehicles-7" className="block text-xs font-medium mb-1">Số km hiện tại</label>
              <Input id="f-vehicles-7"
                type="number" min={0} placeholder="Chưa có"
                value={form.currentOdometer}
                onChange={e => setForm(f => ({ ...f, currentOdometer: e.target.value }))}
                className={errors.currentOdometer ? 'border-rose-500' : ''}
              />
              {errors.currentOdometer && <p className="text-xs text-rose-600 mt-1">{errors.currentOdometer}</p>}
            </div>
            <div>
              <label htmlFor="f-vehicles-8" className="block text-xs font-medium mb-1">{editingId ? 'Trạng thái' : 'Trạng thái ban đầu'}</label>
              <Select id="f-vehicles-8" value={form.status} onChange={e => setForm(f => ({ ...f, status: e.target.value as VehicleStatus }))}>
                {Object.entries(VEHICLE_STATUS_LABELS).map(([k, v]) => (
                  <option key={k} value={k}>{v}</option>
                ))}
              </Select>
            </div>
            <div>
              <label htmlFor="f-vehicles-9" className="block text-xs font-medium mb-1">Hạn đăng kiểm</label>
              <Input id="f-vehicles-9"
                type="date"
                value={form.registrationExpiry}
                onChange={e => setForm(f => ({ ...f, registrationExpiry: e.target.value }))}
                className={errors.registrationExpiry ? 'border-rose-500' : ''}
              />
              {errors.registrationExpiry && <p className="text-xs text-rose-600 mt-1">{errors.registrationExpiry}</p>}
            </div>
            <div>
              <label htmlFor="f-vehicles-10" className="block text-xs font-medium mb-1">Hạn bảo hiểm</label>
              <Input id="f-vehicles-10"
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
                  ['Hãng xe', selectedVehicle.brand ?? '—'],
                  ['Loại xe', selectedVehicle.vehicleType],
                  ['Số chỗ', `${selectedVehicle.seatCapacity} chỗ`],
                  ['Năm SX', selectedVehicle.manufactureYear === null ? '—' : String(selectedVehicle.manufactureYear)],
                  ['Tiêu hao', numberOrDash(selectedVehicle.fuelConsumption, ' L/100km')],
                  ['Odometer', numberOrDash(selectedVehicle.currentOdometer, ' km')],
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
            <DialogTitle className="flex items-center gap-2 text-amber-700 dark:text-amber-400">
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
