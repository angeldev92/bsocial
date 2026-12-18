import { describe, expect, it, vi } from 'vitest';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { LoginPage } from '@/features/auth/LoginPage';
import { I18nProvider } from '@/i18n';
import { ThemeProvider } from '@/theme/ThemeProvider';

const loginMock = vi.fn().mockResolvedValue({ id: 'u1' });

vi.mock('@/features/auth/AuthProvider', () => ({
  useAuth: () => ({ login: loginMock, status: 'anonymous', user: null }),
}));

function renderPage() {
  return render(
    <I18nProvider>
      <ThemeProvider>
        <MemoryRouter initialEntries={['/login']}>
          <LoginPage />
        </MemoryRouter>
      </ThemeProvider>
    </I18nProvider>,
  );
}

describe('login form', () => {
  it('rejects an invalid email before calling the API', async () => {
    const user = userEvent.setup();
    renderPage();
    await user.type(screen.getByLabelText(/email address/i), 'not-an-email');
    await user.type(screen.getByLabelText(/^password$/i), 'secret');
    await user.click(screen.getByRole('button', { name: /sign in/i }));
    await waitFor(() => expect(loginMock).not.toHaveBeenCalled());
  });

  it('submits valid credentials', async () => {
    const user = userEvent.setup();
    renderPage();
    await user.type(screen.getByLabelText(/email address/i), 'nadia@example.com');
    await user.type(screen.getByLabelText(/^password$/i), 'Str0ngPassw0rd!');
    await user.click(screen.getByRole('button', { name: /sign in/i }));
    await waitFor(() =>
      expect(loginMock).toHaveBeenCalledWith(
        expect.objectContaining({ email: 'nadia@example.com', password: 'Str0ngPassw0rd!' }),
      ),
    );
  });
});
