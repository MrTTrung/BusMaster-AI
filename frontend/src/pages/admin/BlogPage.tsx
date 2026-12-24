import React, { useEffect, useState } from 'react';
import { FileText, Tags } from 'lucide-react';
import { PageHeader } from '@/components/layout/PageHeader';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from '@/components/ui/dialog';
import { useToast } from '@/components/ui/toast';
import { useAuth } from '@/context/AuthContext';
import { getErrorMessage } from '@/lib/api-client';
import { LoadState, Section, nativeSelect, useList } from '@/components/domain/ride-parts';
import { MyPostsSection, PostStatusBadge } from '@/components/domain/blog-parts';
import { blogService, type Post, type PostStatus } from '@/services/blog';

/* Blog (SM-F1): own posts, the review queue (ADMIN/STAFF publish or reject),
 * ADMIN takes a published post down, categories. */

export const BlogPage: React.FC = () => (
  <div className="space-y-6">
    <PageHeader title="BusMaster Journal" breadcrumb={[{ label: 'Nội dung' }]}
      description="Bài viết chỉ công khai sau khi được duyệt. Sửa bài đã xuất bản sẽ phải duyệt lại; bản cũ vẫn hiển thị tới khi bản mới được duyệt." />
    <Tabs defaultValue="review">
      <TabsList>
        <TabsTrigger value="review">Duyệt bài</TabsTrigger>
        <TabsTrigger value="mine">Bài của tôi</TabsTrigger>
        <TabsTrigger value="categories">Danh mục</TabsTrigger>
      </TabsList>
      <TabsContent value="review"><ReviewQueue /></TabsContent>
      <TabsContent value="mine"><MyPostsSection /></TabsContent>
      <TabsContent value="categories"><Categories /></TabsContent>
    </Tabs>
  </div>
);

type Pending = { post: Post; action: 'reject' | 'take-down' };

