import { describe, expect, it, vi, beforeEach } from 'vitest';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { MemoryRouter } from 'react-router-dom';
import { I18nProvider } from '@/i18n';
import { ToastProvider } from '@/components/ui/Toast';
import { MessagesPage } from '@/features/messages/MessagesPage';

const listMock = vi.fn();
const messagesMock = vi.fn();
const sendMock = vi.fn();
const markReadMock = vi.fn();
const requestsMock = vi.fn();
const sentMock = vi.fn();
const acceptMock = vi.fn();
const declineMock = vi.fn();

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
      requests: (direction: 'incoming' | 'outgoing' = 'incoming') =>
        direction === 'outgoing' ? sentMock() : requestsMock(),
      accept: (...args: unknown[]) => acceptMock(...args),
      decline: (...args: unknown[]) => declineMock(...args),
    },
    stickers: {
      list: () =>
        Promise.resolve({
          set: 'fluent-color',
          licence: 'MIT',
          source: 'test',
          items: [
            { id: '1f389', name: 'party popper', group: 'Activities', url: '/stickers/1f389.svg' },
          ],
        }),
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
          request_status: 'accepted',
          requested_by: null,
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
    requestsMock.mockReset().mockResolvedValue({
      items: [],
      total: 0,
      limit: 20,
      offset: 0,
      has_more: false,
    });
    sentMock.mockReset().mockResolvedValue({ items: [], total: 0, limit: 20, offset: 0, has_more: false });
    acceptMock.mockReset().mockResolvedValue({});
    declineMock.mockReset().mockResolvedValue({ message: 'Request declined' });
  });

  it('lists the conversation and opens its messages', async () => {
    wrap();
    await screen.findAllByText('Omar Fathy');
    expect(await screen.findByText('first message')).toBeInTheDocument();
    await waitFor(() => expect(markReadMock).toHaveBeenCalledWith('c1'));
  });

  it('shows a pending request with accept and decline, and accepts it', async () => {
    requestsMock.mockResolvedValue({
      items: [
        {
          id: 'r1',
          kind: 'direct',
          request_status: 'requested',
          requested_by: 'u3',
          title: null,
          participants: [
            {
              id: 'u3',
              username: 'stranger',
              display_name: 'Stranger Person',
              avatar_url: null,
              is_following: false,
              follows_you: false,
              is_private: false,
            },
          ],
          last_message: null,
          unread: 0,
          last_message_at: new Date().toISOString(),
          created_at: new Date().toISOString(),
        },
      ],
      total: 1,
      limit: 20,
      offset: 0,
      has_more: false,
    });
    wrap();
    expect(await screen.findByText(/Requests · 1/)).toBeInTheDocument();
    fireEvent.click(screen.getAllByRole('button', { name: /^accept$/i })[0]);
    await waitFor(() => expect(acceptMock).toHaveBeenCalledWith('r1'));
  });

  it('lists a sent request as waiting, with no accept button of its own', async () => {
    sentMock.mockResolvedValue({
      items: [
        {
          id: 'r3',
          kind: 'direct',
          request_status: 'requested',
          requested_by: 'me',
          title: null,
          participants: [other],
          last_message: null,
          unread: 0,
          last_message_at: new Date().toISOString(),
          created_at: new Date().toISOString(),
        },
      ],
      total: 1,
      limit: 20,
      offset: 0,
      has_more: false,
    });
    wrap();
    expect(await screen.findByText(/Sent requests · 1/)).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /^accept$/i })).not.toBeInTheDocument();
  });

  it('keeps the composer closed for the recipient of a request', async () => {
    listMock.mockResolvedValue({
      items: [
        {
          id: 'r2',
          kind: 'direct',
          request_status: 'requested',
          requested_by: 'u3',
          title: null,
          participants: [other],
          last_message: null,
          unread: 0,
          last_message_at: new Date().toISOString(),
          created_at: new Date().toISOString(),
        },
      ],
      total: 1,
      limit: 30,
      offset: 0,
      has_more: false,
    });
    wrap();
    await screen.findByText('first message');
    expect(screen.getByPlaceholderText(/accept it to reply/i)).toBeDisabled();
    expect(screen.getByRole('button', { name: /^send$/i })).toBeDisabled();
  });

  it('says the inbox is empty once, not twice', async () => {
    listMock.mockResolvedValue({ items: [], total: 0, limit: 30, offset: 0, has_more: false });
    wrap();
    expect(await screen.findAllByText(/no conversations yet/i)).toHaveLength(1);
    expect(screen.queryByText(/choose a conversation/i)).not.toBeInTheDocument();
  });

  it('puts an emoji into the draft at the caret', async () => {
    wrap();
    await screen.findByText('first message');
    const field = screen.getByPlaceholderText(/write a message/i) as HTMLInputElement;
    fireEvent.change(field, { target: { value: 'hello' } });
    fireEvent.click(screen.getByRole('button', { name: /^emoji$/i }));
    fireEvent.click(await screen.findByRole('button', { name: '🎉' }));
    expect(field.value).toBe('hello🎉');
  });

  it('sends a sticker as a message of its own', async () => {
    wrap();
    await screen.findByText('first message');
    fireEvent.click(screen.getByRole('button', { name: /stickers/i }));
    const sticker = await screen.findByRole('button', { name: /party/i });
    fireEvent.click(sticker);
    await waitFor(() => expect(sendMock).toHaveBeenCalledWith('c1', '', null, '1f389', null));
  });

  it('sends the draft over the API', async () => {
    wrap();
    await screen.findByText('first message');
    fireEvent.change(screen.getByPlaceholderText(/write a message/i), { target: { value: 'hello there' } });
    fireEvent.submit(screen.getByRole('button', { name: /send/i }).closest('form')!);
    await waitFor(() => expect(sendMock).toHaveBeenCalledWith('c1', 'hello there', null, null, null));
  });

  it('shows the quoted line when a message answers another', async () => {
    messagesMock.mockResolvedValue({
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
        {
          id: 'm2',
          conversation_id: 'c1',
          sender: { ...other, id: 'me', username: 'me', display_name: 'Me' },
          body: 'answering you',
          media: null,
          reply_to: { id: 'm1', sender_username: 'omar', excerpt: 'first message' },
          created_at: new Date().toISOString(),
          is_mine: true,
        },
      ],
      has_more: false,
    });
    wrap();
    await screen.findByText('answering you');
    expect(screen.getAllByText('@omar').length).toBeGreaterThan(0);
    expect(screen.getAllByText('first message').length).toBeGreaterThan(1);
  });

  it('sends a reply with the id of the message it answers', async () => {
    const user = userEvent.setup();
    wrap();
    await screen.findByText('first message');
    await user.click(screen.getByRole('button', { name: /^reply$/i }));
    expect(await screen.findByText(/replying to omar fathy/i)).toBeInTheDocument();
    fireEvent.change(screen.getByPlaceholderText(/write a message/i), { target: { value: 'on it' } });
    fireEvent.submit(screen.getByRole('button', { name: /send/i }).closest('form')!);
    await waitFor(() => expect(sendMock).toHaveBeenCalledWith('c1', 'on it', null, null, 'm1'));
  });
});
