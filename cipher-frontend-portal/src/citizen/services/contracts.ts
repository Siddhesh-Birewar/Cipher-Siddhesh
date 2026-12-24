import { LanguageCode } from '../../types/cipher';
import {
  CaseLibraryPage,
  CaseLibraryQuery,
  CaseWorkspaceDetail,
  CitizenCaseInformationRequest,
  RegisteredCaseEvidence,
  SupplementalResponseSubmission,
} from '../cases/caseTypes';
import {
  CitizenCaseResolution,
  ResolutionActionAckResult,
  ResolutionActionSubmissionPayload,
  ResolutionAppealRecord,
  ResolutionDecision,
  ResolutionDocument,
  ResolutionFeedbackRecord,
  ResolutionReopeningRecord,
} from '../cases/resolution/resolutionTypes';
import {
  AuthoritativeCitizenNotification,
  NotificationPageResult,
  NotificationReadMutationResponse,
} from '../notifications/notificationTypes';
import {
  ChannelAssociationRecord,
  CitizenCommunicationPreferences,
  CommunicationChannelKey,
  CommunicationConsentRecord,
  PreferenceUpdateSnapshot,
} from '../preferences/preferenceTypes';
import {
  CapabilityAvailabilityMap,
  CaseCommunication,
  CaseEvent,
  CitizenNotification,
  CitizenProfile,
  CorrelationId,
  ExternalChannelConfig,
  GrievanceDraft,
  GrievanceReviewSnapshot,
  GrievanceSummary,
  IntakeMessage,
  LocalAttachmentId,
  LocalEvidenceAttachment,
  RegistrationReceipt,
  ServiceResult,
} from '../domain/types';

export interface IntakeSendRequest {
  localDraftId: string;
  messageText: string;
  language: LanguageCode;
  correlationId?: CorrelationId;
  linkedAttachmentIds?: LocalAttachmentId[];
  signal?: AbortSignal;
}

export interface IntakeSendResponse {
  assistantMessage: IntakeMessage;
  reviewHints?: Partial<GrievanceReviewSnapshot>;
}

export interface CitizenServices {
  capabilities: {
    getAvailability(signal?: AbortSignal): Promise<ServiceResult<CapabilityAvailabilityMap>>;
    getExternalChannels(signal?: AbortSignal): Promise<ServiceResult<ExternalChannelConfig>>;
  };

  session: {
    getProfile(signal?: AbortSignal): Promise<ServiceResult<CitizenProfile>>;
  };

  intake: {
    sendMessage(request: IntakeSendRequest): Promise<ServiceResult<IntakeSendResponse>>;
    transcribeAudio(
      audioBlob: Blob,
      language: LanguageCode,
      signal?: AbortSignal
    ): Promise<ServiceResult<{ transcript: string; detectedLanguage?: LanguageCode }>>;
  };

  evidence: {
    uploadAttachment(
      attachment: LocalEvidenceAttachment,
      file: File,
      signal?: AbortSignal
    ): Promise<ServiceResult<{ serverEvidenceId: string }>>;
  };

  registration: {
    requestReview(
      draft: GrievanceDraft,
      attachments: LocalEvidenceAttachment[],
      signal?: AbortSignal
    ): Promise<ServiceResult<GrievanceReviewSnapshot>>;
    confirmSubmission(
      draft: GrievanceDraft,
      attachments: LocalEvidenceAttachment[],
      correlationId: CorrelationId,
      signal?: AbortSignal
    ): Promise<ServiceResult<RegistrationReceipt>>;
    reconcileSubmission?(
      correlationId: CorrelationId,
      signal?: AbortSignal
    ): Promise<ServiceResult<RegistrationReceipt | null>>;
  };

  grievances: {
    list(signal?: AbortSignal): Promise<ServiceResult<GrievanceSummary[]>>;
    listPage?(
      query?: CaseLibraryQuery,
      signal?: AbortSignal
    ): Promise<ServiceResult<CaseLibraryPage>>;
    getByReference(
      referenceId: string,
      signal?: AbortSignal
    ): Promise<ServiceResult<CaseWorkspaceDetail | null>>;
    listEvents?(
      referenceId: string,
      cursor?: string | null,
      signal?: AbortSignal
    ): Promise<
      ServiceResult<{ events: CaseEvent[]; nextCursor: string | null; hasMore: boolean }>
    >;
    listEvidence?(
      referenceId: string,
      signal?: AbortSignal
    ): Promise<ServiceResult<RegisteredCaseEvidence[]>>;
    listCommunications?(
      referenceId: string,
      cursor?: string | null,
      signal?: AbortSignal
    ): Promise<
      ServiceResult<{
        communications: CaseCommunication[];
        nextCursor: string | null;
        hasMore: boolean;
      }>
    >;
    listInformationRequests?(
      referenceId: string,
      signal?: AbortSignal
    ): Promise<ServiceResult<CitizenCaseInformationRequest[]>>;
    sendCommunication(
      referenceId: string,
      message: string,
      signal?: AbortSignal
    ): Promise<ServiceResult<void>>;
    submitSupplementalResponse?(
      request: SupplementalResponseSubmission
    ): Promise<ServiceResult<{ communication?: CaseCommunication; acknowledgedAt: string }>>;
    reconcileSupplementalResponse?(
      referenceId: string,
      correlationId: CorrelationId,
      signal?: AbortSignal
    ): Promise<ServiceResult<{ confirmed: boolean; communication?: CaseCommunication }>>;
  };

