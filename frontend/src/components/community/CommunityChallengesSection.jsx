import { Plus, Users } from 'lucide-react';
import Button from '../common/Button';
import Card from '../common/Card';
import StatusBadge from '../common/StatusBadge';

/** Real community sustainability challenges grid with join/leave and progress actions. */
export default function CommunityChallengesSection({
  challenges,
  busyId,
  onToggleChallenge,
  onLogProgress,
}) {
  return (
    <section className="space-y-md">
      <div className="flex items-center justify-between gap-sm flex-wrap">
        <h2 className="font-headline text-headline-sm text-primary">
          Community Sustainability Challenges
        </h2>
        <span className="font-body text-body-sm text-on-surface-variant">
          Real database participant counts · Join and log progress daily
        </span>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-lg">
        {challenges.map((chal) => (
          <Card key={chal.id} as="article" className="flex flex-col justify-between gap-md">
            <div className="space-y-sm">
              <div className="flex items-center justify-between gap-sm flex-wrap">
                <StatusBadge
                  tone={chal.completed ? 'good' : 'info'}
                  label={chal.category_label}
                  showIcon={false}
                />
                <span className="inline-flex items-center gap-xs font-label text-label-sm text-on-surface-variant">
                  <Users className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />
                  <span className="tabular-nums">
                    {chal.participant_count} participant{chal.participant_count === 1 ? '' : 's'}
                  </span>
                </span>
              </div>

              <h3 className="font-title text-title-lg text-primary break-words">{chal.title}</h3>
              <p className="font-body text-body-sm text-on-surface-variant break-words">
                {chal.description}
              </p>

              <div className="space-y-xs pt-xs">
                <div className="flex justify-between font-mono text-body-sm text-on-surface-variant">
                  <span>
                    {chal.progress_count} / {chal.target_count} {chal.unit}
                  </span>
                  <span>{chal.progress_pct}%</span>
                </div>
                <div
                  role="progressbar"
                  aria-label={`${chal.title} progress`}
                  aria-valuenow={chal.progress_pct}
                  aria-valuemin={0}
                  aria-valuemax={100}
                  className="w-full h-2 rounded-full bg-surface-container-high overflow-hidden"
                >
                  <div
                    className="h-2 rounded-full bg-secondary transition-all duration-300"
                    style={{ width: `${chal.progress_pct}%` }}
                  />
                </div>
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-sm pt-xs border-t border-outline-variant">
              <Button
                type="button"
                size="sm"
                variant={chal.joined ? 'ghost' : 'primary'}
                disabled={busyId === chal.id}
                onClick={() => onToggleChallenge(chal)}
                className="flex-1"
              >
                {chal.joined ? 'Leave' : 'Join Challenge'}
              </Button>
              {chal.joined && (
                <Button
                  type="button"
                  size="sm"
                  variant="secondary"
                  disabled={busyId === `prog_${chal.id}`}
                  onClick={() => onLogProgress(chal)}
                >
                  <Plus className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />
                  <span>+1 Log</span>
                </Button>
              )}
            </div>
          </Card>
        ))}
      </div>
    </section>
  );
}
