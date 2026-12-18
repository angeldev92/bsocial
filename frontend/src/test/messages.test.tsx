import { describe, expect, it, vi, beforeEach } from 'vitest';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { MemoryRouter } from 'react-router-dom';
import { I18nProvider } from '@/i18n';
import { ToastProvider } from '@/components/ui/Toast';
import { MessagesPage } from '@/features/messages/MessagesPage';

const listMock = vi.fn();
const messagesMock = vi.fn();
const sendMock = vi.fn();
const markReadMock = vi.fn();

vi.mock('@/features/auth/AuthProvider', () => ({
  useAuth: () => ({
    user: { id: 'me', username: 'me', display_name: 'Me', avatar_url: null },
    status: 'authenticated',
  }),
}));

vi.mock('@/lib/api', () => ({
  getAccessToken: () => null,
  api: {
    conversations: {
      list: () => listMock(),
      messages: () => messagesMock(),
      send: (...args: unknown[]) => sendMock(...args),
      markRead: (...args: unknown[]) => markReadMock(...args),
    },
  },
}));

const other = {
  id: 'u2',
  username: 'omar',
  display_name: 'Omar Fathy',
  avatar_url: null,
  is_following: true,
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
            <MessagesPage />
          </MemoryRouter>
        </ToastProvider>
      </I18nProvider>
    </QueryClientProvider>,
  );
}

describe('messages page', () => {
  beforeEach(() => {
    listMock.mockReset().mockResolvedValue({
      items: [
        {
          id: 'c1',
          kind: 'direct',
          title: null,
          participants: [other],
          last_message: null,
          unread: 2,
          last_message_at: new Date().toISOString(),
          created_at: new Date().toISOString(),
        },
      ],
      total: 1,
      limit: 30,
      offset: 0,
      has_more: false,
    });
    messagesMock.mockReset().mockResolvedValue({
      items: [
        {
          id: 'm1',
          conversation_id: 'c1',
          sender: other,
          body: 'first message',
          media: null,
          created_at: new Date().toISOString(),
          is_mine: false,
        },
      ],
      has_more: false,
    });
    sendMock.mockReset().mockResolvedValue({});
    markReadMock.mockReset().mockResolvedValue({ message: 'ok' });
  });

  it('lists the conversation and opens its messages', async () => {
    wrap();
    await screen.findAllByText('Omar Fathy');
    expect(await screen.findByText('first message')).toBeInTheDocument();
    await waitFor(() => expect(markReadMock).toHaveBeenCalledWith('c1'));
  });

  it('sends the draft over the API', async () => {
    wrap();
    await screen.findByText('first message');
    fireEvent.change(screen.getByPlaceholderText(/write a message/i), { target: { value: 'hello there' } });
    fireEvent.submit(screen.getByRole('button', { name: /send/i }).closest('form')!);
    await waitFor(() => expect(sendMock).toHaveBeenCalledWith('c1', 'hello there'));
  });
});
