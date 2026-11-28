import { useId } from 'react';

export default function InputField({
  label,
  id: providedId,
  type = 'text',
  icon: Icon,
  hint,
  error,
  className = '',
  ...props
}) {
  const generatedId = useId();
  const inputId = providedId || generatedId;

  return (
    <div className={`flex flex-col gap-xs ${className}`}>
      {label ? (
        <label htmlFor={inputId} className="font-label text-label-md text-on-surface">
          {label}
        </label>
      ) : null}
      <div className="relative flex items-center">
        {Icon ? (
          <Icon
            className="w-4 h-4 text-on-surface-variant absolute left-3 pointer-events-none"
            aria-hidden="true"
          />
        ) : null}
        <input
          id={inputId}
          type={type}
          className={[
            'w-full min-h-[44px] rounded bg-surface border border-outline-variant text-body-md text-on-surface',
            'placeholder:text-outline transition-colors duration-state-change',
            'focus:outline-none focus:border-secondary focus-visible:ring-2 focus-visible:ring-secondary/40',
            Icon ? 'pl-10 pr-md' : 'px-md',
            error ? 'border-critical-red' : '',
          ].join(' ')}
          {...props}
        />
      </div>
      {error ? (
        <span className="font-body text-body-sm text-error">{error}</span>
      ) : hint ? (
        <span className="font-body text-body-sm text-on-surface-variant">{hint}</span>
      ) : null}
    </div>
  );
}
