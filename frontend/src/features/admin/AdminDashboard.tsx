import { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Link } from 'react-router-dom';
import { Activity, BarChart3, Database, Flag, HardDrive, Mail, Settings2, ShieldAlert } from 'lucide-react';
import { api, ApiError } from '@/lib/api';
import { Button } from '@/components/ui/Button';
import { EmptyState } from '@/components/ui/EmptyState';
import { Skeleton } from '@/components/ui/Skeleton';
import { useToast } from '@/components/ui/Toast';
import { formatBytes } from '@/lib/utils';
import { useI18n } from '@/i18n';

function Stat({ label, value }: { label: string; value: string | number }) {
  return (
    <div className="rounded-xl border bg-surface p-3">
      <p className="text-[11px] uppercase tracking-wide text-muted">{label}</p>
      <p className="mt-1 text-xl font-bold">{value}</p>
    </div>
  );
}

/**
 * A fourteen-day bar chart drawn from the analytics endpoint.
 *
 * No chart library: the series is small, and an SVG of real numbers keeps the bundle
 * honest. An empty day is a zero-height bar, not a gap.
 */
function SignupChart({ points }: { points: { day: string; users: number; posts: number }[] }) {
  const { t } = useI18n();
  const max = Math.max(1, ...points.map((point) => Math.max(point.users, point.posts)));
  const width = 100;
  const slot = width / Math.max(1, points.length);
  return (
    <div className="mt-3">
      <svg viewBox={`0 0 ${width} 34`} className="h-32 w-full" role="img" aria-label={t('admin.chartLabel')}>
        {points.map((point, index) => {
          const usersHeight = (point.users / max) * 30;
          const postsHeight = (point.posts / max) * 30;
          return (
            <g key={point.day}>
              <rect
                x={index * slot + slot * 0.15}
                y={32 - usersHeight}
                width={slot * 0.32}
                height={usersHeight}
                rx={0.6}
                fill="var(--primary)"
              />
              <rect
                x={index * slot + slot * 0.52}
                y={32 - postsHeight}
                width={slot * 0.32}
                height={postsHeight}
                rx={0.6}
                fill="#ff7a2f"
              />
            </g>
          );
        })}
      </svg>
      <div className="flex items-center gap-4 text-[11px] text-muted">
        <span className="flex items-center gap-1">
          <span className="inline-block h-2 w-2 rounded-sm" style={{ background: 'var(--primary)' }} />
          {t('admin.newAccounts')}
        </span>
        <span className="flex items-center gap-1">
          <span className="inline-block h-2 w-2 rounded-sm bg-[#ff7a2f]" />
          {t('admin.posts')}
        </span>
        <span className="ms-auto">
          {points[0]?.day} → {points[points.length - 1]?.day}
        </span>
      </div>
    </div>
  );
}

export function AdminOverview() {
  const { t, formatNumber } = useI18n();
  const overview = useQuery({ queryKey: ['admin-overview'], queryFn: () => api.admin.overview() });
  const analytics = useQuery({ queryKey: ['admin-analytics'], queryFn: () => api.admin.analytics(14) });

  if (overview.isLoading) return <Skeleton className="h-40 w-full" />;
  if (!overview.data) return <EmptyState title={t('common.error')} />;
  const data = overview.data;

  return (
    <div className="space-y-4">
      <section className="card p-5">
        <h2 className="flex items-center gap-2 text-sm font-semibold">
          <Activity className="h-4 w-4" />
          {t('admin.growth')}
        </h2>
        {analytics.data ? (
          <SignupChart points={analytics.data.points} />
        ) : (
          <Skeleton className="mt-3 h-32 w-full" />
        )}
      </section>

      <section className="grid gap-2 sm:grid-cols-2 lg:grid-cols-4">
        <Stat label={t('admin.totalUsers')} value={formatNumber(data.total_users)} />
        <Stat label={t('admin.activeUsers')} value={formatNumber(data.active_users_30d)} />
        <Stat label={t('admin.activeToday')} value={formatNumber(data.active_users_24h)} />
        <Stat label={t('admin.newToday')} value={formatNumber(data.new_users_24h)} />
        <Stat label={t('admin.posts')} value={formatNumber(data.total_posts)} />
        <Stat label={t('admin.comments')} value={formatNumber(data.total_comments)} />
        <Stat label={t('admin.groups')} value={formatNumber(data.total_groups)} />
        <Stat label={t('admin.pages')} value={formatNumber(data.total_pages)} />
        <Stat label={t('admin.messages')} value={formatNumber(data.total_messages)} />
        <Stat label={t('admin.reels')} value={formatNumber(data.total_reels)} />
        <Stat label={t('admin.stories')} value={formatNumber(data.total_stories)} />
        <Stat label={t('admin.storage')} value={formatBytes(data.media_storage_bytes)} />
      </section>

      <section className="grid gap-2 sm:grid-cols-3">
        <Link to="/moderation" className="card flex items-center gap-3 p-4 hover:bg-surface-2">
          <Flag className="h-5 w-5 text-[color:var(--primary)]" />
          <span>
            <span className="block text-sm font-semibold">{t('admin.openReports')}</span>
            <span className="text-xs text-muted">
              {data.reports_open} / {data.reports_total}
            </span>
          </span>
        </Link>
        <div className="card flex items-center gap-3 p-4">
          <ShieldAlert className="h-5 w-5 text-[color:var(--primary)]" />
          <span>
            <span className="block text-sm font-semibold">{t('admin.suspendedUsers')}</span>
            <span className="text-xs text-muted">
              {data.suspended_users} · {data.banned_users} {t('admin.banned')}
            </span>
          </span>
        </div>
        <div className="card flex items-center gap-3 p-4">
          <HardDrive className="h-5 w-5 text-[color:var(--primary)]" />
          <span>
            <span className="block text-sm font-semibold">{t('admin.mediaFiles')}</span>
            <span className="text-xs text-muted">{formatNumber(data.media_files)}</span>
          </span>
        </div>
      </section>
    </div>
  );
}

