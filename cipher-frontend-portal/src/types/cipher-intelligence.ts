import { ChannelId, EvidenceCategory, LanguageCode } from './cipher';

export type GrievanceWorkflowStatus =
  | 'DRAFT'
  | 'SUBMITTED'
  | 'TRIAGED'
  | 'HUMAN_REVIEW'
  | 'ASSIGNED'
  | 'IN_PROGRESS'
  | 'RESOLUTION_PROPOSED'
  | 'VERIFIED'
  | 'CLOSED'
  | 'REOPENED';

export type GrievancePriority = 'HIGH' | 'MEDIUM' | 'LOW';

export type SlaState = 'ON_TRACK' | 'AT_RISK' | 'BREACHED';

export type GrievanceWorkspace =
  | 'CYBER_FINANCIAL_FRAUD'
  | 'CYBER_IDENTITY_THEFT'
  | 'CYBER_SECURITY_ATTACKS'
  | 'CYBER_HARASSMENT'
  | 'OTHER_CYBERCRIME'
  | 'GENERAL_GRIEVANCES'
  | 'WOMEN_SAFETY'
  | 'CHILD_PROTECTION'
  | 'SENSITIVE_CONTENT_REVIEW';

export type CybercrimeCategoryId =
  | 'ONLINE_FINANCIAL_FRAUD'
  | 'IDENTITY_THEFT_IMPERSONATION'
  | 'CYBERSECURITY_ACCOUNT_ATTACKS'
  | 'ONLINE_HARASSMENT_SOCIAL_MEDIA'
  | 'OTHER_CYBERCRIME'
  | 'OUT_OF_SCOPE_GENERAL';

export type IntelligenceReviewState =
  | 'PENDING_REVIEW'
  | 'CONFIRMED_BY_OFFICER'
  | 'CORRECTED_BY_OFFICER'
  | 'REJECTED_SUGGESTION'
  | 'DEFERRED_BY_OFFICER'
  | 'ABSTAINED';

export type ProvenanceKind =
  | 'CITIZEN_PROVIDED'
  | 'AI_GENERATED'
  | 'HISTORICAL_CONTEXTUAL'
  | 'OFFICER_CONFIRMED'
  | 'VERIFIED_FACT';

export type IntelligenceModuleKey =
  | 'intake'
  | 'classification'
  | 'duplicateDetection'
  | 'incidentGrouping'
  | 'caseMemory'
  | 'policyAssistant'
  | 'evidenceIntelligence';

export type IntelligenceReviewDecision =
  | 'ACCEPT_REVIEWED'
  | 'REJECT_FINDING'
  | 'DEFER_FINDING'
  | 'ADD_NOTE';

export interface GrievanceFieldSnapshot {
  categoryLabel: string;
  location: string;
  date: string;
  time: string;
  description: string;
  additionalInfo: string;
}

export interface GrievanceEvidenceRef {
  evidenceId: string;
  fileName: string;
  category: EvidenceCategory;
  mimeLabel: string;
  sizeLabel: string;
  uploadedAt: string;
  citizenDescription?: string;
  preservationStatus: 'PRESERVED_UNVERIFIED';
  authenticityVerified: false;
  isSynthetic: boolean;
}

export interface FinancialFraudDetails {
  paymentChannel: 'UPI' | 'INTERNET_BANKING' | 'CARD' | 'E_WALLET' | 'OTHER';
  transactionReference: string;
  reportedLossInr: number;
  /** Stored separately from reportedLossInr per V1 architecture rules. */
  verifiedRecoveryInr: number | null;
  providerLabel: string;
  maskedBeneficiaryId: string;
  occurredAt: string;
}

export interface CategorySuggestion {
  categoryId: CybercrimeCategoryId;
  categoryLabel: string;
  confidence: number | null;
  classifierAbstained: boolean;
  isOutOfScope: boolean;
  requiresHumanReview: boolean;
  rationale: string;
}

export type WorkflowActionType =
  | 'STATUS_CHANGE'
  | 'ASSIGN_DESK'
  | 'REASSIGN_OFFICER'
  | 'REQUEST_CLARIFICATION'
  | 'RECORD_HUMAN_REVIEW'
  | 'ESCALATE'
  | 'RECORD_OUTCOME'
  | 'CITIZEN_DISPUTE_REOPEN';

