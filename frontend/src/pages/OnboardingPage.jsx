import { ArrowLeft, ArrowRight, Check, Home, MapPin, Users } from 'lucide-react';
import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import BrandLogo from '../components/common/BrandLogo';
import Button from '../components/common/Button';
import Card from '../components/common/Card';
import InputField from '../components/common/InputField';
import StatusBadge from '../components/common/StatusBadge';
import { useAppSession } from '../context/AppSessionContext';

const SENSITIVITY_OPTIONS = [
  'Children (Ages 6–10)',
  'Older Adults (65+)',
  'Asthma / Respiratory Sensitivity',
  'Outdoor Runner / Cyclist',
];

const COMMUTE_MODES = ['Petrol car', 'Diesel car', 'Public transport / Metro', 'Carpooling', 'Cycling / Walking'];

export default function OnboardingPage() {
  const navigate = useNavigate();
  const { profile, updateProfile, updateLocation } = useAppSession();
  const [step, setStep] = useState(1);
  const [cityInput, setCityInput] = useState(profile.location.name);
  const [householdSize, setHouseholdSize] = useState(profile.householdSize);
  const [sensitivities, setSensitivities] = useState(profile.sensitivities);
  const [hasHepa, setHasHepa] = useState(profile.hasHepaPurifier);
  const [hasExhaust, setHasExhaust] = useState(profile.hasKitchenExhaust);
  const [commuteMode, setCommuteMode] = useState(profile.commuteMode);

  const toggleSensitivity = (item) => {
    setSensitivities((prev) =>
      prev.includes(item) ? prev.filter((x) => x !== item) : [...prev, item]
    );
  };

  const handleFinish = () => {
    updateLocation(cityInput.trim() || 'South Delhi · Hauz Khas');
    updateProfile({
      householdSize: Number(householdSize) || 1,
      sensitivities,
      hasHepaPurifier: hasHepa,
      hasKitchenExhaust: hasExhaust,
      commuteMode,
      onboardingCompleted: true,
    });
    navigate('/dashboard');
  };

  return (
    <div className="min-h-screen bg-surface text-on-surface flex flex-col justify-between p-lg lg:p-xl">
      <header className="max-w-[840px] w-full mx-auto flex items-center justify-between gap-md">
        <BrandLogo to="/" />
        <StatusBadge tone="good" label={`Step ${step} of 3`} showIcon={false} />
      </header>

      <main className="max-w-[680px] w-full mx-auto my-xl">
        <Card variant="elevated" padding="p-xl lg:p-2xl" className="flex flex-col gap-xl">
          <div className="flex flex-col gap-sm">
            <div className="w-full h-2 rounded-full bg-surface-container-low overflow-hidden">
              <div
                className="h-2 rounded-full bg-secondary transition-all duration-surface-enter"
                style={{ width: `${(step / 3) * 100}%` }}
              />
            </div>
            <h1 className="font-headline text-headline-lg text-on-surface">
              {step === 1 && 'Where do you monitor air quality?'}
              {step === 2 && 'Who lives in your household?'}
              {step === 3 && 'Your home setup & daily commute'}
            </h1>
            <p className="font-body text-body-md text-on-surface-variant">
              Your answers calibrate daily ventilation windows, family alerts, and sustainable commute benchmarks.
            </p>
          </div>

          {step === 1 ? (
            <div className="flex flex-col gap-md">
              <InputField
                label="Neighborhood or city zone"
                icon={MapPin}
                value={cityInput}
                onChange={(e) => setCityInput(e.target.value)}
                placeholder="e.g., South Delhi · Hauz Khas"
                hint="Live station geocoding via Open-Meteo & OpenAQ v3 connects in Phase 2."
              />
              <div className="flex flex-wrap gap-xs">
                {['South Delhi · Hauz Khas', 'Gurugram · DLF Phase IV', 'Bengaluru · Indiranagar'].map((preset) => (
                  <button
                    key={preset}
                    type="button"
                    onClick={() => setCityInput(preset)}
                    className="min-h-[38px] px-md py-xs rounded-full bg-surface border border-outline-variant hover:border-secondary font-label text-label-sm text-on-surface"
                  >
                    {preset}
                  </button>
                ))}
              </div>
            </div>
          ) : null}

          {step === 2 ? (
            <div className="flex flex-col gap-lg">
              <InputField
                label="Household members"
                type="number"
                min={1}
                max={12}
                icon={Users}
                value={householdSize}
                onChange={(e) => setHouseholdSize(e.target.value)}
              />
              <div className="flex flex-col gap-xs">
                <span className="font-label text-label-md text-on-surface">
                  Household sensitivity groups
                </span>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-sm">
                  {SENSITIVITY_OPTIONS.map((option) => {
                    const selected = sensitivities.includes(option);
                    return (
                      <button
                        key={option}
                        type="button"
                        onClick={() => toggleSensitivity(option)}
                        className={[
                          'min-h-[44px] p-md rounded-md border text-left flex items-center justify-between gap-sm transition-colors duration-state-change',
                          selected
                            ? 'bg-primary-container border-secondary text-primary font-semibold'
                            : 'bg-surface border-outline-variant text-on-surface hover:border-secondary',
                        ].join(' ')}
                      >
                        <span className="font-body text-body-sm">{option}</span>
                        {selected ? <Check className="w-4 h-4 text-secondary shrink-0" /> : null}
                      </button>
                    );
                  })}
                </div>
              </div>
            </div>
          ) : null}

          {step === 3 ? (
            <div className="flex flex-col gap-lg">
              <div className="flex flex-col gap-sm">
                <span className="font-label text-label-md text-on-surface flex items-center gap-xs">
                  <Home className="w-4 h-4 text-secondary" aria-hidden="true" />
                  <span>Indoor Air Equipment</span>
                </span>
                <label className="min-h-[44px] p-md rounded-md bg-surface border border-outline-variant flex items-center gap-md cursor-pointer">
                  <input
                    type="checkbox"
                    checked={hasHepa}
                    onChange={(e) => setHasHepa(e.target.checked)}
                    className="rounded text-secondary focus:ring-secondary"
                  />
                  <span className="font-body text-body-md text-on-surface">
                    HEPA air purifier available at home
                  </span>
                </label>
                <label className="min-h-[44px] p-md rounded-md bg-surface border border-outline-variant flex items-center gap-md cursor-pointer">
                  <input
                    type="checkbox"
                    checked={hasExhaust}
                    onChange={(e) => setHasExhaust(e.target.checked)}
                    className="rounded text-secondary focus:ring-secondary"
                  />
                  <span className="font-body text-body-md text-on-surface">
                    Kitchen chimney or exhaust fan installed
                  </span>
                </label>
              </div>

              <label className="flex flex-col gap-xs">
                <span className="font-label text-label-md text-on-surface">Primary daily commute</span>
                <select
                  value={commuteMode}
                  onChange={(e) => setCommuteMode(e.target.value)}
                  className="min-h-[44px] px-md py-sm rounded bg-surface border border-outline-variant text-body-md text-on-surface focus:outline-none focus:border-secondary"
                >
                  {COMMUTE_MODES.map((mode) => (
                    <option key={mode} value={mode}>
                      {mode}
                    </option>
                  ))}
                </select>
              </label>
            </div>
          ) : null}

          <div className="flex flex-wrap items-center justify-between gap-md pt-md border-t border-outline-variant">
            {step > 1 ? (
              <Button variant="secondary" onClick={() => setStep((s) => s - 1)}>
                <ArrowLeft className="w-4 h-4" aria-hidden="true" />
                <span>Back</span>
              </Button>
            ) : (
              <Button variant="ghost" to="/dashboard">
                <span>Skip setup</span>
              </Button>
            )}

            {step < 3 ? (
              <Button variant="primary" onClick={() => setStep((s) => s + 1)}>
                <span>Continue</span>
                <ArrowRight className="w-4 h-4" aria-hidden="true" />
              </Button>
            ) : (
              <Button variant="emerald" onClick={handleFinish}>
                <span>Finish &amp; Open Dashboard</span>
                <Check className="w-4 h-4" aria-hidden="true" />
              </Button>
            )}
          </div>
        </Card>
      </main>

      <footer className="max-w-[840px] w-full mx-auto text-center font-body text-body-sm text-on-surface-variant">
        Aervana · Breathe Better. Live Brighter.
      </footer>
    </div>
  );
}
