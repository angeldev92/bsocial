import { describe, expect, it, vi, beforeEach } from 'vitest';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { I18nProvider } from '@/i18n';
import { ToastProvider } from '@/components/ui/Toast';
import { PageDetailPage, PagesPage } from '@/features/pages/PagesPage';
import type { SocialPage } from '@/lib/types';

const listMock = vi.fn();
const bySlugMock = vi.fn();
const postsMock = vi.fn();
const followMock = vi.fn();
const analyticsMock = vi.fn();
const teamMock = vi.fn();
const createPostMock = vi.fn();

vi.mock('@/features/auth/AuthProvider', () => ({
  useAuth: () => ({ user: { id: 'me', username: 'me' }, status: 'authenticated' }),
}));

vi.mock('@/lib/api', () => ({
  ApiError: class ApiError extends Error {},
  api: {
    pages: {
      list: () => listMock(),
      bySlug: () => bySlugMock(),
      posts: () => postsMock(),
      follow: (...args: unknown[]) => followMock(...args),
      unfollow: (...args: unknown[]) => followMock(...args),
      analytics: () => analyticsMock(),
      team: () => teamMock(),
      createPost: (...args: unknown[]) => createPostMock(...args),
      create: () => Promise.resolve({}),
    },
    content: { comments: () => Promise.resolve({ items: [], next_cursor: null }) },
    savePost: () => Promise.resolve({ saved: true }),
  },
}));

const basePage: SocialPage = {
  id: 'pg1',
  slug: 'nile-roast',
  name: 'Nile Coffee Roasters',
  category: 'business',
  about: 'Small roastery in Alexandria.',
  website: null,
  location: 'Alexandria',
  accent: '#8b5cf6',
  created_at: new Date('2026-12-18T09:00:00Z').toISOString(),
  follower_count: 12,
  post_count: 1,
  my_role: null,
  is_following: false,
  can_manage: false,
  can_post: false,
  avatar: null,
  cover: null,
};

function wrap(path = '/pages/nile-roast') {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false }, mutations: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <I18nProvider>
        <ToastProvider>
          <MemoryRouter initialEntries={[path]}>
            <Routes>
              <Route path="/pages" element={<PagesPage />} />
              <Route path="/pages/:slug" element={<PageDetailPage />} />
            </Routes>
          </MemoryRouter>
        </ToastProvider>
      </I18nProvider>
    </QueryClientProvider>,
  );
}

describe('pages', () => {
  beforeEach(() => {
    listMock.mockReset().mockResolvedValue({ items: [basePage], total: 1, limit: 20, offset: 0 });
    bySlugMock.mockReset().mockResolvedValue(basePage);
    postsMock.mockReset().mockResolvedValue({ items: [], next_cursor: null });
    followMock.mockReset().mockResolvedValue({ ...basePage, is_following: true, follower_count: 13 });
    analyticsMock.mockReset().mockResolvedValue({
      followers: 12,
      new_followers_7d: 3,
      posts: 1,
      reactions: 4,
      comments: 2,
      top_posts: [],
    });
    teamMock.mockReset().mockResolvedValue({ items: [], total: 0 });
    createPostMock.mockReset().mockResolvedValue({ items: [], next_cursor: null });
  });

  it('lists pages with their category and follower count', async () => {
    wrap('/pages');
    expect(await screen.findByText('Nile Coffee Roasters')).toBeInTheDocument();
    expect(screen.getByText(/12 followers/)).toBeInTheDocument();
  });

  it('offers follow to a visitor and never shows the team tools', async () => {
    wrap();
    const follow = await screen.findByRole('button', { name: /follow/i });
    fireEvent.click(follow);
    await waitFor(() => expect(followMock).toHaveBeenCalledWith('pg1'));
    expect(screen.queryByText(/analytics/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/page team/i)).not.toBeInTheDocument();
  });

  it('shows the analytics and the team to the page owner', async () => {
    bySlugMock.mockResolvedValue({ ...basePage, my_role: 'owner', can_manage: true, can_post: true });
    wrap();
    expect(await screen.findByText(/analytics/i)).toBeInTheDocument();
    expect(screen.getByText(/page team/i)).toBeInTheDocument();
    expect(screen.getByPlaceholderText(/write something as the page/i)).toBeInTheDocument();
    expect(await screen.findByText('New this week')).toBeInTheDocument();
  });
});
