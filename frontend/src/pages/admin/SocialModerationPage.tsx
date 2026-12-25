import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Flag } from 'lucide-react';
import { PageHeader } from '@/components/layout/PageHeader';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from '@/components/ui/dialog';
import { useToast } from '@/components/ui/toast';
import { LoadState, Section, nativeSelect, useList } from '@/components/domain/ride-parts';
import { useAuth } from '@/context/AuthContext';
import { getErrorMessage } from '@/lib/api-client';
import { formatTime } from '@/services/mobility';
import { REPORT_REASON_LABELS, REPORT_STATUS_LABELS, socialService, type CommentReport, type ReportStatus } from '@/services/social';

/* Comment moderation (SOC-A1). STAFF reads the reports of its branch; only
 * ADMIN hides (with a reason, audited), restores or dismisses. */

export const SocialModerationPage: React.FC = () => {
  const { user } = useAuth();
  const isAdmin = user?.role?.toUpperCase() === 'ADMIN';
  const { toast } = useToast();
  const [filter, setFilter] = useState<ReportStatus | ''>('OPEN');
  const list = useList(() => socialService.reports(filter || undefined), 'Không tải được báo cáo.');
  const { reload } = list;
  useEffect(() => { void reload(); }, [reload, filter]);
  const [hiding, setHiding] = useState<CommentReport | null>(null);
  const [reason, setReason] = useState('');
  const [busy, setBusy] = useState<string | null>(null);

  const run = async (r: CommentReport, action: () => Promise<void>, done: string) => {
    setBusy(r.id);
    try {
      await action();
      toast('success', done);
      setHiding(null);
      await reload();
    } catch (err: unknown) {
      toast('error', getErrorMessage(err, 'Thao tác không thành công.'));
    } finally { setBusy(null); }
  };

  return (
    <div className="space-y-6">
      <PageHeader title="Kiểm duyệt bình luận" breadcrumb={[{ label: 'Cộng đồng' }]}
        description="Báo cáo từ người dùng về bình luận trên các chuyến. Quản trị viên quyết định ẩn hoặc bỏ qua; nhân viên xem báo cáo của chi nhánh mình." />
      <Section id="social-reports" title="Báo cáo" actions={
        <select aria-label="Lọc trạng thái báo cáo" className={nativeSelect} value={filter} onChange={(e) => setFilter(e.target.value as ReportStatus | '')}>
          <option value="">Tất cả</option>
          {Object.entries(REPORT_STATUS_LABELS).map(([k, label]) => <option key={k} value={k}>{label}</option>)}
        </select>}>
        <LoadState {...list} onRetry={() => void reload()} empty={{ icon: Flag, title: 'Không có báo cáo' }}>
          {(items) => (
            <ul className="divide-y">
              {items.map((r) => (
                <li key={r.id} className="flex flex-col gap-3 px-5 py-4 sm:flex-row sm:items-start sm:justify-between">
                  <div className="min-w-0 space-y-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <Badge variant="warning">{REPORT_REASON_LABELS[r.reason]}</Badge>
                      <Badge variant={r.status === 'OPEN' ? 'info' : 'secondary'}>{REPORT_STATUS_LABELS[r.status]}</Badge>
                      <span className="text-xs tabular-nums text-muted-foreground">{formatTime(r.createdAt)}</span>
                    </div>
                    <p className="whitespace-pre-wrap break-words text-sm">{r.comment.author && <strong>{r.comment.author.label}: </strong>}{r.comment.body}</p>
                    {r.note && <p className="text-xs text-muted-foreground">Ghi chú người báo cáo: {r.note}</p>}
                    {r.comment.moderationReason && <p className="text-xs text-muted-foreground">Lý do ẩn: {r.comment.moderationReason}</p>}
                    <Link to={`/trips/${r.trip.id}#comment-${r.comment.id}`} className="text-xs text-primary hover:underline">Chuyến {formatTime(r.trip.departureTime)}</Link>
                  </div>
                  {isAdmin && (
                    <div className="flex shrink-0 gap-2">
                      {r.comment.status === 'VISIBLE' && <Button size="sm" variant="outline" onClick={() => { setHiding(r); setReason(''); }}>Ẩn bình luận</Button>}
                      {r.comment.status === 'HIDDEN' && (
                        <Button size="sm" variant="outline" isLoading={busy === r.id} onClick={() => void run(r, () => socialService.unhide(r.comment.id), 'Đã hiển thị lại bình luận.')}>Hiển thị lại</Button>
                      )}
                      {r.status === 'OPEN' && (
                        <Button size="sm" variant="ghost" isLoading={busy === r.id} onClick={() => void run(r, () => socialService.dismiss(r.id), 'Đã bỏ qua báo cáo.')}>Bỏ qua</Button>
                      )}
                    </div>
                  )}
                </li>
              ))}
            </ul>
          )}
        </LoadState>
      </Section>

      <Dialog open={hiding !== null} onOpenChange={(o) => { if (!o) setHiding(null); }}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Ẩn bình luận</DialogTitle>
            <DialogDescription>Bình luận không bị xóa. Lý do được ghi vào nhật ký và người viết xem được.</DialogDescription>
          </DialogHeader>
          <Input aria-label="Lý do ẩn" placeholder="Lý do (ít nhất 3 ký tự)" maxLength={500} value={reason} onChange={(e) => setReason(e.target.value)} />
          <DialogFooter>
            <Button variant="outline" onClick={() => setHiding(null)}>Hủy</Button>
            <Button variant="destructive" disabled={reason.trim().length < 3} isLoading={busy === hiding?.id}
              onClick={() => hiding && void run(hiding, () => socialService.hide(hiding.comment.id, reason), 'Đã ẩn bình luận.')}>Ẩn bình luận</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
};
