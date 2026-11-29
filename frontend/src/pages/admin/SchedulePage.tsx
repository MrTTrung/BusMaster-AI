import React, { useState, useMemo } from 'react';
import {
  CalendarDays, AlertTriangle, CheckCircle2, XCircle, Plus
} from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Card, CardContent } from '@/components/ui/card';
import { BookingStatusBadge } from '@/components/domain/booking-status-badge';
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from '@/components/ui/dialog';
import { Select } from '@/components/ui/select';
import { mockSchedule, mockVehicles, mockDrivers, mockBookings } from '@/lib/mock-data';
import type { ScheduleItem } from '@/lib/mock-data';
import { formatVND, formatDateTime, cn } from '@/lib/utils';

function hasTimeConflict(
  newStart: string, newEnd: string,
  existingItems: ScheduleItem[], vehicleId: string, excludeId?: string
): boolean {
  const BUFFER = 60 * 60 * 1000;
  const ns = new Date(newStart).getTime() - BUFFER;
  const ne = new Date(newEnd).getTime() + BUFFER;
  return existingItems
    .filter(item => item.vehicleId === vehicleId && item.id !== excludeId)
    .some(item => {
      const is = new Date(item.start).getTime();
      const ie = new Date(item.end).getTime();
      return ns < ie && ne > is;
    });
}

