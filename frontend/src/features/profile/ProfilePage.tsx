import { useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { BadgeCheck, CalendarDays, Globe, Link2, Lock, MapPin, ShieldOff, UserMinus, UserPlus, Users } from 'lucide-react';
import { api, ApiError } from '@/lib/api';
import { useAuth } from '@/features/auth/AuthProvider';
import { useI18n } from '@/i18n';
import { Avatar } from '@/components/ui/Avatar';
import { Badge } from '@/components/ui/Badge';
import { Button } from '@/components/ui/Button';
import { EmptyState } from '@/components/ui/EmptyState';
import { PostCard } from '@/features/feed/PostCard';
import { cn } from '@/lib/utils';
import { Modal } from '@/components/ui/Modal';
import { SkeletonCard } from '@/components/ui/Skeleton';
import { useToast } from '@/components/ui/Toast';
import { UserRow } from '@/features/people/UserRow';

export function ProfilePage() {
  const { username = '' } = useParams();
  const { t, formatDate, formatNumber } = useI18n();
  const { user: me, status } = useAuth();
  const { push } = useToast();
  const queryClient = useQueryClient();
  const [tab, setTab] = useState<'posts' | 'photos' | 'about'>('posts');
  const [list, setList] = useState<'followers' | 'following' | null>(null);

  // The session is restored asynchronously. Asking for a profile before the access
  // token exists returns the anonymous view (no follow state, no friend state) and
  // then caches it, so wait for auth to settle and key the cache by viewer.
  const viewerKey = status === 'authenticated' ? (me?.id ?? 'unknown') : status;
  const { data, isLoading, error } = useQuery({
    queryKey: ['public-user', username, viewerKey],
    queryFn: () => api.users.get(username),
    enabled: Boolean(username) && status !== 'loading',
    retry: false,
  });

  const listQuery = useQuery({
    queryKey: ['user-list', username, list, viewerKey],
    queryFn: () => (list === 'followers' ? api.users.followers(username) : api.users.following(username)),
    enabled: Boolean(list) && status !== 'loading',
    retry: false,
  });

  const invalidate = async () => {
    await queryClient.invalidateQueries({ queryKey: ['public-user', username] });
    await queryClient.invalidateQueries({ queryKey: ['user-list', username] });
    await queryClient.invalidateQueries({ queryKey: ['friends'] });
  };

  const follow = useMutation({
    mutationFn: () => api.users.follow(username),
    onSuccess: invalidate,
    onError: (err) => push(err instanceof ApiError ? err.message : t('common.error'), 'error'),
  });
  const unfollow = useMutation({
    mutationFn: () => api.users.unfollow(username),
    onSuccess: invalidate,
    onError: (err) => push(err instanceof ApiError ? err.message : t('common.error'), 'error'),
  });
  const friend = useMutation<unknown, unknown, void>({
    mutationFn: () =>
      data?.friend_status === 'friends'
        ? api.friends.remove(username)
        : api.friends.send(username),
    onSuccess: () => {
      push(
        data?.friend_status === 'friends'
          ? t('friends.removed')
          : data?.friend_status === 'request_received'
            ? t('friends.accepted')
            : t('friends.sent'),
        'success',
      );
      void invalidate();
      void queryClient.invalidateQueries({ queryKey: ['friend-requests'] });
      void queryClient.invalidateQueries({ queryKey: ['friends'] });
    },
    onError: (err) => push(err instanceof ApiError ? err.message : t('common.error'), 'error'),
  });
  const block = useMutation({
    mutationFn: () => (data?.is_blocked ? api.users.unblock(username) : api.users.block(username)),
    onSuccess: invalidate,
    onError: (err) => push(err instanceof ApiError ? err.message : t('common.error'), 'error'),
  });

  const postsQuery = useQuery({
    queryKey: ['user-posts', username],
    queryFn: () => api.content.byAuthor(username),
    enabled: !data?.restricted,
  });

  if (isLoading) return <SkeletonCard />;
  if (error || !data) {
    return <EmptyState title={t('profile.notFound')} />;
  }

  const isSelf = me?.id === data.id;
  const listDenied = listQuery.error instanceof ApiError && listQuery.error.status === 403;
  const cover = data.profile?.cover;
  const followLabel =
    data.follow_status === 'pending' ? t('profile.requested') : data.is_following ? t('profile.unfollow') : t('profile.follow');

  return (
    <div className="space-y-5">
      <section className="card overflow-hidden">
        <div
          className="h-40 w-full sm:h-56"
          style={
            cover
              ? { backgroundImage: `url(${cover.url})`, backgroundSize: 'cover', backgroundPosition: 'center' }
              : { background: 'var(--gradient)', opacity: 0.9 }
          }
        />
        <div className="flex flex-col gap-4 p-5 sm:flex-row sm:items-end sm:justify-between">
          <div className="flex items-end gap-4">
            <div className="relative z-10 -mt-14">
              <Avatar src={data.avatar_url} name={data.display_name} size="xl" ring />
            </div>
            <div>
              <h1 className="flex items-center gap-2 text-xl font-bold">
                {data.display_name}
                {data.profile?.verification_status === 'approved' ? (
                  <BadgeCheck className="h-4 w-4 text-[color:var(--primary)]" aria-label="verified" />
                ) : null}
                {data.is_private ? <Lock className="h-3.5 w-3.5 text-muted" /> : null}
              </h1>
              <p className="text-sm text-muted"><bdi className="handle">@{data.username}</bdi></p>
            </div>
          </div>
          <div className="flex flex-wrap gap-2">
            {isSelf ? (
              <Link to="/settings">
                <Button size="sm" variant="secondary">
                  {t('profile.edit')}
                </Button>
              </Link>
            ) : status === 'authenticated' ? (
              <>
                <Button
                  size="sm"
                  variant={data.is_following || data.follow_status === 'pending' ? 'secondary' : 'primary'}
                  loading={follow.isPending || unfollow.isPending}
                  onClick={() =>
                    data.is_following || data.follow_status === 'pending' ? unfollow.mutate() : follow.mutate()
                  }
                >
                  {data.follow_status === 'pending' ? (
                    <UserMinus className="h-3.5 w-3.5" />
                  ) : (
                    <UserPlus className="h-3.5 w-3.5" />
                  )}
                  {followLabel}
                </Button>
                {data.friend_status !== 'request_sent' ? (
                  <Button
                    size="sm"
                    variant={data.friend_status === 'friends' ? 'secondary' : 'primary'}
                    loading={friend.isPending}
                    onClick={() => {
                      if (data.friend_status === 'friends' && !window.confirm(t('friends.removeConfirm'))) return;
                      friend.mutate();
                    }}
                  >
                    <Users className="h-3.5 w-3.5" />
                    {data.friend_status === 'friends'
                      ? t('friends.friends')
                      : data.friend_status === 'request_received'
                        ? t('friends.acceptFriend')
                        : t('friends.addFriend')}
                  </Button>
                ) : (
                  <Button size="sm" variant="secondary" disabled>
                    {t('friends.requestSent')}
                  </Button>
                )}
                <Button size="sm" variant="ghost" loading={block.isPending} onClick={() => block.mutate()}>
                  <ShieldOff className="h-3.5 w-3.5" />
                  {data.is_blocked ? t('profile.unblock') : t('profile.block')}
                </Button>
              </>
            ) : (
              <Link to="/login">
                <Button size="sm">{t('profile.follow')}</Button>
              </Link>
            )}
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-4 border-t px-5 py-3 text-xs text-muted">
          {data.restricted ? (
            <>
              <span>
                <strong className="text-text">{formatNumber(data.followers_count)}</strong> {t('profile.followers')}
              </span>
              <span>
                <strong className="text-text">{formatNumber(data.following_count)}</strong> {t('profile.following')}
              </span>
            </>
          ) : (
            <>
              <button type="button" className="hover:text-text" onClick={() => setList('followers')}>
                <strong className="text-text">{formatNumber(data.followers_count)}</strong> {t('profile.followers')}
              </button>
              <button type="button" className="hover:text-text" onClick={() => setList('following')}>
                <strong className="text-text">{formatNumber(data.following_count)}</strong> {t('profile.following')}
              </button>
            </>
          )}
          <span className="flex items-center gap-1">
            <CalendarDays className="h-3.5 w-3.5" />
            {t('profile.joined', { date: formatDate(data.joined_at) })}
          </span>
        </div>
      </section>

      {data.is_blocked ? (
        <div className="card flex items-center gap-2 p-4 text-sm text-muted">
          <ShieldOff className="h-4 w-4" />
          {t('profile.blocked')}
        </div>
      ) : null}

      {data.restricted ? (
        <div className="card flex flex-col items-center gap-2 p-10 text-center">
          <Lock className="h-6 w-6 text-muted" />
          <h2 className="text-sm font-semibold">{t('profile.restrictedTitle')}</h2>
          <p className="max-w-sm text-xs text-muted">{t('profile.restrictedBody')}</p>
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-5 lg:grid-cols-[1.3fr_1fr]">
          <div className="space-y-4">
            <nav className="card flex gap-1 overflow-x-auto px-2" role="tablist" aria-label={data.display_name}>
              {(
                [
                  ['posts', t('profile.tab.posts')],
                  ['photos', t('profile.tab.photos')],
                  ['about', t('profile.tab.about')],
                ] as [typeof tab, string][]
              ).map(([key, label]) => (
                <button
                  key={key}
                  type="button"
                  role="tab"
                  aria-selected={tab === key}
                  onClick={() => setTab(key)}
                  className={cn(
                    '-mb-px shrink-0 border-b-2 px-2.5 py-2.5 text-[13px] font-medium transition-colors sm:px-3 sm:text-sm',
                    tab === key
                      ? 'border-[color:var(--primary)] text-[color:var(--text)]'
                      : 'border-transparent text-muted hover:text-[color:var(--text)]',
                  )}
                >
                  {label}
                </button>
              ))}
            </nav>

            {tab === 'posts' ? (
              <section className="space-y-3">
                {postsQuery.isLoading ? <SkeletonCard /> : null}
                {!postsQuery.isLoading && (postsQuery.data?.items.length ?? 0) === 0 ? (
                  <EmptyState title={t('profile.noPosts')} body={t('profile.noPostsBody')} />
                ) : null}
                {postsQuery.data?.items.map((item) => (
                  <PostCard
                    key={item.id}
                    post={item}
                    avatarUrl={data.avatar_url}
                    displayName={data.display_name}
                    onRemoved={() => void postsQuery.refetch()}
                  />
                ))}
              </section>
            ) : null}

            {tab === 'photos' ? (
              <section className="card p-4">
                {(postsQuery.data?.items.flatMap((item) => item.media) ?? []).length === 0 ? (
                  <EmptyState title={t('profile.noPhotos')} body={t('profile.noPhotosBody')} />
                ) : (
                  <div className="grid grid-cols-3 gap-1.5">
                    {postsQuery.data?.items
                      .flatMap((item) => item.media)
                      .filter((media) => (media.mime_type ?? 'image/').startsWith('image/'))
                      .map((media) => (
                        <a
                          key={media.id}
                          href={media.url}
                          target="_blank"
                          rel="noreferrer noopener"
                          className="block aspect-square overflow-hidden rounded-lg bg-surface-2"
                        >
                          <img src={media.thumbnail_url ?? media.url} alt="" loading="lazy" className="h-full w-full object-cover" />
                        </a>
                      ))}
                  </div>
                )}
              </section>
            ) : null}

            {tab === 'about' ? (
              <section className="card space-y-4 p-5">
                <h2 className="text-sm font-semibold">{t('profile.tab.about')}</h2>
                {data.bio ? <p dir="auto" className="whitespace-pre-line text-sm leading-relaxed">{data.bio}</p> : null}
                <dl className="grid gap-2 text-xs text-muted">
                  {data.location ? (
                    <div className="flex items-center gap-2">
                      <MapPin className="h-3.5 w-3.5" />
                      <span>{data.location}</span>
                    </div>
                  ) : null}
                  {data.website ? (
                    <div className="flex items-center gap-2">
                      <Link2 className="h-3.5 w-3.5" />
                      <a className="link" href={data.website} target="_blank" rel="noreferrer noopener">
                        {data.website}
                      </a>
                    </div>
                  ) : null}
                  {data.birthday ? (
                    <div className="flex items-center gap-2">
                      <CalendarDays className="h-3.5 w-3.5" />
                      <span>{formatDate(data.birthday)}</span>
                    </div>
                  ) : null}
                  <div className="flex items-center gap-2">
                    <Globe className="h-3.5 w-3.5" />
                    <span>{data.is_private ? t('settings.visibilityPrivate') : t('settings.visibilityPublic')}</span>
                  </div>
                </dl>
                {!data.bio && !data.location && !data.website && !data.birthday ? (
                  <p className="text-xs text-muted">{t('home.profileCompletion')}: 0%</p>
                ) : null}
              </section>
            ) : null}
          </div>

          <aside className="space-y-4">
            <div className="card p-5">
              <h2 className="text-sm font-semibold">{t('profile.followers')}</h2>
              <div className="mt-3 flex flex-wrap gap-2">
                {data.followers_count === 0 ? <p className="text-xs text-muted">{t('profile.noFollowers')}</p> : null}
                <Button size="sm" variant="secondary" onClick={() => setList('followers')}>
                  {t('profile.loadFollowers')}
                </Button>
              </div>
            </div>
            <div className="card p-5">
              <h2 className="text-sm font-semibold">{t('profile.following')}</h2>
              <div className="mt-3 flex flex-wrap gap-2">
                {data.following_count === 0 ? <p className="text-xs text-muted">{t('profile.noFollowing')}</p> : null}
                <Button size="sm" variant="secondary" onClick={() => setList('following')}>
                  {t('profile.loadFollowing')}
                </Button>
              </div>
            </div>
            <div className="card p-5">
              <h2 className="text-sm font-semibold">{t('profile.postsTitle')}</h2>
              <div className="mt-2 flex items-center justify-between gap-2">
                <Badge tone="neutral">{formatNumber(data.posts_count)}</Badge>
                <Link to="/home" className="text-xs link">
                  {t('profile.viewPosts')}
                </Link>
              </div>
            </div>
          </aside>
        </div>
      )}

      <Modal
        open={list !== null}
        title={list === 'followers' ? t('profile.loadFollowers') : t('profile.loadFollowing')}
        onClose={() => setList(null)}
      >
        {listQuery.isLoading ? <SkeletonCard /> : null}
        {listDenied ? (
          <EmptyState
            icon={<Lock className="h-5 w-5" />}
            title={t('profile.listUnavailable')}
            body={t('profile.listUnavailableBody')}
          />
        ) : null}
        {!listDenied && listQuery.data && listQuery.data.items.length > 0 ? (
          <div className="divide-y">
            {listQuery.data.items.map((item) => (
              <UserRow key={item.id} user={item} isSelf={item.id === me?.id} />
            ))}
          </div>
        ) : null}
        {!listDenied && listQuery.data && listQuery.data.items.length === 0 ? (
          <EmptyState title={list === 'following' ? t('profile.noFollowing') : t('profile.noFollowers')} />
        ) : null}
      </Modal>
    </div>
  );
}
