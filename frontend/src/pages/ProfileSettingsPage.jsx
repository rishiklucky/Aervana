import { useState } from 'react';
import BackendStatusPill from '../components/common/BackendStatusPill';
import Button from '../components/common/Button';
import Card from '../components/common/Card';
import InputField from '../components/common/InputField';
import StatusBadge from '../components/common/StatusBadge';
import AppShell from '../components/layout/AppShell';
import { useAppSession } from '../context/AppSessionContext';

export default function ProfileSettingsPage() {
  const { profile, updateProfile, updateLocation, backendState } = useAppSession();
  const [nameInput, setNameInput] = useState(profile.fullName);
  const [locationInput, setLocationInput] = useState(profile.location.name);
  const [alertsEnabled, setAlertsEnabled] = useState(true);
  const [savedNote, setSavedNote] = useState('');

  const handleSave = (event) => {
    event.preventDefault();
    updateProfile({ fullName: nameInput.trim() || 'Rishik' });
    updateLocation(locationInput.trim() || 'South Delhi · Hauz Khas');
    setSavedNote('Preferences updated locally for this Phase 1 preview.');
  };

  return (
    <AppShell title="Profile & Settings">
      <div className="grid grid-cols-1 xl:grid-cols-12 gap-xl items-start">
        <Card className="xl:col-span-7 flex flex-col gap-lg">
          <div className="flex items-center justify-between gap-sm flex-wrap">
            <div>
              <h2 className="font-headline text-headline-sm text-on-surface">
                Account &amp; Household Preferences
              </h2>
              <p className="font-body text-body-sm text-on-surface-variant">
                Update your profile details, preferred neighborhood, and alert settings.
              </p>
            </div>
            <Button to="/onboarding" variant="secondary" size="sm">
              Edit Household Setup
            </Button>
          </div>

          <form onSubmit={handleSave} className="flex flex-col gap-md">
            <InputField
              label="Display name"
              value={nameInput}
              onChange={(e) => setNameInput(e.target.value)}
            />
            <InputField
              label="Active monitoring location"
              value={locationInput}
              onChange={(e) => setLocationInput(e.target.value)}
            />

            <label className="min-h-[44px] p-md rounded-md bg-surface border border-outline-variant flex items-center justify-between gap-md cursor-pointer">
              <div className="flex flex-col">
                <span className="font-title text-title-md text-on-surface">
                  AQI Threshold Advisories
                </span>
                <span className="font-body text-body-sm text-on-surface-variant">
                  Highlight high-particulate mornings and afternoon ventilation windows
                </span>
              </div>
              <input
                type="checkbox"
                checked={alertsEnabled}
                onChange={(e) => setAlertsEnabled(e.target.checked)}
                className="rounded text-secondary focus:ring-secondary"
              />
            </label>

            <div className="flex flex-wrap items-center gap-md pt-xs">
              <Button type="submit" variant="primary">
                Save Preferences
              </Button>
              {savedNote ? (
                <span className="font-body text-body-sm text-secondary">{savedNote}</span>
              ) : null}
            </div>
          </form>
        </Card>

        <div className="xl:col-span-5 flex flex-col gap-xl">
          <Card className="flex flex-col gap-md">
            <h2 className="font-title text-title-lg text-on-surface">Household Context Summary</h2>
            <div className="flex flex-col gap-xs text-body-sm text-on-surface-variant">
              <span>
                <strong className="text-on-surface">Members:</strong> {profile.householdSize}
              </span>
              <span>
                <strong className="text-on-surface">Commute:</strong> {profile.commuteMode}
              </span>
              <span>
                <strong className="text-on-surface">HEPA Purifier:</strong>{' '}
                {profile.hasHepaPurifier ? 'Available' : 'Not configured'}
              </span>
            </div>
            <div className="flex flex-wrap gap-xs">
              {profile.sensitivities.map((tag) => (
                <StatusBadge key={tag} tone="good" label={tag} showIcon={false} />
              ))}
            </div>
          </Card>

          <Card variant="ivory" className="flex flex-col gap-md">
            <div className="flex items-center justify-between gap-sm flex-wrap">
              <h2 className="font-title text-title-lg text-on-surface">Backend Diagnostics</h2>
              <BackendStatusPill showAction />
            </div>
            <div className="flex flex-col gap-xs font-mono text-mono-sm text-on-surface-variant">
              <span>Phase: {backendState.meta?.phase || 'Phase 1 UI Foundation'}</span>
              <span>
                AQI Standard: {backendState.meta?.aqi_standard || 'US EPA 40 CFR Part 58'}
              </span>
              <span>
                Database: {backendState.data?.database?.status || 'Checking / Offline'}
              </span>
            </div>
          </Card>
        </div>
      </div>
    </AppShell>
  );
}
