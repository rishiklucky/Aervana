import {
  AlertTriangle,
  BookmarkCheck,
  Calculator,
  History,
  Info,
  Leaf,
  Loader2,
  ShieldCheck,
  Sparkles,
  Trash2,
  Zap,
} from 'lucide-react';
import { useCallback, useEffect, useMemo, useState } from 'react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import {
  calculateImpactSimulation,
  deleteSimulation,
  explainSimulation,
  fetchSimulationHistory,
  fetchSimulatorMethodology,
} from '../api/simulatorApi';
import Button from '../components/common/Button';
import Card from '../components/common/Card';
import StatusBadge from '../components/common/StatusBadge';
import AppShell from '../components/layout/AppShell';
import { useAuth } from '../context/AuthContext';

const ALL_MODES = [
  { value: 'petrol_car', label: 'Petrol vehicle' },
  { value: 'diesel_car', label: 'Diesel vehicle' },
  { value: 'carpool', label: 'Carpooling (2+ pax)' },
  { value: 'electric_vehicle', label: 'Electric vehicle' },
  { value: 'metro_transit', label: 'Public transportation' },
  { value: 'cycling', label: 'Cycling' },
  { value: 'walking', label: 'Walking' },
];

const VEHICLE_SIZES = [
  { value: 'compact', label: 'Compact (0.85× fuel/energy)' },
  { value: 'standard', label: 'Standard mid-size (1.00×)' },
  { value: 'large_suv', label: 'Large / SUV (1.25×)' },
];

const GRID_PROFILES = [
  { value: 'renewables_heavy', label: 'Renewables-heavy (0.10 kg/kWh)' },
  { value: 'mixed_average', label: 'Mixed utility grid (0.433 kg/kWh)' },
  { value: 'coal_heavy', label: 'Coal-heavy grid (0.71 kg/kWh)' },
];

const CHART_SHORT_LABELS = {
  petrol_car: 'Petrol',
  diesel_car: 'Diesel',
  carpool: 'Carpool',
  electric_vehicle: 'EV',
  metro_transit: 'Transit',
  cycling: 'Cycle',
  walking: 'Walk',
};

