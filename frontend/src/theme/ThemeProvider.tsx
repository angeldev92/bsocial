import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from 'react';

export const THEMES = ['bsocial-dark', 'bsocial-light', 'midnight', 'ember'] as const;
export type ThemeName = (typeof THEMES)[number];

interface ThemeValue {
  theme: ThemeName;
  reducedMotion: boolean;
  setTheme: (theme: ThemeName) => void;
  setReducedMotion: (value: boolean) => void;
}

const THEME_KEY = 'bsocial.theme';
const MOTION_KEY = 'bsocial.reducedMotion';
const ThemeContext = createContext<ThemeValue | null>(null);

function readTheme(): ThemeName {
  const stored = typeof window !== 'undefined' ? window.localStorage.getItem(THEME_KEY) : null;
  return THEMES.includes(stored as ThemeName) ? (stored as ThemeName) : 'bsocial-dark';
}

export function ThemeProvider({ children }: { children: ReactNode }) {
  const [theme, setThemeState] = useState<ThemeName>(readTheme);
  const [reducedMotion, setReducedMotionState] = useState<boolean>(
    () => (typeof window !== 'undefined' ? window.localStorage.getItem(MOTION_KEY) === 'true' : false),
  );

  useEffect(() => {
    document.documentElement.dataset.theme = theme;
    document.documentElement.style.colorScheme = theme === 'bsocial-light' ? 'light' : 'dark';
    window.localStorage.setItem(THEME_KEY, theme);
  }, [theme]);

  useEffect(() => {
    document.documentElement.dataset.reducedMotion = String(reducedMotion);
    window.localStorage.setItem(MOTION_KEY, String(reducedMotion));
  }, [reducedMotion]);

  const setTheme = useCallback((next: ThemeName) => setThemeState(next), []);
  const setReducedMotion = useCallback((next: boolean) => setReducedMotionState(next), []);

  const value = useMemo<ThemeValue>(
    () => ({ theme, reducedMotion, setTheme, setReducedMotion }),
    [theme, reducedMotion, setTheme, setReducedMotion],
  );

  return <ThemeContext.Provider value={value}>{children}</ThemeContext.Provider>;
}

export function useTheme(): ThemeValue {
  const context = useContext(ThemeContext);
  if (!context) throw new Error('useTheme must be used inside ThemeProvider');
  return context;
}
