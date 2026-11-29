import React, { useState, useMemo } from 'react';
import {
  Users, Plus, Search, Edit2, Trash2, Eye, CheckCircle2, XCircle,
  Phone, Mail, Star, AlertTriangle
} from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Card, CardContent } from '@/components/ui/card';
import { Input } from '@/components/ui/input';
import { StatCard } from '@/components/domain/stat-card';
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from '@/components/ui/dialog';
import { Select } from '@/components/ui/select';
import { Textarea } from '@/components/ui/textarea';
import { mockCustomers, LOYALTY_LABELS } from '@/lib/mock-data';
import type { Customer } from '@/lib/mock-data';
import { formatVND, formatDate, cn } from '@/lib/utils';

type LoyaltyTier = 'NEW' | 'REGULAR' | 'VIP';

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
  const [customers, setCustomers] = useState<Customer[]>(mockCustomers);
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
  const [deleteConfirm, setDeleteConfirm] = useState<string | null>(null);

  const kpi = useMemo(() => ({
    total: customers.length,
    vip: customers.filter(c => c.loyaltyTier === 'VIP').length,
    regular: customers.filter(c => c.loyaltyTier === 'REGULAR').length,
    totalDebt: customers.reduce((s, c) => s + c.outstandingDebt, 0),
  }), [customers]);

  const filtered = useMemo(() => customers.filter(c => {
    const q = search.toLowerCase();
    const matchSearch = !search || c.fullName.toLowerCase().includes(q) || c.phone.includes(q) || (c.email || '').toLowerCase().includes(q);
    const matchTier = tierFilter === 'ALL' || c.loyaltyTier === tierFilter;
    return matchSearch && matchTier;
  }), [customers, search, tierFilter]);

  const showAlert = (type: 'success' | 'error', msg: string) => {
    setAlert({ type, msg });
    setTimeout(() => setAlert(null), 3500);
  };

  const validate = (): boolean => {
    const e: Partial<FormState> = {};
    if (!form.fullName.trim()) e.fullName = 'Bắt buộc';
    if (!form.phone.trim()) e.phone = 'Bắt buộc';
    setErrors(e);
    return Object.keys(e).length === 0;
  };

  const openAdd = () => { setEditingId(null); setForm(emptyForm); setErrors({}); setDialogOpen(true); };
  const openEdit = (c: Customer) => {
    setEditingId(c.id);
    setForm({ fullName: c.fullName, phone: c.phone, email: c.email || '', loyaltyTier: c.loyaltyTier, notes: c.notes || '' });
    setErrors({}); setDialogOpen(true);
  };

  const handleSave = () => {
    if (!validate()) return;
    setIsSaving(true);
    setTimeout(() => {
      if (editingId) {
        setCustomers(cs => cs.map(c => c.id === editingId
          ? { ...c, fullName: form.fullName, phone: form.phone, email: form.email || undefined, loyaltyTier: form.loyaltyTier, notes: form.notes || undefined }
          : c));
        showAlert('success', `Đã cập nhật khách hàng ${form.fullName}`);
      } else {
        const newC: Customer = {
          id: `c-${Date.now()}`, fullName: form.fullName, phone: form.phone,
          email: form.email || undefined, totalBookings: 0, totalSpend: 0,
          outstandingDebt: 0, loyaltyTier: form.loyaltyTier, lastBookingDate: '',
          notes: form.notes || undefined,
        };
        setCustomers(cs => [newC, ...cs]);
        showAlert('success', `Đã thêm khách hàng ${form.fullName}`);
      }
      setIsSaving(false); setDialogOpen(false);
    }, 800);
  };

  const handleDelete = (id: string) => {
    setCustomers(cs => cs.filter(c => c.id !== id));
    setDeleteConfirm(null);
    showAlert('success', 'Đã xóa khách hàng');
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
            <Users className="w-5 h-5 text-primary" /> Khách hàng CRM
          </h1>
          <p className="text-xs text-muted-foreground mt-0.5">Danh sách, lịch sử đặt xe và phân loại khách hàng thân thiết</p>
        </div>
        <Button onClick={openAdd} className="gap-2 shrink-0"><Plus className="w-4 h-4" /> Thêm khách hàng</Button>
      </div>

      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <StatCard title="Tổng khách hàng" value={kpi.total} icon={Users} variant="primary" />
        <StatCard title="Khách VIP" value={kpi.vip} icon={Star} variant="warning" />
        <StatCard title="Thân thiết" value={kpi.regular} icon={Users} variant="default" />
        <StatCard title="Tổng công nợ" value={formatVND(kpi.totalDebt)} icon={AlertTriangle} variant={kpi.totalDebt > 0 ? 'danger' : 'success'} />
      </div>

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

      {filtered.length === 0 ? (
        <div className="flex flex-col items-center justify-center py-16 text-center">
          <Users className="w-12 h-12 text-muted-foreground/40 mb-3" />
          <p className="font-medium text-muted-foreground">Không tìm thấy khách hàng nào</p>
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
                    <td className="px-4 py-3 text-center font-semibold">{c.totalBookings}</td>
                    <td className="px-4 py-3 text-right font-mono text-sm">{formatVND(c.totalSpend)}</td>
                    <td className="px-4 py-3 text-right">
                      <span className={cn('font-mono text-sm font-semibold', c.outstandingDebt > 0 ? 'text-rose-600' : 'text-muted-foreground')}>
                        {c.outstandingDebt > 0 ? formatVND(c.outstandingDebt) : '—'}
                      </span>
                    </td>
                    <td className="px-4 py-3">
                      <div className="flex items-center justify-end gap-1">
                        <Button size="sm" variant="ghost" className="h-7 w-7 p-0" onClick={() => { setSelectedCustomer(c); setDetailOpen(true); }}><Eye className="w-3.5 h-3.5" /></Button>
                        <Button size="sm" variant="ghost" className="h-7 w-7 p-0" onClick={() => openEdit(c)}><Edit2 className="w-3.5 h-3.5" /></Button>
                        <Button size="sm" variant="ghost" className="h-7 w-7 p-0 text-rose-500 hover:text-rose-600 hover:bg-rose-50 dark:hover:bg-rose-950/40" onClick={() => setDeleteConfirm(c.id)}><Trash2 className="w-3.5 h-3.5" /></Button>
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
          <DialogHeader><DialogTitle>{editingId ? 'Chỉnh sửa khách hàng' : 'Thêm khách hàng mới'}</DialogTitle></DialogHeader>
          <div className="grid grid-cols-2 gap-4 py-2">
            <div className="col-span-2">
              <label className="block text-xs font-medium mb-1">Họ và tên *</label>
              <Input value={form.fullName} onChange={e => setForm(f => ({ ...f, fullName: e.target.value }))} placeholder="Nguyễn Văn A" className={errors.fullName ? 'border-rose-500' : ''} />
              {errors.fullName && <p className="text-xs text-rose-600 mt-1">{errors.fullName}</p>}
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Số điện thoại *</label>
              <Input value={form.phone} onChange={e => setForm(f => ({ ...f, phone: e.target.value }))} placeholder="0912 345 678" className={errors.phone ? 'border-rose-500' : ''} />
              {errors.phone && <p className="text-xs text-rose-600 mt-1">{errors.phone}</p>}
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Phân loại</label>
              <Select value={form.loyaltyTier} onChange={e => setForm(f => ({ ...f, loyaltyTier: e.target.value as LoyaltyTier }))}>
                {Object.entries(LOYALTY_LABELS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
              </Select>
            </div>
            <div className="col-span-2">
              <label className="block text-xs font-medium mb-1">Email</label>
              <Input value={form.email} onChange={e => setForm(f => ({ ...f, email: e.target.value }))} placeholder="email@example.com" />
            </div>
            <div className="col-span-2">
              <label className="block text-xs font-medium mb-1">Ghi chú nội bộ</label>
              <Textarea value={form.notes} onChange={e => setForm(f => ({ ...f, notes: e.target.value }))} placeholder="Khách VIP, thích tài xế X..." rows={2} />
            </div>
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={() => setDialogOpen(false)} disabled={isSaving}>Hủy</Button>
            <Button onClick={handleSave} isLoading={isSaving}>{editingId ? 'Lưu' : 'Thêm'}</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      {/* Detail Dialog */}
      <Dialog open={detailOpen} onOpenChange={setDetailOpen}>
        <DialogContent className="max-w-sm">
          <DialogHeader><DialogTitle>Hồ sơ khách hàng</DialogTitle></DialogHeader>
          {selectedCustomer && (
            <div className="space-y-3 text-sm">
              <div className="flex items-center gap-3">
                <div className="h-12 w-12 rounded-full bg-primary/10 flex items-center justify-center font-bold text-primary text-lg">
                  {selectedCustomer.fullName.charAt(0)}
                </div>
                <div>
                  <p className="font-bold">{selectedCustomer.fullName}</p>
                  <span className={cn('inline-flex items-center px-2 py-0.5 rounded-full text-xs font-medium border mt-0.5', LOYALTY_COLORS[selectedCustomer.loyaltyTier])}>
                    {LOYALTY_LABELS[selectedCustomer.loyaltyTier]}
                  </span>
                </div>
              </div>
              <div className="grid grid-cols-2 gap-2">
                {[
                  ['SĐT', selectedCustomer.phone],
                  ['Email', selectedCustomer.email || '—'],
                  ['Số đơn', `${selectedCustomer.totalBookings} đơn`],
                  ['Tổng chi', formatVND(selectedCustomer.totalSpend)],
                  ['Công nợ', formatVND(selectedCustomer.outstandingDebt)],
                  ['Đặt gần nhất', selectedCustomer.lastBookingDate ? formatDate(selectedCustomer.lastBookingDate) : '—'],
                ].map(([l, v]) => (
                  <div key={l} className="p-2 rounded-lg bg-muted/40">
                    <p className="text-xs text-muted-foreground">{l}</p>
                    <p className="font-medium text-foreground">{v}</p>
                  </div>
                ))}
              </div>
              {selectedCustomer.notes && (
                <div className="p-2 rounded-lg bg-muted/40">
                  <p className="text-xs text-muted-foreground">Ghi chú</p>
                  <p className="italic text-sm">{selectedCustomer.notes}</p>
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

      {/* Delete Confirm */}
      <Dialog open={!!deleteConfirm} onOpenChange={() => setDeleteConfirm(null)}>
        <DialogContent className="max-w-sm">
          <DialogHeader><DialogTitle className="text-rose-600">Xóa khách hàng?</DialogTitle></DialogHeader>
          <p className="text-sm text-muted-foreground">Dữ liệu khách hàng và lịch sử đặt xe sẽ bị xóa.</p>
          <DialogFooter>
            <Button variant="outline" onClick={() => setDeleteConfirm(null)}>Hủy</Button>
            <Button variant="destructive" onClick={() => deleteConfirm && handleDelete(deleteConfirm)}>Xóa</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
};
