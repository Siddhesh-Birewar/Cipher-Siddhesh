import React, { useState } from 'react';
import { Bell, Globe, Lock, Mail, MessageCircle, Send, ShieldCheck } from 'lucide-react';
import { LANGUAGES } from '../../../data/translations';
import { LanguageCode } from '../../../types/cipher';
import { ConfirmDialog } from '../../components/ConfirmDialog';
import { OperationalStatePanel } from '../../components/OperationalStatePanel';
import { Button } from '../../components/ui/Button';
import { Checkbox } from '../../components/ui/FormFields';
import { StatusIndicator } from '../../components/ui/StatusIndicator';
import { InlineNotice, Surface } from '../../components/ui/Surface';
import { CITIZEN_COPY } from '../../i18n/citizenCopy';
import { useCitizenServices } from '../../state/CitizenServicesContext';
import { CommunicationChannelKey } from '../preferenceTypes';
import { useCommunicationPreferences } from '../useCommunicationPreferences';

interface CommunicationPreferencesProps {
  language: LanguageCode;
}

function getChannelIcon(channel: CommunicationChannelKey) {
  switch (channel) {
    case 'in_portal':
      return Bell;
    case 'email':
      return Mail;
    case 'telegram':
      return Send;
    case 'whatsapp':
      return MessageCircle;
  }
}

/**
 * Citizen Communication Preferences section separating authoritative saved records
 * from local unsaved edits, representing In-portal, Email, Telegram, and WhatsApp
 * channel association & verification states independently without inventing defaults.
 */
