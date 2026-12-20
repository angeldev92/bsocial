import { useRef, useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ChevronLeft, ChevronRight, Play, Plus, X } from 'lucide-react';
import { api, ApiError } from '@/lib/api';
import { Avatar } from '@/components/ui/Avatar';
import { Button } from '@/components/ui/Button';
import { Modal } from '@/components/ui/Modal';
import { useI18n } from '@/i18n';
import { useToast } from '@/components/ui/Toast';
import { useAuth } from '@/features/auth/AuthProvider';
import type { Story, StoryTrayItem } from '@/lib/types';

/**
 * One tile in the story tray.
 *
 * The picture is the story itself, not the author's avatar: a tile you cannot read before
 * tapping is a blind tap. A video story shows its first frame with a play badge, a text
 * story shows its own background and words, and the author is a small badge on the corner
 * plus the name underneath. A seen story keeps the picture and dims.
 */
function StoryTile({
  item,
  onOpen,
  withAdd = false,
}: {
  item: StoryTrayItem;
  onOpen: () => void;
  withAdd?: boolean;
}) {
  const { t } = useI18n();
  const yourStory = t('stories.yourStory');
  const first = item.stories.find((story) => !story.seen) ?? item.stories[0];
  const media = first?.media ?? null;
  const isVideo = media !== null && media.width === null;
  return (
    <button
      type="button"
      onClick={onOpen}
      className="group flex w-20 shrink-0 flex-col items-center gap-1"
    >
      <span
        className={`relative block h-28 w-20 overflow-hidden rounded-2xl border-2 transition-transform group-hover:scale-[1.03] ${
          item.all_seen ? 'border-[color:var(--border)]' : 'border-[color:var(--primary)]'
        }`}
      >
        {media && !isVideo ? (
          <img src={media.url} alt="" className="h-full w-full object-cover" loading="lazy" />
        ) : media && isVideo ? (
          <>
            <video src={media.url} muted playsInline preload="metadata" className="h-full w-full object-cover" />
            <span className="absolute inset-0 grid place-items-center text-white/90">
              <Play className="h-6 w-6 drop-shadow" />
            </span>
          </>
        ) : (
          <span
            className="flex h-full w-full items-center justify-center overflow-hidden p-1.5 text-center text-[10px] leading-tight text-white"
            style={{ background: first?.background ?? 'var(--gradient)' }}
          >
            <span className="line-clamp-4" dir="auto">
              {first?.body ?? ''}
            </span>
          </span>
        )}
        {item.all_seen ? <span className="absolute inset-0 bg-black/35" aria-hidden /> : null}
        {withAdd ? (
          <span className="absolute start-1 top-1 flex h-5 w-5 items-center justify-center rounded-full bg-[color:var(--primary)] text-white">
            <Plus className="h-3 w-3" />
          </span>
        ) : null}
        <span className="absolute -end-1 -bottom-1 rounded-full ring-2 ring-[color:var(--surface)]">
          <Avatar src={item.author.avatar_url} name={item.author.display_name} size="sm" />
        </span>
      </span>
      <span className="w-20 truncate text-center text-[11px] text-muted">
        {withAdd ? yourStory : item.author.display_name}
      </span>
    </button>
  );
}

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
        {mine ? (
          <StoryTile
            item={mine}
            withAdd
            onOpen={() => {
              setOpen({ author: mine, index: 0 });
              const first = mine.stories.find((story) => !story.seen);
              if (first) markSeen.mutate(first.id);
            }}
          />
        ) : (
          <button
            type="button"
            onClick={() => setCreating(true)}
            className="flex w-20 shrink-0 flex-col items-center gap-1"
          >
            <span className="relative grid h-28 w-20 place-items-center rounded-2xl border-2 border-dashed border-[color:var(--border)]">
              <span className="flex h-9 w-9 items-center justify-center rounded-full bg-[color:var(--primary)] text-white">
                <Plus className="h-4 w-4" />
              </span>
            </span>
            <span className="w-20 truncate text-center text-[11px] text-muted">{t('stories.yourStory')}</span>
          </button>
        )}

        {others.map((item) => (
          <StoryTile
            key={item.author.id}
            item={item}
            onOpen={() => {
              setOpen({ author: item, index: 0 });
              const first = item.stories.find((story) => !story.seen) ?? item.stories[0];
              if (first && !first.seen) markSeen.mutate(first.id);
            }}
          />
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
                  <ChevronLeft className="h-4 w-4 rtl:rotate-180" />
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
                  <ChevronRight className="h-4 w-4 rtl:rotate-180" />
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
            aria-hidden="true"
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
