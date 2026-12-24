import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { BlogListPage } from './BlogPages';
import { MyPostsSection } from '@/components/domain/blog-parts';
import { blogService, type Post, type PublicPost } from '@/services/blog';

let authed = false;
const toast = vi.fn();
vi.mock('@/context/AuthContext', () => ({ useAuth: () => ({ isAuthenticated: authed, user: authed ? { role: 'CUSTOMER' } : null }) }));
vi.mock('@/components/ui/toast', () => ({ useToast: () => ({ toast }) }));
vi.mock('@/services/blog', async (importOriginal) => ({
  ...(await importOriginal<typeof import('@/services/blog')>()),
  blogService: {
    publicCategories: vi.fn(), publicPosts: vi.fn(), bookmarks: vi.fn(), bookmark: vi.fn(),
    myPosts: vi.fn(), categories: vi.fn(), save: vi.fn(), action: vi.fn(),
  },
}));

const svc = vi.mocked(blogService);
const pub: PublicPost = { id: 'p1', title: 'Mẹo đi đêm', excerpt: 'Tóm tắt', category: { id: 'c1', name: 'Kinh nghiệm', isActive: true }, publishedAt: '2026-12-20T00:00:00Z' };
const mine = (over: Partial<Post> = {}): Post => ({
  id: 'm1', authorId: 'u', authorName: 'Tài xế A', content: { title: 'Bài nháp', excerpt: null, body: 'Nội dung', categoryId: null },
  status: 'DRAFT', published: null, publishedAt: null, reviewNote: null, hasUnpublishedChanges: false, updatedAt: '2026-12-20T00:00:00Z', ...over,
});

beforeEach(() => {
  vi.clearAllMocks();
  svc.publicCategories.mockResolvedValue([pub.category!]);
  svc.publicPosts.mockResolvedValue([pub]);
  svc.bookmarks.mockResolvedValue([]);
});
afterEach(cleanup);

describe('BlogListPage', () => {
  it('lists published posts; visitors cannot save', async () => {
    authed = false;
    render(<MemoryRouter><BlogListPage /></MemoryRouter>);
    expect(await screen.findByRole('link', { name: 'Mẹo đi đêm' })).toBeTruthy();
    expect(screen.getByText(/Kinh nghiệm ·/)).toBeTruthy();
    expect(screen.queryByRole('button', { name: 'Lưu bài viết' })).toBeNull();
    expect(svc.bookmarks).not.toHaveBeenCalled();
  });

  it('signed-in users save a post and filter by category', async () => {
    authed = true;
    svc.bookmark.mockResolvedValue(undefined);
    render(<MemoryRouter><BlogListPage /></MemoryRouter>);
    fireEvent.click(await screen.findByRole('button', { name: 'Lưu bài viết' }));
    await vi.waitFor(() => expect(svc.bookmark).toHaveBeenCalledWith('p1', true));
    expect(await screen.findByRole('button', { name: 'Bỏ lưu bài viết' })).toBeTruthy();
    fireEvent.change(screen.getByLabelText('Danh mục'), { target: { value: 'c1' } });
    await vi.waitFor(() => expect(svc.publicPosts).toHaveBeenLastCalledWith({ q: '', categoryId: 'c1' }));
  });
});

describe('MyPostsSection', () => {
  it('shows status and the rejection reason; submit only from draft or rejected', async () => {
    svc.categories.mockResolvedValue([]);
    svc.myPosts.mockResolvedValue([
      mine(), mine({ id: 'm2', status: 'REJECTED', reviewNote: 'Cần viết rõ hơn' }),
      mine({ id: 'm3', status: 'PUBLISHED', hasUnpublishedChanges: true }),
    ]);
    svc.action.mockResolvedValue(mine({ status: 'PENDING_REVIEW' }));
    render(<MemoryRouter><MyPostsSection /></MemoryRouter>);
    expect(await screen.findByText('Lý do: Cần viết rõ hơn')).toBeTruthy();
    expect(screen.getAllByRole('button', { name: 'Gửi duyệt' })).toHaveLength(2);
    expect(screen.getByText(/Bản đã xuất bản vẫn hiển thị/)).toBeTruthy();
    fireEvent.click(screen.getAllByRole('button', { name: 'Gửi duyệt' })[0]);
    await vi.waitFor(() => expect(svc.action).toHaveBeenCalledWith('m1', 'submit'));
  });
});
