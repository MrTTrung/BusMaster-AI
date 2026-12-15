import React, { useCallback, useEffect, useState } from 'react';
import { AlertTriangle, Loader2, Wrench } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Input } from '@/components/ui/input';
import { Select } from '@/components/ui/select';
import { Textarea } from '@/components/ui/textarea';
import { incidentService, maintenanceService, type IncidentRecord, type MaintenanceRecord } from '@/services/operations';

export const OperationsPage: React.FC = () => {
  const [incidents, setIncidents] = useState<IncidentRecord[]>([]);
  const [records, setRecords] = useState<MaintenanceRecord[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [incidentForm, setIncidentForm] = useState({
    incidentType: 'VEHICLE',
    category: 'OTHER',
    description: '',
  });
  const [editDescription, setEditDescription] = useState<Record<string, string>>({});
  const [maintenanceForm, setMaintenanceForm] = useState({
    vehicleId: '',
    maintenanceType: '',
    startDate: '',
    endDate: '',
    cost: '',
    description: '',
  });

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [incidentPage, maintenancePage] = await Promise.all([
        incidentService.list(),
        maintenanceService.list(),
      ]);
      setIncidents(incidentPage.items);
      setRecords(maintenancePage.items);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Không tải được sự cố hoặc bảo dưỡng');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { void load(); }, [load]);

  const createIncident = async () => {
    try {
      await incidentService.create(incidentForm);
      setNotice('Đã ghi sự cố.');
      setIncidentForm({ incidentType: 'VEHICLE', category: 'OTHER', description: '' });
      await load();
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Không ghi được sự cố');
    }
  };

  const saveIncident = async (id: string) => {
    try {
      await incidentService.update(id, editDescription[id] ?? '');
      setNotice('Đã cập nhật mô tả sự cố.');
      await load();
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Không cập nhật được sự cố');
    }
  };

  const createMaintenance = async () => {
    try {
      await maintenanceService.create(maintenanceForm.vehicleId.trim(), {
        maintenanceType: maintenanceForm.maintenanceType.trim(),
        startDate: maintenanceForm.startDate,
        endDate: maintenanceForm.endDate,
        cost: maintenanceForm.cost.trim() || undefined,
        description: maintenanceForm.description.trim() || undefined,
      });
      setNotice('Đã ghi bảo dưỡng.');
      await load();
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Không ghi được bảo dưỡng');
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-bold flex items-center gap-2"><Wrench className="w-5 h-5 text-primary" /> Sự cố và bảo dưỡng</h1>
        <p className="text-xs text-muted-foreground mt-1">Ghi nhận thủ công. Không tự đổi trạng thái xe, chuyến hay lịch.</p>
      </div>
      {error && <div className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-sm text-rose-700">{error}</div>}
      {notice && <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-2 text-sm text-emerald-800">{notice}</div>}
      {loading && <div className="flex justify-center py-6"><Loader2 className="w-6 h-6 animate-spin" /></div>}

      <Card>
        <CardHeader><CardTitle className="text-sm flex items-center gap-2"><AlertTriangle className="w-4 h-4" /> Sự cố</CardTitle></CardHeader>
        <CardContent className="space-y-3">
          <div className="grid gap-2 md:grid-cols-2">
            <Select aria-label="Loại sự cố" value={incidentForm.incidentType} onChange={(e) => setIncidentForm((f) => ({ ...f, incidentType: e.target.value }))}>
              {['VEHICLE', 'DRIVER', 'PASSENGER', 'ROUTE', 'OTHER'].map((value) => <option key={value} value={value}>{value}</option>)}
            </Select>
            <Select aria-label="Nhóm sự cố" value={incidentForm.category} onChange={(e) => setIncidentForm((f) => ({ ...f, category: e.target.value }))}>
              {['COLLISION', 'BREAKDOWN', 'SEVERE_TRAFFIC', 'CUSTOMER_LATE', 'OTHER'].map((value) => <option key={value} value={value}>{value}</option>)}
            </Select>
          </div>
          <Textarea aria-label="Mô tả sự cố" value={incidentForm.description} onChange={(e) => setIncidentForm((f) => ({ ...f, description: e.target.value }))} placeholder="Mô tả" />
          <Button onClick={() => void createIncident()}>Ghi sự cố</Button>
          {incidents.map((incident) => (
            <div key={incident.id} className="border rounded-md p-3 text-xs space-y-2">
              <p className="font-semibold">{incident.incidentType} / {incident.category}</p>
              <p>{incident.description}</p>
              <p className="text-muted-foreground">{incident.occurredAt}</p>
              <Textarea aria-label="Sửa mô tả sự cố" value={editDescription[incident.id] ?? incident.description} onChange={(e) => setEditDescription((current) => ({ ...current, [incident.id]: e.target.value }))} />
              <Button size="sm" variant="outline" onClick={() => void saveIncident(incident.id)}>Lưu mô tả</Button>
            </div>
          ))}
          {!loading && incidents.length === 0 && <p className="text-sm text-muted-foreground">Chưa có sự cố.</p>}
        </CardContent>
      </Card>

      <Card>
        <CardHeader><CardTitle className="text-sm">Bảo dưỡng</CardTitle></CardHeader>
        <CardContent className="space-y-3">
          <div className="grid gap-2 md:grid-cols-2">
            <Input placeholder="vehicle_id" aria-label="Mã xe (vehicle_id)" value={maintenanceForm.vehicleId} onChange={(e) => setMaintenanceForm((f) => ({ ...f, vehicleId: e.target.value }))} />
            <Input placeholder="Loại bảo dưỡng" aria-label="Loại bảo dưỡng" value={maintenanceForm.maintenanceType} onChange={(e) => setMaintenanceForm((f) => ({ ...f, maintenanceType: e.target.value }))} />
            <Input type="date" aria-label="Ngày bắt đầu bảo dưỡng" value={maintenanceForm.startDate} onChange={(e) => setMaintenanceForm((f) => ({ ...f, startDate: e.target.value }))} />
            <Input type="date" aria-label="Ngày kết thúc bảo dưỡng" value={maintenanceForm.endDate} onChange={(e) => setMaintenanceForm((f) => ({ ...f, endDate: e.target.value }))} />
            <Input placeholder="Chi phí, nếu có" aria-label="Chi phí bảo dưỡng" value={maintenanceForm.cost} onChange={(e) => setMaintenanceForm((f) => ({ ...f, cost: e.target.value }))} />
            <Input placeholder="Mô tả" aria-label="Mô tả bảo dưỡng" value={maintenanceForm.description} onChange={(e) => setMaintenanceForm((f) => ({ ...f, description: e.target.value }))} />
          </div>
          <Button onClick={() => void createMaintenance()}>Ghi bảo dưỡng</Button>
          {records.map((record) => (
            <div key={record.id} className="border rounded-md p-3 text-xs">
              <p className="font-semibold">{record.maintenanceType}</p>
              <p>{record.startDate} → {record.endDate}</p>
              <p>Xe {record.vehicleId}</p>
              <p>Chi phí: {record.cost || '—'}</p>
            </div>
          ))}
          {!loading && records.length === 0 && <p className="text-sm text-muted-foreground">Chưa có bảo dưỡng.</p>}
        </CardContent>
      </Card>
    </div>
  );
};
