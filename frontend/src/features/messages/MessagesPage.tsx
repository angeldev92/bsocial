import { useEffect, useMemo, useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Link } from 'react-router-dom';
import { Send } from 'lucide-react';
import { api } from '@/lib/api';
import { Avatar } from '@/components/ui/Avatar';
import { Button } from '@/components/ui/Button';
import { EmptyState } from '@/components/ui/EmptyState';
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

  const inbox = useQuery({ queryKey: ['conversations'], queryFn: () => api.conversations.list(30) });
  const active = activeId ?? inbox.data?.items[0]?.id ?? null;
  const conversation = inbox.data?.items.find((item) => item.id === active) ?? null;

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

  const sendMessage = useMutation({
    mutationFn: (body: string) => api.conversations.send(active!, body),
    onSuccess: () => {
      setDraft('');
      // The server also echoes the message over the socket; refetching keeps the
      // thread correct even when the socket is reconnecting.
      void queryClient.invalidateQueries({ queryKey: ['messages', active] });
      void queryClient.invalidateQueries({ queryKey: ['conversations'] });
    },
    onError: () => toast.push(t('messages.error'), 'error'),
  });

  const stored = messages.data?.items ?? [];
  const shown = useMemo(() => {
    const seen = new Set(stored.map((item) => item.id));
    return [...stored, ...live.filter((item) => !seen.has(item.id))];
  }, [stored, live]);

  function label(item: ConversationOut): string {
    if (item.title) return item.title;
    const other = item.participants.find((person) => person.id !== user?.id);
    return other?.display_name ?? t('messages.title');
  }

  return (
    <div className="space-y-4">
      <header>
        <h1 className="text-xl font-bold">{t('messages.title')}</h1>
        <p className="mt-1 text-sm text-muted">{t('messages.subtitle')}</p>
      </header>

      <div className="grid gap-4 lg:grid-cols-[320px_1fr]">
        <section className="card divide-y overflow-hidden">
          {inbox.isLoading ? (
            <div className="space-y-3 p-4">
              <Skeleton className="h-12 w-full" />
              <Skeleton className="h-12 w-full" />
            </div>
          ) : (inbox.data?.items.length ?? 0) === 0 ? (
            <div className="p-5">
              <EmptyState title={t('messages.empty')} />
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

        <section className="card flex min-h-[420px] flex-col">
          {!conversation ? (
            <div className="flex flex-1 items-center justify-center p-6">
              <EmptyState title={t('messages.empty')} />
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
                  if (!text) return;
                  sendMessage.mutate(text);
                }}
              >
                <input
                  className="input flex-1 py-1.5 text-sm"
                  placeholder={t('messages.placeholder')}
                  value={draft}
                  maxLength={4000}
                  onChange={(event) => {
                    setDraft(event.target.value);
                    if (active) send({ type: 'typing', conversation_id: active });
                  }}
                />
                <Button type="submit" size="sm" loading={sendMessage.isPending} disabled={!draft.trim()}>
                  <Send className="h-3.5 w-3.5" />
                  {t('messages.send')}
                </Button>
              </form>
            </>
          )}
        </section>
      </div>
    </div>
  );
}
