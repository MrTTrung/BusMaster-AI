import React, { useEffect, useState } from 'react';
import { FileText, Plus } from 'lucide-react';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Textarea } from '@/components/ui/textarea';
import { FormAlert } from '@/components/ui/form-field';
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from '@/components/ui/dialog';
import { useToast } from '@/components/ui/toast';
import { getErrorMessage } from '@/lib/api-client';
import { LoadState, Section, nativeSelect, useList } from '@/components/domain/ride-parts';
import { POST_STATUS_LABELS, blogService, type Category, type Post, type PostContent, type PostStatus } from '@/services/blog';

/* Blog author pieces shared by the admin and driver pages (SM-F1). */

const TONE: Record<PostStatus, 'secondary' | 'warning' | 'success' | 'danger'> = {
  DRAFT: 'secondary', PENDING_REVIEW: 'warning', PUBLISHED: 'success', REJECTED: 'danger',
};
export const PostStatusBadge = ({ status }: { status: PostStatus }) => <Badge variant={TONE[status]}>{POST_STATUS_LABELS[status]}</Badge>;

const EMPTY: PostContent = { title: '', excerpt: '', body: '', categoryId: null };

export function PostEditor({ open, post, categories, onClose, onSaved }: {
  open: boolean; post: Post | null; categories: Category[]; onClose: () => void; onSaved: () => void;
}) {
  const { toast } = useToast();
  const [draft, setDraft] = useState<PostContent>(EMPTY);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => { if (open) { setDraft(post?.content ?? EMPTY); setError(null); } }, [open, post]);
  const set = (k: keyof PostContent) => (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement | HTMLSelectElement>) =>
    setDraft((d) => ({ ...d, [k]: e.target.value || (k === 'categoryId' ? null : '') }));

  const save = async (thenSubmit: boolean) => {
    setSaving(true);
    setError(null);
    try {
      const saved = await blogService.save(draft, post?.id);
      if (thenSubmit && (saved.status === 'DRAFT' || saved.status === 'REJECTED')) await blogService.action(saved.id, 'submit');
      toast('success', thenSubmit || saved.status === 'PENDING_REVIEW' ? 'Đã lưu, bài chờ duyệt.' : 'Đã lưu bản nháp.');
      onSaved();
    } catch (err: unknown) {
      setError(getErrorMessage(err, 'Không lưu được bài viết.'));
    } finally { setSaving(false); }
  };
  const usable = categories.filter((c) => c.isActive || c.id === draft.categoryId);
  const tooShort = draft.title.trim().length < 3;

  return (
    <Dialog open={open} onOpenChange={(o) => { if (!o) onClose(); }}>
      <DialogContent className="max-h-[90vh] overflow-y-auto sm:max-w-2xl">
        <DialogHeader>
          <DialogTitle>{post ? 'Sửa bài viết' : 'Bài viết mới'}</DialogTitle>
          <DialogDescription>
            {post?.status === 'PUBLISHED' ? 'Bài đang công khai. Lưu thay đổi sẽ gửi duyệt lại; bản đã xuất bản vẫn hiển thị tới khi bản mới được duyệt.'
              : 'Bài chỉ công khai sau khi được duyệt. Chỉ văn bản thuần, chưa hỗ trợ ảnh.'}
          </DialogDescription>
        </DialogHeader>
        {error && <FormAlert tone="error">{error}</FormAlert>}
        <div className="space-y-3">
          <div className="space-y-1"><label htmlFor="post-title" className="block text-xs font-medium">Tiêu đề</label>
            <Input id="post-title" maxLength={160} value={draft.title} onChange={set('title')} /></div>
          <div className="space-y-1"><label htmlFor="post-excerpt" className="block text-xs font-medium">Tóm tắt</label>
            <Input id="post-excerpt" maxLength={300} value={draft.excerpt ?? ''} onChange={set('excerpt')} /></div>
          <div className="space-y-1">
            <label htmlFor="post-category" className="block text-xs font-medium">Danh mục</label>
            <select id="post-category" className={`${nativeSelect} w-full`} value={draft.categoryId ?? ''} onChange={set('categoryId')}>
              <option value="">Không có</option>
              {usable.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
            </select>
          </div>
          <Textarea id="post-body" label="Nội dung" className="min-h-[220px]" maxLength={20000} value={draft.body ?? ''} onChange={set('body')} />
        </div>
        <DialogFooter className="gap-2">
          <Button variant="outline" onClick={onClose}>Huỷ</Button>
          <Button variant="outline" isLoading={saving} disabled={tooShort} onClick={() => void save(false)}>Lưu</Button>
          <Button isLoading={saving} disabled={tooShort || !draft.body?.trim()} onClick={() => void save(true)}>Lưu và gửi duyệt</Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

export function MyPostsSection() {
  const { toast } = useToast();
  const posts = useList(() => blogService.myPosts(), 'Không tải được bài viết của bạn.');
  const cats = useList(() => blogService.categories(), 'Không tải được danh mục.');
  const reload = posts.reload, reloadCats = cats.reload;
  useEffect(() => { void reload(); void reloadCats(); }, [reload, reloadCats]);
  const [editing, setEditing] = useState<Post | 'new' | null>(null);
  const [busy, setBusy] = useState<string | null>(null);

  const submit = async (p: Post) => {
    setBusy(p.id);
    try { await blogService.action(p.id, 'submit'); toast('success', 'Đã gửi duyệt.'); await reload(); } catch (err: unknown) {
      toast('error', getErrorMessage(err, 'Không gửi duyệt được.'));
    } finally { setBusy(null); }
  };

  return (
    <Section id="my-posts" title="Bài viết của tôi" actions={<Button size="sm" onClick={() => setEditing('new')}><Plus className="mr-1 h-4 w-4" aria-hidden />Viết bài</Button>}>
      <LoadState {...posts} onRetry={() => void reload()} empty={{ icon: FileText, title: 'Bạn chưa có bài viết', description: 'Bài viết được duyệt trước khi công khai.' }}>
        {(items) => (
          <ul className="divide-y">
            {items.map((p) => (
              <li key={p.id} className="flex flex-col gap-3 px-5 py-4 sm:flex-row sm:items-center sm:justify-between">
                <div className="min-w-0 space-y-1">
                  <div className="flex flex-wrap items-center gap-2"><span className="font-medium">{p.content.title}</span><PostStatusBadge status={p.status} /></div>
                  {p.hasUnpublishedChanges && <p className="text-xs text-muted-foreground">Bản đã xuất bản vẫn hiển thị tới khi bản sửa được duyệt.</p>}
                  {p.status === 'REJECTED' && p.reviewNote && <p className="text-xs text-rose-600">Lý do: {p.reviewNote}</p>}
                </div>
                <div className="flex gap-2">
                  <Button size="sm" variant="outline" onClick={() => setEditing(p)}>Sửa</Button>
                  {(p.status === 'DRAFT' || p.status === 'REJECTED') && (
                    <Button size="sm" isLoading={busy === p.id} disabled={!p.content.body?.trim()} onClick={() => void submit(p)}>Gửi duyệt</Button>
                  )}
                </div>
              </li>
            ))}
          </ul>
        )}
      </LoadState>
      <PostEditor open={editing !== null} post={editing === 'new' ? null : editing} categories={cats.items ?? []}
        onClose={() => setEditing(null)} onSaved={() => { setEditing(null); void reload(); }} />
    </Section>
  );
}
