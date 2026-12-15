import React, { useState, useMemo, useEffect, useCallback } from 'react';
import {
  Users, Plus, Search, Edit2, Eye,
  Phone, Mail, Star, AlertTriangle, RefreshCw
} from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Card, CardContent } from '@/components/ui/card';
import { Input } from '@/components/ui/input';
import { Table, TableHeader, TableBody, TableRow, TableHead, TableCell } from '@/components/ui/table';
import { TableSkeleton } from '@/components/ui/skeleton';
import { EmptyState } from '@/components/ui/empty-state';
import { ErrorState } from '@/components/ui/error-state';
import { useToast } from '@/components/ui/toast';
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
  const { toast } = useToast();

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

  const showAlert = (type: 'success' | 'error', msg: string) => toast(type, msg);
  const kpiValue = (count: number) => (loadError ? '—' : count);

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
        <StatCard title="Tổng khách hàng" value={kpiValue(kpi.total)} icon={Users} variant="primary" />
        <StatCard title="Khách VIP" value={kpiValue(kpi.vip)} icon={Star} variant="warning" />
        <StatCard title="Thân thiết" value={kpiValue(kpi.regular)} icon={Users} variant="default" />
        <StatCard title="Công nợ" value="Chưa có API" icon={AlertTriangle} variant="default" />
      </div>

      {/* Filters */}
      <Card>
        <CardContent className="p-4">
          <div className="flex flex-col sm:flex-row gap-3">
            <div className="relative flex-1">
              <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-muted-foreground" />
              <Input type="search" aria-label="Tìm khách hàng theo tên, số điện thoại hoặc email" placeholder="Tìm theo tên, SĐT, email..." value={search} onChange={e => setSearch(e.target.value)} className="pl-9" />
            </div>
            <Select aria-label="Lọc theo phân loại khách hàng" value={tierFilter} onChange={e => setTierFilter(e.target.value)} className="sm:w-44">
              <option value="ALL">Tất cả phân loại</option>
              {Object.entries(LOYALTY_LABELS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
            </Select>
          </div>
        </CardContent>
      </Card>

      {/* Loading & Content */}
      {isLoading ? (
        <TableSkeleton columns={5} label="Đang tải dữ liệu khách hàng..." />
      ) : loadError ? (
        <ErrorState title="Không tải được danh sách khách hàng" message={loadError} onRetry={() => void loadData()} />
      ) : filtered.length === 0 ? (
        <EmptyState
          icon={Users}
          title="Không tìm thấy khách hàng nào"
          description="Thay đổi bộ lọc tìm kiếm hoặc thêm khách hàng mới."
        />
      ) : (
        <Card>
          <CardContent className="p-0">
            <Table>
              <caption className="sr-only">Danh sách khách hàng ({filtered.length})</caption>
              <TableHeader>
                <TableRow className="hover:bg-transparent">
                  <TableHead>Khách hàng</TableHead>
                  <TableHead className="text-center">Phân loại</TableHead>
                  <TableHead className="text-center">Số đơn</TableHead>
                  <TableHead className="text-right">Tổng chi</TableHead>
                  <TableHead className="text-right">Công nợ</TableHead>
                  <TableHead className="text-right">Thao tác</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {filtered.map(c => (
                  <TableRow key={c.id}>
                    <TableCell>
                      <p className="font-semibold text-foreground">{c.fullName}</p>
                      <p className="text-xs text-muted-foreground flex items-center gap-1"><Phone className="w-3 h-3" aria-hidden="true" />{c.phone}</p>
                      {c.email && <p className="text-xs text-muted-foreground flex items-center gap-1"><Mail className="w-3 h-3" aria-hidden="true" />{c.email}</p>}
                    </TableCell>
                    <TableCell className="text-center">
                      <span className={cn('inline-flex items-center px-2 py-0.5 rounded-full text-xs font-medium border', LOYALTY_COLORS[c.loyaltyTier])}>
                        {c.loyaltyTier === 'VIP' && <Star className="w-3 h-3 mr-1" aria-hidden="true" />}
                        {LOYALTY_LABELS[c.loyaltyTier]}
                      </span>
                    </TableCell>
                    <TableCell className="text-center text-muted-foreground"><span aria-label="Chưa có dữ liệu">—</span></TableCell>
                    <TableCell className="text-right text-muted-foreground"><span aria-label="Chưa có dữ liệu">—</span></TableCell>
                    <TableCell className="text-right text-muted-foreground"><span aria-label="Chưa có dữ liệu">—</span></TableCell>
                    <TableCell>
                      <div className="flex items-center justify-end gap-1">
                        <Button size="sm" variant="ghost" className="h-8 w-8 p-0" title="Chi tiết" aria-label={`Xem hồ sơ ${c.fullName}`} onClick={() => { setSelectedCustomer(c); setDetailOpen(true); }}><Eye className="w-3.5 h-3.5" aria-hidden="true" /></Button>
                        <Button size="sm" variant="ghost" className="h-8 w-8 p-0" title="Chỉnh sửa" aria-label={`Chỉnh sửa ${c.fullName}`} onClick={() => openEdit(c)}><Edit2 className="w-3.5 h-3.5" aria-hidden="true" /></Button>
                      </div>
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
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
              <label htmlFor="f-customers-1" className="block text-xs font-medium mb-1">Họ và tên *</label>
              <Input id="f-customers-1" placeholder="VD: Nguyễn Văn A hoặc Cty Du Lịch Á Châu" value={form.fullName} onChange={e => setForm(f => ({ ...f, fullName: e.target.value }))} className={errors.fullName ? 'border-rose-500' : ''} />
              {errors.fullName && <p className="text-xs text-rose-600 mt-1">{errors.fullName}</p>}
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label htmlFor="f-customers-2" className="block text-xs font-medium mb-1">Số điện thoại *</label>
                <Input id="f-customers-2" placeholder="0912345678" value={form.phone} onChange={e => setForm(f => ({ ...f, phone: e.target.value }))} className={errors.phone ? 'border-rose-500' : ''} />
                {errors.phone && <p className="text-xs text-rose-600 mt-1">{errors.phone}</p>}
              </div>
              <div>
                <label htmlFor="f-customers-3" className="block text-xs font-medium mb-1">Hạng khách hàng</label>
                <Select id="f-customers-3" value={form.loyaltyTier} onChange={e => setForm(f => ({ ...f, loyaltyTier: e.target.value as LoyaltyTier }))}>
                  {Object.entries(LOYALTY_LABELS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
                </Select>
              </div>
            </div>
            <div>
              <label htmlFor="f-customers-4" className="block text-xs font-medium mb-1">Email</label>
              <Input id="f-customers-4" type="email" placeholder="email@domain.com" value={form.email} onChange={e => setForm(f => ({ ...f, email: e.target.value }))} />
            </div>
            <div>
              <label htmlFor="f-customers-5" className="block text-xs font-medium mb-1">Ghi chú</label>
              <Textarea id="f-customers-5" rows={2} placeholder="Nhu cầu thường đặt xe, lưu ý thanh toán..." value={form.notes} onChange={e => setForm(f => ({ ...f, notes: e.target.value }))} />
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
