import React, { useEffect, useState } from 'react';
import { MessageSquareText } from 'lucide-react';
import { PageHeader } from '@/components/layout/PageHeader';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { Input } from '@/components/ui/input';
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from '@/components/ui/dialog';
import { useToast } from '@/components/ui/toast';
import { useAuth } from '@/context/AuthContext';
import { getErrorMessage } from '@/lib/api-client';
import { LoadState, Section, nativeSelect, useList } from '@/components/domain/ride-parts';
import { Stars } from '@/components/domain/review-parts';
import { SUBJECT_LABELS, reviewService, type Review, type ReviewStatus } from '@/services/reviews';

/* Review moderation (SM-E2). Staff read; only ADMIN hides (with a reason,
 * audited) or restores. Reviews are never edited or deleted. */

export const ReviewsPage: React.FC = () => {
  const { user } = useAuth();
  const isAdmin = user?.role?.toUpperCase() === 'ADMIN';
  const { toast } = useToast();
  const [filter, setFilter] = useState<ReviewStatus | ''>('');
  const list = useList(() => reviewService.list(filter || undefined), 'Không tải được đánh giá.');
  const { reload } = list;
  useEffect(() => { void reload(); }, [reload, filter]);
  const [hiding, setHiding] = useState<Review | null>(null);
  const [reason, setReason] = useState('');
  const [busy, setBusy] = useState<string | null>(null);

  const run = async (r: Review, hide: boolean) => {
    setBusy(r.id);
    try {
      if (hide) await reviewService.hide(r.id, reason); else await reviewService.unhide(r.id);
      toast('success', hide ? 'Đã ẩn đánh giá.' : 'Đã hiển thị lại đánh giá.');
      setHiding(null);
      await reload();
    } catch (err: unknown) {
      toast('error', getErrorMessage(err, 'Thao tác không thành công.'));
    } finally { setBusy(null); }
  };

  return (
    <div className="space-y-6">
      <PageHeader title="Đánh giá của khách" breadcrumb={[{ label: 'Khách hàng' }]}
        description="Đánh giá từ chuyến đã hoàn thành. Quản trị viên có thể ẩn đánh giá vi phạm, kèm lý do; đánh giá ẩn không tính vào điểm công khai." />
      <Section id="reviews" title="Danh sách đánh giá" actions={
        <select aria-label="Lọc trạng thái đánh giá" className={nativeSelect} value={filter} onChange={(e) => setFilter(e.target.value as ReviewStatus | '')}>
          <option value="">Tất cả</option><option value="VISIBLE">Đang hiển thị</option><option value="HIDDEN">Đã ẩn</option>
        </select>}>
        <LoadState {...list} onRetry={() => void reload()} empty={{ icon: MessageSquareText, title: 'Chưa có đánh giá' }}>
          {(items) => (
            <ul className="divide-y">
              {items.map((r) => (
                <li key={r.id} className="flex flex-col gap-3 px-5 py-4 sm:flex-row sm:items-start sm:justify-between">
                  <div className="space-y-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-medium">{SUBJECT_LABELS[r.subjectType]}: {r.subjectLabel}</span>
                      <Stars value={r.rating} />
                      <Badge variant={r.status === 'VISIBLE' ? 'success' : 'secondary'}>{r.status === 'VISIBLE' ? 'Đang hiển thị' : 'Đã ẩn'}</Badge>
                    </div>
                    {r.comment && <p className="text-sm">{r.comment}</p>}
                    <p className="text-xs text-muted-foreground">
                      {r.source === 'ride' ? 'Đi chung' : 'Thuê xe'} · {new Date(r.createdAt).toLocaleString('vi-VN')}
                      {r.hiddenReason && ` · Lý do ẩn: ${r.hiddenReason}`}
                    </p>
                  </div>
                  {isAdmin && (r.status === 'VISIBLE'
                    ? <Button size="sm" variant="outline" onClick={() => { setHiding(r); setReason(''); }}>Ẩn</Button>
                    : <Button size="sm" variant="outline" isLoading={busy === r.id} onClick={() => void run(r, false)}>Hiển thị lại</Button>)}
                </li>
              ))}
            </ul>
          )}
        </LoadState>
      </Section>

      <Dialog open={hiding !== null} onOpenChange={(o) => { if (!o) setHiding(null); }}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Ẩn đánh giá</DialogTitle>
            <DialogDescription>Đánh giá không bị xoá; lý do được lưu vào nhật ký và khách thấy đánh giá đã bị ẩn.</DialogDescription>
          </DialogHeader>
          <Input aria-label="Lý do ẩn" placeholder="Lý do (≥ 5 ký tự)" value={reason} onChange={(e) => setReason(e.target.value)} />
          <DialogFooter>
            <Button variant="outline" onClick={() => setHiding(null)}>Huỷ</Button>
            <Button variant="destructive" disabled={reason.trim().length < 5} isLoading={busy === hiding?.id}
              onClick={() => hiding && void run(hiding, true)}>Ẩn đánh giá</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
};
