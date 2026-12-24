import React, { useEffect, useState } from 'react';
import { MapPin } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { FormAlert, FormField } from '@/components/ui/form-field';
import { useToast } from '@/components/ui/toast';
import { getErrorMessage } from '@/lib/api-client';
import { LoadState, Section, StopStatusBadge, nativeSelect, useList } from '@/components/domain/ride-parts';
import { CODE_PATTERN, mobilityService, type StopInput, type StopStatus } from '@/services/mobility';
import type { Branch } from '@/services/organization';

/* Stops (SM-B1): STAFF proposes in its branch, ADMIN approves. Only approved
 * stops can be put on a route; the backend enforces it. */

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

  const setStopStatus = async (id: string, next: 'APPROVED' | 'INACTIVE') => {
    setBusyId(id);
    try {
      await mobilityService.setStopStatus(id, next);
      toast('success', next === 'APPROVED' ? 'Đã duyệt điểm dừng.' : 'Đã ngừng dùng điểm dừng.');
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
                  </div>
                  <StopStatusBadge status={s.status} />
                  {isAdmin && (
                    <div className="flex gap-2">
                      {s.status !== 'APPROVED' && (
                        <Button size="sm" variant="outline" className="h-8" isLoading={busyId === s.id} onClick={() => void setStopStatus(s.id, 'APPROVED')}
                          aria-label={`Duyệt điểm ${s.code}`}>Duyệt</Button>
                      )}
                      {s.status !== 'INACTIVE' && (
                        <Button size="sm" variant="ghost" className="h-8" isLoading={busyId === s.id} onClick={() => void setStopStatus(s.id, 'INACTIVE')}
                          aria-label={`Ngừng dùng điểm ${s.code}`}>Ngừng</Button>
                      )}
                    </div>
                  )}
                </li>
              ))}
            </ul>
          )}
        </LoadState>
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
