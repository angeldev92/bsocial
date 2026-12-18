import { useState } from 'react';
import { Link, Navigate, useNavigate } from 'react-router-dom';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { z } from 'zod';
import { AuthLayout } from './AuthLayout';
import { Input } from '@/components/ui/Field';
import { Button } from '@/components/ui/Button';
import { useAuth } from './AuthProvider';
import { ApiError } from '@/lib/api';
import { useI18n } from '@/i18n';

const schema = z.object({
  display_name: z.string().min(1).max(60),
  username: z
    .string()
    .min(3)
    .max(24)
    .regex(/^[a-z][a-z0-9_]{2,23}$/, 'lowercase letters, numbers and underscores'),
  email: z.string().email(),
  password: z.string().min(10).max(128),
});

type FormValues = z.infer<typeof schema>;

export function RegisterPage() {
  const { t } = useI18n();
  const { register: createAccount, status } = useAuth();
  const navigate = useNavigate();
  const [formError, setFormError] = useState<string | null>(null);

  const {
    register,
    handleSubmit,
    setError,
    formState: { errors, isSubmitting },
  } = useForm<FormValues>({
    resolver: zodResolver(schema),
    defaultValues: { display_name: '', username: '', email: '', password: '' },
  });

  if (status === 'authenticated') {
    return <Navigate to="/home" replace />;
  }

  const onSubmit = async (values: FormValues) => {
    setFormError(null);
    try {
      await createAccount(values);
      navigate('/home', { replace: true });
    } catch (error) {
      if (error instanceof ApiError) {
        if (error.status === 409) {
          if (error.message.toLowerCase().includes('username')) setError('username', { message: error.message });
          else setError('email', { message: error.message });
          return;
        }
        setFormError(error.message);
        return;
      }
      setFormError(t('errors.network'));
    }
  };

  return (
    <AuthLayout
      title={t('auth.signUpTitle')}
      subtitle={t('auth.signUpSubtitle')}
      footer={
        <>
          {t('auth.haveAccount')}{' '}
          <Link className="link font-semibold" to="/login">
            {t('nav.signIn')}
          </Link>
        </>
      }
    >
      <form className="space-y-4" onSubmit={handleSubmit(onSubmit)} noValidate>
        <Input
          label={t('auth.displayNameLabel')}
          autoComplete="name"
          error={errors.display_name?.message}
          {...register('display_name')}
        />
        <Input
          label={t('auth.usernameLabel')}
          autoComplete="username"
          hint={t('auth.usernameHint')}
          error={errors.username?.message}
          {...register('username')}
        />
        <Input
          label={t('auth.emailLabel')}
          type="email"
          autoComplete="email"
          error={errors.email?.message}
          {...register('email')}
        />
        <Input
          label={t('auth.passwordLabel')}
          type="password"
          autoComplete="new-password"
          hint={t('auth.passwordHint')}
          error={errors.password?.message}
          {...register('password')}
        />
        {formError ? (
          <p
            className="rounded-xl border border-[color:var(--danger)]/40 bg-[color:var(--danger)]/10 px-3 py-2 text-xs text-[color:var(--danger)]"
            role="alert"
          >
            {formError}
          </p>
        ) : null}
        <Button type="submit" className="w-full" loading={isSubmitting}>
          {t('nav.signUp')}
        </Button>
      </form>
    </AuthLayout>
  );
}
