import React from 'react';
import { AlertCircle, AlertTriangle, Info, Lock, WifiOff } from 'lucide-react';

export interface SurfaceProps extends React.HTMLAttributes<HTMLDivElement> {
  level?: 0 | 1 | 2;
  padding?: 'none' | 'sm' | 'md' | 'lg';
}

const LEVEL_MAP: Record<0 | 1 | 2, string> = {
  0: 'bg-[var(--citizen-canvas)] border border-transparent',
  1: 'bg-[var(--citizen-surface)] border border-[var(--citizen-border)] rounded-[var(--citizen-radius-lg)]',
  2: 'bg-[var(--citizen-surface-pure)] border border-[var(--citizen-border)] rounded-[var(--citizen-radius-lg)] shadow-[var(--citizen-shadow-soft)]',
};

const PAD_MAP: Record<'none' | 'sm' | 'md' | 'lg', string> = {
  none: '',
  sm: 'p-4',
  md: 'p-5 sm:p-6',
  lg: 'p-6 sm:p-8',
};

export const Surface: React.FC<SurfaceProps> = ({
  level = 1,
  padding = 'md',
  className = '',
  children,
  ...rest
}) => {
  return (
    <div className={`${LEVEL_MAP[level]} ${PAD_MAP[padding]} ${className}`} {...rest}>
      {children}
    </div>
  );
};

export const Divider: React.FC<{ withAccent?: boolean; className?: string }> = ({
  withAccent = false,
  className = '',
}) => {
  if (!withAccent) {
    return <hr className={`border-0 border-t border-[var(--citizen-border)] ${className}`} />;
  }
  return (
    <div className={`flex items-center gap-3 ${className}`} aria-hidden="true">
      <div className="flex-1 h-px bg-[var(--citizen-border)]" />
      <span className="w-1.5 h-1.5 rotate-45 bg-[var(--citizen-brass)]" />
      <div className="flex-1 h-px bg-[var(--citizen-border)]" />
    </div>
  );
};

interface SectionHeadingProps {
  as?: 'h1' | 'h2' | 'h3';
  id?: string;
  eyebrow?: string;
  title: React.ReactNode;
  description?: React.ReactNode;
  action?: React.ReactNode;
  className?: string;
}

export const SectionHeading: React.FC<SectionHeadingProps> = ({
  as = 'h2',
  id,
  eyebrow,
  title,
  description,
  action,
  className = '',
}) => {
  const HeadingTag = as;
  const headingCls =
    as === 'h1'
      ? 'citizen-page-title'
      : as === 'h2'
      ? 'citizen-section-title'
      : 'citizen-workspace-title';

  return (
    <div className={`flex flex-col sm:flex-row sm:items-end justify-between gap-4 ${className}`}>
      <div className="space-y-1.5 max-w-[var(--citizen-max-reading)]">
        {eyebrow && (
          <div className="flex items-center gap-2.5">
            <span className="w-5 h-px bg-[var(--citizen-brass)]" aria-hidden="true" />
            <p className="citizen-eyebrow">{eyebrow}</p>
          </div>
        )}
        <HeadingTag id={id} className={`${headingCls} devanagari-safe`}>
          {title}
        </HeadingTag>
        {description && (
          <p className="text-sm sm:text-[15px] text-[var(--citizen-text-secondary)] leading-relaxed devanagari-safe">
            {description}
          </p>
        )}
      </div>
      {action && <div className="shrink-0">{action}</div>}
    </div>
  );
};

export type InlineNoticeVariant = 'info' | 'warning' | 'error' | 'unavailable' | 'local_draft';

interface InlineNoticeProps {
  variant?: InlineNoticeVariant;
  title?: string;
  children: React.ReactNode;
  action?: React.ReactNode;
  role?: 'status' | 'alert';
  className?: string;
}

const NOTICE_STYLE: Record<InlineNoticeVariant, string> = {
  info: 'bg-[var(--citizen-info-bg)] border-[var(--citizen-info-border)] text-[var(--citizen-info-text)]',
  warning:
    'bg-[var(--citizen-warning-bg)] border-[var(--citizen-warning-border)] text-[var(--citizen-warning-text)]',
  error:
    'bg-[var(--citizen-error-bg)] border-[var(--citizen-error-border)] text-[var(--citizen-error-text)]',
  unavailable:
    'bg-[var(--citizen-unavailable-bg)] border-[var(--citizen-unavailable-border)] text-[var(--citizen-unavailable-text)]',
  local_draft:
    'bg-[var(--citizen-brass-subtle)]/75 border-[var(--citizen-brass-hairline)] text-[var(--citizen-navy)]',
};

export const InlineNotice: React.FC<InlineNoticeProps> = ({
  variant = 'info',
  title,
  children,
  action,
  role,
  className = '',
}) => {
  const icon = (() => {
    switch (variant) {
      case 'error':
        return <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" aria-hidden="true" />;
      case 'warning':
        return <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" aria-hidden="true" />;
      case 'unavailable':
        return <WifiOff className="w-4 h-4 shrink-0 mt-0.5" aria-hidden="true" />;
      case 'local_draft':
        return <Lock className="w-4 h-4 text-[var(--citizen-brass-text)] shrink-0 mt-0.5" aria-hidden="true" />;
      default:
        return <Info className="w-4 h-4 shrink-0 mt-0.5" aria-hidden="true" />;
    }
  })();

  const resolvedRole = role ?? (variant === 'error' ? 'alert' : 'status');

  return (
    <div
      role={resolvedRole}
      className={`rounded-[var(--citizen-radius-md)] border px-4 py-3 flex flex-col sm:flex-row sm:items-center justify-between gap-3 text-xs sm:text-[13px] leading-relaxed ${NOTICE_STYLE[variant]} ${className}`}
    >
      <div className="flex items-start gap-2.5 max-w-[var(--citizen-max-reading)]">
        {icon}
        <div className="space-y-0.5">
          {title && <p className="font-semibold text-[var(--citizen-navy)]">{title}</p>}
          <div>{children}</div>
        </div>
      </div>
      {action && <div className="shrink-0">{action}</div>}
    </div>
  );
};
