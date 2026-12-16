import React, { useState, useEffect, useCallback } from 'react';
import {
  Users, Plus, Search, Edit2, Eye,
  Phone, Mail, RefreshCw, Link2,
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
import { Textarea } from '@/components/ui/textarea';
import { cn, formatDateTime } from '@/lib/utils';
import { ApiError, getErrorMessage } from '@/lib/api-client';
import { customerService, type Customer, type CustomerUpdateInput } from '@/services/customers';

const PAGE_SIZE = 50;

type FormState = {
  fullName: string;
  phone: string;
  email: string;
  loyaltyClass: string;
  notes: string;
  userId: string;
};

type FormErrors = Partial<Record<keyof FormState, string>>;

const emptyForm: FormState = { fullName: '', phone: '', email: '', loyaltyClass: '', notes: '', userId: '' };

const UUID_PATTERN = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
// Basic shape check only; the backend (Pydantic EmailStr) is the final judge.
const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

// Mirrors backend app/schemas/validators.py normalize_phone.
const normalizePhone = (value: string): string => value.replace(/[\s.\-()]/g, '');
const isValidPhone = (value: string): boolean => {
  const cleaned = normalizePhone(value);
  return /^0\d{9,10}$/.test(cleaned) || /^\+84\d{9,10}$/.test(cleaned);
};

const trimmedOrNull = (value: string): string | null => value.trim() || null;

const Dash: React.FC = () => <span className="text-muted-foreground" aria-label="Chưa có dữ liệu">—</span>;

export const CustomersPage: React.FC = () => {
  // The route is limited to ADMIN/STAFF; the backend allows both roles to
  // list, view, create and update customers, and enforces it server-side.
  const { toast } = useToast();

  const [customers, setCustomers] = useState<Customer[]>([]);
  const [total, setTotal] = useState(0);
  const [isLoading, setIsLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [overallTotal, setOverallTotal] = useState<number | null>(null);
  const [knownLoyalty, setKnownLoyalty] = useState<string[]>([]);

  const [search, setSearch] = useState('');
  const [debouncedSearch, setDebouncedSearch] = useState('');
  const [page, setPage] = useState(0);

  const [dialogOpen, setDialogOpen] = useState(false);
  const [editing, setEditing] = useState<Customer | null>(null);
  const [form, setForm] = useState<FormState>(emptyForm);
  const [errors, setErrors] = useState<FormErrors>({});
  const [isSaving, setIsSaving] = useState(false);

  const [detailOpen, setDetailOpen] = useState(false);
  const [detail, setDetail] = useState<Customer | null>(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [detailError, setDetailError] = useState<string | null>(null);

  useEffect(() => {
    const id = window.setTimeout(() => setDebouncedSearch(search.trim()), 300);
    return () => window.clearTimeout(id);
  }, [search]);

  useEffect(() => { setPage(0); }, [debouncedSearch]);

  const rememberLoyalty = useCallback((items: Customer[]) => {
    setKnownLoyalty(prev => {
      const next = new Set(prev);
      items.forEach(c => { if (c.loyaltyClass) next.add(c.loyaltyClass); });
      return next.size === prev.length ? prev : Array.from(next).sort();
    });
  }, []);

  const loadData = useCallback(async () => {
    setIsLoading(true);
    setLoadError(null);
    try {
      const response = await customerService.getCustomers({
        search: debouncedSearch || undefined,
        skip: page * PAGE_SIZE,
        limit: PAGE_SIZE,
      });
      setCustomers(response.items);
      setTotal(response.total);
      rememberLoyalty(response.items);
    } catch (err: unknown) {
      setLoadError(getErrorMessage(err, 'Không thể tải danh sách khách hàng từ máy chủ'));
    } finally {
      setIsLoading(false);
    }
  }, [debouncedSearch, page, rememberLoyalty]);

  // Overall count from the API, independent of search and paging.
  const loadTotal = useCallback(async () => {
    const value = await customerService.getCustomers({ limit: 1 }).then(r => r.total).catch(() => null);
    setOverallTotal(value);
  }, []);

  useEffect(() => { void loadData(); }, [loadData]);
  useEffect(() => { void loadTotal(); }, [loadTotal]);

  const refreshAll = () => {
    void loadData();
    void loadTotal();
  };

  // ---------- Create / edit ----------

  const validate = (): boolean => {
    const e: FormErrors = {};
    const fullName = form.fullName.trim();
    const phone = form.phone.trim();
    const email = form.email.trim();
    const userId = form.userId.trim();

    if (fullName.length < 2 || fullName.length > 255) e.fullName = 'Họ tên phải có từ 2 đến 255 ký tự';
    if (!phone) e.phone = 'Vui lòng nhập số điện thoại';
    else if (!isValidPhone(phone)) e.phone = 'Số điện thoại không hợp lệ (0xxxxxxxxx hoặc +84xxxxxxxxx)';
    if (email && (email.length > 255 || !EMAIL_PATTERN.test(email))) e.email = 'Email không hợp lệ';
    if (form.loyaltyClass.trim().length > 20) e.loyaltyClass = 'Phân loại tối đa 20 ký tự';
    if (userId && !UUID_PATTERN.test(userId)) e.userId = 'user_id phải là UUID của một tài khoản đã có';
    if (!userId && editing?.userId) e.userId = 'API hiện chưa hỗ trợ gỡ liên kết tài khoản';
    setErrors(e);
    return Object.keys(e).length === 0;
  };

  const openAdd = () => {
    setEditing(null);
    setForm(emptyForm);
    setErrors({});
    setDialogOpen(true);
  };

  const openEdit = (c: Customer) => {
    setEditing(c);
    setForm({
      fullName: c.fullName,
      phone: c.phone,
      email: c.email ?? '',
      loyaltyClass: c.loyaltyClass ?? '',
      notes: c.notes ?? '',
      userId: c.userId ?? '',
    });
    setErrors({});
    setDialogOpen(true);
  };

  const applyServerErrors = (err: unknown) => {
    if (!(err instanceof ApiError) || !err.isValidationError) return;
    const keys: (keyof FormState)[] = ['fullName', 'phone', 'email', 'loyaltyClass', 'notes', 'userId'];
    const next: FormErrors = {};
    keys.forEach(k => { if (err.fieldErrors[k]) next[k] = err.fieldErrors[k]; });
    if (Object.keys(next).length > 0) setErrors(next);
  };

  // Only fields that differ from the loaded record are sent (partial update).
  const buildChanges = (c: Customer): CustomerUpdateInput => {
    const changes: CustomerUpdateInput = {};
    const fullName = form.fullName.trim();
    const phone = normalizePhone(form.phone.trim());
    const email = trimmedOrNull(form.email);
    const loyalty = trimmedOrNull(form.loyaltyClass);
    const notes = trimmedOrNull(form.notes);
    const userId = form.userId.trim();
    if (fullName !== c.fullName) changes.fullName = fullName;
    if (phone !== c.phone) changes.phone = phone;
    if (email !== c.email) changes.email = email;
    if (loyalty !== c.loyaltyClass) changes.loyaltyClass = loyalty;
    if (notes !== c.notes) changes.notes = notes;
    if (userId && userId.toLowerCase() !== (c.userId ?? '').toLowerCase()) changes.userId = userId;
    return changes;
  };

  const handleSave = async () => {
    if (!validate()) return;
    setIsSaving(true);
    try {
      if (editing) {
        const changes = buildChanges(editing);
        if (Object.keys(changes).length === 0) {
          toast('info', 'Không có thay đổi nào để lưu');
          setDialogOpen(false);
          return;
        }
        const updated = await customerService.updateCustomer(editing.id, changes);
        setCustomers(cs => cs.map(c => (c.id === updated.id ? updated : c)));
        rememberLoyalty([updated]);
        toast('success', `Đã cập nhật khách hàng ${updated.fullName}`);
      } else {
        const created = await customerService.createCustomer({
          fullName: form.fullName,
          phone: normalizePhone(form.phone.trim()),
          email: form.email,
          loyaltyClass: form.loyaltyClass,
          notes: form.notes,
          userId: form.userId,
        });
        toast('success', `Đã thêm khách hàng ${created.fullName}`);
        refreshAll();
      }
      setDialogOpen(false);
    } catch (err: unknown) {
      applyServerErrors(err);
      toast('error', getErrorMessage(err, 'Lỗi khi lưu khách hàng'));
    } finally {
      setIsSaving(false);
    }
  };

  // ---------- Detail ----------

  const openDetail = async (c: Customer) => {
    setDetail(c);
    setDetailError(null);
    setDetailOpen(true);
    setDetailLoading(true);
    try {
      const fresh = await customerService.getCustomer(c.id);
      setDetail(fresh);
      setCustomers(cs => cs.map(x => (x.id === fresh.id ? fresh : x)));
    } catch (err: unknown) {
      setDetailError(getErrorMessage(err, 'Không tải được hồ sơ khách hàng mới nhất'));
    } finally {
      setDetailLoading(false);
    }
  };

  const field = (id: keyof FormState) => ({
    'aria-invalid': errors[id] ? true : undefined,
    'aria-describedby': errors[id] ? `f-customers-${id}-error` : undefined,
    className: errors[id] ? 'border-rose-500' : '',
  });
  const FieldError: React.FC<{ id: keyof FormState }> = ({ id }) =>
    errors[id] ? <p id={`f-customers-${id}-error`} className="text-xs text-rose-600 mt-1">{errors[id]}</p> : null;

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold tracking-tight flex items-center gap-2">
            <Users className="w-5 h-5 text-primary" aria-hidden="true" /> Khách hàng
          </h1>
          <p className="text-xs text-muted-foreground mt-0.5">Danh sách, hồ sơ liên hệ và ghi chú khách hàng</p>
        </div>
        <div className="flex items-center gap-2">
          <Button variant="outline" size="sm" onClick={refreshAll} disabled={isLoading} className="gap-1.5 h-9 text-xs">
            <RefreshCw className={cn('w-3.5 h-3.5', isLoading && 'animate-spin')} aria-hidden="true" />
            Làm mới
          </Button>
          <Button onClick={openAdd} className="gap-2 shrink-0 h-9"><Plus className="w-4 h-4" aria-hidden="true" /> Thêm khách hàng</Button>
        </div>
      </div>

      {/* KPI: API totals only */}
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
        <StatCard title="Tổng khách hàng" value={overallTotal === null ? '—' : `${overallTotal} khách`} icon={Users} variant="primary" />
        <StatCard
          title={debouncedSearch ? 'Khớp tìm kiếm' : 'Đang hiển thị'}
          value={loadError ? '—' : `${total} khách`}
          icon={Search}
          variant="default"
          subtitle={debouncedSearch ? `Từ khóa: “${debouncedSearch}”` : undefined}
        />
      </div>

      {/* Search */}
      <Card>
        <CardContent className="p-4">
          <div className="relative">
            <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-muted-foreground" aria-hidden="true" />
            <Input
              type="search"
              aria-label="Tìm khách hàng theo tên hoặc số điện thoại"
              placeholder="Tìm theo tên hoặc số điện thoại..."
              value={search}
              maxLength={100}
              onChange={e => setSearch(e.target.value)}
              className="pl-9"
            />
          </div>
        </CardContent>
      </Card>

      {/* Content */}
      {isLoading ? (
        <TableSkeleton columns={5} label="Đang tải dữ liệu khách hàng..." />
      ) : loadError ? (
        <ErrorState title="Không tải được danh sách khách hàng" message={loadError} onRetry={() => void loadData()} />
      ) : customers.length === 0 ? (
        <EmptyState
          icon={Users}
          title={debouncedSearch ? 'Không có khách hàng phù hợp' : 'Chưa có khách hàng nào'}
          description={debouncedSearch ? 'Thử từ khóa khác (tên hoặc số điện thoại).' : 'Thêm khách hàng đầu tiên để bắt đầu.'}
        />
      ) : (
        <Card>
          <CardContent className="p-0">
            <Table>
              <caption className="sr-only">Danh sách khách hàng, trang {page + 1}</caption>
              <TableHeader>
                <TableRow className="hover:bg-transparent">
                  <TableHead>Khách hàng</TableHead>
                  <TableHead>Phân loại</TableHead>
                  <TableHead>Tài khoản</TableHead>
                  <TableHead>Cập nhật</TableHead>
                  <TableHead className="text-right">Thao tác</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {customers.map(c => (
                  <TableRow key={c.id}>
                    <TableCell>
                      <p className="font-semibold text-foreground break-words">{c.fullName}</p>
                      <p className="text-xs text-muted-foreground flex items-center gap-1"><Phone className="w-3 h-3" aria-hidden="true" />{c.phone}</p>
                      <p className="text-xs text-muted-foreground flex items-center gap-1 break-all"><Mail className="w-3 h-3" aria-hidden="true" />{c.email ?? '—'}</p>
                    </TableCell>
                    <TableCell>
                      {c.loyaltyClass
                        ? <span className="inline-flex items-center px-2 py-0.5 rounded-full text-xs font-medium border bg-muted border-border text-foreground">{c.loyaltyClass}</span>
                        : <Dash />}
                    </TableCell>
                    <TableCell className="text-xs">
                      {c.userId
                        ? <span className="inline-flex items-center gap-1 text-foreground"><Link2 className="w-3 h-3" aria-hidden="true" />Đã liên kết</span>
                        : <span className="text-muted-foreground">Khách vãng lai</span>}
                    </TableCell>
                    <TableCell className="text-xs text-muted-foreground">{formatDateTime(c.updatedAt)}</TableCell>
                    <TableCell>
                      <div className="flex items-center justify-end gap-1">
                        <Button size="sm" variant="ghost" className="h-8 w-8 p-0" title="Chi tiết" aria-label={`Xem hồ sơ ${c.fullName}`} onClick={() => void openDetail(c)}><Eye className="w-3.5 h-3.5" aria-hidden="true" /></Button>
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

      {!loadError && (
        <Pagination page={page} pageSize={PAGE_SIZE} total={total} onPageChange={setPage} disabled={isLoading} itemLabel="khách hàng" />
      )}

      {/* Add / Edit dialog */}
      <Dialog open={dialogOpen} onOpenChange={setDialogOpen}>
        <DialogContent className="max-w-md">
          <DialogHeader>
            <DialogTitle>{editing ? 'Chỉnh sửa thông tin khách hàng' : 'Thêm khách hàng mới'}</DialogTitle>
          </DialogHeader>
          <div className="space-y-3 py-2">
            <div>
              <label htmlFor="f-customers-fullName" className="block text-xs font-medium mb-1">Họ và tên *</label>
              <Input id="f-customers-fullName" maxLength={255} value={form.fullName} onChange={e => setForm(f => ({ ...f, fullName: e.target.value }))} {...field('fullName')} />
              <FieldError id="fullName" />
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label htmlFor="f-customers-phone" className="block text-xs font-medium mb-1">Số điện thoại *</label>
                <Input id="f-customers-phone" type="tel" value={form.phone} onChange={e => setForm(f => ({ ...f, phone: e.target.value }))} {...field('phone')} />
                <FieldError id="phone" />
              </div>
              <div>
                <label htmlFor="f-customers-loyaltyClass" className="block text-xs font-medium mb-1">Phân loại</label>
                <Input id="f-customers-loyaltyClass" list="customer-loyalty-options" maxLength={20} placeholder="Không bắt buộc" value={form.loyaltyClass} onChange={e => setForm(f => ({ ...f, loyaltyClass: e.target.value }))} {...field('loyaltyClass')} />
                <FieldError id="loyaltyClass" />
              </div>
            </div>
            <div>
              <label htmlFor="f-customers-email" className="block text-xs font-medium mb-1">Email</label>
              <Input id="f-customers-email" type="email" maxLength={255} placeholder="Không bắt buộc" value={form.email} onChange={e => setForm(f => ({ ...f, email: e.target.value }))} {...field('email')} />
              <FieldError id="email" />
            </div>
            <div>
              <label htmlFor="f-customers-notes" className="block text-xs font-medium mb-1">Ghi chú</label>
              <Textarea id="f-customers-notes" rows={2} placeholder="Không bắt buộc" value={form.notes} onChange={e => setForm(f => ({ ...f, notes: e.target.value }))} {...field('notes')} />
              <FieldError id="notes" />
            </div>
            <div>
              <label htmlFor="f-customers-userId" className="block text-xs font-medium mb-1">Liên kết tài khoản (user_id)</label>
              <Input id="f-customers-userId" placeholder="Để trống nếu là khách vãng lai" value={form.userId} onChange={e => setForm(f => ({ ...f, userId: e.target.value }))} {...field('userId')} />
              <FieldError id="userId" />
            </div>
            <p className="text-xs text-muted-foreground">Phân loại khách hàng chưa có danh sách chính thức; gợi ý lấy từ dữ liệu hiện có. Xóa email, phân loại hoặc ghi chú để bỏ giá trị đó.</p>
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={() => setDialogOpen(false)} disabled={isSaving}>Hủy</Button>
            <Button onClick={() => void handleSave()} isLoading={isSaving}>{editing ? 'Lưu thay đổi' : 'Thêm khách hàng'}</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      {/* Detail dialog */}
      <Dialog open={detailOpen} onOpenChange={setDetailOpen}>
        <DialogContent className="max-w-md">
          <DialogHeader>
            <DialogTitle>Thông tin khách hàng</DialogTitle>
          </DialogHeader>
          {detail && (
            <div className="space-y-4">
              {detailLoading && <p className="text-xs text-muted-foreground" role="status">Đang tải dữ liệu mới nhất...</p>}
              {detailError && <ErrorState variant="inline" title="Không làm mới được hồ sơ" message={detailError} onRetry={() => void openDetail(detail)} />}
              <div className="flex items-center gap-3">
                <div aria-hidden="true" className="h-12 w-12 rounded-full bg-primary/10 flex items-center justify-center font-bold text-lg text-primary">
                  {detail.fullName.charAt(0).toUpperCase()}
                </div>
                <div className="min-w-0">
                  <p className="font-bold text-base text-foreground break-words">{detail.fullName}</p>
                  <p className="text-xs text-muted-foreground">{detail.phone}</p>
                </div>
              </div>
              <dl className="grid grid-cols-2 gap-2 text-sm">
                {([
                  ['Email', detail.email ?? '—'],
                  ['Phân loại', detail.loyaltyClass ?? '—'],
                  ['Tài khoản', detail.userId ?? 'Khách vãng lai'],
                  ['Tạo lúc', formatDateTime(detail.createdAt)],
                  ['Cập nhật lúc', formatDateTime(detail.updatedAt)],
                ] as const).map(([label, value]) => (
                  <div key={label} className="p-2.5 rounded-lg bg-muted/40 min-w-0">
                    <dt className="text-xs text-muted-foreground">{label}</dt>
                    <dd className="font-medium text-foreground mt-0.5 break-all">{value}</dd>
                  </div>
                ))}
              </dl>
              <div className="p-3 rounded-lg bg-muted/40 text-xs">
                <p className="font-medium text-foreground mb-1">Ghi chú</p>
                <p className="text-muted-foreground whitespace-pre-wrap">{detail.notes ?? '—'}</p>
              </div>
            </div>
          )}
          <DialogFooter>
            <Button variant="outline" onClick={() => setDetailOpen(false)}>Đóng</Button>
            <Button onClick={() => { setDetailOpen(false); if (detail) openEdit(detail); }} disabled={!detail}>Chỉnh sửa</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      <datalist id="customer-loyalty-options">
        {knownLoyalty.map(v => <option key={v} value={v} />)}
      </datalist>
    </div>
  );
};
