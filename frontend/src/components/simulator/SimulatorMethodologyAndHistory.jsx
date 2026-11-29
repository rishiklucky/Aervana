import { History, Info, Leaf, ShieldCheck, Trash2 } from 'lucide-react';
import Button from '../common/Button';
import Card from '../common/Card';

/** Displays scientific boundaries, emission factor methodology, and saved comparison history. */
export default function SimulatorMethodologyAndHistory({
  boundaries,
  assumptions,
  methodology,
  history,
  onLoadHistory,
  onDeleteHistory,
}) {
  return (
    <>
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
                <span className="font-title text-title-md text-primary break-words">{item.name}</span>
                <span className="font-mono text-body-sm text-secondary font-semibold">
                  {item.value} {item.unit}
                </span>
              </div>
              <p className="font-body text-body-sm text-on-surface-variant break-words">{item.notes}</p>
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
                    onClick={() => onDeleteHistory(entry.id)}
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
                  <Button type="button" variant="ghost" size="sm" onClick={() => onLoadHistory(entry)}>
                    Load into simulator
                  </Button>
                </div>
              </div>
            ))}
          </div>
        )}
      </Card>
    </>
  );
}
