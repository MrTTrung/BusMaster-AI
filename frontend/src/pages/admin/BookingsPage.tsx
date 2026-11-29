import React, { useState, useMemo } from 'react';
import {
  Clock, Plus, Search, Eye, CheckCircle2, XCircle,
  ArrowRight, Phone
} from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Card, CardContent } from '@/components/ui/card';
import { Input } from '@/components/ui/input';
import { StatCard } from '@/components/domain/stat-card';
import { BookingStatusBadge } from '@/components/domain/booking-status-badge';
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from '@/components/ui/dialog';
import { Select } from '@/components/ui/select';
import { Textarea } from '@/components/ui/textarea';
import { mockBookings } from '@/lib/mock-data';
import { formatVND, formatDateTime, cn } from '@/lib/utils';
import type { Booking, BookingStatus } from '@/types';

type TabKey = 'ALL' | BookingStatus;

const TABS: { key: TabKey; label: string }[] = [
  { key: 'ALL', label: 'Tất cả' },
  { key: 'PENDING', label: 'Chờ xác nhận' },
  { key: 'QUOTED', label: 'Đã báo giá' },
  { key: 'CONFIRMED', label: 'Đã chốt' },
  { key: 'COMPLETED', label: 'Hoàn thành' },
  { key: 'CANCELLED', label: 'Đã hủy' },
];

type FormState = {
  customerName: string;
  customerPhone: string;
  customerEmail: string;
  pickupAddress: string;
  destination: string;
  departureTime: string;
  returnTime: string;
  passengerCount: string;
  requestedSeatCapacity: string;
  quotedPrice: string;
  notes: string;
};

const emptyForm: FormState = {
  customerName: '', customerPhone: '', customerEmail: '',
  pickupAddress: '', destination: '',
  departureTime: '', returnTime: '',
  passengerCount: '', requestedSeatCapacity: '45',
  quotedPrice: '', notes: '',
};

