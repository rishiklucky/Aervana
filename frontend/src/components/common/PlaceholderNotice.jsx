import { Info } from 'lucide-react';
import Card from './Card';
import StatusBadge from './StatusBadge';

export default function PlaceholderNotice({ phaseLabel, title, description }) {
  return (
    <Card
      as="aside"
      variant="tinted"
      padding="p-md lg:p-lg"
      radius="rounded-lg"
      className="flex flex-col sm:flex-row sm:items-center justify-between gap-sm"
    >
      <div className="flex items-start gap-sm min-w-0">
        <Info className="w-4 h-4 text-secondary shrink-0 mt-0.5" aria-hidden="true" />
        <div className="flex flex-col gap-xs min-w-0">
          <span className="font-title text-title-md text-on-surface">{title}</span>
          <p className="font-body text-body-sm text-on-surface-variant">{description}</p>
        </div>
      </div>
      <StatusBadge tone="sample" label={phaseLabel} className="self-start sm:self-center shrink-0" />
    </Card>
  );
}
