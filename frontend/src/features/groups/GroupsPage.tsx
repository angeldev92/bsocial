import { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Link, useParams } from 'react-router-dom';
import { Check, Copy, Globe, Link2, Lock, LogOut, Plus, Settings2, Users, X } from 'lucide-react';
import { api, ApiError } from '@/lib/api';
import type { Group, GroupPrivacy, GroupRole } from '@/lib/types';
import { Avatar } from '@/components/ui/Avatar';
import { Button } from '@/components/ui/Button';
import { EmptyState } from '@/components/ui/EmptyState';
import { Modal } from '@/components/ui/Modal';
import { Skeleton } from '@/components/ui/Skeleton';
import { useToast } from '@/components/ui/Toast';
import { PostCard } from '@/features/feed/PostCard';
import { useI18n } from '@/i18n';

function GroupCard({ group, onJoin }: { group: Group; onJoin: (group: Group) => void }) {
  const { t } = useI18n();
  return (
    <article className="flex flex-col gap-2 rounded-2xl border bg-surface p-4">
      <div className="flex items-start justify-between gap-2">
        <Link to={`/groups/${group.slug}`} className="min-w-0">
          <h3 className="truncate text-sm font-semibold">{group.name}</h3>
          <p className="text-xs text-muted">
            {group.privacy === 'private' ? t('groups.private') : t('groups.public')} ·{' '}
            {t('groups.members', { count: group.member_count })}
          </p>
        </Link>
        {group.privacy === 'private' ? (
          <Lock className="h-4 w-4 shrink-0 text-muted" />
        ) : (
          <Globe className="h-4 w-4 shrink-0 text-muted" />
        )}
      </div>
      {group.description ? (
        <p className="line-clamp-2 text-sm text-muted" dir="auto">
          {group.description}
        </p>
      ) : null}
      <div className="mt-auto flex items-center gap-2 pt-1">
        {group.is_member ? (
          <Link to={`/groups/${group.slug}`} className="btn btn-secondary btn-sm">
            {t('groups.open')}
          </Link>
        ) : (
          <Button size="sm" onClick={() => onJoin(group)}>
            {group.privacy === 'private' ? t('groups.requestToJoin') : t('groups.join')}
          </Button>
        )}
      </div>
    </article>
  );
}

export function GroupsPage() {
  const { t } = useI18n();
  const toast = useToast();
  const queryClient = useQueryClient();
  const [query, setQuery] = useState('');
  const [creating, setCreating] = useState(false);

  const groups = useQuery({ queryKey: ['groups', query], queryFn: () => api.groups.list({ q: query || undefined, limit: 30 }) });

  const join = useMutation({
    mutationFn: (group: Group) => api.groups.join(group.id),
    onSuccess: (result) => {
      toast.push(
        result.status === 'joined' ? t('groups.joined') : t('groups.requested'),
        'success',
      );
      void queryClient.invalidateQueries({ queryKey: ['groups'] });
    },
    onError: (error) => toast.push(error instanceof ApiError ? error.message : t('groups.error'), 'error'),
  });

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-lg font-semibold">{t('groups.title')}</h1>
          <p className="text-sm text-muted">{t('groups.subtitle')}</p>
        </div>
        <Button size="sm" onClick={() => setCreating(true)}>
          <Plus className="h-4 w-4" />
          {t('groups.create')}
        </Button>
      </div>

      <input
        value={query}
        onChange={(event) => setQuery(event.target.value)}
        placeholder={t('groups.searchPlaceholder')}
        className="input"
        dir="auto"
      />

      {groups.isLoading ? (
        <Skeleton className="h-32 w-full rounded-2xl" />
      ) : (groups.data?.items.length ?? 0) === 0 ? (
        <EmptyState icon={<Users className="h-6 w-6" />} title={t('groups.emptyTitle')} body={t('groups.emptyBody')} />
      ) : (
        <div className="grid gap-3 sm:grid-cols-2">
          {groups.data?.items.map((group) => (
            <GroupCard key={group.id} group={group} onJoin={(value) => join.mutate(value)} />
          ))}
        </div>
      )}

      <CreateGroupModal open={creating} onClose={() => setCreating(false)} />
    </div>
  );
}