export const BookingsPage: React.FC = () => {
  const [bookings, setBookings] = useState<Booking[]>(mockBookings);
  const [activeTab, setActiveTab] = useState<TabKey>('ALL');
  const [search, setSearch] = useState('');
  const [dialogOpen, setDialogOpen] = useState(false);
  const [detailOpen, setDetailOpen] = useState(false);
  const [quoteOpen, setQuoteOpen] = useState(false);
  const [confirmOpen, setConfirmOpen] = useState(false);
  const [cancelOpen, setCancelOpen] = useState(false);
  const [selectedBooking, setSelectedBooking] = useState<Booking | null>(null);
  const [form, setForm] = useState<FormState>(emptyForm);
  const [errors, setErrors] = useState<Partial<FormState>>({});
  const [isSaving, setIsSaving] = useState(false);
  const [alert, setAlert] = useState<{ type: 'success' | 'error'; msg: string } | null>(null);
  const [quotePriceInput, setQuotePriceInput] = useState('');
  const [confirmPriceInput, setConfirmPriceInput] = useState('');
  const [cancelReason, setCancelReason] = useState('');

  const kpi = useMemo(() => ({
    total: bookings.length,
    pending: bookings.filter(b => b.status === 'PENDING').length,
    confirmed: bookings.filter(b => b.status === 'CONFIRMED' || b.status === 'ASSIGNED').length,
    completed: bookings.filter(b => b.status === 'COMPLETED').length,
  }), [bookings]);

  const filtered = useMemo(() => bookings.filter(b => {
    const q = search.toLowerCase();
    const matchSearch = !search ||
      b.customerName.toLowerCase().includes(q) ||
      b.customerPhone.includes(q) ||
      b.bookingCode.toLowerCase().includes(q);
    const matchTab = activeTab === 'ALL' || b.status === activeTab;
    return matchSearch && matchTab;
  }), [bookings, search, activeTab]);

  const tabCount = (key: TabKey) => key === 'ALL' ? bookings.length : bookings.filter(b => b.status === key).length;

  const showAlert = (type: 'success' | 'error', msg: string) => {
    setAlert({ type, msg });
    setTimeout(() => setAlert(null), 3500);
  };

  const validate = (): boolean => {
    const e: Partial<FormState> = {};
    if (!form.customerName.trim()) e.customerName = 'Bắt buộc';
    if (!form.customerPhone.trim()) e.customerPhone = 'Bắt buộc';
    if (!form.pickupAddress.trim()) e.pickupAddress = 'Bắt buộc';
    if (!form.destination.trim()) e.destination = 'Bắt buộc';
    if (!form.departureTime) e.departureTime = 'Bắt buộc';
    if (!form.passengerCount || isNaN(Number(form.passengerCount))) e.passengerCount = 'Số không hợp lệ';
    setErrors(e);
    return Object.keys(e).length === 0;
  };

  const handleCreate = () => {
    if (!validate()) return;
    setIsSaving(true);
    setTimeout(() => {
      const code = `BK-${new Date().getFullYear()}${String(new Date().getMonth() + 1).padStart(2, '0')}-${String(bookings.length + 1).padStart(2, '0')}`;
      const newB: Booking = {
        id: `bk-${Date.now()}`,
        bookingCode: code,
        customerName: form.customerName,
        customerPhone: form.customerPhone,
        customerEmail: form.customerEmail || undefined,
        pickupAddress: form.pickupAddress,
        destination: form.destination,
        departureTime: form.departureTime,
        returnTime: form.returnTime || undefined,
        passengerCount: Number(form.passengerCount),
        requestedSeatCapacity: Number(form.requestedSeatCapacity),
        quotedPrice: Number(form.quotedPrice) || 0,
        confirmedPrice: null,
        status: 'PENDING',
        notes: form.notes || undefined,
        createdAt: new Date().toISOString(),
      };
      setBookings(bs => [newB, ...bs]);
      setIsSaving(false);
      setDialogOpen(false);
      showAlert('success', `Đã tạo đơn ${code}`);
    }, 800);
  };

  const handleQuote = () => {
    if (!selectedBooking || !quotePriceInput) return;
    setIsSaving(true);
    setTimeout(() => {
      setBookings(bs => bs.map(b => b.id === selectedBooking.id
        ? { ...b, status: 'QUOTED' as BookingStatus, quotedPrice: Number(quotePriceInput) }
        : b));
      setIsSaving(false); setQuoteOpen(false);
      showAlert('success', `Đã báo giá ${formatVND(Number(quotePriceInput))} cho đơn ${selectedBooking.bookingCode}`);
    }, 600);
  };

  const handleConfirm = () => {
    if (!selectedBooking) return;
    setIsSaving(true);
    setTimeout(() => {
      setBookings(bs => bs.map(b => b.id === selectedBooking.id
        ? { ...b, status: 'CONFIRMED' as BookingStatus, confirmedPrice: Number(confirmPriceInput) || b.quotedPrice }
        : b));
      setIsSaving(false); setConfirmOpen(false);
      showAlert('success', `Đã chốt giá đơn ${selectedBooking.bookingCode}`);
    }, 600);
  };

  const handleCancel = () => {
    if (!selectedBooking) return;
    setBookings(bs => bs.map(b => b.id === selectedBooking.id
      ? { ...b, status: 'CANCELLED' as BookingStatus, notes: cancelReason || b.notes }
      : b));
    setCancelOpen(false);
    showAlert('success', `Đã hủy đơn ${selectedBooking.bookingCode}`);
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
            <Clock className="w-5 h-5 text-primary" /> Đơn đặt xe
          </h1>
          <p className="text-xs text-muted-foreground mt-0.5">Tiếp nhận, báo giá, xác nhận và theo dõi đơn</p>
        </div>
        <Button onClick={() => { setForm(emptyForm); setErrors({}); setDialogOpen(true); }} className="gap-2 shrink-0">
          <Plus className="w-4 h-4" /> Tạo đơn mới
        </Button>
      </div>

      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <StatCard title="Tổng đơn" value={kpi.total} icon={Clock} variant="default" />
        <StatCard title="Chờ xác nhận" value={kpi.pending} icon={Clock} variant="warning" />
        <StatCard title="Đã chốt" value={kpi.confirmed} icon={CheckCircle2} variant="success" />
        <StatCard title="Hoàn thành" value={kpi.completed} icon={CheckCircle2} variant="primary" />
      </div>

      {/* Tabs */}
      <div className="flex gap-1 overflow-x-auto pb-1">
        {TABS.map(t => (
          <button key={t.key} onClick={() => setActiveTab(t.key)}
            className={cn('flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium whitespace-nowrap transition-colors',
              activeTab === t.key
                ? 'bg-primary text-primary-foreground'
                : 'bg-muted text-muted-foreground hover:bg-muted/80')}>
            {t.label}
            <span className={cn('px-1.5 py-0.5 rounded-full text-[10px] font-bold',
              activeTab === t.key ? 'bg-white/20' : 'bg-background')}>
              {tabCount(t.key)}
            </span>
          </button>
        ))}
      </div>

      {/* Search */}
      <div className="relative">
        <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-muted-foreground" />
        <Input placeholder="Tìm theo tên khách, SĐT, mã đơn..." value={search} onChange={e => setSearch(e.target.value)} className="pl-9" />
      </div>

      {/* Bookings list */}
      {filtered.length === 0 ? (
        <div className="flex flex-col items-center justify-center py-16 text-center">
          <Clock className="w-12 h-12 text-muted-foreground/40 mb-3" />
          <p className="font-medium text-muted-foreground">Không có đơn nào</p>
        </div>
      ) : (
        <div className="space-y-3">
          {filtered.map(b => (
            <Card key={b.id} className="hover:shadow-md transition-shadow">
              <CardContent className="p-4">
                <div className="flex flex-col sm:flex-row sm:items-start gap-3">
                  <div className="flex-1 space-y-2">
                    <div className="flex items-center gap-2 flex-wrap">
                      <span className="font-mono text-xs font-bold text-primary">{b.bookingCode}</span>
                      <BookingStatusBadge status={b.status} />
                      <span className="text-xs text-muted-foreground">· {formatDateTime(b.createdAt)}</span>
                    </div>
                    <div className="flex flex-col sm:flex-row gap-4">
                      <div className="flex-1">
                        <p className="font-semibold text-sm">{b.customerName}</p>
                        <p className="text-xs text-muted-foreground flex items-center gap-1">
                          <Phone className="w-3 h-3" /> {b.customerPhone}
                        </p>
                      </div>
                      <div className="flex-1">
                        <p className="text-xs text-muted-foreground">Tuyến đường</p>
                        <p className="text-sm flex items-center gap-1 font-medium">
                          {b.pickupAddress.split(',')[0]} <ArrowRight className="w-3 h-3 shrink-0" /> {b.destination.split(',')[0]}
                        </p>
                      </div>
                      <div className="text-right">
                        <p className="text-xs text-muted-foreground">Khởi hành</p>
                        <p className="text-sm font-medium">{formatDateTime(b.departureTime)}</p>
                        <p className="text-xs text-muted-foreground">{b.requestedSeatCapacity} chỗ · {b.passengerCount} khách</p>
                      </div>
                    </div>
                    {b.notes && <p className="text-xs text-muted-foreground italic border-l-2 pl-2 border-muted">{b.notes}</p>}
                  </div>
                  <div className="flex flex-col items-end gap-2">
                    <div className="text-right">
                      <p className="text-xs text-muted-foreground">Báo giá</p>
                      <p className="font-mono font-bold text-sm">{b.quotedPrice ? formatVND(b.quotedPrice) : '—'}</p>
                      {b.confirmedPrice && (
                        <>
                          <p className="text-xs text-muted-foreground">Chốt giá</p>
                          <p className="font-mono font-bold text-sm text-emerald-600">{formatVND(b.confirmedPrice)}</p>
                        </>
                      )}
                    </div>
                    <div className="flex gap-1">
                      <Button size="sm" variant="ghost" className="h-7 text-xs gap-1"
                        onClick={() => { setSelectedBooking(b); setDetailOpen(true); }}>
                        <Eye className="w-3 h-3" /> Chi tiết
                      </Button>
                      {b.status === 'PENDING' && (
                        <Button size="sm" variant="outline" className="h-7 text-xs"
                          onClick={() => { setSelectedBooking(b); setQuotePriceInput(String(b.quotedPrice || '')); setQuoteOpen(true); }}>
                          Báo giá
                        </Button>
                      )}
                      {b.status === 'QUOTED' && (
                        <Button size="sm" className="h-7 text-xs"
                          onClick={() => { setSelectedBooking(b); setConfirmPriceInput(String(b.quotedPrice || '')); setConfirmOpen(true); }}>
                          Xác nhận
                        </Button>
                      )}
                      {(b.status === 'PENDING' || b.status === 'QUOTED') && (
                        <Button size="sm" variant="destructive" className="h-7 text-xs"
                          onClick={() => { setSelectedBooking(b); setCancelReason(''); setCancelOpen(true); }}>
                          Hủy
                        </Button>
                      )}
                    </div>
                  </div>
                </div>
              </CardContent>
            </Card>
          ))}
        </div>
      )}

      {/* Create Dialog */}
      <Dialog open={dialogOpen} onOpenChange={setDialogOpen}>
        <DialogContent className="max-w-xl max-h-[90vh] overflow-y-auto">
          <DialogHeader><DialogTitle>Tạo đơn đặt xe mới</DialogTitle></DialogHeader>
          <div className="grid grid-cols-2 gap-4 py-2">
            <div>
              <label className="block text-xs font-medium mb-1">Tên khách hàng *</label>
              <Input value={form.customerName} onChange={e => setForm(f => ({ ...f, customerName: e.target.value }))} placeholder="Nguyễn Văn A" className={errors.customerName ? 'border-rose-500' : ''} />
              {errors.customerName && <p className="text-xs text-rose-600 mt-1">{errors.customerName}</p>}
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Số điện thoại *</label>
              <Input value={form.customerPhone} onChange={e => setForm(f => ({ ...f, customerPhone: e.target.value }))} placeholder="0912 345 678" className={errors.customerPhone ? 'border-rose-500' : ''} />
              {errors.customerPhone && <p className="text-xs text-rose-600 mt-1">{errors.customerPhone}</p>}
            </div>
            <div className="col-span-2">
              <label className="block text-xs font-medium mb-1">Email (không bắt buộc)</label>
              <Input value={form.customerEmail} onChange={e => setForm(f => ({ ...f, customerEmail: e.target.value }))} placeholder="email@example.com" />
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Điểm đón *</label>
              <Input value={form.pickupAddress} onChange={e => setForm(f => ({ ...f, pickupAddress: e.target.value }))} placeholder="Địa chỉ điểm đón" className={errors.pickupAddress ? 'border-rose-500' : ''} />
              {errors.pickupAddress && <p className="text-xs text-rose-600 mt-1">{errors.pickupAddress}</p>}
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Điểm đến *</label>
              <Input value={form.destination} onChange={e => setForm(f => ({ ...f, destination: e.target.value }))} placeholder="Địa chỉ điểm đến" className={errors.destination ? 'border-rose-500' : ''} />
              {errors.destination && <p className="text-xs text-rose-600 mt-1">{errors.destination}</p>}
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Giờ khởi hành *</label>
              <Input type="datetime-local" value={form.departureTime} onChange={e => setForm(f => ({ ...f, departureTime: e.target.value }))} className={errors.departureTime ? 'border-rose-500' : ''} />
              {errors.departureTime && <p className="text-xs text-rose-600 mt-1">{errors.departureTime}</p>}
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Giờ về (nếu có)</label>
              <Input type="datetime-local" value={form.returnTime} onChange={e => setForm(f => ({ ...f, returnTime: e.target.value }))} />
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Số hành khách *</label>
              <Input type="number" value={form.passengerCount} onChange={e => setForm(f => ({ ...f, passengerCount: e.target.value }))} placeholder="38" className={errors.passengerCount ? 'border-rose-500' : ''} />
              {errors.passengerCount && <p className="text-xs text-rose-600 mt-1">{errors.passengerCount}</p>}
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Loại xe</label>
              <Select value={form.requestedSeatCapacity} onChange={e => setForm(f => ({ ...f, requestedSeatCapacity: e.target.value }))}>
                <option value="29">29 chỗ</option>
                <option value="35">35 chỗ</option>
                <option value="45">45 chỗ</option>
              </Select>
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Báo giá sơ bộ (₫)</label>
              <Input type="number" value={form.quotedPrice} onChange={e => setForm(f => ({ ...f, quotedPrice: e.target.value }))} placeholder="7000000" />
            </div>
            <div className="col-span-2">
              <label className="block text-xs font-medium mb-1">Ghi chú</label>
              <Textarea value={form.notes} onChange={e => setForm(f => ({ ...f, notes: e.target.value }))} placeholder="Yêu cầu đặc biệt, ghi chú..." rows={2} />
            </div>
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={() => setDialogOpen(false)} disabled={isSaving}>Hủy</Button>
            <Button onClick={handleCreate} isLoading={isSaving}>Tạo đơn</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      {/* Detail Dialog */}
      <Dialog open={detailOpen} onOpenChange={setDetailOpen}>
        <DialogContent className="max-w-md max-h-[90vh] overflow-y-auto">
          <DialogHeader><DialogTitle>Chi tiết đơn {selectedBooking?.bookingCode}</DialogTitle></DialogHeader>
          {selectedBooking && (
            <div className="space-y-3 text-sm">
              <div className="flex items-center gap-2">
                <BookingStatusBadge status={selectedBooking.status} />
                <span className="text-xs text-muted-foreground">Tạo lúc {formatDateTime(selectedBooking.createdAt)}</span>
              </div>
              <div className="grid grid-cols-2 gap-2">
                {[
                  ['Khách hàng', selectedBooking.customerName],
                  ['SĐT', selectedBooking.customerPhone],
                  ['Điểm đón', selectedBooking.pickupAddress],
                  ['Điểm đến', selectedBooking.destination],
                  ['Khởi hành', formatDateTime(selectedBooking.departureTime)],
                  ['Trả khách', selectedBooking.returnTime ? formatDateTime(selectedBooking.returnTime) : '—'],
                  ['Số khách', `${selectedBooking.passengerCount} người`],
                  ['Loại xe', `${selectedBooking.requestedSeatCapacity} chỗ`],
                  ['Báo giá', formatVND(selectedBooking.quotedPrice)],
                  ['Chốt giá', selectedBooking.confirmedPrice ? formatVND(selectedBooking.confirmedPrice) : '—'],
                ].map(([l, v]) => (
                  <div key={l} className="p-2 rounded-lg bg-muted/40">
                    <p className="text-xs text-muted-foreground">{l}</p>
                    <p className="font-medium text-foreground break-words">{v}</p>
                  </div>
                ))}
              </div>
              {selectedBooking.notes && (
                <div className="p-2 rounded-lg bg-muted/40">
                  <p className="text-xs text-muted-foreground">Ghi chú</p>
                  <p className="text-sm italic">{selectedBooking.notes}</p>
                </div>
              )}
            </div>
          )}
          <DialogFooter><Button variant="outline" onClick={() => setDetailOpen(false)}>Đóng</Button></DialogFooter>
        </DialogContent>
      </Dialog>

      {/* Quote Dialog */}
      <Dialog open={quoteOpen} onOpenChange={setQuoteOpen}>
        <DialogContent className="max-w-sm">
          <DialogHeader><DialogTitle>Báo giá cho đơn {selectedBooking?.bookingCode}</DialogTitle></DialogHeader>
          <div className="space-y-3 py-2">
            <p className="text-sm text-muted-foreground">
              Khách hàng: <strong>{selectedBooking?.customerName}</strong><br />
              Tuyến: {selectedBooking?.pickupAddress} → {selectedBooking?.destination}
            </p>
            <div>
              <label className="block text-xs font-medium mb-1">Giá báo cho khách (₫)</label>
              <Input type="number" value={quotePriceInput} onChange={e => setQuotePriceInput(e.target.value)} placeholder="7000000" />
            </div>
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={() => setQuoteOpen(false)} disabled={isSaving}>Hủy</Button>
            <Button onClick={handleQuote} isLoading={isSaving}>Gửi báo giá</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      {/* Confirm Dialog */}
      <Dialog open={confirmOpen} onOpenChange={setConfirmOpen}>
        <DialogContent className="max-w-sm">
          <DialogHeader><DialogTitle>Xác nhận giá chốt</DialogTitle></DialogHeader>
          <div className="space-y-3 py-2">
            <p className="text-sm text-muted-foreground">Báo giá trước đó: <strong>{formatVND(selectedBooking?.quotedPrice || 0)}</strong></p>
            <div>
              <label className="block text-xs font-medium mb-1">Giá chốt cuối cùng (₫)</label>
              <Input type="number" value={confirmPriceInput} onChange={e => setConfirmPriceInput(e.target.value)} />
            </div>
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={() => setConfirmOpen(false)} disabled={isSaving}>Hủy</Button>
            <Button onClick={handleConfirm} isLoading={isSaving}>Xác nhận & Chốt giá</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      {/* Cancel Dialog */}
      <Dialog open={cancelOpen} onOpenChange={setCancelOpen}>
        <DialogContent className="max-w-sm">
          <DialogHeader><DialogTitle className="text-rose-600">Hủy đơn {selectedBooking?.bookingCode}</DialogTitle></DialogHeader>
          <div className="py-2">
            <label className="block text-xs font-medium mb-1">Lý do hủy (không bắt buộc)</label>
            <Textarea value={cancelReason} onChange={e => setCancelReason(e.target.value)} placeholder="Khách hàng thay đổi kế hoạch..." rows={3} />
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={() => setCancelOpen(false)}>Không hủy</Button>
            <Button variant="destructive" onClick={handleCancel}>Xác nhận hủy đơn</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
};
