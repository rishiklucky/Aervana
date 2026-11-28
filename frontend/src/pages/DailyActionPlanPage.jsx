import {
  AlertTriangle,
  CalendarClock,
  CheckCircle2,
  Compass,
  History,
  Home,
  Leaf,
  RefreshCw,
  SlidersHorizontal,
  Sparkles,
  Sun,
} from 'lucide-react';
import { useCallback, useEffect, useMemo, useState } from 'react';
import {
  explainPlanAction,
  fetchActionPlanHistory,
  fetchTodayActionPlan,
  refreshActionPlan,
  updateActionStatus,
} from '../api/actionPlanApi';
import RecommendationCard from '../components/action-plan/RecommendationCard';
import Button from '../components/common/Button';
import Card from '../components/common/Card';
import StatusBadge from '../components/common/StatusBadge';
import AppShell from '../components/layout/AppShell';
import { useAuth } from '../context/AuthContext';

const TIME_FILTERS = [
  { id: 'all', label: 'All Times' },
  { id: 'morning', label: 'Morning' },
  { id: 'afternoon', label: 'Afternoon' },
  { id: 'evening', label: 'Evening' },
];

const GROUP_FILTERS = [
  { id: 'all', label: 'All Focuses', Icon: SlidersHorizontal },
  { id: 'indoor', label: 'Indoor Air', Icon: Home },
  { id: 'outdoor', label: 'Outdoor Activity', Icon: Sun },
  { id: 'travel', label: 'Travel', Icon: Compass },
  { id: 'sustainability', label: 'Sustainability', Icon: Leaf },
];