function CreateGroupModal({ open, onClose }: { open: boolean; onClose: () => void }) {
  const { t } = useI18n();
  const toast = useToast();
  const queryClient = useQueryClient();
  const [name, setName] = useState('');
  const [description, setDescription] = useState('');
  const [rules, setRules] = useState('');
  const [privacy, setPrivacy] = useState<GroupPrivacy>('public');

  const create = useMutation({
    mutationFn: () =>
      api.groups.create({
        name: name.trim(),
        description: description.trim() || null,
        rules: rules.trim() || null,
        privacy,
      }),
    onSuccess: () => {
      setName('');
      setDescription('');
      setRules('');
      toast.push(t('groups.created'), 'success');
      void queryClient.invalidateQueries({ queryKey: ['groups'] });
      onClose();
    },
    onError: (error) => toast.push(error instanceof ApiError ? error.message : t('groups.error'), 'error'),
  });

  return (
    <Modal open={open} onClose={onClose} title={t('groups.create')}>
      <div className="space-y-3">
        <label className="block">
          <span className="label">{t('groups.name')}</span>
          <input value={name} onChange={(event) => setName(event.target.value)} className="input" maxLength={120} dir="auto" />
        </label>
        <label className="block">
          <span className="label">{t('groups.description')}</span>
          <textarea
            value={description}
            onChange={(event) => setDescription(event.target.value)}
            className="input min-h-20"
            maxLength={2000}
            dir="auto"
          />
        </label>
        <label className="block">
          <span className="label">{t('groups.rules')}</span>
          <textarea
            value={rules}
            onChange={(event) => setRules(event.target.value)}
            className="input min-h-20"
            maxLength={5000}
            placeholder={t('groups.rulesPlaceholder')}
            dir="auto"
          />
        </label>
        <label className="block">
          <span className="label">{t('groups.privacy')}</span>
          <select value={privacy} onChange={(event) => setPrivacy(event.target.value as GroupPrivacy)} className="input">
            <option value="public">{t('groups.publicOption')}</option>
            <option value="private">{t('groups.privateOption')}</option>
          </select>
        </label>
        <div className="flex justify-end gap-2">
          <Button variant="secondary" onClick={onClose}>
            {t('common.cancel')}
          </Button>
          <Button onClick={() => create.mutate()} disabled={name.trim().length < 2} loading={create.isPending}>
            {t('groups.create')}
          </Button>
        </div>
      </div>
    </Modal>
  );
}

