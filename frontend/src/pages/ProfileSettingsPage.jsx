import { Check, LogOut } from 'lucide-react';
import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import BackendStatusPill from '../components/common/BackendStatusPill';
import Button from '../components/common/Button';
import Card from '../components/common/Card';
import InputField from '../components/common/InputField';
import AppShell from '../components/layout/AppShell';
import { useAuth } from '../context/AuthContext';
import {
  AGE_GROUP_OPTIONS,
  COMMUTE_WINDOW_OPTIONS,
  HOME_TYPE_OPTIONS,
  OUTDOOR_HABIT_OPTIONS,
  SUSTAINABILITY_PREF_OPTIONS,
  TRANSPORT_OPTIONS,
  WORK_STUDY_ROUTINE_OPTIONS,
  buildLocationObject,
} from '../utils/profileOptions';

function toggleSelection(list, value) {
  return list.includes(value) ? list.filter((item) => item !== value) : [...list, value];
}

export default function ProfileSettingsPage() {
  const navigate = useNavigate();
  const {
    user,
    familyProfile,
    preferences,
    backendState,
    updateAccount,
    saveFamilyProfile,
    saveUserPreferences,
    logout,
  } = useAuth();

  // Account form state
  const [fullName, setFullName] = useState('');
  const [accountStatus, setAccountStatus] = useState(null);
  const [accountSaving, setAccountSaving] = useState(false);

  // Family profile form state
  const [locationName, setLocationName] = useState('South Delhi · Hauz Khas');
  const [familySize, setFamilySize] = useState(1);
  const [ageGroups, setAgeGroups] = useState([]);
  const [homeType, setHomeType] = useState('apartment');
  const [workStudyRoutine, setWorkStudyRoutine] = useState('hybrid');
  const [transportPreference, setTransportPreference] = useState('metro_transit');
  const [commuteDistance, setCommuteDistance] = useState(12);
  const [commuteDays, setCommuteDays] = useState(5);
  const [commuteWindow, setCommuteWindow] = useState('morning_peak');
  const [outdoorHabits, setOutdoorHabits] = useState([]);
  const [hasPurifier, setHasPurifier] = useState(false);
  const [purifierCount, setPurifierCount] = useState(0);
  const [hasKitchenExhaust, setHasKitchenExhaust] = useState(true);
  const [sustainabilityPrefs, setSustainabilityPrefs] = useState([]);
  const [familyStatus, setFamilyStatus] = useState(null);
  const [familySaving, setFamilySaving] = useState(false);

  // Preferences form state
  const [tempUnit, setTempUnit] = useState('celsius');
  const [aqiThreshold, setAqiThreshold] = useState(101);
  const [notificationsEnabled, setNotificationsEnabled] = useState(true);
  const [dailySummaryOptIn, setDailySummaryOptIn] = useState(false);
  const [privacyMinimalMode, setPrivacyMinimalMode] = useState(true);
  const [prefStatus, setPrefStatus] = useState(null);
  const [prefSaving, setPrefSaving] = useState(false);

  useEffect(() => {
    if (user) {
      setFullName(user.full_name || '');
    }
    if (familyProfile) {
      setLocationName(familyProfile.location?.name || 'South Delhi · Hauz Khas');
      setFamilySize(familyProfile.family_size || 1);
      setAgeGroups(familyProfile.age_groups || []);
      setHomeType(familyProfile.home_type || 'apartment');
      setWorkStudyRoutine(familyProfile.work_study_routine || 'hybrid');
      setTransportPreference(familyProfile.transportation_preference || 'metro_transit');
      setCommuteDistance(familyProfile.daily_commute?.distance_km ?? 12);
      setCommuteDays(familyProfile.daily_commute?.days_per_week ?? 5);
      setCommuteWindow(familyProfile.daily_commute?.time_window || 'morning_peak');
      setOutdoorHabits(familyProfile.outdoor_activity_habits || []);
      setHasPurifier(Boolean(familyProfile.indoor_air_purifier?.available));
      setPurifierCount(familyProfile.indoor_air_purifier?.purifier_count || 0);
      setHasKitchenExhaust(Boolean(familyProfile.indoor_air_purifier?.has_kitchen_exhaust ?? true));
      setSustainabilityPrefs(familyProfile.sustainability_preferences || []);
    }
    if (preferences) {
      setTempUnit(preferences.temperature_unit || 'celsius');
      setAqiThreshold(preferences.aqi_alert_threshold ?? 101);
      setNotificationsEnabled(Boolean(preferences.notifications_enabled));
      setDailySummaryOptIn(Boolean(preferences.daily_summary_opt_in));
      setPrivacyMinimalMode(Boolean(preferences.privacy_minimal_mode));
    }
  }, [user, familyProfile, preferences]);

  const handleSaveAccount = async (e) => {
    e.preventDefault();
    setAccountStatus(null);
    setAccountSaving(true);
    try {
      await updateAccount({
        full_name: fullName.trim() || user?.full_name,
        active_location: buildLocationObject(locationName),
      });
      setAccountStatus({ type: 'success', text: 'Account profile saved.' });
    } catch (err) {
      setAccountStatus({
        type: 'error',
        text: err?.message || 'Unable to save account changes.',
      });
    } finally {
      setAccountSaving(false);
    }
  };

  const handleSaveFamily = async (e) => {
    e.preventDefault();
    setFamilyStatus(null);
    setFamilySaving(true);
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
      setFamilyStatus({ type: 'success', text: 'Family profile saved.' });
    } catch (err) {
      setFamilyStatus({
        type: 'error',
        text: err?.message || 'Unable to save family profile.',
      });
    } finally {
      setFamilySaving(false);
    }
  };

  const handleSavePreferences = async (e) => {
    e.preventDefault();
    setPrefStatus(null);
    setPrefSaving(true);
    try {
      await saveUserPreferences({
        temperature_unit: tempUnit,
        aqi_standard: 'US_EPA',
        aqi_alert_threshold: Number(aqiThreshold) || 101,
        notifications_enabled: notificationsEnabled,
        daily_summary_opt_in: dailySummaryOptIn,
        privacy_minimal_mode: privacyMinimalMode,
      });
      setPrefStatus({ type: 'success', text: 'Preferences saved.' });
    } catch (err) {
      setPrefStatus({
        type: 'error',
        text: err?.message || 'Unable to save preferences.',
      });
    } finally {
      setPrefSaving(false);
    }
  };

  const handleLogout = async () => {
    await logout();
    navigate('/login');
  };

  return (
    <AppShell title="Profile & Settings">
      <div className="grid grid-cols-1 xl:grid-cols-12 gap-xl items-start">
        {/* Left Column: Account & Family Profile */}
        <div className="xl:col-span-7 flex flex-col gap-xl min-w-0">
          <Card className="flex flex-col gap-lg">
            <div className="flex items-center justify-between gap-sm flex-wrap">
              <div>
                <h2 className="font-headline text-headline-sm text-on-surface">Account Profile</h2>
                <p className="font-body text-body-sm text-on-surface-variant">
                  Signed in as <span className="font-mono">{user?.email}</span>
                </p>
              </div>
              <Button variant="secondary" size="sm" onClick={handleLogout}>
                <LogOut className="w-4 h-4" aria-hidden="true" />
                <span>Sign Out</span>
              </Button>
            </div>

            <form onSubmit={handleSaveAccount} className="flex flex-col gap-md">
              <InputField
                label="Display name"
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
              />
              <InputField
                label="Primary location"
                value={locationName}
                onChange={(e) => setLocationName(e.target.value)}
              />
              <div className="flex flex-wrap items-center gap-md">
                <Button type="submit" variant="primary" disabled={accountSaving}>
                  {accountSaving ? 'Saving...' : 'Save Account'}
                </Button>
                {accountStatus ? (
                  <span
                    role={accountStatus.type === 'error' ? 'alert' : 'status'}
                    aria-live="polite"
                    className={`font-body text-body-sm ${
                      accountStatus.type === 'error' ? 'text-critical-red' : 'text-secondary'
                    }`}
                  >
                    {accountStatus.text}
                  </span>
                ) : null}
              </div>
            </form>
          </Card>

          <Card className="flex flex-col gap-lg">
            <div className="flex items-center justify-between gap-sm flex-wrap">
              <div>
                <h2 className="font-headline text-headline-sm text-on-surface">
                  Family &amp; Lifestyle Profile
                </h2>
                <p className="font-body text-body-sm text-on-surface-variant">
                  Drives personalized air quality recommendations and commute comparisons.
                </p>
              </div>
              <Button to="/onboarding" variant="soft" size="sm">
                Launch Guided Wizard
              </Button>
            </div>

            <form onSubmit={handleSaveFamily} className="flex flex-col gap-lg">
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-md">
                <InputField
                  label="Family size"
                  type="number"
                  min={1}
                  max={20}
                  value={familySize}
                  onChange={(e) => setFamilySize(e.target.value)}
                />
                <label className="flex flex-col gap-xs">
                  <span className="font-label text-label-md text-on-surface">Home type</span>
                  <select
                    value={homeType}
                    onChange={(e) => setHomeType(e.target.value)}
                    className="min-h-[44px] px-md py-sm rounded bg-surface border border-outline-variant text-body-md text-on-surface"
                  >
                    {HOME_TYPE_OPTIONS.map((opt) => (
                      <option key={opt.value} value={opt.value}>
                        {opt.label}
                      </option>
                    ))}
                  </select>
                </label>
              </div>

              <div className="flex flex-col gap-xs">
                <span className="font-label text-label-md text-on-surface">
                  Age &amp; sensitivity groups
                </span>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-xs">
                  {AGE_GROUP_OPTIONS.map((option) => {
                    const selected = ageGroups.includes(option.value);
                    return (
                      <button
                        key={option.value}
                        type="button"
                        onClick={() => setAgeGroups((prev) => toggleSelection(prev, option.value))}
                        className={[
                          'min-h-[44px] px-md py-xs rounded-md border text-left flex items-center justify-between gap-sm',
                          selected
                            ? 'bg-primary-container border-secondary text-primary font-semibold'
                            : 'bg-surface border-outline-variant text-on-surface',
                        ].join(' ')}
                      >
                        <span className="font-body text-body-sm">{option.label}</span>
                        {selected ? <Check className="w-4 h-4 text-secondary shrink-0" /> : null}
                      </button>
                    );
                  })}
                </div>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-md">
                <label className="flex flex-col gap-xs">
                  <span className="font-label text-label-md text-on-surface">Work / study routine</span>
                  <select
                    value={workStudyRoutine}
                    onChange={(e) => setWorkStudyRoutine(e.target.value)}
                    className="min-h-[44px] px-md py-sm rounded bg-surface border border-outline-variant text-body-md text-on-surface"
                  >
                    {WORK_STUDY_ROUTINE_OPTIONS.map((opt) => (
                      <option key={opt.value} value={opt.value}>
                        {opt.label}
                      </option>
                    ))}
                  </select>
                </label>

                <label className="flex flex-col gap-xs">
                  <span className="font-label text-label-md text-on-surface">
                    Transportation preference
                  </span>
                  <select
                    value={transportPreference}
                    onChange={(e) => setTransportPreference(e.target.value)}
                    className="min-h-[44px] px-md py-sm rounded bg-surface border border-outline-variant text-body-md text-on-surface"
                  >
                    {TRANSPORT_OPTIONS.map((opt) => (
                      <option key={opt.value} value={opt.value}>
                        {opt.label}
                      </option>
                    ))}
                  </select>
                </label>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-3 gap-md">
                <InputField
                  label="Commute km/day"
                  type="number"
                  min={0}
                  max={200}
                  step="0.5"
                  value={commuteDistance}
                  onChange={(e) => setCommuteDistance(e.target.value)}
                />
                <InputField
                  label="Days / week"
                  type="number"
                  min={0}
                  max={7}
                  value={commuteDays}
                  onChange={(e) => setCommuteDays(e.target.value)}
                />
                <label className="flex flex-col gap-xs">
                  <span className="font-label text-label-md text-on-surface">Commute window</span>
                  <select
                    value={commuteWindow}
                    onChange={(e) => setCommuteWindow(e.target.value)}
                    className="min-h-[44px] px-md py-sm rounded bg-surface border border-outline-variant text-body-md text-on-surface"
                  >
                    {COMMUTE_WINDOW_OPTIONS.map((opt) => (
                      <option key={opt.value} value={opt.value}>
                        {opt.label}
                      </option>
                    ))}
                  </select>
                </label>
              </div>

              <div className="flex flex-col gap-sm">
                <label className="min-h-[44px] p-md rounded-md bg-surface border border-outline-variant flex items-center justify-between gap-md cursor-pointer">
                  <span className="font-body text-body-md text-on-surface">
                    HEPA air purifier available at home
                  </span>
                  <input
                    type="checkbox"
                    checked={hasPurifier}
                    onChange={(e) => setHasPurifier(e.target.checked)}
                    className="rounded text-secondary focus:ring-secondary"
                  />
                </label>
                {hasPurifier ? (
                  <InputField
                    label="Purifier count"
                    type="number"
                    min={1}
                    max={15}
                    value={purifierCount}
                    onChange={(e) => setPurifierCount(e.target.value)}
                  />
                ) : null}
                <label className="min-h-[44px] p-md rounded-md bg-surface border border-outline-variant flex items-center justify-between gap-md cursor-pointer">
                  <span className="font-body text-body-md text-on-surface">
                    Kitchen exhaust fan / chimney installed
                  </span>
                  <input
                    type="checkbox"
                    checked={hasKitchenExhaust}
                    onChange={(e) => setHasKitchenExhaust(e.target.checked)}
                    className="rounded text-secondary focus:ring-secondary"
                  />
                </label>
              </div>

              <div className="flex flex-col gap-xs">
                <span className="font-label text-label-md text-on-surface">Outdoor activity habits</span>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-xs">
                  {OUTDOOR_HABIT_OPTIONS.map((option) => {
                    const selected = outdoorHabits.includes(option.value);
                    return (
                      <button
                        key={option.value}
                        type="button"
                        onClick={() => setOutdoorHabits((prev) => toggleSelection(prev, option.value))}
                        className={[
                          'min-h-[44px] px-md py-xs rounded-md border text-left flex items-center justify-between gap-sm',
                          selected
                            ? 'bg-primary-container border-secondary text-primary font-semibold'
                            : 'bg-surface border-outline-variant text-on-surface',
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
                <span className="font-label text-label-md text-on-surface">
                  Sustainability preferences
                </span>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-xs">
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
                          'min-h-[44px] px-md py-xs rounded-md border text-left flex items-center justify-between gap-sm',
                          selected
                            ? 'bg-primary-container border-secondary text-primary font-semibold'
                            : 'bg-surface border-outline-variant text-on-surface',
                        ].join(' ')}
                      >
                        <span className="font-body text-body-sm">{option.label}</span>
                        {selected ? <Check className="w-4 h-4 text-secondary shrink-0" /> : null}
                      </button>
                    );
                  })}
                </div>
              </div>

              <div className="flex flex-wrap items-center gap-md">
                <Button type="submit" variant="primary" disabled={familySaving}>
                  {familySaving ? 'Saving family profile...' : 'Save Family Profile'}
                </Button>
                {familyStatus ? (
                  <span
                    role={familyStatus.type === 'error' ? 'alert' : 'status'}
                    aria-live="polite"
                    className={`font-body text-body-sm ${
                      familyStatus.type === 'error' ? 'text-critical-red' : 'text-secondary'
                    }`}
                  >
                    {familyStatus.text}
                  </span>
                ) : null}
              </div>
            </form>
          </Card>
        </div>

        {/* Right Column: User Preferences & Diagnostics */}
        <div className="xl:col-span-5 flex flex-col gap-xl min-w-0">
          <Card className="flex flex-col gap-lg">
            <div>
              <h2 className="font-headline text-headline-sm text-on-surface">App Preferences</h2>
              <p className="font-body text-body-sm text-on-surface-variant">
                Customize display units, alert thresholds, and privacy settings.
              </p>
            </div>

            <form onSubmit={handleSavePreferences} className="flex flex-col gap-md">
              <label className="flex flex-col gap-xs">
                <span className="font-label text-label-md text-on-surface">Temperature unit</span>
                <select
                  value={tempUnit}
                  onChange={(e) => setTempUnit(e.target.value)}
                  className="min-h-[44px] px-md py-sm rounded bg-surface border border-outline-variant text-body-md text-on-surface"
                >
                  <option value="celsius">Celsius (°C)</option>
                  <option value="fahrenheit">Fahrenheit (°F)</option>
                </select>
              </label>

              <label className="flex flex-col gap-xs">
                <span className="font-label text-label-md text-on-surface">
                  AQI advisory alert threshold (US EPA)
                </span>
                <select
                  value={aqiThreshold}
                  onChange={(e) => setAqiThreshold(Number(e.target.value))}
                  className="min-h-[44px] px-md py-sm rounded bg-surface border border-outline-variant text-body-md text-on-surface"
                >
                  <option value={101}>101+ (Unhealthy for Sensitive Groups)</option>
                  <option value={151}>151+ (Unhealthy)</option>
                  <option value={201}>201+ (Very Unhealthy)</option>
                </select>
              </label>

              <label className="min-h-[44px] p-md rounded-md bg-surface border border-outline-variant flex items-center justify-between gap-md cursor-pointer">
                <div className="flex flex-col">
                  <span className="font-title text-title-md text-on-surface">In-App Advisories</span>
                  <span className="font-body text-body-sm text-on-surface-variant">
                    Show warnings when AQI crosses your threshold
                  </span>
                </div>
                <input
                  type="checkbox"
                  checked={notificationsEnabled}
                  onChange={(e) => setNotificationsEnabled(e.target.checked)}
                  className="rounded text-secondary focus:ring-secondary"
                />
              </label>

              <label className="min-h-[44px] p-md rounded-md bg-surface border border-outline-variant flex items-center justify-between gap-md cursor-pointer">
                <div className="flex flex-col">
                  <span className="font-title text-title-md text-on-surface">
                    Data Minimization Mode
                  </span>
                  <span className="font-body text-body-sm text-on-surface-variant">
                    Strip personal identifiers before AI context synthesis
                  </span>
                </div>
                <input
                  type="checkbox"
                  checked={privacyMinimalMode}
                  onChange={(e) => setPrivacyMinimalMode(e.target.checked)}
                  className="rounded text-secondary focus:ring-secondary"
                />
              </label>

              <div className="flex flex-wrap items-center gap-md pt-xs">
                <Button type="submit" variant="emerald" disabled={prefSaving}>
                  {prefSaving ? 'Saving...' : 'Save Preferences'}
                </Button>
                {prefStatus ? (
                  <span
                    role={prefStatus.type === 'error' ? 'alert' : 'status'}
                    aria-live="polite"
                    className={`font-body text-body-sm ${
                      prefStatus.type === 'error' ? 'text-critical-red' : 'text-secondary'
                    }`}
                  >
                    {prefStatus.text}
                  </span>
                ) : null}
              </div>
            </form>
          </Card>

          <Card variant="ivory" className="flex flex-col gap-md">
            <div className="flex items-center justify-between gap-sm flex-wrap">
              <h2 className="font-title text-title-lg text-on-surface">Backend &amp; Atlas Diagnostics</h2>
              <BackendStatusPill showAction />
            </div>
            <div className="flex flex-col gap-xs font-mono text-mono-sm text-on-surface-variant">
              <span>API Version: {backendState.data?.version || '0.1.0'}</span>
              <span>AQI Standard: {backendState.meta?.aqi_standard || 'US EPA 40 CFR Part 58'}</span>
              <span>MongoDB Atlas: {backendState.data?.database?.status || 'Checking'}</span>
            </div>
          </Card>
        </div>
      </div>
    </AppShell>
  );
}
