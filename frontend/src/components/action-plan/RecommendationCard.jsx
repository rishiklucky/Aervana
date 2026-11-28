import { useEffect, useState } from 'react';
import {
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Clock,
  Info,
  Leaf,
  Loader2,
  SkipForward,
  Sparkles,
} from 'lucide-react';
import Button from '../common/Button';
import Card from '../common/Card';
import StatusBadge from '../common/StatusBadge';

const CATEGORY_LABELS = {
  pollution_daily_routine: 'Pollution Routine',
  indoor_air: 'Indoor Air',
  outdoor_activity: 'Outdoor Activity',
  transportation: 'Travel & Commute',
  sustainable_lifestyle: 'Sustainability',
  family_precautions: 'Family Care',
  weather_planning: 'Weather Planning',
};

const PRIORITY_BADGE_TONE = {
  high: 'unhealthy',
  medium: 'moderate',
  low: 'good',
};

const SLOT_LABELS = {
  morning: 'Morning',
  afternoon: 'Afternoon',
  evening: 'Evening',
};

export function RecommendationCard({
  item,
  updatingId,
  explainingId,
  explanationData,
  explainError,
  onStatusChange,
  onExplain,
}) {
  const [expanded, setExpanded] = useState(false);

  const isCompleted = item.status === 'completed';
  const isSkipped = item.status === 'skipped';
  const isBusy = updatingId === item.id;
  const isExplaining = explainingId === item.id;

  const envInfo = item.supporting_environmental_info || {};
  const freshness = item.data_freshness || {};
  const resolvedExplanation = explanationData?.explanation || item.ai_explanation;
  const alternatives =
    explanationData?.practical_alternatives?.length
      ? explanationData.practical_alternatives
      : item.practical_alternatives || [];
  const explanationModel = explanationData?.ai_model || item.ai_model;

  useEffect(() => {
    if (explanationData?.explanation || explainError) {
      setExpanded(true);
    }
  }, [explanationData?.explanation, explainError]);

  return (
    <Card
      variant={isCompleted ? 'tinted' : isSkipped ? 'ivory' : 'default'}
      className={`flex flex-col gap-md transition-colors ${isSkipped ? 'opacity-80' : ''}`}
    >
      <div className="flex flex-col gap-md sm:flex-row sm:items-start sm:justify-between">
        <div className="min-w-0 flex-1 space-y-sm">
          <div className="flex flex-wrap items-center gap-xs sm:gap-sm">
            <StatusBadge
              tone={PRIORITY_BADGE_TONE[item.priority] || 'moderate'}
              label={`${item.priority} priority`}
              showIcon={false}
            />
            <span className="inline-flex items-center rounded-full bg-primary-container px-sm py-xs font-label text-label-sm text-on-primary-container">
              {CATEGORY_LABELS[item.category] || item.category}
            </span>
            <span className="inline-flex items-center gap-xs rounded-full bg-surface-container-low px-sm py-xs font-body text-body-sm text-on-surface-variant">
              <Clock className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
              {SLOT_LABELS[item.time_slot] || item.time_slot} · {item.estimated_minutes}m
            </span>
            {item.estimated_co2_saved_kg > 0 && (
              <span className="inline-flex items-center gap-xs rounded-full bg-primary-container/70 px-sm py-xs font-label text-label-sm text-secondary">
                <Leaf className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                -{item.estimated_co2_saved_kg} kg CO₂e/day
              </span>
            )}
            {item.ai_enhanced && (
              <span className="inline-flex items-center gap-xs rounded-full bg-secondary-container px-sm py-xs font-label text-label-sm text-on-secondary-container">
                <Sparkles className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                AI Personalized
              </span>
            )}
          </div>

          <h3
            className={`font-headline text-headline-sm break-words ${
              isCompleted ? 'text-on-surface-variant line-through' : 'text-primary'
            }`}
          >
            {item.title}
          </h3>
          <p className="font-body text-body-md text-on-surface break-words">{item.description}</p>
        </div>

        <div className="flex shrink-0 flex-wrap items-center gap-sm pt-xs sm:pt-0">
          <Button
            variant={isCompleted ? 'secondary' : 'primary'}
            size="sm"
            disabled={isBusy}
            onClick={() => onStatusChange(item.id, isCompleted ? 'pending' : 'completed')}
            aria-label={isCompleted ? `Mark ${item.title} pending` : `Complete ${item.title}`}
          >
            <CheckCircle2 className="h-4 w-4 shrink-0" aria-hidden="true" />
            <span>{isCompleted ? 'Completed' : 'Done'}</span>
          </Button>
          <Button
            variant="ghost"
            size="sm"
            disabled={isBusy}
            onClick={() => onStatusChange(item.id, isSkipped ? 'pending' : 'skipped')}
            aria-label={isSkipped ? `Restore ${item.title}` : `Skip ${item.title}`}
          >
            <SkipForward className="h-4 w-4 shrink-0" aria-hidden="true" />
            <span>{isSkipped ? 'Undo Skip' : 'Skip'}</span>
          </Button>
        </div>
      </div>

      {/* Instructions & Reasoning */}
      <div className="grid grid-cols-1 gap-md border-t border-outline-variant pt-md lg:grid-cols-2">
        <div className="min-w-0">
          <p className="font-label text-label-sm uppercase tracking-wider text-on-surface-variant">
            Practical Instructions
          </p>
          <ul className="mt-sm space-y-sm">
            {(item.instructions || []).map((step, index) => (
              <li
                key={index}
                className="flex items-start gap-sm font-body text-body-sm text-on-surface-variant"
              >
                <span className="mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-primary-container font-label text-label-sm text-primary">
                  {index + 1}
                </span>
                <span className="break-words">{step}</span>
              </li>
            ))}
          </ul>
        </div>

        <div className="min-w-0 space-y-sm rounded-lg border border-outline-variant bg-surface p-md">
          <p className="font-label text-label-sm uppercase tracking-wider text-on-surface-variant">
            Reasoning & Expected Benefit
          </p>
          <p className="font-body text-body-sm text-on-surface-variant break-words">
            {item.reasoning}
          </p>
          <p className="font-title text-title-md text-secondary break-words">
            Expected benefit: {item.expected_benefit}
          </p>
          <div className="flex flex-wrap gap-xs pt-xs">
            {(item.relevant_context || []).map((tag) => (
              <span
                key={tag}
                className="rounded-sm border border-outline-variant bg-surface-container-lowest px-sm py-xs font-body text-body-sm text-on-surface-variant"
              >
                {tag}
              </span>
            ))}
          </div>
        </div>
      </div>

      {/* Expandable environmental backing & explanation drawer */}
      <div className="flex flex-wrap items-center justify-between gap-sm border-t border-outline-variant pt-sm">
        <button
          type="button"
          onClick={() => setExpanded((prev) => !prev)}
          aria-expanded={expanded}
          className="inline-flex min-h-[44px] lg:min-h-[38px] items-center gap-xs px-xs rounded font-label text-label-lg text-primary hover:text-secondary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-secondary transition-colors"
        >
          <Info className="h-4 w-4 shrink-0" aria-hidden="true" />
          <span>{expanded ? 'Hide data & explanation' : 'Why this & environmental data'}</span>
          {expanded ? (
            <ChevronUp className="h-4 w-4 shrink-0" aria-hidden="true" />
          ) : (
            <ChevronDown className="h-4 w-4 shrink-0" aria-hidden="true" />
          )}
        </button>

        <Button
          variant="secondary"
          size="sm"
          disabled={isExplaining}
          onClick={() => {
            setExpanded(true);
            onExplain(item.id);
          }}
        >
          <Sparkles className="h-4 w-4 shrink-0" aria-hidden="true" />
          <span>
            {isExplaining
              ? 'Generating...'
              : resolvedExplanation
                ? 'Refresh Explanation'
                : 'Explain Why & Alternatives'}
          </span>
        </Button>
      </div>

      {expanded && (
        <div className="space-y-md rounded-lg border border-outline-variant bg-surface p-md font-body text-body-sm">
          <div className="grid grid-cols-1 gap-sm sm:grid-cols-2 lg:grid-cols-4">
            <div>
              <span className="text-on-surface-variant">AQI:</span>{' '}
              <span className="font-title text-title-md text-primary">
                {envInfo.aqi_value != null ? `${envInfo.aqi_value} (${envInfo.aqi_category})` : 'Unavailable'}
              </span>
            </div>
            <div>
              <span className="text-on-surface-variant">PM2.5:</span>{' '}
              <span className="font-title text-title-md text-primary">
                {envInfo.pm25_ugm3 != null ? `${envInfo.pm25_ugm3} µg/m³` : '—'}
              </span>
            </div>
            <div>
              <span className="text-on-surface-variant">Wind:</span>{' '}
              <span className="font-title text-title-md text-primary">
                {envInfo.wind_speed_kmh != null
                  ? `${envInfo.wind_speed_kmh} km/h ${envInfo.wind_compass || ''}`
                  : '—'}
              </span>
            </div>
            <div>
              <span className="text-on-surface-variant">Freshness:</span>{' '}
              <span className="font-title text-title-md text-primary">
                {freshness.label || 'Unknown'}
              </span>
            </div>
          </div>

          {isExplaining && (
            <div className="flex items-center gap-sm rounded-md border border-outline-variant bg-surface-container-lowest p-md text-secondary">
              <Loader2 className="h-4 w-4 animate-spin shrink-0" aria-hidden="true" />
              <span className="font-body text-body-sm">
                Generating personalized explanation & practical alternatives...
              </span>
            </div>
          )}

          {explainError && !isExplaining && (
            <div
              role="alert"
              className="rounded-md border border-warning-orange/50 bg-surface-container-lowest p-md font-body text-body-sm text-on-surface"
            >
              {explainError}
            </div>
          )}

          {resolvedExplanation && !isExplaining && (
            <div className="space-y-sm rounded-md border border-tertiary/50 bg-surface-container-lowest p-md">
              <div className="flex flex-wrap items-center justify-between gap-xs">
                <p className="font-title text-title-md text-primary">Personalized Explanation</p>
                {explanationModel && (
                  <span className="rounded-full bg-primary-container px-sm py-0.5 font-label text-label-sm text-on-primary-container">
                    {explanationModel}
                  </span>
                )}
              </div>
              <p className="text-on-surface-variant break-words">{resolvedExplanation}</p>
              {alternatives.length > 0 && (
                <div>
                  <p className="font-title text-title-md text-primary pt-xs">
                    Practical Alternatives
                  </p>
                  <ul className="mt-xs list-disc space-y-xs pl-lg text-on-surface-variant">
                    {alternatives.map((alt, i) => (
                      <li key={i} className="break-words">
                        {alt}
                      </li>
                    ))}
                  </ul>
                </div>
              )}
            </div>
          )}

          <p className="text-on-surface-variant break-words">
            Source: {envInfo.source || 'Environmental telemetry'} · Rule: <code>{item.rule_id}</code>
          </p>
        </div>
      )}
    </Card>
  );
}

export default RecommendationCard;
