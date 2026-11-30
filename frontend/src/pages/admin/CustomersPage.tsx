import React, { useState, useMemo, useEffect, useCallback } from 'react';
import {
  Users, Plus, Search, Edit2, Eye,
  Phone, Mail, Star, AlertTriangle, CheckCircle2, XCircle,
  Loader2, RefreshCw
} from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Card, CardContent } from '@/components/ui/card';
import { Input } from '@/components/ui/input';
import { StatCard } from '@/components/domain/stat-card';
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from '@/components/ui/dialog';
import { Select } from '@/components/ui/select';
import { Textarea } from '@/components/ui/textarea';
import { LOYALTY_LABELS } from '@/lib/mock-data';
import { cn } from '@/lib/utils';
import { customerService, type Customer, type LoyaltyTier } from '@/services/customers';

const LOYALTY_COLORS: Record<LoyaltyTier, string> = {
  VIP: 'bg-amber-50 dark:bg-amber-950/40 border-amber-300 dark:border-amber-700 text-amber-800 dark:text-amber-300',
  REGULAR: 'bg-blue-50 dark:bg-blue-950/40 border-blue-200 dark:border-blue-800 text-blue-700 dark:text-blue-300',
  NEW: 'bg-muted border-border text-muted-foreground',
};

type FormState = {
  fullName: string;
  phone: string;
  email: string;
  loyaltyTier: LoyaltyTier;
  notes: string;
};

const emptyForm: FormState = { fullName: '', phone: '', email: '', loyaltyTier: 'NEW', notes: '' };

