import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Link } from 'react-router-dom';
import { FileText } from 'lucide-react';
import { api, ApiError } from '@/lib/api';
import { useI18n } from '@/i18n';
import { Button } from '@/components/ui/Button';
import { useToast } from '@/components/ui/Toast';

/**
 * Shown above everything while a document the person has not accepted is
 * published. It is a notice, not a wall: reading is a link, and accepting is one
 * press, because a service that hides itself until someone ticks a box is a
 * service people abandon.
 */
export function LegalGate() {
  const { t } = useI18n();
  const toast = useToast();
  const queryClient = useQueryClient();
  const legal = useQuery({ queryKey: ['legal-mine'], queryFn: () => api.legal.mine() });

  const accept = useMutation({
    mutationFn: (input: { kind: string; version: string }) => api.legal.accept(input.kind, input.version),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['legal-mine'] });
      toast.push(t('legal.accepted'), 'success');
    },
    onError: (error) => toast.push(error instanceof ApiError ? error.message : t('common.error'), 'error'),
  });

  const pending = legal.data?.pending ?? [];
  if (pending.length === 0) return null;

  return (
    <div className="mb-4 rounded-2xl border border-[color:var(--primary)]/40 bg-[color:var(--primary)]/10 p-4">
      <h2 className="flex items-center gap-2 text-sm font-semibold">
        <FileText className="h-4 w-4" />
        {t('legal.pendingTitle')}
      </h2>
      <p className="mt-1 text-xs text-muted">{t('legal.pendingBody')}</p>
      <ul className="mt-3 space-y-2">
        {pending.map((item) => (
          <li key={item.kind} className="flex flex-wrap items-center gap-2 text-sm">
            <Link to={`/${item.kind}`} className="link">
              {item.title}
            </Link>
            <span className="text-[11px] text-muted">{t('legal.version', { version: item.version })}</span>
            <Button
              size="sm"
              className="ms-auto"
              loading={accept.isPending && accept.variables?.kind === item.kind}
              onClick={() => accept.mutate({ kind: item.kind, version: item.version })}
            >
              {t('legal.accept')}
            </Button>
          </li>
        ))}
      </ul>
    </div>
  );
}