function ReviewQueue() {
  const { user } = useAuth();
  const isAdmin = user?.role?.toUpperCase() === 'ADMIN';
  const { toast } = useToast();
  const [filter, setFilter] = useState<PostStatus | ''>('PENDING_REVIEW');
  const list = useList(() => blogService.posts(filter || undefined), 'Không tải được bài viết.');
  const { reload } = list;
  useEffect(() => { void reload(); }, [reload, filter]);
  const [open, setOpen] = useState<string | null>(null);
  const [pending, setPending] = useState<Pending | null>(null);
  const [reason, setReason] = useState('');
  const [busy, setBusy] = useState<string | null>(null);

  const act = async (p: Post, action: 'approve' | 'reject' | 'take-down', why?: string) => {
    setBusy(`${p.id}-${action}`);
    try {
      await blogService.action(p.id, action, why);
      toast('success', action === 'approve' ? 'Đã xuất bản bài viết.' : action === 'reject' ? 'Đã từ chối bài viết.' : 'Đã gỡ bài khỏi trang công khai.');
      setPending(null);
      await reload();
    } catch (err: unknown) {
      toast('error', getErrorMessage(err, 'Thao tác không thành công.'));
    } finally { setBusy(null); }
  };

  return (
    <Section id="blog-review" title="Bài viết" actions={
      <select aria-label="Lọc trạng thái bài viết" className={nativeSelect} value={filter} onChange={(e) => setFilter(e.target.value as PostStatus | '')}>
        <option value="PENDING_REVIEW">Chờ duyệt</option><option value="PUBLISHED">Đã xuất bản</option>
        <option value="REJECTED">Bị từ chối</option><option value="DRAFT">Bản nháp</option><option value="">Tất cả</option>
      </select>}>
      <LoadState {...list} onRetry={() => void reload()} empty={{ icon: FileText, title: 'Không có bài viết ở trạng thái này' }}>
        {(items) => (
          <ul className="divide-y">
            {items.map((p) => (
              <li key={p.id} className="space-y-2 px-5 py-4">
                <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
                  <div className="min-w-0 space-y-1">
                    <div className="flex flex-wrap items-center gap-2"><span className="font-medium">{p.content.title}</span><PostStatusBadge status={p.status} /></div>
                    <p className="text-xs text-muted-foreground">{p.authorName} · cập nhật {new Date(p.updatedAt).toLocaleString('vi-VN')}</p>
                  </div>
                  <div className="flex flex-wrap gap-2">
                    <Button size="sm" variant="ghost" aria-expanded={open === p.id} onClick={() => setOpen(open === p.id ? null : p.id)}>{open === p.id ? 'Thu gọn' : 'Xem nội dung'}</Button>
                    {p.status === 'PENDING_REVIEW' && <>
                      <Button size="sm" isLoading={busy === `${p.id}-approve`} onClick={() => void act(p, 'approve')}>Xuất bản</Button>
                      <Button size="sm" variant="outline" onClick={() => { setPending({ post: p, action: 'reject' }); setReason(''); }}>Từ chối</Button>
                    </>}
                    {isAdmin && p.published && <Button size="sm" variant="destructive" onClick={() => { setPending({ post: p, action: 'take-down' }); setReason(''); }}>Gỡ bài</Button>}
                  </div>
                </div>
                {open === p.id && (
                  <div className="space-y-2 rounded-lg bg-muted/40 p-4 text-sm">
                    {p.content.excerpt && <p className="font-medium">{p.content.excerpt}</p>}
                    <p className="whitespace-pre-line">{p.content.body}</p>
                  </div>
                )}
              </li>
            ))}
          </ul>
        )}
      </LoadState>
      <Dialog open={pending !== null} onOpenChange={(o) => { if (!o) setPending(null); }}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>{pending?.action === 'reject' ? 'Từ chối bài viết' : 'Gỡ bài khỏi trang công khai'}</DialogTitle>
            <DialogDescription>{pending?.action === 'reject' ? 'Lý do được gửi lại cho tác giả. Bản đã xuất bản trước đó (nếu có) vẫn hiển thị.' : 'Bài không còn công khai; lý do được ghi vào nhật ký.'}</DialogDescription>
          </DialogHeader>
          <Input aria-label="Lý do" placeholder="Lý do (≥ 5 ký tự)" value={reason} onChange={(e) => setReason(e.target.value)} />
          <DialogFooter>
            <Button variant="outline" onClick={() => setPending(null)}>Huỷ</Button>
            <Button variant="destructive" disabled={reason.trim().length < 5} isLoading={busy?.startsWith(pending?.post.id ?? '#')}
              onClick={() => pending && void act(pending.post, pending.action, reason)}>Xác nhận</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </Section>
  );
}

function Categories() {
  const { toast } = useToast();
  const list = useList(() => blogService.categories(), 'Không tải được danh mục.');
  const { reload } = list;
  useEffect(() => { void reload(); }, [reload]);
  const [name, setName] = useState('');
  const [busy, setBusy] = useState(false);
  const save = async (n: string, active: boolean, id?: string) => {
    setBusy(true);
    try { await blogService.saveCategory(n, active, id); if (!id) setName(''); await reload(); } catch (err: unknown) {
      toast('error', getErrorMessage(err, 'Không lưu được danh mục.'));
    } finally { setBusy(false); }
  };
  return (
    <Section id="blog-categories" title="Danh mục">
      <form className="flex flex-col gap-2 border-b px-5 py-4 sm:flex-row" onSubmit={(e) => { e.preventDefault(); void save(name, true); }}>
        <Input aria-label="Tên danh mục" placeholder="Tên danh mục mới" maxLength={80} value={name} onChange={(e) => setName(e.target.value)} className="sm:max-w-xs" />
        <Button type="submit" isLoading={busy} disabled={name.trim().length < 2}>Thêm</Button>
      </form>
      <LoadState {...list} onRetry={() => void reload()} empty={{ icon: Tags, title: 'Chưa có danh mục' }}>
        {(items) => (
          <ul className="divide-y">
            {items.map((c) => (
              <li key={c.id} className="flex items-center justify-between gap-3 px-5 py-3">
                <span className={c.isActive ? '' : 'text-muted-foreground line-through'}>{c.name}</span>
                <Button size="sm" variant="outline" disabled={busy} onClick={() => void save(c.name, !c.isActive, c.id)}>{c.isActive ? 'Ngừng dùng' : 'Dùng lại'}</Button>
              </li>
            ))}
          </ul>
        )}
      </LoadState>
    </Section>
  );
}
