import { apiClient } from '@/lib/api-client';

/* Blog (SM-F1), contract §16.8. Only reviewed posts are public; a DRIVER
 * author only submits, ADMIN/STAFF publish. Plain text only. */

export type PostStatus = 'DRAFT' | 'PENDING_REVIEW' | 'PUBLISHED' | 'REJECTED';
export const POST_STATUS_LABELS: Record<PostStatus, string> = {
  DRAFT: 'Bản nháp', PENDING_REVIEW: 'Chờ duyệt', PUBLISHED: 'Đã xuất bản', REJECTED: 'Bị từ chối',
};

export interface Category { id: string; name: string; isActive: boolean }
export interface PostContent { title: string; excerpt: string | null; body: string | null; categoryId: string | null }
export interface Post {
  id: string; authorId: string; authorName: string; content: PostContent; status: PostStatus; published: PostContent | null;
  publishedAt: string | null; reviewNote: string | null; hasUnpublishedChanges: boolean; updatedAt: string;
}
export interface PublicPost { id: string; title: string; excerpt: string | null; category: Category | null; publishedAt: string; body?: string | null; operator?: { name: string; slug: string } | null }

/* eslint-disable @typescript-eslint/no-explicit-any -- wire objects mapped field by field */
const category = (w: any): Category => ({ id: w.id, name: w.name, isActive: Boolean(w.is_active) });
const postContent = (w: any): PostContent => ({ title: w.title, excerpt: w.excerpt ?? null, body: w.body ?? null, categoryId: w.category_id ?? null });
const post = (w: any): Post => ({
  id: w.id, authorId: w.author_id, authorName: w.author_name, content: postContent(w.content), status: w.status,
  published: w.published ? postContent(w.published) : null, publishedAt: w.published_at ?? null, reviewNote: w.review_note ?? null,
  hasUnpublishedChanges: Boolean(w.has_unpublished_changes), updatedAt: w.updated_at,
});
const publicPost = (w: any): PublicPost => ({
  id: w.id, title: w.title, excerpt: w.excerpt ?? null, category: w.category ? category(w.category) : null, publishedAt: w.published_at,
  operator: w.operator ? { name: w.operator.name, slug: w.operator.slug } : null, // demo network only
  ...(w.body !== undefined ? { body: w.body ?? null } : {}),
});
/* eslint-enable @typescript-eslint/no-explicit-any */

const BASE = '/api/v1/blog';
const enc = encodeURIComponent;
const PUBLIC = { auth: false };
const blank = (v: string | null) => (v && v.trim() ? v.trim() : null);
const body = (c: PostContent) => ({ title: c.title.trim(), excerpt: blank(c.excerpt), body: blank(c.body), category_id: c.categoryId || null });
const list = <T,>(raw: unknown, map: (w: unknown) => T) => (raw as unknown[]).map(map);

export const blogService = {
  // public
  async publicCategories() { return list(await apiClient.get(`${BASE}/public/categories`, PUBLIC), category); },
  async publicPosts(filters: { categoryId?: string; q?: string } = {}) {
    const p = new URLSearchParams();
    if (filters.categoryId) p.set('category_id', filters.categoryId);
    if (filters.q?.trim()) p.set('q', filters.q.trim());
    const qs = p.toString();
    return list(await apiClient.get(`${BASE}/public/posts${qs ? `?${qs}` : ''}`, PUBLIC), publicPost);
  },
  async publicPost(id: string) { return publicPost(await apiClient.get(`${BASE}/public/posts/${enc(id)}`, PUBLIC)); },
  // bookmarks (signed in)
  async bookmarks() { return list(await apiClient.get(`${BASE}/bookmarks`), publicPost); },
  async bookmark(id: string, on: boolean) {
    if (on) await apiClient.put(`${BASE}/bookmarks/${enc(id)}`, {}); else await apiClient.delete(`${BASE}/bookmarks/${enc(id)}`);
  },
  // authors and reviewers
  async categories() { return list(await apiClient.get(`${BASE}/categories`), category); },
  async saveCategory(name: string, isActive: boolean, id?: string) {
    const payload = { name: name.trim(), is_active: isActive };
    return category(id ? await apiClient.put(`${BASE}/categories/${enc(id)}`, payload) : await apiClient.post(`${BASE}/categories`, payload));
  },
  async myPosts() { return list(await apiClient.get(`${BASE}/posts/mine`), post); },
  async posts(status?: PostStatus) { return list(await apiClient.get(`${BASE}/posts${status ? `?status=${status}` : ''}`), post); },
  async save(c: PostContent, id?: string) {
    return post(id ? await apiClient.put(`${BASE}/posts/${enc(id)}`, body(c)) : await apiClient.post(`${BASE}/posts`, body(c)));
  },
  async action(id: string, action: 'submit' | 'approve' | 'reject' | 'take-down', reason?: string) {
    return post(await apiClient.post(`${BASE}/posts/${enc(id)}/${action}`, reason !== undefined ? { reason: reason.trim() } : {}));
  },
};
