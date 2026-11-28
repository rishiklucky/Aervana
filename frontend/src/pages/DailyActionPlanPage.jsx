import { RefreshCw } from 'lucide-react';
import { useState } from 'react';
import Button from '../components/common/Button';
import Card from '../components/common/Card';
import PlaceholderNotice from '../components/common/PlaceholderNotice';
import StatusBadge from '../components/common/StatusBadge';
import AppShell from '../components/layout/AppShell';
import { useAuth } from '../context/AuthContext';
import { TRANSPORT_OPTIONS, formatOptionLabel } from '../utils/profileOptions';

const INITIAL_MORNING = [
  {
    id: 'morning-1',
    priority: 'High Priority',
    tone: 'sensitive',
    meta: 'Est. 5 min · Children & Elders',
    title: 'Seal windows & run HEPA purifiers on medium',
    reason: 'Morning PM2.5 is 50.4 µg/m³ under light 6.5 km/h winds.',
    detail: 'Keep balcony doors closed and set bedroom purifiers to medium fan speed until 1:00 PM.',
    status: 'pending',
    explanation:
      'Calm morning winds slow vertical mixing, keeping particulates trapped near ground level. Sealing drafts reduces infiltration while HEPA filtration lowers indoor PM2.5.',
  },
  {
    id: 'morning-2',
    priority: 'Medium Priority',
    tone: 'moderate',
    meta: 'Est. 10 min · Commuters',
    title: 'Take metro for morning office commute',
    reason: 'Reduces corridor exposure and avoids ~1.8 kg CO₂e per round trip.',
    detail: 'Wear a well-fitted N95 mask during the 8-minute walk to the metro station.',
    status: 'pending',
    explanation:
      'Substituting a single-occupancy petrol car commute with metro reduces tailpipe emissions per passenger and cuts prolonged curbside exposure at traffic intersections.',
  },
];

const INITIAL_LATER = [
  {
    id: 'afternoon-1',
    slot: 'Afternoon · 2:30 PM',
    title: '20-minute cross-ventilation',
    desc: 'Open opposite windows briefly while wind dispersion peaks to refresh indoor CO₂.',
    meta: 'Est. 20 min · All family',
    status: 'pending',
  },
  {
    id: 'evening-1',
    slot: 'Evening · 7:00 PM',
    title: 'Run kitchen exhaust on high',
    desc: 'Run chimney exhaust 10 minutes before and after cooking to capture fine aerosols.',
    meta: 'Est. 30 min · Kitchen',
    status: 'pending',
  },
  {
    id: 'night-1',
    slot: 'Night · 10:00 PM',
    title: 'Set purifier to sleep mode',
    desc: 'Maintains quiet overnight filtration as outdoor temperatures drop.',
    meta: 'Est. 2 min · Bedrooms',
    status: 'completed',
  },
];

