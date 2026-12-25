import React, { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Button } from '@/components/ui/button';
import { ErrorState } from '@/components/ui/error-state';
import { FormAlert } from '@/components/ui/form-field';
import { Skeleton } from '@/components/ui/skeleton';
import { useToast } from '@/components/ui/toast';
import { ApiError, getErrorMessage } from '@/lib/api-client';
import { DriverProfileForm, ProfileStatusBadge, driverErrors } from '@/components/domain/profile-forms';
import { profileService, type DriverContent, type Profile } from '@/services/profiles';

/* The driver's own public profile (SM-D2): edit, then send for ADMIN review.
 * The approved version stays public while a change waits for review. */

const EMPTY: DriverContent = { displayName: '', bio: '', yearsExperience: null, languages: [] };

export const DriverProfilePage: React.FC = () => {
  const { toast } = useToast();
  const [profile, setProfile] = useState<Profile<DriverContent> | null>(null);
  const [draft, setDraft] = useState<DriverContent>(EMPTY);
  const [state, setState] = useState<'loading' | 'ready' | 'error'>('loading');
  const [loadError, setLoadError] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  const load = useCallback(async () => {
    setState('loading');
    try {
      const p = await profileService.myProfile();
      setProfile(p); setDraft(p.content); setState('ready');
    } catch (err: unknown) {
      // No profile yet: start from an empty form. Matched on the stable code (the message is
      // Vietnamese since the 404 envelope), or on the unchanged English detail of an older API.
      // DRIVER_PROFILE_NOT_FOUND (account not linked to a driver) stays an error.
      if (err instanceof ApiError && err.status === 404
          && (err.code === 'PROFILE_NOT_FOUND' || /not created/i.test(String(err.details ?? '')))) {
        setProfile(null); setDraft(EMPTY); setState('ready');
      } else {
        setLoadError(getErrorMessage(err, 'Không tải được hồ sơ.')); setState('error');
      }
    }
  }, []);
  useEffect(() => { void load(); }, [load]);

  const invalid = Object.keys(driverErrors(draft)).length > 0;
  const save = async (submit: boolean) => {
    setSaving(true); setError(null);
    try {
      let p = await profileService.saveMyProfile(draft);
      if (submit && (p.status === 'DRAFT' || p.status === 'REJECTED')) p = await profileService.submitMyProfile();
      setProfile(p); setDraft(p.content);
      toast('success', p.status === 'PENDING_REVIEW' ? 'Đã gửi, chờ quản trị viên duyệt.' : 'Đã lưu bản nháp.');
    } catch (err: unknown) {
      setError(getErrorMessage(err, 'Không lưu được hồ sơ.'));
    } finally { setSaving(false); }
  };

  if (state === 'loading') return <div className="space-y-3" role="status" aria-label="Đang tải"><Skeleton className="h-6 w-40" /><Skeleton className="h-40 w-full" /></div>;
  if (state === 'error') return <ErrorState message={loadError ?? ''} onRetry={() => void load()} />;

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-2">
        <h1 className="text-lg font-semibold">Hồ sơ công khai của tôi</h1>
        <ProfileStatusBadge status={profile?.status ?? null} />
        <Button asChild size="sm" variant="outline" className="ml-auto"><Link to="/driver/blog">Bài viết Journal</Link></Button>
      </div>
      {profile?.status === 'REJECTED' && profile.reviewNote && <FormAlert tone="error">Bị từ chối: {profile.reviewNote}</FormAlert>}
      {profile?.status === 'APPROVED' && <FormAlert tone="info">Hồ sơ đang công khai. Sửa nội dung sẽ gửi duyệt lại; khách vẫn thấy bản đã duyệt tới khi bản mới được duyệt.</FormAlert>}
      {error && <FormAlert tone="error">{error}</FormAlert>}
      <div className="rounded-xl border bg-card p-4"><DriverProfileForm value={draft} onChange={setDraft} /></div>
      <div className="flex flex-col gap-2 sm:flex-row">
        <Button className="h-11 flex-1" variant="outline" isLoading={saving} disabled={invalid} onClick={() => void save(false)}>Lưu nháp</Button>
        <Button className="h-11 flex-1" isLoading={saving} disabled={invalid || !draft.displayName?.trim()} onClick={() => void save(true)}>Lưu và gửi duyệt</Button>
      </div>
    </div>
  );
};
