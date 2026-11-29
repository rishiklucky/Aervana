import {
  Activity,
  AlertTriangle,
  ArrowRight,
  Compass,
  Droplets,
  ListChecks,
  RefreshCw,
  Sparkles,
  Thermometer,
  Wind,
} from 'lucide-react';
import { useEffect, useState } from 'react';
import {
  Bar,
  BarChart,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
} from 'recharts';
import { fetchTodayActionPlan, updateActionStatus } from '../api/actionPlanApi';
import Button from '../components/common/Button';
import Card from '../components/common/Card';
import MetricCard from '../components/common/MetricCard';
import StatusBadge from '../components/common/StatusBadge';
import AppShell from '../components/layout/AppShell';
import { useAuth } from '../context/AuthContext';
import { useEnvironment } from '../context/EnvironmentContext';
import {
  SEVERITY_HEX,
  formatFreshness,
  formatLocalTime,
  formatTemperature,
} from '../utils/environmentFormatters';
import { AGE_GROUP_OPTIONS, formatOptionLabel } from '../utils/profileOptions';

function getAqiColor(aqiVal) {
  if (aqiVal === null || aqiVal === undefined) return SEVERITY_HEX.info;
  if (aqiVal <= 50) return SEVERITY_HEX.good;
  if (aqiVal <= 100) return SEVERITY_HEX.moderate;
  if (aqiVal <= 150) return SEVERITY_HEX.sensitive;
  return SEVERITY_HEX.unhealthy;
}

const PRIORITY_TONE = {
  high: 'unhealthy',
  medium: 'moderate',
  low: 'good',
};

const SLOT_LABELS = {
  morning: 'Morning',
  afternoon: 'Afternoon',
  evening: 'Evening',
};

