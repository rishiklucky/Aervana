import { MapPin } from 'lucide-react';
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
import Card from '../components/common/Card';
import PlaceholderNotice from '../components/common/PlaceholderNotice';
import StatusBadge from '../components/common/StatusBadge';
import AppShell from '../components/layout/AppShell';
import { useAuth } from '../context/AuthContext';

const POLLUTANTS = [
  {
    name: 'PM2.5',
    value: '50.4',
    unit: 'µg/m³',
    status: 'Sensitive',
    tone: 'sensitive',
    meta: 'Sample · 06:05 AM',
    desc: 'Fine inhalable particles from combustion and winter haze that reach deep into lungs.',
  },
  {
    name: 'PM10',
    value: '92.0',
    unit: 'µg/m³',
    status: 'Moderate',
    tone: 'moderate',
    meta: 'Sample · 06:05 AM',
    desc: 'Coarse particles from road dust and construction that irritate upper airways.',
  },
  {
    name: 'NO₂',
    value: '28.1',
    unit: 'µg/m³',
    status: 'Good',
    tone: 'good',
    meta: 'Sample · 06:05 AM',
    desc: 'Nitrogen dioxide from vehicle exhaust; typically lower during early morning hours.',
  },
  {
    name: 'O₃ (Ozone)',
    value: '34.0',
    unit: 'µg/m³',
    status: 'Good',
    tone: 'good',
    meta: 'Sample · 06:05 AM',
    desc: 'Ground-level ozone generally rises during midday and afternoon sunlight.',
  },
  {
    name: 'SO₂',
    value: '9.4',
    unit: 'µg/m³',
    status: 'Good',
    tone: 'good',
    meta: 'Sample · 06:05 AM',
    desc: 'Sulfur dioxide from fuel combustion remains within healthy thresholds.',
  },
  {
    name: 'CO',
    value: '—',
    unit: 'mg/m³',
    status: 'No reading',
    tone: 'info',
    meta: 'Measurement unavailable',
    desc: 'CO sensor offline at this station during scheduled calibration (graceful missing-data state).',
    unavailable: true,
  },
];

const TREND_24H = [
  { label: '00:00', pm25: 42 },
  { label: '04:00', pm25: 48 },
  { label: '06:00', pm25: 56 },
  { label: '10:00', pm25: 44 },
  { label: '14:00', pm25: 29 },
  { label: '18:00', pm25: 38 },
  { label: '22:00', pm25: 46 },
];

const TREND_7D = [
  { label: 'Mon', pm25: 35 },
  { label: 'Tue', pm25: 41 },
  { label: 'Wed', pm25: 50 },
  { label: 'Thu', pm25: 24 },
  { label: 'Fri', pm25: 32 },
  { label: 'Sat', pm25: 52 },
  { label: 'Sun', pm25: 47 },
];

