import { CloudRain, Compass, Droplets, Thermometer, Wind } from 'lucide-react';
import {
  formatFreshness,
  formatLocalTime,
  formatTemperature,
} from '../../utils/environmentFormatters';
import Card from '../common/Card';
import MetricCard from '../common/MetricCard';
import StatusBadge from '../common/StatusBadge';

export default function WeatherPanel({
  weather,
  temperatureUnit = 'celsius',
  weatherStatus = 'ok',
  isStale = false,
}) {
  if (!weather) return null;

  const temp = formatTemperature(weather.temperature_c, temperatureUnit);
  const feels = formatTemperature(weather.apparent_temperature_c, temperatureUnit);
  const forecast = (weather.hourly_forecast || []).slice(0, 6);

  const isMetNorway = String(weather.source || '').includes('MET Norway');

  const badgeTone =
    weather.is_available && isStale && weatherStatus !== 'ok' && !isMetNorway
      ? 'moderate'
      : weather.is_available
        ? 'good'
        : weatherStatus === 'rate_limited'
          ? 'moderate'
          : 'info';

  const badgeLabel =
    weather.is_available && isStale && weatherStatus !== 'ok' && !isMetNorway
      ? 'Cached Fallback'
      : weather.is_available
        ? isMetNorway
          ? 'MET Norway Live'
          : 'Open-Meteo Live'
        : weatherStatus === 'rate_limited'
          ? 'Rate-Limited · Retrying'
          : 'Weather Unavailable';

  return (
    <Card className="flex flex-col gap-lg">
      <div className="flex items-center justify-between gap-md flex-wrap">
        <div>
          <h2 className="font-headline text-headline-sm text-on-surface">
            Weather &amp; Atmospheric Dispersion
          </h2>
          <p className="font-body text-body-sm text-on-surface-variant">
            {weather.measured_at
              ? `${weather.weather_label} · Updated ${formatLocalTime(weather.measured_at)} (${formatFreshness(weather.freshness_minutes, isStale)})`
              : weatherStatus === 'rate_limited'
                ? 'Open-Meteo Weather API temporarily rate-limited; retrying automatically'
                : weather.weather_label}
          </p>
        </div>
        <StatusBadge tone={badgeTone} label={badgeLabel} showIcon={false} />
      </div>

      <div className="grid grid-cols-2 lg:grid-cols-4 gap-md">
        <MetricCard
          label="Temperature"
          value={temp.value}
          unit={temp.unit}
          icon={Thermometer}
          iconTone="text-information-blue"
          footnote={`Feels like ${feels.value} ${feels.unit}`}
        />
        <MetricCard
          label="Humidity"
          value={weather.humidity_pct ?? '—'}
          unit="%"
          icon={Droplets}
          iconTone="text-information-blue"
          footnote="Relative surface humidity"
        />
        <MetricCard
          label="Wind Speed & Dir"
          value={weather.wind_speed_kmh ?? '—'}
          unit={`km/h ${weather.wind_compass || ''}`}
          icon={Wind}
          iconTone="text-secondary"
          footnote={
            weather.wind_direction_deg !== null && weather.wind_direction_deg !== undefined
              ? `Bearing ${Math.round(weather.wind_direction_deg)}°`
              : 'Bearing unavailable'
          }
        />
        <MetricCard
          label="Precipitation"
          value={weather.precipitation_mm ?? '—'}
          unit="mm"
          icon={CloudRain}
          iconTone="text-information-blue"
          footnote="Current surface rainfall"
        />
      </div>

      {forecast.length > 0 ? (
        <div className="flex flex-col gap-sm pt-sm border-t border-outline-variant">
          <div className="flex items-center gap-xs text-on-surface-variant">
            <Compass className="w-4 h-4 text-secondary" aria-hidden="true" />
            <span className="font-label text-label-md">Next Hours Forecast</span>
          </div>
          <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-sm">
            {forecast.map((pt) => {
              const t = formatTemperature(pt.temperature_c, temperatureUnit);
              return (
                <div
                  key={pt.timestamp}
                  className="p-sm rounded-md bg-surface border border-outline-variant flex flex-col gap-0.5"
                >
                  <span className="font-mono text-mono-sm text-on-surface-variant">
                    {formatLocalTime(pt.timestamp)}
                  </span>
                  <span className="font-headline text-title-md text-on-surface tabular-nums">
                    {t.value} {t.unit}
                  </span>
                  <span className="font-body text-body-sm text-on-surface-variant tabular-nums">
                    Wind {pt.wind_speed_kmh ?? '—'} km/h
                  </span>
                </div>
              );
            })}
          </div>
        </div>
      ) : null}

      <span className="font-body text-body-sm text-on-surface-variant">
        Source: {weather.source}
      </span>
    </Card>
  );
}
