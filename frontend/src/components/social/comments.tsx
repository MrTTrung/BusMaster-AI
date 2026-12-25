import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Link, useLocation } from 'react-router-dom';
import { MessageCircle } from 'lucide-react';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from '@/components/ui/dialog';
import { EmptyState } from '@/components/ui/empty-state';
import { ErrorState } from '@/components/ui/error-state';
import { FormAlert } from '@/components/ui/form-field';
import { Skeleton } from '@/components/ui/skeleton';
import { Textarea } from '@/components/ui/textarea';
import { useToast } from '@/components/ui/toast';
import { nativeSelect } from '@/components/domain/ride-parts';
import { useAuth } from '@/context/AuthContext';
import { getErrorMessage } from '@/lib/api-client';
import { formatTime } from '@/services/mobility';
import { AuthorAvatar } from './demo-parts';
import { REPORT_REASON_LABELS, socialService, type CommentThread, type ReportReason, type SocialComment } from '@/services/social';

/* Comments of one trip (SOC-A1..A5). Authors are shown by the label the API
 * sends, never by name; the server decides who may edit, delete or reply. */

const MAX = 1000;
const PAGE = 20;

const CommentForm: React.FC<{
  label: string; submit: string; initial?: string; autoFocus?: boolean; onSubmit: (body: string) => Promise<void>; onCancel?: () => void;
}> = ({ label, submit, initial = '', autoFocus, onSubmit, onCancel }) => {
  const [body, setBody] = useState(initial);
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  return (
    <form className="space-y-2" onSubmit={(e) => {
      e.preventDefault();
      if (!body.trim() || saving) return;
      setSaving(true); setError(null);
      onSubmit(body).then(() => setBody(''))
        .catch((err: unknown) => setError(getErrorMessage(err, 'Không gửi được bình luận.')))
        .finally(() => setSaving(false));
    }}>
      <Textarea aria-label={label} placeholder={label} rows={2} maxLength={MAX} autoFocus={autoFocus} value={body} onChange={(e) => setBody(e.target.value)} />
      {error && <FormAlert tone="error">{error}</FormAlert>}
      <div className="flex items-center justify-end gap-2">
        <span className="mr-auto text-xs tabular-nums text-muted-foreground">{body.length}/{MAX}</span>
        {onCancel && <Button type="button" size="sm" variant="ghost" onClick={onCancel}>Hủy</Button>}
        <Button type="submit" size="sm" disabled={!body.trim()} isLoading={saving}>{submit}</Button>
      </div>
    </form>
  );
};