export type CommunicationVisibility = 'CITIZEN_VISIBLE' | 'OFFICER_ONLY';

export interface WorkflowActionRequest {
  actionType: WorkflowActionType;
  actorRole: 'OFFICER' | 'SUPERVISOR' | 'CITIZEN';
  actorName: string;
  targetStatus?: GrievanceWorkflowStatus;
  assignedDesk?: string;
  assignedOfficer?: string;
  priority?: GrievancePriority;
  confirmedCategory?: string;
  visibility?: CommunicationVisibility;
  note: string;
}

export interface WorkflowAuditEvent {
  eventId: string;
  grievanceId: string;
  timestamp: string;
  actorType: 'HUMAN_OFFICER' | 'CITIZEN' | 'AI_SYSTEM' | 'SYSTEM';
  actorName: string;
  actionType: WorkflowActionType | 'INTAKE_SUBMITTED';
  summary: string;
  previousStatus?: GrievanceWorkflowStatus;
  nextStatus?: GrievanceWorkflowStatus;
  visibility?: CommunicationVisibility;
  isSimulated: boolean;
}

export interface GrievanceNotificationItem {
  notificationId: string;
  grievanceId: string;
  eventId: string;
  visibility: CommunicationVisibility;
  channel: 'PORTAL_SIMULATED' | 'SMS_SIMULATED';
  deliveryStatus: 'SIMULATED_LOCAL_ONLY';
  title: string;
  body: string;
  timestamp: string;
  read: boolean;
  isSimulated: true;
}

export interface CitizenSafeGrievanceView {
  grievanceId: string;
  workflowStatus: GrievanceWorkflowStatus;
  assignedDesk: string;
  citizenCommunications: WorkflowAuditEvent[];
  citizenNotifications: GrievanceNotificationItem[];
}

export interface WorkflowActionResult {
  ok: boolean;
  record: GrievanceRecord | null;
  event?: WorkflowAuditEvent;
  reason?: string;
}

export interface GrievanceRecord {
  grievanceId: string;
  submittedAt: string;
  intakeChannel: ChannelId;
  language: LanguageCode;
  /** Immutable original citizen statement. */
  citizenNarrative: string;
  /** AI-proposed structured fields, kept separate from confirmedFields. */
  proposedFields: GrievanceFieldSnapshot;
  /** Citizen/officer-confirmed fields. */
  confirmedFields: Partial<GrievanceFieldSnapshot>;
  categorySuggestion: CategorySuggestion;
  humanConfirmedCategory?: string | null;
  categoryConfirmedBy?: string | null;
  workflowStatus: GrievanceWorkflowStatus;
  priority: GrievancePriority;
  slaState?: SlaState;
  slaDueAt?: string;
  lastUpdatedAt: string;
  jurisdiction: string;
  assignedDesk: string;
  assignedOfficer: string | null;
  workspaces: GrievanceWorkspace[];
  sensitivity: {
    sensitive: boolean | null;
    identityHiding: boolean | null;
  };
  missingInformationFields: string[];
  financialDetails?: FinancialFraudDetails;
  evidenceRefs: GrievanceEvidenceRef[];
  workflowEvents: WorkflowAuditEvent[];
  /** Explicitly separates synthetic seed data from citizen-submitted records. */
  isSynthetic: boolean;
}

export interface IntelligenceFindingBase {
  findingId: string;
  provenance: string;
  confidenceOrUncertainty: string;
  evidenceRefs: string[];
  reviewState: IntelligenceReviewState;
  generatedAt: string;
  isSimulated: true;
  lastReviewedBy?: string;
  lastReviewedAt?: string;
  officerReviewNote?: string;
}

export interface IntelligenceFindingReviewRecord {
  reviewId: string;
  grievanceId: string;
  moduleKey: IntelligenceModuleKey;
  findingId: string;
  decision: IntelligenceReviewDecision;
  previousReviewState: IntelligenceReviewState;
  nextReviewState: IntelligenceReviewState;
  note: string;
  officerName: string;
  timestamp: string;
  isSimulated: boolean;
}

export interface IntelligenceReviewRequest {
  moduleKey: IntelligenceModuleKey;
  decision: IntelligenceReviewDecision;
  officerName: string;
  note: string;
}

