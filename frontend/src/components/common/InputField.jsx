import { useId } from 'react';

export default function InputField({
  label,
  id: providedId,
  type = 'text',
  icon: Icon,
  hasRightAction = false,
  hint,
  error,
  className = '',
  inputClassName = '',
  ...props
}) {
  const generatedId = useId();
  const inputId = providedId || generatedId;
  const errorId = `${inputId}-error`;
  const horizontalPad = Icon
    ? hasRightAction
      ? 'pl-10 pr-12'
      : 'pl-10 pr-md'
    : hasRightAction
      ? 'pl-md pr-12'
      : 'px-md';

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
          aria-invalid={error ? 'true' : undefined}
          aria-describedby={error ? errorId : undefined}
          className={[
            'w-full min-h-[44px] rounded bg-surface border border-outline-variant text-body-md text-on-surface',
            'placeholder:text-on-surface-variant/75 transition-colors duration-state-change',
            'focus:outline-none focus:border-secondary focus-visible:ring-2 focus-visible:ring-secondary/40',
            horizontalPad,
            error ? 'border-critical-red' : '',
            inputClassName,
          ].join(' ')}
          {...props}
        />
      </div>
      {error ? (
        <span id={errorId} role="alert" className="font-body text-body-sm text-critical-red">
          {error}
        </span>
      ) : hint ? (
        <span className="font-body text-body-sm text-on-surface-variant">{hint}</span>
      ) : null}
    </div>
  );
}
