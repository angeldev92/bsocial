import { useState } from 'react';
import { Globe2, Lock, Users } from 'lucide-react';
import { api } from '@/lib/api';
import { Button } from '@/components/ui/Button';
import { useI18n } from '@/i18n';
import { useToast } from '@/components/ui/Toast';
import type { Post, Visibility } from '@/lib/types';
import { Avatar } from '@/components/ui/Avatar';

const MAX_LENGTH = 5000;

const options: { value: Visibility; icon: typeof Globe2; labelKey: string }[] = [
  { value: 'public', icon: Globe2, labelKey: 'feed.public' },
  { value: 'followers', icon: Users, labelKey: 'feed.followers' },
  { value: 'private', icon: Lock, labelKey: 'feed.private' },
];

export function Composer({
  avatarUrl,
  displayName,
  onCreated,
}: {
  avatarUrl: string | null;
  displayName: string;
  onCreated: (post: Post) => void;
}) {
  const { t } = useI18n();
  const toast = useToast();
  const [body, setBody] = useState('');
  const [visibility, setVisibility] = useState<Visibility>('public');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const trimmed = body.trim();
  const remaining = MAX_LENGTH - body.length;

  async function submit() {
    if (!trimmed || busy) return;
    setBusy(true);
    setError(null);
    try {
      const post = await api.content.create({ body: trimmed, visibility });
      setBody('');
      toast.push(t('feed.postCreated'), 'success');
      onCreated(post);
    } catch {
      setError(t('feed.genericError'));
    } finally {
      setBusy(false);
    }
  }

  return (
    <form
      className="card p-4"
      onSubmit={(event) => {
        event.preventDefault();
        void submit();
      }}
    >
      <div className="flex gap-3">
        <Avatar src={avatarUrl} name={displayName} />
        <div className="min-w-0 flex-1">
          <label className="sr-only" htmlFor="composer-body">
            {t('feed.composerPlaceholder')}
          </label>
          <textarea
            id="composer-body"
            className="input min-h-[76px] w-full resize-y"
            placeholder={t('feed.composerPlaceholder')}
            maxLength={MAX_LENGTH}
            value={body}
            onChange={(event) => setBody(event.target.value)}
          />
          {error ? <p className="mt-2 text-xs text-[color:var(--danger)]">{error}</p> : null}
          <div className="mt-3 flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <label className="sr-only" htmlFor="composer-visibility">
                {t('feed.visibility')}
              </label>
              <select
                id="composer-visibility"
                className="input py-1.5 text-xs"
                value={visibility}
                onChange={(event) => setVisibility(event.target.value as Visibility)}
              >
                {options.map((option) => (
                  <option key={option.value} value={option.value}>
                    {t(option.labelKey)}
                  </option>
                ))}
              </select>
              <span
                className={
                  remaining < 200
                    ? 'whitespace-nowrap text-xs text-[color:var(--danger)]'
                    : 'whitespace-nowrap text-xs text-muted'
                }
              >
                {t('feed.charsLeft', { count: remaining })}
              </span>
            </div>
            <Button type="submit" size="sm" loading={busy} disabled={!trimmed}>
              {busy ? t('feed.posting') : t('feed.post')}
            </Button>
          </div>
        </div>
      </div>
    </form>
  );
}
