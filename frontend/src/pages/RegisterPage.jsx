import { ArrowRight, Eye, EyeOff, Lock, Mail, MapPin, User } from 'lucide-react';
import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import BackendStatusPill from '../components/common/BackendStatusPill';
import BrandLogo from '../components/common/BrandLogo';
import Button from '../components/common/Button';
import Card from '../components/common/Card';
import InputField from '../components/common/InputField';
import { useAuth } from '../context/AuthContext';

export default function RegisterPage() {
  const navigate = useNavigate();
  const { register } = useAuth();
  const [fullName, setFullName] = useState('');
  const [email, setEmail] = useState('');
  const [locationName, setLocationName] = useState('South Delhi · Hauz Khas');
  const [password, setPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState('');
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (event) => {
    event.preventDefault();
    const trimmedName = fullName.trim();
    const trimmedEmail = email.trim();

    if (trimmedName.length < 2) {
      setError('Please enter your name (at least 2 characters).');
      return;
    }
    if (!trimmedEmail.includes('@')) {
      setError('Please enter a valid email address.');
      return;
    }
    if (password.length < 8 || !/[A-Za-z]/.test(password) || !/\d/.test(password)) {
      setError('Password must be at least 8 characters and include a letter and a number.');
      return;
    }
    if (password !== confirmPassword) {
      setError('Passwords do not match.');
      return;
    }

    setError('');
    setSubmitting(true);
    try {
      await register({
        full_name: trimmedName,
        email: trimmedEmail,
        password,
        location_name: locationName.trim() || undefined,
      });
      navigate('/onboarding', { replace: true });
    } catch (err) {
      setError(err?.message || 'Registration could not be completed.');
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
            <span className="font-label text-label-md text-secondary">Create Household Account</span>
            <h1 className="font-headline text-headline-lg text-on-surface">Join Aervana</h1>
            <p className="font-body text-body-md text-on-surface-variant">
              Personalize air quality routines for your family and daily commute.
            </p>
          </div>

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
              label="Full name"
              icon={User}
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              placeholder="Rishik Sharma"
              autoComplete="name"
            />
            <InputField
              label="Email address"
              type="email"
              icon={Mail}
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="name@example.com"
              autoComplete="email"
            />
            <InputField
              label="City or neighborhood"
              icon={MapPin}
              value={locationName}
              onChange={(e) => setLocationName(e.target.value)}
              placeholder="South Delhi · Hauz Khas"
            />

            <div className="relative">
              <InputField
                label="Password"
                type={showPassword ? 'text' : 'password'}
                icon={Lock}
                hasRightAction
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="At least 8 chars, letter + number"
                autoComplete="new-password"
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

            <InputField
              label="Confirm password"
              type={showPassword ? 'text' : 'password'}
              icon={Lock}
              value={confirmPassword}
              onChange={(e) => setConfirmPassword(e.target.value)}
              placeholder="Re-enter password"
              autoComplete="new-password"
            />

            <Button type="submit" variant="primary" size="lg" disabled={submitting} className="w-full mt-xs">
              <span>{submitting ? 'Creating account...' : 'Create Account & Continue'}</span>
              <ArrowRight className="w-4 h-4" aria-hidden="true" />
            </Button>
          </form>

          <p className="font-body text-body-sm text-on-surface-variant">
            Privacy first: Aervana collects only essential household and location preferences—no medical IDs or street addresses.
          </p>

          <div className="pt-md border-t border-outline-variant flex items-center justify-center gap-xs font-label text-label-md flex-wrap">
            <span className="text-on-surface-variant">Already registered?</span>
            <Link
              to="/login"
              className="inline-flex items-center min-h-[44px] lg:min-h-[36px] px-xs rounded text-secondary hover:text-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-secondary"
            >
              Sign In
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
