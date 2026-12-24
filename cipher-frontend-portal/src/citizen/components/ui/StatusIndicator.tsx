import React from 'react';
import {
  AlertCircle,
  Check,
  Clock,
  Inbox,
  Loader2,
  Lock,
  Minus,
  WifiOff,
} from 'lucide-react';

export type StatusKind =
  | 'idle'
  | 'loading'
  | 'success'
  | 'empty'
  | 'unavailable'
  | 'error'
  | 'unauthenticated'
  | 'forbidden'
  | 'uncertain'
  | 'info'
  | 'citizen_provided'
  | 'citizen_confirmed'
  | 'unconfirmed'
  | 'review_needed'
  | 'local_only';

interface StatusIndicatorProps {
  kind: StatusKind;
  label: string;
  className?: string;
}

const STYLE_MAP: Record<StatusKind, string> = {
  idle: 'bg-[var(--citizen-surface-muted)] text-[var(--citizen-text-secondary)] border-[var(--citizen-border)]',
  loading: 'bg-[var(--citizen-info-bg)] text-[var(--citizen-info-text)] border-[var(--citizen-info-border)]',
  success: 'bg-[var(--citizen-success-bg)] text-[var(--citizen-success-text)] border-[var(--citizen-success-border)]',
  empty: 'bg-[var(--citizen-surface-muted)] text-[var(--citizen-text-secondary)] border-[var(--citizen-border)]',
  unavailable:
    'bg-[var(--citizen-unavailable-bg)] text-[var(--citizen-unavailable-text)] border-[var(--citizen-unavailable-border)]',
  error: 'bg-[var(--citizen-error-bg)] text-[var(--citizen-error-text)] border-[var(--citizen-error-border)]',
  unauthenticated:
    'bg-[var(--citizen-warning-bg)] text-[var(--citizen-warning-text)] border-[var(--citizen-warning-border)]',
  forbidden:
    'bg-[var(--citizen-error-bg)] text-[var(--citizen-error-text)] border-[var(--citizen-error-border)]',
  uncertain:
    'bg-[var(--citizen-warning-bg)] text-[var(--citizen-warning-text)] border-[var(--citizen-warning-border)]',
  info: 'bg-[var(--citizen-info-bg)] text-[var(--citizen-info-text)] border-[var(--citizen-info-border)]',
  citizen_provided:
    'bg-[var(--citizen-stone)] text-[var(--citizen-navy)] border-[var(--citizen-border)]',
  citizen_confirmed:
    'bg-[var(--citizen-success-bg)] text-[var(--citizen-success-text)] border-[var(--citizen-success-border)]',
  unconfirmed:
    'bg-[var(--citizen-warning-bg)] text-[var(--citizen-warning-text)] border-[var(--citizen-warning-border)]',
  review_needed:
    'bg-[var(--citizen-warning-bg)] text-[var(--citizen-warning-text)] border-[var(--citizen-warning-border)]',
  local_only:
    'bg-[var(--citizen-info-bg)] text-[var(--citizen-info-text)] border-[var(--citizen-info-border)]',
};

function renderIcon(kind: StatusKind) {
  switch (kind) {
    case 'loading':
      return <Loader2 className="w-3 h-3 animate-spin shrink-0" aria-hidden="true" />;
    case 'success':
    case 'citizen_confirmed':
      return <Check className="w-3 h-3 shrink-0" aria-hidden="true" />;
    case 'empty':
      return <Inbox className="w-3 h-3 shrink-0" aria-hidden="true" />;
    case 'unavailable':
      return <WifiOff className="w-3 h-3 shrink-0" aria-hidden="true" />;
    case 'unauthenticated':
    case 'forbidden':
      return <Lock className="w-3 h-3 shrink-0" aria-hidden="true" />;
    case 'uncertain':
    case 'unconfirmed':
    case 'review_needed':
      return <Clock className="w-3 h-3 shrink-0" aria-hidden="true" />;
    case 'error':
      return <AlertCircle className="w-3 h-3 shrink-0" aria-hidden="true" />;
    case 'idle':
      return <Minus className="w-3 h-3 shrink-0" aria-hidden="true" />;
    default:
      return null;
  }
}

export const StatusIndicator: React.FC<StatusIndicatorProps> = ({
  kind,
  label,
  className = '',
}) => {
  return (
    <span
      className={`inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-[var(--citizen-radius-sm)] border text-[11px] font-semibold leading-snug ${STYLE_MAP[kind]} ${className}`}
    >
      {renderIcon(kind)}
      <span>{label}</span>
    </span>
  );
};
