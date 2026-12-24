import {
  CapabilityAvailabilityMap,
  ExternalChannelConfig,
} from '../domain/types';

export const EMERGENCY_INFO = {
  number: '112',
  telHref: 'tel:112',
  label: 'Emergency Response Support System (112)',
} as const;

/**
 * External intake channels remain unconfigured until verified backend destinations
 * and capability discovery contracts are supplied.
 */
export const UNVERIFIED_EXTERNAL_CHANNELS: ExternalChannelConfig = {
  phone: null,
  whatsapp: null,
  telegram: null,
  email: null,
};

export const LIVE_CAPABILITY_AVAILABILITY: CapabilityAvailabilityMap = {
  session: {
    available: false,
    state: 'unsupported',
    reason: 'Authentication and session service is not connected in this frontend build.',
  },
  profile: {
    available: false,
    state: 'unsupported',
    reason: 'Citizen profile service is not connected.',
  },
  intake: {
    available: false,
    state: 'unsupported',
    reason: 'Conversational grievance intake service is not connected.',
  },
  voiceTranscription: {
    available: false,
    state: 'unsupported',
    reason: 'CIPHER backend speech-to-text service is not connected. Optional browser speech assist may be used where supported.',
  },
  evidenceUpload: {
    available: false,
    state: 'unsupported',
    reason: 'Evidence upload and backend processing service is not connected. Files remain staged locally in memory only.',
  },
  review: {
    available: false,
    state: 'unsupported',
    reason: 'Backend grievance review service is not connected.',
  },
  registration: {
    available: false,
    state: 'unsupported',
    reason: 'Official grievance registration service is not connected. Local drafts cannot be submitted.',
  },
  grievances: {
    available: false,
    state: 'unsupported',
    reason: 'Grievance history and case tracking service is not connected.',
  },
  communications: {
    available: false,
    state: 'unsupported',
    reason: 'Case communication service is not connected.',
  },
  resolution: {
    available: false,
    state: 'unsupported',
    reason: 'Official grievance resolution service is not connected.',
  },
  resolutionDocuments: {
    available: false,
    state: 'unsupported',
    reason: 'Official resolution document retrieval is not connected.',
  },
  resolutionFeedback: {
    available: false,
    state: 'unsupported',
    reason: 'Resolution feedback service is not connected.',
  },
  resolutionAppeal: {
    available: false,
    state: 'unsupported',
    reason: 'Official grievance appeal service is not connected.',
  },
  resolutionReopening: {
    available: false,
    state: 'unsupported',
    reason: 'Case reopening request service is not connected.',
  },
  notifications: {
    available: false,
    state: 'unsupported',
    reason: 'Notification service is not connected.',
  },
  notificationReadMutation: {
    available: false,
    state: 'unsupported',
    reason: 'Notification read-state updates are not connected.',
  },
  notificationPreferences: {
    available: false,
    state: 'unsupported',
    reason: 'Communication preferences service is not connected.',
  },
  channelAssociations: {
    available: false,
    state: 'unsupported',
    reason: 'Communication channel verification and linking service is not connected.',
  },
  communicationConsent: {
    available: false,
    state: 'unsupported',
    reason: 'Communication consent service is not connected.',
  },
  externalChannels: {
    available: false,
    state: 'unsupported',
    reason: 'External intake channel endpoints (Phone, WhatsApp, Telegram, Email) are not verified.',
  },
};
