import React from 'react';
import {
  AlertCircle,
  Clock,
  Inbox,
  Loader2,
  Lock,
  WifiOff,
} from 'lucide-react';
import { Button } from './ui/Button';

export type OperationalPanelKind =
  | 'loading'
  | 'empty'
  | 'unavailable'
  | 'unauthenticated'
  | 'forbidden'
  | 'error'
  | 'uncertain';

interface OperationalStatePanelProps {
  kind: OperationalPanelKind;
  title: string;
  description: string;
  actionLabel?: string;
  onAction?: () => void;
}

const RAIL_AND_BG: Record<OperationalPanelKind, string> = {
  loading: 'bg-[var(--citizen-surface)] border-[var(--citizen-border)] border-l-[3px] border-l-[var(--citizen-navy)]',
  empty: 'bg-[var(--citizen-surface)] border-[var(--citizen-border)]',
  unavailable:
    'bg-[var(--citizen-unavailable-bg)] border-[var(--citizen-unavailable-border)] border-l-[3px] border-l-[var(--citizen-brass)]',
  unauthenticated:
    'bg-[var(--citizen-warning-bg)] border-[var(--citizen-warning-border)] border-l-[3px] border-l-[var(--citizen-warning-text)]',
  forbidden:
    'bg-[var(--citizen-error-bg)] border-[var(--citizen-error-border)] border-l-[3px] border-l-[var(--citizen-error-text)]',
  error:
    'bg-[var(--citizen-error-bg)] border-[var(--citizen-error-border)] border-l-[3px] border-l-[var(--citizen-error-text)]',
  uncertain:
    'bg-[var(--citizen-warning-bg)] border-[var(--citizen-warning-border)] border-l-[3px] border-l-[var(--citizen-warning-text)]',
};

export const OperationalStatePanel: React.FC<OperationalStatePanelProps> = ({
  kind,
  title,
  description,
  actionLabel,
  onAction,
}) => {
  const isAlert = kind === 'error' || kind === 'uncertain' || kind === 'forbidden';

  const icon = (() => {
    switch (kind) {
      case 'loading':
        return (
          <Loader2
            className="w-5 h-5 text-[var(--citizen-navy)] animate-spin shrink-0"
            aria-hidden="true"
          />
        );
      case 'empty':
        return (
          <Inbox className="w-5 h-5 text-[var(--citizen-text-muted)] shrink-0" aria-hidden="true" />
        );
      case 'unauthenticated':
        return (
          <Lock className="w-5 h-5 text-[var(--citizen-warning-text)] shrink-0" aria-hidden="true" />
        );
      case 'forbidden':
        return (
          <Lock className="w-5 h-5 text-[var(--citizen-error-text)] shrink-0" aria-hidden="true" />
        );
      case 'uncertain':
        return (
          <Clock className="w-5 h-5 text-[var(--citizen-warning-text)] shrink-0" aria-hidden="true" />
        );
      case 'error':
        return (
          <AlertCircle
            className="w-5 h-5 text-[var(--citizen-error-text)] shrink-0"
            aria-hidden="true"
          />
        );
      default:
        return (
          <WifiOff
            className="w-5 h-5 text-[var(--citizen-brass-text)] shrink-0"
            aria-hidden="true"
          />
        );
    }
  })();

  return (
    <div
      role={isAlert ? 'alert' : 'status'}
      aria-live={isAlert ? 'assertive' : 'polite'}
      className={`rounded-[var(--citizen-radius-lg)] border p-5 sm:p-6 flex flex-col sm:flex-row sm:items-center justify-between gap-4 ${RAIL_AND_BG[kind]}`}
    >
      <div className="flex items-start gap-3.5 max-w-[var(--citizen-max-reading)]">
        <div className="mt-0.5">{icon}</div>
        <div className="space-y-1">
          <h2 className="font-heading text-sm sm:text-base font-bold text-[var(--citizen-navy)] devanagari-safe">
            {title}
          </h2>
          <p className="text-xs sm:text-sm text-[var(--citizen-text-secondary)] leading-relaxed devanagari-safe">
            {description}
          </p>
        </div>
      </div>

      {actionLabel && onAction && (
        <Button
          variant="secondary"
          size="md"
          onClick={onAction}
          className="self-start sm:self-auto shrink-0 devanagari-safe"
        >
          {actionLabel}
        </Button>
      )}
    </div>
  );
};
