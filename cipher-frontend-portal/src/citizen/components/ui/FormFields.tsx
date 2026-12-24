import React, { useId } from 'react';

interface BaseFieldProps {
  label: string;
  description?: string;
  error?: string | null;
  hideLabel?: boolean;
}

export interface TextFieldProps
  extends Omit<React.InputHTMLAttributes<HTMLInputElement>, 'id'>,
    BaseFieldProps {
  id?: string;
}

export const TextField: React.FC<TextFieldProps> = ({
  id: providedId,
  label,
  description,
  error,
  hideLabel = false,
  className = '',
  ...rest
}) => {
  const autoId = useId();
  const id = providedId ?? autoId;
  const descId = description ? `${id}-desc` : undefined;
  const errId = error ? `${id}-err` : undefined;
  const describedBy = [descId, errId].filter(Boolean).join(' ') || undefined;

  return (
    <div className="space-y-1.5">
      <label
        htmlFor={id}
        className={
          hideLabel
            ? 'sr-only'
            : 'block text-[13px] font-semibold text-[var(--citizen-navy)]'
        }
      >
        {label}
      </label>
      <input
        id={id}
        aria-invalid={error ? true : undefined}
        aria-describedby={describedBy}
        className={`w-full min-h-[44px] px-3.5 py-2 rounded-[var(--citizen-radius-md)] bg-[var(--citizen-surface-pure)] border text-base sm:text-sm text-[var(--citizen-text-primary)] placeholder:text-[var(--citizen-text-muted)] transition-colors duration-[160ms] focus:outline-none focus:border-[var(--citizen-navy)] ${
          error
            ? 'border-[var(--citizen-error-border)]'
            : 'border-[var(--citizen-border)] hover:border-[var(--citizen-border-strong)]'
        } ${className}`}
        {...rest}
      />
      {description && (
        <p id={descId} className="text-xs text-[var(--citizen-text-muted)]">
          {description}
        </p>
      )}
      {error && (
        <p id={errId} role="alert" className="text-xs font-medium text-[var(--citizen-error-text)]">
          {error}
        </p>
      )}
    </div>
  );
};

export interface TextAreaProps
  extends Omit<React.TextareaHTMLAttributes<HTMLTextAreaElement>, 'id'>,
    BaseFieldProps {
  id?: string;
}

export const TextArea: React.FC<TextAreaProps> = ({
  id: providedId,
  label,
  description,
  error,
  hideLabel = false,
  className = '',
  ...rest
}) => {
  const autoId = useId();
  const id = providedId ?? autoId;
  const descId = description ? `${id}-desc` : undefined;
  const errId = error ? `${id}-err` : undefined;
  const describedBy = [descId, errId].filter(Boolean).join(' ') || undefined;

  return (
    <div className="space-y-1.5">
      <label
        htmlFor={id}
        className={
          hideLabel
            ? 'sr-only'
            : 'block text-[13px] font-semibold text-[var(--citizen-navy)]'
        }
      >
        {label}
      </label>
      <textarea
        id={id}
        aria-invalid={error ? true : undefined}
        aria-describedby={describedBy}
        className={`w-full px-3.5 py-2.5 rounded-[var(--citizen-radius-md)] bg-[var(--citizen-surface-pure)] border text-base sm:text-sm text-[var(--citizen-text-primary)] placeholder:text-[var(--citizen-text-muted)] transition-colors duration-[160ms] focus:outline-none focus:border-[var(--citizen-navy)] ${
          error
            ? 'border-[var(--citizen-error-border)]'
            : 'border-[var(--citizen-border)] hover:border-[var(--citizen-border-strong)]'
        } ${className}`}
        {...rest}
      />
      {description && (
        <p id={descId} className="text-xs text-[var(--citizen-text-muted)]">
          {description}
        </p>
      )}
      {error && (
        <p id={errId} role="alert" className="text-xs font-medium text-[var(--citizen-error-text)]">
          {error}
        </p>
      )}
    </div>
  );
};

export interface SelectFieldProps
  extends Omit<React.SelectHTMLAttributes<HTMLSelectElement>, 'id'>,
    BaseFieldProps {
  id?: string;
}

export const SelectField: React.FC<SelectFieldProps> = ({
  id: providedId,
  label,
  description,
  error,
  hideLabel = false,
  className = '',
  children,
  ...rest
}) => {
  const autoId = useId();
  const id = providedId ?? autoId;
  const descId = description ? `${id}-desc` : undefined;
  const errId = error ? `${id}-err` : undefined;
  const describedBy = [descId, errId].filter(Boolean).join(' ') || undefined;

  return (
    <div className="space-y-1.5">
      <label
        htmlFor={id}
        className={
          hideLabel
            ? 'sr-only'
            : 'block text-[13px] font-semibold text-[var(--citizen-navy)]'
        }
      >
        {label}
      </label>
      <select
        id={id}
        aria-invalid={error ? true : undefined}
        aria-describedby={describedBy}
        className={`w-full min-h-[44px] px-3.5 py-2 rounded-[var(--citizen-radius-md)] bg-[var(--citizen-surface-pure)] border text-base sm:text-sm text-[var(--citizen-text-primary)] transition-colors duration-[160ms] focus:outline-none focus:border-[var(--citizen-navy)] ${
          error
            ? 'border-[var(--citizen-error-border)]'
            : 'border-[var(--citizen-border)] hover:border-[var(--citizen-border-strong)]'
        } ${className}`}
        {...rest}
      >
        {children}
      </select>
      {description && (
        <p id={descId} className="text-xs text-[var(--citizen-text-muted)]">
          {description}
        </p>
      )}
      {error && (
        <p id={errId} role="alert" className="text-xs font-medium text-[var(--citizen-error-text)]">
          {error}
        </p>
      )}
    </div>
  );
};

export interface CheckboxProps
  extends Omit<React.InputHTMLAttributes<HTMLInputElement>, 'id' | 'type'> {
  id?: string;
  label: React.ReactNode;
  description?: React.ReactNode;
}

export const Checkbox: React.FC<CheckboxProps> = ({
  id: providedId,
  label,
  description,
  className = '',
  ...rest
}) => {
  const autoId = useId();
  const id = providedId ?? autoId;

  return (
    <label
      htmlFor={id}
      className={`flex items-start gap-3 cursor-pointer select-none ${
        rest.disabled ? 'opacity-60 cursor-not-allowed' : ''
      } ${className}`}
    >
      <input
        id={id}
        type="checkbox"
        className="mt-0.5 w-[18px] h-[18px] shrink-0 rounded accent-[var(--citizen-navy)] cursor-pointer"
        {...rest}
      />
      <span className="text-xs sm:text-[13px] text-[var(--citizen-text-primary)] leading-relaxed">
        <span className="block">{label}</span>
        {description && (
          <span className="block mt-1 text-xs text-[var(--citizen-text-secondary)]">
            {description}
          </span>
        )}
      </span>
    </label>
  );
};
