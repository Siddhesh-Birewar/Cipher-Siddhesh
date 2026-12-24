import {
  LIVE_CAPABILITY_AVAILABILITY,
  UNVERIFIED_EXTERNAL_CHANNELS,
} from '../../config/runtimeConfig';
import { ServiceResult } from '../../domain/types';
import { CitizenServices } from '../contracts';

function unavailable<T>(message: string): Promise<ServiceResult<T>> {
  return Promise.resolve({
    ok: false,
    error: {
      kind: 'unavailable',
      message,
    },
  });
}

/**
 * Authoritative unavailable service adapter.
 * Performs zero guessed HTTP requests and returns zero synthetic records.
 */
export function createUnavailableLiveServices(): CitizenServices {
  return {
    capabilities: {
      async getAvailability() {
        return { ok: true, data: LIVE_CAPABILITY_AVAILABILITY };
      },
      async getExternalChannels() {
        return { ok: true, data: UNVERIFIED_EXTERNAL_CHANNELS };
      },
    },

    session: {
      getProfile() {
        return unavailable(
          LIVE_CAPABILITY_AVAILABILITY.session.reason
        );
      },
    },

    intake: {
      sendMessage() {
        return unavailable(
          'The conversational grievance assistance service is currently unavailable. You can continue drafting your report locally.'
        );
      },
      transcribeAudio() {
        return unavailable(
          LIVE_CAPABILITY_AVAILABILITY.voiceTranscription.reason
        );
      },
    },

    evidence: {
      uploadAttachment() {
        return unavailable(
          LIVE_CAPABILITY_AVAILABILITY.evidenceUpload.reason
        );
      },
    },

    registration: {
      requestReview() {
        return unavailable(
          LIVE_CAPABILITY_AVAILABILITY.review.reason
        );
      },
      confirmSubmission() {
        return unavailable(
          LIVE_CAPABILITY_AVAILABILITY.registration.reason
        );
      },
      reconcileSubmission() {
        return unavailable(
          LIVE_CAPABILITY_AVAILABILITY.registration.reason
        );
      },
    },

    grievances: {
      list() {
        return unavailable(
          LIVE_CAPABILITY_AVAILABILITY.grievances.reason
        );
      },
      listPage() {
        return unavailable(
          LIVE_CAPABILITY_AVAILABILITY.grievances.reason
        );
      },
      getByReference() {
        return unavailable(
          LIVE_CAPABILITY_AVAILABILITY.grievances.reason
        );
      },
      listEvents() {
        return unavailable(
          LIVE_CAPABILITY_AVAILABILITY.grievances.reason
        );
      },
      listEvidence() {
        return unavailable(
          LIVE_CAPABILITY_AVAILABILITY.grievances.reason
        );
      },
      listCommunications() {
        return unavailable(
          LIVE_CAPABILITY_AVAILABILITY.communications.reason
        );
      },
      listInformationRequests() {
        return unavailable(
          LIVE_CAPABILITY_AVAILABILITY.grievances.reason
        );
      },
      sendCommunication() {
        return unavailable(
          LIVE_CAPABILITY_AVAILABILITY.communications.reason
        );
      },
      submitSupplementalResponse() {
        return unavailable(
          LIVE_CAPABILITY_AVAILABILITY.communications.reason
        );
      },
      reconcileSupplementalResponse() {
        return unavailable(
          LIVE_CAPABILITY_AVAILABILITY.communications.reason
        );
      },
    },

    resolution: {
      getByReference() {
        return unavailable(LIVE_CAPABILITY_AVAILABILITY.resolution.reason);
      },
      listDecisionHistory() {
        return unavailable(LIVE_CAPABILITY_AVAILABILITY.resolution.reason);
      },
      listDocuments() {
        return unavailable(LIVE_CAPABILITY_AVAILABILITY.resolutionDocuments.reason);
      },
      listFeedback() {
        return unavailable(LIVE_CAPABILITY_AVAILABILITY.resolutionFeedback.reason);
      },
      listAppeals() {
        return unavailable(LIVE_CAPABILITY_AVAILABILITY.resolutionAppeal.reason);
      },
      listReopenings() {
        return unavailable(LIVE_CAPABILITY_AVAILABILITY.resolutionReopening.reason);
      },
      submitFollowUpAction(payload) {
        if (payload.actionType === 'feedback') {
          return unavailable(LIVE_CAPABILITY_AVAILABILITY.resolutionFeedback.reason);
        }
        if (payload.actionType === 'appeal') {
          return unavailable(LIVE_CAPABILITY_AVAILABILITY.resolutionAppeal.reason);
        }
        if (payload.actionType === 'reopening') {
          return unavailable(LIVE_CAPABILITY_AVAILABILITY.resolutionReopening.reason);
        }
        if (payload.actionType === 'clarification') {
          return unavailable(LIVE_CAPABILITY_AVAILABILITY.communications.reason);
        }
        return unavailable(LIVE_CAPABILITY_AVAILABILITY.resolution.reason);
      },
      reconcileFollowUpAction() {
        return unavailable(LIVE_CAPABILITY_AVAILABILITY.resolution.reason);
      },
    },

    notifications: {
      list() {
        return unavailable(
          LIVE_CAPABILITY_AVAILABILITY.notifications.reason
        );
      },
      listPage() {
        return unavailable(
          LIVE_CAPABILITY_AVAILABILITY.notifications.reason
        );
      },
      getById() {
        return unavailable(
          LIVE_CAPABILITY_AVAILABILITY.notifications.reason
        );
      },
      getUnreadCount() {
        return unavailable(
          LIVE_CAPABILITY_AVAILABILITY.notifications.reason
        );
      },
      markRead() {
        return unavailable(
          LIVE_CAPABILITY_AVAILABILITY.notificationReadMutation.reason
        );
      },
      markUnread() {
        return unavailable(
          LIVE_CAPABILITY_AVAILABILITY.notificationReadMutation.reason
        );
      },
      markAllRead() {
        return unavailable(
          LIVE_CAPABILITY_AVAILABILITY.notificationReadMutation.reason
        );
      },
      reconcileReadMutation() {
        return unavailable(
          LIVE_CAPABILITY_AVAILABILITY.notificationReadMutation.reason
        );
      },
    },

    preferences: {
      getPreferences() {
        return unavailable(
          LIVE_CAPABILITY_AVAILABILITY.notificationPreferences.reason
        );
      },
      updatePreferences() {
        return unavailable(
          LIVE_CAPABILITY_AVAILABILITY.notificationPreferences.reason
        );
      },
      reconcilePreferencesUpdate() {
        return unavailable(
          LIVE_CAPABILITY_AVAILABILITY.notificationPreferences.reason
        );
      },
      initiateChannelAssociation() {
        return unavailable(
          LIVE_CAPABILITY_AVAILABILITY.channelAssociations.reason
        );
      },
      removeChannelAssociation() {
        return unavailable(
          LIVE_CAPABILITY_AVAILABILITY.channelAssociations.reason
        );
      },
      recordConsentDecision() {
        return unavailable(
          LIVE_CAPABILITY_AVAILABILITY.communicationConsent.reason
        );
      },
    },
  };
}
