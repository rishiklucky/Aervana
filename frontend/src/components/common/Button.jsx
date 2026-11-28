import { Link } from 'react-router-dom';

const VARIANT_CLASSES = {
  primary:
    'bg-primary text-on-primary hover:bg-secondary shadow-subtle border border-transparent',
  emerald:
    'bg-secondary text-on-secondary hover:bg-primary shadow-subtle border border-transparent',
  secondary:
    'bg-surface-container-lowest text-primary border border-outline-variant hover:bg-primary-container',
  soft:
    'bg-primary-container text-on-primary-container border border-tertiary/40 hover:bg-secondary-container',
  ghost:
    'bg-transparent text-on-surface-variant hover:bg-surface-container-low hover:text-on-surface border border-transparent',
};

const SIZE_CLASSES = {
  sm: 'min-h-[44px] lg:min-h-[38px] px-md py-xs text-label-md rounded',
  md: 'min-h-[44px] px-lg py-sm text-label-lg rounded',
  lg: 'min-h-[48px] px-xl py-md text-label-lg rounded',
};

export default function Button({
  children,
  variant = 'primary',
  size = 'md',
  to,
  type = 'button',
  className = '',
  ...props
}) {
  const classes = [
    'inline-flex items-center justify-center gap-sm font-label transition-colors duration-state-change ease-out',
    'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-secondary focus-visible:ring-offset-1',
    'disabled:opacity-50 disabled:pointer-events-none whitespace-normal sm:whitespace-nowrap text-center',
    VARIANT_CLASSES[variant] || VARIANT_CLASSES.primary,
    SIZE_CLASSES[size] || SIZE_CLASSES.md,
    className,
  ].join(' ');

  if (to) {
    return (
      <Link to={to} className={classes} {...props}>
        {children}
      </Link>
    );
  }

  return (
    <button type={type} className={classes} {...props}>
      {children}
    </button>
  );
}
