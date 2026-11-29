import { AlertTriangle, RefreshCw } from 'lucide-react';
import { useCallback, useEffect, useState } from 'react';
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
import CommunityChallengesSection from '../components/community/CommunityChallengesSection';
import CommunityChartsCard from '../components/community/CommunityChartsCard';
import CommunityHistorySection from '../components/community/CommunityHistorySection';
import PersonalGoalsAndBadges from '../components/community/PersonalGoalsAndBadges';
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

      <section aria-label="Stored sustainability KPIs" className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-lg">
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

      <CommunityChartsCard
        chartWindow={chartWindow}
        onChangeWindow={setChartWindow}
        loading={loading}
        hasOverview={Boolean(overview)}
        chartData={chartData}
      />

      <CommunityChallengesSection
        challenges={overview?.challenges || []}
        busyId={busyId}
        onToggleChallenge={handleToggleChallenge}
        onLogProgress={handleLogChallengeProgress}
      />

      <PersonalGoalsAndBadges
        categoryOptions={CATEGORY_OPTIONS}
        goalForm={goalForm}
        setGoalForm={setGoalForm}
        goals={overview?.goals || []}
        achievements={overview?.achievements || []}
        busyId={busyId}
        onCreateGoal={handleCreateGoal}
        onIncrementGoal={handleIncrementGoal}
        onDeleteGoal={handleDeleteGoal}
      />

      <CommunityHistorySection
        categoryOptions={CATEGORY_OPTIONS}
        logForm={logForm}
        setLogForm={setLogForm}
        busyId={busyId}
        activityHistory={overview?.activity_history || []}
        recHistory={overview?.recommendation_history || []}
        honestyNote={overview?.honesty_note}
        onCreateLog={handleCreateLog}
      />
    </AppShell>
  );
}
