import { useEffect, useRef, useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { api, ApiError } from '@/lib/api';
import { useAuth } from '@/features/auth/AuthProvider';
import { useI18n } from '@/i18n';
import { AuthLayout } from '@/features/auth/AuthLayout';
import { Button } from '@/components/ui/Button';
import { Link } from 'react-router-dom';

/**
 * Where Facebook sends the browser back. The code is exchanged once, on the
 * server, and the resulting session is adopted here.
 */
export function FacebookCallbackPage() {
  const [params] = useSearchParams();
  const { adoptSession } = useAuth();
  const { t } = useI18n();
  const navigate = useNavigate();
  const [error, setError] = useState<string | null>(null);
  const started = useRef(false);

  useEffect(() => {
    if (started.current) return;
    started.current = true;
    const code = params.get('code');
    const state = params.get('state');
    const denied = params.get('error_description') ?? params.get('error');
    if (denied) {
      setError(t('auth.facebookDenied'));
      return;
    }
    if (!code || !state) {
      setError(t('auth.facebookMissing'));
      return;
    }
    void (async () => {
      try {
        const result = await api.facebook.callback({ code, state });
        adoptSession(result);
        navigate('/home', { replace: true });
      } catch (caught) {
        setError(caught instanceof ApiError ? caught.message : t('auth.facebookFailed'));
      }
    })();
  }, [adoptSession, navigate, params, t]);

  return (
    <AuthLayout title={t('auth.facebookTitle')} subtitle={t('auth.facebookSubtitle')}>
      {error ? (
        <div className="space-y-4">
          <p className="rounded-xl border border-[color:var(--danger)]/40 bg-[color:var(--danger)]/10 px-3 py-2 text-xs text-[color:var(--danger)]" role="alert">
            {error}
          </p>
          <Link to="/login">
            <Button className="w-full" variant="secondary">
              {t('auth.backToSignIn')}
            </Button>
          </Link>
        </div>
      ) : (
        <p className="text-sm text-muted" role="status">
          {t('auth.facebookWorking')}
        </p>
      )}
    </AuthLayout>
  );
}
