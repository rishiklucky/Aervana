import { CheckCircle2, ClipboardList, History, Leaf } from 'lucide-react';
import Button from '../common/Button';
import Card from '../common/Card';
import StatusBadge from '../common/StatusBadge';

/** Activity check-in logger and historical daily action plan compliance panel. */
export default function CommunityHistorySection({
  categoryOptions,
  logForm,
  setLogForm,
  busyId,
  activityHistory,
  recHistory,
  honestyNote,
  onCreateLog,
}) {
  return (
    <div className="grid grid-cols-1 xl:grid-cols-12 gap-xl items-start">
      <Card className="xl:col-span-7 space-y-md min-w-0">
        <div className="flex items-center gap-sm">
          <ClipboardList className="w-5 h-5 text-secondary shrink-0" aria-hidden="true" />
          <h2 className="font-headline text-headline-sm text-primary">
            Sustainable Activity History
          </h2>
        </div>

        <form onSubmit={onCreateLog} className="flex flex-col sm:flex-row gap-sm">
          <input
            type="text"
            required
            maxLength={100}
            value={logForm.title}
            onChange={(e) => setLogForm((p) => ({ ...p, title: e.target.value }))}
            placeholder="Log custom eco-action (e.g., Walked to grocery)"
            aria-label="Activity check-in description"
            className="flex-1 min-h-[44px] px-md py-xs rounded bg-surface border border-outline-variant text-body-sm"
          />
          <select
            value={logForm.activity_type}
            onChange={(e) => setLogForm((p) => ({ ...p, activity_type: e.target.value }))}
            aria-label="Activity type"
            className="min-h-[44px] px-md py-xs rounded bg-surface border border-outline-variant text-body-sm"
          >
            {categoryOptions.map((c) => (
              <option key={c.value} value={c.value}>
                {c.label}
              </option>
            ))}
          </select>
          <Button type="submit" size="sm" disabled={busyId === 'log_create'}>
            Log Check-in
          </Button>
        </form>

        {activityHistory.length === 0 ? (
          <p className="font-body text-body-sm text-on-surface-variant">
            No logged sustainable check-ins yet. Join a challenge or log an activity above.
          </p>
        ) : (
          <div className="space-y-xs">
            {activityHistory.map((item) => (
              <div
                key={item.id}
                className="rounded-md border border-outline-variant bg-surface p-sm flex items-center justify-between gap-sm flex-wrap"
              >
                <div className="min-w-0">
                  <p className="font-title text-title-md text-primary break-words">{item.title}</p>
                  <p className="font-body text-body-sm text-on-surface-variant">{item.date}</p>
                </div>
                <span className="inline-flex items-center gap-xs font-mono text-body-sm text-secondary font-semibold shrink-0">
                  <Leaf className="w-3.5 h-3.5" aria-hidden="true" />
                  +{item.co2_saved_kg} kg CO₂e
                </span>
              </div>
            ))}
          </div>
        )}
      </Card>

      <Card className="xl:col-span-5 space-y-md min-w-0">
        <div className="flex items-center gap-sm">
          <History className="w-5 h-5 text-secondary shrink-0" aria-hidden="true" />
          <h2 className="font-headline text-headline-sm text-primary">Recommendation History</h2>
        </div>

        {recHistory.length === 0 ? (
          <p className="font-body text-body-sm text-on-surface-variant">
            Visit My Plan to generate and complete daily environmental actions.
          </p>
        ) : (
          <div className="space-y-xs">
            {recHistory.map((entry) => (
              <div
                key={entry.id}
                className="rounded-md border border-outline-variant bg-surface p-md space-y-xs"
              >
                <div className="flex items-center justify-between gap-sm">
                  <span className="font-title text-title-md text-primary">{entry.plan_date}</span>
                  <StatusBadge
                    tone={entry.completion_rate_pct >= 50 ? 'good' : 'info'}
                    label={`${entry.completed}/${entry.total} (${entry.completion_rate_pct}%)`}
                    showIcon={false}
                  />
                </div>
                <p className="font-body text-body-sm text-on-surface-variant truncate">
                  {entry.location_name}
                </p>
                <p className="font-body text-body-sm text-on-surface-variant">
                  {entry.aqi_value != null ? `AQI ${entry.aqi_value} · ${entry.aqi_category}` : entry.aqi_category}
                </p>
              </div>
            ))}
          </div>
        )}

        {honestyNote && (
          <p className="pt-sm border-t border-outline-variant font-body text-body-sm text-on-surface-variant flex items-start gap-xs">
            <CheckCircle2 className="w-4 h-4 text-secondary shrink-0 mt-0.5" aria-hidden="true" />
            <span>{honestyNote}</span>
          </p>
        )}
      </Card>
    </div>
  );
}
