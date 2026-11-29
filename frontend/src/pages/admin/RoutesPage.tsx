import React, { useState, useMemo } from 'react';
import {
  Route, Plus, Search, Edit2, Trash2, CheckCircle2, XCircle,
  MapPin, Fuel, CircleDollarSign
} from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Input } from '@/components/ui/input';
import { StatCard } from '@/components/domain/stat-card';
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from '@/components/ui/dialog';
import { Select } from '@/components/ui/select';
import { mockRoutes } from '@/lib/mock-data';
import type { Route as RouteType } from '@/lib/mock-data';
import { formatVND, cn } from '@/lib/utils';

const FUEL_PRICE = 25000; // VND per liter

type FormState = {
  name: string; pickup: string; destination: string;
  distanceKm: string; estimatedHours: string; tollFee: string;
  basePrice29: string; basePrice35: string; basePrice45: string;
};

const emptyForm: FormState = {
  name: '', pickup: '', destination: '',
  distanceKm: '', estimatedHours: '', tollFee: '0',
  basePrice29: '', basePrice35: '', basePrice45: '',
};

export const RoutesPage: React.FC = () => {
  const [routes, setRoutes] = useState<RouteType[]>(mockRoutes);
  const [search, setSearch] = useState('');
  const [dialogOpen, setDialogOpen] = useState(false);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [form, setForm] = useState<FormState>(emptyForm);
  const [errors, setErrors] = useState<Partial<FormState>>({});
  const [isSaving, setIsSaving] = useState(false);
  const [alert, setAlert] = useState<{ type: 'success' | 'error'; msg: string } | null>(null);
  const [deleteConfirm, setDeleteConfirm] = useState<string | null>(null);

  // Price estimator state
  const [estRoute, setEstRoute] = useState('');
  const [estCapacity, setEstCapacity] = useState('45');

  const filtered = useMemo(() => routes.filter(r => {
    const q = search.toLowerCase();
    return !search || r.name.toLowerCase().includes(q) || r.pickup.toLowerCase().includes(q) || r.destination.toLowerCase().includes(q);
  }), [routes, search]);

  const estimatedPriceRoute = useMemo(() => {
    const r = routes.find(r => r.id === estRoute);
    if (!r) return null;
    const basePrice = estCapacity === '29' ? r.basePrice29 : estCapacity === '35' ? r.basePrice35 : r.basePrice45;
    const fuelL = r.distanceKm * 14 / 100; // avg fuel
    const fuelCost = Math.round(fuelL * FUEL_PRICE);
    return { basePrice, fuelCost, total: basePrice + r.tollFee };
  }, [routes, estRoute, estCapacity]);

  const showAlert = (type: 'success' | 'error', msg: string) => {
    setAlert({ type, msg });
    setTimeout(() => setAlert(null), 3500);
  };

  const validate = (): boolean => {
    const e: Partial<FormState> = {};
    if (!form.name.trim()) e.name = 'Bắt buộc';
    if (!form.pickup.trim()) e.pickup = 'Bắt buộc';
    if (!form.destination.trim()) e.destination = 'Bắt buộc';
    if (!form.distanceKm || isNaN(Number(form.distanceKm))) e.distanceKm = 'Không hợp lệ';
    if (!form.basePrice45 || isNaN(Number(form.basePrice45))) e.basePrice45 = 'Không hợp lệ';
    setErrors(e);
    return Object.keys(e).length === 0;
  };

  const openAdd = () => { setEditingId(null); setForm(emptyForm); setErrors({}); setDialogOpen(true); };
  const openEdit = (r: RouteType) => {
    setEditingId(r.id);
    setForm({
      name: r.name, pickup: r.pickup, destination: r.destination,
      distanceKm: String(r.distanceKm), estimatedHours: String(r.estimatedHours), tollFee: String(r.tollFee),
      basePrice29: String(r.basePrice29), basePrice35: String(r.basePrice35), basePrice45: String(r.basePrice45),
    });
    setErrors({}); setDialogOpen(true);
  };

  const handleSave = () => {
    if (!validate()) return;
    setIsSaving(true);
    setTimeout(() => {
      const data: RouteType = {
        id: editingId || `rt-${Date.now()}`,
        name: form.name, pickup: form.pickup, destination: form.destination,
        distanceKm: Number(form.distanceKm), estimatedHours: Number(form.estimatedHours),
        tollFee: Number(form.tollFee) || 0,
        basePrice29: Number(form.basePrice29) || 0,
        basePrice35: Number(form.basePrice35) || 0,
        basePrice45: Number(form.basePrice45) || 0,
        popular: editingId ? (routes.find(r => r.id === editingId)?.popular ?? false) : false,
      };
      if (editingId) {
        setRoutes(rs => rs.map(r => r.id === editingId ? data : r));
        showAlert('success', `Đã cập nhật tuyến ${data.name}`);
      } else {
        setRoutes(rs => [data, ...rs]);
        showAlert('success', `Đã thêm tuyến ${data.name}`);
      }
      setIsSaving(false); setDialogOpen(false);
    }, 800);
  };

  const handleDelete = (id: string) => {
    setRoutes(rs => rs.filter(r => r.id !== id));
    setDeleteConfirm(null);
    showAlert('success', 'Đã xóa tuyến đường');
  };

  return (
    <div className="space-y-6">
      {alert && (
        <div className={cn('flex items-center gap-2 px-4 py-3 rounded-lg border text-sm font-medium',
          alert.type === 'success'
            ? 'bg-emerald-50 dark:bg-emerald-950/40 border-emerald-200 text-emerald-800 dark:text-emerald-300'
            : 'bg-rose-50 dark:bg-rose-950/40 border-rose-200 text-rose-800 dark:text-rose-300')}>
          {alert.type === 'success' ? <CheckCircle2 className="w-4 h-4" /> : <XCircle className="w-4 h-4" />}
          {alert.msg}
        </div>
      )}

      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold tracking-tight flex items-center gap-2">
            <Route className="w-5 h-5 text-primary" /> Quản lý tuyến đường
          </h1>
          <p className="text-xs text-muted-foreground mt-0.5">Điểm đón/trả, khoảng cách và bảng giá theo loại xe</p>
        </div>
        <Button onClick={openAdd} className="gap-2 shrink-0"><Plus className="w-4 h-4" /> Thêm tuyến đường</Button>
      </div>

      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <StatCard title="Tổng tuyến đường" value={routes.length} icon={Route} variant="primary" />
        <StatCard title="Tuyến phổ biến" value={routes.filter(r => r.popular).length} icon={CheckCircle2} variant="success" />
        <StatCard title="Xa nhất" value={`${Math.max(...routes.map(r => r.distanceKm))} km`} icon={MapPin} variant="default" />
        <StatCard title="Phí TB cao tốc" value={formatVND(Math.round(routes.reduce((s, r) => s + r.tollFee, 0) / routes.length))} icon={CircleDollarSign} variant="default" />
      </div>

      {/* Price Estimator */}
      <Card className="border-primary/20">
        <CardHeader className="p-4 pb-2">
          <CardTitle className="text-sm flex items-center gap-2">
            <Fuel className="w-4 h-4 text-primary" /> Công cụ ước tính giá
          </CardTitle>
        </CardHeader>
        <CardContent className="p-4 pt-0">
          <div className="flex flex-col sm:flex-row gap-3 items-end">
            <div className="flex-1">
              <label className="block text-xs font-medium mb-1">Chọn tuyến đường</label>
              <Select value={estRoute} onChange={e => setEstRoute(e.target.value)}>
                <option value="">— Chọn tuyến —</option>
                {routes.map(r => <option key={r.id} value={r.id}>{r.name}</option>)}
              </Select>
            </div>
            <div className="sm:w-36">
              <label className="block text-xs font-medium mb-1">Loại xe</label>
              <Select value={estCapacity} onChange={e => setEstCapacity(e.target.value)}>
                <option value="29">29 chỗ</option>
                <option value="35">35 chỗ</option>
                <option value="45">45 chỗ</option>
              </Select>
            </div>
            {estimatedPriceRoute && (
              <div className="flex gap-3 text-sm">
                <div className="p-3 rounded-lg bg-primary/10 text-center">
                  <p className="text-xs text-muted-foreground">Giá cơ sở</p>
                  <p className="font-bold text-primary">{formatVND(estimatedPriceRoute.basePrice)}</p>
                </div>
                <div className="p-3 rounded-lg bg-muted/40 text-center">
                  <p className="text-xs text-muted-foreground">Phí cầu đường</p>
                  <p className="font-bold text-foreground">{formatVND(routes.find(r => r.id === estRoute)?.tollFee || 0)}</p>
                </div>
                <div className="p-3 rounded-lg bg-emerald-50 dark:bg-emerald-950/40 text-center border border-emerald-200 dark:border-emerald-800">
                  <p className="text-xs text-muted-foreground">Tổng ước tính</p>
                  <p className="font-bold text-emerald-700 dark:text-emerald-300">{formatVND(estimatedPriceRoute.total)}</p>
                </div>
              </div>
            )}
          </div>
        </CardContent>
      </Card>

      {/* Search */}
      <div className="relative">
        <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-muted-foreground" />
        <Input placeholder="Tìm theo tên tuyến, điểm đón, điểm đến..." value={search} onChange={e => setSearch(e.target.value)} className="pl-9" />
      </div>

      {/* Route Cards */}
      {filtered.length === 0 ? (
        <div className="flex flex-col items-center justify-center py-16 text-center">
          <Route className="w-12 h-12 text-muted-foreground/40 mb-3" />
          <p className="font-medium text-muted-foreground">Không tìm thấy tuyến đường nào</p>
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
          {filtered.map(r => (
            <Card key={r.id} className="hover:shadow-md transition-shadow">
              <CardContent className="p-5 space-y-3">
                <div className="flex items-start justify-between">
                  <div className="flex-1">
                    <div className="flex items-center gap-2 flex-wrap">
                      <h3 className="font-bold text-foreground text-sm">{r.name}</h3>
                      {r.popular && (
                        <span className="text-[10px] px-1.5 py-0.5 rounded-full bg-amber-100 dark:bg-amber-950/40 border border-amber-300 dark:border-amber-700 text-amber-700 dark:text-amber-300 font-semibold">
                          Phổ biến
                        </span>
                      )}
                    </div>
                    <p className="text-xs text-muted-foreground flex items-center gap-1 mt-1">
                      <MapPin className="w-3 h-3" /> {r.pickup} → {r.destination}
                    </p>
                  </div>
                </div>

                <div className="grid grid-cols-3 gap-2 text-center text-xs">
                  <div className="p-2 rounded-lg bg-muted/40">
                    <p className="text-muted-foreground">Khoảng cách</p>
                    <p className="font-bold">{r.distanceKm} km</p>
                  </div>
                  <div className="p-2 rounded-lg bg-muted/40">
                    <p className="text-muted-foreground">Thời gian</p>
                    <p className="font-bold">{r.estimatedHours}h</p>
                  </div>
                  <div className="p-2 rounded-lg bg-muted/40">
                    <p className="text-muted-foreground">Phí cầu</p>
                    <p className="font-bold">{(r.tollFee / 1000).toFixed(0)}K</p>
                  </div>
                </div>

                <div className="space-y-1 text-xs border-t pt-2">
                  <p className="text-muted-foreground font-medium">Bảng giá theo loại xe:</p>
                  {[{ label: '29 chỗ', price: r.basePrice29 }, { label: '35 chỗ', price: r.basePrice35 }, { label: '45 chỗ', price: r.basePrice45 }].map(x => (
                    <div key={x.label} className="flex items-center justify-between">
                      <span className="text-muted-foreground">{x.label}</span>
                      <span className="font-mono font-semibold text-foreground">{formatVND(x.price)}</span>
                    </div>
                  ))}
                </div>

                <div className="flex gap-2 pt-1">
                  <Button size="sm" variant="outline" className="flex-1 gap-1 h-8 text-xs" onClick={() => openEdit(r)}>
                    <Edit2 className="w-3.5 h-3.5" /> Chỉnh sửa
                  </Button>
                  <Button size="sm" variant="destructive" className="h-8 text-xs" onClick={() => setDeleteConfirm(r.id)}>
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
          <DialogHeader><DialogTitle>{editingId ? 'Chỉnh sửa tuyến đường' : 'Thêm tuyến đường mới'}</DialogTitle></DialogHeader>
          <div className="grid grid-cols-2 gap-4 py-2">
            <div className="col-span-2">
              <label className="block text-xs font-medium mb-1">Tên tuyến đường *</label>
              <Input value={form.name} onChange={e => setForm(f => ({ ...f, name: e.target.value }))} placeholder="Hà Nội → Hạ Long" className={errors.name ? 'border-rose-500' : ''} />
              {errors.name && <p className="text-xs text-rose-600 mt-1">{errors.name}</p>}
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Điểm đón *</label>
              <Input value={form.pickup} onChange={e => setForm(f => ({ ...f, pickup: e.target.value }))} placeholder="Hà Nội" className={errors.pickup ? 'border-rose-500' : ''} />
              {errors.pickup && <p className="text-xs text-rose-600 mt-1">{errors.pickup}</p>}
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Điểm đến *</label>
              <Input value={form.destination} onChange={e => setForm(f => ({ ...f, destination: e.target.value }))} placeholder="Hạ Long, Quảng Ninh" className={errors.destination ? 'border-rose-500' : ''} />
              {errors.destination && <p className="text-xs text-rose-600 mt-1">{errors.destination}</p>}
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Khoảng cách (km) *</label>
              <Input type="number" value={form.distanceKm} onChange={e => setForm(f => ({ ...f, distanceKm: e.target.value }))} placeholder="170" className={errors.distanceKm ? 'border-rose-500' : ''} />
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Thời gian (giờ)</label>
              <Input type="number" step="0.5" value={form.estimatedHours} onChange={e => setForm(f => ({ ...f, estimatedHours: e.target.value }))} placeholder="3" />
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Phí cầu đường (₫)</label>
              <Input type="number" value={form.tollFee} onChange={e => setForm(f => ({ ...f, tollFee: e.target.value }))} placeholder="200000" />
            </div>
            <div className="col-span-2 border-t pt-3">
              <p className="text-xs font-semibold text-muted-foreground mb-2">Giá cơ bản theo loại xe (₫)</p>
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Giá xe 29 chỗ</label>
              <Input type="number" value={form.basePrice29} onChange={e => setForm(f => ({ ...f, basePrice29: e.target.value }))} placeholder="6000000" />
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Giá xe 35 chỗ</label>
              <Input type="number" value={form.basePrice35} onChange={e => setForm(f => ({ ...f, basePrice35: e.target.value }))} placeholder="8000000" />
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Giá xe 45 chỗ *</label>
              <Input type="number" value={form.basePrice45} onChange={e => setForm(f => ({ ...f, basePrice45: e.target.value }))} placeholder="12000000" className={errors.basePrice45 ? 'border-rose-500' : ''} />
              {errors.basePrice45 && <p className="text-xs text-rose-600 mt-1">{errors.basePrice45}</p>}
            </div>
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={() => setDialogOpen(false)} disabled={isSaving}>Hủy</Button>
            <Button onClick={handleSave} isLoading={isSaving}>{editingId ? 'Lưu' : 'Thêm tuyến'}</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      {/* Delete Confirm */}
      <Dialog open={!!deleteConfirm} onOpenChange={() => setDeleteConfirm(null)}>
        <DialogContent className="max-w-sm">
          <DialogHeader><DialogTitle className="text-rose-600">Xóa tuyến đường?</DialogTitle></DialogHeader>
          <p className="text-sm text-muted-foreground">Tuyến đường sẽ bị xóa. Thao tác không thể hoàn tác.</p>
          <DialogFooter>
            <Button variant="outline" onClick={() => setDeleteConfirm(null)}>Hủy</Button>
            <Button variant="destructive" onClick={() => deleteConfirm && handleDelete(deleteConfirm)}>Xóa</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
};
