import {
  Activity,
  ArrowRight,
  Compass,
  Droplets,
  ListChecks,
  Sparkles,
  Thermometer,
  Wind,
} from 'lucide-react';
import { useState } from 'react';
import {
  Bar,
  BarChart,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
} from 'recharts';
import Button from '../components/common/Button';
import Card from '../components/common/Card';
import MetricCard from '../components/common/MetricCard';
import PlaceholderNotice from '../components/common/PlaceholderNotice';
import StatusBadge from '../components/common/StatusBadge';
import AppShell from '../components/layout/AppShell';
import { useAuth } from '../context/AuthContext';
import { AGE_GROUP_OPTIONS, formatOptionLabel } from '../utils/profileOptions';

const WEEKLY_SAMPLE = [
  { day: 'Mon', aqi: 96, color: '#E9AA4A' },
  { day: 'Tue', aqi: 108, color: '#E57B43' },
  { day: 'Wed', aqi: 134, color: '#E57B43' },
  { day: 'Thu', aqi: 68, color: '#1E6F56' },
  { day: 'Fri', aqi: 92, color: '#E9AA4A' },
  { day: 'Sat', aqi: 141, color: '#E57B43' },
  { day: 'Sun', aqi: 128, color: '#E57B43' },
];

const INITIAL_PREVIEW_TASKS = [
  {
    id: 'm1',
    slot: 'Morning',
    title: 'Run bedroom HEPA purifiers',
    priority: 'High Priority',
    tone: 'sensitive',
    desc: 'Keeps indoor PM2.5 lower while morning inversion peaks.',
    done: true,
  },
  {
    id: 'a1',
    slot: 'Afternoon',
    title: 'Cross-ventilate living room (20 min)',
    priority: 'Recommended',
    tone: 'moderate',
    desc: 'Forecast wind dispersion improves between 2:00 PM and 4:00 PM.',
    done: false,
  },
  {
    id: 'e1',
    slot: 'Evening',
    title: 'Use kitchen exhaust hood during dinner',
    priority: null,
    tone: null,
    desc: 'Prevents cooking particulates from accumulating indoors overnight.',
    done: false,
  },
  {
    id: 'n1',
    slot: 'Night',
    title: 'Switch purifier to quiet sleep mode',
    priority: null,
    tone: null,
    desc: 'Maintains steady overnight air exchange in bedrooms.',
    done: true,
  },
];

