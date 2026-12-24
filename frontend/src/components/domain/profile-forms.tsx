import React from 'react';
import { Badge } from '@/components/ui/badge';
import { Input } from '@/components/ui/input';
import { Textarea } from '@/components/ui/textarea';
import { FormField } from '@/components/ui/form-field';
import {
  PROFILE_STATUS_LABELS, hasContactData,
  type DriverContent, type ProfileStatus, type VehicleContent,
} from '@/services/profiles';

/* Public profile forms (SM-D2). What is typed here becomes public only after
 * ADMIN approval; phone numbers and e-mail addresses are refused. */

const STATUS_TONE: Record<ProfileStatus, 'secondary' | 'warning' | 'success' | 'danger'> = {
  DRAFT: 'secondary', PENDING_REVIEW: 'warning', APPROVED: 'success', REJECTED: 'danger',
};
export const ProfileStatusBadge = ({ status }: { status: ProfileStatus | null }) =>
  status ? <Badge variant={STATUS_TONE[status]}>{PROFILE_STATUS_LABELS[status]}</Badge> : <Badge variant="outline">Chưa có hồ sơ</Badge>;

const CONTACT_MSG = 'Không ghi số điện thoại hoặc email trong nội dung công khai.';
const listToText = (v: string[]) => v.join(', ');
const textToList = (v: string) => v.split(',').map((x) => x.trim()).filter(Boolean);

export const vehicleErrors = (c: VehicleContent) => {
  const e: Partial<Record<keyof VehicleContent, string>> = {};
  if ((c.headline ?? '').length > 120) e.headline = 'Tối đa 120 ký tự.';
  if (hasContactData(c.headline)) e.headline = CONTACT_MSG;
  if (hasContactData(c.description)) e.description = CONTACT_MSG;
  if (c.amenities.length > 20) e.amenities = 'Tối đa 20 tiện ích.';
  else if (c.amenities.some((a) => a.length > 60 || hasContactData(a))) e.amenities = 'Mỗi tiện ích tối đa 60 ký tự, không chứa số liên hệ.';
  return e;
};

export const driverErrors = (c: DriverContent) => {
  const e: Partial<Record<keyof DriverContent, string>> = {};
  if ((c.displayName ?? '').length > 80) e.displayName = 'Tối đa 80 ký tự.';
  if (hasContactData(c.displayName)) e.displayName = CONTACT_MSG;
  if (hasContactData(c.bio)) e.bio = CONTACT_MSG;
  if (c.yearsExperience != null && (c.yearsExperience < 0 || c.yearsExperience > 60)) e.yearsExperience = 'Từ 0 đến 60 năm.';
  if (c.languages.length > 10) e.languages = 'Tối đa 10 ngôn ngữ.';
  return e;
};

export const VehicleProfileForm: React.FC<{ value: VehicleContent; onChange: (v: VehicleContent) => void; idPrefix?: string }> = ({ value, onChange, idPrefix = 'vp' }) => {
  const e = vehicleErrors(value);
  const [amenities, setAmenities] = React.useState(listToText(value.amenities));
  React.useEffect(() => { setAmenities(listToText(value.amenities)); }, [value.amenities]);
  return (
    <div className="space-y-4">
      <FormField id={`${idPrefix}-headline`} label="Tiêu đề hiển thị" required hint="Ví dụ: Limousine 9 chỗ ghế da" error={e.headline}>
        {({ error: _e, ...c }) => <Input {...c} value={value.headline ?? ''} onChange={(ev) => onChange({ ...value, headline: ev.target.value })} />}
      </FormField>
      <FormField id={`${idPrefix}-description`} label="Mô tả" error={e.description}>
        {({ error: _e, ...c }) => <Textarea {...c} rows={4} value={value.description ?? ''} onChange={(ev) => onChange({ ...value, description: ev.target.value })} />}
      </FormField>
      <FormField id={`${idPrefix}-amenities`} label="Tiện ích" hint="Cách nhau bằng dấu phẩy" error={e.amenities}>
        {({ error: _e, ...c }) => <Input {...c} value={amenities} onChange={(ev) => setAmenities(ev.target.value)}
          onBlur={() => onChange({ ...value, amenities: textToList(amenities) })} />}
      </FormField>
      <p className="text-xs text-muted-foreground">Biển số, giấy tờ và ảnh không được công khai qua hồ sơ này. Chưa hỗ trợ tải ảnh (chờ duyệt nơi lưu tệp).</p>
    </div>
  );
};

export const DriverProfileForm: React.FC<{ value: DriverContent; onChange: (v: DriverContent) => void; idPrefix?: string }> = ({ value, onChange, idPrefix = 'dp' }) => {
  const e = driverErrors(value);
  const [languages, setLanguages] = React.useState(listToText(value.languages));
  React.useEffect(() => { setLanguages(listToText(value.languages)); }, [value.languages]);
  return (
    <div className="space-y-4">
      <FormField id={`${idPrefix}-name`} label="Tên hiển thị" required hint="Tên khách sẽ thấy, ví dụ: Anh Minh" error={e.displayName}>
        {({ error: _e, ...c }) => <Input {...c} value={value.displayName ?? ''} onChange={(ev) => onChange({ ...value, displayName: ev.target.value })} />}
      </FormField>
      <FormField id={`${idPrefix}-bio`} label="Giới thiệu" error={e.bio}>
        {({ error: _e, ...c }) => <Textarea {...c} rows={4} value={value.bio ?? ''} onChange={(ev) => onChange({ ...value, bio: ev.target.value })} />}
      </FormField>
      <div className="grid gap-3 sm:grid-cols-2">
        <FormField id={`${idPrefix}-years`} label="Số năm kinh nghiệm" error={e.yearsExperience}>
          {({ error: _e, ...c }) => <Input {...c} inputMode="numeric" value={value.yearsExperience ?? ''}
            onChange={(ev) => { const d = ev.target.value.replace(/\D/g, ''); onChange({ ...value, yearsExperience: d ? Number(d) : null }); }} />}
        </FormField>
        <FormField id={`${idPrefix}-languages`} label="Ngôn ngữ" hint="Cách nhau bằng dấu phẩy" error={e.languages}>
          {({ error: _e, ...c }) => <Input {...c} value={languages} onChange={(ev) => setLanguages(ev.target.value)}
            onBlur={() => onChange({ ...value, languages: textToList(languages) })} />}
        </FormField>
      </div>
      <p className="text-xs text-muted-foreground">Số điện thoại, email, số GPLX không bao giờ được công khai.</p>
    </div>
  );
};