  resolution?: {
    getByReference(
      referenceId: string,
      signal?: AbortSignal
    ): Promise<ServiceResult<CitizenCaseResolution | null>>;
    listDecisionHistory?(
      referenceId: string,
      resolutionId: string,
      signal?: AbortSignal
    ): Promise<ServiceResult<ResolutionDecision[]>>;
    listDocuments?(
      referenceId: string,
      resolutionId: string,
      signal?: AbortSignal
    ): Promise<ServiceResult<ResolutionDocument[]>>;
    listFeedback?(
      referenceId: string,
      signal?: AbortSignal
    ): Promise<ServiceResult<ResolutionFeedbackRecord[]>>;
    listAppeals?(
      referenceId: string,
      signal?: AbortSignal
    ): Promise<ServiceResult<ResolutionAppealRecord[]>>;
    listReopenings?(
      referenceId: string,
      signal?: AbortSignal
    ): Promise<ServiceResult<ResolutionReopeningRecord[]>>;
    submitFollowUpAction?(
      payload: ResolutionActionSubmissionPayload
    ): Promise<ServiceResult<ResolutionActionAckResult>>;
    reconcileFollowUpAction?(
      referenceId: string,
      correlationId: CorrelationId,
      signal?: AbortSignal
    ): Promise<ServiceResult<ResolutionActionAckResult | null>>;
  };

  notifications: {
    list(signal?: AbortSignal): Promise<ServiceResult<CitizenNotification[]>>;
    listPage?(
      cursor?: string | null,
      signal?: AbortSignal
    ): Promise<ServiceResult<NotificationPageResult>>;
    getById?(
      notificationId: string,
      signal?: AbortSignal
    ): Promise<ServiceResult<AuthoritativeCitizenNotification | null>>;
    getUnreadCount(signal?: AbortSignal): Promise<ServiceResult<number>>;
    markRead?(
      notificationId: string,
      correlationId: CorrelationId,
      signal?: AbortSignal
    ): Promise<ServiceResult<NotificationReadMutationResponse>>;
    markUnread?(
      notificationId: string,
      correlationId: CorrelationId,
      signal?: AbortSignal
    ): Promise<ServiceResult<NotificationReadMutationResponse>>;
    markAllRead(signal?: AbortSignal): Promise<ServiceResult<void>>;
    reconcileReadMutation?(
      notificationId: string,
      correlationId: CorrelationId,
      signal?: AbortSignal
    ): Promise<ServiceResult<NotificationReadMutationResponse | null>>;
  };

  preferences?: {
    getPreferences(signal?: AbortSignal): Promise<ServiceResult<CitizenCommunicationPreferences>>;
    updatePreferences(
      snapshot: PreferenceUpdateSnapshot,
      signal?: AbortSignal
    ): Promise<
      ServiceResult<
        | { status: 'updated'; preferences: CitizenCommunicationPreferences }
        | { status: 'conflict'; latestPreferences: CitizenCommunicationPreferences }
      >
    >;
    reconcilePreferencesUpdate?(
      correlationId: CorrelationId,
      signal?: AbortSignal
    ): Promise<ServiceResult<CitizenCommunicationPreferences | null>>;
    initiateChannelAssociation?(
      channel: CommunicationChannelKey,
      destinationInput: string,
      signal?: AbortSignal
    ): Promise<ServiceResult<ChannelAssociationRecord>>;
    removeChannelAssociation?(
      channel: CommunicationChannelKey,
      signal?: AbortSignal
    ): Promise<ServiceResult<ChannelAssociationRecord>>;
    recordConsentDecision?(
      consentId: string,
      disclosureVersion: string,
      granted: boolean,
      correlationId: CorrelationId,
      signal?: AbortSignal
    ): Promise<ServiceResult<CommunicationConsentRecord>>;
  };
}
