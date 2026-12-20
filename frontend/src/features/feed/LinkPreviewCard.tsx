import { useQuery } from '@tanstack/react-query';
import { Link2 } from 'lucide-react';
import { api } from '@/lib/api';

/**
 * The card a link shows about itself.
 *
 * The server fetches the page once, checks it is a public address, and caches the
 * result, so this component only ever reads what is already known. While the fetch is
 * in flight, or when the page gives nothing, the plain link is shown instead: a link
 * that previews badly is still a link.
 */
export function LinkPreviewCard({ url }: { url: string }) {
  const preview = useQuery({
    queryKey: ['link-preview', url],
    queryFn: () => api.links.preview(url),
    staleTime: 60 * 60 * 1000,
    retry: false,
  });

  const data = preview.data;
  const host = (() => {
    try {
      return new URL(url).hostname.replace(/^www\./, '');
    } catch {
      return url;
    }
  })();

  if (!data || (!data.title && !data.description && !data.image_url)) {
    return (
      <a
        href={url}
        target="_blank"
        rel="noopener noreferrer nofollow"
        className="mt-3 flex items-center gap-2 truncate rounded-xl border px-3 py-2 text-xs link"
      >
        <Link2 className="h-3.5 w-3.5 shrink-0" />
        <span className="truncate">{url}</span>
      </a>
    );
  }

  return (
    <a
      href={data.url}
      target="_blank"
      rel="noopener noreferrer nofollow"
      className="mt-3 block overflow-hidden rounded-xl border transition hover:border-[color:var(--primary)]"
    >
      {data.image_url ? (
        <img
          src={data.image_url}
          alt=""
          loading="lazy"
          className="max-h-64 w-full object-cover"
          onError={(event) => {
            // A broken image should not leave a gap the height of a picture.
            event.currentTarget.style.display = 'none';
          }}
        />
      ) : null}
      <div className="space-y-1 bg-surface-2/60 px-3 py-2">
        <p className="text-[11px] uppercase tracking-wide text-muted">{data.site_name ?? host}</p>
        {data.title ? <p className="line-clamp-2 text-sm font-semibold">{data.title}</p> : null}
        {data.description ? <p className="line-clamp-2 text-xs text-muted">{data.description}</p> : null}
        <p className="truncate text-[11px] text-muted">{host}</p>
      </div>
    </a>
  );
}
