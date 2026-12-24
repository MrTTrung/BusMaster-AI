import React, { useEffect, useMemo, useState } from 'react';
import { BadgeCheck, Bus, UserRound } from 'lucide-react';
import { PageHeader } from '@/components/layout/PageHeader';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { FormAlert } from '@/components/ui/form-field';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from '@/components/ui/dialog';
import { useToast } from '@/components/ui/toast';
import { useAuth } from '@/context/AuthContext';
import { getErrorMessage } from '@/lib/api-client';
import { LoadState, Section, nativeSelect, useList } from '@/components/domain/ride-parts';
import { DriverProfileForm, ProfileStatusBadge, VehicleProfileForm, driverErrors, vehicleErrors } from '@/components/domain/profile-forms';
import { vehicleService } from '@/services/vehicles';
import { driverService } from '@/services/drivers';
import {
  profileService, type DriverContent, type Profile, type ProfileKind, type ProfileStatus, type VehicleContent,
} from '@/services/profiles';

/*
 * Public profiles of vehicles and drivers (SM-D2). Staff prepare and submit;
 * only ADMIN approves or rejects. The public sees the approved version only,
 * and an approved profile that is edited goes back to review.
 */

const EMPTY_VEHICLE: VehicleContent = { headline: '', description: '', amenities: [] };
const EMPTY_DRIVER: DriverContent = { displayName: '', bio: '', yearsExperience: null, languages: [] };

type Row<C> = { subjectId: string; label: string; sub: string; profile: Profile<C> | null };

export const ProfilesPage: React.FC = () => {
  const { user } = useAuth();
  const isAdmin = user?.role?.toUpperCase() === 'ADMIN';
  return (
    <div className="space-y-6">
      <PageHeader title="Hồ sơ công khai" breadcrumb={[{ label: 'Tài nguyên' }]}
        description="Hồ sơ xe và tài xế hiển thị cho khách sau khi quản trị viên duyệt. Sửa hồ sơ đã duyệt sẽ phải duyệt lại." />
      <Tabs defaultValue="vehicles">
        <TabsList>
          <TabsTrigger value="vehicles">Xe</TabsTrigger>
          <TabsTrigger value="drivers">Tài xế</TabsTrigger>
        </TabsList>
        <TabsContent value="vehicles" className="mt-4"><VehiclesTab isAdmin={isAdmin} /></TabsContent>
        <TabsContent value="drivers" className="mt-4"><DriversTab isAdmin={isAdmin} /></TabsContent>
      </Tabs>
    </div>
  );
};

const VehiclesTab: React.FC<{ isAdmin: boolean }> = ({ isAdmin }) => (
  <ProfileTab<VehicleContent>
    kind="vehicles" isAdmin={isAdmin} icon={Bus} empty={EMPTY_VEHICLE}
    load={async () => {
      const [vehicles, profiles] = await Promise.all([vehicleService.getVehicles({ limit: 500 }), profileService.listVehicles()]);
      const byId = new Map(profiles.map((p) => [p.subjectId, p]));
      return vehicles.items.map((v) => ({ subjectId: v.id, label: v.licensePlate, sub: `${v.vehicleType} · ${v.seatCapacity} chỗ`, profile: byId.get(v.id) ?? null }));
    }}
    save={(id, c) => profileService.saveVehicle(id, c)}
    title={(c) => c.headline}
    invalid={(c) => Object.keys(vehicleErrors(c)).length > 0}
    Form={VehicleProfileForm}
  />
);

const DriversTab: React.FC<{ isAdmin: boolean }> = ({ isAdmin }) => (
  <ProfileTab<DriverContent>
    kind="drivers" isAdmin={isAdmin} icon={UserRound} empty={EMPTY_DRIVER}
    load={async () => {
      const [drivers, profiles] = await Promise.all([driverService.getDrivers({ limit: 500 }), profileService.listDrivers()]);
      const byId = new Map(profiles.map((p) => [p.subjectId, p]));
      return drivers.items.map((d) => ({ subjectId: d.id, label: d.fullName || d.licenseNumber, sub: d.status, profile: byId.get(d.id) ?? null }));
    }}
    save={(id, c) => profileService.saveDriver(id, c)}
    title={(c) => c.displayName}
    invalid={(c) => Object.keys(driverErrors(c)).length > 0}
    Form={DriverProfileForm}
  />
);

