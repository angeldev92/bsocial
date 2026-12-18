import { useEffect, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { CheckCircle2, XCircle } from 'lucide-react';
import { AuthLayout } from './AuthLayout';
import { Button } from '@/components/ui/Button';
import { api } from '@/lib/api';
import { useAuth } from './AuthProvider';
import { useI18n } from '@/i18n';

type State = 'pending' | 'verified' | 'failed';

export function VerifyEmailPage() {
  const { t } = useI18n();
  const [params] = useSearchParams();
  const token = params.get('token');
  const [state, setState] = useState<State>('pending');
  const [resendState, setResendState] = useState<'idle' | 'sent' | 'error'>('idle');
  const { status, refreshUser } = useAuth();

  useEffect(() => {
    if (!token) {
      setState('failed');
      return;
    }
    api.auth
      .verifyEmail(token)
      .then(async () => {
        setState('verified');
        await refreshUser();
      })
      .catch(() => setState('failed'));
  }, [token, refreshUser]);

  const resend = async () => {
    try {
      await api.auth.requestVerification();
      setResendState('sent');
    } catch {
      setResendState('error');
    }
  };

  return (
    <AuthLayout title={t('auth.verifyTitle')} subtitle={t('auth.verifySubtitle')}>
      <div className="space-y-4 text-center">
        {state === 'pending' ? <p className="text-sm text-muted">{t('auth.verifying')}</p> : null}
        {state === 'verified' ? (
          <>
            <CheckCircle2 className="mx-auto h-10 w-10 text-[color:var(--success)]" aria-hidden />
            <p className="text-sm font-medium">{t('auth.verified')}</p>
            <Link to={status === 'authenticated' ? '/home' : '/login'}>
              <Button className="w-full">{status === 'authenticated' ? t('nav.home') : t('nav.signIn')}</Button>
            </Link>
          </>
        ) : null}
        {state === 'failed' ? (
          <>
            <XCircle className="mx-auto h-10 w-10 text-[color:var(--danger)]" aria-hidden />
            <p className="text-sm font-medium">{t('auth.verifyFailed')}</p>
            {status === 'authenticated' ? (
              <Button variant="secondary" className="w-full" onClick={resend} disabled={resendState === 'sent'}>
                {resendState === 'sent' ? t('auth.verificationSent') : t('auth.resendVerification')}
              </Button>
            ) : (
              <Link to="/login">
                <Button className="w-full">{t('nav.signIn')}</Button>
              </Link>
            )}
          </>
        ) : null}
      </div>
    </AuthLayout>
  );
}
