const VARIANT_CLASSES = {
  elevated:
    'bg-surface-container-lowest border border-outline-variant shadow-subtle',
  glass:
    'glass-surface border border-outline-variant/90 shadow-subtle',
  tinted:
    'bg-primary-container/60 border border-tertiary/60',
  ivory:
    'bg-surface border border-outline-variant',
  muted:
    'bg-surface-container-low border border-outline-variant',
};

export default function Card({
  as: Component = 'section',
  variant = 'elevated',
  padding = 'p-lg lg:p-xl',
  radius = 'rounded-xl',
  className = '',
  children,
  ...props
}) {
  const classes = [
    VARIANT_CLASSES[variant] || VARIANT_CLASSES.elevated,
    padding,
    radius,
    className,
  ].join(' ');

  return (
    <Component className={classes} {...props}>
      {children}
    </Component>
  );
}
