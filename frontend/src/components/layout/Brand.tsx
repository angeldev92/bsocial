import { Link } from 'react-router-dom';
import { useI18n } from '@/i18n';

export function Brand({ compact = false }: { compact?: boolean }) {
  const { t } = useI18n();
  return (
    <Link to="/" className="flex items-center gap-2.5" aria-label={t('common.appName')}>
      <img src="/logo.svg" alt="" className="h-9 w-9" />
      {!compact ? (
        <span className="flex flex-col leading-tight">
          <span className="text-lg font-bold tracking-tight">{t('common.appName')}</span>
          <span className="text-[10px] uppercase tracking-[0.18em] text-muted">{t('common.tagline')}</span>
        </span>
      ) : null}
    </Link>
  );
}