export function GroupDetailPage() {
  const { slug = '' } = useParams();
  const { t, formatDate } = useI18n();
  const toast = useToast();
  const queryClient = useQueryClient();
  const [body, setBody] = useState('');
  const [managing, setManaging] = useState(false);

  const group = useQuery({ queryKey: ['group', slug], queryFn: () => api.groups.bySlug(slug) });
  const posts = useQuery({
    queryKey: ['group-posts', group.data?.id],
    queryFn: () => api.groups.posts(group.data!.id),
    enabled: Boolean(group.data?.id),
  });
  const requests = useQuery({
    queryKey: ['group-requests', group.data?.id],
    queryFn: () => api.groups.requests(group.data!.id),
    enabled: Boolean(group.data?.can_manage),
  });
  const members = useQuery({
    queryKey: ['group-members', group.data?.id],
    queryFn: () => api.groups.members(group.data!.id),
    enabled: Boolean(group.data?.id),
  });

  const refresh = () => {
    void queryClient.invalidateQueries({ queryKey: ['group', slug] });
    void queryClient.invalidateQueries({ queryKey: ['group-posts'] });
    void queryClient.invalidateQueries({ queryKey: ['group-requests'] });
    void queryClient.invalidateQueries({ queryKey: ['group-members'] });
  };

  const join = useMutation({
    mutationFn: () => api.groups.join(group.data!.id),
    onSuccess: (result) => {
      toast.push(result.status === 'joined' ? t('groups.joined') : t('groups.requested'), 'success');
      refresh();
    },
    onError: (error) => toast.push(error instanceof ApiError ? error.message : t('groups.error'), 'error'),
  });

  const leave = useMutation({
    mutationFn: () => api.groups.leave(group.data!.id),
    onSuccess: () => {
      toast.push(t('groups.left'), 'success');
      refresh();
    },
    onError: (error) => toast.push(error instanceof ApiError ? error.message : t('groups.error'), 'error'),
  });

  const post = useMutation({
    mutationFn: () => api.groups.createPost(group.data!.id, { body: body.trim() }),
    onSuccess: () => {
      setBody('');
      refresh();
    },
    onError: (error) => toast.push(error instanceof ApiError ? error.message : t('groups.error'), 'error'),
  });

  if (group.isLoading) return <Skeleton className="h-48 w-full rounded-2xl" />;
  if (group.isError || !group.data) {
    return <EmptyState icon={<Lock className="h-6 w-6" />} title={t('groups.notFound')} body={t('groups.notFoundBody')} />;
  }

  const current = group.data;

  return (
    <div className="space-y-4">
      <header className="rounded-2xl border bg-surface p-5">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div className="min-w-0">
            <h1 className="text-xl font-semibold" dir="auto">
              {current.name}
            </h1>
            <p className="text-xs text-muted">
              {current.privacy === 'private' ? t('groups.private') : t('groups.public')} ·{' '}
              {t('groups.members', { count: current.member_count })} · {formatDate(current.created_at)}
            </p>
          </div>
          <div className="flex items-center gap-2">
            {current.can_manage ? (
              <Button variant="secondary" size="sm" onClick={() => setManaging(true)}>
                <Settings2 className="h-4 w-4" />
                {t('groups.manage')}
              </Button>
            ) : null}
            {current.is_member ? (
              current.my_role === 'owner' ? null : (
                <Button variant="secondary" size="sm" onClick={() => leave.mutate()} loading={leave.isPending}>
                  <LogOut className="h-4 w-4" />
                  {t('groups.leave')}
                </Button>
              )
            ) : (
              <Button size="sm" onClick={() => join.mutate()} loading={join.isPending}>
                {current.privacy === 'private' ? t('groups.requestToJoin') : t('groups.join')}
              </Button>
            )}
          </div>
        </div>
        {current.description ? (
          <p className="mt-3 text-sm" dir="auto">
            {current.description}
          </p>
        ) : null}
        {current.rules ? (
          <details className="mt-3 rounded-xl bg-surface-2 p-3">
            <summary className="cursor-pointer text-sm font-semibold">{t('groups.rules')}</summary>
            <p className="mt-2 whitespace-pre-line text-sm text-muted" dir="auto">
              {current.rules}
            </p>
          </details>
        ) : null}
      </header>

      {current.is_member ? (
        <form
          className="rounded-2xl border bg-surface p-4"
          onSubmit={(event) => {
            event.preventDefault();
            if (body.trim()) post.mutate();
          }}
        >
          <textarea
            value={body}
            onChange={(event) => setBody(event.target.value)}
            className="input min-h-20"
            placeholder={t('groups.postPlaceholder')}
            maxLength={5000}
            dir="auto"
          />
          <div className="mt-2 flex justify-end">
            <Button type="submit" size="sm" disabled={!body.trim()} loading={post.isPending}>
              {t('groups.post')}
            </Button>
          </div>
        </form>
      ) : null}

      {requests.data && requests.data.length > 0 ? (
        <section className="rounded-2xl border bg-surface p-4">
          <h2 className="mb-2 text-sm font-semibold">{t('groups.requests')}</h2>
          <ul className="space-y-2">
            {requests.data.map((request) => (
              <li key={request.id} className="flex items-center gap-2">
                <Avatar src={request.user.avatar_url} name={request.user.display_name} size="sm" />
                <div className="min-w-0 flex-1">
                  <p className="truncate text-sm font-medium">{request.user.display_name}</p>
                  {request.message ? (
                    <p className="truncate text-xs text-muted" dir="auto">
                      {request.message}
                    </p>
                  ) : null}
                </div>
                <Button
                  size="sm"
                  onClick={async () => {
                    await api.groups.approve(current.id, request.id);
                    refresh();
                  }}
                >
                  <Check className="h-4 w-4" />
                </Button>
                <Button
                  size="sm"
                  variant="secondary"
                  onClick={async () => {
                    await api.groups.decline(current.id, request.id);
                    refresh();
                  }}
                >
                  <X className="h-4 w-4" />
                </Button>
              </li>
            ))}
          </ul>
        </section>
      ) : null}

      <section className="space-y-3">
        {posts.isLoading ? (
          <Skeleton className="h-32 w-full rounded-2xl" />
        ) : (posts.data?.items.length ?? 0) === 0 ? (
          <EmptyState icon={<Users className="h-6 w-6" />} title={t('groups.noPosts')} body={t('groups.noPostsBody')} />
        ) : (
          posts.data?.items.map((item) => (
            <PostCard
              key={item.id}
              post={item}
              avatarUrl={item.author.avatar_url}
              displayName={item.author.display_name}
              onRemoved={refresh}
            />
          ))
        )}
      </section>

      <section className="rounded-2xl border bg-surface p-4">
        <h2 className="mb-2 text-sm font-semibold">{t('groups.membersTitle')}</h2>
        <ul className="flex flex-wrap gap-3">
          {members.data?.items.map((member) => (
            <li key={member.user.id} className="flex items-center gap-2">
              <Avatar src={member.user.avatar_url} name={member.user.display_name} size="sm" />
              <Link to={`/u/${member.user.username}`} className="text-sm">
                {member.user.display_name}
              </Link>
              {member.role !== 'member' ? (
                <span className="rounded-full bg-surface-2 px-2 py-0.5 text-[11px] font-semibold text-muted">
                  {t(`groups.role.${member.role}` as const)}
                </span>
              ) : null}
            </li>
          ))}
        </ul>
      </section>

      <ManageGroupModal
        open={managing}
        onClose={() => setManaging(false)}
        group={current}
        onSaved={refresh}
      />
    </div>
  );
}

