import { describe, expect, it } from 'vitest';
import { act, render, screen } from '@testing-library/react';
import { THEMES, ThemeProvider, useTheme } from '@/theme/ThemeProvider';

function Probe() {
  const { theme, setTheme, reducedMotion } = useTheme();
  return (
    <div>
      <span data-testid="theme">{theme}</span>
      <span data-testid="motion">{String(reducedMotion)}</span>
      {THEMES.map((name) => (
        <button key={name} onClick={() => setTheme(name)}>
          {name}
        </button>
      ))}
    </div>
  );
}

describe('theme provider', () => {
  it('defaults to Bsocial Dark and applies the data attribute', () => {
    window.localStorage.clear();
    render(
      <ThemeProvider>
        <Probe />
      </ThemeProvider>,
    );
    expect(screen.getByTestId('theme').textContent).toBe('bsocial-dark');
    expect(document.documentElement.dataset.theme).toBe('bsocial-dark');
  });

  it('switches between all four themes and persists the choice', async () => {
    window.localStorage.clear();
    render(
      <ThemeProvider>
        <Probe />
      </ThemeProvider>,
    );
    for (const name of THEMES) {
      await act(async () => {
        screen.getByRole('button', { name }).click();
      });
      expect(document.documentElement.dataset.theme).toBe(name);
      expect(window.localStorage.getItem('bsocial.theme')).toBe(name);
    }
    expect(THEMES).toHaveLength(4);
  });
});