export function ModerationHistory() {
  const { t, formatDateTime } = useI18n();
  const history = useQuery({ queryKey: ['admin-moderation'], queryFn: () => api.admin.moderationHistory(30, 0) });

  if (history.isLoading) return <Skeleton className="h-32 w-full" />;
  if (!history.data || history.data.items.length === 0) {
    return <EmptyState title={t('admin.noModeration')} body={t('admin.noModerationBody')} />;
  }
  return (
    <section className="card p-5">
      <h2 className="text-sm font-semibold">{t('admin.moderationHistory')}</h2>
      <div className="mt-3 overflow-x-auto">
        <table className="w-full text-start text-xs">
          <thead className="text-muted">
            <tr>
              <th className="py-1 text-start font-medium">{t('admin.action')}</th>
              <th className="py-1 text-start font-medium">{t('admin.moderator')}</th>
              <th className="py-1 text-start font-medium">{t('admin.target')}</th>
              <th className="py-1 text-start font-medium">{t('admin.note')}</th>
              <th className="py-1 text-start font-medium">{t('admin.when')}</th>
            </tr>
          </thead>
          <tbody>
            {history.data.items.map((entry) => (
              <tr key={entry.id} className="border-t">
                <td className="py-1.5 font-mono">{entry.action}</td>
                <td className="py-1.5 text-muted">{entry.moderator_username ?? '—'}</td>
                <td className="py-1.5 text-muted">
                  {entry.target_type} · {entry.target_id.slice(0, 8)}
                </td>
                <td className="py-1.5 text-muted">{entry.note ?? '—'}</td>
                <td className="py-1.5 text-muted">{formatDateTime(entry.created_at)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}

export function PlatformSettings() {
  const { t } = useI18n();
  const toast = useToast();
  const queryClient = useQueryClient();
  const settings = useQuery({ queryKey: ['admin-settings'], queryFn: () => api.admin.settings() });
  const [draft, setDraft] = useState<Record<string, boolean | number>>({});

  const save = useMutation({
    mutationFn: () => api.admin.saveSettings(draft),
    onSuccess: () => {
      setDraft({});
      toast.push(t('admin.settingsSaved'), 'success');
      void queryClient.invalidateQueries({ queryKey: ['admin-settings'] });
    },
    onError: (error) => toast.push(error instanceof ApiError ? error.message : t('common.error'), 'error'),
  });

  if (settings.isLoading) return <Skeleton className="h-32 w-full" />;
  const items = settings.data?.items ?? [];
  const pending = Object.keys(draft).length;

  return (
    <section className="card space-y-3 p-5">
      <h2 className="flex items-center gap-2 text-sm font-semibold">
        <Settings2 className="h-4 w-4" />
        {t('admin.platformSettings')}
      </h2>
      <p className="text-xs text-muted">{t('admin.settingsHint')}</p>
      <ul className="space-y-3">
        {items.map((item) => (
          <li key={item.key} className="rounded-xl border p-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <label className="text-sm font-semibold" htmlFor={`setting-${item.key}`}>
                {item.label}
              </label>
              {item.kind === 'bool' ? (
                <input
                  id={`setting-${item.key}`}
                  type="checkbox"
                  className="h-5 w-5"
                  checked={Boolean(draft[item.key] ?? item.value)}
                  onChange={(event) => setDraft((current) => ({ ...current, [item.key]: event.target.checked }))}
                />
              ) : (
                <input
                  id={`setting-${item.key}`}
                  type="number"
                  className="input w-24 py-1 text-sm"
                  min={item.min ?? undefined}
                  max={item.max ?? undefined}
                  value={Number(draft[item.key] ?? item.value)}
                  onChange={(event) => setDraft((current) => ({ ...current, [item.key]: Number(event.target.value) }))}
                />
              )}
            </div>
            <p className="mt-1 text-xs text-muted">{item.help}</p>
          </li>
        ))}
      </ul>
      <div className="flex justify-end">
        <Button size="sm" loading={save.isPending} disabled={pending === 0} onClick={() => save.mutate()}>
          {t('common.save')}
        </Button>
      </div>
    </section>
  );
}

export function SystemPanel() {
  const { t, formatNumber } = useI18n();
  const health = useQuery({ queryKey: ['admin-health'], queryFn: () => api.admin.health() });
  const jobs = useQuery({ queryKey: ['admin-jobs'], queryFn: () => api.admin.jobs() });

  return (
    <div className="space-y-4">
      <section className="card p-5">
        <h2 className="flex items-center gap-2 text-sm font-semibold">
          <Database className="h-4 w-4" />
          {t('admin.health')}
        </h2>
        {health.data ? (
          <dl className="mt-3 grid gap-2 text-sm sm:grid-cols-2">
            <div>
              <dt className="text-xs text-muted">{t('admin.status')}</dt>
              <dd className="font-semibold">{health.data.status}</dd>
            </div>
            <div>
              <dt className="text-xs text-muted">{t('admin.database')}</dt>
              <dd className="font-semibold">{health.data.database}</dd>
            </div>
            <div>
              <dt className="text-xs text-muted">{t('admin.uptime')}</dt>
              <dd className="font-semibold">{Math.floor(health.data.uptime_seconds / 60)}m</dd>
            </div>
            <div>
              <dt className="text-xs text-muted">{t('admin.migration')}</dt>
              <dd className="font-mono text-xs">{health.data.migrations}</dd>
            </div>
          </dl>
        ) : (
          <Skeleton className="mt-3 h-20 w-full" />
        )}
      </section>

      <section className="card p-5">
        <h2 className="flex items-center gap-2 text-sm font-semibold">
          <Mail className="h-4 w-4" />
          {t('admin.jobs')}
        </h2>
        {jobs.data ? (
          <>
            <div className="mt-3 grid gap-2 sm:grid-cols-3">
              <Stat label={t('admin.emailPending')} value={formatNumber(jobs.data.email_pending)} />
              <Stat label={t('admin.emailSent')} value={formatNumber(jobs.data.email_sent)} />
              <Stat label={t('admin.emailFailed')} value={formatNumber(jobs.data.email_failed)} />
            </div>
            <ul className="mt-3 space-y-1 text-xs">
              {jobs.data.recent.map((row) => (
                <li key={row.id} className="flex items-center justify-between gap-2 border-t py-1">
                  <span className="truncate text-muted">{row.subject}</span>
                  <span className="shrink-0 text-muted">
                    {row.error ? row.error.slice(0, 40) : row.sent_at ? t('admin.emailSent') : t('admin.emailPending')}
                  </span>
                </li>
              ))}
            </ul>
          </>
        ) : (
          <Skeleton className="mt-3 h-20 w-full" />
        )}
      </section>
    </div>
  );
}

export function AdminTabs({
  tab,
  onChange,
}: {
  tab: string;
  onChange: (value: string) => void;
}) {
  const { t } = useI18n();
  const tabs: { value: string; label: string; icon: React.ReactNode }[] = [
    { value: 'overview', label: t('admin.overview'), icon: <BarChart3 className="h-4 w-4" /> },
    { value: 'users', label: t('admin.users'), icon: <Activity className="h-4 w-4" /> },
    { value: 'moderation', label: t('admin.moderationHistory'), icon: <Flag className="h-4 w-4" /> },
    { value: 'settings', label: t('admin.platformSettings'), icon: <Settings2 className="h-4 w-4" /> },
    { value: 'system', label: t('admin.health'), icon: <Database className="h-4 w-4" /> },
  ];
  return (
    <div className="flex flex-wrap gap-1">
      {tabs.map((item) => (
        <button
          key={item.value}
          type="button"
          className={`btn btn-sm ${tab === item.value ? 'btn-primary' : 'btn-secondary'}`}
          onClick={() => onChange(item.value)}
        >
          {item.icon}
          {item.label}
        </button>
      ))}
    </div>
  );
}
