import { describe, expect, it, vi, beforeEach } from 'vitest';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { MemoryRouter } from 'react-router-dom';
import { I18nProvider } from '@/i18n';
import { ToastProvider } from '@/components/ui/Toast';
import { PostCard } from '@/features/feed/PostCard';
import { Composer } from '@/features/feed/Composer';
import type { Post } from '@/lib/types';

const reactMock = vi.fn();
const unreactMock = vi.fn();
const createMock = vi.fn();

vi.mock('@/lib/api', () => ({
  api: {
    content: {
      react: (...args: unknown[]) => reactMock(...args),
      unreact: (...args: unknown[]) => unreactMock(...args),
      create: (...args: unknown[]) => createMock(...args),
      comments: () => Promise.resolve({ items: [], next_cursor: null }),
    },
  },
}));

const post: Post = {
  id: 'p1',
  body: 'First post from the test suite',
  background: null,
  link_url: null,
  location: null,
  visibility: 'public',
  created_at: new Date('2026-12-18T10:00:00Z').toISOString(),
  edited_at: null,
  source: null,
  author: {
    id: 'u1',
    username: 'nadia',
    display_name: 'Nadia Hassan',
    avatar_url: null,
    is_following: false,
    follows_you: false,
    is_private: false,
  },
  media: [],
  reaction_count: 0,
  comment_count: 0,
  my_reaction: null,
  saved: false,
  can_edit: true,
  can_delete: true,
};

function wrap(node: React.ReactNode) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false }, mutations: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <I18nProvider>
        <ToastProvider>
          <MemoryRouter>{node}</MemoryRouter>
        </ToastProvider>
      </I18nProvider>
    </QueryClientProvider>,
  );
}

describe('post card', () => {
  beforeEach(() => {
    reactMock.mockReset();
    unreactMock.mockReset();
    createMock.mockReset();
  });

  it('shows the body, author and visibility', () => {
    wrap(<PostCard post={post} avatarUrl={null} displayName="Test Person" onRemoved={() => undefined} />);
    expect(screen.getByText('First post from the test suite')).toBeInTheDocument();
    expect(screen.getByText('Nadia Hassan')).toBeInTheDocument();
    expect(screen.getByText('Everyone')).toBeInTheDocument();
  });

  it('reacts through the API and shows the new count', async () => {
    reactMock.mockResolvedValue({ reaction_count: 1, my_reaction: 'like' });
    const user = userEvent.setup();
    wrap(<PostCard post={post} avatarUrl={null} displayName="Test Person" onRemoved={() => undefined} />);
    await user.click(screen.getByRole('button', { name: /like/i }));
    await waitFor(() => expect(reactMock).toHaveBeenCalledWith('p1', 'like'));
    await waitFor(() => expect(screen.getByRole('button', { name: /1/ })).toBeInTheDocument());
  });

  it('keeps the composer submit disabled until there is text', async () => {
    const user = userEvent.setup();
    wrap(<Composer avatarUrl={null} displayName="Test Person" onCreated={() => undefined} />);
    const submit = screen.getByRole('button', { name: /^post$/i });
    expect(submit).toBeDisabled();
    await user.type(screen.getByLabelText(/what's on your mind/i), 'Hello feed');
    expect(submit).toBeEnabled();
    await user.click(submit);
    await waitFor(() => expect(createMock).toHaveBeenCalledWith({ body: 'Hello feed', visibility: 'public', media_ids: [] }));
  });
});
