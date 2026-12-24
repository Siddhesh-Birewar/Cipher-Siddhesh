import React, { forwardRef } from 'react';

export type IconButtonVariant = 'subtle' | 'bordered' | 'danger';

export interface IconButtonProps
  extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  'aria-label': string;
  variant?: IconButtonVariant;
}

const VARIANT_CLASSES: Record<IconButtonVariant, string> = {
  subtle:
    'bg-transparent hover:bg-[var(--citizen-stone)]/70 text-[var(--citizen-text-secondary)] hover:text-[var(--citizen-navy)] border border-transparent',
  bordered:
    'bg-[var(--citizen-surface-pure)] hover:bg-[var(--citizen-surface-muted)] text-[var(--citizen-navy)] border border-[var(--citizen-border)] hover:border-[var(--citizen-border-strong)]',
  danger:
    'bg-transparent hover:bg-[var(--citizen-error-bg)] text-[var(--citizen-text-secondary)] hover:text-[var(--citizen-error-text)] border border-transparent',
};

export const IconButton = forwardRef<HTMLButtonElement, IconButtonProps>(
  ({ variant = 'bordered', type = 'button', className = '', children, ...rest }, ref) => {
    return (
      <button
        ref={ref}
        type={type}
        className={`relative inline-flex items-center justify-center w-11 h-11 shrink-0 rounded-[var(--citizen-radius-md)] transition-[color,background-color,border-color,box-shadow,transform] duration-[150ms] ease-[var(--citizen-ease-out)] active:translate-y-[0.5px] motion-reduce:active:translate-y-0 disabled:active:translate-y-0 disabled:opacity-50 disabled:cursor-not-allowed ${VARIANT_CLASSES[variant]} ${className}`}
        {...rest}
      >
        {children}
      </button>
    );
  }
);

IconButton.displayName = 'CitizenIconButton';
