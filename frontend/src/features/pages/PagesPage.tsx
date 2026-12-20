import { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Link, useParams } from 'react-router-dom';
import { BarChart3, Plus, UserMinus, Users } from 'lucide-react';
import { api, ApiError } from '@/lib/api';
import type { PageCategory, SocialPage } from '@/lib/types';
import { Avatar } from '@/components/ui/Avatar';
import { Button } from '@/components/ui/Button';
import { EmptyState } from '@/components/ui/EmptyState';
import { Modal } from '@/components/ui/Modal';
import { Skeleton } from '@/components/ui/Skeleton';
import { useToast } from '@/components/ui/Toast';
import { PostCard } from '@/features/feed/PostCard';
import { useI18n } from '@/i18n';
import { useAuth } from '@/features/auth/AuthProvider';

const CATEGORIES: PageCategory[] = ['business', 'creator', 'personal'];

function pageGradient(page: SocialPage) {
  return { background: `linear-gradient(120deg, ${page.accent}, #ff7a2f)` };
}

function PageCard({ page }: { page: SocialPage }) {
  const { t } = useI18n();
  return (
    <article className="overflow-hidden rounded-2xl border bg-surface">
      <div className="h-20">
        {page.cover ? (
          <img src={page.cover.url} alt="" className="h-full w-full object-cover" />
        ) : (
          <div className="h-full w-full" style={pageGradient(page)} aria-hidden />
        )}
      </div>
      <div className="px-4 pb-4">
        <div className="relative z-10 -mt-7 flex items-end gap-3">
          <div className="h-14 w-14 shrink-0 overflow-hidden rounded-full border-4 border-[color:var(--surface)] bg-surface-2">
            {page.avatar ? (
              <img src={page.avatar.url} alt="" className="h-full w-full object-cover" />
            ) : (
              <span
                className="grid h-full w-full place-items-center text-sm font-bold text-white"
                style={{ backgroundColor: page.accent }}
                aria-hidden
              >
                {page.name.slice(0, 1).toUpperCase()}
              </span>
            )}
          </div>
          <div className="min-w-0 flex-1 pb-1">
            <Link to={`/pages/${page.slug}`} className="block">
              <h3 className="break-words text-sm font-semibold">{page.name}</h3>
            </Link>
            <p className="text-xs text-muted">
              {t(`pages.category.${page.category}` as const)} ·{' '}
              {page.follower_count === 1 ? t('pages.followerOne') : t('pages.followers', { count: page.follower_count })}
            </p>
          </div>
        </div>
        {page.about ? (
          <p className="mt-2 line-clamp-2 text-sm text-muted" dir="auto">
            {page.about}
          </p>
        ) : null}
        <div className="mt-3">
          <Link to={`/pages/${page.slug}`} className="btn btn-secondary btn-sm">
            {page.can_manage ? t('pages.manage') : t('pages.open')}
          </Link>
        </div>
      </div>
    </article>
  );
}

