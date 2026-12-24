import React, { useEffect, useState } from 'react';
import { MapPin } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from '@/components/ui/dialog';
import { FormAlert, FormField } from '@/components/ui/form-field';
import { useToast } from '@/components/ui/toast';
import { getErrorMessage } from '@/lib/api-client';
import { LoadState, Section, StopStatusBadge, nativeSelect, useList } from '@/components/domain/ride-parts';
import { CODE_PATTERN, mobilityService, type Stop, type StopApprovalBasis, type StopInput, type StopStatus } from '@/services/mobility';
import type { Branch } from '@/services/organization';

/* Stops (SM-B1): STAFF proposes in its branch, ADMIN approves. Only approved
 * stops can be put on a route; the backend enforces it. SM-K-Q1: approving
 * records its basis (authority, reference, optional date and note). */

const NO_BASIS: StopApprovalBasis = { authority: '', reference: '', documentDate: '', note: '' };

const ApproveStopDialog: React.FC<{ stop: Stop | null; onClose: () => void; onApproved: () => Promise<void> }> = ({ stop, onClose, onApproved }) => {
  const { toast } = useToast();
  const [basis, setBasis] = useState<StopApprovalBasis>(NO_BASIS);
  const [touched, setTouched] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  useEffect(() => { setBasis(NO_BASIS); setTouched(false); setError(null); }, [stop]);
  const errors = {
    authority: basis.authority.trim() ? undefined : 'Nhập đơn vị hoặc cơ quan phê duyệt.',
    reference: basis.reference.trim() ? undefined : 'Nhập số văn bản hoặc căn cứ phê duyệt.',
  };
  const submit = async () => {
    setTouched(true);
    if (!stop || errors.authority || errors.reference) return;
    setSaving(true); setError(null);
    try {
      await mobilityService.approveStop(stop.id, basis);
      toast('success', 'Đã duyệt điểm dừng.');
      onClose();
      await onApproved();
    } catch (err: unknown) {
      setError(getErrorMessage(err, 'Không duyệt được điểm dừng.'));
    } finally { setSaving(false); }
  };
  const set = (key: keyof StopApprovalBasis) => (e: React.ChangeEvent<HTMLInputElement>) => setBasis((b) => ({ ...b, [key]: e.target.value }));
  return (
    <Dialog open={stop !== null} onOpenChange={(open) => { if (!open && !saving) onClose(); }}>
      <DialogContent className="max-w-md">
        <DialogHeader>
          <DialogTitle>Duyệt điểm dừng {stop?.code}</DialogTitle>
          <DialogDescription>Ghi căn cứ phê duyệt. Hệ thống tự lưu người duyệt và thời điểm duyệt.</DialogDescription>
        </DialogHeader>
        <form className="space-y-4" noValidate onSubmit={(e) => { e.preventDefault(); void submit(); }}>
          {error && <FormAlert tone="error">{error}</FormAlert>}
          <FormField id="basis-authority" label="Đơn vị / cơ quan phê duyệt" required error={touched ? errors.authority : undefined}>
            {({ error: _e, ...c }) => <Input {...c} maxLength={255} value={basis.authority} onChange={set('authority')} />}
          </FormField>
          <FormField id="basis-reference" label="Số văn bản / căn cứ" required error={touched ? errors.reference : undefined}>
            {({ error: _e, ...c }) => <Input {...c} maxLength={255} value={basis.reference} onChange={set('reference')} />}
          </FormField>
          <FormField id="basis-date" label="Ngày văn bản">
            {({ error: _e, ...c }) => <Input {...c} type="date" value={basis.documentDate} onChange={set('documentDate')} />}
          </FormField>
          <FormField id="basis-note" label="Ghi chú">
            {({ error: _e, ...c }) => <Input {...c} maxLength={1000} value={basis.note} onChange={set('note')} />}
          </FormField>
          <DialogFooter>
            <Button type="button" variant="ghost" onClick={onClose} disabled={saving}>Huỷ</Button>
            <Button type="submit" isLoading={saving}>Duyệt điểm dừng</Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
};

const basisText = (s: Stop) => s.status !== 'APPROVED' ? null
  : s.approvalAuthority ? `Căn cứ: ${s.approvalAuthority} · ${s.approvalReference}${s.approvalDocumentDate ? ` (${s.approvalDocumentDate.split('-').reverse().join('/')})` : ''}`
    : 'Chưa ghi căn cứ phê duyệt (duyệt trước SM-K)';

const EMPTY: StopInput = { code: '', name: '', address: '', lat: '', lng: '', branchId: '' };

const validate = (f: StopInput, needsBranch: boolean) => {
  const e: Partial<Record<keyof StopInput, string>> = {};
  if (!CODE_PATTERN.test(f.code.trim())) e.code = 'Mã gồm chữ, số, "-" hoặc "_", tối đa 50 ký tự.';
  if (!f.name.trim()) e.name = 'Nhập tên điểm dừng.';
  if (!f.address.trim()) e.address = 'Nhập địa chỉ.';
  const lat = f.lat?.trim(); const lng = f.lng?.trim();
  if (Boolean(lat) !== Boolean(lng)) e.lat = 'Nhập cả vĩ độ và kinh độ, hoặc bỏ trống cả hai.';
  else if (lat && (Number.isNaN(Number(lat)) || Math.abs(Number(lat)) > 90)) e.lat = 'Vĩ độ từ -90 đến 90.';
  else if (lng && (Number.isNaN(Number(lng)) || Math.abs(Number(lng)) > 180)) e.lng = 'Kinh độ từ -180 đến 180.';
  if (needsBranch && !f.branchId) e.branchId = 'Chọn chi nhánh.';
  return e;
};

export const StopsTab: React.FC<{ isAdmin: boolean; branches: Branch[] }> = ({ isAdmin, branches }) => {
  const { toast } = useToast();
  const [status, setStatus] = useState<StopStatus | ''>('');
  const list = useList(async () => (await mobilityService.listStops({ status: status || undefined })).items, 'Không tải được điểm dừng.');
  const { reload } = list;
  useEffect(() => { void reload(); }, [reload, status]);

  const [form, setForm] = useState<StopInput>(EMPTY);
  const [touched, setTouched] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [approving, setApproving] = useState<Stop | null>(null);
  const errors = validate(form, isAdmin);
  const branchName = (id: string) => branches.find((b) => b.id === id)?.name ?? '—';

  const create = async () => {
    setTouched(true);
    if (Object.keys(errors).length) return;
    setSaving(true); setFormError(null);
    try {
      await mobilityService.createStop({ ...form, branchId: isAdmin ? form.branchId : undefined });
      toast('success', isAdmin ? 'Đã thêm điểm dừng, chờ duyệt.' : 'Đã gửi điểm dừng, chờ quản trị viên duyệt.');
      setForm(EMPTY); setTouched(false);
      await reload();
    } catch (err: unknown) {
      setFormError(getErrorMessage(err, 'Không thêm được điểm dừng.'));
    } finally { setSaving(false); }
  };

  const deactivate = async (id: string) => {
    setBusyId(id);
    try {
      await mobilityService.deactivateStop(id);
      toast('success', 'Đã ngừng dùng điểm dừng.');
      await reload();
    } catch (err: unknown) {
      toast('error', getErrorMessage(err, 'Không đổi được trạng thái điểm dừng.'));
    } finally { setBusyId(null); }
  };

  const field = (key: keyof StopInput) => ({
    value: form[key] ?? '',
    onChange: (e: React.ChangeEvent<HTMLInputElement>) => setForm((f) => ({ ...f, [key]: e.target.value })),
  });

  return (
    <div className="grid gap-6 xl:grid-cols-[minmax(0,2fr)_minmax(0,1fr)]">
      <Section id="stop-list" title="Điểm dừng" actions={
        <select aria-label="Lọc trạng thái điểm dừng" className={nativeSelect} value={status} onChange={(e) => setStatus(e.target.value as StopStatus | '')}>
          <option value="">Tất cả</option>
          <option value="PENDING_APPROVAL">Chờ duyệt</option>
          <option value="APPROVED">Đã duyệt</option>
          <option value="INACTIVE">Ngừng dùng</option>
        </select>
      }>
        <LoadState {...list} onRetry={() => void reload()}
          empty={{ icon: MapPin, title: status ? 'Không có điểm dừng phù hợp' : 'Chưa có điểm dừng', description: 'Thêm điểm dừng bằng biểu mẫu bên cạnh.' }}>
          {(stops) => (
            <ul className="divide-y">
              {stops.map((s) => (
                <li key={s.id} className="flex flex-col gap-2 px-5 py-3 sm:flex-row sm:items-center">
                  <div className="min-w-0 flex-1">
                    <p className="font-medium">{s.name} <span className="ml-1 font-mono text-xs text-muted-foreground">{s.code}</span></p>
                    <p className="truncate text-xs text-muted-foreground">{s.address}{isAdmin ? ` · ${branchName(s.branchId)}` : ''}</p>
                    {basisText(s) && <p className="text-xs text-muted-foreground">{basisText(s)}</p>}
                  </div>
                  <StopStatusBadge status={s.status} />
                  {isAdmin && (
                    <div className="flex gap-2">
                      {s.status !== 'APPROVED' && (
                        <Button size="sm" variant="outline" className="h-8" isLoading={busyId === s.id} onClick={() => setApproving(s)}
                          aria-label={`Duyệt điểm ${s.code}`}>Duyệt</Button>
                      )}
                      {s.status !== 'INACTIVE' && (
                        <Button size="sm" variant="ghost" className="h-8" isLoading={busyId === s.id} onClick={() => void deactivate(s.id)}
                          aria-label={`Ngừng dùng điểm ${s.code}`}>Ngừng</Button>
                      )}
                    </div>
                  )}
                </li>
              ))}
            </ul>
          )}
        </LoadState>
        <ApproveStopDialog stop={approving} onClose={() => setApproving(null)} onApproved={reload} />
      </Section>

      <section aria-labelledby="stop-form" className="h-fit rounded-xl border bg-card p-5 shadow-xs">
        <h2 id="stop-form" className="text-sm font-semibold">{isAdmin ? 'Thêm điểm dừng' : 'Đề xuất điểm dừng'}</h2>
        <p className="mt-1 text-xs text-muted-foreground">Điểm mới ở trạng thái chờ duyệt; chỉ quản trị viên duyệt.</p>
        <form className="mt-4 space-y-4" noValidate onSubmit={(e) => { e.preventDefault(); void create(); }}>
          {formError && <FormAlert tone="error">{formError}</FormAlert>}
          {isAdmin && (
            <FormField id="stop-branch" label="Chi nhánh" required error={touched ? errors.branchId : undefined}>
              {({ error: _e, ...c }) => (
                <select {...c} className={`${nativeSelect} w-full`} value={form.branchId} onChange={(e) => setForm((f) => ({ ...f, branchId: e.target.value }))}>
                  <option value="">Chọn chi nhánh</option>
                  {branches.filter((b) => b.isActive).map((b) => <option key={b.id} value={b.id}>{b.name}</option>)}
                </select>
              )}
            </FormField>
          )}
          <FormField id="stop-code" label="Mã điểm" required error={touched ? errors.code : undefined}>
            {({ error: _e, ...c }) => <Input {...c} placeholder="Ví dụ: BX-MIENDONG" {...field('code')} />}
          </FormField>
          <FormField id="stop-name" label="Tên điểm" required error={touched ? errors.name : undefined}>
            {({ error: _e, ...c }) => <Input {...c} {...field('name')} />}
          </FormField>
          <FormField id="stop-address" label="Địa chỉ" required error={touched ? errors.address : undefined}>
            {({ error: _e, ...c }) => <Input {...c} {...field('address')} />}
          </FormField>
          <div className="grid grid-cols-2 gap-3">
            <FormField id="stop-lat" label="Vĩ độ" error={touched ? errors.lat : undefined}>
              {({ error: _e, ...c }) => <Input {...c} inputMode="decimal" placeholder="10.8142" {...field('lat')} />}
            </FormField>
            <FormField id="stop-lng" label="Kinh độ" error={touched ? errors.lng : undefined}>
              {({ error: _e, ...c }) => <Input {...c} inputMode="decimal" placeholder="106.7110" {...field('lng')} />}
            </FormField>
          </div>
          <Button type="submit" className="w-full" isLoading={saving}>{isAdmin ? 'Thêm điểm dừng' : 'Gửi đề xuất'}</Button>
        </form>
      </section>
    </div>
  );
};