export const CommunicationPreferences: React.FC<CommunicationPreferencesProps> = ({
  language,
}) => {
  const { services, capabilities } = useCitizenServices();
  const copy = CITIZEN_COPY[language].preferences;
  const statesCopy = CITIZEN_COPY[language].cases.states;

  const prefHook = useCommunicationPreferences(language, services);
  const [confirmRemoveChannel, setConfirmRemoveChannel] =
    useState<CommunicationChannelKey | null>(null);

  const channelLabel = (channel: CommunicationChannelKey): string => {
    switch (channel) {
      case 'in_portal':
        return copy.channelInPortal;
      case 'email':
        return copy.channelEmail;
      case 'telegram':
        return copy.channelTelegram;
      case 'whatsapp':
        return copy.channelWhatsApp;
    }
  };

  const staticChannelRows: { key: CommunicationChannelKey; desc: string }[] = [
    { key: 'in_portal', desc: copy.inPortalDesc },
    { key: 'email', desc: copy.emailDesc },
    { key: 'telegram', desc: copy.telegramDesc },
    { key: 'whatsapp', desc: copy.whatsappDesc },
  ];

  return (
    <div className="space-y-6 pt-2">
      <div className="space-y-1">
        <span className="citizen-eyebrow block text-[10.5px] devanagari-safe">
          {copy.eyebrow}
        </span>
        <h2 className="font-heading text-base sm:text-lg font-bold text-[var(--citizen-navy)] devanagari-safe">
          {copy.heading}
        </h2>
        <p className="text-xs sm:text-sm text-[var(--citizen-text-secondary)] leading-relaxed devanagari-safe">
          {copy.subtitle}
        </p>
      </div>

      {(prefHook.preferencesState.status === 'idle' ||
        prefHook.preferencesState.status === 'loading') && (
        <OperationalStatePanel
          kind="loading"
          title={copy.loadingTitle}
          description={copy.loadingBody}
        />
      )}

      {prefHook.preferencesState.status === 'unauthenticated' && (
        <OperationalStatePanel
          kind="unauthenticated"
          title={statesCopy.unauthenticatedTitle}
          description={prefHook.preferencesState.message}
        />
      )}

      {prefHook.preferencesState.status === 'forbidden' && (
        <OperationalStatePanel
          kind="forbidden"
          title={statesCopy.forbiddenTitle}
          description={prefHook.preferencesState.message}
        />
      )}

      {prefHook.preferencesState.status === 'error' && (
        <OperationalStatePanel
          kind="error"
          title={copy.errorTitle}
          description={prefHook.preferencesState.error.message}
          actionLabel={copy.retryBtn}
          onAction={() => void prefHook.refreshPreferences()}
        />
      )}

      {prefHook.preferencesState.status === 'unavailable' && (
        <div className="space-y-4">
          <OperationalStatePanel
            kind="unavailable"
            title={copy.unavailableTitle}
            description={copy.unavailableBody}
          />

          {/* Honest Static Channel Availability Explanations (No Fake Linked Accounts) */}
          <Surface level={1} padding="md" className="space-y-3">
            <h3 className="font-heading text-sm font-bold text-[var(--citizen-navy)] devanagari-safe">
              {copy.channelsHeading}
            </h3>
            <div className="divide-y divide-[var(--citizen-border)]">
              {staticChannelRows.map((row) => {
                const Icon = getChannelIcon(row.key);
                return (
                  <div key={row.key} className="py-3 first:pt-0 last:pb-0 space-y-1">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="inline-flex items-center gap-2 text-sm font-semibold text-[var(--citizen-navy)] devanagari-safe">
                        <Icon
                          className="w-4 h-4 text-[var(--citizen-brass-text)]"
                          aria-hidden="true"
                        />
                        <span>{channelLabel(row.key)}</span>
                      </span>
                      <StatusIndicator kind="unavailable" label={copy.statusUnavailableBadge} />
                    </div>
                    <p className="text-xs text-[var(--citizen-text-secondary)] pl-6 devanagari-safe">
                      {row.desc}
                    </p>
                  </div>
                );
              })}
            </div>
          </Surface>
        </div>
      )}

      {/* Loaded Authoritative Preferences */}
      {prefHook.savedPreferences && prefHook.editBuffer && (
        <div className="space-y-6">
          {prefHook.mutationState.status === 'conflict' && (
            <InlineNotice variant="warning" className="devanagari-safe">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span>{prefHook.mutationState.message}</span>
                <Button variant="secondary" size="sm" onClick={prefHook.discardChanges}>
                  {copy.reloadLatestBtn}
                </Button>
              </div>
            </InlineNotice>
          )}

          {prefHook.mutationState.status === 'uncertain' && (
            <InlineNotice variant="warning" className="devanagari-safe">
              {prefHook.mutationState.message}
            </InlineNotice>
          )}

          {prefHook.mutationState.status === 'failed' && (
            <InlineNotice variant="error">{prefHook.mutationState.error.message}</InlineNotice>
          )}

          {prefHook.mutationState.status === 'confirmed' && (
            <InlineNotice variant="info" className="devanagari-safe">
              <span className="inline-flex items-center gap-1.5">
                <ShieldCheck className="w-4 h-4 text-[var(--citizen-success-text)]" aria-hidden="true" />
                <span>{copy.savedConfirmedNote}</span>
              </span>
            </InlineNotice>
          )}

          {/* 1. Communication Channels */}
          <Surface level={1} padding="md" className="space-y-3">
            <h3 className="font-heading text-sm font-bold text-[var(--citizen-navy)] devanagari-safe">
              {copy.channelsHeading}
            </h3>
            <div className="divide-y divide-[var(--citizen-border)]">
              {prefHook.savedPreferences.channels.map((ch) => {
                const Icon = getChannelIcon(ch.channel);
                return (
                  <div
                    key={ch.channel}
                    className="py-3 first:pt-0 last:pb-0 flex flex-col sm:flex-row sm:items-center justify-between gap-2"
                  >
                    <div className="space-y-1 min-w-0">
                      <div className="flex flex-wrap items-center gap-2">
                        <Icon
                          className="w-4 h-4 text-[var(--citizen-brass-text)] shrink-0"
                          aria-hidden="true"
                        />
                        <span className="text-sm font-semibold text-[var(--citizen-navy)] devanagari-safe">
                          {channelLabel(ch.channel)}
                        </span>
                        <StatusIndicator
                          kind={
                            ch.status === 'verified'
                              ? 'success'
                              : ch.status === 'verification_pending'
                              ? 'review_needed'
                              : ch.status === 'unavailable'
                              ? 'unavailable'
                              : 'info'
                          }
                          label={ch.status}
                        />
                      </div>
                      {ch.maskedDestination && (
                        <p className="font-mono text-xs text-[var(--citizen-text-primary)] pl-6">
                          {ch.maskedDestination}
                        </p>
                      )}
                      {ch.associationNotice && (
                        <p className="text-xs text-[var(--citizen-text-secondary)] pl-6">
                          {ch.associationNotice}
                        </p>
                      )}
                    </div>

                    {capabilities.channelAssociations.available && ch.canRemove && (
                      <Button
                        variant="destructive"
                        size="sm"
                        onClick={() => setConfirmRemoveChannel(ch.channel)}
                        className="shrink-0 devanagari-safe"
                      >
                        {copy.removeChannelBtn}
                      </Button>
                    )}
                  </div>
                );
              })}
            </div>
          </Surface>

          {/* 2. Notification Categories */}
          {prefHook.savedPreferences.categories.length > 0 && (
            <Surface level={1} padding="md" className="space-y-3">
              <h3 className="font-heading text-sm font-bold text-[var(--citizen-navy)] devanagari-safe">
                {copy.categoriesHeading}
              </h3>
              <div className="divide-y divide-[var(--citizen-border)]">
                {prefHook.savedPreferences.categories.map((cat) => (
                  <div key={cat.categoryId} className="py-3 first:pt-0 last:pb-0 space-y-1">
                    <div className="flex items-start justify-between gap-3">
                      <Checkbox
                        id={`pref-cat-${cat.categoryId}`}
                        checked={Boolean(prefHook.editBuffer?.enabledCategories[cat.categoryId])}
                        disabled={cat.mandatory || !cat.editable}
                        onChange={(e) => prefHook.toggleCategory(cat.categoryId, e.target.checked)}
                        label={cat.label}
                        description={cat.description ?? undefined}
                      />
                      {cat.mandatory && (
                        <StatusIndicator kind="info" label={copy.mandatoryBadge} />
                      )}
                    </div>
                  </div>
                ))}
              </div>
            </Surface>
          )}

          {/* 3. Communication Language (Separate from Display Language) */}
          {prefHook.savedPreferences.supportedLanguages.length > 0 && (
            <Surface level={1} padding="md" className="space-y-2.5">
              <div className="flex items-center gap-2">
                <Globe className="w-4 h-4 text-[var(--citizen-brass-text)]" aria-hidden="true" />
                <h3 className="font-heading text-sm font-bold text-[var(--citizen-navy)] devanagari-safe">
                  {copy.commLanguageHeading}
                </h3>
              </div>
              <p className="text-xs text-[var(--citizen-text-secondary)] devanagari-safe">
                {copy.commLanguageNote}
              </p>
              <div className="flex flex-wrap gap-2 pt-1">
                {LANGUAGES.filter((l) =>
                  prefHook.savedPreferences?.supportedLanguages.includes(l.code)
                ).map((l) => (
                  <Button
                    key={l.code}
                    variant={
                      prefHook.editBuffer?.communicationLanguage === l.code
                        ? 'primary'
                        : 'secondary'
                    }
                    size="sm"
                    onClick={() => prefHook.setCommunicationLanguage(l.code)}
                    className="devanagari-safe"
                  >
                    {l.nativeLabel}
                  </Button>
                ))}
              </div>
            </Surface>
          )}

          {/* 4. Authoritative Consent Records */}
          {prefHook.savedPreferences.consents.length > 0 && (
            <Surface level={1} padding="md" className="space-y-3">
              <div className="flex items-center gap-2">
                <Lock className="w-4 h-4 text-[var(--citizen-brass-text)]" aria-hidden="true" />
                <h3 className="font-heading text-sm font-bold text-[var(--citizen-navy)] devanagari-safe">
                  {copy.consentHeading}
                </h3>
              </div>
              <div className="divide-y divide-[var(--citizen-border)]">
                {prefHook.savedPreferences.consents.map((con) => (
                  <div key={con.consentId} className="py-3 first:pt-0 last:pb-0 space-y-2">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="text-xs font-semibold text-[var(--citizen-navy)]">
                        {con.purpose} ({channelLabel(con.channel)})
                      </span>
                      <StatusIndicator
                        kind={con.status === 'granted' ? 'success' : 'info'}
                        label={con.status}
                      />
                    </div>
                    <p className="text-xs text-[var(--citizen-text-secondary)] whitespace-pre-wrap">
                      {con.disclosureText}
                    </p>
                    {capabilities.communicationConsent.available && (
                      <div className="flex flex-wrap gap-2 pt-1">
                        {con.status !== 'granted' && con.canGrant && (
                          <Button
                            variant="secondary"
                            size="sm"
                            onClick={() =>
                              void prefHook.recordConsentDecision(
                                con.consentId,
                                con.disclosureVersion,
                                true
                              )
                            }
                            className="devanagari-safe"
                          >
                            {copy.grantConsentBtn}
                          </Button>
                        )}
                        {con.status === 'granted' && con.canWithdraw && (
                          <Button
                            variant="destructive"
                            size="sm"
                            onClick={() =>
                              void prefHook.recordConsentDecision(
                                con.consentId,
                                con.disclosureVersion,
                                false
                              )
                            }
                            className="devanagari-safe"
                          >
                            {copy.withdrawConsentBtn}
                          </Button>
                        )}
                      </div>
                    )}
                  </div>
                ))}
              </div>
            </Surface>
          )}

          {/* Save / Discard Bar (Visible only when unsaved buffer changes exist) */}
          {prefHook.isDirty && (
            <Surface
              level={2}
              padding="md"
              className="flex flex-wrap items-center justify-between gap-3 border-[var(--citizen-brass-hairline)]"
            >
              <span className="text-xs font-medium text-[var(--citizen-navy)] devanagari-safe">
                {copy.unsavedChangesLabel}
              </span>
              <div className="flex flex-wrap gap-2">
                <Button
                  variant="secondary"
                  size="sm"
                  disabled={prefHook.mutationState.status === 'saving'}
                  onClick={prefHook.discardChanges}
                  className="devanagari-safe"
                >
                  {copy.discardBtn}
                </Button>
                <Button
                  variant="primary"
                  size="md"
                  disabled={prefHook.mutationState.status === 'saving'}
                  onClick={() => void prefHook.saveChanges()}
                  className="devanagari-safe"
                >
                  {prefHook.mutationState.status === 'saving' ? copy.savingBtn : copy.saveBtn}
                </Button>
              </div>
            </Surface>
          )}
        </div>
      )}

      <ConfirmDialog
        open={confirmRemoveChannel !== null}
        title={copy.removeChannelConfirmTitle}
        description={copy.removeChannelConfirmBody}
        confirmLabel={copy.removeChannelBtn}
        cancelLabel={copy.discardBtn}
        tone="danger"
        onCancel={() => setConfirmRemoveChannel(null)}
        onConfirm={() => {
          const ch = confirmRemoveChannel;
          setConfirmRemoveChannel(null);
          if (ch) void prefHook.removeChannelAssociation(ch);
        }}
      />
    </div>
  );
};