export default function OverviewPage() {
  const { user, familyProfile, preferences } = useAuth();
  const [tasks, setTasks] = useState(INITIAL_PREVIEW_TASKS);

  const displayName = user?.full_name?.split(' ')[0] || 'Friend';
  const activeLocationName = user?.active_location?.name || 'South Delhi · Hauz Khas';
  const isFahrenheit = preferences?.temperature_unit === 'fahrenheit';
  const tempDisplay = isFahrenheit ? '57.6' : '14.2';
  const tempUnit = isFahrenheit ? '°F' : '°C';
  const activeGroups = familyProfile?.age_groups?.length
    ? familyProfile.age_groups
    : ['children', 'older_adults'];

  const completedCount = tasks.filter((t) => t.done).length;
  const toggleTask = (id) => {
    setTasks((prev) => prev.map((t) => (t.id === id ? { ...t, done: !t.done } : t)));
  };

  return (
    <AppShell title={`Good morning, ${displayName}!`}>
      <PlaceholderNotice
        phaseLabel="Phase 2 Auth Active"
        title="Personalized Household Workspace"
        description="Your account, location, family profile, and preferences are now persisted in MongoDB. Live OpenAQ v3 & Open-Meteo environmental telemetry connects in Phase 3."
      />

      {/* Hero Environmental Card */}
      <Card
        variant="elevated"
        padding="p-lg lg:p-2xl"
        className="grid grid-cols-1 xl:grid-cols-12 gap-xl items-center"
      >
        <div className="xl:col-span-7 flex flex-col gap-md min-w-0">
          <div className="flex flex-wrap items-center gap-sm">
            <StatusBadge tone="sensitive" label="Unhealthy for Sensitive Groups" />
            <span className="font-body text-body-sm text-on-surface-variant">
              Sample environmental data · Station: {activeLocationName}
            </span>
          </div>

          <div className="flex items-baseline gap-lg flex-wrap">
            <span className="font-display text-display-lg-mobile lg:text-display-lg text-on-surface tabular-nums">
              138
            </span>
            <div className="flex flex-col min-w-0">
              <span className="font-title text-title-lg text-on-surface">US EPA AQI</span>
              <span className="font-body text-body-sm text-on-surface-variant">
                Dominant pollutant: PM2.5 (50.4 µg/m³)
              </span>
            </div>
          </div>

          <p className="font-body text-body-md text-on-surface-variant max-w-prose">
            Morning winter inversion is trapping fine particulates near ground level. Tailored for your{' '}
            {familyProfile?.family_size || 1}-member household ({familyProfile?.indoor_air_purifier?.available ? 'HEPA purifier ready' : 'natural ventilation focus'}).
          </p>
        </div>

        <div className="xl:col-span-5 bg-surface border border-outline-variant rounded-lg p-lg flex flex-col gap-md">
          <div className="flex items-center justify-between gap-sm">
            <span className="font-title text-title-md text-on-surface">Quick Actions</span>
            <span className="font-mono text-mono-sm text-on-surface-variant tabular-nums">
              06:05 AM
            </span>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-sm">
            <Button to="/ai-assistant" variant="primary" size="md" className="justify-start">
              <Sparkles className="w-4 h-4 shrink-0" aria-hidden="true" />
              <span>Ask AI</span>
            </Button>
            <Button to="/air-quality" variant="secondary" size="md" className="justify-start">
              <Wind className="w-4 h-4 text-secondary shrink-0" aria-hidden="true" />
              <span>Air Quality</span>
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
          value="50.4"
          unit="µg/m³"
          icon={Activity}
          iconTone="text-warning-orange"
        />
        <MetricCard
          label="Temperature"
          value={tempDisplay}
          unit={tempUnit}
          icon={Thermometer}
          iconTone="text-information-blue"
        />
        <MetricCard
          label="Humidity"
          value="68"
          unit="%"
          icon={Droplets}
          iconTone="text-information-blue"
        />
        <MetricCard
          label="Wind Speed"
          value="6.5"
          unit="km/h NW"
          icon={Wind}
          iconTone="text-secondary"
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
                {completedCount} of {tasks.length} sample actions completed
              </p>
            </div>
            <Button to="/my-plan" variant="ghost" size="sm">
              <span>View full plan</span>
              <ArrowRight className="w-4 h-4" aria-hidden="true" />
            </Button>
          </div>

          <div className="flex flex-col gap-md">
            {tasks.map((task) => (
              <label
                key={task.id}
                className="p-md rounded-lg bg-surface border border-outline-variant flex items-start gap-md cursor-pointer hover:border-secondary transition-colors duration-state-change"
              >
                <input
                  type="checkbox"
                  checked={task.done}
                  onChange={() => toggleTask(task.id)}
                  className="mt-1 rounded text-secondary focus:ring-secondary"
                />
                <div className="flex flex-col gap-xs min-w-0">
                  <div className="flex items-center gap-sm flex-wrap">
                    <span className="font-label text-label-sm text-primary">{task.slot}</span>
                    <span className="font-title text-title-md text-on-surface">{task.title}</span>
                    {task.priority ? (
                      <StatusBadge tone={task.tone} label={task.priority} showIcon={false} />
                    ) : null}
                  </div>
                  <p className="font-body text-body-sm text-on-surface-variant">{task.desc}</p>
                </div>
              </label>
            ))}
          </div>
        </Card>

        {/* Right Stack */}
        <div className="xl:col-span-5 flex flex-col gap-xl min-w-0">
          <Card variant="tinted" className="flex flex-col gap-sm">
            <div className="flex items-center gap-sm text-primary">
              <Sparkles className="w-4 h-4 text-secondary shrink-0" aria-hidden="true" />
              <span className="font-title text-title-md">AI Environmental Insight</span>
            </div>
            <p className="font-body text-body-md text-on-surface">
              “Outdoor pollution is elevated this morning in {activeLocationName}. Consider moving strenuous outdoor activities to 3:00 PM when wind dispersion improves.”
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
                      Prefer cleaner afternoon outdoor windows (2:00–4:00 PM)
                    </span>
                  </div>
                  <StatusBadge tone="sensitive" label="Active Group" showIcon={false} />
                </div>
              ))}
            </div>
          </Card>

          <Card className="flex flex-col gap-md">
            <div className="flex items-center justify-between gap-sm flex-wrap">
              <h2 className="font-title text-title-lg text-on-surface">Weekly Overview &amp; Impact</h2>
              <span className="font-label text-label-sm text-on-surface-variant">
                Sample 7-day trend
              </span>
            </div>

            <div className="h-32 w-full min-w-0">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={WEEKLY_SAMPLE} margin={{ top: 6, right: 4, left: 4, bottom: 0 }}>
                  <XAxis
                    dataKey="day"
                    axisLine={false}
                    tickLine={false}
                    tick={{ fill: '#47524E', fontSize: 12 }}
                  />
                  <Tooltip
                    formatter={(val) => [`${val} AQI (Sample)`, 'AQI']}
                    contentStyle={{
                      backgroundColor: '#FFFFFF',
                      borderColor: '#E6EAE6',
                      borderRadius: '10px',
                      fontSize: '12px',
                    }}
                  />
                  <Bar dataKey="aqi" radius={[6, 6, 0, 0]}>
                    {WEEKLY_SAMPLE.map((entry) => (
                      <Cell key={entry.day} fill={entry.color} />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>

            <div className="grid grid-cols-3 gap-sm pt-md border-t border-outline-variant">
              <div className="flex flex-col min-w-0">
                <span className="font-headline text-title-md text-primary tabular-nums">14</span>
                <span className="font-body text-body-sm text-on-surface-variant">Actions done</span>
              </div>
              <div className="flex flex-col min-w-0">
                <span className="font-headline text-title-md text-secondary tabular-nums">8.4 kg</span>
                <span className="font-body text-body-sm text-on-surface-variant">Est. CO₂ avoided</span>
              </div>
              <div className="flex flex-col min-w-0">
                <span className="font-headline text-title-md text-on-surface tabular-nums">80%</span>
                <span className="font-body text-body-sm text-on-surface-variant">Weekly goal</span>
              </div>
            </div>
          </Card>
        </div>
      </div>
    </AppShell>
  );
}
