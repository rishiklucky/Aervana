import {
  ArrowRight,
  Calculator,
  CheckCircle2,
  Compass,
  Leaf,
  Radio,
  ShieldCheck,
  Sparkles,
  Users,
} from 'lucide-react';
import { Link } from 'react-router-dom';
import BackendStatusPill from '../components/common/BackendStatusPill';
import BrandLogo from '../components/common/BrandLogo';
import Button from '../components/common/Button';
import Card from '../components/common/Card';
import StatusBadge from '../components/common/StatusBadge';
import { useAuth } from '../context/AuthContext';

export default function LandingPage() {
  const { isAuthenticated, user, logout } = useAuth();

  return (
    <div className="min-h-screen flex flex-col bg-surface text-on-surface">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:top-3 focus:left-3 focus:z-50 focus:min-h-[44px] focus:inline-flex focus:items-center focus:px-lg focus:py-sm focus:rounded-md focus:bg-primary focus:text-on-primary focus:font-label focus:text-label-md focus:shadow-card focus:outline-none focus:ring-2 focus:ring-secondary"
      >
        Skip to main content
      </a>
      {/* Sticky Glassmorphic Marketing Header */}
      <header className="sticky top-0 z-30 glass-chrome border-b border-outline-variant">
        <div className="max-w-[1200px] mx-auto px-lg lg:px-xl py-md flex items-center justify-between gap-md">
          <BrandLogo to="/" />

          <nav aria-label="Marketing navigation" className="hidden lg:flex items-center gap-xl">
            <a
              href="#how-it-works"
              className="font-label text-label-lg text-on-surface-variant hover:text-primary transition-colors duration-state-change"
            >
              How It Works
            </a>
            <a
              href="#family-protection"
              className="font-label text-label-lg text-on-surface-variant hover:text-primary transition-colors duration-state-change"
            >
              Family Protection
            </a>
            <a
              href="#sustainability"
              className="font-label text-label-lg text-on-surface-variant hover:text-primary transition-colors duration-state-change"
            >
              Sustainable Living
            </a>
            <a
              href="#community"
              className="font-label text-label-lg text-on-surface-variant hover:text-primary transition-colors duration-state-change"
            >
              Community
            </a>
          </nav>

          <div className="flex items-center gap-sm sm:gap-md">
            {isAuthenticated ? (
              <>
                <button
                  type="button"
                  onClick={logout}
                  className="hidden sm:inline-flex min-h-[44px] items-center px-md py-sm rounded font-label text-label-lg text-on-surface-variant hover:text-primary transition-colors duration-state-change"
                >
                  Sign Out
                </button>
                <Button to="/dashboard" size="sm" className="sm:min-h-[44px] sm:px-lg">
                  <span>Open Dashboard</span>
                </Button>
              </>
            ) : (
              <>
                <Link
                  to="/login"
                  className="hidden sm:inline-flex min-h-[44px] items-center px-md py-sm rounded font-label text-label-lg text-primary hover:bg-primary-container transition-colors duration-state-change"
                >
                  Sign In
                </Link>
                <Button to="/register" size="sm" className="sm:min-h-[44px] sm:px-lg">
                  <span>Get Started</span>
                </Button>
              </>
            )}
          </div>
        </div>
      </header>

      <main id="main-content" tabIndex={-1} className="flex-1 flex flex-col focus:outline-none">
        {/* Hero Section */}
        <section className="py-2xl lg:py-section px-lg lg:px-xl">
          <div className="max-w-[1200px] mx-auto grid grid-cols-1 lg:grid-cols-12 gap-2xl items-center">
            <div className="lg:col-span-6 flex flex-col gap-lg">
              <div className="flex flex-wrap items-center gap-sm">
                <StatusBadge tone="good" label="Intelligent Environmental Companion" />
                <BackendStatusPill />
              </div>

              <h1 className="font-display text-display-lg-mobile lg:text-display-lg text-on-surface">
                Breathe Better. Live Brighter.
              </h1>

              <p className="font-body text-body-lg text-on-surface-variant max-w-prose">
                Navigate severe winter smog and urban air pollution with calm, context-aware guidance,
                tailored family routines, and measurable sustainable choices.
              </p>

              <div className="flex flex-col sm:flex-row flex-wrap items-stretch sm:items-center gap-md pt-xs">
                {isAuthenticated ? (
                  <>
                    <Button
                      to={user?.onboarding_completed ? '/dashboard' : '/onboarding'}
                      variant="primary"
                      size="lg"
                    >
                      <span>
                        {user?.onboarding_completed ? 'Go to Dashboard' : 'Complete Setup'}
                      </span>
                      <ArrowRight className="w-4 h-4" aria-hidden="true" />
                    </Button>
                    <Button to="/settings" variant="secondary" size="lg">
                      <span>Manage Family Profile</span>
                    </Button>
                  </>
                ) : (
                  <>
                    <Button to="/register" variant="primary" size="lg">
                      <span>Get Started Free</span>
                      <ArrowRight className="w-4 h-4" aria-hidden="true" />
                    </Button>
                    <Button to="/login" variant="secondary" size="lg">
                      <span>Sign In to Workspace</span>
                    </Button>
                  </>
                )}
              </div>

              <p className="font-body text-body-sm text-on-surface-variant">
                Your environment. Your health. Your choices.
              </p>
            </div>

            {/* Hero Visual + Glassmorphic Live AQI Preview */}
            <div className="lg:col-span-6">
              <div className="rounded-xl overflow-hidden border border-outline-variant bg-surface-container-lowest shadow-elevated">
                <img
                  src="/assets/hero-canopy.svg"
                  alt="Sunlit urban neighborhood surrounded by lush green trees and clean air"
                  className="w-full h-56 sm:h-72 lg:h-80 object-cover"
                />
                <div className="p-lg glass-surface border-t border-outline-variant flex flex-col sm:flex-row sm:items-center justify-between gap-md">
                  <div className="flex items-center gap-md">
                    <div className="w-12 h-12 rounded-md bg-soft-amber/20 border border-soft-amber/40 flex flex-col items-center justify-center shrink-0">
                      <span className="font-headline text-title-lg text-on-surface tabular-nums">94</span>
                      <span className="font-label text-[11px] text-on-surface-variant">AQI</span>
                    </div>
                    <div className="flex flex-col min-w-0">
                      <div className="flex items-center gap-sm flex-wrap">
                        <span className="font-title text-title-md text-on-surface">
                          South Delhi · Sample Preview
                        </span>
                        <StatusBadge tone="moderate" label="Moderate" showIcon={false} />
                      </div>
                      <span className="font-body text-body-sm text-on-surface-variant">
                        PM2.5: 32.6 µg/m³ · US EPA AQI standard · Illustrative data
                      </span>
                    </div>
                  </div>
                  <span className="font-mono text-mono-sm text-on-surface-variant tabular-nums shrink-0">
                    Updated 06:05 AM
                  </span>
                </div>
              </div>
            </div>
          </div>
        </section>

        {/* How It Works */}
        <section
          id="how-it-works"
          className="py-2xl lg:py-section px-lg lg:px-xl bg-surface-container-lowest border-y border-outline-variant"
        >
          <div className="max-w-[1200px] mx-auto flex flex-col gap-2xl">
            <div className="max-w-xl flex flex-col gap-sm">
              <span className="font-label text-label-md text-secondary">How It Works</span>
              <h2 className="font-headline text-headline-lg text-on-surface">
                From local air telemetry to calm daily guidance
              </h2>
              <p className="font-body text-body-md text-on-surface-variant">
                Aervana translates pollutant measurements and weather dispersion into clear routines tailored to your home.
              </p>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-3 gap-lg lg:gap-xl">
              <Card variant="ivory" padding="p-xl" radius="rounded-lg" className="flex flex-col gap-md">
                <div className="w-10 h-10 rounded-md bg-primary-container text-primary flex items-center justify-center">
                  <Radio className="w-5 h-5" aria-hidden="true" />
                </div>
                <h3 className="font-title text-title-lg text-on-surface">Monitor local conditions</h3>
                <p className="font-body text-body-md text-on-surface-variant">
                  Track neighborhood PM2.5, PM10, NO₂, and wind dispersion with transparent timestamps and source attribution.
                </p>
              </Card>

              <Card variant="ivory" padding="p-xl" radius="rounded-lg" className="flex flex-col gap-md">
                <div className="w-10 h-10 rounded-md bg-primary-container text-primary flex items-center justify-center">
                  <Sparkles className="w-5 h-5" aria-hidden="true" />
                </div>
                <h3 className="font-title text-title-lg text-on-surface">Receive AI daily plans</h3>
                <p className="font-body text-body-md text-on-surface-variant">
                  Combine deterministic Python decision rules with clear Gemini explanations for ventilation and outdoor windows.
                </p>
              </Card>

              <Card variant="ivory" padding="p-xl" radius="rounded-lg" className="flex flex-col gap-md">
                <div className="w-10 h-10 rounded-md bg-primary-container text-primary flex items-center justify-center">
                  <Leaf className="w-5 h-5" aria-hidden="true" />
                </div>
                <h3 className="font-title text-title-lg text-on-surface">Measure your impact</h3>
                <p className="font-body text-body-md text-on-surface-variant">
                  Compare commute alternatives with verified emission factors to track estimated CO₂ avoided across weeks and years.
                </p>
              </Card>
            </div>
          </div>
        </section>

        {/* Family Protection */}
        <section id="family-protection" className="py-2xl lg:py-section px-lg lg:px-xl">
          <div className="max-w-[1200px] mx-auto grid grid-cols-1 lg:grid-cols-12 gap-2xl items-center">
            <div className="lg:col-span-6 rounded-xl overflow-hidden border border-outline-variant bg-surface-container-lowest shadow-subtle">
              <img
                src="/assets/family-walk.svg"
                alt="Tree-lined neighborhood park path illustrating safe outdoor timing guidance"
                className="w-full h-64 sm:h-80 object-cover"
              />
            </div>

            <div className="lg:col-span-6 flex flex-col gap-lg">
              <span className="font-label text-label-md text-secondary">Personalized Family Protection</span>
              <h2 className="font-headline text-headline-lg text-on-surface">
                Tailored guidance for every member of your home
              </h2>
              <p className="font-body text-body-md text-on-surface-variant">
                Children, older adults, and sensitive individuals experience air pollution differently. Aervana adapts indoor air advice and outdoor timing without alarmist clutter.
              </p>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-md">
                <Card variant="elevated" padding="p-lg" radius="rounded-md" className="flex flex-col gap-xs">
                  <div className="flex items-center gap-xs text-primary">
                    <ShieldCheck className="w-4 h-4 text-secondary" aria-hidden="true" />
                    <span className="font-title text-title-md">Context-Aware Rules</span>
                  </div>
                  <p className="font-body text-body-sm text-on-surface-variant">
                    Structured guidance grounded in current AQI, wind dispersion, and household setup.
                  </p>
                </Card>

                <Card variant="elevated" padding="p-lg" radius="rounded-md" className="flex flex-col gap-xs">
                  <div className="flex items-center gap-xs text-primary">
                    <Compass className="w-4 h-4 text-secondary" aria-hidden="true" />
                    <span className="font-title text-title-md">Indoor Air Advisor</span>
                  </div>
                  <p className="font-body text-body-sm text-on-surface-variant">
                    Practical cross-ventilation windows, HEPA purifier schedules, and cooking exhaust routines.
                  </p>
                </Card>
              </div>
            </div>
          </div>
        </section>

        {/* Sustainability & Community Preview */}
        <section
          id="sustainability"
          className="py-2xl lg:py-section px-lg lg:px-xl bg-surface-container-lowest border-y border-outline-variant"
        >
          <div className="max-w-[1200px] mx-auto grid grid-cols-1 lg:grid-cols-2 gap-xl">
            <Card variant="ivory" padding="p-xl lg:p-2xl" className="flex flex-col justify-between gap-lg">
              <div className="flex flex-col gap-md">
                <div className="flex items-center gap-xs text-secondary">
                  <Calculator className="w-4 h-4" aria-hidden="true" />
                  <span className="font-label text-label-md">Environmental Impact Simulator</span>
                </div>
                <h3 className="font-headline text-headline-md text-on-surface">
                  Every choice makes a measurable difference
                </h3>
                <p className="font-body text-body-md text-on-surface-variant">
                  Compare weekly car trips against metro, carpooling, EV, or cycling using standard DEFRA / US EPA emission factors.
                </p>
              </div>
              <div className="bg-surface-container-lowest border border-outline-variant rounded-lg p-lg flex flex-wrap items-center justify-between gap-md">
                <div className="flex flex-col">
                  <span className="font-label text-label-md text-on-surface-variant">
                    Sample Annual Estimate
                  </span>
                  <span className="font-headline text-headline-md text-primary tabular-nums">
                    734.8 kg CO₂ avoided
                  </span>
                </div>
                <StatusBadge tone="good" label="Illustrative Example" showIcon={false} />
              </div>
            </Card>

            <Card
              id="community"
              variant="ivory"
              padding="p-xl lg:p-2xl"
              className="flex flex-col justify-between gap-lg"
            >
              <div className="flex flex-col gap-md">
                <div className="flex items-center gap-xs text-secondary">
                  <Users className="w-4 h-4" aria-hidden="true" />
                  <span className="font-label text-label-md">Community Participation</span>
                </div>
                <h3 className="font-headline text-headline-md text-on-surface">
                  Shared neighborhood challenges
                </h3>
                <p className="font-body text-body-md text-on-surface-variant">
                  Join weekly transit, low-emission commute, and indoor air hygiene challenges alongside local households.
                </p>
              </div>
              <div className="bg-surface-container-lowest border border-outline-variant rounded-lg p-lg flex flex-col gap-sm">
                <div className="flex items-center justify-between gap-sm">
                  <span className="font-title text-title-md text-on-surface">Car-Free Commute Week</span>
                  <span className="font-label text-label-sm text-on-surface-variant">Sample Challenge</span>
                </div>
                <div className="w-full h-2 rounded-full bg-surface-container-high overflow-hidden">
                  <div className="w-3/4 h-2 rounded-full bg-secondary" />
                </div>
              </div>
            </Card>
          </div>
        </section>

        {/* Household Stories */}
        <section className="py-2xl lg:py-section px-lg lg:px-xl">
          <div className="max-w-[1200px] mx-auto flex flex-col gap-xl">
            <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-md">
              <div>
                <span className="font-label text-label-md text-secondary">Household Stories</span>
                <h2 className="font-headline text-headline-lg text-on-surface">
                  Designed for real family routines
                </h2>
              </div>
              <StatusBadge tone="sample" label="Illustrative User Stories" showIcon={false} />
            </div>

            <div className="grid grid-cols-1 md:grid-cols-3 gap-lg lg:gap-xl">
              {[
                {
                  quote:
                    'Knowing exactly when to open windows versus keep the purifier running takes the guesswork out of winter mornings.',
                  author: 'Ananya M.',
                  role: 'Parent of two · Illustrative story',
                },
                {
                  quote:
                    'The impact simulator helped our household switch three weekly school runs to metro without feeling overwhelmed.',
                  author: 'Vikram & Neha R.',
                  role: 'Commuters · Illustrative story',
                },
                {
                  quote:
                    "Calm, readable, and clear—I can check my parents' neighborhood air quality in seconds before calling them.",
                  author: 'Kabir S.',
                  role: 'Caregiver · Illustrative story',
                },
              ].map((item) => (
                <Card
                  key={item.author}
                  as="blockquote"
                  variant="elevated"
                  padding="p-xl"
                  radius="rounded-lg"
                  className="flex flex-col justify-between gap-md"
                >
                  <p className="font-body text-body-md text-on-surface">“{item.quote}”</p>
                  <footer className="flex flex-col">
                    <span className="font-title text-title-md text-on-surface">{item.author}</span>
                    <span className="font-body text-body-sm text-on-surface-variant">{item.role}</span>
                  </footer>
                </Card>
              ))}
            </div>
          </div>
        </section>

        {/* Final CTA */}
        <section className="py-2xl lg:py-section px-lg lg:px-xl">
          <div className="max-w-[1200px] mx-auto bg-primary text-on-primary rounded-xl p-xl lg:p-section flex flex-col lg:flex-row lg:items-center justify-between gap-xl shadow-elevated">
            <div className="flex flex-col gap-sm max-w-xl">
              <h2 className="font-headline text-headline-lg text-on-primary">
                Start making clearer daily decisions today
              </h2>
              <p className="font-body text-body-md text-primary-container">
                Explore neighborhood air quality, personalize your household action plan, and measure your sustainable impact.
              </p>
            </div>
            <div className="flex flex-wrap items-center gap-md">
              <Button to={isAuthenticated ? '/onboarding' : '/register'} variant="secondary" size="lg">
                <CheckCircle2 className="w-4 h-4 text-secondary" aria-hidden="true" />
                <span>{isAuthenticated ? 'Update Household Setup' : 'Create Household Account'}</span>
              </Button>
            </div>
          </div>
        </section>
      </main>

      {/* Footer */}
      <footer className="bg-surface-container-lowest border-t border-outline-variant py-xl px-lg lg:px-xl">
        <div className="max-w-[1200px] mx-auto flex flex-col sm:flex-row items-start sm:items-center justify-between gap-md">
          <div className="flex items-center gap-sm flex-wrap">
            <BrandLogo to="/" size="sm" />
            <span className="font-body text-body-sm text-on-surface-variant">
              · Breathe Better. Live Brighter.
            </span>
          </div>
          <div className="flex flex-wrap items-center gap-lg font-body text-body-sm text-on-surface-variant">
            <Link to="/login" className="hover:text-primary">Sign In</Link>
            <Link to="/register" className="hover:text-primary">Create Account</Link>
            <Link to="/dashboard" className="hover:text-primary">App Workspace</Link>
          </div>
        </div>
      </footer>
    </div>
  );
}
