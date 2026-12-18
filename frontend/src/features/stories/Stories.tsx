import { useRef, useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ChevronLeft, ChevronRight, Plus, X } from 'lucide-react';
import { api, ApiError } from '@/lib/api';
import { Avatar } from '@/components/ui/Avatar';
import { Button } from '@/components/ui/Button';
import { Modal } from '@/components/ui/Modal';
import { useI18n } from '@/i18n';
import { useToast } from '@/components/ui/Toast';
import { useAuth } from '@/features/auth/AuthProvider';
import type { Story, StoryTrayItem } from '@/lib/types';

export function Stories() {
  const { t } = useI18n();
  const { user } = useAuth();
  const queryClient = useQueryClient();
  const toast = useToast();
  const [open, setOpen] = useState<{ author: StoryTrayItem; index: number } | null>(null);
  const [creating, setCreating] = useState(false);
  const [text, setText] = useState('');
  const [file, setFile] = useState<File | null>(null);
  const fileInput = useRef<HTMLInputElement>(null);

  const tray = useQuery({ queryKey: ['stories'], queryFn: () => api.stories.tray(), enabled: Boolean(user) });

  const create = useMutation({
    mutationFn: async () => {
      let mediaId: string | null = null;
      if (file) {
        const media = await api.content.uploadAttachment(file);
        mediaId = media.id;
      }
      return api.stories.create({ body: text.trim() || undefined, media_id: mediaId });
    },
    onSuccess: () => {
      setCreating(false);
      setText('');
      setFile(null);
      toast.push(t('stories.created'), 'success');
      void queryClient.invalidateQueries({ queryKey: ['stories'] });
    },
    onError: (err) => toast.push(err instanceof ApiError ? err.message : t('stories.error'), 'error'),
  });

  const markSeen = useMutation({
    mutationFn: (id: string) => api.stories.view(id),
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: ['stories'] }),
  });

  const remove = useMutation({
    mutationFn: (id: string) => api.stories.remove(id),
    onSuccess: () => {
      setOpen(null);
      void queryClient.invalidateQueries({ queryKey: ['stories'] });
    },
  });

  if (!user) return null;
  const items = tray.data?.items ?? [];
  const mine = items.find((item) => item.author.id === user.id);
  const others = items.filter((item) => item.author.id !== user.id);
  const current: Story | undefined = open ? open.author.stories[open.index] : undefined;

  return (
    <section className="card p-4">
      <h2 className="text-sm font-semibold">{t('stories.title')}</h2>
      <div className="mt-3 flex gap-3 overflow-x-auto pb-1">
        <button
          type="button"
          onClick={() => (mine ? setOpen({ author: mine, index: 0 }) : setCreating(true))}
          className="flex w-16 shrink-0 flex-col items-center gap-1"
        >
          <span className="relative">
            <Avatar src={user.avatar_url} name={user.display_name} size="lg" ring={Boolean(mine)} />
            <span className="absolute -end-1 -bottom-1 flex h-5 w-5 items-center justify-center rounded-full bg-[color:var(--primary)] text-white">
              <Plus className="h-3 w-3" />
            </span>
          </span>
          <span className="w-16 truncate text-center text-[11px] text-muted">{t('stories.yourStory')}</span>
        </button>

        {others.map((item) => (
          <button
            key={item.author.id}
            type="button"
            onClick={() => {
              setOpen({ author: item, index: 0 });
              const first = item.stories[0];
              if (first && !first.seen) markSeen.mutate(first.id);
            }}
            className="flex w-16 shrink-0 flex-col items-center gap-1"
          >
            <Avatar
              src={item.author.avatar_url}
              name={item.author.display_name}
              size="lg"
              ring
              className={item.all_seen ? 'opacity-60' : undefined}
            />
            <span className="w-16 truncate text-center text-[11px] text-muted">{item.author.display_name}</span>
          </button>
        ))}

        {items.length === 0 ? <p className="self-center text-xs text-muted">{t('stories.empty')}</p> : null}
      </div>

      <Modal open={Boolean(current)} onClose={() => setOpen(null)} title={open?.author.author.display_name ?? ''}>
        {current ? (
          <div className="space-y-3">
            <div
              className="flex max-h-[55vh] min-h-[220px] items-center justify-center overflow-hidden rounded-2xl"
              style={{ background: current.background ?? 'var(--gradient)' }}
            >
              {current.media ? (
                current.media.width === null ? (
                  <video src={current.media.url} controls className="max-h-[55vh] w-full" />
                ) : (
                  <img src={current.media.url} alt="" className="max-h-[55vh] w-full object-contain" />
                )
              ) : (
                <p className="p-6 text-center text-lg font-semibold text-white">{current.body}</p>
              )}
            </div>
            {current.media && current.body ? <p className="text-sm">{current.body}</p> : null}
            <div className="flex items-center justify-between gap-2">
              <span className="text-xs text-muted">
                {current.is_mine ? t('stories.viewers', { count: current.view_count }) : null}
              </span>
              <div className="flex items-center gap-1">
                {current.is_mine ? (
                  <Button size="sm" variant="ghost" onClick={() => remove.mutate(current.id)}>
                    {t('stories.delete')}
                  </Button>
                ) : null}
                <Button
                  size="sm"
                  variant="secondary"
                  disabled={open!.index === 0}
                  onClick={() => setOpen({ author: open!.author, index: open!.index - 1 })}
                >
                  <ChevronLeft className="h-4 w-4" />
                </Button>
                <Button
                  size="sm"
                  variant="secondary"
                  disabled={open!.index >= open!.author.stories.length - 1}
                  onClick={() => {
                    const next = open!.index + 1;
                    setOpen({ author: open!.author, index: next });
                    const story = open!.author.stories[next];
                    if (story && !story.seen) markSeen.mutate(story.id);
                  }}
                >
                  <ChevronRight className="h-4 w-4" />
                </Button>
              </div>
            </div>
          </div>
        ) : null}
      </Modal>

      <Modal open={creating} onClose={() => setCreating(false)} title={t('stories.createTitle')}>
        <div className="space-y-3">
          <textarea
            className="input min-h-[90px] w-full"
            placeholder={t('stories.textPlaceholder')}
            maxLength={500}
            value={text}
            onChange={(event) => setText(event.target.value)}
          />
          <input
            ref={fileInput}
            type="file"
            className="hidden"
            accept="image/jpeg,image/png,image/gif,image/webp,video/mp4,video/webm"
            onChange={(event) => setFile(event.target.files?.[0] ?? null)}
          />
          <div className="flex items-center justify-between gap-2">
            <Button size="sm" variant="ghost" onClick={() => fileInput.current?.click()}>
              {file ? file.name.slice(0, 24) : t('stories.pickMedia')}
            </Button>
            <div className="flex gap-2">
              {file ? (
                <Button size="sm" variant="ghost" onClick={() => setFile(null)}>
                  <X className="h-3.5 w-3.5" />
                </Button>
              ) : null}
              <Button
                size="sm"
                loading={create.isPending}
                disabled={!text.trim() && !file}
                onClick={() => create.mutate()}
              >
                {create.isPending ? t('stories.publishing') : t('stories.publish')}
              </Button>
            </div>
          </div>
        </div>
      </Modal>
    </section>
  );
}
