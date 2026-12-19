import { Link, useParams } from 'react-router-dom';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { ArrowLeft } from 'lucide-react';
import { api, ApiError } from '@/lib/api';
import { EmptyState } from '@/components/ui/EmptyState';
import { Skeleton } from '@/components/ui/Skeleton';
import { PostCard } from '@/features/feed/PostCard';
import { useI18n } from '@/i18n';

/**
 * One post on its own page.
 *
 * Notifications and shared links need somewhere to land that is the post itself, not the top
 * of the feed. The card is the same component the feed uses, so a post behaves identically
 * wherever it is opened.
 */
export function PostPage() {
  const { id = '' } = useParams();
  const { t } = useI18n();
  const queryClient = useQueryClient();
  const post = useQuery({ queryKey: ['post', id], queryFn: () => api.content.post(id), enabled: Boolean(id) });

  if (post.isLoading) return <Skeleton className="h-56 w-full rounded-2xl" />;
  if (post.isError || !post.data) {
    const forbidden = post.error instanceof ApiError && post.error.status === 404;
    return (
      <EmptyState
        title={forbidden ? t('post.notFound') : t('common.error')}
        body={forbidden ? t('post.notFoundBody') : undefined}
      />
    );
  }

  const data = post.data;
  return (
    <div className="space-y-4">
      <Link to="/home" className="inline-flex items-center gap-1 text-xs text-muted hover:underline">
        <ArrowLeft className="h-3.5 w-3.5 rtl:rotate-180" />
        {t('post.back')}
      </Link>
      <PostCard
        post={data}
        avatarUrl={data.author.avatar_url}
        displayName={data.author.display_name}
        onRemoved={() => {
          void queryClient.invalidateQueries({ queryKey: ['feed'] });
        }}
      />
    </div>
  );
}
