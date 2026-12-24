import React, { useEffect, useState } from 'react';
import { MessageSquareText, Star } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { Textarea } from '@/components/ui/textarea';
import { FormAlert } from '@/components/ui/form-field';
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from '@/components/ui/dialog';
import { useToast } from '@/components/ui/toast';
import { getErrorMessage } from '@/lib/api-client';
import { LoadState, useList } from '@/components/domain/ride-parts';
import { StarInput, Stars } from '@/components/domain/review-parts';
import { hasContactData } from '@/services/profiles';
import { SUBJECT_LABELS, reviewService, type EligibleTrip, type ReviewSubject } from '@/services/reviews';

/* Customer reviews (SM-E2): only completed trips of the customer, the vehicle
 * and the driver reviewed separately, once each. */

const date = (v: string | null) => (v ? new Date(v).toLocaleDateString('vi-VN') : '');

export const MyReviewsPage: React.FC = () => {
  const { toast } = useToast();
  const trips = useList(() => reviewService.eligible(), 'Không tải được các chuyến đã hoàn thành.');
  const mine = useList(() => reviewService.mine(), 'Không tải được đánh giá của bạn.');
  const reloadTrips = trips.reload, reloadMine = mine.reload;
  useEffect(() => { void reloadTrips(); void reloadMine(); }, [reloadTrips, reloadMine]);

  const [target, setTarget] = useState<{ trip: EligibleTrip; subject: ReviewSubject } | null>(null);
  const [rating, setRating] = useState(0);
  const [comment, setComment] = useState('');
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const open = (trip: EligibleTrip, subject: ReviewSubject) => { setTarget({ trip, subject }); setRating(0); setComment(''); setError(null); };
  const contact = hasContactData(comment);
  const submit = async () => {
    if (!target) return;
    setSaving(true);
    setError(null);
    try {
      await reviewService.create(target.trip, target.subject, rating, comment);
      toast('success', 'Cảm ơn bạn đã đánh giá.');
      setTarget(null);
      await Promise.all([reloadTrips(), reloadMine()]);
    } catch (err: unknown) {
      setError(getErrorMessage(err, 'Không gửi được đánh giá.'));
    } finally { setSaving(false); }
  };

  return (
    <div className="mx-auto max-w-3xl space-y-6 px-4 py-8">
      <h1 className="text-2xl font-semibold tracking-tight">Đánh giá chuyến đi</h1>

      <section aria-labelledby="eligible" className="rounded-2xl border bg-card shadow-xs">
        <h2 id="eligible" className="border-b px-5 py-4 text-sm font-semibold">Chuyến đã hoàn thành</h2>
        <LoadState {...trips} onRetry={() => void reloadTrips()}
          empty={{ icon: Star, title: 'Chưa có chuyến để đánh giá', description: 'Bạn có thể đánh giá sau khi chuyến đi hoàn thành.' }}>
          {(items) => (
            <ul className="divide-y">
              {items.map((t) => (
                <li key={`${t.source}-${t.sourceId}`} className="flex flex-col gap-3 px-5 py-4 sm:flex-row sm:items-center sm:justify-between">
                  <div>
                    <p className="font-medium">{t.title}</p>
                    <p className="text-xs text-muted-foreground">{t.source === 'ride' ? 'Đi chung' : 'Thuê xe'} · {date(t.completedAt)}</p>
                  </div>
                  <div className="flex gap-2">
                    {(['VEHICLE', 'DRIVER'] as const).map((s) => {
                      const done = s === 'VEHICLE' ? t.vehicleReviewed : t.driverReviewed;
                      return done
                        ? <Badge key={s} variant="success">Đã đánh giá {SUBJECT_LABELS[s].toLowerCase()}</Badge>
                        : <Button key={s} size="sm" variant="outline" onClick={() => open(t, s)}>Đánh giá {SUBJECT_LABELS[s].toLowerCase()}</Button>;
                    })}
                  </div>
                </li>
              ))}
            </ul>
          )}
        </LoadState>
      </section>

      <section aria-labelledby="mine" className="rounded-2xl border bg-card shadow-xs">
        <h2 id="mine" className="border-b px-5 py-4 text-sm font-semibold">Đánh giá của tôi</h2>
        <LoadState {...mine} onRetry={() => void reloadMine()} empty={{ icon: MessageSquareText, title: 'Bạn chưa gửi đánh giá nào' }}>
          {(items) => (
            <ul className="divide-y">
              {items.map((r) => (
                <li key={r.id} className="space-y-1 px-5 py-4">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-medium">{SUBJECT_LABELS[r.subjectType]}: {r.subjectLabel}</span>
                    <Stars value={r.rating} />
                    {r.status === 'HIDDEN' && <Badge variant="secondary">Đã ẩn</Badge>}
                  </div>
                  {r.comment && <p className="text-sm text-muted-foreground">{r.comment}</p>}
                  {r.status === 'HIDDEN' && r.hiddenReason && <p className="text-xs text-muted-foreground">Lý do ẩn: {r.hiddenReason}</p>}
                </li>
              ))}
            </ul>
          )}
        </LoadState>
      </section>

      <Dialog open={target !== null} onOpenChange={(o) => { if (!o) setTarget(null); }}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Đánh giá {target ? SUBJECT_LABELS[target.subject].toLowerCase() : ''}</DialogTitle>
            <DialogDescription>{target?.trip.title}. Mỗi chuyến chỉ đánh giá một lần, không ghi số điện thoại hay email.</DialogDescription>
          </DialogHeader>
          {error && <FormAlert tone="error">{error}</FormAlert>}
          <StarInput value={rating} onChange={setRating} label="Số sao" />
          <Textarea id="review-comment" label="Nhận xét (không bắt buộc)" maxLength={1000} value={comment}
            onChange={(e) => setComment(e.target.value)} error={contact ? 'Không ghi số điện thoại hoặc email.' : undefined} />
          <DialogFooter>
            <Button variant="outline" onClick={() => setTarget(null)}>Huỷ</Button>
            <Button isLoading={saving} disabled={rating < 1 || contact} onClick={() => void submit()}>Gửi đánh giá</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
};
