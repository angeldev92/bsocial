import { useEffect, useMemo, useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Link } from 'react-router-dom';
import { Check, Plus, Send, X } from 'lucide-react';
import { api, ApiError } from '@/lib/api';
import { Avatar } from '@/components/ui/Avatar';
import { Button } from '@/components/ui/Button';
import { EmptyState } from '@/components/ui/EmptyState';
import { Modal } from '@/components/ui/Modal';
import { Skeleton } from '@/components/ui/Skeleton';
import { useI18n } from '@/i18n';
import { useAuth } from '@/features/auth/AuthProvider';
import { useToast } from '@/components/ui/Toast';
import { cn } from '@/lib/utils';
import type { ConversationOut } from '@/lib/types';
import { useMessagesSocket, type LiveMessage, type SocketEvent } from './useMessagesSocket';

export function MessagesPage() {
  const { t, formatDateTime } = useI18n();
  const { user, status } = useAuth();
  const toast = useToast();
  const queryClient = useQueryClient();
  const [activeId, setActiveId] = useState<string | null>(null);
  const [draft, setDraft] = useState('');
  const [typingFrom, setTypingFrom] = useState<string | null>(null);
  const [live, setLive] = useState<LiveMessage[]>([]);
  const [picking, setPicking] = useState(false);

  const inbox = useQuery({ queryKey: ['conversations'], queryFn: () => api.conversations.list(30) });
  const requests = useQuery({
    queryKey: ['message-requests', 'incoming'],
    queryFn: () => api.conversations.requests('incoming', 20),
  });
  const sent = useQuery({
    queryKey: ['message-requests', 'outgoing'],
    queryFn: () => api.conversations.requests('outgoing', 20),
  });

  // A pending request is not in the inbox, but it must still open in this pane.
  const known = useMemo(() => {
    const seen = new Set<string>();
    return [...(requests.data?.items ?? []), ...(sent.data?.items ?? []), ...(inbox.data?.items ?? [])].filter((item) => {
      if (seen.has(item.id)) return false;
      seen.add(item.id);
      return true;
    });
  }, [requests.data, sent.data, inbox.data]);

  const active = activeId ?? inbox.data?.items[0]?.id ?? null;
  const listed = known.find((item) => item.id === active) ?? null;
  // A thread the user just started (or a request) may not be in either list yet.
  const fetched = useQuery({
    queryKey: ['conversation', active],
    queryFn: () => api.conversations.get(active!),
    enabled: Boolean(active) && listed === null,
  });
  const conversation = listed ?? fetched.data ?? null;
  const hasThreads = known.length > 0;
  const isRequest = conversation?.request_status === 'requested';
  const requestIsMine = Boolean(isRequest && conversation?.requested_by === user?.id);

  const messages = useQuery({
    queryKey: ['messages', active],
    queryFn: () => api.conversations.messages(active!, { limit: 50 }),
    enabled: Boolean(active),
  });

  const onEvent = (event: SocketEvent) => {
    if (event.type === 'typing' && event.conversation_id === active && event.user_id !== user?.id) {
      setTypingFrom(event.user_id ?? null);
      window.setTimeout(() => setTypingFrom(null), 2500);
      return;
    }
    if (event.type === 'message.created' && event.message) {
      if (event.message.conversation_id === active) {
        setLive((current) =>
          current.some((item) => item.id === event.message!.id) ? current : [...current, event.message!],
        );
      }
      void queryClient.invalidateQueries({ queryKey: ['conversations'] });
      if (event.message.conversation_id === active && event.message.sender_id !== user?.id) {
        void api.conversations.markRead(active!);
      }
    }
  };
  const { connected, send } = useMessagesSocket(onEvent, status === 'authenticated');

  useEffect(() => {
    setLive([]);
    setTypingFrom(null);
    if (active) void api.conversations.markRead(active);
  }, [active]);

  const decide = useMutation({
    mutationFn: async ({ id, accept }: { id: string; accept: boolean }) => {
      if (accept) await api.conversations.accept(id);
      else await api.conversations.decline(id);
    },
    onSuccess: (_result, variables) => {
      toast.push(t(variables.accept ? 'messages.requestAccepted' : 'messages.requestDeclined'), 'success');
      if (!variables.accept) setActiveId(null);
      void queryClient.invalidateQueries({ queryKey: ['conversation', variables.id] });
      void queryClient.invalidateQueries({ queryKey: ['conversations'] });
      void queryClient.invalidateQueries({ queryKey: ['message-requests'] });
    },
    onError: () => toast.push(t('messages.requestError'), 'error'),
  });

  const sendMessage = useMutation({
    mutationFn: (body: string) => api.conversations.send(active!, body),
    onSuccess: () => {
      setDraft('');
      // The server also echoes the message over the socket; refetching keeps the
      // thread correct even when the socket is reconnecting.
      void queryClient.invalidateQueries({ queryKey: ['messages', active] });
      void queryClient.invalidateQueries({ queryKey: ['conversations'] });
      void queryClient.invalidateQueries({ queryKey: ['message-requests'] });
    },
    onError: () => toast.push(t('messages.error'), 'error'),
  });

  const stored = messages.data?.items ?? [];
  const shown = useMemo(() => {
    const seen = new Set(stored.map((item) => item.id));
    return [...stored, ...live.filter((item) => !seen.has(item.id))];
  }, [stored, live]);

  // A requester may send a single message until the recipient accepts.
  const mineCount = shown.filter((message) =>
    'is_mine' in message ? message.is_mine : message.sender_id === user?.id,
  ).length;
  const canWrite = !isRequest || (requestIsMine && mineCount === 0);

  function label(item: ConversationOut): string {
    if (item.title) return item.title;
    const other = item.participants.find((person) => person.id !== user?.id);
    return other?.display_name ?? t('messages.title');
  }

  return (
    <div className="space-y-4">
      <NewMessageModal
        open={picking}
        onClose={() => setPicking(false)}
        onStarted={(started) => {
          setPicking(false);
          setActiveId(started.id);
          if (started.request_status === 'requested') toast.push(t('messages.requestSent'), 'success');
          void queryClient.invalidateQueries({ queryKey: ['conversations'] });
          void queryClient.invalidateQueries({ queryKey: ['message-requests'] });
        }}
      />
      <header className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold">{t('messages.title')}</h1>
          <p className="mt-1 text-sm text-muted">{t('messages.subtitle')}</p>
        </div>
        {hasThreads ? (
          <Button size="sm" onClick={() => setPicking(true)}>
            <Plus className="h-4 w-4" />
            {t('messages.newMessage')}
          </Button>
        ) : null}
      </header>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-[320px_1fr]">
        <section className="card divide-y overflow-hidden">
          {(requests.data?.items.length ?? 0) > 0 ? (
            <div className="bg-surface-2/60">
              <p className="px-4 pt-3 text-[11px] font-bold uppercase tracking-wide text-muted">
                {t('messages.requests')} · {requests.data!.items.length}
              </p>
              <ul className="divide-y">
                {requests.data!.items.map((item) => {
                  const other = item.participants.find((person) => person.id !== user?.id);
                  return (
                    <li key={item.id} className={cn('px-3 py-2', item.id === active && 'bg-surface-2')}>
                      <button
                        type="button"
                        onClick={() => setActiveId(item.id)}
                        className="flex w-full items-center gap-2 text-start"
                      >
                        <Avatar src={other?.avatar_url ?? null} name={label(item)} size="sm" />
                        <span className="min-w-0 flex-1">
                          <span className="block truncate text-sm font-semibold">{label(item)}</span>
                          <span className="block truncate text-[11px] text-muted">{t('messages.requestFrom')}</span>
                        </span>
                      </button>
                      <div className="mt-1.5 flex gap-2">
                        <Button
                          size="sm"
                          onClick={() => decide.mutate({ id: item.id, accept: true })}
                          loading={decide.isPending && decide.variables?.id === item.id && decide.variables.accept}
                        >
                          <Check className="h-3.5 w-3.5" />
                          {t('messages.accept')}
                        </Button>
                        <Button
                          size="sm"
                          variant="secondary"
                          onClick={() => decide.mutate({ id: item.id, accept: false })}
                          loading={decide.isPending && decide.variables?.id === item.id && !decide.variables.accept}
                        >
                          <X className="h-3.5 w-3.5" />
                          {t('messages.decline')}
                        </Button>
                      </div>
                    </li>
                  );
                })}
              </ul>
            </div>
          ) : null}
          {(sent.data?.items.length ?? 0) > 0 ? (
            <div className="bg-surface-2/40">
              <p className="px-4 pt-3 text-[11px] font-bold uppercase tracking-wide text-muted">
                {t('messages.sentRequests')} · {sent.data!.items.length}
              </p>
              <ul className="pb-2">
                {sent.data!.items.map((item) => {
                  const other = item.participants.find((person) => person.id !== user?.id);
                  return (
                    <li key={item.id}>
                      <button
                        type="button"
                        onClick={() => setActiveId(item.id)}
                        className={cn(
                          'flex w-full items-center gap-2 px-3 py-2 text-start hover:bg-surface-2',
                          item.id === active && 'bg-surface-2',
                        )}
                      >
                        <Avatar src={other?.avatar_url ?? null} name={label(item)} size="sm" />
                        <span className="min-w-0 flex-1">
                          <span className="block truncate text-sm font-semibold">{label(item)}</span>
                          <span className="block truncate text-[11px] text-muted">{t('messages.waiting')}</span>
                        </span>
                      </button>
                    </li>
                  );
                })}
              </ul>
            </div>
          ) : null}
          {inbox.isLoading ? (
            <div className="space-y-3 p-4">
              <Skeleton className="h-12 w-full" />
              <Skeleton className="h-12 w-full" />
            </div>
          ) : (inbox.data?.items.length ?? 0) === 0 ? (
            <div className="p-5">
              <EmptyState
                title={t('messages.empty')}
                body={t('messages.emptyBody')}
                action={
                  <Button size="sm" onClick={() => setPicking(true)}>
                    <Plus className="h-4 w-4" />
                    {t('messages.newMessage')}
                  </Button>
                }
              />
            </div>
          ) : (
            inbox.data!.items.map((item) => {
              const other = item.participants.find((person) => person.id !== user?.id);
              return (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => setActiveId(item.id)}
                  className={cn(
                    'flex w-full items-center gap-3 px-4 py-3 text-start hover:bg-surface-2',
                    item.id === active && 'bg-surface-2',
                  )}
                >
                  <Avatar src={other?.avatar_url ?? null} name={label(item)} />
                  <span className="min-w-0 flex-1">
                    <span className="flex items-center justify-between gap-2">
                      <span className="truncate text-sm font-semibold">{label(item)}</span>
                      {item.unread > 0 ? (
                        <span className="rounded-full bg-[color:var(--primary)] px-1.5 text-[10px] font-bold text-white">
                          {item.unread}
                        </span>
                      ) : null}
                    </span>
                    <span className="block truncate text-xs text-muted">
                      {item.last_message?.body || '—'}
                    </span>
                  </span>
                </button>
              );
            })
          )}
        </section>

        {!conversation && !hasThreads ? null : (
        <section className="card flex min-h-[420px] flex-col">
          {!conversation ? (
            // With threads to choose from, the empty pane says what to do next.
            <div className="flex flex-1 items-center justify-center p-6">
              <EmptyState title={t('messages.pick')} />
            </div>
          ) : (
            <>
              <header className="flex items-center justify-between gap-2 border-b px-4 py-3">
                <div className="flex items-center gap-2">
                  <Avatar
                    src={conversation.participants.find((person) => person.id !== user?.id)?.avatar_url ?? null}
                    name={label(conversation)}
                    size="sm"
                  />
                  <div>
                    <p className="text-sm font-semibold">{label(conversation)}</p>
                    <p className="text-[11px] text-muted">
                      {typingFrom ? t('messages.typing') : connected ? t('messages.online') : t('messages.offline')}
                    </p>
                  </div>
                </div>
                <Link to="/friends" className="text-xs link">
                  {t('messages.start')}
                </Link>
              </header>

              {isRequest ? (
                <div className="flex flex-wrap items-center justify-between gap-2 border-b bg-surface-2 px-4 py-2.5">
                  <p className="text-xs text-muted">
                    {requestIsMine ? t('messages.requestMine') : t('messages.requestWaiting')}
                  </p>
                  {requestIsMine ? null : (
                    <div className="flex gap-2">
                      <Button
                        size="sm"
                        onClick={() => decide.mutate({ id: conversation.id, accept: true })}
                        loading={decide.isPending && decide.variables?.accept}
                      >
                        <Check className="h-3.5 w-3.5" />
                        {t('messages.accept')}
                      </Button>
                      <Button
                        size="sm"
                        variant="secondary"
                        onClick={() => decide.mutate({ id: conversation.id, accept: false })}
                        loading={decide.isPending && decide.variables?.accept === false}
                      >
                        <X className="h-3.5 w-3.5" />
                        {t('messages.decline')}
                      </Button>
                    </div>
                  )}
                </div>
              ) : null}

              <div className="flex-1 space-y-2 overflow-y-auto px-4 py-3">
                {messages.isLoading ? <Skeleton className="h-16 w-full" /> : null}
                {shown.map((message) => {
                  const mine = 'is_mine' in message ? message.is_mine : message.sender_id === user?.id;
                  const body = message.body;
                  return (
                    <div key={message.id} className={cn('flex', mine ? 'justify-end' : 'justify-start')}>
                      <div
                        className={cn(
                          'max-w-[80%] rounded-2xl px-3 py-2 text-sm',
                          mine ? 'bg-[color:var(--primary)] text-white' : 'bg-surface-2',
                        )}
                      >
                        <p className="whitespace-pre-wrap break-words">{body}</p>
                        <time className="mt-1 block text-[10px] opacity-70" dateTime={message.created_at}>
                          {formatDateTime(message.created_at)}
                        </time>
                      </div>
                    </div>
                  );
                })}
                {shown.length === 0 && !messages.isLoading ? (
                  <p className="py-6 text-center text-xs text-muted">{t('messages.placeholder')}</p>
                ) : null}
              </div>

              <form
                className="flex items-center gap-2 border-t px-4 py-3"
                onSubmit={(event) => {
                  event.preventDefault();
                  const text = draft.trim();
                  if (!text || !canWrite) return;
                  sendMessage.mutate(text);
                }}
              >
                <input
                  className="input flex-1 py-1.5 text-sm disabled:opacity-60"
                  placeholder={canWrite ? t('messages.placeholder') : t('messages.requestWaiting')}
                  value={draft}
                  maxLength={4000}
                  disabled={!canWrite}
                  onChange={(event) => {
                    setDraft(event.target.value);
                    if (active) send({ type: 'typing', conversation_id: active });
                  }}
                />
                <Button
                  type="submit"
                  size="sm"
                  loading={sendMessage.isPending}
                  disabled={!canWrite || !draft.trim()}
                >
                  <Send className="h-3.5 w-3.5" />
                  {t('messages.send')}
                </Button>
              </form>
            </>
          )}
        </section>
        )}
      </div>
    </div>
  );
}


