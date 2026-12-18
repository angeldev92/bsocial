import { describe, expect, it, vi, beforeEach } from 'vitest';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { MemoryRouter } from 'react-router-dom';
import { I18nProvider } from '@/i18n';
import { ToastProvider } from '@/components/ui/Toast';
import { FriendsPage } from '@/features/friends/FriendsPage';

const requestsMock = vi.fn();
const friendsMock = vi.fn();
const acceptMock = vi.fn();
const declineMock = vi.fn();

vi.mock('@/lib/api', () => ({
  ApiError: class ApiError extends Error {},
  api: {
    friends: {
      requests: () => requestsMock(),
      list: () => friendsMock(),
      accept: (...args: unknown[]) => acceptMock(...args),
      decline: (...args: unknown[]) => declineMock(...args),
      remove: () => Promise.resolve({ message: 'ok' }),
    },
  },
}));

const person = {
  id: 'u2',
  username: 'omar',
  display_name: 'Omar Fathy',
  avatar_url: null,
  is_following: false,
  follows_you: false,
  is_private: false,
};

function wrap() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false }, mutations: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <I18nProvider>
        <ToastProvider>
          <MemoryRouter>
            <FriendsPage />
          </MemoryRouter>
        </ToastProvider>
      </I18nProvider>
    </QueryClientProvider>,
  );
}

describe('friends page', () => {
  beforeEach(() => {
    requestsMock.mockReset().mockResolvedValue({
      incoming: [{ id: 'req1', user: person, created_at: new Date().toISOString() }],
      outgoing: [],
    });
    friendsMock.mockReset().mockResolvedValue({ items: [], total: 0, limit: 50, offset: 0, has_more: false });
    acceptMock.mockReset().mockResolvedValue({ message: 'ok' });
    declineMock.mockReset().mockResolvedValue({ message: 'ok' });
  });

  it('lists an incoming request and accepts it', async () => {
    const user = userEvent.setup();
    wrap();
    await screen.findByText('Omar Fathy');
    await user.click(screen.getByRole('button', { name: /accept/i }));
    await waitFor(() => expect(acceptMock).toHaveBeenCalledWith('req1'));
  });

  it('shows the empty state when there are no friends', async () => {
    wrap();
    await screen.findByText(/no friends yet/i);
  });
});
