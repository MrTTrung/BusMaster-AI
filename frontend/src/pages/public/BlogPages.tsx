import React, { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { ArrowLeft, Bookmark, BookmarkCheck, FileText, Search } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Skeleton } from '@/components/ui/skeleton';
import { ErrorState } from '@/components/ui/error-state';
import { useToast } from '@/components/ui/toast';
import { useAuth } from '@/context/AuthContext';
import { getErrorMessage } from '@/lib/api-client';
import { LoadState, nativeSelect, useList } from '@/components/domain/ride-parts';
import { blogService, type PublicPost } from '@/services/blog';

/* Public blog (SM-F1): published posts only, plain text, no author identity.
 * Signed-in visitors can save posts. */

const date = (v: string) => new Date(v).toLocaleDateString('vi-VN');

function useBookmarks(enabled: boolean) {
  const { toast } = useToast();
  const [ids, setIds] = useState<Set<string>>(new Set());
  useEffect(() => {
    if (!enabled) return;
    blogService.bookmarks().then((posts) => setIds(new Set(posts.map((p) => p.id)))).catch(() => setIds(new Set()));
  }, [enabled]);
  const toggle = async (id: string) => {
    const on = !ids.has(id);
    try {
      await blogService.bookmark(id, on);
      setIds((s) => { const n = new Set(s); if (on) n.add(id); else n.delete(id); return n; });
      toast('success', on ? 'Đã lưu bài viết.' : 'Đã bỏ lưu.');
    } catch (err: unknown) { toast('error', getErrorMessage(err, 'Không lưu được bài viết.')); }
  };
  return { ids, toggle };
}

const SaveButton = ({ saved, onClick }: { saved: boolean; onClick: () => void }) => (
  <Button size="sm" variant="ghost" aria-pressed={saved} aria-label={saved ? 'Bỏ lưu bài viết' : 'Lưu bài viết'} onClick={onClick}>
    {saved ? <BookmarkCheck className="h-4 w-4 text-primary" aria-hidden /> : <Bookmark className="h-4 w-4" aria-hidden />}
    <span className="ml-1">{saved ? 'Đã lưu' : 'Lưu'}</span>
  </Button>
);

export const BlogListPage: React.FC = () => {
  const { isAuthenticated } = useAuth();
  const [q, setQ] = useState('');
  const [applied, setApplied] = useState({ q: '', categoryId: '', saved: false });
  const cats = useList(() => blogService.publicCategories(), 'Không tải được danh mục.');
  const posts = useList(() => (applied.saved ? blogService.bookmarks() : blogService.publicPosts({ q: applied.q, categoryId: applied.categoryId })),
    'Không tải được bài viết.');
  const reloadCats = cats.reload, reload = posts.reload;
  useEffect(() => { void reloadCats(); }, [reloadCats]);
  useEffect(() => { void reload(); }, [reload, applied]);
  const marks = useBookmarks(isAuthenticated);

  return (
    <div className="mx-auto max-w-4xl space-y-6 px-4 py-8">
      <div className="space-y-1">
        <h1 className="text-2xl font-semibold tracking-tight">BusMaster Journal</h1>
        <p className="text-sm text-muted-foreground">Tin tức và kinh nghiệm đi lại, đã được công ty duyệt.</p>
      </div>
      <form className="flex flex-col gap-2 sm:flex-row" onSubmit={(e) => { e.preventDefault(); setApplied((a) => ({ ...a, q, saved: false })); }}>
        <Input aria-label="Tìm bài viết" placeholder="Tìm theo tiêu đề" value={q} onChange={(e) => setQ(e.target.value)} className="sm:max-w-sm" />
        <select aria-label="Danh mục" className={nativeSelect} value={applied.categoryId}
          onChange={(e) => setApplied((a) => ({ ...a, categoryId: e.target.value, saved: false }))}>
          <option value="">Mọi danh mục</option>
          {(cats.items ?? []).map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
        </select>
        <Button type="submit" variant="outline"><Search className="mr-1 h-4 w-4" aria-hidden />Tìm</Button>
        {isAuthenticated && (
          <Button type="button" variant={applied.saved ? 'default' : 'outline'} aria-pressed={applied.saved}
            onClick={() => setApplied((a) => ({ ...a, saved: !a.saved }))}><Bookmark className="mr-1 h-4 w-4" aria-hidden />Đã lưu</Button>
        )}
      </form>
      <LoadState {...posts} onRetry={() => void reload()}
        empty={{ icon: FileText, title: applied.saved ? 'Bạn chưa lưu bài nào' : 'Chưa có bài viết phù hợp' }}>
        {(items: PublicPost[]) => (
          <ul className="space-y-3">
            {items.map((p) => (
              <li key={p.id} className="rounded-2xl border bg-card p-5 shadow-xs transition hover:shadow-md">
                <div className="flex items-start justify-between gap-3">
                  <div className="min-w-0 space-y-1">
                    <p className="text-xs text-muted-foreground">{[p.category?.name, date(p.publishedAt)].filter(Boolean).join(' · ')}</p>
                    <Link to={`/blog/${p.id}`} className="block font-semibold hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring">{p.title}</Link>
                    {p.excerpt && <p className="line-clamp-2 text-sm text-muted-foreground">{p.excerpt}</p>}
                  </div>
                  {isAuthenticated && <SaveButton saved={marks.ids.has(p.id)} onClick={() => void marks.toggle(p.id)} />}
                </div>
              </li>
            ))}
          </ul>
        )}
      </LoadState>
    </div>
  );
};

export const BlogPostPage: React.FC = () => {
  const { id = '' } = useParams();
  const { isAuthenticated } = useAuth();
  const marks = useBookmarks(isAuthenticated);
  const [state, setState] = useState<{ post: PublicPost | null; error: string | null }>({ post: null, error: null });
  const load = React.useCallback(async () => {
    setState({ post: null, error: null });
    try { setState({ post: await blogService.publicPost(id), error: null }); } catch (err: unknown) {
      setState({ post: null, error: getErrorMessage(err, 'Không tìm thấy bài viết.') });
    }
  }, [id]);
  useEffect(() => { void load(); }, [load]);
  const p = state.post;

  return (
    <div className="mx-auto max-w-3xl space-y-6 px-4 py-8">
      <Button asChild variant="ghost" size="sm"><Link to="/blog"><ArrowLeft className="mr-1 h-4 w-4" aria-hidden />BusMaster Journal</Link></Button>
      {state.error ? <ErrorState message={state.error} onRetry={() => void load()} />
        : !p ? <div role="status" aria-label="Đang tải" className="space-y-3"><Skeleton className="h-10 w-2/3" /><Skeleton className="h-64 w-full" /></div>
          : (
            <article className="space-y-4 rounded-2xl border bg-card p-6 shadow-xs sm:p-8">
              <div className="flex items-start justify-between gap-3">
                <div className="space-y-1">
                  <p className="text-xs text-muted-foreground">{[p.category?.name, date(p.publishedAt)].filter(Boolean).join(' · ')}</p>
                  <h1 className="text-2xl font-semibold tracking-tight">{p.title}</h1>
                </div>
                {isAuthenticated && <SaveButton saved={marks.ids.has(p.id)} onClick={() => void marks.toggle(p.id)} />}
              </div>
              {p.excerpt && <p className="text-base text-muted-foreground">{p.excerpt}</p>}
              <div className="whitespace-pre-line leading-relaxed">{p.body}</div>
            </article>
          )}
    </div>
  );
};
