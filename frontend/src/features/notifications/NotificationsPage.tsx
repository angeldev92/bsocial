import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Link, useNavigate } from 'react-router-dom';
import { AtSign, Bell, Heart, MessageCircle, UserPlus, Users } from 'lucide-react';
import { api } from '@/lib/api';
import { Avatar } from '@/components/ui/Avatar';
import { Button } from '@/components/ui/Button';
import { EmptyState } from '@/components/ui/EmptyState';
import { Skeleton } from '@/components/ui/Skeleton';
import { Switch } from '@/components/ui/Switch';
import { useI18n } from '@/i18n';
import type { AppNotification, NotificationType } from '@/lib/types';

const icons: Record<NotificationType, typeof Bell> = {
  reaction: Heart,
  comment: MessageCircle,
  reply: AtSign,
  follow: UserPlus,
  friend_request: Users,
  friend_accepted: Users,
};

const labelKeys: Record<NotificationType, string> = {
  reaction: 'notifications.reacted',
  comment: 'notifications.commented',
  reply: 'notifications.replied',
  follow: 'notifications.followed',
  friend_request: 'notifications.friendRequest',
  friend_accepted: 'notifications.friendAccepted',
};

const order: NotificationType[] = ['reaction', 'comment', 'reply', 'follow', 'friend_request', 'friend_accepted'];

export function NotificationsPage() {
  const { t, formatDateTime } = useI18n();
  const queryClient = useQueryClient();
  const navigate = useNavigate();

  const list = useQuery({ queryKey: ['notifications', 'list'], queryFn: () => api.notifications.list({ limit: 30 }) });
  const prefs = useQuery({ queryKey: ['notifications', 'prefs'], queryFn: () => api.notifications.preferences() });

  const refresh = () => {
    void queryClient.invalidateQueries({ queryKey: ['notifications'] });
  };

  const readOne = useMutation({ mutationFn: (id: string) => api.notifications.read(id), onSuccess: refresh });
  const readAll = useMutation({ mutationFn: () => api.notifications.readAll(), onSuccess: refresh });
  const togglePref = useMutation({
    mutationFn: ({ type, in_app }: { type: NotificationType; in_app: boolean }) =>
      api.notifications.updatePreference(type, { in_app }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['notifications', 'prefs'] }),
  });

  function open(item: AppNotification) {
    if (!item.read_at) readOne.mutate(item.id);
    if (item.type === 'follow' && item.actor) navigate(`/u/${item.actor.username}`);
    else if (item.type.startsWith('friend')) navigate('/friends');
    else navigate('/home');
  }

  const items = list.data?.items ?? [];

  return (
    <div className="space-y-5">
      <header className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold">{t('notifications.title')}</h1>
          <p className="mt-1 text-sm text-muted">{t('notifications.subtitle')}</p>
        </div>
        <div className="flex items-center gap-2">
          {list.data && list.data.unread > 0 ? (
            <span className="text-xs text-muted">{t('notifications.unread', { count: list.data.unread })}</span>
          ) : null}
          <Button
            size="sm"
            variant="secondary"
            loading={readAll.isPending}
            disabled={!list.data || list.data.unread === 0}
            onClick={() => readAll.mutate()}
          >
            {t('notifications.markAllRead')}
          </Button>
        </div>
      </header>

      <section className="card divide-y">
        {list.isLoading ? (
          <div className="space-y-3 p-4">
            <Skeleton className="h-12 w-full" />
            <Skeleton className="h-12 w-full" />
          </div>
        ) : items.length === 0 ? (
          <div className="p-6">
            <EmptyState title={t('notifications.empty')} />
          </div>
        ) : (
          items.map((item) => {
            const Icon = icons[item.type];
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => open(item)}
                className={
                  item.read_at
                    ? 'flex w-full items-start gap-3 px-4 py-3 text-start hover:bg-surface-2'
                    : 'flex w-full items-start gap-3 bg-[color:var(--primary)]/5 px-4 py-3 text-start hover:bg-surface-2'
                }
              >
                <span className="mt-0.5 flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-surface-2 text-primary">
                  <Icon className="h-4 w-4" />
                </span>
                {item.actor ? <Avatar src={item.actor.avatar_url} name={item.actor.display_name} size="sm" /> : null}
                <span className="min-w-0 flex-1">
                  <span className="block text-sm">
                    <Link
                      to={item.actor ? `/u/${item.actor.username}` : '/home'}
                      className="font-semibold hover:underline"
                    >
                      {item.actor?.display_name ?? 'Bsocial'}
                    </Link>{' '}
                    {t(labelKeys[item.type])}
                  </span>
                  {item.payload?.excerpt ? (
                    <span className="mt-0.5 block truncate text-xs text-muted">“{item.payload.excerpt}”</span>
                  ) : null}
                  <time className="mt-0.5 block text-[11px] text-muted" dateTime={item.created_at}>
                    {formatDateTime(item.created_at)}
                  </time>
                </span>
                {item.read_at ? null : (
                  <span className="mt-2 h-2 w-2 shrink-0 rounded-full bg-[color:var(--primary)]" aria-hidden />
                )}
              </button>
            );
          })
        )}
      </section>

      <section className="card p-5">
        <h2 className="text-sm font-semibold">{t('notifications.prefsTitle')}</h2>
        <p className="mt-1 text-xs text-muted">{t('notifications.prefsBody')}</p>
        <ul className="mt-3 divide-y">
          {order.map((type) => {
            const current = prefs.data?.find((item) => item.type === type);
            return (
              <li key={type} className="flex items-center justify-between gap-3 py-2">
                <span className="text-sm">{t(labelKeys[type])}</span>
                <Switch
                  checked={current?.in_app ?? true}
                  label={t('notifications.inApp')}
                  onChange={(checked) => togglePref.mutate({ type, in_app: checked })}
                />
              </li>
            );
          })}
        </ul>
      </section>
    </div>
  );
}
