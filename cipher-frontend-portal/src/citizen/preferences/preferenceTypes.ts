import { LanguageCode } from '../../types/cipher';
import { CorrelationId, ServiceError } from '../domain/types';

export type CommunicationChannelKey = 'in_portal' | 'email' | 'telegram' | 'whatsapp';

export type ChannelAssociationStatus =
  | 'unavailable'
  | 'not_associated'
  | 'verification_pending'
  | 'associated_unverified'
  | 'verified'
  | 'removed'
  | 'unknown';

export interface ChannelAssociationRecord {
  channel: CommunicationChannelKey;
  supported: boolean;
  availableToCitizen: boolean;
  status: ChannelAssociationStatus;
  maskedDestination: string | null;
  verifiedAt: string | null;
  canAssociate: boolean;
  canRemove: boolean;
  associationNotice: string | null;
}

export interface NotificationCategoryPreference {
  categoryId: string;
  label: string;
  description: string | null;
  mandatory: boolean;
  editable: boolean;
  enabled: boolean;
  channels: CommunicationChannelKey[];
}

export interface CommunicationConsentRecord {
  consentId: string;
  purpose: string;
  channel: CommunicationChannelKey;
  categoryId: string | null;
  disclosureVersion: string;
  disclosureText: string;
  status: 'granted' | 'withdrawn' | 'not_recorded' | 'unknown';
  recordedAt: string | null;
  policyReference: string | null;
  canGrant: boolean;
  canWithdraw: boolean;
}

export interface CitizenCommunicationPreferences {
  preferenceId: string;
  version: string;
  communicationLanguage: LanguageCode | null;
  supportedLanguages: LanguageCode[];
  categories: NotificationCategoryPreference[];
  channels: ChannelAssociationRecord[];
  consents: CommunicationConsentRecord[];
  updatedAt: string | null;
}

export interface CommunicationPreferencesEditBuffer {
  communicationLanguage: LanguageCode | null;
  enabledCategories: Record<string, boolean>;
  channelEnabledCategories: Record<string, CommunicationChannelKey[]>;
}

export interface PreferenceUpdateSnapshot {
  preferenceId: string;
  baseVersion: string;
  correlationId: CorrelationId;
  communicationLanguage: LanguageCode | null;
  categories: Array<{
    categoryId: string;
    enabled: boolean;
    channels: CommunicationChannelKey[];
  }>;
  capturedAt: string;
}

export type PreferenceMutationState =
  | { status: 'idle' }
  | { status: 'editing' }
  | { status: 'saving'; correlationId: CorrelationId }
  | { status: 'confirmed'; updatedAt: string | null }
  | { status: 'failed'; error: ServiceError }
  | { status: 'uncertain'; correlationId: CorrelationId; message: string; error?: ServiceError }
  | { status: 'conflict'; latestServerPreferences: CitizenCommunicationPreferences; message: string }
  | { status: 'unavailable'; reason: string };
