import React, { forwardRef } from 'react';

export type ButtonVariant = 'primary' | 'secondary' | 'tertiary' | 'destructive';
export type ButtonSize = 'sm' | 'md' | 'lg';

export interface ButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: ButtonVariant;
  size?: ButtonSize;
  fullWidth?: boolean;
}

const SIZE_CLASSES: Record<ButtonSize, string> = {
  sm: 'min-h-[38px] px-3.5 text-xs',
  md: 'min-h-[44px] px-[18px] text-[13.5px]',
  lg: 'min-h-[52px] px-6 text-sm',
};

const VARIANT_CLASSES: Record<ButtonVariant, string> = {
  primary:
    'bg-[var(--citizen-navy)] hover:bg-[var(--citizen-navy-hover)] active:bg-[var(--citizen-navy-deep)] text-[var(--citizen-text-inverse)] border border-transparent shadow-[var(--citizen-shadow-soft)] disabled:bg-[var(--citizen-disabled-bg)] disabled:text-[var(--citizen-disabled-text)] disabled:shadow-none',
  secondary:
    'bg-[var(--citizen-surface-pure)] hover:bg-[var(--citizen-surface-muted)] text-[var(--citizen-navy)] border border-[var(--citizen-border)] hover:border-[var(--citizen-border-strong)] disabled:bg-[var(--citizen-surface-muted)] disabled:text-[var(--citizen-disabled-text)]',
  tertiary:
    'bg-transparent hover:bg-[var(--citizen-stone)]/60 text-[var(--citizen-navy)] border border-transparent disabled:text-[var(--citizen-disabled-text)]',
  destructive:
    'bg-[var(--citizen-error-bg)] hover:bg-[#f7e5e4] text-[var(--citizen-error-text)] border border-[var(--citizen-error-border)] disabled:opacity-60',
};

export const Button = forwardRef<HTMLButtonElement, ButtonProps>(
  (
    {
      variant = 'primary',
      size = 'md',
      fullWidth = false,
      type = 'button',
      className = '',
      children,
      ...rest
    },
    ref
  ) => {
    return (
      <button
        ref={ref}
        type={type}
        className={`group inline-flex items-center justify-center gap-2 rounded-[var(--citizen-radius-md)] font-semibold transition-[color,background-color,border-color,box-shadow,transform] duration-[150ms] ease-[var(--citizen-ease-out)] active:translate-y-[0.5px] motion-reduce:active:translate-y-0 disabled:active:translate-y-0 disabled:cursor-not-allowed ${
          SIZE_CLASSES[size]
        } ${VARIANT_CLASSES[variant]} ${fullWidth ? 'w-full' : ''} ${className}`}
        {...rest}
      >
        {children}
      </button>
    );
  }
);

Button.displayName = 'CitizenButton';