const CommentItem: React.FC<{
  comment: SocialComment; signedIn: boolean; onReply?: () => void; onReport: (c: SocialComment) => void; onChanged: () => Promise<void>;
}> = ({ comment: c, signedIn, onReply, onReport, onChanged }) => {
  const { toast } = useToast();
  const [mode, setMode] = useState<'view' | 'edit' | 'delete'>('view');
  const [deleting, setDeleting] = useState(false);
  const visible = c.status === 'VISIBLE';

  const remove = async () => {
    setDeleting(true);
    try {
      await socialService.deleteComment(c.id);
      toast('success', 'Đã xóa bình luận.');
      await onChanged();
    } catch (err: unknown) {
      toast('error', getErrorMessage(err, 'Không xóa được bình luận.'));
    } finally { setDeleting(false); setMode('view'); }
  };

  return (
    <div id={`comment-${c.id}`} className="scroll-mt-28 space-y-1.5">
      <div className="flex flex-wrap items-center gap-2">
        {c.author.avatar && <AuthorAvatar author={c.author} />}
        <span className="text-sm font-semibold">{c.author.label}</span>
        {c.author.kind === 'OPERATOR' && <Badge variant="info">Nhà xe</Badge>}
        {c.author.kind === 'DRIVER' && <Badge variant="ai">Tài xế</Badge>}
        {c.isMine && <span className="text-xs text-muted-foreground">(bạn)</span>}
        <span className="text-xs tabular-nums text-muted-foreground">{formatTime(c.createdAt)}{c.editedAt && visible ? ' · đã sửa' : ''}</span>
      </div>
      {mode === 'edit' ? (
        <CommentForm label="Sửa bình luận" submit="Lưu" initial={c.body ?? ''} autoFocus onCancel={() => setMode('view')}
          onSubmit={async (body) => { await socialService.editComment(c.id, body); setMode('view'); await onChanged(); }} />
      ) : (
        <p className={visible ? 'whitespace-pre-wrap break-words text-sm' : 'text-sm italic text-muted-foreground'}>
          {visible ? c.body : c.status === 'HIDDEN' ? 'Bình luận đã bị quản trị viên ẩn.' : 'Bình luận đã được người viết xóa.'}
        </p>
      )}
      {signedIn && visible && mode !== 'edit' && (
        <div className="-ml-2 flex flex-wrap items-center">
          {mode === 'delete' ? (
            <>
              <span className="px-2 text-xs text-muted-foreground">Xóa bình luận này?</span>
              <Button size="sm" variant="ghost" className="text-rose-600" isLoading={deleting} onClick={() => void remove()}>Xóa</Button>
              <Button size="sm" variant="ghost" onClick={() => setMode('view')}>Giữ lại</Button>
            </>
          ) : (
            <>
              {onReply && <Button size="sm" variant="ghost" onClick={onReply}>Trả lời</Button>}
              {c.isMine && <Button size="sm" variant="ghost" onClick={() => setMode('edit')}>Sửa</Button>}
              {c.isMine && <Button size="sm" variant="ghost" onClick={() => setMode('delete')}>Xóa</Button>}
              {!c.isMine && <Button size="sm" variant="ghost" className="text-muted-foreground" onClick={() => onReport(c)}>Báo cáo</Button>}
            </>
          )}
        </div>
      )}
    </div>
  );
};

