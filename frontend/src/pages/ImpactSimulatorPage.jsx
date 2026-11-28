import { useEffect, useState } from 'react';
import Card from '../components/common/Card';
import PlaceholderNotice from '../components/common/PlaceholderNotice';
import StatusBadge from '../components/common/StatusBadge';
import AppShell from '../components/layout/AppShell';
import { useAuth } from '../context/AuthContext';

const BASE_MODES = [
  { key: 'petrol_car', label: 'Petrol car (0.192 kg CO₂/km)', factor: 0.192 },
  { key: 'diesel_car', label: 'Diesel car (0.171 kg CO₂/km)', factor: 0.171 },
  { key: 'electric_vehicle', label: 'Electric vehicle (0.065 kg CO₂/km)', factor: 0.065 },
];

const ALT_MODES = [
  { key: 'metro_transit', label: 'Public transport / Metro (0.035 kg CO₂/km)', factor: 0.035 },
  { key: 'carpool', label: 'Carpooling (2 people · 0.096 kg CO₂/km)', factor: 0.096 },
  { key: 'electric_vehicle', label: 'Electric vehicle (0.065 kg CO₂/km)', factor: 0.065 },
  { key: 'bicycle_walk', label: 'Cycling or walking (0 kg CO₂/km)', factor: 0 },
];

