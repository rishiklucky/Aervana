import { Loader2, Sparkles } from 'lucide-react';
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
import Button from '../common/Button';
import Card from '../common/Card';
import StatusBadge from '../common/StatusBadge';

/** Results card displaying CO2e avoidance KPIs, comparative charts, and grounded AI summary. */
export default function SimulatorResultsCard({
  result,
  loadingInit,
  modeChartData,
  breakdownChartData,
  aiResult,
  explaining,
  calculating,
  onExplainImpact,
}) {
  return (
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
          <StatusBadge tone="good" label={`${result.reduction_pct}% commute cut`} showIcon={false} />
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

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-lg pt-xs">
        <div className="flex flex-col gap-xs min-w-0">
          <h3 className="font-title text-title-md text-primary">
            Weekly Commute CO₂e Across Modes (kg)
          </h3>
          <figure className="w-full h-56 min-w-0 m-0" aria-label="Weekly commute CO2e across modes bar chart">
            <figcaption className="sr-only">
              {`Compares ${modeChartData.length} transport modes by weekly CO2e kilograms.`}
            </figcaption>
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
          </figure>
        </div>

        <div className="flex flex-col gap-xs min-w-0">
          <h3 className="font-title text-title-md text-primary">
            Weekly Avoided Breakdown (kg CO₂e)
          </h3>
          <figure className="w-full h-56 min-w-0 m-0" aria-label="Weekly avoided CO2e breakdown bar chart">
            <figcaption className="sr-only">
              {`Breakdown across commute, electricity, and diet swaps totaling ${result?.total_weekly_saved_kg ?? 0} kg per week.`}
            </figcaption>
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
          </figure>
        </div>
      </div>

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
            onClick={onExplainImpact}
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
          <div aria-live="polite" className="rounded-lg border border-tertiary/50 bg-surface p-md space-y-xs">
            <div className="flex items-center justify-between gap-xs flex-wrap">
              <span className="font-label text-label-sm text-secondary">
                {aiResult.ai_provider_status === 'gemini_validated'
                  ? `Gemini Narrative${aiResult.ai_model ? ` · ${aiResult.ai_model}` : ''}`
                  : 'Deterministic Explanation (Backend Grounded)'}
              </span>
            </div>
            <p className="font-body text-body-sm text-on-surface break-words">{aiResult.explanation}</p>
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
  );
}
