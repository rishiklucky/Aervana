import {
  AlertTriangle,
  Award,
  BarChart3,
  CheckCircle2,
  ClipboardList,
  History,
  Leaf,
  Lock,
  Plus,
  RefreshCw,
  Target,
  Trash2,
  Trophy,
  Users,
} from 'lucide-react';
import { useCallback, useEffect, useState } from 'react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import {
  createPersonalGoal,
  createSustainabilityLog,
  deletePersonalGoal,
  fetchCommunityOverview,
  joinCommunityChallenge,
  leaveCommunityChallenge,
  recordChallengeProgress,
  updatePersonalGoalProgress,
} from '../api/communityApi';
import Button from '../components/common/Button';
import Card from '../components/common/Card';
import StatusBadge from '../components/common/StatusBadge';
import AppShell from '../components/layout/AppShell';

const CATEGORY_OPTIONS = [
  { value: 'active_travel', label: 'Walk / cycle short trips' },
  { value: 'low_carbon_commute', label: 'Avoid unnecessary car journeys' },
  { value: 'energy_saving', label: 'Reduce electricity consumption' },
  { value: 'zero_waste', label: 'Adopt reusable products' },
  { value: 'daily_habits', label: 'Sustainable daily actions' },
];

export default function CommunityPage() {
  const [overview, setOverview] = useState(null);
  const [loading, setLoading] = useState(true);
  const [busyId, setBusyId] = useState(null);
  const [error, setError] = useState(null);
  const [chartWindow, setChartWindow] = useState('weekly');

  const [goalForm, setGoalForm] = useState({
    title: '',
    category: 'active_travel',
    target_value: 5,
    unit: 'trips',
  });
  const [logForm, setLogForm] = useState({
    title: '',
    activity_type: 'active_travel',
    units: 1,
  });

  const loadOverview = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await fetchCommunityOverview();
      setOverview(data);
    } catch (err) {
      setError(err?.message || 'Unable to load community challenges and analytics.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadOverview();
  }, [loadOverview]);

  const handleToggleChallenge = async (chal) => {
    setBusyId(chal.id);
    setError(null);
    try {
      if (chal.joined) {
        await leaveCommunityChallenge(chal.id);
      } else {
        await joinCommunityChallenge(chal.id);
      }
      await loadOverview();
    } catch (err) {
      setError(err?.message || 'Could not update challenge participation.');
    } finally {
      setBusyId(null);
    }
  };

  const handleLogChallengeProgress = async (chal) => {
    setBusyId(`prog_${chal.id}`);
    setError(null);
    try {
      await recordChallengeProgress(chal.id, 1);
      await loadOverview();
    } catch (err) {
      setError(err?.message || 'Could not record challenge progress.');
    } finally {
      setBusyId(null);
    }
  };

  const handleCreateGoal = async (e) => {
    e.preventDefault();
    if (goalForm.title.trim().length < 2) return;
    setBusyId('goal_create');
    setError(null);
    try {
      await createPersonalGoal({
        title: goalForm.title.trim(),
        category: goalForm.category,
        target_value: Number(goalForm.target_value || 5),
        unit: goalForm.unit.trim() || 'actions',
      });
      setGoalForm({ title: '', category: 'active_travel', target_value: 5, unit: 'trips' });
      await loadOverview();
    } catch (err) {
      setError(err?.message || 'Could not create goal.');
    } finally {
      setBusyId(null);
    }
  };

  const handleIncrementGoal = async (goalId) => {
    setBusyId(`goal_${goalId}`);
    setError(null);
    try {
      await updatePersonalGoalProgress(goalId, { increment: 1 });
      await loadOverview();
    } catch (err) {
      setError(err?.message || 'Could not update goal progress.');
    } finally {
      setBusyId(null);
    }
  };

  const handleDeleteGoal = async (goalId) => {
    setBusyId(`goal_del_${goalId}`);
    setError(null);
    try {
      await deletePersonalGoal(goalId);
      await loadOverview();
    } catch (err) {
      setError(err?.message || 'Could not delete goal.');
    } finally {
      setBusyId(null);
    }
  };

  const handleCreateLog = async (e) => {
    e.preventDefault();
    if (logForm.title.trim().length < 2) return;
    setBusyId('log_create');
    setError(null);
    try {
      await createSustainabilityLog({
        title: logForm.title.trim(),
        activity_type: logForm.activity_type,
        units: Number(logForm.units || 1),
      });
      setLogForm({ title: '', activity_type: 'active_travel', units: 1 });
      await loadOverview();
    } catch (err) {
      setError(err?.message || 'Could not record sustainability activity.');
    } finally {
      setBusyId(null);
    }
  };

  const summary = overview?.summary;
  const challenges = overview?.challenges || [];
  const goals = overview?.goals || [];
  const achievements = overview?.achievements || [];
  const activityHistory = overview?.activity_history || [];
  const recHistory = overview?.recommendation_history || [];
  const chartData =
    chartWindow === 'weekly'
      ? overview?.weekly_progress || []
      : overview?.monthly_progress || [];

  return (
    <AppShell title="Community, Challenges & Analytics">
      {error && (
        <Card
          variant="ivory"
          role="alert"
          className="border-warning-orange/50 flex flex-col sm:flex-row sm:items-center justify-between gap-md"
        >
          <div className="flex items-start gap-sm">
            <AlertTriangle className="w-5 h-5 text-warning-orange shrink-0 mt-0.5" aria-hidden="true" />
            <p className="font-body text-body-sm text-on-surface break-words">{error}</p>
          </div>
          <Button variant="secondary" size="sm" onClick={loadOverview}>
            <RefreshCw className="w-4 h-4 shrink-0" aria-hidden="true" />
            <span>Retry</span>
          </Button>
        </Card>
      )}

      {/* Honest Stored Analytics Summary KPIs */}
      <section className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-lg">
        <Card variant="tinted" className="flex flex-col gap-xs">
          <span className="font-label text-label-md text-secondary">Completed Actions</span>
          <span className="font-headline text-headline-md text-primary tabular-nums">
            {summary ? `${summary.completed_actions_total} / ${summary.total_plan_actions}` : '—'}
          </span>
          <span className="font-body text-body-sm text-on-surface-variant">
            {summary ? `${summary.action_completion_rate_pct}% My Plan completion` : 'Loading stored data'}
          </span>
        </Card>

        <Card className="flex flex-col gap-xs">
          <span className="font-label text-label-md text-on-surface-variant">Challenge Cohort</span>
          <span className="font-headline text-headline-md text-primary tabular-nums">
            {summary ? `${summary.challenges_joined} joined` : '—'}
          </span>
          <span className="font-body text-body-sm text-on-surface-variant">
            {summary
              ? `${summary.challenges_completed} completed · ${summary.community_participants_total} real cohort check-in(s)`
              : 'Persisted participation'}
          </span>
        </Card>

        <Card className="flex flex-col gap-xs">
          <span className="font-label text-label-md text-on-surface-variant">Personal Goals</span>
          <span className="font-headline text-headline-md text-primary tabular-nums">
            {summary ? `${summary.goals_completed} / ${summary.goals_total}` : '—'}
          </span>
          <span className="font-body text-body-sm text-on-surface-variant">
            Custom sustainability targets met
          </span>
        </Card>

        <Card className="flex flex-col gap-xs">
          <span className="font-label text-label-md text-secondary">Verified Est. CO₂e Saved</span>
          <span className="font-headline text-headline-md text-secondary tabular-nums">
            {summary ? `${summary.total_verified_co2_saved_kg} kg` : '—'}
          </span>
          <span className="font-body text-body-sm text-on-surface-variant">
            {summary
              ? `${summary.co2_from_actions_kg} kg plans + ${summary.co2_from_logs_kg} kg logs`
              : 'From completed actions & logs'}
          </span>
        </Card>
      </section>

      {/* Weekly & Monthly Progress Chart */}
      <Card className="space-y-md">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-sm">
          <div className="flex items-center gap-sm">
            <BarChart3 className="w-5 h-5 text-secondary shrink-0" aria-hidden="true" />
            <div>
              <h2 className="font-headline text-headline-sm text-primary">
                Weekly & Monthly Activity Analytics
              </h2>
              <p className="font-body text-body-sm text-on-surface-variant">
                Tracked directly from your completed daily plan items and logged sustainable habits
              </p>
            </div>
          </div>
          <div className="flex items-center gap-xs">
            <Button
              type="button"
              size="sm"
              variant={chartWindow === 'weekly' ? 'primary' : 'secondary'}
              onClick={() => setChartWindow('weekly')}
            >
              Weekly (7 Days)
            </Button>
            <Button
              type="button"
              size="sm"
              variant={chartWindow === 'monthly' ? 'primary' : 'secondary'}
              onClick={() => setChartWindow('monthly')}
            >
              Monthly (4 Weeks)
            </Button>
          </div>
        </div>

        <div className="w-full h-60 min-w-0">
          {loading && !overview ? (
            <div className="h-full flex items-center justify-center font-body text-body-sm text-on-surface-variant">
              Loading progress chart...
            </div>
          ) : (
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={chartData} margin={{ top: 8, right: 8, left: 0, bottom: 8 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E6EAE6" vertical={false} />
                <XAxis dataKey="label" tick={{ fontSize: 11, fill: '#47524E' }} />
                <YAxis tick={{ fontSize: 11, fill: '#47524E' }} width={34} />
                <Tooltip />
                <Bar
                  dataKey="completed_actions"
                  name="Completed Plan Actions"
                  fill="#123C32"
                  radius={[4, 4, 0, 0]}
                />
                <Bar
                  dataKey="activity_checkins"
                  name="Sustainable Check-ins"
                  fill="#1E6F56"
                  radius={[4, 4, 0, 0]}
                />
                <Bar
                  dataKey="co2_saved_kg"
                  name="Verified CO₂e Saved (kg)"
                  fill="#8AB09E"
                  radius={[4, 4, 0, 0]}
                />
              </BarChart>
            </ResponsiveContainer>
          )}
        </div>
      </Card>

      {/* Community Challenges Catalog */}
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
                  <div className="w-full h-2 rounded-full bg-surface-container-high overflow-hidden">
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
                  onClick={() => handleToggleChallenge(chal)}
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
                    onClick={() => handleLogChallengeProgress(chal)}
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

      {/* Personal Goals & Achievement Badges Split */}
      <div className="grid grid-cols-1 xl:grid-cols-12 gap-xl items-start">
        {/* Goal Management */}
        <Card className="xl:col-span-6 space-y-md min-w-0">
          <div className="flex items-center gap-sm">
            <Target className="w-5 h-5 text-secondary shrink-0" aria-hidden="true" />
            <h2 className="font-headline text-headline-sm text-primary">Personal Goals</h2>
          </div>

          <form onSubmit={handleCreateGoal} className="space-y-sm rounded-lg border border-outline-variant bg-surface p-md">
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
                {CATEGORY_OPTIONS.map((c) => (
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
                        onClick={() => handleIncrementGoal(g.id)}
                      >
                        {g.completed ? 'Done' : '+1'}
                      </Button>
                      <button
                        type="button"
                        aria-label={`Delete goal ${g.title}`}
                        disabled={busyId === `goal_del_${g.id}`}
                        onClick={() => handleDeleteGoal(g.id)}
                        className="min-h-[44px] min-w-[44px] lg:min-h-[36px] lg:min-w-[36px] flex items-center justify-center rounded text-on-surface-variant hover:text-critical-red focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-secondary"
                      >
                        <Trash2 className="w-4 h-4" />
                      </button>
                    </div>
                  </div>
                  <div className="w-full h-2 rounded-full bg-surface-container-high overflow-hidden">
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

        {/* Achievement Badges */}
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

      {/* Activity History & Recommendation History */}
      <div className="grid grid-cols-1 xl:grid-cols-12 gap-xl items-start">
        <Card className="xl:col-span-7 space-y-md min-w-0">
          <div className="flex items-center gap-sm">
            <ClipboardList className="w-5 h-5 text-secondary shrink-0" aria-hidden="true" />
            <h2 className="font-headline text-headline-sm text-primary">
              Sustainable Activity History
            </h2>
          </div>

          <form onSubmit={handleCreateLog} className="flex flex-col sm:flex-row gap-sm">
            <input
              type="text"
              required
              maxLength={100}
              value={logForm.title}
              onChange={(e) => setLogForm((p) => ({ ...p, title: e.target.value }))}
              placeholder="Log custom eco-action (e.g., Walked to grocery)"
              aria-label="Activity check-in description"
              className="flex-1 min-h-[44px] px-md py-xs rounded bg-surface border border-outline-variant text-body-sm"
            />
            <select
              value={logForm.activity_type}
              onChange={(e) => setLogForm((p) => ({ ...p, activity_type: e.target.value }))}
              aria-label="Activity type"
              className="min-h-[44px] px-md py-xs rounded bg-surface border border-outline-variant text-body-sm"
            >
              {CATEGORY_OPTIONS.map((c) => (
                <option key={c.value} value={c.value}>
                  {c.label}
                </option>
              ))}
            </select>
            <Button type="submit" size="sm" disabled={busyId === 'log_create'}>
              Log Check-in
            </Button>
          </form>

          {activityHistory.length === 0 ? (
            <p className="font-body text-body-sm text-on-surface-variant">
              No logged sustainable check-ins yet. Join a challenge or log an activity above.
            </p>
          ) : (
            <div className="space-y-xs">
              {activityHistory.map((item) => (
                <div
                  key={item.id}
                  className="rounded-md border border-outline-variant bg-surface p-sm flex items-center justify-between gap-sm flex-wrap"
                >
                  <div className="min-w-0">
                    <p className="font-title text-title-md text-primary break-words">{item.title}</p>
                    <p className="font-body text-body-sm text-on-surface-variant">{item.date}</p>
                  </div>
                  <span className="inline-flex items-center gap-xs font-mono text-body-sm text-secondary font-semibold shrink-0">
                    <Leaf className="w-3.5 h-3.5" aria-hidden="true" />
                    +{item.co2_saved_kg} kg CO₂e
                  </span>
                </div>
              ))}
            </div>
          )}
        </Card>

        <Card className="xl:col-span-5 space-y-md min-w-0">
          <div className="flex items-center gap-sm">
            <History className="w-5 h-5 text-secondary shrink-0" aria-hidden="true" />
            <h2 className="font-headline text-headline-sm text-primary">Recommendation History</h2>
          </div>

          {recHistory.length === 0 ? (
            <p className="font-body text-body-sm text-on-surface-variant">
              Visit My Plan to generate and complete daily environmental actions.
            </p>
          ) : (
            <div className="space-y-xs">
              {recHistory.map((entry) => (
                <div
                  key={entry.id}
                  className="rounded-md border border-outline-variant bg-surface p-md space-y-xs"
                >
                  <div className="flex items-center justify-between gap-sm">
                    <span className="font-title text-title-md text-primary">{entry.plan_date}</span>
                    <StatusBadge
                      tone={entry.completion_rate_pct >= 50 ? 'good' : 'info'}
                      label={`${entry.completed}/${entry.total} (${entry.completion_rate_pct}%)`}
                      showIcon={false}
                    />
                  </div>
                  <p className="font-body text-body-sm text-on-surface-variant truncate">
                    {entry.location_name}
                  </p>
                  <p className="font-body text-body-sm text-on-surface-variant">
                    {entry.aqi_value != null ? `AQI ${entry.aqi_value} · ${entry.aqi_category}` : entry.aqi_category}
                  </p>
                </div>
              ))}
            </div>
          )}

          {overview?.honesty_note && (
            <p className="pt-sm border-t border-outline-variant font-body text-body-sm text-on-surface-variant flex items-start gap-xs">
              <CheckCircle2 className="w-4 h-4 text-secondary shrink-0 mt-0.5" aria-hidden="true" />
              <span>{overview.honesty_note}</span>
            </p>
          )}
        </Card>
      </div>
    </AppShell>
  );
}