export default function ImpactSimulatorPage() {
  const { familyProfile } = useAuth();
  const [baseFactor, setBaseFactor] = useState(0.192);
  const [altFactor, setAltFactor] = useState(0.035);
  const [distanceKm, setDistanceKm] = useState(18);
  const [daysPerWeek, setDaysPerWeek] = useState(5);

  useEffect(() => {
    if (familyProfile?.daily_commute) {
      const dist = Math.round(familyProfile.daily_commute.distance_km || 18);
      const days = familyProfile.daily_commute.days_per_week || 5;
      if (dist >= 2 && dist <= 60) setDistanceKm(dist);
      if (days >= 1 && days <= 7) setDaysPerWeek(days);
      const matchedBase = BASE_MODES.find((m) => m.key === familyProfile.transportation_preference);
      if (matchedBase) setBaseFactor(matchedBase.factor);
    }
  }, [familyProfile]);

  const weeklyBase = baseFactor * distanceKm * daysPerWeek;
  const weeklyAlt = altFactor * distanceKm * daysPerWeek;
  const weeklySaved = Math.max(0, weeklyBase - weeklyAlt);
  const monthlySaved = weeklySaved * 4.33;
  const yearlySaved = weeklySaved * 52;
  const baseYearly = weeklyBase * 52;
  const altYearly = weeklyAlt * 52;
  const altBarPct = weeklyBase > 0 ? Math.min(100, Math.round((weeklyAlt / weeklyBase) * 100)) : 0;

  return (
    <AppShell title="Environmental Impact Simulator">
      <PlaceholderNotice
        phaseLabel="Impact Persistence Next"
        title="Impact Simulator Preview"
        description="Initialized from your saved commute preferences using documented DEFRA / US EPA emission factors. Backend history persistence activates in a later phase."
      />

      <div className="grid grid-cols-1 xl:grid-cols-12 gap-xl items-start">
        {/* Controls Panel */}
        <Card className="xl:col-span-5 flex flex-col gap-lg">
          <div className="flex items-center justify-between gap-sm flex-wrap">
            <h2 className="font-title text-title-lg text-on-surface">Configure Your Commute</h2>
            <StatusBadge tone="good" label="Estimated Impact" showIcon={false} />
          </div>

          <label className="flex flex-col gap-xs">
            <span className="font-label text-label-md text-on-surface">Current transportation</span>
            <select
              value={baseFactor}
              onChange={(e) => setBaseFactor(parseFloat(e.target.value))}
              className="min-h-[44px] px-md py-sm rounded bg-surface border border-outline-variant text-body-md text-on-surface focus:outline-none focus:border-secondary"
            >
              {BASE_MODES.map((m) => (
                <option key={m.label} value={m.factor}>
                  {m.label}
                </option>
              ))}
            </select>
          </label>

          <label className="flex flex-col gap-xs">
            <span className="font-label text-label-md text-on-surface">Alternative transportation</span>
            <select
              value={altFactor}
              onChange={(e) => setAltFactor(parseFloat(e.target.value))}
              className="min-h-[44px] px-md py-sm rounded bg-surface border border-outline-variant text-body-md text-on-surface focus:outline-none focus:border-secondary"
            >
              {ALT_MODES.map((m) => (
                <option key={m.label} value={m.factor}>
                  {m.label}
                </option>
              ))}
            </select>
          </label>

          <label className="flex flex-col gap-xs">
            <div className="flex justify-between gap-sm">
              <span className="font-label text-label-md text-on-surface">
                Daily round-trip distance
              </span>
              <span className="font-mono text-mono-md text-primary tabular-nums">{distanceKm} km</span>
            </div>
            <input
              type="range"
              min={2}
              max={60}
              value={distanceKm}
              onChange={(e) => setDistanceKm(parseInt(e.target.value, 10))}
              className="w-full accent-secondary min-h-[36px]"
            />
          </label>

          <label className="flex flex-col gap-xs">
            <div className="flex justify-between gap-sm">
              <span className="font-label text-label-md text-on-surface">Travel days per week</span>
              <span className="font-mono text-mono-md text-primary tabular-nums">
                {daysPerWeek} {daysPerWeek === 1 ? 'day' : 'days'}
              </span>
            </div>
            <input
              type="range"
              min={1}
              max={7}
              value={daysPerWeek}
              onChange={(e) => setDaysPerWeek(parseInt(e.target.value, 10))}
              className="w-full accent-secondary min-h-[36px]"
            />
          </label>
        </Card>

        {/* Results */}
        <div className="xl:col-span-7 flex flex-col gap-xl min-w-0">
          <Card className="flex flex-col gap-lg">
            <div className="flex items-center justify-between flex-wrap gap-sm">
              <h2 className="font-title text-title-lg text-on-surface">Before &amp; After Comparison</h2>
              <span className="font-label text-label-sm text-secondary">Estimated CO₂ avoided</span>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-3 gap-md">
              <div className="p-lg rounded-lg bg-surface border border-outline-variant flex flex-col gap-xs">
                <span className="font-label text-label-md text-on-surface-variant">Weekly Avoided</span>
                <span className="font-headline text-headline-md text-primary tabular-nums">
                  {weeklySaved.toFixed(1)} kg
                </span>
              </div>
              <div className="p-lg rounded-lg bg-surface border border-outline-variant flex flex-col gap-xs">
                <span className="font-label text-label-md text-on-surface-variant">Monthly Avoided</span>
                <span className="font-headline text-headline-md text-primary tabular-nums">
                  {monthlySaved.toFixed(1)} kg
                </span>
              </div>
              <div className="p-lg rounded-lg bg-primary-container border border-tertiary flex flex-col gap-xs">
                <span className="font-label text-label-md text-primary">Yearly Avoided</span>
                <span className="font-headline text-headline-md text-primary tabular-nums">
                  {yearlySaved.toFixed(1)} kg
                </span>
              </div>
            </div>

            <div className="flex flex-col gap-md pt-sm">
              <div className="flex flex-col gap-xs">
                <div className="flex justify-between gap-sm text-body-sm">
                  <span>Baseline annual emissions</span>
                  <span className="font-mono tabular-nums">{baseYearly.toFixed(1)} kg CO₂</span>
                </div>
                <div className="w-full h-4 rounded-full bg-surface-container-low overflow-hidden">
                  <div className="w-full h-4 rounded-full bg-warning-orange" />
                </div>
              </div>

              <div className="flex flex-col gap-xs">
                <div className="flex justify-between gap-sm text-body-sm">
                  <span>Alternative annual emissions</span>
                  <span className="font-mono tabular-nums">{altYearly.toFixed(1)} kg CO₂</span>
                </div>
                <div className="w-full h-4 rounded-full bg-surface-container-low overflow-hidden">
                  <div
                    className="h-4 rounded-full bg-secondary transition-all duration-surface-enter"
                    style={{ width: `${altBarPct}%` }}
                  />
                </div>
              </div>
            </div>
          </Card>

          <Card as="article" className="flex flex-col gap-sm">
            <h3 className="font-title text-title-md text-on-surface">Assumptions &amp; Methodology</h3>
            <p className="font-body text-body-sm text-on-surface-variant">
              Figures represent estimated personal transport CO₂e savings using DEFRA / US EPA passenger averages:{' '}
              <code className="font-mono text-mono-sm">
                (Baseline factor − Alternative factor) × Daily distance × Days/week × 52 weeks
              </code>
              . Individual trips reduce personal carbon emissions and corridor exposure without directly altering ambient neighborhood AQI alone.
            </p>
          </Card>
        </div>
      </div>
    </AppShell>
  );
}