function ManageGroupModal({
  open,
  onClose,
  group,
  onSaved,
}: {
  open: boolean;
  onClose: () => void;
  group: Group;
  onSaved: () => void;
}) {
  const { t } = useI18n();
  const toast = useToast();
  const [name, setName] = useState(group.name);
  const [description, setDescription] = useState(group.description ?? '');
  const [rules, setRules] = useState(group.rules ?? '');
  const [privacy, setPrivacy] = useState<GroupPrivacy>(group.privacy);

  const save = useMutation({
    mutationFn: () => api.groups.update(group.id, { name, description: description || null, rules: rules || null, privacy }),
    onSuccess: () => {
      toast.push(t('groups.saved'), 'success');
      onSaved();
      onClose();
    },
    onError: (error) => toast.push(error instanceof ApiError ? error.message : t('groups.error'), 'error'),
  });

  const remove = useMutation({
    mutationFn: () => api.groups.remove(group.id),
    onSuccess: () => {
      toast.push(t('groups.deleted'), 'success');
      window.location.assign('/groups');
    },
    onError: (error) => toast.push(error instanceof ApiError ? error.message : t('groups.error'), 'error'),
  });

  return (
    <Modal open={open} onClose={onClose} title={t('groups.manage')}>
      <div className="space-y-3">
        <label className="block">
          <span className="label">{t('groups.name')}</span>
          <input value={name} onChange={(event) => setName(event.target.value)} className="input" dir="auto" />
        </label>
        <label className="block">
          <span className="label">{t('groups.description')}</span>
          <textarea value={description} onChange={(event) => setDescription(event.target.value)} className="input min-h-20" dir="auto" />
        </label>
        <label className="block">
          <span className="label">{t('groups.rules')}</span>
          <textarea value={rules} onChange={(event) => setRules(event.target.value)} className="input min-h-24" dir="auto" />
        </label>
        <label className="block">
          <span className="label">{t('groups.privacy')}</span>
          <select value={privacy} onChange={(event) => setPrivacy(event.target.value as GroupPrivacy)} className="input">
            <option value="public">{t('groups.publicOption')}</option>
            <option value="private">{t('groups.privateOption')}</option>
          </select>
        </label>
        <InviteSection group={group} />

        <div className="flex justify-between gap-2">
          <Button
            variant="danger"
            onClick={() => {
              if (window.confirm(t('groups.confirmDelete'))) remove.mutate();
            }}
            loading={remove.isPending}
          >
            {t('groups.delete')}
          </Button>
          <div className="flex gap-2">
            <Button variant="secondary" onClick={onClose}>
              {t('common.cancel')}
            </Button>
            <Button onClick={() => save.mutate()} loading={save.isPending}>
              {t('common.save')}
            </Button>
          </div>
        </div>
      </div>
    </Modal>
  );
}

