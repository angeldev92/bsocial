import { useEffect, useState } from 'react';
import { NavLink } from 'react-router-dom';
import { MoreHorizontal, X } from 'lucide-react';
import { cn } from '@/lib/utils';
import { useI18n } from '@/i18n';

const PRIMARY_PATHS = ['/home', '/discover', '/search', '/reels', '/messages'];

export interface NavItem {
  to: string;
  label: string;
  /** A shorter word for the bar itself; the spoken name stays `label`. */
  short?: string;
  icon: React.ReactNode;
}

/**
 * The phone navigation.
 *
 * A narrow screen cannot hold every destination in one row: ten labels at 390px run into
 * each other and stop being readable. So the bar keeps the five everyday destinations and
 * one More button, and everything else lives in a sheet the button opens. Nothing is
 * dropped, and every control keeps a spoken name.
 */
export function MobileNav({ items }: { items: NavItem[] }) {
  const { t } = useI18n();
  const [open, setOpen] = useState(false);
  // The bar keeps the five places people open all day; everything else is one tap away.
  const primary = items.filter((item) => PRIMARY_PATHS.includes(item.to));
  const rest = items.filter((item) => !PRIMARY_PATHS.includes(item.to));

  useEffect(() => {
    if (!open) return;
    const onKey = (event: KeyboardEvent) => {
      if (event.key === 'Escape') setOpen(false);
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [open]);

  return (
    <>
      {open && rest.length > 0 ? (
        <div className="fixed inset-x-0 bottom-[57px] z-20 border-t bg-surface px-3 py-3 lg:hidden">
          <p className="mb-2 px-1 text-[11px] font-semibold uppercase tracking-wide text-muted">
            {t('nav.more')}
          </p>
          <ul className="grid grid-cols-3 gap-1">
            {rest.map((item) => (
              <li key={item.to}>
                <NavLink
                  to={item.to}
                  aria-label={item.label}
                  onClick={() => setOpen(false)}
                  className={({ isActive }) =>
                    cn(
                      'flex flex-col items-center gap-1 rounded-xl px-1 py-2 text-[11px] font-medium text-muted',
                      isActive && 'bg-surface-2 text-text',
                    )
                  }
                >
                  {item.icon}
                  <span className="max-w-full truncate">{item.label}</span>
                </NavLink>
              </li>
            ))}
          </ul>
        </div>
      ) : null}

      <nav
        className="fixed inset-x-0 bottom-0 z-20 flex items-stretch justify-between gap-0.5 border-t bg-bg/95 px-1 py-1.5 backdrop-blur lg:hidden"
        aria-label={t('nav.primary')}
      >
        {primary.map((item) => (
          <NavLink
            key={item.to}
            to={item.to}
            aria-label={item.label}
            onClick={() => setOpen(false)}
            className={({ isActive }) =>
              cn(
                'flex min-w-0 flex-1 flex-col items-center gap-0.5 rounded-lg px-0.5 py-1 text-[10px] font-medium leading-none text-muted',
                isActive && 'text-text',
              )
            }
          >
            {item.icon}
            <span className="w-full truncate text-center">{item.short ?? item.label}</span>
          </NavLink>
        ))}
        {rest.length > 0 ? (
          <button
            type="button"
            onClick={() => setOpen((value) => !value)}
            aria-expanded={open}
            aria-label={open ? t('nav.closeMenu') : t('nav.more')}
            className={cn(
              'flex min-w-0 flex-1 flex-col items-center gap-0.5 rounded-lg px-0.5 py-1 text-[10px] font-medium leading-none',
              open ? 'text-text' : 'text-muted',
            )}
          >
            {open ? <X className="h-5 w-5" /> : <MoreHorizontal className="h-5 w-5" />}
            <span className="w-full truncate text-center">{t('nav.more')}</span>
          </button>
        ) : null}
      </nav>
    </>
  );
}