export const CustomersPage: React.FC = () => {
  const [customers, setCustomers] = useState<Customer[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);

  const [search, setSearch] = useState('');
  const [tierFilter, setTierFilter] = useState<string>('ALL');
  const [dialogOpen, setDialogOpen] = useState(false);
  const [detailOpen, setDetailOpen] = useState(false);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [selectedCustomer, setSelectedCustomer] = useState<Customer | null>(null);
  const [form, setForm] = useState<FormState>(emptyForm);
  const [errors, setErrors] = useState<Partial<FormState>>({});
  const [isSaving, setIsSaving] = useState(false);
  const [alert, setAlert] = useState<{ type: 'success' | 'error'; msg: string } | null>(null);

  const loadData = useCallback(async () => {
    setIsLoading(true);
    setLoadError(null);
    try {
      const response = await customerService.getCustomers({
        search: search.trim() ? search.trim() : undefined,
      });
      setCustomers(response.items);
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : 'Không thể tải danh sách khách hàng từ máy chủ';
      setLoadError(msg);
    } finally {
      setIsLoading(false);
    }
  }, [search]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  const kpi = useMemo(() => ({
    total: customers.length,
    vip: customers.filter(c => c.loyaltyTier === 'VIP').length,
    regular: customers.filter(c => c.loyaltyTier === 'REGULAR').length,
    totalDebt: null as number | null,
  }), [customers]);

  const filtered = useMemo(() => customers.filter(c => {
    const matchTier = tierFilter === 'ALL' || c.loyaltyTier === tierFilter;
    return matchTier;
  }), [customers, tierFilter]);

  const showAlert = (type: 'success' | 'error', msg: string) => {
    setAlert({ type, msg });
    setTimeout(() => setAlert(null), 4000);
  };

  const validate = (): boolean => {
    const e: Partial<FormState> = {};
    if (!form.fullName.trim()) e.fullName = 'Bắt buộc nhập họ tên';
    if (!form.phone.trim()) e.phone = 'Bắt buộc nhập số điện thoại';
    setErrors(e);
    return Object.keys(e).length === 0;
  };

  const openAdd = () => { setEditingId(null); setForm(emptyForm); setErrors({}); setDialogOpen(true); };
  const openEdit = (c: Customer) => {
    setEditingId(c.id);
    setForm({
      fullName: c.fullName,
      phone: c.phone,
      email: c.email || '',
      loyaltyTier: c.loyaltyTier,
      notes: c.notes || '',
    });
    setErrors({});
    setDialogOpen(true);
  };

  const handleSave = async () => {
    if (!validate()) return;
    setIsSaving(true);
    try {
      if (editingId) {
        const updated = await customerService.updateCustomer(editingId, {
          fullName: form.fullName,
          phone: form.phone,
          email: form.email || undefined,
          loyaltyTier: form.loyaltyTier,
          notes: form.notes || undefined,
        });
        setCustomers(cs => cs.map(c => c.id === editingId ? updated : c));
        showAlert('success', `Đã cập nhật thông tin khách hàng ${form.fullName}`);
      } else {
        const created = await customerService.createCustomer({
          fullName: form.fullName,
          phone: form.phone,
          email: form.email || undefined,
          loyaltyTier: form.loyaltyTier,
          notes: form.notes || undefined,
        });
        setCustomers(cs => [created, ...cs]);
        showAlert('success', `Đã thêm khách hàng ${form.fullName}`);
      }
      setDialogOpen(false);
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : 'Lỗi khi lưu khách hàng';
      showAlert('error', msg);
    } finally {
      setIsSaving(false);
    }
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
            <Users className="w-5 h-5 text-primary" /> Khách hàng CRM
          </h1>
          <p className="text-xs text-muted-foreground mt-0.5">Danh sách, hồ sơ liên hệ — Kết nối API `/api/v1/customers`</p>
        </div>
        <div className="flex items-center gap-2">
          <Button variant="outline" size="sm" onClick={() => void loadData()} disabled={isLoading} className="gap-1.5 h-9 text-xs">
            <RefreshCw className={cn('w-3.5 h-3.5', isLoading && 'animate-spin')} />
            Làm mới
          </Button>
          <Button onClick={openAdd} className="gap-2 shrink-0 h-9"><Plus className="w-4 h-4" /> Thêm khách hàng</Button>
        </div>
      </div>

      {/* KPI Ribbon */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <StatCard title="Tổng khách hàng" value={kpi.total} icon={Users} variant="primary" />
        <StatCard title="Khách VIP" value={kpi.vip} icon={Star} variant="warning" />
        <StatCard title="Thân thiết" value={kpi.regular} icon={Users} variant="default" />
        <StatCard title="Công nợ" value="Chưa có API" icon={AlertTriangle} variant="default" />
      </div>

      {/* Filters */}
      <Card>
        <CardContent className="p-4">
          <div className="flex flex-col sm:flex-row gap-3">
            <div className="relative flex-1">
              <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-muted-foreground" />
              <Input placeholder="Tìm theo tên, SĐT, email..." value={search} onChange={e => setSearch(e.target.value)} className="pl-9" />
            </div>
            <Select value={tierFilter} onChange={e => setTierFilter(e.target.value)} className="sm:w-44">
              <option value="ALL">Tất cả phân loại</option>
              {Object.entries(LOYALTY_LABELS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
            </Select>
          </div>
        </CardContent>
      </Card>

      {/* Loading & Content */}
      {isLoading ? (
        <div className="flex flex-col items-center justify-center py-20 text-center space-y-3">
          <Loader2 className="w-8 h-8 animate-spin text-primary" />
          <p className="text-sm text-muted-foreground">Đang tải dữ liệu khách hàng từ máy chủ...</p>
        </div>
      ) : filtered.length === 0 ? (
        <div className="flex flex-col items-center justify-center py-16 text-center border rounded-xl bg-card">
          <Users className="w-12 h-12 text-muted-foreground/40 mb-3" />
          <p className="font-medium text-foreground">Không tìm thấy khách hàng nào</p>
          <p className="text-xs text-muted-foreground mt-1">Thay đổi bộ lọc tìm kiếm hoặc thêm khách hàng mới</p>
        </div>
      ) : (
        <Card>
          <CardContent className="p-0 overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b bg-muted/30 text-xs uppercase text-muted-foreground">
                  <th className="px-4 py-3 text-left font-medium">Khách hàng</th>
                  <th className="px-4 py-3 text-center font-medium">Phân loại</th>
                  <th className="px-4 py-3 text-center font-medium">Số đơn</th>
                  <th className="px-4 py-3 text-right font-medium">Tổng chi</th>
                  <th className="px-4 py-3 text-right font-medium">Công nợ</th>
                  <th className="px-4 py-3 text-right font-medium">Thao tác</th>
                </tr>
              </thead>
              <tbody className="divide-y">
                {filtered.map(c => (
                  <tr key={c.id} className="hover:bg-muted/30 transition-colors">
                    <td className="px-4 py-3">
                      <p className="font-semibold text-foreground">{c.fullName}</p>
                      <p className="text-xs text-muted-foreground flex items-center gap-1"><Phone className="w-3 h-3" />{c.phone}</p>
                      {c.email && <p className="text-xs text-muted-foreground flex items-center gap-1"><Mail className="w-3 h-3" />{c.email}</p>}
                    </td>
                    <td className="px-4 py-3 text-center">
                      <span className={cn('inline-flex items-center px-2 py-0.5 rounded-full text-xs font-medium border', LOYALTY_COLORS[c.loyaltyTier])}>
                        {c.loyaltyTier === 'VIP' && <Star className="w-3 h-3 mr-1" />}
                        {LOYALTY_LABELS[c.loyaltyTier]}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-center text-muted-foreground">—</td>
                    <td className="px-4 py-3 text-right text-muted-foreground">—</td>
                    <td className="px-4 py-3 text-right text-muted-foreground">—</td>
                    <td className="px-4 py-3">
                      <div className="flex items-center justify-end gap-1">
                        <Button size="sm" variant="ghost" className="h-8 w-8 p-0" title="Chi tiết" onClick={() => { setSelectedCustomer(c); setDetailOpen(true); }}><Eye className="w-3.5 h-3.5" /></Button>
                        <Button size="sm" variant="ghost" className="h-8 w-8 p-0" title="Chỉnh sửa" onClick={() => openEdit(c)}><Edit2 className="w-3.5 h-3.5" /></Button>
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
            <DialogTitle>{editingId ? 'Chỉnh sửa thông tin khách hàng' : 'Thêm khách hàng mới'}</DialogTitle>
          </DialogHeader>
          <div className="space-y-3 py-2">
            <div>
              <label className="block text-xs font-medium mb-1">Họ và tên *</label>
              <Input placeholder="VD: Nguyễn Văn A hoặc Cty Du Lịch Á Châu" value={form.fullName} onChange={e => setForm(f => ({ ...f, fullName: e.target.value }))} className={errors.fullName ? 'border-rose-500' : ''} />
              {errors.fullName && <p className="text-xs text-rose-600 mt-1">{errors.fullName}</p>}
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-xs font-medium mb-1">Số điện thoại *</label>
                <Input placeholder="0912345678" value={form.phone} onChange={e => setForm(f => ({ ...f, phone: e.target.value }))} className={errors.phone ? 'border-rose-500' : ''} />
                {errors.phone && <p className="text-xs text-rose-600 mt-1">{errors.phone}</p>}
              </div>
              <div>
                <label className="block text-xs font-medium mb-1">Hạng khách hàng</label>
                <Select value={form.loyaltyTier} onChange={e => setForm(f => ({ ...f, loyaltyTier: e.target.value as LoyaltyTier }))}>
                  {Object.entries(LOYALTY_LABELS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
                </Select>
              </div>
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Email</label>
              <Input type="email" placeholder="email@domain.com" value={form.email} onChange={e => setForm(f => ({ ...f, email: e.target.value }))} />
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Ghi chú</label>
              <Textarea rows={2} placeholder="Nhu cầu thường đặt xe, lưu ý thanh toán..." value={form.notes} onChange={e => setForm(f => ({ ...f, notes: e.target.value }))} />
            </div>
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={() => setDialogOpen(false)} disabled={isSaving}>Hủy</Button>
            <Button onClick={() => void handleSave()} isLoading={isSaving}>{editingId ? 'Lưu thay đổi' : 'Thêm khách hàng'}</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      {/* Detail Dialog */}
      <Dialog open={detailOpen} onOpenChange={setDetailOpen}>
        <DialogContent className="max-w-md">
          <DialogHeader>
            <DialogTitle>Thông tin khách hàng</DialogTitle>
          </DialogHeader>
          {selectedCustomer && (
            <div className="space-y-4">
              <div className="flex items-center gap-3">
                <div className="h-12 w-12 rounded-full bg-primary/10 flex items-center justify-center font-bold text-lg text-primary">
                  {selectedCustomer.fullName.charAt(0).toUpperCase()}
                </div>
                <div>
                  <p className="font-bold text-base text-foreground">{selectedCustomer.fullName}</p>
                  <p className="text-xs text-muted-foreground">{selectedCustomer.phone}</p>
                  {selectedCustomer.email && <p className="text-xs text-muted-foreground">{selectedCustomer.email}</p>}
                </div>
              </div>
              <div className="grid grid-cols-2 gap-2 text-sm">
                <div className="p-2.5 rounded-lg bg-muted/40">
                  <p className="text-xs text-muted-foreground">Phân loại</p>
                  <p className="font-medium text-foreground mt-0.5">{LOYALTY_LABELS[selectedCustomer.loyaltyTier]}</p>
                </div>
                <div className="p-2.5 rounded-lg bg-muted/40">
                  <p className="text-xs text-muted-foreground">Công nợ / chi tiêu</p>
                  <p className="font-medium mt-0.5 text-muted-foreground">Chưa có API</p>
                </div>
              </div>
              {selectedCustomer.notes && (
                <div className="p-3 rounded-lg bg-muted/40 text-xs">
                  <p className="font-medium text-foreground mb-1">Ghi chú</p>
                  <p className="text-muted-foreground">{selectedCustomer.notes}</p>
                </div>
              )}
            </div>
          )}
          <DialogFooter>
            <Button variant="outline" onClick={() => setDetailOpen(false)}>Đóng</Button>
            <Button onClick={() => { setDetailOpen(false); if (selectedCustomer) openEdit(selectedCustomer); }}>Chỉnh sửa</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
};
