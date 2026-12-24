import { CorrelationId, ServiceError } from '../domain/types';

export type NotificationCategory =
  | 'registration'
  | 'case_development'
  | 'departmental_communication'
  | 'information_request'
  | 'evidence_update'
  | 'resolution_decision'
  | 'decision_amendment'
  | 'appeal_update'
  | 'reopening_update'
  | 'administrative'
  | 'other';

export type NotificationUrgency = 'normal' | 'important' | 'urgent' | 'unknown';

export type NotificationReadState = 'read' | 'unread' | 'unknown';

export type NotificationNavTargetKind =
  | 'case_overview'
  | 'case_journey'
  | 'case_evidence'
  | 'case_communication'
  | 'case_resolution'
  | 'notification_detail'
  | 'preferences'
  | 'help';

export interface NotificationNavigationDescriptor {
  kind: NotificationNavTargetKind;
  label?: string;
  caseReference?: string;
  targetItemId?: string;
  targetDecisionVersion?: string;
}

export interface AuthoritativeCitizenNotification {
  notificationId: string;
  version: string | null;
  createdAt: string;
  updatedAt: string | null;
  title: string;
  summary: string;
  detail: string | null;
  category: NotificationCategory;
  urgency: NotificationUrgency;
  actionRequired: boolean | null;
  readState: NotificationReadState;
  readAt: string | null;
  caseReference: string | null;
  relatedEventId: string | null;
  relatedCommunicationId: string | null;
  resolutionId: string | null;
  decisionId: string | null;
  decisionVersion: string | null;
  documentId: string | null;
  followUpRef: string | null;
  deadlineAt: string | null;
  sourceAuthority: string | null;
  deliveryChannels: string[];
  navigationDescriptors: NotificationNavigationDescriptor[];
}

export interface NotificationPageResult {
  items: AuthoritativeCitizenNotification[];
  nextCursor: string | null;
  hasMore: boolean;
}

export type NotificationFilterKind = 'all' | 'action_required' | 'unread';

export interface NotificationReadMutationState {
  status: 'idle' | 'pending' | 'confirmed' | 'failed' | 'uncertain';
  correlationId?: CorrelationId;
  message?: string;
  error?: ServiceError;
}

export interface NotificationReadMutationResponse {
  notificationId: string;
  readState: 'read' | 'unread';
  readAt: string | null;
  updatedUnreadCount?: number | null;
}