export function PagesPage() {
  const { t } = useI18n();
  const toast = useToast();
  const queryClient = useQueryClient();
  const [query, setQuery] = useState('');
  const [category, setCategory] = useState<PageCategory | 'all'>('all');
  const [creating, setCreating] = useState(false);

  const pages = useQuery({
    queryKey: ['pages', query, category],
    queryFn: () => api.pages.list({ q: query || undefined, category: category === 'all' ? undefined : category }),
  });

  return (
    <div className="space-y-4">
      <header className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold">{t('pages.title')}</h1>
          <p className="mt-1 text-sm text-muted">{t('pages.subtitle')}</p>
        </div>
        <Button size="sm" onClick={() => setCreating(true)}>
          <Plus className="h-4 w-4" />
          {t('pages.create')}
        </Button>
      </header>

      <div className="flex flex-wrap items-center gap-2">
        <input
          className="input max-w-xs"
          placeholder={t('pages.searchPlaceholder')}
          value={query}
          onChange={(event) => setQuery(event.target.value)}
          maxLength={80}
          dir="auto"
        />
        <div className="flex gap-1">
          <button
            type="button"
            className={`btn btn-sm ${category === 'all' ? 'btn-primary' : 'btn-secondary'}`}
            onClick={() => setCategory('all')}
          >
            {t('pages.allCategories')}
          </button>
          {CATEGORIES.map((value) => (
            <button
              key={value}
              type="button"
              className={`btn btn-sm ${category === value ? 'btn-primary' : 'btn-secondary'}`}
              onClick={() => setCategory(value)}
            >
              {t(`pages.category.${value}` as const)}
            </button>
          ))}
        </div>
      </div>

      {pages.isLoading ? (
        <div className="grid gap-3 sm:grid-cols-2">
          <Skeleton className="h-32 w-full" />
          <Skeleton className="h-32 w-full" />
        </div>
      ) : (pages.data?.items.length ?? 0) === 0 ? (
        <EmptyState
          title={t('pages.empty')}
          body={t('pages.emptyBody')}
          action={
            <Button size="sm" onClick={() => setCreating(true)}>
              <Plus className="h-4 w-4" />
              {t('pages.create')}
            </Button>
          }
        />
      ) : (
        <div className="grid gap-3 sm:grid-cols-2">
          {pages.data!.items.map((page) => (
            <PageCard key={page.id} page={page} />
          ))}
        </div>
      )}

      <CreatePageModal
        open={creating}
        onClose={() => setCreating(false)}
        onCreated={(page) => {
          setCreating(false);
          toast.push(t('pages.created'), 'success');
          void queryClient.invalidateQueries({ queryKey: ['pages'] });
          window.location.assign(`/pages/${page.slug}`);
        }}
      />
    </div>
  );
}

function CreatePageModal({
  open,
  onClose,
  onCreated,
}: {
  open: boolean;
  onClose: () => void;
  onCreated: (page: SocialPage) => void;
}) {
  const { t } = useI18n();
  const toast = useToast();
  const [name, setName] = useState('');
  const [category, setCategory] = useState<PageCategory>('business');
  const [about, setAbout] = useState('');

  const create = useMutation({
    mutationFn: () => api.pages.create({ name, category, about: about || null }),
    onSuccess: onCreated,
    onError: (error) => toast.push(error instanceof ApiError ? error.message : t('pages.error'), 'error'),
  });

  return (
    <Modal open={open} onClose={onClose} title={t('pages.create')}>
      <form
        className="space-y-3"
        onSubmit={(event) => {
          event.preventDefault();
          if (!name.trim()) return;
          create.mutate();
        }}
      >
        <label className="block text-xs font-semibold text-muted">
          {t('pages.name')}
          <input
            className="input mt-1"
            value={name}
            onChange={(event) => setName(event.target.value)}
            maxLength={120}
            dir="auto"
            required
          />
        </label>
        <label className="block text-xs font-semibold text-muted">
          {t('pages.categoryLabel')}
          <select
            className="input mt-1"
            value={category}
            onChange={(event) => setCategory(event.target.value as PageCategory)}
          >
            {CATEGORIES.map((value) => (
              <option key={value} value={value}>
                {t(`pages.category.${value}` as const)}
              </option>
            ))}
          </select>
        </label>
        <label className="block text-xs font-semibold text-muted">
          {t('pages.about')}
          <textarea
            className="input mt-1 min-h-[80px]"
            value={about}
            onChange={(event) => setAbout(event.target.value)}
            maxLength={2000}
            dir="auto"
          />
        </label>
        <div className="flex justify-end gap-2">
          <Button variant="secondary" size="sm" onClick={onClose}>
            {t('common.cancel')}
          </Button>
          <Button type="submit" size="sm" loading={create.isPending} disabled={!name.trim()}>
            {t('pages.create')}
          </Button>
        </div>
      </form>
    </Modal>
  );
}

