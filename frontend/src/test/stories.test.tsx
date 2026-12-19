import { describe, expect, it, vi, beforeEach } from 'vitest';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { MemoryRouter } from 'react-router-dom';
import { I18nProvider } from '@/i18n';
import { ToastProvider } from '@/components/ui/Toast';
import { Stories } from '@/features/stories/Stories';

const trayMock = vi.fn();
const createMock = vi.fn();
const viewMock = vi.fn();

vi.mock('@/features/auth/AuthProvider', () => ({
  useAuth: () => ({
    user: { id: 'me', username: 'me', display_name: 'Me', avatar_url: null },
    status: 'authenticated',
  }),
}));

vi.mock('@/lib/api', () => ({
  ApiError: class ApiError extends Error {},
  api: {
    stories: {
      tray: () => trayMock(),
      create: (...args: unknown[]) => createMock(...args),
      view: (...args: unknown[]) => viewMock(...args),
      remove: () => Promise.resolve({ message: 'ok' }),
    },
    content: { uploadAttachment: () => Promise.resolve({ id: 'm1' }) },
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
            <Stories />
          </MemoryRouter>
        </ToastProvider>
      </I18nProvider>
    </QueryClientProvider>,
  );
}

describe('stories tray', () => {
  beforeEach(() => {
    trayMock.mockReset().mockResolvedValue({
      items: [
        {
          author: other,
          all_seen: false,
          stories: [
            {
              id: 's1',
              body: 'hello world',
              background: null,
              media: null,
              created_at: new Date().toISOString(),
              expires_at: new Date(Date.now() + 3600_000).toISOString(),
              seen: false,
              view_count: 0,
              is_mine: false,
            },
          ],
        },
      ],
    });
    createMock.mockReset().mockResolvedValue({ id: 'new' });
    viewMock.mockReset().mockResolvedValue({ message: 'ok' });
  });

  it('shows the story itself in the tray, then opens it', async () => {
    const user = userEvent.setup();
    wrap();
    await screen.findByText('Omar Fathy');
    // The tray preview carries the story's own words before anything is opened.
    const tray = screen.getAllByText('hello world');
    expect(tray.length).toBeGreaterThan(0);
    expect(viewMock).not.toHaveBeenCalled();
    await user.click(screen.getByText('Omar Fathy'));
    await waitFor(() => expect(viewMock).toHaveBeenCalledWith('s1'));
    expect(screen.getAllByText('hello world').length).toBeGreaterThan(1);
  });

  it('puts the story picture in the tray, not the author avatar', async () => {
    trayMock.mockResolvedValue({
      items: [
        {
          author: other,
          all_seen: false,
          stories: [
            {
              id: 's2',
              body: null,
              background: null,
              media: { id: 'm2', url: '/api/v1/media/m2', width: 1080, height: 1920, thumbnail_url: null, kind: 'image' },
              created_at: new Date().toISOString(),
              expires_at: new Date(Date.now() + 3600_000).toISOString(),
              seen: false,
              view_count: 0,
              is_mine: false,
            },
          ],
        },
      ],
    });
    wrap();
    await screen.findByText('Omar Fathy');
    const tile = document.querySelector('img[src="/api/v1/media/m2"]');
    expect(tile).not.toBeNull();
  });

  it('publishes a text story from the composer', async () => {
    const user = userEvent.setup();
    wrap();
    await screen.findByText('Your story');
    await user.click(screen.getByText('Your story'));
    fireEvent.change(screen.getByPlaceholderText(/say something/i), { target: { value: 'my first story' } });
    await user.click(screen.getByRole('button', { name: /share story/i }));
    await waitFor(() => expect(createMock).toHaveBeenCalledWith({ body: 'my first story', media_id: null }));
  });
});