/**
 * Starting a conversation needs a person, not a conversation id.
 *
 * The list comes from the ordinary people endpoint, so the same visibility rules apply as
 * everywhere else; the server decides whether a thread may exist at all (not yourself, an
 * active account, no block) and reuses an existing direct thread instead of duplicating it.
 */
function NewMessageModal({
  open,
  onClose,
  onStarted,
}: {
  open: boolean;
  onClose: () => void;
  onStarted: (conversation: ConversationOut) => void;
}) {
  const { t } = useI18n();
  const toast = useToast();
  const { user } = useAuth();
  const [query, setQuery] = useState('');

  const people = useQuery({
    queryKey: ['message-people', query],
    queryFn: () => api.users.list({ q: query || undefined, limit: 10 }),
    enabled: open,
  });

  const start = useMutation({
    mutationFn: (username: string) => api.conversations.start(username),
    onSuccess: (conversation) => onStarted(conversation),
    onError: (error) => toast.push(error instanceof ApiError ? error.message : t('messages.error'), 'error'),
  });

  const items = (people.data?.items ?? []).filter((person) => person.id !== user?.id);

  return (
    <Modal open={open} onClose={onClose} title={t('messages.newMessage')}>
      <div className="space-y-3">
        <input
          autoFocus
          value={query}
          onChange={(event) => setQuery(event.target.value)}
          placeholder={t('messages.searchPeople')}
          className="input"
          dir="auto"
          maxLength={80}
        />
        {people.isLoading ? (
          <Skeleton className="h-12 w-full" />
        ) : items.length === 0 ? (
          <p className="py-3 text-sm text-muted">{t('messages.noPeople')}</p>
        ) : (
          <ul className="max-h-72 divide-y overflow-y-auto rounded-xl border">
            {items.map((person) => (
              <li key={person.id}>
                <button
                  type="button"
                  onClick={() => start.mutate(person.username)}
                  className="flex w-full items-center gap-3 px-3 py-2.5 text-start hover:bg-surface-2"
                >
                  <Avatar src={person.avatar_url} name={person.display_name} size="sm" />
                  <span className="min-w-0">
                    <span className="block truncate text-sm font-semibold">{person.display_name}</span>
                    <span className="block truncate text-xs text-muted">@{person.username}</span>
                  </span>
                </button>
              </li>
            ))}
          </ul>
        )}
      </div>
    </Modal>
  );
}
