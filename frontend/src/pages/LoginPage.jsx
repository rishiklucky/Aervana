import { ArrowRight, Lock, Mail } from 'lucide-react';
import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import BackendStatusPill from '../components/common/BackendStatusPill';
import BrandLogo from '../components/common/BrandLogo';
import Button from '../components/common/Button';
import Card from '../components/common/Card';
import InputField from '../components/common/InputField';
import { useAppSession } from '../context/AppSessionContext';

export default function LoginPage() {
  const navigate = useNavigate();
  const { updateProfile } = useAppSession();
  const [email, setEmail] = useState('rishik@example.com');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');

  const handleSubmit = (event) => {
    event.preventDefault();
    if (!email.trim() || !password.trim()) {
      setError('Enter both your email and password to preview sign-in.');
      return;
    }
    setError('');
    updateProfile({ email: email.trim() });
    navigate('/dashboard');
  };

  return (
    <div className="min-h-screen bg-surface text-on-surface flex flex-col justify-between p-lg lg:p-xl">
      <header className="max-w-[1120px] w-full mx-auto flex items-center justify-between gap-md">
        <BrandLogo to="/" />
        <BackendStatusPill />
      </header>

      <main className="max-w-md w-full mx-auto my-xl">
        <Card variant="elevated" padding="p-xl lg:p-2xl" className="flex flex-col gap-lg">
          <div className="flex flex-col gap-xs">
            <span className="font-label text-label-md text-secondary">Welcome back</span>
            <h1 className="font-headline text-headline-lg text-on-surface">Sign in to Aervana</h1>
            <p className="font-body text-body-md text-on-surface-variant">
              Access your neighborhood air insights, daily routines, and impact logs.
            </p>
          </div>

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
            <InputField
              label="Password"
              type="password"
              icon={Lock}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="Enter password"
              autoComplete="current-password"
              error={error}
            />

            <Button type="submit" variant="primary" size="lg" className="w-full mt-xs">
              <span>Continue to Dashboard</span>
              <ArrowRight className="w-4 h-4" aria-hidden="true" />
            </Button>
          </form>

          <div className="pt-md border-t border-outline-variant flex flex-col gap-sm text-center">
            <p className="font-body text-body-sm text-on-surface-variant">
              Phase 1 UI foundation: authentication API wiring activates in the next backend phase.
            </p>
            <div className="flex items-center justify-center gap-md font-label text-label-md">
              <Link to="/register" className="text-secondary hover:text-primary">
                Create an account
              </Link>
              <span className="text-outline-variant">·</span>
              <Link to="/dashboard" className="text-primary hover:text-secondary">
                Skip to Workspace
              </Link>
            </div>
          </div>
        </Card>
      </main>

      <footer className="max-w-[1120px] w-full mx-auto text-center font-body text-body-sm text-on-surface-variant">
        Aervana · Breathe Better. Live Brighter.
      </footer>
    </div>
  );
}
