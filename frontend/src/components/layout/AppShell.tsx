import { useState, type ReactNode } from 'react';
import { NavLink, useNavigate } from 'react-router-dom';
import { Clapperboard, Compass, Flag, Globe2, Search, Home, LogOut, MessageSquare, Palette, Settings, Shield, ShieldCheck, User as UserIcon, Users } from 'lucide-react';
import { Brand } from './Brand';
import { MobileNav } from './MobileNav';
import { NotificationBell } from '@/features/notifications/NotificationBell';
import { LegalGate } from '@/features/legal/LegalGate';
import { Avatar } from '@/components/ui/Avatar';
import { useAuth } from '@/features/auth/AuthProvider';
import { useI18n } from '@/i18n';
import { useTheme, THEMES } from '@/theme/ThemeProvider';
import { cn } from '@/lib/utils';

interface ShellNavItem {
  to: string;
  label: string;
  short?: string;
  icon: ReactNode;
}

export function AppShell({ children }: { children: ReactNode }) {
  const { user, logout } = useAuth();
  const { t } = useI18n();
  const { theme, setTheme } = useTheme();
  const navigate = useNavigate();
  const [menuOpen, setMenuOpen] = useState(false);

  const items: ShellNavItem[] = [
    { to: '/home', label: t('nav.home'), icon: <Home className="h-5 w-5" /> },
    { to: '/discover', label: t('nav.discover'), icon: <Compass className="h-5 w-5" /> },
    { to: '/search', label: t('nav.search'), icon: <Search className="h-5 w-5" /> },
    { to: '/reels', label: t('nav.reels'), icon: <Clapperboard className="h-5 w-5" /> },
    { to: '/groups', label: t('nav.groups'), icon: <Globe2 className="h-5 w-5" /> },
    { to: '/pages', label: t('nav.pages'), icon: <Flag className="h-5 w-5" /> },
    { to: '/friends', label: t('nav.friends'), icon: <Users className="h-5 w-5" /> },
    {
      to: '/messages',
      label: t('nav.messages'),
      short: t('nav.messagesShort'),
      icon: <MessageSquare className="h-5 w-5" />,
    },
    { to: user ? `/u/${user.username}` : '/login', label: t('nav.profile'), icon: <UserIcon className="h-5 w-5" /> },
    { to: '/settings', label: t('nav.settings'), icon: <Settings className="h-5 w-5" /> },
  ];
  if (user?.role === 'admin') {
    items.push({ to: '/admin', label: t('nav.admin'), icon: <Shield className="h-5 w-5" /> });
  }
  if (user?.role === 'admin' || user?.role === 'moderator') {
    items.push({ to: '/moderation', label: t('nav.moderation'), icon: <ShieldCheck className="h-5 w-5" /> });
  }

  const cycleTheme = () => {
    const index = THEMES.indexOf(theme);
    setTheme(THEMES[(index + 1) % THEMES.length]);
  };

  const handleSignOut = async () => {
    await logout();
    navigate('/');
  };

  return (
    <div className="min-h-screen">
      {/* The very first thing a keyboard reaches: it has to come before the sidebar in the
          document, or the first Tab lands on the sidebar instead. */}
      <a
        href="#main"
        className="sr-only focus:not-sr-only focus:fixed focus:start-4 focus:top-4 focus:z-50 focus:rounded-lg focus:bg-surface focus:px-4 focus:py-2 focus:text-sm focus:font-semibold focus:text-text focus:shadow-lg"
      >
        {t('common.skipToContent')}
      </a>

      <aside className="fixed inset-y-0 start-0 z-30 hidden w-64 flex-col border-e bg-bg-soft/80 px-4 py-6 backdrop-blur lg:flex">
        <Brand />
        <nav className="mt-8 flex flex-1 flex-col gap-0.5" aria-label={t('nav.primary')}>
          {items.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              className={({ isActive }) => cn('nav-item', isActive && 'nav-item-active')}
            >
              {item.icon}
              <span>{item.label}</span>
            </NavLink>
          ))}
        </nav>

        <div className="mt-6 space-y-3">
          {user ? <NotificationBell /> : null}
          <button type="button" onClick={cycleTheme} className="nav-item w-full" title={t('common.theme')}>
            <Palette className="h-5 w-5" />
            <span>{t(`themes.${theme}`)}</span>
          </button>
          {user ? (
            <div className="card p-3">
              <div className="flex items-center gap-2.5">
                <Avatar src={user.avatar_url} name={user.display_name} size="md" />
                <div className="min-w-0 flex-1">
                  <p className="truncate text-body font-semibold">{user.display_name}</p>
                  <p className="truncate text-meta text-muted"><bdi className="handle">@{user.username}</bdi></p>
                </div>
              </div>
              <button
                type="button"
                onClick={handleSignOut}
                className="mt-3 flex w-full items-center justify-center gap-2 rounded-xl border px-3 py-2 text-xs font-semibold text-muted transition hover:text-text"
              >
                <LogOut className="h-3.5 w-3.5" />
                {t('nav.signOut')}
              </button>
            </div>
          ) : null}
        </div>
      </aside>

      <header className="sticky top-0 z-20 flex items-center justify-between gap-3 border-b bg-bg/85 px-4 py-3 backdrop-blur lg:hidden">
        <Brand compact />
        <div className="flex items-center gap-2">
          <NotificationBell compact />
          <button type="button" onClick={cycleTheme} className="btn btn-ghost btn-sm" aria-label={t('common.theme')}>
            <Palette className="h-4 w-4" />
          </button>
          {user ? (
            <button type="button" onClick={() => setMenuOpen((open) => !open)} aria-expanded={menuOpen}>
              <Avatar src={user.avatar_url} name={user.display_name} size="sm" />
            </button>
          ) : (
            <NavLink to="/login" className="btn btn-primary btn-sm">
              {t('nav.signIn')}
            </NavLink>
          )}
        </div>
      </header>

      {menuOpen && user ? (
        <div className="border-b bg-surface px-4 py-3 lg:hidden">
          <p className="text-sm font-semibold">{user.display_name}</p>
          <p className="mb-3 text-xs text-muted"><bdi className="handle">@{user.username}</bdi></p>
          <button type="button" onClick={handleSignOut} className="btn btn-secondary btn-sm w-full">
            <LogOut className="h-3.5 w-3.5" />
            {t('nav.signOut')}
          </button>
        </div>
      ) : null}

      <main id="main" tabIndex={-1} className="px-4 pb-24 pt-6 lg:ms-64 lg:px-8 lg:pb-12">
        <div className="mx-auto w-full max-w-5xl animate-fade-up">
          <LegalGate />
          {children}
        </div>
      </main>

      <MobileNav items={items} />
    </div>
  );
}
