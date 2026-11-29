import { BookmarkCheck, Calculator, Zap } from 'lucide-react';
import Button from '../common/Button';
import Card from '../common/Card';
import StatusBadge from '../common/StatusBadge';

/** Interactive scenario configuration panel for transport, energy, and meal swaps. */
export default function SimulatorFormPanel({
  form,
  allModes,
  vehicleSizes,
  gridProfiles,
  calculating,
  onUpdateField,
  onSubmit,
}) {
  return (
    <Card as="form" onSubmit={onSubmit} className="xl:col-span-5 flex flex-col gap-md">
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
          onChange={(e) => onUpdateField('scenario_label', e.target.value)}
          placeholder="e.g., Hybrid week + transit commute"
          className="min-h-[44px] px-md py-sm rounded bg-surface border border-outline-variant text-body-md text-on-surface focus:outline-none focus:border-secondary"
        />
      </label>

      <div className="grid grid-cols-1 sm:grid-cols-2 gap-md">
        <label className="flex flex-col gap-xs">
          <span className="font-label text-label-md text-on-surface">Current mode</span>
          <select
            value={form.baseline_mode}
            onChange={(e) => onUpdateField('baseline_mode', e.target.value)}
            className="min-h-[44px] px-md py-sm rounded bg-surface border border-outline-variant text-body-md text-on-surface focus:outline-none focus:border-secondary"
          >
            {allModes.map((m) => (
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
            onChange={(e) => onUpdateField('alternative_mode', e.target.value)}
            className="min-h-[44px] px-md py-sm rounded bg-surface border border-outline-variant text-body-md text-on-surface focus:outline-none focus:border-secondary"
          >
            {allModes.map((m) => (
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
          onChange={(e) => onUpdateField('trip_distance_km', parseFloat(e.target.value))}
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
          onChange={(e) => onUpdateField('trips_per_week', parseInt(e.target.value, 10))}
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
              onUpdateField('baseline_passengers', Math.max(1, Math.min(6, parseInt(e.target.value || '1', 10))))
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
              onUpdateField(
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
            onChange={(e) => onUpdateField('vehicle_size', e.target.value)}
            className="min-h-[44px] px-md py-sm rounded bg-surface border border-outline-variant text-body-sm text-on-surface"
          >
            {vehicleSizes.map((s) => (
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
            onChange={(e) => onUpdateField('grid_profile', e.target.value)}
            className="min-h-[44px] px-md py-sm rounded bg-surface border border-outline-variant text-body-sm text-on-surface"
          >
            {gridProfiles.map((g) => (
              <option key={g.value} value={g.value}>
                {g.label}
              </option>
            ))}
          </select>
        </label>
      </div>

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
            onChange={(e) => onUpdateField('electricity_kwh_saved_weekly', parseFloat(e.target.value))}
            className="w-full accent-secondary min-h-[44px] lg:min-h-[36px]"
          />
        </label>

        <div className="flex flex-wrap gap-xs">
          <button
            type="button"
            onClick={() => onUpdateField('electricity_kwh_saved_weekly', 14)}
            className="min-h-[44px] lg:min-h-[36px] rounded-full border border-outline-variant bg-surface px-md py-xs font-label text-label-sm text-on-surface-variant hover:border-secondary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-secondary"
          >
            AC +2°C (~14 kWh/wk)
          </button>
          <button
            type="button"
            onClick={() => onUpdateField('electricity_kwh_saved_weekly', 5)}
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
            onChange={(e) => onUpdateField('plant_forward_meals_weekly', parseInt(e.target.value, 10))}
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
  );
}
