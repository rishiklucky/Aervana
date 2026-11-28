import { formatFreshness, formatLocalTime } from '../../utils/environmentFormatters';
import Card from '../common/Card';
import StatusBadge from '../common/StatusBadge';

export default function PollutantGrid({ pollutants = [] }) {
  return (
    <section className="flex flex-col gap-md">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-xs">
        <h2 className="font-headline text-headline-sm text-on-surface">Pollutant Breakdown</h2>
        <span className="font-body text-body-sm text-on-surface-variant">
          Raw concentrations with units, US EPA sub-index, freshness, and source
        </span>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-3 gap-lg">
        {pollutants.map((item) => {
          const sourceBadge =
            item.source_type === 'station_measured'
              ? 'Station Measured'
              : item.source_type === 'regional_model'
                ? 'Regional Model'
                : 'Unavailable';

          return (
            <Card
              key={item.parameter}
              as="article"
              variant={item.is_available ? 'elevated' : 'muted'}
              padding="p-lg"
              radius="rounded-lg"
              className="flex flex-col justify-between gap-md min-w-0"
            >
              <div className="flex items-start justify-between gap-sm">
                <div className="min-w-0">
                  <h3 className="font-title text-title-lg text-on-surface">{item.display_name}</h3>
                  <span className="font-mono text-mono-sm text-on-surface-variant block truncate">
                    {item.is_available
                      ? `${formatFreshness(item.freshness_minutes, item.is_stale)} · ${formatLocalTime(item.measured_at)}`
                      : 'Measurement unavailable'}
                  </span>
                </div>
                <StatusBadge tone={item.severity} label={item.category} showIcon={false} />
              </div>

              <div className="flex items-baseline justify-between gap-sm flex-wrap">
                <div className="flex items-baseline gap-xs">
                  <span className="font-headline text-display-md-mobile text-on-surface tabular-nums">
                    {item.is_available && item.value !== null ? item.value : '—'}
                  </span>
                  <span className="font-body text-body-sm text-on-surface-variant">{item.unit}</span>
                </div>
                {item.sub_index_aqi !== null && item.sub_index_aqi !== undefined ? (
                  <span className="font-mono text-mono-sm px-sm py-xs rounded bg-surface border border-outline-variant text-on-surface tabular-nums">
                    EPA Sub-Index: {item.sub_index_aqi}
                  </span>
                ) : null}
              </div>

              <div className="flex flex-col gap-xs pt-xs border-t border-outline-variant">
                <p className="font-body text-body-sm text-on-surface-variant">{item.description}</p>
                <span className="font-label text-label-sm text-on-surface-variant truncate">
                  {sourceBadge}: {item.source}
                </span>
              </div>
            </Card>
          );
        })}
      </div>
    </section>
  );
}
