import Card from './Card';

export default function MetricCard({
  label,
  value,
  unit,
  icon: Icon,
  iconTone = 'text-secondary',
  footnote,
}) {
  return (
    <Card
      as="article"
      variant="elevated"
      padding="p-lg"
      radius="rounded-lg"
      className="flex flex-col justify-between gap-sm min-w-0"
    >
      <div className="flex items-center justify-between gap-sm text-on-surface-variant">
        <span className="font-label text-label-md truncate">{label}</span>
        {Icon ? <Icon className={`w-4 h-4 shrink-0 ${iconTone}`} aria-hidden="true" /> : null}
      </div>
      <div className="flex items-baseline gap-xs flex-wrap">
        <span className="font-headline text-headline-md text-on-surface tabular-nums">
          {value}
        </span>
        {unit ? (
          <span className="font-body text-body-sm text-on-surface-variant">{unit}</span>
        ) : null}
      </div>
      {footnote ? (
        <span className="font-body text-body-sm text-on-surface-variant">{footnote}</span>
      ) : null}
    </Card>
  );
}
