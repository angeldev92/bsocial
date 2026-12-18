import { describe, expect, it, vi, beforeEach } from 'vitest';
import { render, screen, waitFor } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { I18nProvider } from '@/i18n';
import { ToastProvider } from '@/components/ui/Toast';
import { ProfilePage } from '@/features/profile/ProfilePage';

const getMock = vi.fn();
let authState: { status: string; user: { id: string; username: string } | null } = {
  status: 'loading',
  user: null,
};

vi.mock('@/features/auth/AuthProvider', () => ({
  useAuth: () => authState,
}));

vi.mock('@/lib/api', () => ({
  ApiError: class ApiError extends Error {
    status = 500;
  },
  api: {
    users: {
      get: (...args: unknown[]) => getMock(...args),
      followers: () => Promise.resolve({ items: [], total: 0, limit: 20, offset: 0, has_more: false }),
      following: () => Promise.resolve({ items: [], total: 0, limit: 20, offset: 0, has_more: false }),
      follow: () => Promise.resolve({ message: 'ok' }),
      unfollow: () => Promise.resolve({ message: 'ok' }),
      block: () => Promise.resolve({ message: 'ok' }),
      unblock: () => Promise.resolve({ message: 'ok' }),
    },
    friends: {
      send: () => Promise.resolve({ message: 'ok' }),
      remove: () => Promise.resolve({ message: 'ok' }),
    },
  },
}));

function wrap() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false }, mutations: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <I18nProvider>
        <ToastProvider>
          <MemoryRouter initialEntries={['/u/nadia']}>
            <Routes>
              <Route path="/u/:username" element={<ProfilePage />} />
            </Routes>
          </MemoryRouter>
        </ToastProvider>
      </I18nProvider>
    </QueryClientProvider>,
  );
}

describe('profile page and the restored session', () => {
  beforeEach(() => {
    getMock.mockReset().mockResolvedValue({
      id: 'u1',
      username: 'nadia',
      display_name: 'Nadia Hassan',
      avatar_url: null,
      is_following: false,
      follows_you: false,
      is_private: false,
      friends_count: 1,
      friend_status: 'friends',
      followers_count: 0,
      following_count: 0,
      posts_count: 0,
      joined_at: new Date().toISOString(),
    });
    authState = { status: 'loading', user: null };
  });

  it('waits for the session before asking for the profile', async () => {
    wrap();
    await new Promise((resolve) => setTimeout(resolve, 50));
    expect(getMock).not.toHaveBeenCalled();
  });

  it('shows the friend state once the session is authenticated', async () => {
    authState = { status: 'authenticated', user: { id: 'viewer', username: 'viewer' } };
    wrap();
    await waitFor(() => expect(getMock).toHaveBeenCalledWith('nadia'));
    await screen.findByText('Nadia Hassan');
    expect(screen.getByRole('button', { name: /friends/i })).toBeInTheDocument();
  });
});
