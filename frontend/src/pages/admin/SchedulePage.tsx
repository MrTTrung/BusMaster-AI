import React, { useCallback, useEffect, useState } from 'react';
import { CalendarDays, Loader2 } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Card, CardContent } from '@/components/ui/card';
import { Input } from '@/components/ui/input';
import { scheduleService, type ScheduleRecord } from '@/services/schedules';
import { vehicleService } from '@/services/vehicles';
import { driverService } from '@/services/drivers';
import { formatDateTime } from '@/lib/utils';

const toIso = (value: string): string => new Date(value).toISOString();

export const SchedulePage: React.FC = () => {
  const [items, setItems] = useState<ScheduleRecord[]>([]);
  const [vehicles, setVehicles] = useState<Array<{ id: string; label: string }>>([]);
  const [drivers, setDrivers] = useState<Array<{ id: string; label: string }>>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [form, setForm] = useState({
    vehicleId: '',
    driverId: '',
    start: '',
    end: '',
    status: '',
    includeDeadhead: false,
  });
  const [statusDraft, setStatusDraft] = useState<Record<string, string>>({});

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [schedules, vehiclePage, driverPage] = await Promise.all([
        scheduleService.list({ limit: 100 }),
        vehicleService.getVehicles({ limit: 100 }),
        driverService.getDrivers({ limit: 100 }),
      ]);
      setItems(schedules.items);
      setVehicles(vehiclePage.items.map((item) => ({ id: item.id, label: item.licensePlate })));
      setDrivers(driverPage.items.map((item) => ({ id: item.id, label: item.fullName })));
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Không tải được lịch');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const create = async () => {
    if (!form.vehicleId || !form.driverId || !form.start || !form.end || !form.status.trim()) {
      setError('Cần xe, tài xế, thời gian bắt đầu, thời gian kết thúc và trạng thái.');
      return;
    }
    setSaving(true);
    setError(null);
    try {
      await scheduleService.create({
        vehicleId: form.vehicleId,
        driverId: form.driverId,
        startTime: toIso(form.start),
        endTime: toIso(form.end),
        status: form.status.trim(),
        includeDeadhead: form.includeDeadhead,
      });
      setNotice('Đã tạo lịch. Hệ thống không kiểm tra trùng xe, trùng tài xế hay thời gian nghỉ.');
      setForm({ vehicleId: '', driverId: '', start: '', end: '', status: '', includeDeadhead: false });
      await load();
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Không tạo được lịch');
    } finally {
      setSaving(false);
    }
  };

  const saveStatus = async (item: ScheduleRecord) => {
    const next = (statusDraft[item.id] ?? '').trim();
    if (!next) return;
    try {
      await scheduleService.updateStatus(item.id, next);
      setNotice('Đã cập nhật trạng thái lịch.');
      await load();
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Không cập nhật được trạng thái');
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-bold flex items-center gap-2"><CalendarDays className="w-5 h-5 text-primary" /> Lịch điều hành</h1>
        <p className="text-xs text-muted-foreground mt-1">Danh sách lịch từ API. Không có bộ đệm xung đột hay thời gian nghỉ bắt buộc.</p>
      </div>
      {error && <div className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-sm text-rose-700">{error}</div>}
      {notice && <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-2 text-sm text-emerald-800">{notice}</div>}

      <Card>
        <CardContent className="p-4 grid gap-3 md:grid-cols-2">
          <label className="text-xs space-y-1">Xe
            <select className="w-full h-9 rounded-md border bg-background px-2 text-sm" value={form.vehicleId} onChange={(e) => setForm((f) => ({ ...f, vehicleId: e.target.value }))}>
              <option value="">Chọn xe</option>
              {vehicles.map((item) => <option key={item.id} value={item.id}>{item.label}</option>)}
            </select>
          </label>
          <label className="text-xs space-y-1">Tài xế
            <select className="w-full h-9 rounded-md border bg-background px-2 text-sm" value={form.driverId} onChange={(e) => setForm((f) => ({ ...f, driverId: e.target.value }))}>
              <option value="">Chọn tài xế</option>
              {drivers.map((item) => <option key={item.id} value={item.id}>{item.label}</option>)}
            </select>
          </label>
          <label className="text-xs space-y-1">Bắt đầu
            <Input type="datetime-local" value={form.start} onChange={(e) => setForm((f) => ({ ...f, start: e.target.value }))} />
          </label>
          <label className="text-xs space-y-1">Kết thúc
            <Input type="datetime-local" value={form.end} onChange={(e) => setForm((f) => ({ ...f, end: e.target.value }))} />
          </label>
          <label className="text-xs space-y-1">Trạng thái do điều hành nhập
            <Input value={form.status} onChange={(e) => setForm((f) => ({ ...f, status: e.target.value }))} placeholder="Nhập trạng thái" />
          </label>
          <label className="text-xs flex items-center gap-2 pt-5">
            <input type="checkbox" checked={form.includeDeadhead} onChange={(e) => setForm((f) => ({ ...f, includeDeadhead: e.target.checked }))} />
            Có deadhead
          </label>
          <div className="md:col-span-2">
            <Button onClick={() => void create()} isLoading={saving}>Tạo lịch</Button>
          </div>
        </CardContent>
      </Card>

      {loading ? (
        <div className="flex justify-center py-10"><Loader2 className="w-6 h-6 animate-spin" /></div>
      ) : items.length === 0 ? (
        <p className="text-sm text-muted-foreground">Chưa có lịch.</p>
      ) : (
        <div className="space-y-3">
          {items.map((item) => (
            <Card key={item.id}>
              <CardContent className="p-4 space-y-2 text-sm">
                <p className="font-semibold">{item.vehicleLicensePlate || item.vehicleId} · {item.driverName || item.driverId}</p>
                <p className="text-xs text-muted-foreground">{formatDateTime(item.startTime)} → {formatDateTime(item.endTime)}</p>
                <p className="text-xs">Trạng thái: {item.status} · Deadhead: {item.includeDeadhead ? 'có' : 'không'}</p>
                <div className="flex gap-2">
                  <Input
                    aria-label="Trạng thái mới cho lịch" value={statusDraft[item.id] ?? ''}
                    onChange={(e) => setStatusDraft((current) => ({ ...current, [item.id]: e.target.value }))}
                    placeholder="Trạng thái mới"
                  />
                  <Button variant="outline" onClick={() => void saveStatus(item)}>Cập nhật</Button>
                </div>
              </CardContent>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
};
