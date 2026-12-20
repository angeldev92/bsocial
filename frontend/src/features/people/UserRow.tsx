import { Link } from 'react-router-dom';
import { Lock } from 'lucide-react';
import { Avatar } from '@/components/ui/Avatar';
import { Button } from '@/components/ui/Button';
import type { UserCard } from '@/lib/types';
import { useI18n } from '@/i18n';

interface UserRowProps {
  user: UserCard;
  onFollow?: (username: string) => void;
  onUnfollow?: (username: string) => void;
  busy?: boolean;
  isSelf?: boolean;
}

export function UserRow({ user, onFollow, onUnfollow, busy, isSelf }: UserRowProps) {
  const { t } = useI18n();
  return (
    <div className="flex items-center gap-3 py-3">
      <Link to={`/u/${user.username}`} className="shrink-0">
        <Avatar src={user.avatar_url} name={user.display_name} />
      </Link>
      <div className="min-w-0 flex-1">
        <Link to={`/u/${user.username}`} className="flex items-center gap-1.5 text-sm font-semibold hover:underline">
          <span className="truncate">{user.display_name}</span>
          {user.is_private ? <Lock className="h-3 w-3 text-muted" aria-label={t('discover.private')} /> : null}
        </Link>
        <p className="truncate text-xs text-muted"><bdi className="handle">@{user.username}</bdi></p>
      </div>
      {isSelf ? (
        <span className="chip">{t('discover.you')}</span>
      ) : user.is_following ? (
        <Button size="sm" variant="secondary" onClick={() => onUnfollow?.(user.username)} loading={busy}>
          {t('discover.following')}
        </Button>
      ) : (
        <Button size="sm" onClick={() => onFollow?.(user.username)} loading={busy}>
          {t('discover.follow')}
        </Button>
      )}
    </div>
  );
}
