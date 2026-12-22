import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { AlertTriangle, CalendarRange, Pencil, RefreshCw, Wrench } from 'lucide-react';
import { PageHeader } from '@/components/layout/PageHeader';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { Input } from '@/components/ui/input';
import { Select } from '@/components/ui/select';
import { Textarea } from '@/components/ui/textarea';
import { FormAlert, FormField } from '@/components/ui/form-field';
import { EmptyState } from '@/components/ui/empty-state';
import { ErrorState } from '@/components/ui/error-state';
import { Skeleton } from '@/components/ui/skeleton';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import { useToast } from '@/components/ui/toast';
import { incidentService, maintenanceService, type IncidentRecord, type MaintenanceRecord } from '@/services/operations';
import { INCIDENT_CATEGORIES, INCIDENT_TYPES } from '@/services/trips';
import { vehicleService } from '@/services/vehicles';
import { INCIDENT_CATEGORY_LABELS, INCIDENT_TYPE_LABELS } from '@/lib/status-labels';
import { getErrorMessage } from '@/lib/api-client';
import { cn, formatDate, formatDateTime } from '@/lib/utils';
import type { Vehicle } from '@/types';

/*
 * Incidents and maintenance are recorded by hand (ADMIN/STAFF). Recording one
 * never changes a vehicle, trip or schedule status. Field rules follow the
 * backend schemas (schemas/incident.py, schemas/maintenance.py).
 */

type Tab = 'incidents' | 'maintenance';
const EMPTY_INCIDENT = { incidentType: 'VEHICLE', category: 'OTHER', description: '' };
const EMPTY_MAINTENANCE = { vehicleId: '', maintenanceType: '', startDate: '', endDate: '', cost: '', description: '' };

