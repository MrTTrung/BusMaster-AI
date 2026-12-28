import React, { useEffect, useState } from 'react';
import { AlertTriangle, FileCheck2, History } from 'lucide-react';
import { PageHeader } from '@/components/layout/PageHeader';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Textarea } from '@/components/ui/textarea';
import { FormAlert, FormField } from '@/components/ui/form-field';
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from '@/components/ui/dialog';
import { useToast } from '@/components/ui/toast';
import { useAuth } from '@/context/AuthContext';
import { getErrorMessage } from '@/lib/api-client';
import { LoadState, Section, nativeSelect, useList } from '@/components/domain/ride-parts';
import { vehicleService } from '@/services/vehicles';
import {
  ALERT_LABELS, DOC_STATUS_LABELS, DOC_TYPE_LABELS, validateDocument, vehicleDocumentService,
  type AlertLevel, type DocStatus, type DocType, type DocumentHistoryEntry, type DocumentInput, type VehicleDocument,
} from '@/services/vehicle-documents';
import type { Vehicle } from '@/types';

/*
 * Vehicle documents (SM-D1). Alerts at 30/15/7/1 days and when overdue are
 * shown in the application only. ADMIN verifies; changing the number, issuer
 * or dates of a verified document sends it back to verification (backend).
 * No file upload: file storage is not approved yet (Q-04).
 */

const STATUS_TONE: Record<DocStatus, 'warning' | 'danger' | 'success' | 'secondary'> = {
  PENDING_VERIFICATION: 'secondary', EXPIRED: 'danger', EXPIRING: 'warning', VALID: 'success',
};
const ALERT_TONE: Record<AlertLevel, 'danger' | 'warning' | 'info'> = { OVERDUE: 'danger', D1: 'danger', D7: 'warning', D15: 'warning', D30: 'info' };
const TYPES = Object.keys(DOC_TYPE_LABELS) as DocType[];
const EMPTY: DocumentInput = { vehicleId: '', docType: 'INSURANCE', title: '', documentNumber: '', issuer: '', issuedOn: '', expiresOn: '', note: '' };
const fmtDate = (d: string | null) => (d ? d.split('-').reverse().join('/') : '—');

const daysText = (doc: VehicleDocument) => {
  if (doc.daysLeft == null) return 'Không có hạn';
  if (doc.daysLeft < 0) return `Quá hạn ${-doc.daysLeft} ngày`;
  if (doc.daysLeft === 0) return 'Hết hạn hôm nay';
  return `Còn ${doc.daysLeft} ngày`;
};

