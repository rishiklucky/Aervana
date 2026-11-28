import {
  AlertTriangle,
  CheckCircle2,
  Info,
  ShieldAlert,
  Sparkles,
} from 'lucide-react';

const STATUS_MAP = {
  good: {
    container: 'bg-primary-container text-on-primary-container border-tertiary/50',
    iconColor: 'text-secondary',
    Icon: CheckCircle2,
  },
  moderate: {
    container: 'bg-soft-amber/20 text-on-surface border-soft-amber/40',
    iconColor: 'text-on-surface',
    Icon: Info,
  },
  sensitive: {
    container: 'bg-warning-orange/15 text-on-surface border-warning-orange/40',
    iconColor: 'text-warning-orange',
    Icon: AlertTriangle,
  },
  unhealthy: {
    container: 'bg-critical-red/15 text-on-surface border-critical-red/40',
    iconColor: 'text-critical-red',
    Icon: ShieldAlert,
  },
  info: {
    container: 'bg-surface-container-low text-on-surface-variant border-outline-variant',
    iconColor: 'text-information-blue',
    Icon: Info,
  },
  sample: {
    container: 'bg-surface-container-low text-on-surface-variant border-outline-variant',
    iconColor: 'text-secondary',
    Icon: Sparkles,
  },
};

export default function StatusBadge({
  tone = 'info',
  label,
  showIcon = true,
  className = '',
}) {
  const style = STATUS_MAP[tone] || STATUS_MAP.info;
  const IconComponent = style.Icon;

  return (
    <span
      className={`inline-flex items-center gap-xs px-md py-xs rounded-full border font-label text-label-sm leading-none ${style.container} ${className}`}
    >
      {showIcon ? (
        <IconComponent className={`w-3.5 h-3.5 shrink-0 ${style.iconColor}`} aria-hidden="true" />
      ) : null}
      <span>{label}</span>
    </span>
  );
}
