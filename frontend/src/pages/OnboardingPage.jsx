import { ArrowLeft, ArrowRight, Check, Home, Leaf, MapPin, Navigation, Users } from 'lucide-react';
import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import BrandLogo from '../components/common/BrandLogo';
import Button from '../components/common/Button';
import Card from '../components/common/Card';
import InputField from '../components/common/InputField';
import StatusBadge from '../components/common/StatusBadge';
import { useAuth } from '../context/AuthContext';
import {
  AGE_GROUP_OPTIONS,
  COMMUTE_WINDOW_OPTIONS,
  HOME_TYPE_OPTIONS,
  LOCATION_PRESETS,
  OUTDOOR_HABIT_OPTIONS,
  SUSTAINABILITY_PREF_OPTIONS,
  TRANSPORT_OPTIONS,
  WORK_STUDY_ROUTINE_OPTIONS,
  buildLocationObject,
} from '../utils/profileOptions';

function toggleSelection(list, value) {
  return list.includes(value) ? list.filter((item) => item !== value) : [...list, value];
}

export default function OnboardingPage() {
  const navigate = useNavigate();
  const { user, familyProfile, saveFamilyProfile } = useAuth();

  const [step, setStep] = useState(1);
  const [locationName, setLocationName] = useState('South Delhi · Hauz Khas');
  const [familySize, setFamilySize] = useState(2);
  const [ageGroups, setAgeGroups] = useState(['adults']);
  const [homeType, setHomeType] = useState('apartment');
  const [hasPurifier, setHasPurifier] = useState(false);
  const [purifierCount, setPurifierCount] = useState(1);
  const [hasKitchenExhaust, setHasKitchenExhaust] = useState(true);
  const [workStudyRoutine, setWorkStudyRoutine] = useState('hybrid');
  const [commuteDistance, setCommuteDistance] = useState(16);
  const [commuteDays, setCommuteDays] = useState(5);
  const [commuteWindow, setCommuteWindow] = useState('morning_peak');
  const [transportPreference, setTransportPreference] = useState('metro_transit');
  const [outdoorHabits, setOutdoorHabits] = useState(['morning_walk']);
  const [sustainabilityPrefs, setSustainabilityPrefs] = useState([
    'low_emission_commute',
    'indoor_air_hygiene',
  ]);
  const [error, setError] = useState('');
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (familyProfile) {
      setLocationName(familyProfile.location?.name || user?.active_location?.name || 'South Delhi · Hauz Khas');
      setFamilySize(familyProfile.family_size || 1);
      setAgeGroups(familyProfile.age_groups || []);
      setHomeType(familyProfile.home_type || 'apartment');
      setHasPurifier(Boolean(familyProfile.indoor_air_purifier?.available));
      setPurifierCount(familyProfile.indoor_air_purifier?.purifier_count || 0);
      setHasKitchenExhaust(Boolean(familyProfile.indoor_air_purifier?.has_kitchen_exhaust ?? true));
      setWorkStudyRoutine(familyProfile.work_study_routine || 'hybrid');
      setCommuteDistance(familyProfile.daily_commute?.distance_km ?? 12);
      setCommuteDays(familyProfile.daily_commute?.days_per_week ?? 5);
      setCommuteWindow(familyProfile.daily_commute?.time_window || 'morning_peak');
      setTransportPreference(familyProfile.transportation_preference || 'metro_transit');
      setOutdoorHabits(familyProfile.outdoor_activity_habits || ['morning_walk']);
      setSustainabilityPrefs(familyProfile.sustainability_preferences || ['low_emission_commute']);
    }
  }, [familyProfile, user]);

  const handleFinish = async () => {
    setError('');
    setSaving(true);
    try {
      await saveFamilyProfile({
        location: buildLocationObject(locationName),
        family_size: Math.max(1, Math.min(20, Number(familySize) || 1)),
        age_groups: ageGroups,
        home_type: homeType,
        work_study_routine: workStudyRoutine,
        daily_commute: {
          distance_km: Math.max(0, Math.min(200, Number(commuteDistance) || 0)),
          days_per_week: Math.max(0, Math.min(7, Number(commuteDays) || 0)),
          time_window: commuteWindow,
        },
        transportation_preference: transportPreference,
        outdoor_activity_habits: outdoorHabits,
        indoor_air_purifier: {
          available: hasPurifier,
          purifier_count: hasPurifier ? Math.max(1, Number(purifierCount) || 1) : 0,
          has_kitchen_exhaust: hasKitchenExhaust,
        },
        sustainability_preferences: sustainabilityPrefs,
        complete_onboarding: true,
      });
      navigate('/dashboard', { replace: true });
    } catch (err) {
      setError(err?.message || 'Unable to save your household setup. Please try again.');
    } finally {
      setSaving(false);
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
      <header className="max-w-[840px] w-full mx-auto flex items-center justify-between gap-md">
        <BrandLogo to="/" />
        <StatusBadge tone="good" label={`Step ${step} of 4`} showIcon={false} />
      </header>

      <main id="main-content" tabIndex={-1} className="max-w-[720px] w-full mx-auto my-xl focus:outline-none">
        <Card variant="elevated" padding="p-lg sm:p-xl lg:p-2xl" className="flex flex-col gap-xl">
          <div className="flex flex-col gap-sm">
            <div className="w-full h-2 rounded-full bg-surface-container-low overflow-hidden">
              <div
                className="h-2 rounded-full bg-secondary transition-all duration-surface-enter"
                style={{ width: `${(step / 4) * 100}%` }}
              />
            </div>
            <h1 className="font-headline text-headline-md sm:text-headline-lg text-on-surface">
              {step === 1 && 'Location & Household Profile'}
              {step === 2 && 'Home Type & Indoor Air Equipment'}
              {step === 3 && 'Work Routine & Daily Commute'}
              {step === 4 && 'Outdoor Habits & Sustainability Goals'}
            </h1>
            <p className="font-body text-body-md text-on-surface-variant">
              {step === 1 && 'Tell us where you live and who Aervana should look out for.'}
              {step === 2 && 'Configure your housing type and indoor air filtration tools.'}
              {step === 3 && 'Help Aervana benchmark commute exposure and low-carbon alternatives.'}
              {step === 4 && 'Choose the habits and sustainability priorities most relevant to your family.'}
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

          {step === 1 ? (
            <div className="flex flex-col gap-lg">
              <InputField
                label="Location (City & Neighborhood)"
                icon={MapPin}
                value={locationName}
                onChange={(e) => setLocationName(e.target.value)}
                placeholder="e.g., South Delhi · Hauz Khas"
              />
              <div className="flex flex-wrap gap-xs">
                {LOCATION_PRESETS.map((preset) => (
                  <button
                    key={preset.name}
                    type="button"
                    onClick={() => setLocationName(preset.name)}
                    className={[
                      'min-h-[44px] lg:min-h-[38px] px-md py-xs rounded-full border font-label text-label-sm transition-colors duration-state-change focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-secondary',
                      locationName === preset.name
                        ? 'bg-primary text-on-primary border-primary'
                        : 'bg-surface border-outline-variant hover:border-secondary text-on-surface',
                    ].join(' ')}
                  >
                    {preset.name}
                  </button>
                ))}
              </div>

              <InputField
                label="Family size"
                type="number"
                min={1}
                max={20}
                icon={Users}
                value={familySize}
                onChange={(e) => setFamilySize(e.target.value)}
              />

              <div className="flex flex-col gap-xs">
                <span className="font-label text-label-md text-on-surface">
                  Household age &amp; sensitivity groups (optional)
                </span>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-sm">
                  {AGE_GROUP_OPTIONS.map((option) => {
                    const selected = ageGroups.includes(option.value);
                    return (
                      <button
                        key={option.value}
                        type="button"
                        onClick={() => setAgeGroups((prev) => toggleSelection(prev, option.value))}
                        className={[
                          'min-h-[44px] p-md rounded-md border text-left flex items-center justify-between gap-sm transition-colors duration-state-change',
                          selected
                            ? 'bg-primary-container border-secondary text-primary font-semibold'
                            : 'bg-surface border-outline-variant text-on-surface hover:border-secondary',
                        ].join(' ')}
                      >
                        <span className="font-body text-body-sm">{option.label}</span>
                        {selected ? <Check className="w-4 h-4 text-secondary shrink-0" /> : null}
                      </button>
                    );
                  })}
                </div>
              </div>
            </div>
          ) : null}

          {step === 2 ? (
            <div className="flex flex-col gap-lg">
              <label className="flex flex-col gap-xs">
                <span className="font-label text-label-md text-on-surface flex items-center gap-xs">
                  <Home className="w-4 h-4 text-secondary" aria-hidden="true" />
                  <span>Home type</span>
                </span>
                <select
                  value={homeType}
                  onChange={(e) => setHomeType(e.target.value)}
                  className="min-h-[44px] px-md py-sm rounded bg-surface border border-outline-variant text-body-md text-on-surface focus:outline-none focus:border-secondary"
                >
                  {HOME_TYPE_OPTIONS.map((opt) => (
                    <option key={opt.value} value={opt.value}>
                      {opt.label}
                    </option>
                  ))}
                </select>
              </label>

              <div className="flex flex-col gap-sm">
                <span className="font-label text-label-md text-on-surface">
                  Indoor Air Purifier &amp; Ventilation Equipment
                </span>
                <label className="min-h-[44px] p-md rounded-md bg-surface border border-outline-variant flex items-center gap-md cursor-pointer">
                  <input
                    type="checkbox"
                    checked={hasPurifier}
                    onChange={(e) => setHasPurifier(e.target.checked)}
                    className="rounded text-secondary focus:ring-secondary"
                  />
                  <span className="font-body text-body-md text-on-surface">
                    HEPA air purifier available at home
                  </span>
                </label>

                {hasPurifier ? (
                  <InputField
                    label="Number of air purifiers"
                    type="number"
                    min={1}
                    max={15}
                    value={purifierCount}
                    onChange={(e) => setPurifierCount(e.target.value)}
                  />
                ) : null}

                <label className="min-h-[44px] p-md rounded-md bg-surface border border-outline-variant flex items-center gap-md cursor-pointer">
                  <input
                    type="checkbox"
                    checked={hasKitchenExhaust}
                    onChange={(e) => setHasKitchenExhaust(e.target.checked)}
                    className="rounded text-secondary focus:ring-secondary"
                  />
                  <span className="font-body text-body-md text-on-surface">
                    Kitchen exhaust fan / chimney installed
                  </span>
                </label>
              </div>
            </div>
          ) : null}

          {step === 3 ? (
            <div className="flex flex-col gap-lg">
              <label className="flex flex-col gap-xs">
                <span className="font-label text-label-md text-on-surface">Work / study routine</span>
                <select
                  value={workStudyRoutine}
                  onChange={(e) => setWorkStudyRoutine(e.target.value)}
                  className="min-h-[44px] px-md py-sm rounded bg-surface border border-outline-variant text-body-md text-on-surface focus:outline-none focus:border-secondary"
                >
                  {WORK_STUDY_ROUTINE_OPTIONS.map((opt) => (
                    <option key={opt.value} value={opt.value}>
                      {opt.label}
                    </option>
                  ))}
                </select>
              </label>

              <label className="flex flex-col gap-xs">
                <span className="font-label text-label-md text-on-surface flex items-center gap-xs">
                  <Navigation className="w-4 h-4 text-secondary" aria-hidden="true" />
                  <span>Primary transportation preference</span>
                </span>
                <select
                  value={transportPreference}
                  onChange={(e) => setTransportPreference(e.target.value)}
                  className="min-h-[44px] px-md py-sm rounded bg-surface border border-outline-variant text-body-md text-on-surface focus:outline-none focus:border-secondary"
                >
                  {TRANSPORT_OPTIONS.map((opt) => (
                    <option key={opt.value} value={opt.value}>
                      {opt.label}
                    </option>
                  ))}
                </select>
              </label>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-md">
                <InputField
                  label="Daily round-trip commute (km)"
                  type="number"
                  min={0}
                  max={200}
                  step="0.5"
                  value={commuteDistance}
                  onChange={(e) => setCommuteDistance(e.target.value)}
                />
                <InputField
                  label="Commute days per week"
                  type="number"
                  min={0}
                  max={7}
                  value={commuteDays}
                  onChange={(e) => setCommuteDays(e.target.value)}
                />
              </div>

              <label className="flex flex-col gap-xs">
                <span className="font-label text-label-md text-on-surface">Typical commute window</span>
                <select
                  value={commuteWindow}
                  onChange={(e) => setCommuteWindow(e.target.value)}
                  className="min-h-[44px] px-md py-sm rounded bg-surface border border-outline-variant text-body-md text-on-surface focus:outline-none focus:border-secondary"
                >
                  {COMMUTE_WINDOW_OPTIONS.map((opt) => (
                    <option key={opt.value} value={opt.value}>
                      {opt.label}
                    </option>
                  ))}
                </select>
              </label>
            </div>
          ) : null}

          {step === 4 ? (
            <div className="flex flex-col gap-lg">
              <div className="flex flex-col gap-xs">
                <span className="font-label text-label-md text-on-surface">
                  Outdoor activity habits
                </span>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-sm">
                  {OUTDOOR_HABIT_OPTIONS.map((option) => {
                    const selected = outdoorHabits.includes(option.value);
                    return (
                      <button
                        key={option.value}
                        type="button"
                        onClick={() => setOutdoorHabits((prev) => toggleSelection(prev, option.value))}
                        className={[
                          'min-h-[44px] p-md rounded-md border text-left flex items-center justify-between gap-sm transition-colors duration-state-change',
                          selected
                            ? 'bg-primary-container border-secondary text-primary font-semibold'
                            : 'bg-surface border-outline-variant text-on-surface hover:border-secondary',
                        ].join(' ')}
                      >
                        <span className="font-body text-body-sm">{option.label}</span>
                        {selected ? <Check className="w-4 h-4 text-secondary shrink-0" /> : null}
                      </button>
                    );
                  })}
                </div>
              </div>

              <div className="flex flex-col gap-xs">
                <span className="font-label text-label-md text-on-surface flex items-center gap-xs">
                  <Leaf className="w-4 h-4 text-secondary" aria-hidden="true" />
                  <span>Sustainability preferences</span>
                </span>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-sm">
                  {SUSTAINABILITY_PREF_OPTIONS.map((option) => {
                    const selected = sustainabilityPrefs.includes(option.value);
                    return (
                      <button
                        key={option.value}
                        type="button"
                        onClick={() =>
                          setSustainabilityPrefs((prev) => toggleSelection(prev, option.value))
                        }
                        className={[
                          'min-h-[44px] p-md rounded-md border text-left flex items-center justify-between gap-sm transition-colors duration-state-change',
                          selected
                            ? 'bg-primary-container border-secondary text-primary font-semibold'
                            : 'bg-surface border-outline-variant text-on-surface hover:border-secondary',
                        ].join(' ')}
                      >
                        <span className="font-body text-body-sm">{option.label}</span>
                        {selected ? <Check className="w-4 h-4 text-secondary shrink-0" /> : null}
                      </button>
                    );
                  })}
                </div>
              </div>

              <p className="font-body text-body-sm text-on-surface-variant bg-surface p-md rounded-md border border-outline-variant">
                Data minimization: only neighborhood zone and general lifestyle preferences are stored—never medical records or exact street addresses.
              </p>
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
                <span>Skip for now</span>
              </Button>
            )}

            {step < 4 ? (
              <Button variant="primary" onClick={() => setStep((s) => s + 1)}>
                <span>Continue</span>
                <ArrowRight className="w-4 h-4" aria-hidden="true" />
              </Button>
            ) : (
              <Button variant="emerald" onClick={handleFinish} disabled={saving}>
                <span>{saving ? 'Saving profile...' : 'Save & Open Dashboard'}</span>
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
