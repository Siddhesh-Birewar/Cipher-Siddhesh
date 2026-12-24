import React, { useEffect, useState } from 'react';
import { LayoutGroup, motion } from 'motion/react';
import { LanguageCode } from '../../types/cipher';
import { CipherEmblemWatermark } from '../brand/CipherEmblem';
import { CITIZEN_EASE_OUT, useCitizenReducedMotion } from '../components/motion/motionTokens';
import { useContextualSurface } from '../contextual/ContextualSurfaceContext';
import { ContextualActionHint } from '../domain/types';
import { CitizenStaticRouteId } from '../routes';
import { useCitizenDraft } from '../state/CitizenDraftContext';
import { useCitizenServices } from '../state/CitizenServicesContext';
import { ConversationComposer } from './ConversationComposer';
import { ConversationViewport } from './ConversationViewport';
import {
  ConversationWelcomeFooter,
  ConversationWelcomeHeader,
} from './ConversationWelcome';

interface ConversationWorkspaceProps {
  language: LanguageCode;
  composerText: string;
  onChangeComposerText: (next: string) => void;
  onNavigate: (route: CitizenStaticRouteId) => void;
}

/**
 * Unified Conversation Workspace hosting both Welcome and Active modes cleanly.
 * Renders `ConversationComposer` in a single invariant React fiber slot wrapped
 * in `motion.div layout="position"` so the Welcome-to-Conversation transition
 * preserves exact `<textarea>` DOM node identity, focus, and cursor state.
 */
export const ConversationWorkspace: React.FC<ConversationWorkspaceProps> = ({
  language,
  composerText,
  onChangeComposerText,
  onNavigate,
}) => {
  const { capabilities } = useCitizenServices();
  const {
    messages,
    attachments,
    citizenStatements,
    intakeError,
    isSendingMessage,
    sendIntakeMessage,
    clearIntakeError,
    syncSessionLanguage,
  } = useCitizenDraft();
  const { openSurface } = useContextualSurface();
  const reduce = useCitizenReducedMotion();

  useEffect(() => {
    void syncSessionLanguage(language);
  }, [language, syncSessionLanguage]);

  const isActive = citizenStatements.length > 0;
  // Replay only once per fresh empty arrival; never replay if session already has statements or on state/language flips
  const [shouldAnimateWelcome, setShouldAnimateWelcome] = useState(!isActive);

  useEffect(() => {
    if (isActive) {
      setShouldAnimateWelcome(false);
      return;
    }
    if (shouldAnimateWelcome) {
      const timer = window.setTimeout(() => setShouldAnimateWelcome(false), 1100);
      return () => window.clearTimeout(timer);
    }
  }, [isActive, shouldAnimateWelcome]);

  const handleSend = async (trimmed: string) => {
    await sendIntakeMessage(trimmed, language, () => {
      onChangeComposerText('');
    });
  };

  const handleActionHint = (hint: ContextualActionHint) => {
    switch (hint.kind) {
      case 'attach_document':
        openSurface('evidence', null, { evidenceAcceptHint: 'all' });
        break;
      case 'record_voice':
        openSurface('voice', null);
        break;
      case 'open_review':
        openSurface('review', null);
        break;
      case 'clarify_in_composer': {
        const el = document.getElementById('citizen-unified-composer');
        if (el instanceof HTMLTextAreaElement) el.focus();
        break;
      }
      default:
        break;
    }
  };

  return (
    <LayoutGroup id="citizen-conversation-transform">
      <div className="relative flex-1 min-h-0 flex flex-col">
        <CipherEmblemWatermark quiet={isActive} />

        {!isActive ? (
          <div
            key="welcome-header-slot"
            className="relative z-10 flex-1 min-h-0 overflow-y-auto px-4 sm:px-6 lg:px-8 pt-2 sm:pt-4 pb-5 sm:pb-8 [@media(max-height:800px)]:pb-4 flex flex-col"
          >
            <div className="mt-auto mb-0 w-full">
              <ConversationWelcomeHeader
                language={language}
                animateArrival={shouldAnimateWelcome}
              />
            </div>
          </div>
        ) : (
          <ConversationViewport
            key="active-viewport-slot"
            messages={messages}
            attachments={attachments}
            language={language}
            intakeAvailable={capabilities.intake.available}
            intakeError={intakeError}
            onDismissError={clearIntakeError}
            onOpenReview={() => openSurface('review')}
            onTriggerActionHint={handleActionHint}
          />
        )}

        {/* Invariant Composer Slot (same parent index across Welcome <-> Active preserves exact DOM identity) */}
        <motion.div
          key="persistent-composer-slot"
          layout="position"
          transition={{
            duration: reduce ? 0 : 0.48,
            ease: CITIZEN_EASE_OUT,
          }}
          className={`relative z-10 shrink-0 px-4 sm:px-6 lg:px-8 ${
            isActive
              ? 'pb-4 sm:pb-6 pt-2 bg-gradient-to-t from-[var(--citizen-canvas)] via-[var(--citizen-canvas)] to-transparent'
              : ''
          }`}
        >
          <ConversationComposer
            value={composerText}
            onChange={onChangeComposerText}
            onSubmit={handleSend}
            language={language}
            isSubmitting={isSendingMessage}
            isWelcome={!isActive}
          />
        </motion.div>

        {!isActive && (
          <div
            key="welcome-footer-slot"
            className="relative z-10 shrink-0 sm:flex-[0.5] min-h-0 px-3 sm:px-6 lg:px-8 pt-3 sm:pt-4 pb-3 sm:pb-5 flex flex-col items-center justify-start"
          >
            <ConversationWelcomeFooter
              language={language}
              intakeAvailable={capabilities.intake.available}
              animateArrival={shouldAnimateWelcome}
              onNavigate={onNavigate}
            />
          </div>
        )}
      </div>
    </LayoutGroup>
  );
};
