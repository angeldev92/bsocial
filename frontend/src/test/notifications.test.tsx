import { describe, expect, it, vi, beforeEach } from 'vitest';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { MemoryRouter } from 'react-router-dom';
import { I18nProvider } from '@/i18n';
import { ToastProvider } from '@/components/ui/Toast';
import { NotificationsPage } from '@/features/notifications/NotificationsPage';

const listMock = vi.fn();
const readAllMock = vi.fn();
const readMock = vi.fn();
const prefsMock = vi.fn();
const updatePrefMock = vi.fn();

vi.mock('@/lib/api', () => ({
  api: {
    notifications: {
      list: () => listMock(),
      readAll: () => readAllMock(),
      read: (...args: unknown[]) => readMock(...args),
      preferences: () => prefsMock(),
      updatePreference: (...args: unknown[]) => updatePrefMock(...args),
    },
  },
}));

const actor = {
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
            <NotificationsPage />
          </MemoryRouter>
        </ToastProvider>
      </I18nProvider>
    </QueryClientProvider>,
  );
}

describe('notifications page', () => {
  beforeEach(() => {
    listMock.mockReset().mockResolvedValue({
      items: [
        {
          id: 'n1',
          type: 'comment',
          actor,
          target_type: 'post',
          target_id: 'p1',
          payload: { excerpt: 'nice one' },
          read_at: null,
          created_at: new Date().toISOString(),
        },
      ],
      total: 1,
      unread: 1,
      limit: 30,
      offset: 0,
      has_more: false,
    });
    readAllMock.mockReset().mockResolvedValue({ message: '1 notifications marked as read' });
    readMock.mockReset().mockResolvedValue({});
    prefsMock.mockReset().mockResolvedValue([
      { type: 'reaction', in_app: true, email: false },
      { type: 'comment', in_app: true, email: false },
    ]);
    updatePrefMock.mockReset().mockResolvedValue({ type: 'reaction', in_app: false, email: false });
  });

  it('shows a notification with its actor and excerpt', async () => {
    wrap();
    await screen.findByText('Omar Fathy');
    expect(screen.getAllByText(/commented on your post/i).length).toBeGreaterThan(0);
    expect(screen.getByText(/nice one/)).toBeInTheDocument();
  });

  it('marks everything read from the header action', async () => {
    const user = userEvent.setup();
    wrap();
    await screen.findByText('Omar Fathy');
    await user.click(screen.getByRole('button', { name: /mark all as read/i }));
    await waitFor(() => expect(readAllMock).toHaveBeenCalled());
  });

  it('turns a notification type off from the settings list', async () => {
    const user = userEvent.setup();
    wrap();
    await screen.findByText('Omar Fathy');
    const switches = screen.getAllByRole('switch');
    await user.click(switches[0]);
    await waitFor(() => expect(updatePrefMock).toHaveBeenCalledWith('reaction', { in_app: false }));
  });
});
