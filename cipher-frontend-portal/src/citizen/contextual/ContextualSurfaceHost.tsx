import React from 'react';
import { AnimatePresence } from 'motion/react';
import { LanguageCode } from '../../types/cipher';
import { CITIZEN_COPY } from '../i18n/citizenCopy';
import { useContextualSurface } from './ContextualSurfaceContext';
import { EvidenceSurface } from './EvidenceSurface';
import { FloatingSurface } from './FloatingSurface';
import { ReviewSurface } from './ReviewSurface';
import { VoiceSurface } from './VoiceSurface';

interface ContextualSurfaceHostProps {
  language: LanguageCode;
  onChangeLanguage: (lang: LanguageCode) => void;
  onViewGrievance?: (referenceId: string) => void;
  onAfterDiscard?: () => void;
}

/**
 * Central typed host for active contextual tools (`voice`, `evidence`, `review`).
 * Enforces single primary surface visibility at a time without stacking overlays.
 */
export const ContextualSurfaceHost: React.FC<ContextualSurfaceHostProps> = ({
  language,
  onChangeLanguage,
  onViewGrievance,
  onAfterDiscard,
}) => {
  const { activeSurface, evidenceAcceptHint, openSurface, closeSurface } =
    useContextualSurface();
  const copy = CITIZEN_COPY[language].surfaces;

  return (
    <>
      <AnimatePresence>
        {activeSurface === 'voice' && (
          <VoiceSurface
            key="cipher-immersive-voice-surface"
            language={language}
            onChangeLanguage={onChangeLanguage}
            onClose={closeSurface}
          />
        )}
      </AnimatePresence>

      <FloatingSurface
        open={activeSurface === 'evidence'}
        title={copy.evidenceTitle}
        closeLabel={copy.closeSurface}
        variant="floating"
        widthClass="max-w-[720px]"
        onClose={closeSurface}
      >
        {activeSurface === 'evidence' && (
          <EvidenceSurface
            language={language}
            acceptHint={evidenceAcceptHint}
            onClose={closeSurface}
          />
        )}
      </FloatingSurface>

      <FloatingSurface
        open={activeSurface === 'review'}
        title={copy.reviewTitle}
        closeLabel={copy.closeSurface}
        variant="modal"
        widthClass="max-w-[820px]"
        onClose={closeSurface}
      >
        {activeSurface === 'review' && (
          <ReviewSurface
            language={language}
            onClose={closeSurface}
            onOpenEvidence={() =>
              openSurface('evidence', null, { returnSurface: 'review' })
            }
            onViewGrievance={onViewGrievance}
            onAfterDiscard={onAfterDiscard}
          />
        )}
      </FloatingSurface>
    </>
  );
};
