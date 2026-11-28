import { CheckCircle2, Trophy, Users } from 'lucide-react';
import { useState } from 'react';
import Button from '../components/common/Button';
import Card from '../components/common/Card';
import PlaceholderNotice from '../components/common/PlaceholderNotice';
import StatusBadge from '../components/common/StatusBadge';
import AppShell from '../components/layout/AppShell';

const INITIAL_CHALLENGES = [
  {
    id: 'car-free',
    title: 'Car-Free Commute Week',
    category: 'Sustainable Transit',
    participants: 142,
    progress: 75,
    target: '3 of 4 transit commutes logged',
    joined: true,
  },
  {
    id: 'hepa-evening',
    title: 'Clean Indoor Cooking Week',
    category: 'Indoor Air Quality',
    participants: 98,
    progress: 40,
    target: '2 of 5 exhaust-ventilated meals',
    joined: false,
  },
  {
    id: 'walk-window',
    title: 'Afternoon Clean-Window Walkers',
    category: 'Family Wellness',
    participants: 215,
    progress: 60,
    target: '3 of 5 afternoon walks completed',
    joined: false,
  },
];

export default function CommunityPage() {
  const [challenges, setChallenges] = useState(INITIAL_CHALLENGES);

  const toggleJoin = (id) => {
    setChallenges((prev) =>
      prev.map((c) =>
        c.id === id
          ? {
              ...c,
              joined: !c.joined,
              participants: c.joined ? c.participants - 1 : c.participants + 1,
            }
          : c
      )
    );
  };

  return (
    <AppShell title="Community Challenges">
      <PlaceholderNotice
        phaseLabel="Phase 1 Preview"
        title="Community Workspace Placeholder"
        description="Illustrative neighborhood challenges shown below. Real MongoDB challenge check-ins & collective impact aggregation activate in Phase 5."
      />

      <div className="grid grid-cols-1 md:grid-cols-3 gap-lg">
        <Card variant="tinted" className="flex flex-col gap-xs">
          <span className="font-label text-label-md text-secondary">Neighborhood Cohort</span>
          <span className="font-headline text-headline-md text-primary tabular-nums">455</span>
          <span className="font-body text-body-sm text-on-surface-variant">
            Sample active participants across 3 weekly challenges
          </span>
        </Card>
        <Card className="flex flex-col gap-xs">
          <span className="font-label text-label-md text-on-surface-variant">Joined Challenges</span>
          <span className="font-headline text-headline-md text-on-surface tabular-nums">
            {challenges.filter((c) => c.joined).length}
          </span>
          <span className="font-body text-body-sm text-on-surface-variant">
            Preview membership state
          </span>
        </Card>
        <Card className="flex flex-col gap-xs">
          <span className="font-label text-label-md text-on-surface-variant">Collective Goal</span>
          <span className="font-headline text-headline-md text-secondary tabular-nums">
            1,240 kg
          </span>
          <span className="font-body text-body-sm text-on-surface-variant">
            Sample estimated CO₂ avoided this month
          </span>
        </Card>
      </div>

      <section className="grid grid-cols-1 lg:grid-cols-3 gap-lg">
        {challenges.map((challenge) => (
          <Card key={challenge.id} as="article" className="flex flex-col justify-between gap-lg">
            <div className="flex flex-col gap-sm">
              <div className="flex items-center justify-between gap-sm flex-wrap">
                <StatusBadge tone="good" label={challenge.category} showIcon={false} />
                <span className="inline-flex items-center gap-xs font-label text-label-sm text-on-surface-variant">
                  <Users className="w-3.5 h-3.5" aria-hidden="true" />
                  <span className="tabular-nums">{challenge.participants}</span>
                </span>
              </div>
              <h2 className="font-title text-title-lg text-on-surface">{challenge.title}</h2>
              <p className="font-body text-body-sm text-on-surface-variant">{challenge.target}</p>
              <div className="flex flex-col gap-xs pt-xs">
                <div className="w-full h-2 rounded-full bg-surface-container-high overflow-hidden">
                  <div
                    className="h-2 rounded-full bg-secondary"
                    style={{ width: `${challenge.progress}%` }}
                  />
                </div>
                <span className="font-mono text-mono-sm text-on-surface-variant tabular-nums">
                  {challenge.progress}% sample progress
                </span>
              </div>
            </div>

            <Button
              variant={challenge.joined ? 'soft' : 'primary'}
              onClick={() => toggleJoin(challenge.id)}
              className="w-full"
            >
              {challenge.joined ? (
                <>
                  <CheckCircle2 className="w-4 h-4 text-secondary" aria-hidden="true" />
                  <span>Joined (Preview)</span>
                </>
              ) : (
                <>
                  <Trophy className="w-4 h-4" aria-hidden="true" />
                  <span>Join Challenge</span>
                </>
              )}
            </Button>
          </Card>
        ))}
      </section>
    </AppShell>
  );
}