const ReportDialog: React.FC<{ comment: SocialComment | null; onClose: () => void }> = ({ comment, onClose }) => {
  const { toast } = useToast();
  const [reason, setReason] = useState<ReportReason>('SPAM');
  const [note, setNote] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  useEffect(() => { setReason('SPAM'); setNote(''); setError(null); }, [comment]);
  const send = async () => {
    if (!comment) return;
    setSaving(true); setError(null);
    try {
      await socialService.report(comment.id, reason, note);
      toast('success', 'Đã gửi báo cáo. Quản trị viên sẽ xem xét.');
      onClose();
    } catch (err: unknown) {
      setError(getErrorMessage(err, 'Không gửi được báo cáo.'));
    } finally { setSaving(false); }
  };
  return (
    <Dialog open={comment !== null} onOpenChange={(o) => { if (!o) onClose(); }}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Báo cáo bình luận</DialogTitle>
          <DialogDescription>Báo cáo gửi tới nhà xe. Người viết không biết ai đã báo cáo.</DialogDescription>
        </DialogHeader>
        {error && <FormAlert tone="error">{error}</FormAlert>}
        <select aria-label="Lý do báo cáo" className={nativeSelect} value={reason} onChange={(e) => setReason(e.target.value as ReportReason)}>
          {Object.entries(REPORT_REASON_LABELS).map(([k, label]) => <option key={k} value={k}>{label}</option>)}
        </select>
        <Textarea aria-label="Ghi chú" placeholder="Ghi chú thêm (không bắt buộc)" maxLength={500} rows={3} value={note} onChange={(e) => setNote(e.target.value)} />
        <DialogFooter>
          <Button variant="outline" onClick={onClose}>Hủy</Button>
          <Button isLoading={saving} onClick={() => void send()}>Gửi báo cáo</Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
};

/** `readOnly`: a trip of another demo company, where the account cannot act. */
export const Comments: React.FC<{ tripId: string; onCount?: () => void; readOnly?: boolean }> = ({ tripId, onCount, readOnly = false }) => {
  const { status, isAuthenticated } = useAuth();
  const canAct = isAuthenticated && !readOnly;
  const [threads, setThreads] = useState<CommentThread[] | null>(null);
  const [total, setTotal] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [replyTo, setReplyTo] = useState<string | null>(null);
  const [reporting, setReporting] = useState<SocialComment | null>(null);
  const ready = status !== 'loading';

  // Reload everything on screen: after a change the order and the counts come from the server.
  const load = useCallback(async (count: number) => {
    setLoading(true); setError(null);
    try {
      const items: CommentThread[] = [];
      let all = 0;
      do {
        const page = await socialService.comments(tripId, isAuthenticated, items.length, PAGE);
        items.push(...page.items);
        all = page.total;
        if (page.items.length === 0) break;
      } while (items.length < Math.min(count, all));
      setThreads(items);
      setTotal(all);
    } catch (err: unknown) {
      setError(getErrorMessage(err, 'Không tải được bình luận.'));
    } finally { setLoading(false); }
  }, [tripId, isAuthenticated]);
  useEffect(() => { if (ready) void load(PAGE); }, [ready, load]);

  // A notification links to #comment-<id>; the element exists only after loading.
  const { hash, key } = useLocation();
  const scrolledFor = useRef<string | null>(null); // once per navigation, not on every reload
  useEffect(() => {
    if (!threads || scrolledFor.current === key || !hash.startsWith('#comment')) return;
    scrolledFor.current = key;
    document.getElementById(hash.slice(1))?.scrollIntoView({ block: hash === '#comments' ? 'start' : 'center' });
  }, [threads, hash, key]);

  const changed = async () => { await load(Math.max(threads?.length ?? 0, PAGE)); onCount?.(); };

  return (
    <section id="comments" aria-labelledby="comments-title" className="scroll-mt-28 space-y-5 rounded-2xl border bg-card p-4 sm:p-5">
      <h2 id="comments-title" className="text-base font-semibold">Bình luận</h2>
      {canAct ? (
        <CommentForm label="Viết bình luận hoặc hỏi nhà xe" submit="Gửi"
          onSubmit={async (body) => { await socialService.comment(tripId, body); await changed(); }} />
      ) : isAuthenticated ? (
        <p className="text-sm text-muted-foreground">Tài khoản demo của bạn thuộc nhà xe khác nên chỉ xem được bình luận ở chuyến này.</p>
      ) : ready && (
        <p className="text-sm text-muted-foreground">
          <Link className="text-primary underline-offset-4 hover:underline" to={`/login?redirect=${encodeURIComponent(`/trips/${tripId}`)}`}>Đăng nhập</Link> để bình luận.
        </p>
      )}
      {error && <ErrorState message={error} onRetry={() => void load(Math.max(threads?.length ?? 0, PAGE))} />}
      {!threads && !error && <div role="status" aria-label="Đang tải bình luận" className="space-y-3"><Skeleton className="h-12 w-full" /><Skeleton className="h-12 w-full" /></div>}
      {threads?.length === 0 && !error && <EmptyState className="border-0 py-8" icon={MessageCircle} title="Chưa có bình luận" />}
      {threads && threads.length > 0 && (
        <ul className="space-y-5">
          {threads.map((t) => (
            <li key={t.id} className="space-y-3">
              <CommentItem comment={t} signedIn={canAct} onReply={() => setReplyTo(replyTo === t.id ? null : t.id)} onReport={setReporting} onChanged={changed} />
              {(t.replies.length > 0 || replyTo === t.id) && (
                <div className="ml-3 space-y-3 border-l-2 pl-4">
                  {t.replies.map((r) => <CommentItem key={r.id} comment={r} signedIn={canAct} onReport={setReporting} onChanged={changed} />)}
                  {replyTo === t.id && (
                    <CommentForm label={`Trả lời ${t.author.label}`} submit="Trả lời" autoFocus onCancel={() => setReplyTo(null)}
                      onSubmit={async (body) => { await socialService.comment(tripId, body, t.id); setReplyTo(null); await changed(); }} />
                  )}
                </div>
              )}
            </li>
          ))}
        </ul>
      )}
      {threads && threads.length < total && (
        <Button variant="outline" size="sm" isLoading={loading} onClick={() => void load(threads.length + PAGE)}>Xem thêm bình luận</Button>
      )}
      <ReportDialog comment={reporting} onClose={() => setReporting(null)} />
    </section>
  );
};
