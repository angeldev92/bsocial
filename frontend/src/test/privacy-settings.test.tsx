import { describe, expect, it, vi, beforeEach } from 'vitest';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { I18nProvider } from '@/i18n';
import { ToastProvider } from '@/components/ui/Toast';
import { PrivacySettingsPage } from '@/features/settings/PrivacySettingsPage';

const updateSettingsMock = vi.fn();
const updateProfileMock = vi.fn();
const blocksMock = vi.fn();
const setUserMock = vi.fn();

const me = {
  id: 'me',
  username: 'me',
  email: 'me@example.com',
  settings: {
    language: 'en',
    theme: 'bsocial-dark',
    reduced_motion: false,
    email_notifications: true,
    who_can_follow: 'everyone',
    who_can_message: 'everyone',
    who_can_comment: 'everyone',
    who_can_see_friends: 'everyone',
    discoverable: true,
    show_activity_status: true,
  },
  profile: { visibility: 'public' },
};

vi.mock('@/features/auth/AuthProvider', () => ({
  useAuth: () => ({ user: me, setUser: setUserMock, status: 'authenticated' }),
}));

vi.mock('@/lib/api', () => ({
  ApiError: class ApiError extends Error {},
  api: {
    me: {
      updateSettings: (...args: unknown[]) => updateSettingsMock(...args),
      updateProfile: (...args: unknown[]) => updateProfileMock(...args),
      blocks: () => blocksMock(),
    },
    users: { unblock: vi.fn() },
  },
}));

function wrap() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false }, mutations: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <I18nProvider>
        <ToastProvider>
          <PrivacySettingsPage />
        </ToastProvider>
      </I18nProvider>
    </QueryClientProvider>,
  );
}

beforeEach(() => {
  updateSettingsMock.mockReset();
  updateProfileMock.mockReset();
  setUserMock.mockReset();
  blocksMock.mockResolvedValue([]);
  updateSettingsMock.mockImplementation(async (patch: Record<string, unknown>) => ({ ...me.settings, ...patch }));
  updateProfileMock.mockImplementation(async (patch: Record<string, unknown>) => ({
    ...me,
    profile: { ...me.profile, ...patch },
  }));
});

describe('privacy settings', () => {
  it('saves the comment audience through the real settings endpoint', async () => {
    const user = userEvent.setup();
    wrap();
    const select = await screen.findByLabelText(/Who can comment on your posts/i);
    await user.selectOptions(select, 'nobody');
    await waitFor(() => expect(updateSettingsMock).toHaveBeenCalledWith({ who_can_comment: 'nobody' }));
  });

  it('saves friend-list visibility and the discovery switch', async () => {
    const user = userEvent.setup();
    wrap();
    const select = await screen.findByLabelText(/Who can see your friends/i);
    await user.selectOptions(select, 'only_me');
    await waitFor(() => expect(updateSettingsMock).toHaveBeenCalledWith({ who_can_see_friends: 'only_me' }));

    const toggle = screen.getByRole('switch', { name: /Let people find me in search/i });
    await user.click(toggle);
    await waitFor(() => expect(updateSettingsMock).toHaveBeenCalledWith({ discoverable: false }));
  });

  it('changes profile visibility through the profile endpoint, not the settings one', async () => {
    const user = userEvent.setup();
    wrap();
    const select = await screen.findByLabelText(/Profile visibility/i);
    await user.selectOptions(select, 'private');
    await waitFor(() => expect(updateProfileMock).toHaveBeenCalledWith({ visibility: 'private' }));
    expect(updateSettingsMock).not.toHaveBeenCalled();
  });
});
