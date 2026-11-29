import { AlertTriangle, ChevronDown, ChevronUp, RefreshCw } from 'lucide-react';
import { useEffect, useState } from 'react';
import { fetchAqiMethodology } from '../api/environmentApi';
import Button from '../components/common/Button';
import Card from '../components/common/Card';
import StatusBadge from '../components/common/StatusBadge';
import PollutantGrid from '../components/environment/PollutantGrid';
import StationMap from '../components/environment/StationMap';
import TrendChartPanel from '../components/environment/TrendChartPanel';
import WeatherPanel from '../components/environment/WeatherPanel';
import AppShell from '../components/layout/AppShell';
import { useAuth } from '../context/AuthContext';
import { useEnvironment } from '../context/EnvironmentContext';
import { formatFreshness, formatLocalTime } from '../utils/environmentFormatters';

export default function AirQualityPage() {
  const { user, preferences } = useAuth();
  const { snapshot, loading, error, refreshEnvironment } = useEnvironment();
  const [methodology, setMethodology] = useState(null);
  const [showMethodology, setShowMethodology] = useState(false);

  const activeLocationName = user?.active_location?.name || 'South Delhi · Hauz Khas';
  const tempUnit = preferences?.temperature_unit || 'celsius';

  useEffect(() => {
    fetchAqiMethodology()
      .then(setMethodology)
      .catch(() => null);
  }, []);

  const dominantCode = snapshot?.aqi?.dominant_pollutant?.toUpperCase() || '—';
  const dominantSubIndex =
    snapshot?.aqi?.dominant_pollutant && snapshot?.aqi?.sub_indices
      ? snapshot.aqi.sub_indices[snapshot.aqi.dominant_pollutant]
      : null;

  const hasLiveWeather = Boolean(snapshot?.weather?.is_available);
  const hasTrends = (snapshot?.trend_24h?.length || 0) > 0;
  const isProviderDegraded = Boolean(
    snapshot &&
      (!hasLiveWeather ||
        !hasTrends ||
        ['rate_limited', 'upstream_error'].includes(snapshot.diagnostics.openaq_status))
  );
  const usingBackupFeed = Boolean(
    snapshot &&
      !snapshot.diagnostics.is_stale &&
      !isProviderDegraded &&
      (snapshot.diagnostics.openmeteo_aq_status !== 'ok' ||
        snapshot.diagnostics.openmeteo_weather_status !== 'ok')
  );
  const ttlMinutesRemaining = snapshot?.diagnostics?.expires_at
    ? Math.max(0, Math.round((new Date(snapshot.diagnostics.expires_at).getTime() - Date.now()) / 60000))
    : null;

  return (
    <AppShell title="Air Quality Monitoring">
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
                Unable to refresh live telemetry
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

      {loading && !snapshot ? (
        <div className="flex flex-col gap-lg" aria-busy="true">
          <div className="h-32 rounded-xl bg-surface-container-low animate-pulse border border-outline-variant" />
          <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-3 gap-lg">
            {[1, 2, 3, 4, 5, 6].map((n) => (
              <div
                key={n}
                className="h-44 rounded-lg bg-surface-container-low animate-pulse border border-outline-variant"
              />
            ))}
          </div>
        </div>
      ) : snapshot ? (
        <>
          {/* Calculated AQI vs Raw Concentration Banner */}
          <Card className="flex flex-col lg:flex-row lg:items-center justify-between gap-lg">
            <div className="flex items-center gap-lg flex-wrap sm:flex-nowrap">
              <div className="w-24 h-24 rounded-xl bg-surface border border-outline-variant flex flex-col items-center justify-center shrink-0">
                <span className="font-display text-display-md-mobile text-on-surface tabular-nums">
                  {snapshot.aqi.value ?? '—'}
                </span>
                <span className="font-label text-[11px] text-on-surface-variant">US EPA AQI</span>
              </div>
              <div className="flex flex-col gap-xs min-w-0">
                <div className="flex items-center gap-sm flex-wrap">
                  <h2 className="font-headline text-headline-md text-on-surface">
                    {snapshot.aqi.category}
                  </h2>
                  <StatusBadge
                    tone={snapshot.aqi.severity}
                    label={`Calculated AQI${dominantSubIndex ? ` (${dominantCode} · ${dominantSubIndex})` : ''}`}
                    showIcon={false}
                  />
                  {snapshot.diagnostics.is_stale ? (
                    <StatusBadge tone="moderate" label="Cached Stale Fallback" />
                  ) : isProviderDegraded ? (
                    <StatusBadge tone="moderate" label="Partial Feed · Retrying Soon" />
                  ) : usingBackupFeed ? (
                    <StatusBadge tone="good" label="Backup Feed Live" showIcon={false} />
                  ) : snapshot.diagnostics.cache_hit ? (
                    <StatusBadge tone="info" label="Cached (< 20m TTL)" showIcon={false} />
                  ) : (
                    <StatusBadge tone="good" label="Live Telemetry" showIcon={false} />
                  )}
                </div>
                <p className="font-body text-body-md text-on-surface-variant">
                  {snapshot.aqi.guidance}
                </p>
                <span className="font-mono text-mono-sm text-on-surface-variant">
                  Zone: {activeLocationName} ({snapshot.lat}, {snapshot.lon}) · Fetched{' '}
                  {formatLocalTime(snapshot.diagnostics.fetched_at)}
                </span>
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-sm shrink-0">
              <Button variant="secondary" size="sm" onClick={refreshEnvironment} disabled={loading}>
                <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} aria-hidden="true" />
                <span>Refresh Live</span>
              </Button>
            </div>
          </Card>

          {/* 6 Pollutant Cards */}
          <PollutantGrid pollutants={snapshot.pollutants} />

          {/* Weather Overview */}
          <WeatherPanel
            weather={snapshot.weather}
            temperatureUnit={tempUnit}
            weatherStatus={snapshot.diagnostics.openmeteo_weather_status}
            isStale={snapshot.diagnostics.is_stale}
          />

          {/* Historical Trend Chart + React Leaflet OpenStreetMap Station Map */}
          <div className="grid grid-cols-1 xl:grid-cols-12 gap-xl">
            <div className="xl:col-span-6 min-w-0">
              <TrendChartPanel
                trend24h={snapshot.trend_24h}
                trend7d={snapshot.trend_7d}
                trendStatus={snapshot.diagnostics.openmeteo_aq_status}
                isStale={snapshot.diagnostics.is_stale}
              />
            </div>
            <div className="xl:col-span-6 min-w-0">
              <StationMap
                lat={snapshot.lat}
                lon={snapshot.lon}
                locationName={snapshot.location_name}
                stations={snapshot.stations}
                openaqStatus={snapshot.diagnostics.openaq_status}
                openaqMessage={snapshot.diagnostics.openaq_message}
              />
            </div>
          </div>

          {/* Data Freshness, Sources & US EPA Standard Documentation */}
          <Card variant="ivory" className="flex flex-col gap-md">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-sm">
              <div>
                <h2 className="font-title text-title-md text-on-surface">
                  Data Sources, Freshness &amp; US EPA AQI Standard
                </h2>
                <p className="font-body text-body-sm text-on-surface-variant">
                  OpenAQ: {snapshot.diagnostics.openaq_status} · Open-Meteo AQ:{' '}
                  {snapshot.diagnostics.openmeteo_aq_status} · Weather:{' '}
                  {snapshot.diagnostics.openmeteo_weather_status} · Next refresh in{' '}
                  {ttlMinutesRemaining !== null ? `${ttlMinutesRemaining}m` : 'soon'}
                </p>
              </div>
              <Button
                variant="ghost"
                size="sm"
                onClick={() => setShowMethodology((prev) => !prev)}
              >
                <span>{showMethodology ? 'Hide Breakpoints' : 'View EPA Breakpoints'}</span>
                {showMethodology ? <ChevronUp className="w-4 h-4" /> : <ChevronDown className="w-4 h-4" />}
              </Button>
            </div>

            <div className="flex flex-wrap gap-xs">
              {snapshot.diagnostics.attributions.map((attr) => (
                <StatusBadge key={attr} tone="info" label={attr} showIcon={false} />
              ))}
            </div>

            {showMethodology && methodology ? (
              <div className="pt-md border-t border-outline-variant flex flex-col gap-sm">
                <p className="font-body text-body-sm text-on-surface">
                  <strong>{methodology.standard}</strong> ·{' '}
                  <code className="font-mono text-mono-sm">{methodology.formula}</code>
                </p>
                <ul className="list-disc pl-lg font-body text-body-sm text-on-surface-variant">
                  {methodology.unit_notes.map((note) => (
                    <li key={note}>{note}</li>
                  ))}
                </ul>
              </div>
            ) : null}
          </Card>
        </>
      ) : null}
    </AppShell>
  );
}