export default function DailyActionPlanPage() {
  const { familyProfile } = useAuth();
  const [morning, setMorning] = useState(INITIAL_MORNING);
  const [later, setLater] = useState(INITIAL_LATER);
  const [openExplanationId, setOpenExplanationId] = useState(null);

  const toggleMorningStatus = (id, nextStatus) => {
    setMorning((prev) =>
      prev.map((item) =>
        item.id === id
          ? { ...item, status: item.status === nextStatus ? 'pending' : nextStatus }
          : item
      )
    );
  };

  const toggleLaterStatus = (id) => {
    setLater((prev) =>
      prev.map((item) =>
        item.id === id
          ? { ...item, status: item.status === 'completed' ? 'pending' : 'completed' }
          : item
      )
    );
  };

  const resetPreview = () => {
    setMorning(INITIAL_MORNING);
    setLater(INITIAL_LATER);
    setOpenExplanationId(null);
  };

  const householdSize = familyProfile?.family_size || 1;
  const transportLabel = formatOptionLabel(
    TRANSPORT_OPTIONS,
    familyProfile?.transportation_preference || 'metro_transit'
  );

  return (
    <AppShell title="Daily Action Plan">
      <PlaceholderNotice
        phaseLabel="Decision Engine Next"
        title="My Plan Preview"
        description="Synced with your MongoDB family profile. Dynamic Python decision-engine rule evaluation and persisted checklist status arrive in the next phase."
      />

      <Card className="flex flex-col sm:flex-row sm:items-center justify-between gap-md">
        <div className="flex flex-col gap-xs">
          <h2 className="font-headline text-headline-md text-on-surface">Today&apos;s Recommendations</h2>
          <p className="font-body text-body-md text-on-surface-variant">
            Context: {householdSize}-member household · Commute: {transportLabel} · Sample AQI 138.
          </p>
        </div>
        <Button variant="primary" onClick={resetPreview} className="self-start sm:self-auto">
          <RefreshCw className="w-4 h-4" aria-hidden="true" />
          <span>Reset preview</span>
        </Button>
      </Card>

      {/* Morning Routine */}
      <section className="flex flex-col gap-md">
        <h3 className="font-headline text-title-lg text-on-surface">Morning Routine</h3>
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-lg">
          {morning.map((item) => {
            const isCompleted = item.status === 'completed';
            const isSkipped = item.status === 'skipped';
            const isExpanded = openExplanationId === item.id;

            return (
              <Card key={item.id} as="article" className="flex flex-col justify-between gap-lg">
                <div className="flex flex-col gap-sm">
                  <div className="flex items-center justify-between gap-sm flex-wrap">
                    <StatusBadge tone={item.tone} label={item.priority} showIcon={false} />
                    <span className="font-label text-label-sm text-on-surface-variant">{item.meta}</span>
                  </div>
                  <h4 className="font-title text-title-lg text-on-surface">{item.title}</h4>
                  <p className="font-body text-body-md text-on-surface-variant">
                    <strong className="text-on-surface">Reason:</strong> {item.reason}
                  </p>
                  <p className="font-body text-body-sm text-on-surface-variant">{item.detail}</p>
                  {isExpanded ? (
                    <div className="p-md rounded-md bg-primary-container/50 border border-tertiary/50 font-body text-body-sm text-on-surface">
                      {item.explanation}
                    </div>
                  ) : null}
                </div>

                <footer className="flex items-center justify-between gap-sm pt-md border-t border-outline-variant flex-wrap">
                  <Button
                    size="sm"
                    variant={isCompleted ? 'emerald' : 'soft'}
                    onClick={() => toggleMorningStatus(item.id, 'completed')}
                  >
                    {isCompleted ? 'Completed' : 'Mark as completed'}
                  </Button>
                  <div className="flex items-center gap-xs flex-wrap">
                    <Button
                      size="sm"
                      variant="ghost"
                      onClick={() => setOpenExplanationId(isExpanded ? null : item.id)}
                    >
                      {isExpanded ? 'Hide explanation' : 'View explanation'}
                    </Button>
                    <Button
                      size="sm"
                      variant="ghost"
                      onClick={() => toggleMorningStatus(item.id, 'skipped')}
                    >
                      {isSkipped ? 'Skipped' : 'Skip'}
                    </Button>
                  </div>
                </footer>
              </Card>
            );
          })}
        </div>
      </section>

      {/* Afternoon, Evening & Night */}
      <section className="grid grid-cols-1 md:grid-cols-3 gap-lg">
        {later.map((item) => {
          const isCompleted = item.status === 'completed';
          return (
            <Card key={item.id} as="article" className="flex flex-col justify-between gap-md">
              <div className="flex flex-col gap-sm">
                <span className="font-label text-label-sm text-secondary">{item.slot}</span>
                <h4 className="font-title text-title-lg text-on-surface">{item.title}</h4>
                <p className="font-body text-body-sm text-on-surface-variant">{item.desc}</p>
                <span className="font-label text-label-sm text-on-surface-variant">{item.meta}</span>
              </div>
              <Button
                variant={isCompleted ? 'emerald' : 'soft'}
                onClick={() => toggleLaterStatus(item.id)}
                className="w-full"
              >
                {isCompleted ? 'Completed' : 'Mark as completed'}
              </Button>
            </Card>
          );
        })}
      </section>
    </AppShell>
  );
}
