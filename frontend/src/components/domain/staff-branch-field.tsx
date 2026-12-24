import React, { useEffect, useState } from 'react';
import { Button } from '@/components/ui/button';
import { Select } from '@/components/ui/select';
import { getErrorMessage } from '@/lib/api-client';
import { organizationService, type Branch } from '@/services/organization';
import { userService, type ManagedUser } from '@/services/users';

// SM-A2: ADMIN assigns a STAFF account to one branch. The backend decides
// (ADMIN only, STAFF accounts only, active branch of the same company); this
// control only offers the choice and shows the server's answer.
export const StaffBranchField: React.FC<{
  user: ManagedUser;
  onSaved: (user: ManagedUser) => void;
}> = ({ user, onSaved }) => {
  const [branches, setBranches] = useState<Branch[] | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [value, setValue] = useState(user.branchId ?? '');
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => { setValue(user.branchId ?? ''); setError(null); }, [user.id, user.branchId]);
  useEffect(() => {
    let alive = true;
    organizationService.listBranches({ isActive: true })
      .then(r => { if (alive) setBranches(r.items); })
      .catch(err => { if (alive) setLoadError(getErrorMessage(err, 'Không tải được danh sách chi nhánh')); });
    return () => { alive = false; };
  }, []);

  const save = async () => {
    setSaving(true);
    setError(null);
    try {
      onSaved(await userService.setBranch(user.id, value || null));
    } catch (err) {
      setError(getErrorMessage(err, 'Không lưu được chi nhánh'));
    } finally {
      setSaving(false);
    }
  };

  if (loadError) return <p role="alert" className="text-sm text-destructive">{loadError}</p>;
  if (!branches) return <p className="text-sm text-muted-foreground">Đang tải chi nhánh…</p>;
  const current = branches.find(b => b.id === user.branchId);
  const changed = value !== (user.branchId ?? '');

  return (
    <div className="space-y-2">
      <label htmlFor={`branch-${user.id}`} className="text-sm font-medium">Chi nhánh phụ trách</label>
      <div className="flex flex-col gap-2 sm:flex-row">
        <Select id={`branch-${user.id}`} value={value} onChange={e => setValue(e.target.value)} disabled={saving}>
          <option value="">Chưa phân công</option>
          {user.branchId && !current && <option value={user.branchId}>Chi nhánh đã ngừng hoạt động</option>}
          {branches.map(b => <option key={b.id} value={b.id}>{b.code} · {b.name}</option>)}
        </Select>
        <Button onClick={() => void save()} disabled={!changed || saving} isLoading={saving}>Lưu</Button>
      </div>
      {!value && !changed && (
        <p className="text-sm text-muted-foreground">Nhân viên chưa có chi nhánh không truy cập được dữ liệu theo chi nhánh (tuyến, điểm dừng, chuyến đi chung).</p>
      )}
      {error && <p role="alert" className="text-sm text-destructive">{error}</p>}
    </div>
  );
};