export const OperationsPage: React.FC = () => {
  const [params, setParams] = useSearchParams();
  const tab: Tab = params.get('tab') === 'maintenance' ? 'maintenance' : 'incidents';
  const { toast } = useToast();

  const [incidents, setIncidents] = useState<IncidentRecord[] | null>(null);
  const [records, setRecords] = useState<MaintenanceRecord[] | null>(null);
  const [vehicles, setVehicles] = useState<Vehicle[]>([]);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);

  const [incidentForm, setIncidentForm] = useState(EMPTY_INCIDENT);
  const [incidentTouched, setIncidentTouched] = useState(false);
  const [incidentError, setIncidentError] = useState<string | null>(null);
  const [savingIncident, setSavingIncident] = useState(false);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [editText, setEditText] = useState('');
  const [savingEdit, setSavingEdit] = useState(false);

  const [maintenanceForm, setMaintenanceForm] = useState(EMPTY_MAINTENANCE);
  const [maintenanceTouched, setMaintenanceTouched] = useState(false);
  const [maintenanceError, setMaintenanceError] = useState<string | null>(null);
  const [savingMaintenance, setSavingMaintenance] = useState(false);
  const inFlight = useRef(false);

  const load = useCallback(async () => {
    setLoading(true);
    setLoadError(null);
    try {
      const [incidentPage, maintenancePage, vehiclePage] = await Promise.all([
        incidentService.list(),
        maintenanceService.list(),
        vehicleService.getVehicles({ limit: 100 }),
      ]);
      setIncidents(incidentPage.items);
      setRecords(maintenancePage.items);
      setVehicles(vehiclePage.items);
    } catch (err: unknown) {
      setLoadError(getErrorMessage(err, 'Không tải được sự cố hoặc bảo dưỡng.'));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { void load(); }, [load]);

  const plateOf = useMemo(() => {
    const map = new Map(vehicles.map((v) => [v.id, v.licensePlate]));
    return (id?: string | null) => (id ? map.get(id) ?? 'Xe không còn trong danh sách' : null);
  }, [vehicles]);

  // --- Incidents ---------------------------------------------------------
  const incidentDescError = incidentForm.description.trim() ? undefined : 'Nhập mô tả sự cố.';

  const createIncident = async () => {
    setIncidentTouched(true);
    if (incidentDescError || inFlight.current) return;
    inFlight.current = true;
    setSavingIncident(true);
    setIncidentError(null);
    try {
      await incidentService.create(incidentForm);
      toast('success', 'Đã ghi sự cố.');
      setIncidentForm(EMPTY_INCIDENT);
      setIncidentTouched(false);
      await load();
    } catch (err: unknown) {
      setIncidentError(getErrorMessage(err, 'Không ghi được sự cố.'));
    } finally {
      inFlight.current = false;
      setSavingIncident(false);
    }
  };

  const saveIncident = async (id: string) => {
    if (!editText.trim()) return;
    setSavingEdit(true);
    try {
      await incidentService.update(id, editText);
      toast('success', 'Đã cập nhật mô tả sự cố.');
      setEditingId(null);
      await load();
    } catch (err: unknown) {
      toast('error', getErrorMessage(err, 'Không cập nhật được sự cố.'));
    } finally {
      setSavingEdit(false);
    }
  };

  // --- Maintenance -------------------------------------------------------
  const m = maintenanceForm;
  const maintenanceErrors: Partial<Record<keyof typeof EMPTY_MAINTENANCE, string>> = {};
  if (!m.vehicleId) maintenanceErrors.vehicleId = 'Chọn xe.';
  if (!m.maintenanceType.trim()) maintenanceErrors.maintenanceType = 'Nhập loại bảo dưỡng.';
  if (!m.startDate) maintenanceErrors.startDate = 'Chọn ngày bắt đầu.';
  if (!m.endDate) maintenanceErrors.endDate = 'Chọn ngày kết thúc.';
  else if (m.startDate && m.endDate < m.startDate) maintenanceErrors.endDate = 'Ngày kết thúc không được trước ngày bắt đầu.';
  if (m.cost.trim() && !(Number(m.cost) >= 0)) maintenanceErrors.cost = 'Chi phí phải là số không âm.';
  const showM = (k: keyof typeof EMPTY_MAINTENANCE) => (maintenanceTouched ? maintenanceErrors[k] : undefined);

  const createMaintenance = async () => {
    setMaintenanceTouched(true);
    if (Object.keys(maintenanceErrors).length > 0 || inFlight.current) return;
    inFlight.current = true;
    setSavingMaintenance(true);
    setMaintenanceError(null);
    try {
      await maintenanceService.create(m.vehicleId, {
        maintenanceType: m.maintenanceType.trim(),
        startDate: m.startDate,
        endDate: m.endDate,
        cost: m.cost.trim() || undefined,
        description: m.description.trim() || undefined,
      });
      toast('success', 'Đã ghi bảo dưỡng.');
      setMaintenanceForm(EMPTY_MAINTENANCE);
      setMaintenanceTouched(false);
      await load();
    } catch (err: unknown) {
      setMaintenanceError(getErrorMessage(err, 'Không ghi được bảo dưỡng.'));
    } finally {
      inFlight.current = false;
      setSavingMaintenance(false);
    }
  };

  const listState = (items: unknown[] | null, empty: React.ReactNode, list: React.ReactNode) =>
    loading && items === null ? (
      <div className="space-y-3 p-4">{Array.from({ length: 3 }).map((_, i) => <Skeleton key={i} className="h-20 w-full" />)}</div>
    ) : loadError ? (
      <div className="p-4"><ErrorState message={loadError} onRetry={() => void load()} /></div>
    ) : items && items.length === 0 ? (
      empty
    ) : (
      list
    );

  return (
    <div className="space-y-6">
      <PageHeader
        title="Sự cố & bảo dưỡng"
        breadcrumb={[{ label: 'Tài chính & an toàn' }]}
        description="Ghi nhận thủ công. Việc ghi nhận không tự đổi trạng thái xe, chuyến hay lịch."
        actions={
          <Button variant="outline" size="sm" onClick={() => void load()} disabled={loading}>
            <RefreshCw className={cn('mr-1.5 h-4 w-4', loading && 'animate-spin')} aria-hidden="true" /> Làm mới
          </Button>
        }
      />

      <Tabs value={tab} onValueChange={(v) => setParams(v === 'incidents' ? {} : { tab: v }, { replace: true })}>
        <TabsList>
          <TabsTrigger value="incidents">
            Sự cố{incidents ? <span className="ml-1.5 text-xs text-muted-foreground">({incidents.length})</span> : null}
          </TabsTrigger>
          <TabsTrigger value="maintenance">
            Bảo dưỡng{records ? <span className="ml-1.5 text-xs text-muted-foreground">({records.length})</span> : null}
          </TabsTrigger>
        </TabsList>

        <TabsContent value="incidents" className="mt-4">
          <div className="grid gap-6 xl:grid-cols-[minmax(0,2fr)_minmax(0,1fr)]">
            <section aria-labelledby="inc-list" className="order-2 rounded-xl border bg-card shadow-xs xl:order-1">
              <h2 id="inc-list" className="border-b px-5 py-4 text-sm font-semibold">Sự cố đã ghi</h2>
              {listState(
                incidents,
                <EmptyState icon={AlertTriangle} title="Chưa có sự cố" description="Sự cố do tài xế báo hoặc do điều hành ghi sẽ hiện ở đây." />,
                <ul className="divide-y">
                  {(incidents ?? []).map((incident) => (
                    <li key={incident.id} className="space-y-2 px-5 py-4">
                      <div className="flex flex-wrap items-center gap-2">
                        <Badge variant="danger">{INCIDENT_CATEGORY_LABELS[incident.category] ?? incident.category}</Badge>
                        <Badge variant="outline">{INCIDENT_TYPE_LABELS[incident.incidentType] ?? incident.incidentType}</Badge>
                        {incident.tripId && <Badge variant="info">Gắn với chuyến</Badge>}
                        {plateOf(incident.vehicleId) && <span className="font-mono text-xs text-muted-foreground">{plateOf(incident.vehicleId)}</span>}
                        <span className="ml-auto text-xs text-muted-foreground">{formatDateTime(incident.occurredAt)}</span>
                      </div>
                      {editingId === incident.id ? (
                        <div className="space-y-2">
                          <Textarea aria-label="Sửa mô tả sự cố" value={editText} onChange={(e) => setEditText(e.target.value)} rows={3} maxLength={5000} />
                          <div className="flex gap-2">
                            <Button size="sm" onClick={() => void saveIncident(incident.id)} isLoading={savingEdit} disabled={!editText.trim()}>Lưu mô tả</Button>
                            <Button size="sm" variant="outline" onClick={() => setEditingId(null)} disabled={savingEdit}>Hủy</Button>
                          </div>
                        </div>
                      ) : (
                        <div className="flex items-start justify-between gap-3">
                          <p className="whitespace-pre-line text-sm text-foreground">{incident.description}</p>
                          <Button
                            size="sm"
                            variant="ghost"
                            className="h-8 shrink-0"
                            aria-label="Sửa mô tả sự cố"
                            onClick={() => { setEditingId(incident.id); setEditText(incident.description); }}
                          >
                            <Pencil className="h-3.5 w-3.5" aria-hidden="true" />
                          </Button>
                        </div>
                      )}
                    </li>
                  ))}
                </ul>
              )}
            </section>

            <section aria-labelledby="inc-form" className="order-1 h-fit rounded-xl border bg-card p-5 shadow-xs xl:order-2">
              <h2 id="inc-form" className="text-sm font-semibold">Ghi sự cố mới</h2>
              <p className="mt-0.5 text-xs text-muted-foreground">Dùng khi sự cố không gắn với một chuyến cụ thể.</p>
              <form className="mt-4 space-y-4" noValidate onSubmit={(e) => { e.preventDefault(); void createIncident(); }}>
                {incidentError && <FormAlert tone="error">{incidentError}</FormAlert>}
                <FormField id="ops-inc-type" label="Liên quan đến">
                  {(c) => (
                    <Select id={c.id} value={incidentForm.incidentType} onChange={(e) => setIncidentForm((f) => ({ ...f, incidentType: e.target.value }))}>
                      {INCIDENT_TYPES.map((v) => <option key={v} value={v}>{INCIDENT_TYPE_LABELS[v]}</option>)}
                    </Select>
                  )}
                </FormField>
                <FormField id="ops-inc-cat" label="Loại sự cố">
                  {(c) => (
                    <Select id={c.id} value={incidentForm.category} onChange={(e) => setIncidentForm((f) => ({ ...f, category: e.target.value }))}>
                      {INCIDENT_CATEGORIES.map((v) => <option key={v} value={v}>{INCIDENT_CATEGORY_LABELS[v]}</option>)}
                    </Select>
                  )}
                </FormField>
                <FormField id="ops-inc-desc" label="Mô tả" required error={incidentTouched ? incidentDescError : undefined}>
                  {({ error: _e, ...c }) => (
                    <Textarea {...c} rows={4} maxLength={5000} value={incidentForm.description}
                      onChange={(e) => setIncidentForm((f) => ({ ...f, description: e.target.value }))}
                      onBlur={() => setIncidentTouched(true)} />
                  )}
                </FormField>
                <Button type="submit" className="w-full" isLoading={savingIncident}>Ghi sự cố</Button>
              </form>
            </section>
          </div>
        </TabsContent>

        <TabsContent value="maintenance" className="mt-4">
          <div className="grid gap-6 xl:grid-cols-[minmax(0,2fr)_minmax(0,1fr)]">
            <section aria-labelledby="mt-list" className="order-2 rounded-xl border bg-card shadow-xs xl:order-1">
              <h2 id="mt-list" className="border-b px-5 py-4 text-sm font-semibold">Lịch sử bảo dưỡng</h2>
              {listState(
                records,
                <EmptyState icon={Wrench} title="Chưa có bảo dưỡng" description="Các lần bảo dưỡng đã ghi sẽ hiện ở đây." />,
                <ul className="divide-y">
                  {(records ?? []).map((r) => (
                    <li key={r.id} className="flex flex-col gap-1 px-5 py-4 sm:flex-row sm:items-start sm:justify-between">
                      <div className="min-w-0">
                        <p className="text-sm font-medium text-foreground">{r.maintenanceType}</p>
                        <p className="font-mono text-xs text-muted-foreground">{plateOf(r.vehicleId)}</p>
                        {r.description && <p className="mt-1 text-sm text-muted-foreground">{r.description}</p>}
                      </div>
                      <div className="shrink-0 text-xs text-muted-foreground sm:text-right">
                        <p className="inline-flex items-center gap-1"><CalendarRange className="h-3.5 w-3.5" aria-hidden="true" />{formatDate(r.startDate)} → {formatDate(r.endDate)}</p>
                        <p>Chi phí: {r.cost ? `${Number(r.cost).toLocaleString('vi-VN')} ₫` : '—'}</p>
                      </div>
                    </li>
                  ))}
                </ul>
              )}
            </section>

            <section aria-labelledby="mt-form" className="order-1 h-fit rounded-xl border bg-card p-5 shadow-xs xl:order-2">
              <h2 id="mt-form" className="text-sm font-semibold">Ghi bảo dưỡng</h2>
              <p className="mt-0.5 text-xs text-muted-foreground">Không tự đổi trạng thái xe; đổi ở trang Quản lý đội xe nếu cần.</p>
              <form className="mt-4 space-y-4" noValidate onSubmit={(e) => { e.preventDefault(); void createMaintenance(); }}>
                {maintenanceError && <FormAlert tone="error">{maintenanceError}</FormAlert>}
                <FormField id="ops-mt-vehicle" label="Xe" required error={showM('vehicleId')}>
                  {({ error: _e, ...c }) => (
                    <Select {...c} value={m.vehicleId} onChange={(e) => setMaintenanceForm((f) => ({ ...f, vehicleId: e.target.value }))}>
                      <option value="">Chọn xe…</option>
                      {vehicles.map((v) => <option key={v.id} value={v.id}>{v.licensePlate} · {v.vehicleType} {v.seatCapacity} chỗ</option>)}
                    </Select>
                  )}
                </FormField>
                <FormField id="ops-mt-type" label="Loại bảo dưỡng" required error={showM('maintenanceType')}>
                  {({ error: _e, ...c }) => (
                    <Input {...c} maxLength={50} placeholder="Ví dụ: Thay dầu" value={m.maintenanceType}
                      onChange={(e) => setMaintenanceForm((f) => ({ ...f, maintenanceType: e.target.value }))} />
                  )}
                </FormField>
                <div className="grid grid-cols-2 gap-3">
                  <FormField id="ops-mt-start" label="Bắt đầu" required error={showM('startDate')}>
                    {({ error: _e, ...c }) => (
                      <Input {...c} type="date" value={m.startDate} onChange={(e) => setMaintenanceForm((f) => ({ ...f, startDate: e.target.value }))} />
                    )}
                  </FormField>
                  <FormField id="ops-mt-end" label="Kết thúc" required error={showM('endDate')}>
                    {({ error: _e, ...c }) => (
                      <Input {...c} type="date" min={m.startDate || undefined} value={m.endDate} onChange={(e) => setMaintenanceForm((f) => ({ ...f, endDate: e.target.value }))} />
                    )}
                  </FormField>
                </div>
                <FormField id="ops-mt-cost" label="Chi phí (₫)" hint="Không bắt buộc." error={showM('cost')}>
                  {({ error: _e, ...c }) => (
                    <Input {...c} inputMode="decimal" placeholder="Chưa có" value={m.cost} onChange={(e) => setMaintenanceForm((f) => ({ ...f, cost: e.target.value }))} />
                  )}
                </FormField>
                <FormField id="ops-mt-desc" label="Mô tả" hint="Không bắt buộc.">
                  {({ error: _e, ...c }) => (
                    <Textarea {...c} rows={3} maxLength={5000} value={m.description} onChange={(e) => setMaintenanceForm((f) => ({ ...f, description: e.target.value }))} />
                  )}
                </FormField>
                <Button type="submit" className="w-full" isLoading={savingMaintenance}>Ghi bảo dưỡng</Button>
              </form>
            </section>
          </div>
        </TabsContent>
      </Tabs>
    </div>
  );
};