export type { GroupRole };


/**
 * A private group has no public page, so an invite link is the only way someone outside
 * can find it and ask to join. The token is shown once, right after it is created.
 */
function InviteSection({ group }: { group: Group }) {
  const { t } = useI18n();
  const toast = useToast();
  const [created, setCreated] = useState<{ id: string; url: string } | null>(null);

  const create = useMutation({
    mutationFn: () => api.groups.createInvite(group.id),
    onSuccess: (invite) => {
      setCreated({ id: invite.id, url: `${window.location.origin}/join/${invite.token}` });
    },
    onError: (error) => toast.push(error instanceof ApiError ? error.message : t('groups.error'), 'error'),
  });

  const revoke = useMutation({
    mutationFn: (inviteId: string) => api.groups.revokeInvite(group.id, inviteId),
    onSuccess: () => {
      setCreated(null);
      toast.push(t('invite.revoked'), 'success');
    },
    onError: (error) => toast.push(error instanceof ApiError ? error.message : t('groups.error'), 'error'),
  });

  return (
    <div className="rounded-xl border p-3">
      <p className="text-sm font-semibold">{t('invite.title')}</p>
      <p className="mt-1 text-xs text-muted">{t('invite.hint')}</p>
      {created ? (
        <div className="mt-2 space-y-2">
          <input readOnly value={created.url} className="input text-xs" onFocus={(event) => event.currentTarget.select()} />
          <div className="flex gap-2">
            <Button
              size="sm"
              onClick={async () => {
                try {
                  await navigator.clipboard.writeText(created.url);
                  toast.push(t('common.copied'), 'success');
                } catch {
                  toast.push(created.url, 'success');
                }
              }}
            >
              <Copy className="h-3.5 w-3.5" />
              {t('common.copy')}
            </Button>
            <Button size="sm" variant="secondary" onClick={() => revoke.mutate(created.id)} loading={revoke.isPending}>
              {t('invite.revoke')}
            </Button>
          </div>
        </div>
      ) : (
        <Button size="sm" variant="secondary" className="mt-2" onClick={() => create.mutate()} loading={create.isPending}>
          <Link2 className="h-3.5 w-3.5" />
          {t('invite.create')}
        </Button>
      )}
    </div>
  );
}