export const SchedulePage: React.FC = () => {
  const [schedule, setSchedule] = useState<ScheduleItem[]>(mockSchedule);
  const [vehicleFilter, setVehicleFilter] = useState('ALL');
  const [driverFilter, setDriverFilter] = useState('ALL');
  const [assignOpen, setAssignOpen] = useState(false);
  const [isSaving, setIsSaving] = useState(false);
  const [alert, setAlert] = useState<{ type: 'success' | 'error'; msg: string } | null>(null);

  // Assign form
  const [assignBookingId, setAssignBookingId] = useState('');
  const [assignVehicleId, setAssignVehicleId] = useState('');
  const [assignDriverId, setAssignDriverId] = useState('');
  const [conflictWarning, setConflictWarning] = useState('');

  const showAlert = (type: 'success' | 'error', msg: string) => {
    setAlert({ type, msg });
    setTimeout(() => setAlert(null), 3500);
  };

  // Find unassigned bookings (PENDING or QUOTED)
  const unassignedBookings = useMemo(() =>
    mockBookings.filter(b => b.status === 'PENDING' || b.status === 'QUOTED'),
    []
  );

  const filtered = useMemo(() => schedule.filter(s => {
    const matchVehicle = vehicleFilter === 'ALL' || s.vehicleId === vehicleFilter;
    const matchDriver = driverFilter === 'ALL' || s.driverId === driverFilter;
    return matchVehicle && matchDriver;
  }), [schedule, vehicleFilter, driverFilter]);

  // Check conflicts in filtered list
  const conflictIds = useMemo(() => {
    const ids = new Set<string>();
    for (let i = 0; i < schedule.length; i++) {
      for (let j = i + 1; j < schedule.length; j++) {
        const a = schedule[i], b = schedule[j];
        if (a.vehicleId !== b.vehicleId) continue;
        const BUFFER = 60 * 60 * 1000;
        const as = new Date(a.start).getTime(), ae = new Date(a.end).getTime();
        const bs = new Date(b.start).getTime(), be = new Date(b.end).getTime();
        if ((as - BUFFER) < be && (ae + BUFFER) > bs) {
          ids.add(a.id); ids.add(b.id);
        }
      }
    }
    return ids;
  }, [schedule]);

  const checkConflict = (vehicleId: string, bookingId: string) => {
    const booking = mockBookings.find(b => b.id === bookingId);
    if (!booking || !vehicleId || !booking.departureTime) { setConflictWarning(''); return; }
    const endTime = booking.returnTime || new Date(new Date(booking.departureTime).getTime() + 8 * 60 * 60 * 1000).toISOString();
    const conflict = hasTimeConflict(booking.departureTime, endTime, schedule, vehicleId);
    setConflictWarning(conflict
      ? `⚠️ Xe ${mockVehicles.find(v => v.id === vehicleId)?.licensePlate} bị xung đột lịch trong khoảng thời gian này (kể cả buffer 60 phút). Chọn xe khác hoặc điều chỉnh thời gian.`
      : '');
  };

  const handleAssign = () => {
    if (!assignBookingId || !assignVehicleId || !assignDriverId) {
      showAlert('error', 'Vui lòng chọn đủ đơn, xe và tài xế');
      return;
    }
    if (conflictWarning) {
      showAlert('error', 'Không thể phân công vì xung đột lịch');
      return;
    }
    setIsSaving(true);
    setTimeout(() => {
      const booking = mockBookings.find(b => b.id === assignBookingId);
      const vehicle = mockVehicles.find(v => v.id === assignVehicleId);
      const driver = mockDrivers.find(d => d.id === assignDriverId);
      if (!booking || !vehicle || !driver) return;
      const endTime = booking.returnTime || new Date(new Date(booking.departureTime).getTime() + 8 * 60 * 60 * 1000).toISOString();
      const newItem: ScheduleItem = {
        id: `s-${Date.now()}`,
        bookingId: booking.id,
        bookingCode: booking.bookingCode,
        vehicleId: vehicle.id,
        vehiclePlate: vehicle.licensePlate,
        vehicleCapacity: vehicle.seatCapacity,
        driverId: driver.id,
        driverName: driver.fullName,
        customerName: booking.customerName,
        route: `${booking.pickupAddress.split(',')[0]} → ${booking.destination.split(',')[0]}`,
        start: booking.departureTime,
        end: endTime,
        status: 'CONFIRMED',
        confirmedPrice: booking.confirmedPrice || booking.quotedPrice,
      };
      setSchedule(ss => [newItem, ...ss]);
      setIsSaving(false);
      setAssignOpen(false);
      setAssignBookingId(''); setAssignVehicleId(''); setAssignDriverId(''); setConflictWarning('');
      showAlert('success', `Đã phân công xe ${vehicle.licensePlate} cho đơn ${booking.bookingCode}`);
    }, 800);
  };

  const handleRemove = (id: string) => {
    setSchedule(ss => ss.filter(s => s.id !== id));
    showAlert('success', 'Đã xóa lịch trình');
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
            <CalendarDays className="w-5 h-5 text-primary" /> Lịch điều hành
          </h1>
          <p className="text-xs text-muted-foreground mt-0.5">Phân công xe, tài xế và phát hiện xung đột lịch tự động</p>
        </div>
        <Button onClick={() => setAssignOpen(true)} className="gap-2 shrink-0">
          <Plus className="w-4 h-4" /> Phân công xe
        </Button>
      </div>

      {/* Conflict banner */}
      {conflictIds.size > 0 && (
        <div className="flex items-center gap-3 p-4 rounded-xl bg-rose-50 dark:bg-rose-950/30 border border-rose-200 dark:border-rose-800">
          <AlertTriangle className="w-5 h-5 text-rose-600 shrink-0" />
          <div>
            <p className="text-sm font-semibold text-rose-800 dark:text-rose-300">
              Phát hiện {conflictIds.size} lịch bị xung đột!
            </p>
            <p className="text-xs text-rose-700 dark:text-rose-400">
              Các hàng được đánh dấu đỏ cần được điều chỉnh thời gian hoặc đổi xe.
            </p>
          </div>
        </div>
      )}

      {/* Filters */}
      <div className="flex flex-col sm:flex-row gap-3">
        <Select value={vehicleFilter} onChange={e => setVehicleFilter(e.target.value)} className="sm:w-56">
          <option value="ALL">Tất cả xe</option>
          {mockVehicles.map(v => <option key={v.id} value={v.id}>{v.licensePlate} ({v.seatCapacity} chỗ)</option>)}
        </Select>
        <Select value={driverFilter} onChange={e => setDriverFilter(e.target.value)} className="sm:w-56">
          <option value="ALL">Tất cả tài xế</option>
          {mockDrivers.map(d => <option key={d.id} value={d.id}>{d.fullName}</option>)}
        </Select>
      </div>

      {/* Schedule Table */}
      {filtered.length === 0 ? (
        <div className="flex flex-col items-center justify-center py-16 text-center">
          <CalendarDays className="w-12 h-12 text-muted-foreground/40 mb-3" />
          <p className="font-medium text-muted-foreground">Chưa có lịch trình nào</p>
          <p className="text-xs text-muted-foreground mt-1">Nhấn "Phân công xe" để tạo lịch mới</p>
        </div>
      ) : (
        <Card>
          <CardContent className="p-0 overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b bg-muted/30 text-xs uppercase text-muted-foreground">
                  <th className="px-4 py-3 text-left font-medium">Mã đơn</th>
                  <th className="px-4 py-3 text-left font-medium">Tuyến đường</th>
                  <th className="px-4 py-3 text-left font-medium">Xe</th>
                  <th className="px-4 py-3 text-left font-medium">Tài xế</th>
                  <th className="px-4 py-3 text-left font-medium">Thời gian</th>
                  <th className="px-4 py-3 text-left font-medium">Trạng thái</th>
                  <th className="px-4 py-3 text-right font-medium">Giá chốt</th>
                  <th className="px-4 py-3 text-right font-medium">Thao tác</th>
                </tr>
              </thead>
              <tbody className="divide-y">
                {filtered.map(s => {
                  const isConflict = conflictIds.has(s.id);
                  return (
                    <tr key={s.id} className={cn('transition-colors', isConflict ? 'bg-rose-50 dark:bg-rose-950/20 hover:bg-rose-100 dark:hover:bg-rose-950/30' : 'hover:bg-muted/30')}>
                      <td className="px-4 py-3">
                        <span className="font-mono text-xs font-bold text-primary">{s.bookingCode}</span>
                        <p className="text-xs text-muted-foreground">{s.customerName}</p>
                      </td>
                      <td className="px-4 py-3 text-xs text-foreground">{s.route}</td>
                      <td className="px-4 py-3">
                        <div className="flex items-center gap-1">
                          {isConflict && <AlertTriangle className="w-3.5 h-3.5 text-rose-500 shrink-0" />}
                          <div>
                            <p className="font-mono font-bold text-xs">{s.vehiclePlate}</p>
                            <p className="text-xs text-muted-foreground">{s.vehicleCapacity} chỗ</p>
                          </div>
                        </div>
                      </td>
                      <td className="px-4 py-3">
                        <p className="text-sm">{s.driverName}</p>
                      </td>
                      <td className="px-4 py-3 text-xs">
                        <p className="font-medium">{formatDateTime(s.start)}</p>
                        <p className="text-muted-foreground">đến {formatDateTime(s.end)}</p>
                      </td>
                      <td className="px-4 py-3">
                        <BookingStatusBadge status={s.status} />
                      </td>
                      <td className="px-4 py-3 text-right font-mono text-sm font-semibold">
                        {formatVND(s.confirmedPrice)}
                      </td>
                      <td className="px-4 py-3 text-right">
                        <Button size="sm" variant="ghost" className="h-7 text-xs text-rose-500 hover:text-rose-600 hover:bg-rose-50 dark:hover:bg-rose-950/40"
                          onClick={() => handleRemove(s.id)}>
                          Xóa
                        </Button>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </CardContent>
        </Card>
      )}

      {/* Assign Dialog */}
      <Dialog open={assignOpen} onOpenChange={v => { setAssignOpen(v); if (!v) { setConflictWarning(''); setAssignBookingId(''); setAssignVehicleId(''); setAssignDriverId(''); } }}>
        <DialogContent className="max-w-md">
          <DialogHeader><DialogTitle>Phân công xe cho đơn đặt</DialogTitle></DialogHeader>
          <div className="space-y-4 py-2">
            <div>
              <label className="block text-xs font-medium mb-1">Chọn đơn đặt xe (chờ xử lý)</label>
              <Select value={assignBookingId} onChange={e => {
                setAssignBookingId(e.target.value);
                if (assignVehicleId) checkConflict(assignVehicleId, e.target.value);
              }}>
                <option value="">— Chọn đơn —</option>
                {unassignedBookings.map(b => (
                  <option key={b.id} value={b.id}>
                    {b.bookingCode} · {b.customerName} · {b.pickupAddress.split(',')[0]} → {b.destination.split(',')[0]}
                  </option>
                ))}
              </Select>
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Chọn xe</label>
              <Select value={assignVehicleId} onChange={e => {
                setAssignVehicleId(e.target.value);
                if (assignBookingId) checkConflict(e.target.value, assignBookingId);
              }}>
                <option value="">— Chọn xe —</option>
                {mockVehicles.filter(v => v.status !== 'MAINTENANCE' && v.status !== 'INACTIVE').map(v => (
                  <option key={v.id} value={v.id}>{v.licensePlate} ({v.seatCapacity} chỗ) — {v.status === 'AVAILABLE' ? 'Sẵn sàng' : 'Đang bận'}</option>
                ))}
              </Select>
            </div>
            {conflictWarning && (
              <div className="flex items-start gap-2 p-3 rounded-lg bg-rose-50 dark:bg-rose-950/30 border border-rose-200 dark:border-rose-800 text-xs text-rose-700 dark:text-rose-300">
                <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" />
                <span>{conflictWarning}</span>
              </div>
            )}
            <div>
              <label className="block text-xs font-medium mb-1">Chọn tài xế</label>
              <Select value={assignDriverId} onChange={e => setAssignDriverId(e.target.value)}>
                <option value="">— Chọn tài xế —</option>
                {mockDrivers.filter(d => d.status !== 'ON_TRIP').map(d => (
                  <option key={d.id} value={d.id}>{d.fullName} · Hạng {d.licenseClass}</option>
                ))}
              </Select>
            </div>
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={() => setAssignOpen(false)} disabled={isSaving}>Hủy</Button>
            <Button onClick={handleAssign} isLoading={isSaving} disabled={!!conflictWarning}>
              Xác nhận phân công
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
};
