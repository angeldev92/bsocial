import { describe, expect, it, vi } from 'vitest';
import { render, screen } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { I18nProvider } from '@/i18n';
import { ThemeProvider } from '@/theme/ThemeProvider';
import { LandingPage } from '@/features/landing/LandingPage';

let authStatus = 'guest';

vi.mock('@/features/auth/AuthProvider', () => ({
  useAuth: () => ({ status: authStatus, user: null }),
}));

function wrap() {
  return render(
    <ThemeProvider>
      <I18nProvider>
        <MemoryRouter initialEntries={['/']}>
          <Routes>
            <Route path="/" element={<LandingPage />} />
            <Route path="/home" element={<p>the feed</p>} />
          </Routes>
        </MemoryRouter>
      </I18nProvider>
    </ThemeProvider>,
  );
}

describe('landing page', () => {
  it('shows the running app and the way in', () => {
    authStatus = 'guest';
    wrap();
    expect(screen.getByRole('heading', { level: 1 })).toBeInTheDocument();
    const shot = document.querySelector('img[src="/brand/app-home.png"]');
    expect(shot).not.toBeNull();
    expect(screen.getByRole('link', { name: /create your account/i })).toHaveAttribute('href', '/register');
  });

  it('sends someone who is already signed in to the feed', () => {
    authStatus = 'authenticated';
    wrap();
    expect(screen.getByText('the feed')).toBeInTheDocument();
  });
});
