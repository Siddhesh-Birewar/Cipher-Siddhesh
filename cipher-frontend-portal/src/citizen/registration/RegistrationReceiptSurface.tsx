import React, { useState } from 'react';
import { ArrowRight, Check, Copy, Download, Lock, PlusCircle } from 'lucide-react';
import { LanguageCode } from '../../types/cipher';
import { Button } from '../components/ui/Button';
import { StatusIndicator } from '../components/ui/StatusIndicator';
import { RegistrationReceipt } from '../domain/types';
import { CITIZEN_COPY } from '../i18n/citizenCopy';
import { InstitutionalSeal } from './InstitutionalSeal';
import { RegistrationAttemptId } from './registrationTypes';

interface RegistrationReceiptSurfaceProps {
  language: LanguageCode;
  receipt: RegistrationReceipt;
  attemptId?: RegistrationAttemptId;
  sealConsumed: boolean;
  canViewCase?: boolean;
  onSealSettled: () => void;
  onExportLocalCopy: () => void;
  onStartNewReport: () => void;
  onViewGrievance?: (referenceId: string) => void;
  onClose: () => void;
}

/**
 * Authoritative receipt surface renderable exclusively when a genuine server
 * registration response has passed `validateRegistrationReceiptPayload`.
 */
export const RegistrationReceiptSurface: React.FC<RegistrationReceiptSurfaceProps> = ({
  language,
  receipt,
  sealConsumed,
  canViewCase = false,
  onSealSettled,
  onExportLocalCopy,
  onStartNewReport,
  onViewGrievance,
  onClose,
}) => {
  const copy = CITIZEN_COPY[language].review;
  const [copyState, setCopyState] = useState<'idle' | 'copied' | 'failed'>('idle');

  const formatRegisteredAt = (iso: string) => {
    const dt = new Date(iso);
    if (Number.isNaN(dt.getTime())) return iso;
    const locale = language === 'hi' ? 'hi-IN' : language === 'mr' ? 'mr-IN' : 'en-IN';
    try {
      return dt.toLocaleString(locale, { dateStyle: 'medium', timeStyle: 'short' });
    } catch {
      return iso;
    }
  };

  const handleCopyReference = async () => {
    if (typeof navigator === 'undefined' || !navigator.clipboard?.writeText) {
      setCopyState('failed');
      return;
    }
    try {
      await navigator.clipboard.writeText(receipt.officialReferenceId);
      setCopyState('copied');
      window.setTimeout(() => setCopyState('idle'), 2000);
    } catch {
      setCopyState('failed');
    }
  };

  return (
    <div className="max-w-[640px] mx-auto space-y-6 py-2">
      {/* Header + Signature Institutional Seal */}
      <div className="flex flex-col items-center text-center space-y-3 pb-5 border-b border-[var(--citizen-brass-hairline)]">
        <InstitutionalSeal animate={!sealConsumed} onSettled={onSealSettled} />
        <StatusIndicator kind="success" label={copy.registeredBadge} />
        <span className="citizen-eyebrow block text-[10.5px] devanagari-safe">
          {copy.receiptEyebrow}
        </span>
        <h3 className="font-heading text-xl font-bold text-[var(--citizen-navy)] devanagari-safe">
          {copy.receiptHeading}
        </h3>
        <p className="text-xs sm:text-sm text-[var(--citizen-text-secondary)] max-w-md devanagari-safe">
          {copy.receiptSubtitle}
        </p>
      </div>

      {/* Authoritative Reference Block */}
      <div className="p-4 rounded-[var(--citizen-radius-lg)] bg-[var(--citizen-surface)] border border-[var(--citizen-border)] space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <span className="text-[11px] font-medium text-[var(--citizen-text-muted)] block devanagari-safe">
              {copy.referenceLabel}
            </span>
            <p className="font-mono text-base sm:text-lg font-bold text-[var(--citizen-navy)] break-all mt-0.5">
              {receipt.officialReferenceId}
            </p>
          </div>
          <Button variant="secondary" size="sm" onClick={() => void handleCopyReference()}>
            {copyState === 'copied' ? (
              <Check className="w-3.5 h-3.5 text-[var(--citizen-success-text)]" aria-hidden="true" />
            ) : (
              <Copy className="w-3.5 h-3.5 text-[var(--citizen-brass-text)]" aria-hidden="true" />
            )}
            <span className="devanagari-safe">
              {copyState === 'copied' ? copy.copiedRefBtn : copy.copyRefBtn}
            </span>
          </Button>
        </div>

        {copyState === 'failed' && (
          <p role="status" className="text-xs text-[var(--citizen-warning-text)] devanagari-safe">
            {copy.copyRefFailed}
          </p>
        )}

        <dl className="grid grid-cols-1 sm:grid-cols-3 gap-3 pt-3 border-t border-[var(--citizen-border)] text-xs devanagari-safe">
          <div>
            <dt className="text-[var(--citizen-text-muted)]">{copy.registeredAtLabel}</dt>
            <dd className="font-medium text-[var(--citizen-navy)] mt-0.5">
              {formatRegisteredAt(receipt.registeredAt)}
            </dd>
          </div>
          <div>
            <dt className="text-[var(--citizen-text-muted)]">{copy.statusLabel}</dt>
            <dd className="font-medium text-[var(--citizen-navy)] mt-0.5">
              {receipt.initialStatus}
            </dd>
          </div>
          <div>
            <dt className="text-[var(--citizen-text-muted)]">{copy.departmentLabel}</dt>
            <dd className="font-medium text-[var(--citizen-navy)] mt-0.5">
              {receipt.assignedDepartment || copy.pendingAssignment}
            </dd>
          </div>
        </dl>
      </div>

      {/* Authority & Procedural Disclosures */}
      <div className="p-3.5 rounded-[var(--citizen-radius-md)] bg-[var(--citizen-canvas)] border border-[var(--citizen-border)] space-y-2 text-xs text-[var(--citizen-text-secondary)] devanagari-safe">
        <p className="flex items-start gap-2">
          <Lock className="w-3.5 h-3.5 text-[var(--citizen-success-text)] shrink-0 mt-0.5" aria-hidden="true" />
          <span>{copy.receiptNonFirNote}</span>
        </p>
        <p className="text-[11px] text-[var(--citizen-text-muted)] pl-5">{copy.receiptSealNote}</p>
        {!canViewCase && (
          <p className="text-[11px] text-[var(--citizen-text-muted)] pl-5">
            {copy.viewGrievanceUnavailableNote}
          </p>
        )}
      </div>

      {/* Receipt Actions */}
      <div className="flex flex-wrap items-center justify-between gap-2 pt-2 border-t border-[var(--citizen-border)]">
        <div className="flex flex-wrap gap-2">
          {canViewCase && onViewGrievance && (
            <Button
              variant="primary"
              size="md"
              onClick={() => onViewGrievance(receipt.officialReferenceId)}
            >
              <span className="devanagari-safe">{copy.viewGrievanceBtn}</span>
              <ArrowRight className="w-4 h-4 text-[var(--citizen-brass-hairline)]" aria-hidden="true" />
            </Button>
          )}
          <Button variant="secondary" size="md" onClick={onExportLocalCopy}>
            <Download className="w-4 h-4 text-[var(--citizen-brass-text)]" aria-hidden="true" />
            <span className="devanagari-safe">{copy.exportLocalDraft}</span>
          </Button>
          <Button variant="secondary" size="md" onClick={onStartNewReport}>
            <PlusCircle className="w-4 h-4 text-[var(--citizen-navy)]" aria-hidden="true" />
            <span className="devanagari-safe">{copy.startNewReportBtn}</span>
          </Button>
        </div>

        <Button variant={canViewCase ? 'secondary' : 'primary'} size="md" onClick={onClose}>
          <span className="devanagari-safe">{copy.closeBtn}</span>
        </Button>
      </div>
    </div>
  );
};