export default function ImpactSimulatorPage() {
  const { familyProfile } = useAuth();

  const [form, setForm] = useState({
    scenario_label: '',
    baseline_mode: 'petrol_car',
    alternative_mode: 'metro_transit',
    trip_distance_km: 9,
    trips_per_week: 10,
    baseline_passengers: 1,
    alternative_passengers: 1,
    vehicle_size: 'standard',
    grid_profile: 'mixed_average',
    electricity_kwh_saved_weekly: 10,
    plant_forward_meals_weekly: 2,
  });

  const [result, setResult] = useState(null);
  const [methodology, setMethodology] = useState(null);
  const [history, setHistory] = useState([]);
  const [aiResult, setAiResult] = useState(null);

  const [loadingInit, setLoadingInit] = useState(true);
  const [calculating, setCalculating] = useState(false);
  const [explaining, setExplaining] = useState(false);
  const [error, setError] = useState(null);

  // Sync defaults cleanly from user profile when available
  useEffect(() => {
    if (!familyProfile) return;
    const rawDailyDist = Number(familyProfile?.daily_commute?.distance_km || 18);
    const singleTripDist = Math.max(1, Math.min(150, Math.round(rawDailyDist / 2)));
    const weeklyTrips = Math.max(2, Math.min(28, Number(familyProfile?.daily_commute?.days_per_week || 5) * 2));
    const pref = familyProfile?.transportation_preference;
    const mappedBase = ALL_MODES.some((m) => m.value === pref) ? pref : 'petrol_car';
    const smartAlt = mappedBase === 'metro_transit' ? 'cycling' : 'metro_transit';

    setForm((prev) => ({
      ...prev,
      baseline_mode: mappedBase,
      alternative_mode: smartAlt,
      trip_distance_km: singleTripDist,
      trips_per_week: weeklyTrips,
    }));
  }, [familyProfile]);

  const runPreviewCalculation = useCallback(async (inputs, saveToHistory = false) => {
    setCalculating(true);
    setError(null);
    try {
      const payload = {
        ...inputs,
        scenario_label: inputs.scenario_label?.trim() || null,
        alternative_passengers:
          inputs.alternative_mode === 'carpool'
            ? Math.max(2, Number(inputs.alternative_passengers || 2))
            : Number(inputs.alternative_passengers || 1),
        save_to_history: saveToHistory,
      };
      const simRes = await calculateImpactSimulation(payload);
      setResult(simRes);
      setAiResult(
        simRes.ai_explanation
          ? {
              explanation: simRes.ai_explanation,
              ai_provider_status: simRes.ai_provider_status,
              ai_model: simRes.ai_model,
              practical_takeaways: [],
            }
          : null
      );
      if (saveToHistory) {
        const updatedHist = await fetchSimulationHistory(20).catch(() => null);
        if (Array.isArray(updatedHist)) setHistory(updatedHist);
      }
      return simRes;
    } catch (err) {
      setError(err?.message || 'Unable to compute environmental impact.');
      return null;
    } finally {
      setCalculating(false);
    }
  }, []);

  useEffect(() => {
    let active = true;
    setLoadingInit(true);
    Promise.all([
      fetchSimulatorMethodology().catch(() => null),
      fetchSimulationHistory(20).catch(() => []),
      calculateImpactSimulation({ ...form, scenario_label: null, save_to_history: false }).catch(
        () => null
      ),
    ])
      .then(([methData, histData, draftData]) => {
        if (!active) return;
        if (methData) setMethodology(methData);
        if (Array.isArray(histData)) setHistory(histData);
        if (draftData) setResult(draftData);
      })
      .finally(() => {
        if (active) setLoadingInit(false);
      });
    return () => {
      active = false;
    };
    // Run initial hydration once; subsequent updates come from user calculate/save actions
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const updateField = (key, value) => {
    setForm((prev) => {
      const next = { ...prev, [key]: value };
      if (key === 'alternative_mode' && value === 'carpool' && next.alternative_passengers < 2) {
        next.alternative_passengers = 2;
      }
      return next;
    });
  };

  const handleCalculatePreview = (e) => {
    e.preventDefault();
    runPreviewCalculation(form, true);
  };

  const handleExplainImpact = async () => {
    setExplaining(true);
    setError(null);
    try {
      let targetId = result?.saved ? result.id : null;
      if (!targetId) {
        const saved = await runPreviewCalculation(form, true);
        targetId = saved?.id || null;
      }
      if (!targetId) return;
      const expl = await explainSimulation(targetId);
      setAiResult(expl);
    } catch (err) {
      setError(err?.message || 'Could not generate grounded explanation.');
    } finally {
      setExplaining(false);
    }
  };

  const handleDeleteHistory = async (simId) => {
    setError(null);
    try {
      await deleteSimulation(simId);
      setHistory((prev) => prev.filter((item) => item.id !== simId));
    } catch (err) {
      setError(err?.message || 'Could not delete saved scenario.');
    }
  };

  const handleLoadHistoryItem = (entry) => {
    const nextForm = {
      ...form,
      scenario_label: entry.scenario_label,
      baseline_mode: ALL_MODES.some((m) => m.value === entry.baseline_mode)
        ? entry.baseline_mode
        : 'petrol_car',
      alternative_mode: ALL_MODES.some((m) => m.value === entry.alternative_mode)
        ? entry.alternative_mode
        : 'metro_transit',
      trip_distance_km: Number(entry.trip_distance_km || 10),
      trips_per_week: Number(entry.trips_per_week || 10),
    };
    setForm(nextForm);
    runPreviewCalculation(nextForm, false);
  };

  const modeChartData = useMemo(() => {
    return (result?.mode_comparisons || []).map((bar) => ({
      name: CHART_SHORT_LABELS[bar.mode] || bar.label,
      weeklyCo2: bar.weekly_co2_kg,
      fill:
        bar.mode === form.baseline_mode
          ? '#E57B43'
          : bar.mode === form.alternative_mode
            ? '#1E6F56'
            : '#8AB09E',
    }));
  }, [result?.mode_comparisons, form.baseline_mode, form.alternative_mode]);

  const breakdownChartData = useMemo(() => {
    if (!result) return [];
    return [
      { name: 'Commute', weeklyKg: result.commute_weekly_saved_kg, fill: '#123C32' },
      { name: 'Electricity', weeklyKg: result.electricity_weekly_saved_kg, fill: '#1E6F56' },
      { name: 'Diet Swap', weeklyKg: result.lifestyle_weekly_saved_kg, fill: '#8AB09E' },
    ];
  }, [result]);

  const boundaries = result?.scientific_boundaries;
  const assumptions = result?.assumptions || [];

  return (
    <AppShell title="Sustainable Lifestyle & Impact Simulator">
      {error && (
        <Card
          variant="ivory"
          role="alert"
          className="border-warning-orange/50 flex flex-col sm:flex-row sm:items-center justify-between gap-md"
        >
          <div className="flex items-start gap-sm">
            <AlertTriangle className="w-5 h-5 text-warning-orange shrink-0 mt-0.5" aria-hidden="true" />
            <div className="min-w-0">
              <p className="font-title text-title-md text-on-surface">Simulator validation notice</p>
              <p className="font-body text-body-sm text-on-surface-variant break-words">{error}</p>
            </div>
          </div>
          <Button variant="secondary" size="sm" onClick={() => setError(null)}>
            Dismiss
          </Button>
        </Card>
      )}

      <div className="grid grid-cols-1 xl:grid-cols-12 gap-xl items-start">
        {/* Interactive Comparison Form */}
        <Card as="form" onSubmit={handleCalculatePreview} className="xl:col-span-5 flex flex-col gap-md">
          <div className="flex items-center justify-between gap-sm flex-wrap">
            <div className="flex items-center gap-xs">
              <Calculator className="w-5 h-5 text-secondary shrink-0" aria-hidden="true" />
              <h2 className="font-title text-title-lg text-primary">Configure Scenario</h2>
            </div>
            <StatusBadge tone="good" label="Deterministic Engine" showIcon={false} />
          </div>

          <label className="flex flex-col gap-xs">
            <span className="font-label text-label-md text-on-surface">Scenario name (optional)</span>
            <input
              type="text"
              maxLength={80}
              value={form.scenario_label}
              onChange={(e) => updateField('scenario_label', e.target.value)}
              placeholder="e.g., Hybrid week + transit commute"
              className="min-h-[44px] px-md py-sm rounded bg-surface border border-outline-variant text-body-md text-on-surface focus:outline-none focus:border-secondary"
            />
          </label>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-md">
            <label className="flex flex-col gap-xs">
              <span className="font-label text-label-md text-on-surface">Current mode</span>
              <select
                value={form.baseline_mode}
                onChange={(e) => updateField('baseline_mode', e.target.value)}
                className="min-h-[44px] px-md py-sm rounded bg-surface border border-outline-variant text-body-md text-on-surface focus:outline-none focus:border-secondary"
              >
                {ALL_MODES.map((m) => (
                  <option key={m.value} value={m.value}>
                    {m.label}
                  </option>
                ))}
              </select>
            </label>

            <label className="flex flex-col gap-xs">
              <span className="font-label text-label-md text-on-surface">Alternative mode</span>
              <select
                value={form.alternative_mode}
                onChange={(e) => updateField('alternative_mode', e.target.value)}
                className="min-h-[44px] px-md py-sm rounded bg-surface border border-outline-variant text-body-md text-on-surface focus:outline-none focus:border-secondary"
              >
                {ALL_MODES.map((m) => (
                  <option key={m.value} value={m.value}>
                    {m.label}
                  </option>
                ))}
              </select>
            </label>
          </div>

          <label className="flex flex-col gap-xs">
            <div className="flex justify-between gap-sm">
              <span className="font-label text-label-md text-on-surface">One-way trip distance</span>
              <span className="font-mono text-body-sm text-primary tabular-nums">
                {form.trip_distance_km} km
              </span>
            </div>
            <input
              type="range"
              min={1}
              max={100}
              step={0.5}
              value={form.trip_distance_km}
              onChange={(e) => updateField('trip_distance_km', parseFloat(e.target.value))}
              className="w-full accent-secondary min-h-[44px] lg:min-h-[36px]"
            />
          </label>

          <label className="flex flex-col gap-xs">
            <div className="flex justify-between gap-sm">
              <span className="font-label text-label-md text-on-surface">Number of trips / week</span>
              <span className="font-mono text-body-sm text-primary tabular-nums">
                {form.trips_per_week} trips
              </span>
            </div>
            <input
              type="range"
              min={1}
              max={30}
              value={form.trips_per_week}
              onChange={(e) => updateField('trips_per_week', parseInt(e.target.value, 10))}
              className="w-full accent-secondary min-h-[44px] lg:min-h-[36px]"
            />
          </label>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-md">
            <label className="flex flex-col gap-xs">
              <span className="font-label text-label-md text-on-surface">Baseline passengers</span>
              <input
                type="number"
                min={1}
                max={6}
                value={form.baseline_passengers}
                onChange={(e) =>
                  updateField('baseline_passengers', Math.max(1, Math.min(6, parseInt(e.target.value || '1', 10))))
                }
                className="min-h-[44px] px-md py-sm rounded bg-surface border border-outline-variant text-body-md text-on-surface"
              />
            </label>
            <label className="flex flex-col gap-xs">
              <span className="font-label text-label-md text-on-surface">
                {form.alternative_mode === 'carpool' ? 'Carpool passengers (2+)' : 'Alternative passengers'}
              </span>
              <input
                type="number"
                min={form.alternative_mode === 'carpool' ? 2 : 1}
                max={6}
                value={form.alternative_passengers}
                onChange={(e) =>
                  updateField(
                    'alternative_passengers',
                    Math.max(1, Math.min(6, parseInt(e.target.value || '1', 10)))
                  )
                }
                className="min-h-[44px] px-md py-sm rounded bg-surface border border-outline-variant text-body-md text-on-surface"
              />
            </label>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-md">
            <label className="flex flex-col gap-xs">
              <span className="font-label text-label-md text-on-surface">Vehicle size</span>
              <select
                value={form.vehicle_size}
                onChange={(e) => updateField('vehicle_size', e.target.value)}
                className="min-h-[44px] px-md py-sm rounded bg-surface border border-outline-variant text-body-sm text-on-surface"
              >
                {VEHICLE_SIZES.map((s) => (
                  <option key={s.value} value={s.value}>
                    {s.label}
                  </option>
                ))}
              </select>
            </label>
            <label className="flex flex-col gap-xs">
              <span className="font-label text-label-md text-on-surface">Electricity grid mix</span>
              <select
                value={form.grid_profile}
                onChange={(e) => updateField('grid_profile', e.target.value)}
                className="min-h-[44px] px-md py-sm rounded bg-surface border border-outline-variant text-body-sm text-on-surface"
              >
                {GRID_PROFILES.map((g) => (
                  <option key={g.value} value={g.value}>
                    {g.label}
                  </option>
                ))}
              </select>
            </label>
          </div>

          {/* Electricity & Additional Sustainable Actions */}
          <div className="border-t border-outline-variant pt-md space-y-md">
            <div className="flex items-center gap-xs text-primary">
              <Zap className="w-4 h-4 text-secondary shrink-0" aria-hidden="true" />
              <span className="font-title text-title-md">Home Electricity & Lifestyle</span>
            </div>

            <label className="flex flex-col gap-xs">
              <div className="flex justify-between gap-sm">
                <span className="font-label text-label-md text-on-surface">
                  Electricity conserved / week
                </span>
                <span className="font-mono text-body-sm text-primary tabular-nums">
                  {form.electricity_kwh_saved_weekly} kWh
                </span>
              </div>
              <input
                type="range"
                min={0}
                max={100}
                value={form.electricity_kwh_saved_weekly}
                onChange={(e) => updateField('electricity_kwh_saved_weekly', parseFloat(e.target.value))}
                className="w-full accent-secondary min-h-[44px] lg:min-h-[36px]"
              />
            </label>

            <div className="flex flex-wrap gap-xs">
              <button
                type="button"
                onClick={() => updateField('electricity_kwh_saved_weekly', 14)}
                className="min-h-[44px] lg:min-h-[36px] rounded-full border border-outline-variant bg-surface px-md py-xs font-label text-label-sm text-on-surface-variant hover:border-secondary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-secondary"
              >
                AC +2°C (~14 kWh/wk)
              </button>
              <button
                type="button"
                onClick={() => updateField('electricity_kwh_saved_weekly', 5)}
                className="min-h-[44px] lg:min-h-[36px] rounded-full border border-outline-variant bg-surface px-md py-xs font-label text-label-sm text-on-surface-variant hover:border-secondary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-secondary"
              >
                Standby strips (~5 kWh/wk)
              </button>
            </div>

            <label className="flex flex-col gap-xs">
              <div className="flex justify-between gap-sm">
                <span className="font-label text-label-md text-on-surface">
                  Plant-forward meal swaps / week
                </span>
                <span className="font-mono text-body-sm text-primary tabular-nums">
                  {form.plant_forward_meals_weekly} meals
                </span>
              </div>
              <input
                type="range"
                min={0}
                max={14}
                value={form.plant_forward_meals_weekly}
                onChange={(e) => updateField('plant_forward_meals_weekly', parseInt(e.target.value, 10))}
                className="w-full accent-secondary min-h-[44px] lg:min-h-[36px]"
              />
            </label>
          </div>

          <div className="flex flex-wrap items-center gap-sm pt-xs">
            <Button type="submit" variant="primary" disabled={calculating} className="flex-1 min-h-[44px]">
              <BookmarkCheck className="w-4 h-4 shrink-0" aria-hidden="true" />
              <span>{calculating ? 'Calculating...' : 'Calculate & Save Scenario'}</span>
            </Button>
          </div>
        </Card>

        {/* Scenario Results, Charts & Scientific Methodology */}
        <div className="xl:col-span-7 flex flex-col gap-xl min-w-0">
          <Card variant="elevated" className="flex flex-col gap-lg">
            <div className="flex items-center justify-between flex-wrap gap-sm">
              <div className="min-w-0">
                <h2 className="font-headline text-headline-sm text-primary break-words">
                  {result?.scenario_label || 'Estimated Lifestyle Impact'}
                </h2>
                <p className="font-body text-body-sm text-on-surface-variant">
                  {result
                    ? `Commute per trip: ${result.commute_per_trip_base_kg} -> ${result.commute_per_trip_alt_kg} kg CO₂e · ${result.weekly_distance_km} km/wk`
                    : loadingInit
                      ? 'Loading deterministic simulation...'
                      : 'Adjust controls and calculate impact.'}
                </p>
              </div>
              {result && (
                <StatusBadge
                  tone="good"
                  label={`${result.reduction_pct}% commute cut`}
                  showIcon={false}
                />
              )}
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-3 gap-md">
              <div className="p-lg rounded-lg bg-surface border border-outline-variant flex flex-col gap-xs">
                <span className="font-label text-label-md text-on-surface-variant">Weekly Avoided</span>
                <span className="font-headline text-headline-md text-primary tabular-nums">
                  {result ? `${result.total_weekly_saved_kg} kg` : '—'}
                </span>
                <span className="font-body text-body-sm text-on-surface-variant">
                  Commute + home + meals
                </span>
              </div>
              <div className="p-lg rounded-lg bg-surface border border-outline-variant flex flex-col gap-xs">
                <span className="font-label text-label-md text-on-surface-variant">Monthly Avoided</span>
                <span className="font-headline text-headline-md text-primary tabular-nums">
                  {result ? `${result.total_monthly_saved_kg} kg` : '—'}
                </span>
                <span className="font-body text-body-sm text-on-surface-variant">4.33 weeks/month</span>
              </div>
              <div className="p-lg rounded-lg bg-primary-container border border-tertiary flex flex-col gap-xs">
                <span className="font-label text-label-md text-primary">Yearly Avoided</span>
                <span className="font-headline text-headline-md text-primary tabular-nums">
                  {result ? `${result.total_yearly_saved_kg} kg` : '—'}
                </span>
                <span className="font-body text-body-sm text-on-primary-container">52 weeks/year</span>
              </div>
            </div>

            {/* Responsive Charts Split */}
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-lg pt-xs">
              <div className="flex flex-col gap-xs min-w-0">
                <h3 className="font-title text-title-md text-primary">
                  Weekly Commute CO₂e Across Modes (kg)
                </h3>
                <div className="w-full h-56 min-w-0">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={modeChartData} margin={{ top: 8, right: 8, left: 0, bottom: 8 }}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#E6EAE6" vertical={false} />
                      <XAxis dataKey="name" tick={{ fontSize: 11, fill: '#47524E' }} />
                      <YAxis tick={{ fontSize: 11, fill: '#47524E' }} width={36} />
                      <Tooltip />
                      <Bar dataKey="weeklyCo2" name="Weekly kg CO₂e" radius={[6, 6, 0, 0]}>
                        {modeChartData.map((entry, idx) => (
                          <Cell key={`mode-${idx}`} fill={entry.fill} />
                        ))}
                      </Bar>
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </div>

              <div className="flex flex-col gap-xs min-w-0">
                <h3 className="font-title text-title-md text-primary">
                  Weekly Avoided Breakdown (kg CO₂e)
                </h3>
                <div className="w-full h-56 min-w-0">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={breakdownChartData} margin={{ top: 8, right: 8, left: 0, bottom: 8 }}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#E6EAE6" vertical={false} />
                      <XAxis dataKey="name" tick={{ fontSize: 11, fill: '#47524E' }} />
                      <YAxis tick={{ fontSize: 11, fill: '#47524E' }} width={36} />
                      <Tooltip />
                      <Bar dataKey="weeklyKg" name="Saved kg CO₂e/wk" radius={[6, 6, 0, 0]}>
                        {breakdownChartData.map((entry, idx) => (
                          <Cell key={`brk-${idx}`} fill={entry.fill} />
                        ))}
                      </Bar>
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </div>
            </div>

            {/* AI Explanation Section (Grounded Only in Backend Numbers) */}
            <div className="border-t border-outline-variant pt-md space-y-sm">
              <div className="flex items-center justify-between gap-sm flex-wrap">
                <div className="flex items-center gap-xs text-primary">
                  <Sparkles className="w-4 h-4 text-secondary shrink-0" aria-hidden="true" />
                  <span className="font-title text-title-md">Impact Summary & Takeaways</span>
                </div>
                <Button
                  type="button"
                  variant="secondary"
                  size="sm"
                  disabled={explaining || calculating}
                  onClick={handleExplainImpact}
                >
                  {explaining ? (
                    <>
                      <Loader2 className="w-4 h-4 animate-spin shrink-0" aria-hidden="true" />
                      <span>Explaining...</span>
                    </>
                  ) : (
                    <>
                      <Sparkles className="w-4 h-4 shrink-0" aria-hidden="true" />
                      <span>Explain Calculated Impact</span>
                    </>
                  )}
                </Button>
              </div>

              {aiResult && (
                <div className="rounded-lg border border-tertiary/50 bg-surface p-md space-y-xs">
                  <div className="flex items-center justify-between gap-xs flex-wrap">
                    <span className="font-label text-label-sm text-secondary">
                      {aiResult.ai_provider_status === 'gemini_validated'
                        ? `Gemini Narrative${aiResult.ai_model ? ` · ${aiResult.ai_model}` : ''}`
                        : 'Deterministic Explanation (Backend Grounded)'}
                    </span>
                  </div>
                  <p className="font-body text-body-sm text-on-surface break-words">
                    {aiResult.explanation}
                  </p>
                  {aiResult.practical_takeaways?.length > 0 && (
                    <ul className="list-disc pl-lg font-body text-body-sm text-on-surface-variant space-y-xs pt-xs">
                      {aiResult.practical_takeaways.map((tk, idx) => (
                        <li key={idx} className="break-words">
                          {tk}
                        </li>
                      ))}
                    </ul>
                  )}
                </div>
              )}
            </div>
          </Card>

          {/* Scientific Boundaries (Explicit Separation Rule) */}
          {boundaries && (
            <Card className="space-y-md">
              <div className="flex items-center gap-sm">
                <ShieldCheck className="w-5 h-5 text-secondary shrink-0" aria-hidden="true" />
                <h2 className="font-title text-title-lg text-primary">
                  Scientific Impact Boundaries
                </h2>
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-md">
                <div className="rounded-lg border border-outline-variant bg-surface p-md space-y-xs">
                  <span className="font-label text-label-md text-secondary">Carbon Footprint (CO₂e)</span>
                  <p className="font-body text-body-sm text-on-surface-variant break-words">
                    {boundaries.carbon_emissions}
                  </p>
                </div>
                <div className="rounded-lg border border-outline-variant bg-surface p-md space-y-xs">
                  <span className="font-label text-label-md text-primary">Local Pollutants (NOx & PM)</span>
                  <p className="font-body text-body-sm text-on-surface-variant break-words">
                    {boundaries.local_pollutants}
                  </p>
                </div>
                <div className="rounded-lg border border-outline-variant bg-surface p-md space-y-xs">
                  <span className="font-label text-label-md text-primary">Personal Exposure (µg/m³)</span>
                  <p className="font-body text-body-sm text-on-surface-variant break-words">
                    {boundaries.personal_exposure}
                  </p>
                </div>
                <div className="rounded-lg border border-warning-orange/40 bg-surface p-md space-y-xs">
                  <span className="font-label text-label-md text-on-surface">Ambient Neighborhood AQI</span>
                  <p className="font-body text-body-sm text-on-surface-variant break-words">
                    {boundaries.ambient_aqi}
                  </p>
                </div>
              </div>
            </Card>
          )}

          {/* Documented Assumptions & Methodology */}
          <Card className="space-y-md">
            <div className="flex items-center gap-sm">
              <Info className="w-5 h-5 text-secondary shrink-0" aria-hidden="true" />
              <h2 className="font-title text-title-lg text-primary">Assumptions & Methodology</h2>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-sm">
              {assumptions.map((item) => (
                <div
                  key={item.name}
                  className="rounded-md border border-outline-variant bg-surface p-md space-y-xs min-w-0"
                >
                  <div className="flex items-center justify-between gap-xs flex-wrap">
                    <span className="font-title text-title-md text-primary break-words">
                      {item.name}
                    </span>
                    <span className="font-mono text-body-sm text-secondary font-semibold">
                      {item.value} {item.unit}
                    </span>
                  </div>
                  <p className="font-body text-body-sm text-on-surface-variant break-words">
                    {item.notes}
                  </p>
                  <p className="font-label text-label-sm text-on-surface-variant break-words">
                    Source: {item.source}
                  </p>
                </div>
              ))}
            </div>

            {methodology?.formulas?.length > 0 && (
              <div className="rounded-md border border-outline-variant bg-surface p-md space-y-xs">
                <p className="font-label text-label-sm uppercase tracking-wider text-on-surface-variant">
                  Calculation Formulas
                </p>
                <ul className="space-y-xs font-mono text-body-sm text-on-surface-variant">
                  {methodology.formulas.map((f, idx) => (
                    <li key={idx} className="break-words">
                      {f}
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </Card>

          {/* Saved Historical Scenarios */}
          <Card className="space-y-md">
            <div className="flex items-center justify-between gap-sm flex-wrap">
              <div className="flex items-center gap-sm">
                <History className="w-5 h-5 text-secondary shrink-0" aria-hidden="true" />
                <h2 className="font-title text-title-lg text-primary">Historical Comparisons</h2>
              </div>
              <span className="font-body text-body-sm text-on-surface-variant">
                {history.length} saved scenario(s)
              </span>
            </div>

            {history.length === 0 ? (
              <p className="font-body text-body-sm text-on-surface-variant">
                Click &quot;Calculate &amp; Save Scenario&quot; above to compare alternatives over time.
              </p>
            ) : (
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-sm">
                {history.map((entry) => (
                  <div
                    key={entry.id}
                    className="rounded-lg border border-outline-variant bg-surface p-md flex flex-col gap-xs min-w-0"
                  >
                    <div className="flex items-start justify-between gap-xs">
                      <span className="font-title text-title-md text-primary break-words">
                        {entry.scenario_label}
                      </span>
                      <button
                        type="button"
                        onClick={() => handleDeleteHistory(entry.id)}
                        aria-label={`Delete scenario ${entry.scenario_label}`}
                        className="min-h-[44px] min-w-[44px] lg:min-h-[36px] lg:min-w-[36px] flex items-center justify-center rounded text-on-surface-variant hover:text-critical-red focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-secondary shrink-0"
                      >
                        <Trash2 className="w-4 h-4" />
                      </button>
                    </div>
                    <p className="font-body text-body-sm text-secondary flex items-center gap-xs">
                      <Leaf className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />
                      <span>
                        {entry.total_weekly_saved_kg} kg/wk · {entry.total_yearly_saved_kg} kg/yr (
                        {entry.reduction_pct}% cut)
                      </span>
                    </p>
                    <div className="pt-xs">
                      <Button
                        type="button"
                        variant="ghost"
                        size="sm"
                        onClick={() => handleLoadHistoryItem(entry)}
                      >
                        Load into simulator
                      </Button>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </Card>
        </div>
      </div>
    </AppShell>
  );
}
