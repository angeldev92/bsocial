import { NavLink, Outlet } from 'react-router-dom';
import { Eye, Palette, ShieldCheck, UserCog } from 'lucide-react';
import { useI18n } from '@/i18n';
import { cn } from '@/lib/utils';

export function SettingsLayout() {
  const { t } = useI18n();
  const tabs = [
    { to: '/settings', label: t('settings.profile'), icon: <UserCog className="h-4 w-4" />, end: true },
    { to: '/settings/privacy', label: t('settings.privacy'), icon: <Eye className="h-4 w-4" />, end: false },
    { to: '/settings/account', label: t('settings.account'), icon: <ShieldCheck className="h-4 w-4" />, end: false },
    { to: '/settings/appearance', label: t('settings.appearance'), icon: <Palette className="h-4 w-4" />, end: false },
  ];

  return (
    <div className="space-y-6">
      <header>
        <h1 className="text-2xl font-bold">{t('settings.title')}</h1>
      </header>
      <div className="flex flex-wrap gap-2 border-b pb-3">
        {tabs.map((tab) => (
          <NavLink
            key={tab.to}
            to={tab.to}
            end={tab.end}
            className={({ isActive }) =>
              cn(
                'inline-flex items-center gap-2 rounded-xl px-3 py-2 text-sm font-medium text-muted transition hover:bg-surface-2 hover:text-text',
                isActive && 'bg-surface-2 text-text',
              )
            }
          >
            {tab.icon}
            {tab.label}
          </NavLink>
        ))}
      </div>
      <Outlet />
    </div>
  );
}
