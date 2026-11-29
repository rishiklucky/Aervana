import { AlertTriangle } from 'lucide-react';
import { useCallback, useEffect, useMemo, useState } from 'react';
import {
  calculateImpactSimulation,
  deleteSimulation,
  explainSimulation,
  fetchSimulationHistory,
  fetchSimulatorMethodology,
} from '../api/simulatorApi';
import Button from '../components/common/Button';
import Card from '../components/common/Card';
import AppShell from '../components/layout/AppShell';
import SimulatorFormPanel from '../components/simulator/SimulatorFormPanel';
import SimulatorMethodologyAndHistory from '../components/simulator/SimulatorMethodologyAndHistory';
import SimulatorResultsCard from '../components/simulator/SimulatorResultsCard';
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
    const initialDraftPayload = {
      scenario_label: null,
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
      save_to_history: false,
    };
    Promise.all([
      fetchSimulatorMethodology().catch(() => null),
      fetchSimulationHistory(20).catch(() => []),
      calculateImpactSimulation(initialDraftPayload).catch(() => null),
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
        <SimulatorFormPanel
          form={form}
          allModes={ALL_MODES}
          vehicleSizes={VEHICLE_SIZES}
          gridProfiles={GRID_PROFILES}
          calculating={calculating}
          onUpdateField={updateField}
          onSubmit={handleCalculatePreview}
        />

        <div className="xl:col-span-7 flex flex-col gap-xl min-w-0">
          <SimulatorResultsCard
            result={result}
            loadingInit={loadingInit}
            modeChartData={modeChartData}
            breakdownChartData={breakdownChartData}
            aiResult={aiResult}
            explaining={explaining}
            calculating={calculating}
            onExplainImpact={handleExplainImpact}
          />

          <SimulatorMethodologyAndHistory
            boundaries={result?.scientific_boundaries}
            assumptions={result?.assumptions || []}
            methodology={methodology}
            history={history}
            onLoadHistory={handleLoadHistoryItem}
            onDeleteHistory={handleDeleteHistory}
          />
        </div>
      </div>
    </AppShell>
  );
}