interface TabProps<C> {
  kind: ProfileKind; isAdmin: boolean; icon: React.ComponentType<{ className?: string }>; empty: C;
  load: () => Promise<Row<C>[]>; save: (id: string, c: C) => Promise<Profile<C>>;
  title: (c: C) => string | null; invalid: (c: C) => boolean;
  Form: React.FC<{ value: C; onChange: (v: C) => void; idPrefix?: string }>;
}

function ProfileTab<C>({ kind, isAdmin, icon, empty, load, save, title, invalid, Form }: TabProps<C>) {
  const { toast } = useToast();
  const [filter, setFilter] = useState<ProfileStatus | 'NONE' | ''>(isAdmin ? 'PENDING_REVIEW' : '');
  const list = useList(load, 'Không tải được hồ sơ.');
  const { reload } = list;
  useEffect(() => { void reload(); }, [reload]);
  const rows = useMemo(() => (list.items ?? []).filter((r) => !filter || (filter === 'NONE' ? !r.profile : r.profile?.status === filter)), [list.items, filter]);

  const [editing, setEditing] = useState<Row<C> | null>(null);
  const [draft, setDraft] = useState<C>(empty);
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [busy, setBusy] = useState<string | null>(null);
  const [rejecting, setRejecting] = useState<Row<C> | null>(null);
  const [reason, setReason] = useState('');

  const open = (row: Row<C>) => { setEditing(row); setError(null); setDraft(row.profile?.content ?? empty); };
  const doSave = async (thenSubmit: boolean) => {
    if (!editing) return;
    setSaving(true); setError(null);
    try {
      const saved = await save(editing.subjectId, draft);
      if (thenSubmit && (saved.status === 'DRAFT' || saved.status === 'REJECTED')) await profileService.action(kind, editing.subjectId, 'submit');
      toast('success', saved.status === 'PENDING_REVIEW' || thenSubmit ? 'Đã lưu, hồ sơ chờ duyệt.' : 'Đã lưu bản nháp.');
      setEditing(null);
      await reload();
    } catch (err: unknown) {
      setError(getErrorMessage(err, 'Không lưu được hồ sơ.'));
    } finally { setSaving(false); }
  };
  const act = async (row: Row<C>, action: 'submit' | 'approve' | 'reject', why?: string) => {
    setBusy(`${row.subjectId}-${action}`);
    try {
      await profileService.action(kind, row.subjectId, action, why);
      toast('success', action === 'approve' ? 'Đã duyệt, hồ sơ được công khai.' : action === 'reject' ? 'Đã từ chối hồ sơ.' : 'Đã gửi duyệt.');
      setRejecting(null); setReason('');
      await reload();
    } catch (err: unknown) {
      toast('error', getErrorMessage(err, 'Thao tác không thành công.'));
    } finally { setBusy(null); }
  };

  return (
    <Section id={`profiles-${kind}`} title={kind === 'vehicles' ? 'Hồ sơ xe' : 'Hồ sơ tài xế'} actions={
      <select aria-label="Lọc trạng thái hồ sơ" className={nativeSelect} value={filter} onChange={(e) => setFilter(e.target.value as typeof filter)}>
        <option value="">Tất cả</option>
        <option value="PENDING_REVIEW">Chờ duyệt</option>
        <option value="APPROVED">Đã duyệt</option>
        <option value="DRAFT">Bản nháp</option>
        <option value="REJECTED">Bị từ chối</option>
        <option value="NONE">Chưa có hồ sơ</option>
      </select>
    }>
      <LoadState items={list.items ? rows : null} loading={list.loading} error={list.error} onRetry={() => void reload()}
        empty={{ icon, title: filter ? 'Không có hồ sơ phù hợp' : 'Chưa có dữ liệu', description: filter === 'PENDING_REVIEW' ? 'Không có hồ sơ nào chờ duyệt.' : undefined }}>
        {(items) => (
          <ul className="divide-y">
            {items.map((r) => {
              const p = r.profile;
              return (
                <li key={r.subjectId} className="flex flex-col gap-2 px-5 py-3 md:flex-row md:items-center">
                  <div className="min-w-0 flex-1">
                    <p className="font-medium">{r.label} <span className="ml-1 text-xs font-normal text-muted-foreground">{r.sub}</span></p>
                    <p className="truncate text-xs text-muted-foreground">
                      {p ? (title(p.content) || 'Chưa có tiêu đề') : 'Chưa tạo hồ sơ'}
                      {p?.published && p.hasUnpublishedChanges ? ` · đang công khai: “${title(p.published) ?? ''}”` : ''}
                      {p?.status === 'REJECTED' && p.reviewNote ? ` · lý do: ${p.reviewNote}` : ''}
                    </p>
                  </div>
                  <ProfileStatusBadge status={p?.status ?? null} />
                  <div className="flex flex-wrap gap-2">
                    <Button size="sm" variant="outline" className="h-8" onClick={() => open(r)}>{p ? 'Sửa' : 'Tạo hồ sơ'}</Button>
                    {p && (p.status === 'DRAFT' || p.status === 'REJECTED') && (
                      <Button size="sm" variant="ghost" className="h-8" isLoading={busy === `${r.subjectId}-submit`} onClick={() => void act(r, 'submit')}>Gửi duyệt</Button>
                    )}
                    {isAdmin && p?.status === 'PENDING_REVIEW' && (<>
                      <Button size="sm" className="h-8" isLoading={busy === `${r.subjectId}-approve`} onClick={() => void act(r, 'approve')}>
                        <BadgeCheck className="mr-1 h-4 w-4" />Duyệt
                      </Button>
                      <Button size="sm" variant="ghost" className="h-8" onClick={() => { setRejecting(r); setReason(''); }}>Từ chối</Button>
                    </>)}
                  </div>
                </li>
              );
            })}
          </ul>
        )}
      </LoadState>

      <Dialog open={editing !== null} onOpenChange={(o) => { if (!o) setEditing(null); }}>
        <DialogContent className="max-h-[90vh] overflow-y-auto sm:max-w-lg">
          <DialogHeader>
            <DialogTitle>Hồ sơ {editing?.label}</DialogTitle>
            <DialogDescription>
              {editing?.profile?.status === 'APPROVED' ? 'Hồ sơ đang công khai. Lưu thay đổi sẽ gửi duyệt lại; bản đã duyệt vẫn hiển thị tới khi bản mới được duyệt.' : 'Nội dung chỉ công khai sau khi quản trị viên duyệt.'}
            </DialogDescription>
          </DialogHeader>
          {error && <FormAlert tone="error">{error}</FormAlert>}
          <Form value={draft} onChange={setDraft} idPrefix={kind} />
          <DialogFooter className="gap-2">
            <Button variant="outline" onClick={() => setEditing(null)}>Huỷ</Button>
            <Button variant="outline" isLoading={saving} disabled={invalid(draft)} onClick={() => void doSave(false)}>Lưu</Button>
            <Button isLoading={saving} disabled={invalid(draft) || !title(draft)?.trim()} onClick={() => void doSave(true)}>Lưu và gửi duyệt</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      <Dialog open={rejecting !== null} onOpenChange={(o) => { if (!o) setRejecting(null); }}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Từ chối hồ sơ {rejecting?.label}</DialogTitle>
            <DialogDescription>Lý do được gửi lại cho người soạn. Bản đã duyệt trước đó (nếu có) vẫn hiển thị.</DialogDescription>
          </DialogHeader>
          <Input aria-label="Lý do từ chối" placeholder="Lý do (≥ 5 ký tự)" value={reason} onChange={(e) => setReason(e.target.value)} />
          <DialogFooter>
            <Button variant="outline" onClick={() => setRejecting(null)}>Huỷ</Button>
            <Button variant="destructive" disabled={reason.trim().length < 5} isLoading={busy?.endsWith('-reject')}
              onClick={() => rejecting && void act(rejecting, 'reject', reason)}>Từ chối</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </Section>
  );
}
