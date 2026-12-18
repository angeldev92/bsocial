import { describe, expect, it } from 'vitest';
import { act, render, screen } from '@testing-library/react';
import { I18nProvider, useI18n } from '@/i18n';

function Probe() {
  const { t, lang, dir, formatNumber } = useI18n();
  return (
    <div>
      <span data-testid="tagline">{t('common.tagline')}</span>
      <span data-testid="lang">{lang}</span>
      <span data-testid="dir">{dir}</span>
      <span data-testid="greeting">{t('home.greeting', { name: 'Nadia' })}</span>
      <span data-testid="number">{formatNumber(1234)}</span>
    </div>
  );
}

describe('i18n', () => {
  it('starts in English, left to right', () => {
    window.localStorage.clear();
    render(
      <I18nProvider>
        <Probe />
      </I18nProvider>,
    );
    expect(screen.getByTestId('tagline').textContent).toBe('Connect. Share. Belong.');
    expect(screen.getByTestId('dir').textContent).toBe('ltr');
  });

  it('switches to Arabic and flips direction', async () => {
    window.localStorage.clear();
    function Switcher() {
      const { setLang, t } = useI18n();
      return <button onClick={() => setLang('ar')}>{t('common.arabic')}</button>;
    }
    render(
      <I18nProvider>
        <Switcher />
        <Probe />
      </I18nProvider>,
    );
    await act(async () => {
      screen.getByRole('button').click();
    });
    expect(screen.getByTestId('dir').textContent).toBe('rtl');
    expect(document.documentElement.dir).toBe('rtl');
    expect(screen.getByTestId('tagline').textContent).toBe('تواصل. شارك. انتمِ.');
  });

  it('interpolates variables and formats numbers', () => {
    window.localStorage.clear();
    render(
      <I18nProvider>
        <Probe />
      </I18nProvider>,
    );
    expect(screen.getByTestId('greeting').textContent).toBe('Welcome back, Nadia');
    expect(screen.getByTestId('number').textContent).toBe('1,234');
  });
});