export interface IntelligenceReviewResult {
  ok: boolean;
  report: ConsolidatedIntelligenceReport | null;
  grievance: GrievanceRecord | null;
  reviewRecord?: IntelligenceFindingReviewRecord;
  reason?: string;
}

export interface IntakeIntelligenceFinding extends IntelligenceFindingBase {
  detectedLanguage: LanguageCode;
  extractedEntities: { label: string; value: string; verified: false }[];
  missingFields: string[];
}

export interface CrimeClassificationFinding extends IntelligenceFindingBase {
  proposedCategoryId: CybercrimeCategoryId;
  proposedCategoryLabel: string;
  confidenceScore: number | null;
  abstained: boolean;
  outOfScopeForCyberClassifier: boolean;
  humanReviewRequired: boolean;
}

export interface DuplicateCandidate {
  candidateGrievanceId: string;
  similarityScore: number;
  basis: string;
  officerVerificationRequired: true;
}

export interface DuplicateDetectionFinding extends IntelligenceFindingBase {
  candidates: DuplicateCandidate[];
  autoMerged: false;
}

export interface IncidentGroupingFinding extends IntelligenceFindingBase {
  candidateIncidentId: string | null;
  memberGrievanceIds: string[];
  requiresOfficerConfirmation: true;
}

export interface HistoricalPrecedentItem {
  precedentId: string;
  sourceLabel: string;
  summary: string;
  recordedAction: string;
  observedDurationDays: number | null;
}

export interface CaseMemoryFinding extends IntelligenceFindingBase {
  precedents: HistoricalPrecedentItem[];
  authorityDisclaimer: 'Historical cases are contextual evidence only, not legal or policy authority.';
}

export interface PolicyAssistantFinding extends IntelligenceFindingBase {
  applicableClauses: {
    clauseId: string;
    title: string;
    summary: string;
    sourceDocument?: string;
    sourceLocation?: string;
    isPrototypeRule?: boolean;
  }[];
  restrictiveOverlays: string[];
  prohibitedAutonomousActions: ('AUTO_CLOSE' | 'AUTO_REJECT' | 'AUTO_MERGE' | 'LEGAL_DETERMINATION')[];
}

export interface EvidenceIntelligenceFinding extends IntelligenceFindingBase {
  analyzedEvidenceIds: string[];
  extractedSummaries: { evidenceId: string; summary: string; authenticityVerified: false }[];
}

export interface ConsolidatedIntelligenceReport {
  grievanceId: string;
  generatedAt: string;
  isSimulated: true;
  requiresHumanReview: boolean;
  intake: IntakeIntelligenceFinding;
  classification: CrimeClassificationFinding;
  duplicateDetection: DuplicateDetectionFinding;
  incidentGrouping: IncidentGroupingFinding;
  caseMemory: CaseMemoryFinding;
  policyAssistant: PolicyAssistantFinding;
  evidenceIntelligence: EvidenceIntelligenceFinding;
  limitations: string[];
  reviewHistory?: IntelligenceFindingReviewRecord[];
}

export interface GrievanceSearchFilter {
  query?: string;
  status?: GrievanceWorkflowStatus | 'ALL';
  workspace?: GrievanceWorkspace | 'ALL';
  category?: string | 'ALL';
  department?: string | 'ALL';
  priority?: GrievancePriority | 'ALL';
  assignedOfficer?: string | 'ALL' | 'UNASSIGNED';
  requiresHumanReview?: boolean | 'ALL';
  origin?: 'ALL' | 'SYNTHETIC' | 'CITIZEN_PORTAL';
  dateRange?: 'ALL' | 'TODAY' | 'LAST_7_DAYS';
  sortBy?: 'newest' | 'oldest' | 'priority' | 'last_updated';
}

export interface OfficerDashboardMetrics {
  total: number;
  submitted: number;
  inProgress: number;
  requiresHumanReview: number;
  unassigned: number;
  slaAtRisk: number;
  resolved: number;
  highPriority: number;
  totalReportedLossInr: number;
  totalVerifiedRecoveryInr: number;
  byStatus: Record<string, number>;
  byCategory: Record<string, number>;
  byDepartment: Record<string, number>;
}

export interface OfficerWorkflowActionOption {
  id: string;
  label: string;
  actionType: WorkflowActionType;
  targetStatus: GrievanceWorkflowStatus;
  description: string;
}
