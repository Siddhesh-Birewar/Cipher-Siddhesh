import React, { useMemo, useState } from 'react';
import { Eye, File, FileAudio, FileText, Image as ImageIcon, Video } from 'lucide-react';
import { EvidenceCategory, LanguageCode } from '../../../types/cipher';
import { OperationalStatePanel } from '../../components/OperationalStatePanel';
import { Button } from '../../components/ui/Button';
import { StatusIndicator } from '../../components/ui/StatusIndicator';
import { InlineNotice, Surface } from '../../components/ui/Surface';
import { CITIZEN_COPY } from '../../i18n/citizenCopy';
import { CaseResourceState, RegisteredCaseEvidence } from '../caseTypes';
import { RegisteredEvidenceModal } from './RegisteredEvidenceModal';

interface RegisteredEvidenceSectionProps {
  language: LanguageCode;
  evidenceState: CaseResourceState<RegisteredCaseEvidence[]>;
  onRetry: () => void;
}

function getCategoryIcon(category: EvidenceCategory) {
  switch (category) {
    case 'photo':
      return ImageIcon;
    case 'video':
      return Video;
    case 'audio':
      return FileAudio;
    case 'pdf':
    case 'document':
      return FileText;
    default:
      return File;
  }
}

/**
 * Authoritative read-only view of registered grievance evidence.
 * Does not offer local Replace/Remove controls and never guesses preview/download URLs.
 */
export const RegisteredEvidenceSection: React.FC<RegisteredEvidenceSectionProps> = ({
  language,
  evidenceState,
  onRetry,
}) => {
  const copy = CITIZEN_COPY[language].cases;
  const evCopy = copy.evidence;
  const [selectedEvidence, setSelectedEvidence] = useState<RegisteredCaseEvidence | null>(null);

  const loadedItems = useMemo(() => {
    if (
      evidenceState.status === 'available' ||
      evidenceState.status === 'refreshing' ||
      evidenceState.status === 'stale'
    ) {
      return evidenceState.data;
    }
    return null;
  }, [evidenceState]);

  return (
    <section aria-labelledby="registered-evidence-heading" className="space-y-4">
      <div className="space-y-1">
        <span className="citizen-eyebrow block text-[10px] devanagari-safe">
          {evCopy.eyebrow}
        </span>
        <h3
          id="registered-evidence-heading"
          className="font-heading text-base font-bold text-[var(--citizen-navy)] devanagari-safe"
        >
          {evCopy.heading}
        </h3>
        <p className="text-xs text-[var(--citizen-text-muted)] devanagari-safe">
          {evCopy.subtitle}
        </p>
      </div>

      {(evidenceState.status === 'idle' || evidenceState.status === 'loading') && (
        <OperationalStatePanel
          kind="loading"
          title={evCopy.loadingTitle}
          description={evCopy.loadingBody}
        />
      )}

      {evidenceState.status === 'unavailable' && (
        <OperationalStatePanel
          kind="unavailable"
          title={evCopy.unavailableTitle}
          description={evidenceState.reason}
        />
      )}

      {evidenceState.status === 'unauthenticated' && (
        <OperationalStatePanel
          kind="unauthenticated"
          title={copy.states.unauthenticatedTitle}
          description={evidenceState.message}
        />
      )}

      {evidenceState.status === 'forbidden' && (
        <OperationalStatePanel
          kind="forbidden"
          title={copy.states.forbiddenTitle}
          description={evidenceState.message}
        />
      )}

      {evidenceState.status === 'error' && (
        <OperationalStatePanel
          kind="error"
          title={evCopy.errorTitle}
          description={evidenceState.error.message}
          actionLabel={copy.workspace.retryBtn}
          onAction={onRetry}
        />
      )}

      {evidenceState.status === 'empty' && (
        <OperationalStatePanel
          kind="empty"
          title={evCopy.emptyTitle}
          description={evidenceState.message}
        />
      )}

      {loadedItems !== null && (
        <div className="space-y-3">
          {evidenceState.status === 'stale' && (
            <InlineNotice variant="warning" className="devanagari-safe">
              {evidenceState.staleReason}
            </InlineNotice>
          )}

          <Surface level={1} padding="none" className="divide-y divide-[var(--citizen-border)]">
            {loadedItems.map((item) => {
              const Icon = getCategoryIcon(item.category);
              return (
                <div
                  key={item.evidenceId}
                  className="px-4 sm:px-5 py-3.5 flex flex-col sm:flex-row sm:items-center justify-between gap-3"
                >
                  <div className="flex items-start gap-3 min-w-0">
                    <div className="w-9 h-9 rounded-[var(--citizen-radius-md)] bg-[var(--citizen-canvas)] border border-[var(--citizen-border)] flex items-center justify-center shrink-0">
                      <Icon
                        className="w-4 h-4 text-[var(--citizen-brass-text)]"
                        aria-hidden="true"
                      />
                    </div>
                    <div className="min-w-0 space-y-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <p className="text-sm font-medium text-[var(--citizen-navy)] truncate">
                          {item.fileName}
                        </p>
                        <StatusIndicator kind="info" label={evCopy.registeredReadOnlyBadge} />
                        {item.processingStatus && (
                          <StatusIndicator kind="info" label={item.processingStatus} />
                        )}
                      </div>
                      <p className="text-xs text-[var(--citizen-text-muted)]">
                        {item.sizeLabel ? `${item.sizeLabel} · ` : ''}
                        {item.mimeType} · {item.uploadedAt}
                      </p>
                      {item.citizenDescription && (
                        <p className="text-xs text-[var(--citizen-text-secondary)]">
                          {item.citizenDescription}
                        </p>
                      )}
                    </div>
                  </div>

                  <Button
                    variant="secondary"
                    size="sm"
                    onClick={() => setSelectedEvidence(item)}
                    className="shrink-0 devanagari-safe"
                  >
                    <Eye className="w-3.5 h-3.5 text-[var(--citizen-navy)]" aria-hidden="true" />
                    <span>{evCopy.inspectBtn}</span>
                  </Button>
                </div>
              );
            })}
          </Surface>
        </div>
      )}

      <RegisteredEvidenceModal
        evidence={selectedEvidence}
        language={language}
        onClose={() => setSelectedEvidence(null)}
      />
    </section>
  );
};