export const VehicleDocumentsPage: React.FC = () => {
  const { user } = useAuth();
  const isAdmin = user?.role?.toUpperCase() === 'ADMIN';
  const { toast } = useToast();
  const [vehicleId, setVehicleId] = useState('');
  const [status, setStatus] = useState<DocStatus | ''>('');
  const list = useList(() => vehicleDocumentService.list({ vehicleId: vehicleId || undefined, status: status || undefined }), 'Không tải được giấy tờ xe.');
  const alerts = useList(() => vehicleDocumentService.list({ alertsOnly: true }), 'Không tải được cảnh báo.');
  const { reload } = list;
  const reloadAlerts = alerts.reload;
  useEffect(() => { void reload(); }, [reload, vehicleId, status]);
  useEffect(() => { void reloadAlerts(); }, [reloadAlerts]);

  const [vehicles, setVehicles] = useState<Vehicle[]>([]);
  useEffect(() => { vehicleService.getVehicles({ limit: 500 }).then((p) => setVehicles(p.items)).catch(() => setVehicles([])); }, []);

  const [editing, setEditing] = useState<VehicleDocument | 'new' | null>(null);
  const [historyOf, setHistoryOf] = useState<VehicleDocument | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);

  const refreshAll = async () => { await Promise.all([reload(), reloadAlerts()]); };
  const verify = async (doc: VehicleDocument) => {
    setBusyId(doc.id);
    try {
      await vehicleDocumentService.verify(doc.id);
      toast('success', 'Đã xác minh giấy tờ.');
      await refreshAll();
    } catch (err: unknown) {
      toast('error', getErrorMessage(err, 'Không xác minh được giấy tờ.'));
    } finally { setBusyId(null); }
  };

  const urgent = (alerts.items ?? []).filter((d) => d.alert === 'OVERDUE' || d.alert === 'D1' || d.alert === 'D7');

  return (
    <div className="space-y-6">
      <PageHeader
        title="Giấy tờ xe"
        breadcrumb={[{ label: 'Tài nguyên' }]}
        description="Đăng ký, bảo hiểm, đăng kiểm, phù hiệu, giấy phép vận tải. Cảnh báo ở mốc 30/15/7/1 ngày và khi quá hạn."
        actions={<Button onClick={() => setEditing('new')}>Thêm giấy tờ</Button>}
      />

      <section aria-labelledby="doc-alerts" className="rounded-xl border bg-card p-5 shadow-xs">
        <div className="flex items-center gap-2">
          <AlertTriangle className="h-4 w-4 text-amber-600" aria-hidden />
          <h2 id="doc-alerts" className="text-sm font-semibold">Cần xử lý</h2>
          {alerts.items && <span className="text-xs text-muted-foreground">{alerts.items.length} giấy tờ trong 30 ngày tới hoặc đã quá hạn</span>}
        </div>
        {alerts.error ? <div className="mt-3"><FormAlert tone="error">{alerts.error}</FormAlert></div>
          : alerts.items && alerts.items.length === 0 ? <p className="mt-2 text-sm text-muted-foreground">Không có giấy tờ nào sắp hết hạn.</p>
            : (
              <ul className="mt-3 flex flex-wrap gap-2">
                {(urgent.length ? urgent : alerts.items ?? []).slice(0, 12).map((d) => (
                  <li key={d.id}>
                    <Badge variant={ALERT_TONE[d.alert as AlertLevel]} className="gap-1">
                      {d.vehiclePlate} · {d.docType === 'OTHER' ? d.title : DOC_TYPE_LABELS[d.docType]} · {daysText(d)}
                    </Badge>
                  </li>
                ))}
              </ul>
            )}
      </section>

      <Section id="doc-list" title="Danh sách giấy tờ" actions={<>
        <select aria-label="Lọc theo xe" className={nativeSelect} value={vehicleId} onChange={(e) => setVehicleId(e.target.value)}>
          <option value="">Tất cả xe</option>
          {vehicles.map((v) => <option key={v.id} value={v.id}>{v.licensePlate}</option>)}
        </select>
        <select aria-label="Lọc theo trạng thái" className={nativeSelect} value={status} onChange={(e) => setStatus(e.target.value as DocStatus | '')}>
          <option value="">Mọi trạng thái</option>
          {(Object.keys(DOC_STATUS_LABELS) as DocStatus[]).map((s) => <option key={s} value={s}>{DOC_STATUS_LABELS[s]}</option>)}
        </select>
      </>}>
        <LoadState {...list} onRetry={() => void reload()}
          empty={{ icon: FileCheck2, title: vehicleId || status ? 'Không có giấy tờ phù hợp' : 'Chưa có giấy tờ nào', description: 'Thêm giấy tờ cho từng xe để nhận cảnh báo hết hạn.' }}>
          {(docs) => (
            // Below `sm` each row is a small two-column block, so every action stays on screen; the explicit
            // roles keep the table meaning that display:grid removes. `relative` holds the sr-only heading text
            // inside this scroll box: it is absolutely positioned and used to widen the whole page.
            <div className="relative overflow-x-auto">
              <table role="table" className="block w-full text-sm sm:table">
                <thead role="rowgroup" className="sr-only bg-muted/40 text-left sm:not-sr-only sm:table-header-group text-xs text-muted-foreground">
                  <tr role="row">
                    <th role="columnheader" scope="col" className="px-5 py-2 font-medium">Xe</th>
                    <th role="columnheader" scope="col" className="px-3 py-2 font-medium">Loại</th>
                    <th role="columnheader" scope="col" className="hidden px-3 py-2 font-medium md:table-cell">Số / nơi cấp</th>
                    <th role="columnheader" scope="col" className="px-3 py-2 font-medium">Hết hạn</th>
                    <th role="columnheader" scope="col" className="px-3 py-2 font-medium">Trạng thái</th>
                    <th role="columnheader" scope="col" className="px-5 py-2 text-right font-medium"><span className="sr-only">Thao tác</span></th>
                  </tr>
                </thead>
                <tbody role="rowgroup" className="block divide-y sm:table-row-group">
                  {docs.map((d) => (
                    <tr role="row" key={d.id} className="grid grid-cols-[minmax(6rem,1fr)_fit-content(11rem)] items-start gap-x-4 gap-y-2 px-5 py-4 sm:table-row">
                      <td role="cell" className="font-mono text-xs sm:px-5 sm:py-3">{d.vehiclePlate}</td>
                      <td role="cell" className="max-w-[11rem] break-words text-right sm:max-w-none sm:px-3 sm:py-3 sm:text-left">{d.docType === 'OTHER' ? d.title : DOC_TYPE_LABELS[d.docType]}</td>
                      <td role="cell" className="hidden px-3 py-3 text-muted-foreground md:table-cell">{[d.documentNumber, d.issuer].filter(Boolean).join(' · ') || '—'}</td>
                      <td role="cell" className="sm:px-3 sm:py-3">
                        <span className="tabular-nums">{fmtDate(d.expiresOn)}</span>
                        <span className="block text-xs text-muted-foreground">{daysText(d)}</span>
                      </td>
                      <td role="cell" className="max-w-[11rem] text-right sm:max-w-none sm:px-3 sm:py-3 sm:text-left">
                        <div className="flex flex-wrap justify-end gap-1 sm:justify-start">
                          <Badge variant={STATUS_TONE[d.status]}>{DOC_STATUS_LABELS[d.status]}</Badge>
                          {d.alert && <Badge variant={ALERT_TONE[d.alert]}>{ALERT_LABELS[d.alert]}</Badge>}
                        </div>
                        {d.verifiedByName && <span className="mt-1 block text-xs text-muted-foreground">Xác minh: {d.verifiedByName}</span>}
                      </td>
                      <td role="cell" className="col-span-2 sm:px-5 sm:py-3">
                        <div className="flex justify-end gap-1">
                          {isAdmin && d.status === 'PENDING_VERIFICATION' && (
                            <Button size="sm" variant="outline" className="h-8" isLoading={busyId === d.id} onClick={() => void verify(d)}>Xác minh</Button>
                          )}
                          <Button size="sm" variant="ghost" className="h-8" onClick={() => setEditing(d)} aria-label={`Sửa giấy tờ ${d.vehiclePlate}`}>Sửa</Button>
                          <Button size="icon" variant="ghost" className="h-8 w-8" onClick={() => setHistoryOf(d)} aria-label={`Lịch sử giấy tờ ${d.vehiclePlate}`}>
                            <History className="h-4 w-4" />
                          </Button>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </LoadState>
      </Section>

      <DocumentDialog doc={editing} vehicles={vehicles} onClose={() => setEditing(null)}
        onSaved={(msg) => { setEditing(null); toast('success', msg); void refreshAll(); }} />
      <HistoryDialog doc={historyOf} onClose={() => setHistoryOf(null)} />
    </div>
  );
};

const DocumentDialog: React.FC<{ doc: VehicleDocument | 'new' | null; vehicles: Vehicle[]; onClose: () => void; onSaved: (msg: string) => void }> = ({ doc, vehicles, onClose, onSaved }) => {
  const [form, setForm] = useState<DocumentInput>(EMPTY);
  const [touched, setTouched] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const isNew = doc === 'new';
  useEffect(() => {
    setTouched(false); setError(null);
    if (doc && doc !== 'new') {
      setForm({ vehicleId: doc.vehicleId, docType: doc.docType, title: doc.title ?? '', documentNumber: doc.documentNumber ?? '',
        issuer: doc.issuer ?? '', issuedOn: doc.issuedOn ?? '', expiresOn: doc.expiresOn ?? '', note: doc.note ?? '' });
    } else setForm(EMPTY);
  }, [doc]);
  const errors = validateDocument(form);
  const set = (k: keyof DocumentInput) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => setForm((f) => ({ ...f, [k]: e.target.value }));

  const save = async () => {
    setTouched(true);
    if (Object.keys(errors).length || !doc) return;
    setSaving(true); setError(null);
    try {
      if (isNew) {
        await vehicleDocumentService.create(form);
        onSaved('Đã thêm giấy tờ, chờ xác minh.');
      } else {
        const updated = await vehicleDocumentService.update(doc.id, { ...form, title: form.docType === 'OTHER' ? form.title : undefined });
        onSaved(doc.status !== 'PENDING_VERIFICATION' && updated.status === 'PENDING_VERIFICATION'
          ? 'Đã lưu. Giấy tờ cần được xác minh lại.' : 'Đã lưu giấy tờ.');
      }
    } catch (err: unknown) {
      setError(getErrorMessage(err, 'Không lưu được giấy tờ.'));
    } finally { setSaving(false); }
  };

  return (
    <Dialog open={doc !== null} onOpenChange={(o) => { if (!o) onClose(); }}>
      <DialogContent className="max-h-[90vh] overflow-y-auto sm:max-w-lg">
        <DialogHeader>
          <DialogTitle>{isNew ? 'Thêm giấy tờ xe' : 'Sửa giấy tờ'}</DialogTitle>
          <DialogDescription>Đổi số, nơi cấp hoặc ngày của giấy tờ đã xác minh thì phải xác minh lại. Chưa hỗ trợ tải tệp lên.</DialogDescription>
        </DialogHeader>
        <form id="doc-form" className="space-y-4" noValidate onSubmit={(e) => { e.preventDefault(); void save(); }}>
          {error && <FormAlert tone="error">{error}</FormAlert>}
          <div className="grid gap-3 sm:grid-cols-2">
            <FormField id="doc-vehicle" label="Xe" required error={touched ? errors.vehicleId : undefined}>
              {({ error: _e, ...c }) => (
                <select {...c} className={`${nativeSelect} w-full`} value={form.vehicleId} onChange={set('vehicleId')} disabled={!isNew}>
                  <option value="">Chọn xe</option>
                  {vehicles.map((v) => <option key={v.id} value={v.id}>{v.licensePlate}</option>)}
                </select>
              )}
            </FormField>
            <FormField id="doc-type" label="Loại" required>
              {({ error: _e, ...c }) => (
                <select {...c} className={`${nativeSelect} w-full`} value={form.docType} onChange={set('docType')} disabled={!isNew}>
                  {TYPES.map((t) => <option key={t} value={t}>{DOC_TYPE_LABELS[t]}</option>)}
                </select>
              )}
            </FormField>
          </div>
          {form.docType === 'OTHER' && (
            <FormField id="doc-title" label="Tên giấy tờ" required error={touched ? errors.title : undefined}>
              {({ error: _e, ...c }) => <Input {...c} value={form.title} onChange={set('title')} />}
            </FormField>
          )}
          <div className="grid gap-3 sm:grid-cols-2">
            <FormField id="doc-number" label="Số giấy tờ">
              {({ error: _e, ...c }) => <Input {...c} value={form.documentNumber} onChange={set('documentNumber')} />}
            </FormField>
            <FormField id="doc-issuer" label="Nơi cấp">
              {({ error: _e, ...c }) => <Input {...c} value={form.issuer} onChange={set('issuer')} />}
            </FormField>
            <FormField id="doc-issued" label="Ngày cấp">
              {({ error: _e, ...c }) => <Input {...c} type="date" value={form.issuedOn} onChange={set('issuedOn')} />}
            </FormField>
            <FormField id="doc-expires" label="Ngày hết hạn" hint="Trống = không có hạn" error={touched ? errors.expiresOn : undefined}>
              {({ error: _e, ...c }) => <Input {...c} type="date" value={form.expiresOn} onChange={set('expiresOn')} />}
            </FormField>
          </div>
          <FormField id="doc-note" label="Ghi chú">
            {({ error: _e, ...c }) => <Textarea {...c} rows={2} value={form.note} onChange={set('note')} />}
          </FormField>
        </form>
        <DialogFooter>
          <Button variant="outline" onClick={onClose}>Huỷ</Button>
          <Button type="submit" form="doc-form" isLoading={saving}>Lưu</Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
};

const ACTION_LABELS: Record<string, string> = {
  'vehicle_document.create': 'Tạo', 'vehicle_document.update': 'Cập nhật', 'vehicle_document.verify': 'Xác minh',
};

const HistoryDialog: React.FC<{ doc: VehicleDocument | null; onClose: () => void }> = ({ doc, onClose }) => {
  const [items, setItems] = useState<DocumentHistoryEntry[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const load = React.useCallback(() => {
    if (!doc) return;
    setItems(null); setError(null);
    vehicleDocumentService.history(doc.id).then(setItems).catch((err: unknown) => setError(getErrorMessage(err, 'Không tải được lịch sử.')));
  }, [doc]);
  useEffect(() => { load(); }, [load]);
  return (
    <Dialog open={doc !== null} onOpenChange={(o) => { if (!o) onClose(); }}>
      <DialogContent className="max-h-[85vh] overflow-y-auto sm:max-w-lg">
        <DialogHeader>
          <DialogTitle>Lịch sử giấy tờ {doc?.vehiclePlate}</DialogTitle>
          <DialogDescription>Mỗi lần tạo, cập nhật, xác minh: người làm và thời điểm.</DialogDescription>
        </DialogHeader>
        <LoadState items={items} loading={items === null && !error} error={error} onRetry={load} empty={{ title: 'Chưa có lịch sử' }}>
          {(entries) => (
            <ol className="space-y-3">
              {entries.map((h, i) => {
                const before = (h.changes?.before ?? {}) as Record<string, unknown>;
                const after = (h.changes?.after ?? {}) as Record<string, unknown>;
                const changed = Object.keys(after).filter((k) => !['verified_by', 'verified_at'].includes(k) && JSON.stringify(before[k]) !== JSON.stringify(after[k]) && h.action === 'vehicle_document.update');
                return (
                  <li key={i} className="rounded-lg border p-3 text-sm">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-medium">{ACTION_LABELS[h.action] ?? h.action}</span>
                      {h.changes?.verification_cleared === true && <Badge variant="warning">Cần xác minh lại</Badge>}
                      <span className="ml-auto text-xs text-muted-foreground">{new Date(h.occurredAt).toLocaleString('vi-VN')}</span>
                    </div>
                    <p className="text-xs text-muted-foreground">{h.actorName ?? 'Không rõ'}{h.actorRole ? ` · ${h.actorRole}` : ''}</p>
                    {changed.length > 0 && (
                      <ul className="mt-1 text-xs">
                        {changed.map((k) => <li key={k}><span className="text-muted-foreground">{k}:</span> {String(before[k] ?? '—')} → {String(after[k] ?? '—')}</li>)}
                      </ul>
                    )}
                  </li>
                );
              })}
            </ol>
          )}
        </LoadState>
        <DialogFooter><Button variant="outline" onClick={onClose}>Đóng</Button></DialogFooter>
      </DialogContent>
    </Dialog>
  );
};
