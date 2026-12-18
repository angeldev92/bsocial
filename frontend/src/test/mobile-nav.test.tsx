import { describe, expect, it } from 'vitest';
import { fireEvent, render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { I18nProvider } from '@/i18n';
import { MobileNav, type NavItem } from '@/components/layout/MobileNav';

const items: NavItem[] = [
  { to: '/home', label: 'Home', icon: <span /> },
  { to: '/discover', label: 'Discover', icon: <span /> },
  { to: '/search', label: 'Search', icon: <span /> },
  { to: '/reels', label: 'Reels', icon: <span /> },
  { to: '/messages', label: 'Messages', icon: <span /> },
  { to: '/groups', label: 'Groups', icon: <span /> },
  { to: '/pages', label: 'Pages', icon: <span /> },
  { to: '/friends', label: 'Friends', icon: <span /> },
  { to: '/u/nour', label: 'Profile', icon: <span /> },
  { to: '/settings', label: 'Settings', icon: <span /> },
];

function wrap() {
  return render(
    <I18nProvider>
      <MemoryRouter>
        <MobileNav items={items} />
      </MemoryRouter>
    </I18nProvider>,
  );
}

describe('phone navigation', () => {
  it('keeps five everyday destinations in the bar, each with a spoken name', () => {
    wrap();
    for (const label of ['Home', 'Discover', 'Search', 'Reels', 'Messages']) {
      expect(screen.getByRole('link', { name: label })).toBeInTheDocument();
    }
    // the crowded row is gone: the rest is behind More, not squeezed into the bar
    expect(screen.queryByRole('link', { name: 'Settings' })).not.toBeInTheDocument();
  });

  it('reaches every other destination through More', () => {
    wrap();
    fireEvent.click(screen.getByRole('button', { name: /^more$/i }));
    for (const label of ['Groups', 'Pages', 'Friends', 'Settings']) {
      expect(screen.getByRole('link', { name: label })).toBeInTheDocument();
    }
  });

  it('closes the sheet again, and says so to a screen reader', () => {
    wrap();
    const more = screen.getByRole('button', { name: /^more$/i });
    fireEvent.click(more);
    expect(more).toHaveAttribute('aria-expanded', 'true');
    const close = screen.getByRole('button', { name: /close menu/i });
    fireEvent.click(close);
    expect(screen.queryByRole('link', { name: 'Settings' })).not.toBeInTheDocument();
    expect(screen.getByRole('button', { name: /^more$/i })).toHaveAttribute('aria-expanded', 'false');
  });
});