export default function OverviewPage() {
  const { user, familyProfile, preferences } = useAuth();
  const { snapshot, loading, error, refreshEnvironment } = useEnvironment();
  const [actionPlan, setActionPlan] = useState(null);
  const [planLoading, setPlanLoading] = useState(true);
  const [togglingId, setTogglingId] = useState(null);

  const displayName = user?.full_name?.split(' ')[0] || 'Friend';
  const activeLocationName = user?.active_location?.name || 'South Delhi · Hauz Khas';
  const tempUnitPref = preferences?.temperature_unit || 'celsius';

  useEffect(() => {
    let active = true;
    setPlanLoading(true);
    fetchTodayActionPlan({
      lat: user?.active_location?.lat,
      lon: user?.active_location?.lon,
      locationName: user?.active_location?.name,
    })
      .then((data) => {
        if (active) setActionPlan(data);
      })
      .catch(() => {
        if (active) setActionPlan(null);
      })
      .finally(() => {
        if (active) setPlanLoading(false);
      });
    return () => {
      active = false;
    };
  }, [user?.active_location?.lat, user?.active_location?.lon, user?.active_location?.name]);

  const pm25Card = snapshot?.pollutants?.find((p) => p.parameter === 'pm25');
  const tempFormatted = formatTemperature(snapshot?.weather?.temperature_c, tempUnitPref);

  const weeklyTrendData = (snapshot?.trend_7d || []).map((pt) => ({
    day: pt.label,
    aqi: pt.calculated_aqi ?? 0,
    color: getAqiColor(pt.calculated_aqi),
  }));

  const activeGroups = familyProfile?.age_groups?.length
    ? familyProfile.age_groups
    : ['children', 'older_adults'];

  const tasks = (actionPlan?.recommendations || []).slice(0, 4);
  const completionSummary = actionPlan?.completion_summary;
  const completedCount =
    completionSummary?.completed ?? tasks.filter((t) => t.status === 'completed').length;
  const totalPlanCount = completionSummary?.total ?? tasks.length;

  const toggleTask = async (item) => {
    if (!actionPlan?.id || togglingId) return;
    const nextStatus = item.status === 'completed' ? 'pending' : 'completed';
    setTogglingId(item.id);
    try {
      const updated = await updateActionStatus(actionPlan.id, item.id, nextStatus);
      setActionPlan(updated);
    } catch {
      // Keep UI responsive; detailed error feedback sits inside /my-plan
    } finally {
      setTogglingId(null);
    }
  };

  return (
    <AppShell title={`Good morning, ${displayName}!`}>
      {error ? (
        <Card
          variant="ivory"
          role="alert"
          className="border-warning-orange/50 flex flex-col sm:flex-row sm:items-center justify-between gap-md"
        >
          <div className="flex items-start gap-sm">
            <AlertTriangle className="w-5 h-5 text-warning-orange shrink-0 mt-0.5" />
            <div className="flex flex-col">
              <span className="font-title text-title-md text-on-surface">
                Environmental feed unavailable
              </span>
              <span className="font-body text-body-sm text-on-surface-variant">{error}</span>
            </div>
          </div>
          <Button variant="secondary" size="sm" onClick={refreshEnvironment}>
            <RefreshCw className="w-4 h-4" aria-hidden="true" />
            <span>Retry</span>
          </Button>
        </Card>
      ) : null}

      {/* Hero Environmental Card */}
      <Card
        variant="elevated"
        padding="p-lg lg:p-2xl"
        className="grid grid-cols-1 xl:grid-cols-12 gap-xl items-center"
      >
        <div className="xl:col-span-7 flex flex-col gap-md min-w-0">
          <div className="flex flex-wrap items-center gap-sm">
            <StatusBadge
              tone={snapshot?.aqi?.severity || 'info'}
              label={loading && !snapshot ? 'Loading Telemetry...' : snapshot?.aqi?.category || 'Unavailable'}
            />
            <span className="font-body text-body-sm text-on-surface-variant">
              {snapshot
                ? `${snapshot.stations?.length ? `Nearest station: ${snapshot.stations[0].name}` : `Zone: ${activeLocationName}`} · ${
                    snapshot.diagnostics.is_stale
                      ? 'Stale cached fallback'
                      : !snapshot.weather?.is_available || !(snapshot.trend_24h?.length > 0)
                        ? 'Partial telemetry (retrying shortly)'
                        : snapshot.diagnostics.openmeteo_aq_status !== 'ok' ||
                            snapshot.diagnostics.openmeteo_weather_status !== 'ok'
                          ? 'Live telemetry (backup weather)'
                          : 'Live telemetry'
                  }`
                : `Zone: ${activeLocationName}`}
            </span>
          </div>

          <div className="flex items-baseline gap-lg flex-wrap">
            <span className="font-display text-display-lg-mobile lg:text-display-lg text-on-surface tabular-nums">
              {snapshot?.aqi?.value ?? '—'}
            </span>
            <div className="flex flex-col min-w-0">
              <span className="font-title text-title-lg text-on-surface">US EPA AQI</span>
              <span className="font-body text-body-sm text-on-surface-variant">
                {pm25Card?.is_available
                  ? `PM2.5 concentration: ${pm25Card.value} ${pm25Card.unit} (${formatFreshness(
                      pm25Card.freshness_minutes,
                      pm25Card.is_stale
                    )})`
                  : 'PM2.5 concentration unavailable'}
              </span>
            </div>
          </div>

          <p className="font-body text-body-md text-on-surface-variant max-w-prose">
            {snapshot?.aqi?.guidance ||
              'Fetching live neighborhood air quality and weather dispersion context.'}{' '}
            Tailored for your {familyProfile?.family_size || 1}-member household (
            {familyProfile?.indoor_air_purifier?.available
              ? 'HEPA purifier ready'
              : 'natural ventilation focus'}
            ).
          </p>
        </div>

        <div className="xl:col-span-5 bg-surface border border-outline-variant rounded-lg p-lg flex flex-col gap-md">
          <div className="flex items-center justify-between gap-sm">
            <span className="font-title text-title-md text-on-surface">Quick Actions</span>
            <span className="font-mono text-mono-sm text-on-surface-variant tabular-nums">
              {snapshot ? formatLocalTime(snapshot.diagnostics.fetched_at) : 'Syncing...'}
            </span>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-sm">
            <Button to="/ai-assistant" variant="primary" size="md" className="justify-start">
              <Sparkles className="w-4 h-4 shrink-0" aria-hidden="true" />
              <span>Ask AI</span>
            </Button>
            <Button to="/air-quality" variant="secondary" size="md" className="justify-start">
              <Wind className="w-4 h-4 text-secondary shrink-0" aria-hidden="true" />
              <span>Air Quality &amp; Map</span>
            </Button>
            <Button to="/my-plan" variant="secondary" size="md" className="justify-start">
              <ListChecks className="w-4 h-4 text-secondary shrink-0" aria-hidden="true" />
              <span>My Plan</span>
            </Button>
            <Button to="/impact-simulator" variant="secondary" size="md" className="justify-start">
              <Compass className="w-4 h-4 text-secondary shrink-0" aria-hidden="true" />
              <span>Compare Travel</span>
            </Button>
          </div>
        </div>
      </Card>

      {/* Daily Environmental Summary */}
      <section aria-label="Environmental KPIs" className="grid grid-cols-2 lg:grid-cols-4 gap-md lg:gap-lg">
        <MetricCard
          label="Air Quality (PM2.5)"
          value={pm25Card?.is_available ? pm25Card.value : '—'}
          unit={pm25Card?.unit || 'µg/m³'}
          icon={Activity}
          iconTone="text-warning-orange"
          footnote={pm25Card?.source_type === 'station_measured' ? 'OpenAQ measured' : 'Open-Meteo CAMS'}
        />
        <MetricCard
          label="Temperature"
          value={tempFormatted.value}
          unit={tempFormatted.unit}
          icon={Thermometer}
          iconTone="text-information-blue"
          footnote={snapshot?.weather?.weather_label || 'Weather sync'}
        />
        <MetricCard
          label="Humidity"
          value={snapshot?.weather?.humidity_pct ?? '—'}
          unit="%"
          icon={Droplets}
          iconTone="text-information-blue"
          footnote="Relative humidity"
        />
        <MetricCard
          label="Wind Speed"
          value={snapshot?.weather?.wind_speed_kmh ?? '—'}
          unit={`km/h ${snapshot?.weather?.wind_compass || ''}`}
          icon={Wind}
          iconTone="text-secondary"
          footnote={`Precip: ${snapshot?.weather?.precipitation_mm ?? '—'} mm`}
        />
      </section>

      {/* Main Content Split */}
      <div className="grid grid-cols-1 xl:grid-cols-12 gap-xl items-start">
        {/* Action Plan Checklist Preview */}
        <Card className="xl:col-span-7 flex flex-col gap-lg min-w-0">
          <div className="flex items-center justify-between gap-md flex-wrap">
            <div>
              <h2 className="font-headline text-headline-sm text-on-surface">
                Today&apos;s Personalized Action Plan
              </h2>
              <p className="font-body text-body-sm text-on-surface-variant">
                {planLoading
                  ? 'Evaluating household profile and live telemetry...'
                  : `${completedCount} of ${totalPlanCount} personalized daily actions completed`}
              </p>
            </div>
            <Button to="/my-plan" variant="ghost" size="sm">
              <span>View full plan</span>
              <ArrowRight className="w-4 h-4" aria-hidden="true" />
            </Button>
          </div>

          <div className="flex flex-col gap-md">
            {tasks.length === 0 && !planLoading ? (
              <p className="font-body text-body-sm text-on-surface-variant">
                Open My Plan to view and customize today&apos;s environmental recommendations.
              </p>
            ) : (
              tasks.map((task) => {
                const isDone = task.status === 'completed';
                return (
                  <label
                    key={task.id}
                    className="p-md rounded-lg bg-surface border border-outline-variant flex items-start gap-md cursor-pointer hover:border-secondary transition-colors duration-state-change"
                  >
                    <input
                      type="checkbox"
                      checked={isDone}
                      disabled={togglingId === task.id}
                      onChange={() => toggleTask(task)}
                      className="mt-1 rounded text-secondary focus:ring-secondary"
                    />
                    <div className="flex flex-col gap-xs min-w-0">
                      <div className="flex items-center gap-sm flex-wrap">
                        <span className="font-label text-label-sm text-primary">
                          {SLOT_LABELS[task.time_slot] || task.time_slot}
                        </span>
                        <span
                          className={`font-title text-title-md ${
                            isDone ? 'text-on-surface-variant line-through' : 'text-on-surface'
                          }`}
                        >
                          {task.title}
                        </span>
                        <StatusBadge
                          tone={PRIORITY_TONE[task.priority] || 'moderate'}
                          label={`${task.priority} priority`}
                          showIcon={false}
                        />
                      </div>
                      <p className="font-body text-body-sm text-on-surface-variant">
                        {task.description}
                      </p>
                    </div>
                  </label>
                );
              })
            )}
          </div>
        </Card>

        {/* Right Stack */}
        <div className="xl:col-span-5 flex flex-col gap-xl min-w-0">
          <Card variant="tinted" className="flex flex-col gap-sm">
            <div className="flex items-center gap-sm text-primary">
              <Sparkles className="w-4 h-4 text-secondary shrink-0" aria-hidden="true" />
              <span className="font-title text-title-md">Environmental Context Summary</span>
            </div>
            <p className="font-body text-body-md text-on-surface">
              {snapshot
                ? `Current US EPA AQI in ${activeLocationName} is ${snapshot.aqi.value ?? 'unavailable'} (${snapshot.aqi.category}), with ${snapshot.weather.wind_speed_kmh ?? '—'} km/h ${snapshot.weather.wind_compass} winds.`
                : 'Loading live environmental summary...'}
            </p>
          </Card>

          <Card className="flex flex-col gap-md">
            <div className="flex items-center justify-between gap-sm">
              <h2 className="font-title text-title-lg text-on-surface">Family Protection</h2>
              <Button to="/settings" variant="ghost" size="sm">
                Edit
              </Button>
            </div>
            <div className="flex flex-col gap-sm">
              {activeGroups.slice(0, 3).map((groupKey) => (
                <div
                  key={groupKey}
                  className="p-md rounded-md bg-surface border border-outline-variant flex items-center justify-between gap-sm flex-wrap"
                >
                  <div className="flex flex-col min-w-0">
                    <span className="font-title text-title-md text-on-surface">
                      {formatOptionLabel(AGE_GROUP_OPTIONS, groupKey)}
                    </span>
                    <span className="font-body text-body-sm text-on-surface-variant">
                      {snapshot?.aqi?.tier >= 2
                        ? 'Limit prolonged outdoor exposure until dispersion improves'
                        : 'Normal outdoor routines suitable today'}
                    </span>
                  </div>
                  <StatusBadge
                    tone={snapshot?.aqi?.severity || 'info'}
                    label="Active Group"
                    showIcon={false}
                  />
                </div>
              ))}
            </div>
          </Card>

          <Card className="flex flex-col gap-md">
            <div className="flex items-center justify-between gap-sm flex-wrap">
              <h2 className="font-title text-title-lg text-on-surface">7-Day Regional AQI Trend</h2>
              <span className="font-label text-label-sm text-on-surface-variant">
                Open-Meteo CAMS
              </span>
            </div>

            {weeklyTrendData.length > 0 ? (
              <figure
                className="h-32 w-full min-w-0 m-0"
                aria-label="7-day regional AQI bar chart"
              >
                <figcaption className="sr-only">
                  {`7-day regional AQI trend with ${weeklyTrendData.length} daily averages.`}
                </figcaption>
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={weeklyTrendData} margin={{ top: 6, right: 4, left: 4, bottom: 0 }}>
                    <XAxis
                      dataKey="day"
                      axisLine={false}
                      tickLine={false}
                      tick={{ fill: '#47524E', fontSize: 12 }}
                    />
                    <Tooltip
                      formatter={(val) => [`${val} AQI`, 'Daily Avg AQI']}
                      contentStyle={{
                        backgroundColor: '#FFFFFF',
                        borderColor: '#E6EAE6',
                        borderRadius: '10px',
                        fontSize: '12px',
                      }}
                    />
                    <Bar dataKey="aqi" radius={[6, 6, 0, 0]}>
                      {weeklyTrendData.map((entry) => (
                        <Cell key={entry.day} fill={entry.color} />
                      ))}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              </figure>
            ) : (
              <div className="h-32 rounded-lg bg-surface border border-outline-variant flex items-center justify-center p-md text-center">
                <span className="font-body text-body-sm text-on-surface-variant">
                  {snapshot?.diagnostics?.openmeteo_aq_status === 'rate_limited'
                    ? 'Open-Meteo CAMS trend temporarily rate-limited; automatic retry pending.'
                    : 'Trend bars appear once regional telemetry loads.'}
                </span>
              </div>
            )}

            <div className="grid grid-cols-3 gap-sm pt-md border-t border-outline-variant">
              <div className="flex flex-col min-w-0">
                <span className="font-headline text-title-md text-primary tabular-nums">
                  {snapshot?.stations?.length ?? 0}
                </span>
                <span className="font-body text-body-sm text-on-surface-variant">Stations nearby</span>
              </div>
              <div className="flex flex-col min-w-0">
                <span className="font-headline text-title-md text-secondary tabular-nums">
                  {snapshot?.pollutants?.filter((p) => p.is_available).length ?? 0}/6
                </span>
                <span className="font-body text-body-sm text-on-surface-variant">Live pollutants</span>
              </div>
              <div className="flex flex-col min-w-0">
                <span className="font-headline text-title-md text-on-surface tabular-nums">
                  {snapshot?.diagnostics?.is_stale
                    ? 'Stale'
                    : !snapshot?.weather?.is_available || !(snapshot?.trend_24h?.length > 0)
                      ? 'Partial'
                      : snapshot?.diagnostics?.cache_hit
                        ? 'Cached'
                        : 'Live'}
                </span>
                <span className="font-body text-body-sm text-on-surface-variant">Feed state</span>
              </div>
            </div>
          </Card>
        </div>
      </div>
    </AppShell>
  );
}
