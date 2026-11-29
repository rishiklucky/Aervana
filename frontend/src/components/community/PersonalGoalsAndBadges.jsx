import { Award, Lock, Plus, Target, Trash2, Trophy } from 'lucide-react';
import Button from '../common/Button';
import Card from '../common/Card';

/** Split panel for creating/tracking personal sustainability goals and viewing unlocked badges. */
export default function PersonalGoalsAndBadges({
  categoryOptions,
  goalForm,
  setGoalForm,
  goals,
  achievements,
  busyId,
  onCreateGoal,
  onIncrementGoal,
  onDeleteGoal,
}) {
  return (
    <div className="grid grid-cols-1 xl:grid-cols-12 gap-xl items-start">
      <Card className="xl:col-span-6 space-y-md min-w-0">
        <div className="flex items-center gap-sm">
          <Target className="w-5 h-5 text-secondary shrink-0" aria-hidden="true" />
          <h2 className="font-headline text-headline-sm text-primary">Personal Goals</h2>
        </div>

        <form onSubmit={onCreateGoal} className="space-y-sm rounded-lg border border-outline-variant bg-surface p-md">
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-sm">
            <input
              type="text"
              required
              maxLength={100}
              value={goalForm.title}
              onChange={(e) => setGoalForm((p) => ({ ...p, title: e.target.value }))}
              placeholder="Goal title (e.g., Bike 5 local errands)"
              aria-label="New goal title"
              className="min-h-[44px] px-md py-xs rounded bg-surface-container-lowest border border-outline-variant text-body-sm"
            />
            <select
              value={goalForm.category}
              onChange={(e) => setGoalForm((p) => ({ ...p, category: e.target.value }))}
              aria-label="Goal category"
              className="min-h-[44px] px-md py-xs rounded bg-surface-container-lowest border border-outline-variant text-body-sm"
            >
              {categoryOptions.map((c) => (
                <option key={c.value} value={c.value}>
                  {c.label}
                </option>
              ))}
            </select>
          </div>
          <div className="flex flex-wrap items-center gap-sm">
            <input
              type="number"
              min={1}
              max={200}
              value={goalForm.target_value}
              onChange={(e) =>
                setGoalForm((p) => ({ ...p, target_value: parseInt(e.target.value || '1', 10) }))
              }
              aria-label="Goal target count"
              className="w-24 min-h-[44px] px-md py-xs rounded bg-surface-container-lowest border border-outline-variant text-body-sm"
            />
            <input
              type="text"
              maxLength={30}
              value={goalForm.unit}
              onChange={(e) => setGoalForm((p) => ({ ...p, unit: e.target.value }))}
              placeholder="Unit (e.g., trips)"
              aria-label="Goal unit"
              className="flex-1 min-w-[110px] min-h-[44px] px-md py-xs rounded bg-surface-container-lowest border border-outline-variant text-body-sm"
            />
            <Button type="submit" size="sm" disabled={busyId === 'goal_create'}>
              <Plus className="w-4 h-4 shrink-0" aria-hidden="true" />
              <span>Add Goal</span>
            </Button>
          </div>
        </form>

        {goals.length === 0 ? (
          <p className="font-body text-body-sm text-on-surface-variant">
            Create your first personal sustainability goal above to track progress alongside challenges.
          </p>
        ) : (
          <div className="space-y-sm">
            {goals.map((g) => (
              <div
                key={g.id}
                className="rounded-lg border border-outline-variant bg-surface p-md space-y-xs"
              >
                <div className="flex items-start justify-between gap-sm">
                  <div className="min-w-0">
                    <p className="font-title text-title-md text-primary break-words">{g.title}</p>
                    <p className="font-mono text-body-sm text-on-surface-variant">
                      {g.current_value} / {g.target_value} {g.unit} ({g.progress_pct}%)
                    </p>
                  </div>
                  <div className="flex items-center gap-xs shrink-0">
                    <Button
                      type="button"
                      size="sm"
                      variant={g.completed ? 'ghost' : 'secondary'}
                      disabled={busyId === `goal_${g.id}`}
                      onClick={() => onIncrementGoal(g.id)}
                    >
                      {g.completed ? 'Done' : '+1'}
                    </Button>
                    <button
                      type="button"
                      aria-label={`Delete goal ${g.title}`}
                      disabled={busyId === `goal_del_${g.id}`}
                      onClick={() => onDeleteGoal(g.id)}
                      className="min-h-[44px] min-w-[44px] lg:min-h-[36px] lg:min-w-[36px] flex items-center justify-center rounded text-on-surface-variant hover:text-critical-red focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-secondary"
                    >
                      <Trash2 className="w-4 h-4" />
                    </button>
                  </div>
                </div>
                <div
                  role="progressbar"
                  aria-label={`${g.title} progress`}
                  aria-valuenow={g.progress_pct}
                  aria-valuemin={0}
                  aria-valuemax={100}
                  className="w-full h-2 rounded-full bg-surface-container-high overflow-hidden"
                >
                  <div
                    className="h-2 rounded-full bg-secondary transition-all duration-300"
                    style={{ width: `${g.progress_pct}%` }}
                  />
                </div>
              </div>
            ))}
          </div>
        )}
      </Card>

      <Card className="xl:col-span-6 space-y-md min-w-0">
        <div className="flex items-center gap-sm">
          <Award className="w-5 h-5 text-secondary shrink-0" aria-hidden="true" />
          <h2 className="font-headline text-headline-sm text-primary">Achievement Badges</h2>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-sm">
          {achievements.map((badge) => (
            <div
              key={badge.id}
              className={`rounded-lg border p-md space-y-xs ${
                badge.unlocked
                  ? 'border-tertiary bg-primary-container/50'
                  : 'border-outline-variant bg-surface opacity-85'
              }`}
            >
              <div className="flex items-center justify-between gap-xs">
                <span className="font-title text-title-md text-primary flex items-center gap-xs">
                  {badge.unlocked ? (
                    <Trophy className="w-4 h-4 text-secondary shrink-0" aria-hidden="true" />
                  ) : (
                    <Lock className="w-4 h-4 text-on-surface-variant shrink-0" aria-hidden="true" />
                  )}
                  {badge.title}
                </span>
                <span className="font-mono text-label-sm text-on-surface-variant">
                  {badge.progress_label}
                </span>
              </div>
              <p className="font-body text-body-sm text-on-surface-variant break-words">
                {badge.description}
              </p>
              <p className="font-label text-label-sm text-on-surface-variant">{badge.criteria}</p>
            </div>
          ))}
        </div>
      </Card>
    </div>
  );
}