export default function AirQualityPage() {
  const { user } = useAuth();
  const [range, setRange] = useState('24h');
  const chartData = range === '24h' ? TREND_24H : TREND_7D;
  const activeLocationName = user?.active_location?.name || 'South Delhi · Hauz Khas';

  return (
    <AppShell title="Air Quality Monitoring">
      <PlaceholderNotice
        phaseLabel="Environmental Telemetry Next"
        title="Air Quality & Station Map Preview"
        description="Live OpenAQ v3 station telemetry, Open-Meteo forecasts, and React Leaflet OpenStreetMap maps connect in Phase 3."
      />

      {/* AQI Summary Banner */}
      <Card className="flex flex-col md:flex-row md:items-center justify-between gap-lg">
        <div className="flex items-center gap-lg flex-wrap sm:flex-nowrap">
          <div className="w-20 h-20 rounded-xl bg-warning-orange/15 border border-warning-orange/40 flex flex-col items-center justify-center shrink-0">
            <span className="font-display text-display-md-mobile text-on-surface tabular-nums">138</span>
            <span className="font-label text-[11px] text-on-surface-variant">US EPA AQI</span>
          </div>
          <div className="flex flex-col gap-xs min-w-0">
            <div className="flex items-center gap-sm flex-wrap">
              <h2 className="font-headline text-headline-md text-on-surface">
                Unhealthy for Sensitive Groups
              </h2>
              <StatusBadge tone="info" label="Calculated AQI" showIcon={false} />
            </div>
            <p className="font-body text-body-md text-on-surface-variant">
              Dominant pollutant: PM2.5 · Station: {activeLocationName} (Sample) · Freshness: 5 min ago
            </p>
          </div>
        </div>
        <div className="flex flex-wrap gap-sm shrink-0">
          <StatusBadge tone="good" label="Measured concentration" showIcon={false} />
          <StatusBadge tone="sample" label="Sample environmental data" showIcon={false} />
        </div>
      </Card>

      {/* Pollutant Breakdown */}
      <section className="flex flex-col gap-md">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-xs">
          <h2 className="font-headline text-headline-sm text-on-surface">Pollutant Breakdown</h2>
          <span className="font-body text-body-sm text-on-surface-variant">
            Distinct raw concentrations alongside status severity
          </span>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-3 gap-lg">
          {POLLUTANTS.map((item) => (
            <Card
              key={item.name}
              as="article"
              variant={item.unavailable ? 'muted' : 'elevated'}
              padding="p-lg"
              radius="rounded-lg"
              className="flex flex-col justify-between gap-md"
            >
              <div className="flex items-start justify-between gap-sm">
                <div className="min-w-0">
                  <h3 className="font-title text-title-lg text-on-surface">{item.name}</h3>
                  <span className="font-label text-label-sm text-on-surface-variant">{item.meta}</span>
                </div>
                <StatusBadge tone={item.tone} label={item.status} showIcon={false} />
              </div>
              <div className="flex items-baseline gap-xs">
                <span className="font-headline text-display-md-mobile text-on-surface tabular-nums">
                  {item.value}
                </span>
                <span className="font-body text-body-sm text-on-surface-variant">{item.unit}</span>
              </div>
              <p className="font-body text-body-sm text-on-surface-variant">{item.desc}</p>
            </Card>
          ))}
        </div>
      </section>

      {/* Historical Curve & Map Placeholder */}
      <div className="grid grid-cols-1 xl:grid-cols-12 gap-xl">
        <Card className="xl:col-span-6 flex flex-col justify-between gap-lg min-w-0">
          <div className="flex items-center justify-between gap-md flex-wrap">
            <div>
              <h2 className="font-title text-title-lg text-on-surface">
                {range === '24h' ? '24-Hour PM2.5 Trend' : '7-Day PM2.5 Trend'}
              </h2>
              <span className="font-body text-body-sm text-on-surface-variant">
                Sample historical curve · µg/m³
              </span>
            </div>
            <div className="inline-flex rounded bg-surface p-xs border border-outline-variant">
              {['24h', '7d'].map((option) => (
                <button
                  key={option}
                  type="button"
                  onClick={() => setRange(option)}
                  className={[
                    'min-h-[36px] px-md py-xs rounded font-label text-label-sm transition-colors duration-state-change',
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

          <div className="h-48 w-full min-w-0">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={chartData} margin={{ top: 8, right: 8, left: -16, bottom: 0 }}>
                <CartesianGrid stroke="#E6EAE6" strokeDasharray="4 4" vertical={false} />
                <XAxis dataKey="label" tick={{ fill: '#47524E', fontSize: 12 }} axisLine={false} tickLine={false} />
                <YAxis tick={{ fill: '#47524E', fontSize: 12 }} axisLine={false} tickLine={false} />
                <Tooltip
                  formatter={(v) => [`${v} µg/m³`, 'PM2.5']}
                  contentStyle={{
                    backgroundColor: '#FFFFFF',
                    borderColor: '#E6EAE6',
                    borderRadius: '10px',
                    fontSize: '12px',
                  }}
                />
                <Area
                  type="monotone"
                  dataKey="pm25"
                  stroke="#E57B43"
                  strokeWidth={2.5}
                  fill="#E57B43"
                  fillOpacity={0.14}
                />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card className="xl:col-span-6 flex flex-col justify-between gap-md min-w-0">
          <div className="flex items-center justify-between gap-md flex-wrap">
            <div>
              <h2 className="font-title text-title-lg text-on-surface">Nearby Monitoring Stations</h2>
              <span className="font-body text-body-sm text-on-surface-variant">
                React Leaflet + OpenStreetMap view activates with OpenAQ integration
              </span>
            </div>
            <StatusBadge tone="sample" label="Sample Map" showIcon={false} />
          </div>

          <div className="relative h-48 rounded-lg bg-surface border border-outline-variant overflow-hidden p-md flex flex-col justify-between">
            <div
              className="absolute inset-0 opacity-40"
              style={{
                backgroundImage: 'radial-gradient(#8AB09E 1px, transparent 1px)',
                backgroundSize: '20px 20px',
              }}
            />
            <div className="relative flex flex-wrap gap-sm">
              <span className="inline-flex items-center gap-xs px-md py-xs rounded-full bg-warning-orange/20 text-on-surface border border-warning-orange/40 font-label text-label-sm">
                <MapPin className="w-3.5 h-3.5 text-warning-orange" aria-hidden="true" />
                <span>138 · Hauz Khas</span>
              </span>
              <span className="inline-flex items-center gap-xs px-md py-xs rounded-full bg-soft-amber/20 text-on-surface border border-soft-amber/40 font-label text-label-sm">
                <MapPin className="w-3.5 h-3.5" aria-hidden="true" />
                <span>96 · Green Park</span>
              </span>
              <span className="inline-flex items-center gap-xs px-md py-xs rounded-full bg-primary text-on-primary font-label text-label-sm">
                <MapPin className="w-3.5 h-3.5" aria-hidden="true" />
                <span>48 · Lodhi Garden</span>
              </span>
            </div>
            <span className="relative font-body text-body-sm text-on-surface-variant bg-surface-container-lowest/90 border border-outline-variant rounded-md px-md py-xs self-start">
              Interactive station markers &amp; OpenAQ v3 radius lookup ready for upcoming phase.
            </span>
          </div>

          <div className="flex items-center justify-between gap-sm text-body-sm text-on-surface-variant flex-wrap">
            <span>Reference attribution: Sample OpenAQ / Open-Meteo placeholder</span>
            <span className="font-mono text-mono-sm">5m ago</span>
          </div>
        </Card>
      </div>
    </AppShell>
  );
}