export default function DailyActionPlanPage() {
  const { user } = useAuth();
  const activeLoc = user?.active_location;

  const [plan, setPlan] = useState(null);
  const [history, setHistory] = useState([]);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState(null);
  const [timeFilter, setTimeFilter] = useState('all');
  const [groupFilter, setGroupFilter] = useState('all');
  const [updatingId, setUpdatingId] = useState(null);
  const [explainingId, setExplainingId] = useState(null);
  const [explanationsById, setExplanationsById] = useState({});
  const [explainErrorsById, setExplainErrorsById] = useState({});

  const loadPlanAndHistory = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [todayData, historyData] = await Promise.all([
        fetchTodayActionPlan({
          lat: activeLoc?.lat,
          lon: activeLoc?.lon,
          locationName: activeLoc?.name,
        }),
        fetchActionPlanHistory(7).catch(() => []),
      ]);
      setPlan(todayData);
      setHistory(Array.isArray(historyData) ? historyData : []);
    } catch (err) {
      setError(err?.message || 'Unable to load your daily action plan.');
    } finally {
      setLoading(false);
    }
  }, [activeLoc?.lat, activeLoc?.lon, activeLoc?.name]);

  useEffect(() => {
    loadPlanAndHistory();
  }, [loadPlanAndHistory]);

  const handleRefresh = async () => {
    setRefreshing(true);
    setError(null);
    try {
      const updated = await refreshActionPlan({
        lat: activeLoc?.lat,
        lon: activeLoc?.lon,
        locationName: activeLoc?.name,
      });
      setPlan(updated);
      const historyData = await fetchActionPlanHistory(7).catch(() => history);
      setHistory(Array.isArray(historyData) ? historyData : history);
    } catch (err) {
      setError(err?.message || 'Unable to refresh your action plan.');
    } finally {
      setRefreshing(false);
    }
  };

  const handleStatusChange = async (actionId, nextStatus) => {
    if (!plan?.id) return;
    setUpdatingId(actionId);
    setError(null);
    try {
      const updatedPlan = await updateActionStatus(plan.id, actionId, nextStatus);
      setPlan(updatedPlan);
      setHistory((prev) =>
        prev.map((h) =>
          h.id === updatedPlan.id
            ? { ...h, completion_summary: updatedPlan.completion_summary }
            : h
        )
      );
    } catch (err) {
      setError(err?.message || 'Could not update recommendation status.');
    } finally {
      setUpdatingId(null);
    }
  };

  const handleExplain = async (actionId) => {
    if (!plan?.id) return;
    setExplainingId(actionId);
    setExplainErrorsById((prev) => {
      const next = { ...prev };
      delete next[actionId];
      return next;
    });
    setError(null);
    try {
      const resp = await explainPlanAction(plan.id, actionId);
      setExplanationsById((prev) => ({ ...prev, [actionId]: resp }));
      setPlan((prev) => {
        if (!prev) return prev;
        return {
          ...prev,
          recommendations: (prev.recommendations || []).map((rec) =>
            rec.id === actionId
              ? {
                  ...rec,
                  ai_explanation: resp.explanation,
                  practical_alternatives: resp.practical_alternatives || [],
                  ai_model: resp.ai_model || rec.ai_model || null,
                  ai_enhanced:
                    resp.ai_provider_status === 'gemini_validated' ? true : rec.ai_enhanced,
                }
              : rec
          ),
        };
      });
    } catch (err) {
      const msg = err?.message || 'Could not generate a personalized explanation.';
      setExplainErrorsById((prev) => ({ ...prev, [actionId]: msg }));
      setError(msg);
    } finally {
      setExplainingId(null);
    }
  };

  const filteredItems = useMemo(() => {
    const items = plan?.recommendations || [];
    return items.filter((item) => {
      const matchesTime = timeFilter === 'all' || item.time_slot === timeFilter;
      const matchesGroup = groupFilter === 'all' || item.activity_group === groupFilter;
      return matchesTime && matchesGroup;
    });
  }, [plan, timeFilter, groupFilter]);

  const completion = plan?.completion_summary || {
    total: 0,
    completed: 0,
    skipped: 0,
    pending: 0,
    completion_rate_pct: 0,
  };

  const freshness = plan?.data_freshness;
  const envInfo = plan?.supporting_environmental_info;

  return (
    <AppShell title="My Daily Action Plan">
      {error && (
        <Card
          variant="ivory"
          role="alert"
          className="border-warning-orange/50 flex flex-col sm:flex-row sm:items-center justify-between gap-md"
        >
          <div className="flex items-start gap-sm">
            <AlertTriangle className="w-5 h-5 text-warning-orange shrink-0 mt-0.5" aria-hidden="true" />
            <div className="min-w-0">
              <p className="font-title text-title-md text-on-surface">Plan update issue</p>
              <p className="font-body text-body-sm text-on-surface-variant break-words">{error}</p>
            </div>
          </div>
          <Button variant="secondary" size="sm" onClick={loadPlanAndHistory}>
            <RefreshCw className="w-4 h-4 shrink-0" aria-hidden="true" />
            <span>Retry</span>
          </Button>
        </Card>
      )}

      {/* Hero Plan Summary */}
      <Card variant="elevated" className="space-y-lg">
        <div className="flex flex-col gap-md lg:flex-row lg:items-start lg:justify-between">
          <div className="min-w-0 space-y-sm">
            <div className="flex flex-wrap items-center gap-sm">
              <StatusBadge
                tone={
                  freshness?.status === 'live'
                    ? 'good'
                    : freshness?.status === 'stale'
                      ? 'moderate'
                      : freshness?.status === 'missing'
                        ? 'sensitive'
                        : 'info'
                }
                label={freshness?.label || 'Preparing plan telemetry'}
              />
              <span className="inline-flex items-center gap-xs rounded-full bg-surface-container-low px-sm py-xs font-label text-label-sm text-primary">
                <Sparkles className="w-3.5 h-3.5 text-secondary shrink-0" aria-hidden="true" />
                {plan?.ai_provider_status === 'gemini_validated'
                  ? `Gemini Personalized${plan?.ai_model ? ` (${plan.ai_model})` : ''}`
                  : 'Deterministic Context Engine'}
              </span>
              {envInfo?.aqi_value != null && (
                <span className="inline-flex items-center gap-xs rounded-full bg-primary-container px-sm py-xs font-label text-label-sm text-on-primary-container">
                  AQI {envInfo.aqi_value} · {envInfo.aqi_category}
                </span>
              )}
            </div>

            <h2 className="font-headline text-headline-md text-primary break-words">
              {plan?.location_name || activeLoc?.name || 'Personalized Daily Guidance'}
            </h2>
            <p className="font-body text-body-md text-on-surface-variant max-w-3xl break-words">
              {loading && !plan
                ? 'Evaluating live pollution levels, weather dispersion, household age groups, and commute habits...'
                : plan?.plan_summary}
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-sm shrink-0">
            <Button
              variant="secondary"
              size="sm"
              disabled={refreshing || loading}
              onClick={handleRefresh}
            >
              <RefreshCw
                className={`w-4 h-4 shrink-0 ${refreshing ? 'animate-spin' : ''}`}
                aria-hidden="true"
              />
              <span>{refreshing ? 'Refreshing...' : 'Refresh Plan'}</span>
            </Button>
            <Button to="/settings" variant="ghost" size="sm">
              Adjust Household Context
            </Button>
          </div>
        </div>

        {/* Context Highlights + Completion Progress Bar */}
        <div className="grid grid-cols-1 gap-md border-t border-outline-variant pt-md lg:grid-cols-12 lg:items-center">
          <div className="lg:col-span-8 flex flex-wrap gap-xs sm:gap-sm min-w-0">
            {(plan?.context_highlights || []).map((badge) => (
              <span
                key={badge}
                className="rounded-md border border-outline-variant bg-surface px-sm py-xs font-body text-body-sm text-on-surface-variant break-words"
              >
                {badge}
              </span>
            ))}
          </div>

          <div className="lg:col-span-4 space-y-xs rounded-lg border border-outline-variant bg-surface p-md">
            <div className="flex items-center justify-between gap-sm font-title text-title-md text-primary">
              <span className="inline-flex items-center gap-xs">
                <CheckCircle2 className="w-4 h-4 text-secondary shrink-0" aria-hidden="true" />
                Daily Progress
              </span>
              <span>
                {completion.completed}/{completion.total} ({completion.completion_rate_pct}%)
              </span>
            </div>
            <div className="h-2 w-full overflow-hidden rounded-full bg-surface-container-high">
              <div
                className="h-full rounded-full bg-secondary transition-all duration-300"
                style={{ width: `${completion.completion_rate_pct}%` }}
              />
            </div>
            <p className="font-body text-body-sm text-on-surface-variant">
              {completion.pending} remaining · {completion.skipped} skipped
            </p>
          </div>
        </div>
      </Card>

      {/* Time-of-Day & Activity Group Filters */}
      <Card className="space-y-md">
        <div className="flex flex-col gap-md lg:flex-row lg:items-center lg:justify-between">
          <div className="space-y-xs">
            <p className="font-label text-label-sm uppercase tracking-wider text-on-surface-variant">
              Daily Timeline
            </p>
            <div className="flex flex-wrap gap-xs">
              {TIME_FILTERS.map((tab) => {
                const active = timeFilter === tab.id;
                return (
                  <button
                    key={tab.id}
                    type="button"
                    aria-pressed={active}
                    onClick={() => setTimeFilter(tab.id)}
                    className={`inline-flex min-h-[44px] lg:min-h-[38px] items-center gap-xs rounded-full px-md py-xs font-label text-label-lg transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-secondary ${
                      active
                        ? 'bg-primary text-on-primary'
                        : 'bg-surface border border-outline-variant text-on-surface-variant hover:border-secondary'
                    }`}
                  >
                    <CalendarClock className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />
                    <span>{tab.label}</span>
                  </button>
                );
              })}
            </div>
          </div>

          <div className="space-y-xs">
            <p className="font-label text-label-sm uppercase tracking-wider text-on-surface-variant">
              Activity Focus
            </p>
            <div className="flex flex-wrap gap-xs">
              {GROUP_FILTERS.map(({ id, label, Icon }) => {
                const active = groupFilter === id;
                return (
                  <button
                    key={id}
                    type="button"
                    aria-pressed={active}
                    onClick={() => setGroupFilter(id)}
                    className={`inline-flex min-h-[44px] lg:min-h-[38px] items-center gap-xs rounded-full px-md py-xs font-label text-label-lg transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-secondary ${
                      active
                        ? 'bg-secondary text-on-secondary'
                        : 'bg-surface border border-outline-variant text-on-surface-variant hover:border-secondary'
                    }`}
                  >
                    <Icon className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />
                    <span>{label}</span>
                  </button>
                );
              })}
            </div>
          </div>
        </div>
      </Card>

      {/* Recommendation List */}
      {loading && !plan ? (
        <Card className="py-2xl text-center">
          <p className="font-body text-body-md text-on-surface-variant">
            Building your context-aware recommendations...
          </p>
        </Card>
      ) : filteredItems.length === 0 ? (
        <Card className="flex flex-col items-center justify-center gap-sm py-xl text-center">
          <p className="font-title text-title-lg text-primary">
            No recommendations match this filter combination
          </p>
          <p className="font-body text-body-sm text-on-surface-variant">
            Try resetting the time-of-day or activity focus filters to view all personalized guidance.
          </p>
          <Button
            variant="secondary"
            size="sm"
            onClick={() => {
              setTimeFilter('all');
              setGroupFilter('all');
            }}
          >
            Show All Recommendations
          </Button>
        </Card>
      ) : (
        <div className="grid grid-cols-1 gap-lg">
          {filteredItems.map((item) => (
            <RecommendationCard
              key={item.id}
              item={item}
              updatingId={updatingId}
              explainingId={explainingId}
              explanationData={explanationsById[item.id]}
              explainError={explainErrorsById[item.id]}
              onStatusChange={handleStatusChange}
              onExplain={handleExplain}
            />
          ))}
        </div>
      )}

      {/* Recommendation History & Compliance */}
      <Card className="space-y-md">
        <div className="flex items-center justify-between gap-sm flex-wrap">
          <div className="flex items-center gap-sm">
            <History className="w-5 h-5 text-secondary shrink-0" aria-hidden="true" />
            <h2 className="font-headline text-headline-sm text-primary">
              Action Plan History
            </h2>
          </div>
          <span className="font-body text-body-sm text-on-surface-variant">
            Persisted daily guidance & completion tracking
          </span>
        </div>

        {history.length === 0 ? (
          <p className="font-body text-body-sm text-on-surface-variant">
            Completed days appear here automatically once saved.
          </p>
        ) : (
          <div className="grid grid-cols-1 gap-sm sm:grid-cols-2 lg:grid-cols-3">
            {history.map((entry) => (
              <div
                key={entry.id}
                className="rounded-lg border border-outline-variant bg-surface p-md flex flex-col gap-xs min-w-0"
              >
                <div className="flex items-center justify-between gap-sm">
                  <span className="font-title text-title-md text-primary">{entry.plan_date}</span>
                  <span className="rounded-full bg-primary-container px-sm py-0.5 font-label text-label-sm text-on-primary-container">
                    {entry.completion_summary?.completion_rate_pct ?? 0}% done
                  </span>
                </div>
                <p className="font-body text-body-sm text-on-surface-variant truncate">
                  {entry.location_name}
                </p>
                <p className="font-body text-body-sm text-on-surface-variant">
                  {entry.aqi_value != null
                    ? `AQI ${entry.aqi_value} · ${entry.aqi_category}`
                    : entry.aqi_category}{' '}
                  · {entry.completion_summary?.completed ?? 0}/
                  {entry.completion_summary?.total ?? 0} completed
                </p>
              </div>
            ))}
          </div>
        )}
      </Card>
    </AppShell>
  );
}
