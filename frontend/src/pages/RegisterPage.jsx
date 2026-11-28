import { ArrowRight, Lock, Mail, User } from 'lucide-react';
import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import BackendStatusPill from '../components/common/BackendStatusPill';
import BrandLogo from '../components/common/BrandLogo';
import Button from '../components/common/Button';
import Card from '../components/common/Card';
import InputField from '../components/common/InputField';
import { useAppSession } from '../context/AppSessionContext';

export default function RegisterPage() {
  const navigate = useNavigate();
  const { updateProfile } = useAppSession();
  const [fullName, setFullName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');

  const handleSubmit = (event) => {
    event.preventDefault();
    if (!fullName.trim() || !email.trim() || password.length < 8) {
      setError('Provide your name, a valid email, and a password of at least 8 characters.');
      return;
    }
    setError('');
    updateProfile({ fullName: fullName.trim(), email: email.trim() });
    navigate('/onboarding');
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
            <span className="font-label text-label-md text-secondary">Create Household Account</span>
            <h1 className="font-headline text-headline-lg text-on-surface">Join Aervana</h1>
            <p className="font-body text-body-md text-on-surface-variant">
              Personalize air quality routines for your family and daily commute.
            </p>
          </div>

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
              label="Password"
              type="password"
              icon={Lock}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="Minimum 8 characters"
              autoComplete="new-password"
              error={error}
            />

            <Button type="submit" variant="primary" size="lg" className="w-full mt-xs">
              <span>Continue to Household Setup</span>
              <ArrowRight className="w-4 h-4" aria-hidden="true" />
            </Button>
          </form>

          <p className="font-body text-body-sm text-on-surface-variant">
            Privacy first: Aervana collects only essential neighborhood and household context needed for guidance.
          </p>

          <div className="pt-md border-t border-outline-variant flex items-center justify-center gap-md font-label text-label-md">
            <span className="text-on-surface-variant">Already registered?</span>
            <Link to="/login" className="text-secondary hover:text-primary">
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
