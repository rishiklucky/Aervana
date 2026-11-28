import { ArrowRight, Eye, EyeOff, Lock, Mail } from 'lucide-react';
import { useState } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import BackendStatusPill from '../components/common/BackendStatusPill';
import BrandLogo from '../components/common/BrandLogo';
import Button from '../components/common/Button';
import Card from '../components/common/Card';
import InputField from '../components/common/InputField';
import { useAuth } from '../context/AuthContext';

export default function LoginPage() {
  const navigate = useNavigate();
  const location = useLocation();
  const { login, authNotice, clearAuthNotice } = useAuth();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState('');
  const [submitting, setSubmitting] = useState(false);

  const redirectTo = location.state?.from?.pathname;

  const handleSubmit = async (event) => {
    event.preventDefault();
    clearAuthNotice();
    if (!email.trim() || !password) {
      setError('Enter your email address and password.');
      return;
    }

    setError('');
    setSubmitting(true);
    try {
      const bundle = await login({ email: email.trim(), password });
      if (!bundle.user.onboarding_completed) {
        navigate('/onboarding', { replace: true });
      } else {
        navigate(redirectTo || '/dashboard', { replace: true });
      }
    } catch (err) {
      setError(err?.message || 'Unable to sign in. Please check your credentials.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen bg-surface text-on-surface flex flex-col justify-between p-lg lg:p-xl">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:top-3 focus:left-3 focus:z-50 focus:min-h-[44px] focus:inline-flex focus:items-center focus:px-lg focus:py-sm focus:rounded-md focus:bg-primary focus:text-on-primary focus:font-label focus:text-label-md focus:shadow-card focus:outline-none focus:ring-2 focus:ring-secondary"
      >
        Skip to main content
      </a>
      <header className="max-w-[1120px] w-full mx-auto flex items-center justify-between gap-md">
        <BrandLogo to="/" />
        <BackendStatusPill />
      </header>

      <main id="main-content" tabIndex={-1} className="max-w-md w-full mx-auto my-xl focus:outline-none">
        <Card variant="elevated" padding="p-xl lg:p-2xl" className="flex flex-col gap-lg">
          <div className="flex flex-col gap-xs">
            <span className="font-label text-label-md text-secondary">Welcome back</span>
            <h1 className="font-headline text-headline-lg text-on-surface">Sign in to Aervana</h1>
            <p className="font-body text-body-md text-on-surface-variant">
              Access your neighborhood air insights, family profile, and personalized routines.
            </p>
          </div>

          {authNotice ? (
            <div
              role="status"
              className="p-md rounded-md bg-soft-amber/15 border border-soft-amber/40 font-body text-body-sm text-on-surface"
            >
              {authNotice}
            </div>
          ) : null}

          {error ? (
            <div
              role="alert"
              className="p-md rounded-md bg-critical-red/15 border border-critical-red/40 font-body text-body-sm text-on-surface"
            >
              {error}
            </div>
          ) : null}

          <form onSubmit={handleSubmit} className="flex flex-col gap-md" noValidate>
            <InputField
              label="Email address"
              type="email"
              icon={Mail}
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="name@example.com"
              autoComplete="email"
            />

            <div className="flex flex-col gap-xs">
              <div className="relative">
                <InputField
                  label="Password"
                  type={showPassword ? 'text' : 'password'}
                  icon={Lock}
                  hasRightAction
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="Enter password"
                  autoComplete="current-password"
                  className="pr-0"
                />
                <button
                  type="button"
                  onClick={() => setShowPassword((prev) => !prev)}
                  aria-label={showPassword ? 'Hide password' : 'Show password'}
                  className="absolute right-1 bottom-0.5 w-11 h-11 inline-flex items-center justify-center rounded text-on-surface-variant hover:text-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-secondary"
                >
                  {showPassword ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                </button>
              </div>
            </div>

            <Button type="submit" variant="primary" size="lg" disabled={submitting} className="w-full mt-xs">
              <span>{submitting ? 'Signing in...' : 'Sign In'}</span>
              <ArrowRight className="w-4 h-4" aria-hidden="true" />
            </Button>
          </form>

          <div className="pt-md border-t border-outline-variant flex items-center justify-center gap-xs font-label text-label-md flex-wrap">
            <span className="text-on-surface-variant">New to Aervana?</span>
            <Link
              to="/register"
              className="inline-flex items-center min-h-[44px] lg:min-h-[36px] px-xs rounded text-secondary hover:text-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-secondary"
            >
              Create an account
            </Link>
          </div>
        </Card>
      </main>

      <footer className="max-w-[1120px] w-full mx-auto text-center font-body text-body-sm text-on-surface-variant">
        Aervana · Breathe Better. Live Brighter.
      </footer>
    </div>
  );
}
