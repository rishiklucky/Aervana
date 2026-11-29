import { useState } from 'react';
import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import Card from '../common/Card';

export default function TrendChartPanel({
  trend24h = [],
  trend7d = [],
  trendStatus = 'ok',
  isStale = false,
}) {
  const [range, setRange] = useState('24h');
  const [metric, setMetric] = useState('pm25');

  const rawSeries = range === '24h' ? trend24h : trend7d;
  const metricConfig = {
    pm25: { label: 'PM2.5 (µg/m³)', unit: 'µg/m³', color: '#E57B43' },
    pm10: { label: 'PM10 (µg/m³)', unit: 'µg/m³', color: '#E9AA4A' },
    calculated_aqi: { label: 'Calculated AQI', unit: 'AQI', color: '#1E6F56' },
  }[metric];

  const hasData = rawSeries && rawSeries.some((pt) => pt[metric] !== null && pt[metric] !== undefined);

  return (
    <Card className="flex flex-col justify-between gap-lg min-w-0">
      <div className="flex items-center justify-between gap-md flex-wrap">
        <div>
          <h2 className="font-title text-title-lg text-on-surface">
            {range === '24h' ? '24-Hour Environmental Trend' : '7-Day Daily Average Trend'}
          </h2>
          <span className="font-body text-body-sm text-on-surface-variant">
            {trendStatus !== 'ok' && hasData && !isStale
              ? 'OpenAQ measured station history (CAMS backup)'
              : 'Open-Meteo CAMS historical telemetry'}{' '}
            · {metricConfig.label}
            {isStale && hasData && trendStatus !== 'ok' ? ' (cached fallback)' : ''}
          </span>
        </div>

        <div className="flex flex-wrap items-center gap-xs">
          <select
            aria-label="Select trend metric"
            value={metric}
            onChange={(e) => setMetric(e.target.value)}
            className="min-h-[44px] lg:min-h-[38px] px-sm py-xs rounded bg-surface border border-outline-variant font-label text-label-sm text-on-surface focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-secondary"
          >
            <option value="pm25">PM2.5</option>
            <option value="pm10">PM10</option>
            <option value="calculated_aqi">US EPA AQI</option>
          </select>

          <div className="inline-flex rounded bg-surface p-xs border border-outline-variant">
            {['24h', '7d'].map((option) => (
              <button
                key={option}
                type="button"
                aria-pressed={range === option}
                onClick={() => setRange(option)}
                className={[
                  'min-h-[44px] min-w-[44px] lg:min-h-[38px] px-md py-xs rounded font-label text-label-sm transition-colors duration-state-change focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-secondary',
                  range === option
                    ? 'bg-surface-container-lowest text-primary shadow-subtle'
                    : 'text-on-surface-variant hover:text-on-surface',
                ].join(' ')}
              >
                {option}
              </button>
            ))}
          </div>
        </div>
      </div>

      {hasData ? (
        <figure
          className="h-64 w-full min-w-0 m-0"
          aria-label={`${range === '24h' ? '24-hour' : '7-day'} ${metricConfig.label} trend chart`}
        >
          <figcaption className="sr-only">
            {`Showing ${rawSeries.length} points for ${metricConfig.label}.`}
          </figcaption>
          <ResponsiveContainer width="100%" height="100%">
            <AreaChart data={rawSeries} margin={{ top: 8, right: 8, left: -12, bottom: 0 }}>
              <CartesianGrid stroke="#E6EAE6" strokeDasharray="4 4" vertical={false} />
              <XAxis
                dataKey="label"
                tick={{ fill: '#47524E', fontSize: 11 }}
                axisLine={false}
                tickLine={false}
                minTickGap={20}
              />
              <YAxis tick={{ fill: '#47524E', fontSize: 11 }} axisLine={false} tickLine={false} />
              <Tooltip
                formatter={(val) => [`${val} ${metricConfig.unit}`, metricConfig.label]}
                contentStyle={{
                  backgroundColor: '#FFFFFF',
                  borderColor: '#E6EAE6',
                  borderRadius: '10px',
                  fontSize: '12px',
                }}
              />
              <Area
                type="monotone"
                dataKey={metric}
                stroke={metricConfig.color}
                strokeWidth={2.5}
                fill={metricConfig.color}
                fillOpacity={0.14}
              />
            </AreaChart>
          </ResponsiveContainer>
        </figure>
      ) : (
        <div className="h-64 rounded-lg bg-surface border border-outline-variant flex items-center justify-center p-lg text-center">
          <p className="font-body text-body-sm text-on-surface-variant">
            {trendStatus === 'rate_limited'
              ? 'Open-Meteo CAMS historical feed is temporarily rate-limited; automatic retry will restore curves shortly.'
              : 'Historical trend curve is temporarily unavailable for this region.'}
          </p>
        </div>
      )}
    </Card>
  );
}