export function PageDetailPage() {
  const { slug = '' } = useParams();
  const { t, formatDateTime } = useI18n();
  const toast = useToast();
  const queryClient = useQueryClient();
  const { user } = useAuth();
  const [draft, setDraft] = useState('');

  const pageQuery = useQuery({ queryKey: ['page', slug], queryFn: () => api.pages.bySlug(slug) });
  const page = pageQuery.data;
  const posts = useQuery({
    queryKey: ['page-posts', page?.id],
    queryFn: () => api.pages.posts(page!.id),
    enabled: Boolean(page?.id),
  });
  const analytics = useQuery({
    queryKey: ['page-analytics', page?.id],
    queryFn: () => api.pages.analytics(page!.id),
    enabled: Boolean(page?.can_manage),
  });
  const team = useQuery({
    queryKey: ['page-team', page?.id],
    queryFn: () => api.pages.team(page!.id),
    enabled: Boolean(page?.can_manage),
  });

  const follow = useMutation({
    mutationFn: () => (page?.is_following ? api.pages.unfollow(page.id) : api.pages.follow(page!.id)),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['page', slug] });
      void queryClient.invalidateQueries({ queryKey: ['pages'] });
    },
    onError: (error) => toast.push(error instanceof ApiError ? error.message : t('pages.error'), 'error'),
  });

  const publish = useMutation({
    mutationFn: (body: string) => api.pages.createPost(page!.id, { body }),
    onSuccess: () => {
      setDraft('');
      void queryClient.invalidateQueries({ queryKey: ['page-posts', page?.id] });
      void queryClient.invalidateQueries({ queryKey: ['page', slug] });
      void queryClient.invalidateQueries({ queryKey: ['page-analytics', page?.id] });
    },
    onError: (error) => toast.push(error instanceof ApiError ? error.message : t('pages.error'), 'error'),
  });

  const removeMember = useMutation({
    mutationFn: (memberId: string) => api.pages.removeMember(page!.id, memberId),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['page-team', page?.id] });
      void queryClient.invalidateQueries({ queryKey: ['page', slug] });
    },
    onError: (error) => toast.push(error instanceof ApiError ? error.message : t('pages.error'), 'error'),
  });

  if (pageQuery.isLoading) return <Skeleton className="h-40 w-full rounded-2xl" />;
  if (!page) {
    return <EmptyState title={t('pages.notFound')} body={t('pages.notFoundBody')} />;
  }

  const changeImage = async (kind: 'avatar' | 'cover', file: File) => {
    try {
      const media = await api.content.uploadAttachment(file);
      await api.pages.update(page.id, kind === 'avatar' ? { avatar_id: media.id } : { cover_id: media.id });
      toast.push(t(kind === 'avatar' ? 'pages.photoSaved' : 'pages.coverSaved'), 'success');
      void queryClient.invalidateQueries({ queryKey: ['page', slug] });
      void queryClient.invalidateQueries({ queryKey: ['pages'] });
    } catch (error) {
      toast.push(error instanceof ApiError ? error.message : t('pages.error'), 'error');
    }
  };

  const isOwner = page.my_role === 'owner';

  return (
    <div className="space-y-4">
      <section className="rounded-2xl border bg-surface">
        <div className="relative h-40 overflow-hidden rounded-t-2xl sm:h-56">
          {page.cover ? (
            <img src={page.cover.url} alt="" className="h-full w-full object-cover" />
          ) : (
            <div className="h-full w-full" style={pageGradient(page)} aria-hidden />
          )}
          <div className="pointer-events-none absolute inset-x-0 bottom-0 h-24 bg-gradient-to-t from-black/55 to-transparent" />
          {page.can_manage ? (
            <label className="absolute end-3 top-3 cursor-pointer rounded-full bg-black/50 px-3 py-1.5 text-[11px] font-semibold text-white backdrop-blur">
              {t('pages.changeCover')}
              <input
                type="file"
                aria-hidden="true"
                accept="image/*"
                className="sr-only"
                onChange={(event) => {
                  const file = event.target.files?.[0];
                  if (file) void changeImage('cover', file);
                  event.target.value = '';
                }}
              />
            </label>
          ) : null}
        </div>
        <div className="px-5 pb-4">
          <div className="flex flex-wrap items-end gap-4">
            <div className="relative z-10 -mt-10 h-20 w-20 shrink-0 overflow-hidden rounded-full border-4 border-[color:var(--surface)] bg-surface-2 sm:-mt-12 sm:h-24 sm:w-24">
              {page.avatar ? (
                <img src={page.avatar.url} alt="" className="h-full w-full object-cover" />
              ) : (
                <span
                  className="grid h-full w-full place-items-center text-xl font-bold text-white"
                  style={{ backgroundColor: page.accent }}
                  aria-hidden
                >
                  {page.name.slice(0, 1).toUpperCase()}
                </span>
              )}
              {page.can_manage ? (
                <label className="absolute inset-0 grid cursor-pointer place-items-center bg-black/45 text-[10px] font-semibold text-white opacity-0 transition-opacity hover:opacity-100">
                  {t('pages.changePhoto')}
                  <input
                    type="file"
                    aria-hidden="true"
                    accept="image/*"
                    className="sr-only"
                    onChange={(event) => {
                      const file = event.target.files?.[0];
                      if (file) void changeImage('avatar', file);
                      event.target.value = '';
                    }}
                  />
                </label>
              ) : null}
            </div>
            <div className="min-w-0 flex-1 pb-1 pt-2">
              <h1 className="break-words text-xl font-bold sm:truncate">
                {page.name}
              </h1>
              <p className="mt-0.5 text-xs text-muted">
                {t(`pages.category.${page.category}` as const)} ·{' '}
                {page.follower_count === 1
                  ? t('pages.followerOne')
                  : t('pages.followers', { count: page.follower_count })}{' '}
                · {page.post_count === 1 ? t('pages.postOne') : t('pages.posts', { count: page.post_count })}
              </p>
              <div className="mt-1 flex flex-wrap items-center gap-3 text-xs">
                {page.website ? (
                  <a className="link" href={page.website} target="_blank" rel="noreferrer noopener">
                    {page.website}
                  </a>
                ) : null}
                {page.location ? <span className="text-muted">{page.location}</span> : null}
              </div>
            </div>
            <div className="flex w-full items-center gap-2 pb-1 sm:w-auto">
              {page.my_role ? (
                <span className="rounded-full border px-2 py-1 text-[11px] font-semibold text-muted">
                  {t(`pages.role.${page.my_role}` as const)}
                </span>
              ) : (
                <Button size="sm" onClick={() => follow.mutate()} loading={follow.isPending}>
                  <Users className="h-4 w-4" />
                  {t('pages.follow')}
                </Button>
              )}
              {page.is_following && page.my_role === 'member' ? (
                <Button size="sm" variant="secondary" onClick={() => follow.mutate()} loading={follow.isPending}>
                  <UserMinus className="h-4 w-4" />
                  {t('pages.unfollow')}
                </Button>
              ) : null}
            </div>
          </div>
          {page.about ? (
            <p className="mt-3 max-w-2xl text-sm text-muted" dir="auto">
              {page.about}
            </p>
          ) : null}
        </div>
      </section>

      {page.can_post ? (
        <form
          className="card space-y-2 p-4"
          onSubmit={(event) => {
            event.preventDefault();
            const body = draft.trim();
            if (!body) return;
            publish.mutate(body);
          }}
        >
          <textarea
            className="input min-h-[90px]"
            placeholder={t('pages.composerPlaceholder')}
            value={draft}
            onChange={(event) => setDraft(event.target.value)}
            maxLength={5000}
            dir="auto"
          />
          <div className="flex justify-end">
            <Button type="submit" size="sm" loading={publish.isPending} disabled={!draft.trim()}>
              {t('pages.publish')}
            </Button>
          </div>
        </form>
      ) : null}

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-[1fr_320px]">
        <section className="space-y-3">
          {posts.isLoading ? <Skeleton className="h-28 w-full" /> : null}
          {(posts.data?.items.length ?? 0) === 0 && !posts.isLoading ? (
            <EmptyState title={t('pages.noPosts')} body={page.can_post ? t('pages.noPostsOwner') : undefined} />
          ) : null}
          {posts.data?.items.map((post) => (
            <PostCard
              key={post.id}
              post={post}
              avatarUrl={null}
              displayName={page.name}
              onRemoved={() => queryClient.invalidateQueries({ queryKey: ['page-posts', page.id] })}
            />
          ))}
        </section>

        <aside className="space-y-4">
          {page.can_manage ? (
            <section className="card p-4">
              <h2 className="flex items-center gap-2 text-sm font-semibold">
                <BarChart3 className="h-4 w-4" />
                {t('pages.analytics')}
              </h2>
              {analytics.isLoading ? (
                <Skeleton className="mt-2 h-24 w-full" />
              ) : analytics.data ? (
                <dl className="mt-3 grid grid-cols-2 gap-2 text-sm">
                  <div>
                    <dt className="text-xs text-muted">{t('pages.followersLabel')}</dt>
                    <dd className="text-lg font-bold">{analytics.data.followers}</dd>
                  </div>
                  <div>
                    <dt className="text-xs text-muted">{t('pages.newFollowers')}</dt>
                    <dd className="text-lg font-bold">{analytics.data.new_followers_7d}</dd>
                  </div>
                  <div>
                    <dt className="text-xs text-muted">{t('pages.reactions')}</dt>
                    <dd className="text-lg font-bold">{analytics.data.reactions}</dd>
                  </div>
                  <div>
                    <dt className="text-xs text-muted">{t('pages.comments')}</dt>
                    <dd className="text-lg font-bold">{analytics.data.comments}</dd>
                  </div>
                </dl>
              ) : (
                <p className="mt-2 text-xs text-muted">{t('pages.error')}</p>
              )}
              {analytics.data && analytics.data.top_posts.length > 0 ? (
                <ul className="mt-3 space-y-1 border-t pt-2 text-xs">
                  {analytics.data.top_posts.map((post) => (
                    <li key={post.id} className="truncate text-muted">
                      {post.reactions} ♥ · {post.comments} 💬 — {post.body || t('pages.untitled')}
                    </li>
                  ))}
                </ul>
              ) : null}
            </section>
          ) : null}

          {page.can_manage ? (
            <section className="card p-4">
              <h2 className="text-sm font-semibold">{t('pages.team')}</h2>
              {team.data ? (
                <ul className="mt-2 space-y-2">
                  {team.data.items.map((member) => (
                    <li key={member.user.id} className="flex items-center gap-2">
                      <Avatar src={member.user.avatar_url} name={member.user.display_name} size="sm" />
                      <span className="min-w-0 flex-1">
                        <span className="block truncate text-sm">{member.user.display_name}</span>
                        <span className="block text-[11px] text-muted">{t(`pages.role.${member.role}` as const)}</span>
                      </span>
                      {isOwner && member.role !== 'owner' ? (
                        <button
                          type="button"
                          className="text-[11px] link"
                          onClick={() => removeMember.mutate(member.user.id)}
                        >
                          {t('pages.remove')}
                        </button>
                      ) : null}
                    </li>
                  ))}
                </ul>
              ) : (
                <Skeleton className="mt-2 h-16 w-full" />
              )}
            </section>
          ) : null}

          <p className="px-1 text-[11px] text-muted">
            {t('pages.createdOn', { date: formatDateTime(page.created_at) })}
            {user ? '' : ''}
          </p>
        </aside>
      </div>
    </div>
  );
}
