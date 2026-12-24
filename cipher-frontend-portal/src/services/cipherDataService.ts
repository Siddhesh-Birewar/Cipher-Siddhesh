import { SubmittedReport } from '../types/cipher';
import {
  CitizenSafeGrievanceView,
  CommunicationVisibility,
  ConsolidatedIntelligenceReport,
  GrievanceEvidenceRef,
  GrievanceNotificationItem,
  GrievancePriority,
  GrievanceRecord,
  GrievanceSearchFilter,
  GrievanceWorkflowStatus,
  IntelligenceFindingReviewRecord,
  IntelligenceModuleKey,
  IntelligenceReviewRequest,
  IntelligenceReviewResult,
  IntelligenceReviewState,
  OfficerDashboardMetrics,
  OfficerWorkflowActionOption,
  WorkflowActionRequest,
  WorkflowActionResult,
  WorkflowAuditEvent,
} from '../types/cipher-intelligence';
import { SEED_GRIEVANCES, SEED_INTELLIGENCE_REPORTS } from '../data/seedGrievances';

const DEMO_STORE_KEY = 'cipher_prototype_data_service_v1';

/**
 * Allowed workflow state transitions aligned with the CIPHER Policy Enforcement Specification.
 * Same-status transitions are allowed for non-status actions (e.g., officer reassignment or clarification).
 */
export const ALLOWED_STATUS_TRANSITIONS: Record<
  GrievanceWorkflowStatus,
  readonly GrievanceWorkflowStatus[]
> = {
  DRAFT: ['SUBMITTED'],
  SUBMITTED: ['TRIAGED', 'HUMAN_REVIEW', 'ASSIGNED'],
  TRIAGED: ['HUMAN_REVIEW', 'ASSIGNED', 'IN_PROGRESS'],
  HUMAN_REVIEW: ['TRIAGED', 'ASSIGNED', 'IN_PROGRESS'],
  ASSIGNED: ['HUMAN_REVIEW', 'IN_PROGRESS', 'RESOLUTION_PROPOSED'],
  IN_PROGRESS: ['HUMAN_REVIEW', 'ASSIGNED', 'RESOLUTION_PROPOSED'],
  RESOLUTION_PROPOSED: ['IN_PROGRESS', 'HUMAN_REVIEW', 'VERIFIED'],
  VERIFIED: ['CLOSED', 'REOPENED'],
  CLOSED: ['REOPENED'],
  REOPENED: ['TRIAGED', 'HUMAN_REVIEW', 'ASSIGNED', 'IN_PROGRESS'],
};

const CITIZEN_ALLOWED_TARGET_STATUSES: readonly GrievanceWorkflowStatus[] = ['REOPENED'];

interface PersistedDataState {
  grievances: GrievanceRecord[];
  intelligenceById: Record<string, ConsolidatedIntelligenceReport>;
  notifications?: GrievanceNotificationItem[];
}

function cloneSeedState(): PersistedDataState {
  return {
    grievances: JSON.parse(JSON.stringify(SEED_GRIEVANCES)) as GrievanceRecord[],
    intelligenceById: JSON.parse(
      JSON.stringify(SEED_INTELLIGENCE_REPORTS)
    ) as Record<string, ConsolidatedIntelligenceReport>,
    notifications: [],
  };
}

function loadInitialState(): PersistedDataState {
  try {
    const raw = localStorage.getItem(DEMO_STORE_KEY);
    if (raw) {
      const parsed = JSON.parse(raw) as PersistedDataState;
      if (Array.isArray(parsed.grievances) && parsed.grievances.length > 0) {
        if (parsed.intelligenceById) {
          for (const [gid, seedRep] of Object.entries(SEED_INTELLIGENCE_REPORTS)) {
            const cachedRep = parsed.intelligenceById[gid];
            if (cachedRep?.policyAssistant?.applicableClauses) {
              cachedRep.policyAssistant.applicableClauses =
                cachedRep.policyAssistant.applicableClauses.map((c) => {
                  if (c.sourceDocument) return c;
                  const seedClause = seedRep.policyAssistant.applicableClauses.find(
                    (sc) => sc.clauseId === c.clauseId
                  );
                  return seedClause ? { ...seedClause, ...c, sourceDocument: seedClause.sourceDocument, sourceLocation: seedClause.sourceLocation, isPrototypeRule: seedClause.isPrototypeRule } : c;
                });
            }
          }
        }
        return parsed;
      }
    }
  } catch {
    // fallback to deterministic seed state
  }
  return cloneSeedState();
}

function saveState(state: PersistedDataState): boolean {
  try {
    localStorage.setItem(DEMO_STORE_KEY, JSON.stringify(state));
    return true;
  } catch {
    return false;
  }
}

function enqueueSimulatedNotification(
  state: PersistedDataState,
  event: WorkflowAuditEvent
) {
  const existing = state.notifications || [];
  if (existing.some((n) => n.eventId === event.eventId)) return;

  const visibility: CommunicationVisibility =
    event.visibility || (event.actionType === 'INTAKE_SUBMITTED' ? 'CITIZEN_VISIBLE' : 'OFFICER_ONLY');

  let title = `Grievance Update · ${event.grievanceId}`;
  if (event.actionType === 'INTAKE_SUBMITTED') {
    title = `Grievance Submitted (Simulated Receipt) · ${event.grievanceId}`;
  } else if (event.actionType === 'REQUEST_CLARIFICATION') {
    title = `Additional Information Requested · ${event.grievanceId}`;
  } else if (event.nextStatus === 'VERIFIED') {
    title = `Review Completed · ${event.grievanceId}`;
  } else if (event.nextStatus === 'IN_PROGRESS' || event.nextStatus === 'HUMAN_REVIEW') {
    title = `Officer Review Started · ${event.grievanceId}`;
  } else if (event.nextStatus && event.previousStatus && event.nextStatus !== event.previousStatus) {
    title = `Status Updated (${event.nextStatus.replace(/_/g, ' ')}) · ${event.grievanceId}`;
  }

  const notif: GrievanceNotificationItem = {
    notificationId: `NTF-${event.eventId}`,
    grievanceId: event.grievanceId,
    eventId: event.eventId,
    visibility,
    channel: 'PORTAL_SIMULATED',
    deliveryStatus: 'SIMULATED_LOCAL_ONLY',
    title,
    body:
      visibility === 'CITIZEN_VISIBLE'
        ? event.summary
        : `Internal officer/system event recorded (${event.actionType.replace(/_/g, ' ')}).`,
    timestamp: event.timestamp,
    read: false,
    isSimulated: true,
  };

  state.notifications = [notif, ...existing];
}

const PRIORITY_WEIGHT: Record<GrievancePriority, number> = {
  HIGH: 3,
  MEDIUM: 2,
  LOW: 1,
};

const WORKFLOW_ACTION_CATALOG: Record<
  GrievanceWorkflowStatus,
  { label: string; actionType: WorkflowActionRequest['actionType']; description: string }
> = {
  DRAFT: {
    label: 'Return to Draft',
    actionType: 'STATUS_CHANGE',
    description: 'Draft state.',
  },
  SUBMITTED: {
    label: 'Submitted',
    actionType: 'STATUS_CHANGE',
    description: 'Initial intake submitted.',
  },
  TRIAGED: {
    label: 'Mark Triaged',
    actionType: 'STATUS_CHANGE',
    description: 'Record initial triage and routing assessment.',
  },
  HUMAN_REVIEW: {
    label: 'Escalate / Queue for Human Review',
    actionType: 'RECORD_HUMAN_REVIEW',
    description: 'Route case to officer review queue without autonomous action.',
  },
  ASSIGNED: {
    label: 'Assign to Officer',
    actionType: 'REASSIGN_OFFICER',
    description: 'Assign responsibility to a named demo officer.',
  },
  IN_PROGRESS: {
    label: 'Start / Resume Investigation',
    actionType: 'STATUS_CHANGE',
    description: 'Move case into active officer handling.',
  },
  RESOLUTION_PROPOSED: {
    label: 'Propose Resolution',
    actionType: 'RECORD_OUTCOME',
    description: 'Record proposed resolution pending verification.',
  },
  VERIFIED: {
    label: 'Verify Resolution',
    actionType: 'RECORD_HUMAN_REVIEW',
    description: 'Confirm resolution steps have been verified by an officer.',
  },
  CLOSED: {
    label: 'Close Case',
    actionType: 'RECORD_OUTCOME',
    description: 'Formal closure after verification.',
  },
  REOPENED: {
    label: 'Reopen Grievance',
    actionType: 'CITIZEN_DISPUTE_REOPEN',
    description: 'Reopen case for further officer review.',
  },
};

export const DEMO_OFFICERS: readonly string[] = [
  'Insp. R. Deshmukh (Synthetic)',
  'SI P. Kulkarni (Synthetic)',
  'API M. Joshi (Synthetic)',
];

export const DEMO_DESKS: readonly string[] = [
  'Cyber Financial Fraud Desk (Synthetic)',
  'General Grievances / Manual Routing Queue',
  'Identity & Account Security Desk (Synthetic)',
  'Online Harassment & Safety Desk (Synthetic)',
];

/**
 * Centralised prototype data service for Phase 1+.
 * Designed to be replaced with FastAPI / PostgreSQL endpoints without changing UI contracts.
 */
export const cipherDataService = {
  listGrievances(filter?: GrievanceSearchFilter): GrievanceRecord[] {
    const { grievances } = loadInitialState();
    const q = filter?.query?.trim().toLowerCase() || '';

    const filtered = grievances.filter((g) => {
      if (!filter) return true;
      if (filter.status && filter.status !== 'ALL' && g.workflowStatus !== filter.status) {
        return false;
      }
      if (
        filter.workspace &&
        filter.workspace !== 'ALL' &&
        !g.workspaces.includes(filter.workspace)
      ) {
        return false;
      }
      if (filter.category && filter.category !== 'ALL') {
        const activeCat = g.humanConfirmedCategory || g.categorySuggestion.categoryLabel;
        if (activeCat !== filter.category && g.categorySuggestion.categoryId !== filter.category) {
          return false;
        }
      }
      if (filter.department && filter.department !== 'ALL' && g.assignedDesk !== filter.department) {
        return false;
      }
      if (filter.dateRange && filter.dateRange !== 'ALL') {
        const subMs = new Date(g.submittedAt).getTime();
        const nowMs = Date.now();
        if (filter.dateRange === 'TODAY' && nowMs - subMs > 24 * 60 * 60 * 1000) {
          return false;
        }
        if (filter.dateRange === 'LAST_7_DAYS' && nowMs - subMs > 7 * 24 * 60 * 60 * 1000) {
          return false;
        }
      }
      if (filter.priority && filter.priority !== 'ALL' && g.priority !== filter.priority) {
        return false;
      }
      if (filter.assignedOfficer && filter.assignedOfficer !== 'ALL') {
        if (filter.assignedOfficer === 'UNASSIGNED') {
          if (g.assignedOfficer) return false;
        } else if (g.assignedOfficer !== filter.assignedOfficer) {
          return false;
        }
      }
      if (
        filter.requiresHumanReview !== undefined &&
        filter.requiresHumanReview !== 'ALL'
      ) {
        const needsReview =
          g.categorySuggestion.requiresHumanReview || g.workflowStatus === 'HUMAN_REVIEW';
        if (needsReview !== filter.requiresHumanReview) return false;
      }
      if (filter.origin === 'SYNTHETIC' && !g.isSynthetic) return false;
      if (filter.origin === 'CITIZEN_PORTAL' && g.isSynthetic) return false;
      if (q) {
        const hay = [
          g.grievanceId,
          g.citizenNarrative,
          g.proposedFields.location,
          g.proposedFields.description,
          g.categorySuggestion.categoryLabel,
          g.humanConfirmedCategory || '',
          g.assignedDesk,
          g.assignedOfficer || '',
          g.jurisdiction,
        ]
          .join(' ')
          .toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });

    const sortBy = filter?.sortBy || 'newest';
    return [...filtered].sort((a, b) => {
      if (sortBy === 'oldest') {
        return new Date(a.submittedAt).getTime() - new Date(b.submittedAt).getTime();
      }
      if (sortBy === 'priority') {
        const diff = (PRIORITY_WEIGHT[b.priority] || 0) - (PRIORITY_WEIGHT[a.priority] || 0);
        if (diff !== 0) return diff;
        return new Date(b.submittedAt).getTime() - new Date(a.submittedAt).getTime();
      }
      if (sortBy === 'last_updated') {
        return (
          new Date(b.lastUpdatedAt || b.submittedAt).getTime() -
          new Date(a.lastUpdatedAt || a.submittedAt).getTime()
        );
      }
      return new Date(b.submittedAt).getTime() - new Date(a.submittedAt).getTime();
    });
  },

  getGrievanceById(grievanceId: string): GrievanceRecord | null {
    const { grievances } = loadInitialState();
    return (
      grievances.find((g) => g.grievanceId.toUpperCase() === grievanceId.toUpperCase()) ||
      null
    );
  },

  getIntelligenceReport(grievanceId: string): ConsolidatedIntelligenceReport | null {
    const { intelligenceById } = loadInitialState();
    const upper = grievanceId.toUpperCase();
    const matchedKey = Object.keys(intelligenceById).find((k) => k.toUpperCase() === upper);
    return matchedKey ? intelligenceById[matchedKey] : null;
  },

  getEvidenceForGrievance(grievanceId: string): GrievanceEvidenceRef[] {
    return this.getGrievanceById(grievanceId)?.evidenceRefs || [];
  },

  getWorkflowHistory(grievanceId: string): WorkflowAuditEvent[] {
    return this.getGrievanceById(grievanceId)?.workflowEvents || [];
  },

  recordWorkflowAction(
    grievanceId: string,
    request: WorkflowActionRequest
  ): WorkflowActionResult {
    const state = loadInitialState();
    const idx = state.grievances.findIndex(
      (g) => g.grievanceId.toUpperCase() === grievanceId.toUpperCase()
    );
    if (idx === -1) {
      return {
        ok: false,
        record: null,
        reason: `Grievance ${grievanceId} was not found.`,
      };
    }

    const current = state.grievances[idx];
    const nextStatus = request.targetStatus || current.workflowStatus;

    if (!request.note || !request.note.trim()) {
      return {
        ok: false,
        record: current,
        reason: 'Workflow action requires a non-empty audit note.',
      };
    }

    if (nextStatus !== current.workflowStatus) {
      const allowedTargets = ALLOWED_STATUS_TRANSITIONS[current.workflowStatus] || [];
      if (!allowedTargets.includes(nextStatus)) {
        return {
          ok: false,
          record: current,
          reason: `Invalid workflow transition from ${current.workflowStatus} to ${nextStatus}.`,
        };
      }
      if (
        request.actorRole === 'CITIZEN' &&
        !CITIZEN_ALLOWED_TARGET_STATUSES.includes(nextStatus)
      ) {
        return {
          ok: false,
          record: current,
          reason: `Citizen role cannot transition grievance to ${nextStatus}.`,
        };
      }
    }

    const nowIso = new Date().toISOString();
    const resolvedVisibility: CommunicationVisibility =
      request.visibility ||
      (request.actorRole === 'CITIZEN' || request.actionType === 'REQUEST_CLARIFICATION'
        ? 'CITIZEN_VISIBLE'
        : 'OFFICER_ONLY');

    const event: WorkflowAuditEvent = {
      eventId: `EVT-${Date.now()}-${Math.floor(Math.random() * 1000)}`,
      grievanceId: current.grievanceId,
      timestamp: nowIso,
      actorType: request.actorRole === 'CITIZEN' ? 'CITIZEN' : 'HUMAN_OFFICER',
      actorName: request.actorName,
      actionType: request.actionType,
      summary: request.note.trim(),
      previousStatus: current.workflowStatus,
      nextStatus,
      visibility: resolvedVisibility,
      isSimulated: true,
    };

    const updated: GrievanceRecord = {
      ...current,
      workflowStatus: nextStatus,
      priority: request.priority ?? current.priority,
      humanConfirmedCategory:
        request.confirmedCategory !== undefined
          ? request.confirmedCategory
          : current.humanConfirmedCategory,
      categoryConfirmedBy:
        request.confirmedCategory !== undefined ? request.actorName : current.categoryConfirmedBy,
      lastUpdatedAt: nowIso,
      assignedDesk: request.assignedDesk ?? current.assignedDesk,
      assignedOfficer:
        request.assignedOfficer !== undefined ? request.assignedOfficer : current.assignedOfficer,
      workflowEvents: [...current.workflowEvents, event],
    };

    state.grievances[idx] = updated;
    enqueueSimulatedNotification(state, event);
    if (!saveState(state)) {
      return {
        ok: false,
        record: current,
        reason: 'Failed to persist workflow action to local storage.',
      };
    }
    return {
      ok: true,
      record: updated,
      event,
    };
  },

  /**
   * Smallest safe integration point: bridges a citizen-submitted report from the
   * existing Citizen Portal into the shared prototype queue without altering citizen localStorage.
   */
  syncCitizenSubmission(report: SubmittedReport): GrievanceRecord {
    if (!report || !report.referenceId || !report.draftSnapshot?.description?.value) {
      throw new Error('Cannot sync incomplete citizen grievance submission.');
    }

    const state = loadInitialState();
    const existing = state.grievances.find(
      (g) => g.grievanceId.toUpperCase() === report.referenceId.toUpperCase()
    );
    if (existing) return existing;

    const nowIso = new Date().toISOString();
    const d = report.draftSnapshot;
    const record: GrievanceRecord = {
      grievanceId: report.referenceId,
      submittedAt: nowIso,
      intakeChannel: d.selectedChannel,
      language: d.contactPreference.preferredLanguage,
      citizenNarrative: d.description.value,
      proposedFields: {
        categoryLabel: d.category.value,
        location: d.location.value,
        date: d.date.value,
        time: d.time.value,
        description: d.description.value,
        additionalInfo: d.additionalInfo.value,
      },
      confirmedFields: {
        location: d.location.value,
        date: d.date.value,
        time: d.time.value,
        description: d.description.value,
      },
      categorySuggestion: {
        categoryId: 'OUT_OF_SCOPE_GENERAL',
        categoryLabel: d.category.value,
        confidence: null,
        classifierAbstained: true,
        isOutOfScope: true,
        requiresHumanReview: true,
        rationale: 'Submitted via Citizen Portal; pending officer classification and routing.',
      },
      workflowStatus: 'SUBMITTED',
      priority: 'MEDIUM',
      slaState: 'ON_TRACK',
      slaDueAt: new Date(Date.now() + 24 * 60 * 60 * 1000).toISOString(),
      lastUpdatedAt: nowIso,
      jurisdiction: 'Pune District (Citizen Portal Session)',
      assignedDesk: report.department,
      assignedOfficer: null,
      workspaces: ['GENERAL_GRIEVANCES'],
      sensitivity: {
        sensitive: null,
        identityHiding: true,
      },
      missingInformationFields:
        d.additionalInfo.origin === 'pending' ? ['Additional information optional'] : [],
      evidenceRefs: (report.evidenceSnapshot || []).map((ev) => ({
        evidenceId: ev.id,
        fileName: ev.name,
        category: ev.category,
        mimeLabel: ev.mimeLabel,
        sizeLabel: ev.sizeLabel,
        uploadedAt: ev.uploadedAt,
        citizenDescription: ev.citizenDescription,
        preservationStatus: 'PRESERVED_UNVERIFIED',
        authenticityVerified: false,
        isSynthetic: false,
      })),
      workflowEvents: [
        {
          eventId: `EVT-CIT-${Date.now()}`,
          grievanceId: report.referenceId,
          timestamp: nowIso,
          actorType: 'CITIZEN',
          actorName: 'Citizen Portal Submitter',
          actionType: 'INTAKE_SUBMITTED',
          summary: 'Citizen confirmed and submitted grievance from Citizen Portal.',
          nextStatus: 'SUBMITTED',
          visibility: 'CITIZEN_VISIBLE',
          isSimulated: false,
        },
      ],
      isSynthetic: false,
    };

    state.grievances = [record, ...state.grievances];
    enqueueSimulatedNotification(state, record.workflowEvents[0]);
    if (!saveState(state)) {
      throw new Error('Unable to persist submitted grievance to local prototype store.');
    }
    return record;
  },

  getDashboardMetrics(): OfficerDashboardMetrics {
    const { grievances } = loadInitialState();
    const byStatus: Record<string, number> = {};
    const byCategory: Record<string, number> = {};
    const byDepartment: Record<string, number> = {};
    let submitted = 0;
    let inProgress = 0;
    let requiresHumanReview = 0;
    let unassigned = 0;
    let slaAtRisk = 0;
    let resolved = 0;
    let highPriority = 0;
    let totalReportedLossInr = 0;
    let totalVerifiedRecoveryInr = 0;

    for (const g of grievances) {
      byStatus[g.workflowStatus] = (byStatus[g.workflowStatus] || 0) + 1;
      const catLabel = g.humanConfirmedCategory || g.categorySuggestion.categoryLabel;
      byCategory[catLabel] = (byCategory[catLabel] || 0) + 1;
      byDepartment[g.assignedDesk] = (byDepartment[g.assignedDesk] || 0) + 1;

      if (g.workflowStatus === 'SUBMITTED') submitted += 1;
      if (
        g.workflowStatus === 'ASSIGNED' ||
        g.workflowStatus === 'IN_PROGRESS' ||
        g.workflowStatus === 'RESOLUTION_PROPOSED'
      ) {
        inProgress += 1;
      }
      if (g.workflowStatus === 'HUMAN_REVIEW' || g.categorySuggestion.requiresHumanReview) {
        requiresHumanReview += 1;
      }
      if (!g.assignedOfficer) unassigned += 1;
      if (g.slaState === 'AT_RISK' || g.slaState === 'BREACHED') slaAtRisk += 1;
      if (g.workflowStatus === 'VERIFIED' || g.workflowStatus === 'CLOSED') {
        resolved += 1;
      }
      if (g.priority === 'HIGH') highPriority += 1;
      if (g.financialDetails) {
        totalReportedLossInr += g.financialDetails.reportedLossInr || 0;
        totalVerifiedRecoveryInr += g.financialDetails.verifiedRecoveryInr || 0;
      }
    }

    return {
      total: grievances.length,
      submitted,
      inProgress,
      requiresHumanReview,
      unassigned,
      slaAtRisk,
      resolved,
      highPriority,
      totalReportedLossInr,
      totalVerifiedRecoveryInr,
      byStatus,
      byCategory,
      byDepartment,
    };
  },

  getAvailableWorkflowActions(record: GrievanceRecord): OfficerWorkflowActionOption[] {
    const targets = (ALLOWED_STATUS_TRANSITIONS[record.workflowStatus] || []).filter(
      (t) => t !== 'CLOSED'
    );
    return targets.map((targetStatus) => {
      const meta = WORKFLOW_ACTION_CATALOG[targetStatus];
      return {
        id: `${record.workflowStatus}->${targetStatus}`,
        label: meta.label,
        actionType: meta.actionType,
        targetStatus,
        description: meta.description,
      };
    });
  },

  listActivityLog(): WorkflowAuditEvent[] {
    const { grievances } = loadInitialState();
    return grievances
      .flatMap((g) => g.workflowEvents)
      .sort((a, b) => new Date(b.timestamp).getTime() - new Date(a.timestamp).getTime());
  },

  listDemoOfficers(): readonly string[] {
    return DEMO_OFFICERS;
  },

  listDemoDesks(): readonly string[] {
    return DEMO_DESKS;
  },

  recordIntelligenceReview(
    grievanceId: string,
    request: IntelligenceReviewRequest
  ): IntelligenceReviewResult {
    const state = loadInitialState();
    const gIdx = state.grievances.findIndex(
      (g) => g.grievanceId.toUpperCase() === grievanceId.toUpperCase()
    );
    const grievance = gIdx !== -1 ? state.grievances[gIdx] : null;
    const upper = grievanceId.toUpperCase();
    const reportKey = Object.keys(state.intelligenceById).find(
      (k) => k.toUpperCase() === upper
    );
    const report = reportKey ? state.intelligenceById[reportKey] : null;

    if (!grievance || !report || !reportKey) {
      return {
        ok: false,
        report: report || null,
        grievance,
        reason: `No simulated intelligence report is available for ${grievanceId}.`,
      };
    }

    const validModules: IntelligenceModuleKey[] = [
      'intake',
      'classification',
      'duplicateDetection',
      'incidentGrouping',
      'caseMemory',
      'policyAssistant',
      'evidenceIntelligence',
    ];
    if (!validModules.includes(request.moduleKey)) {
      return {
        ok: false,
        report,
        grievance,
        reason: `Invalid intelligence module key: ${request.moduleKey}.`,
      };
    }

    const trimmedNote = (request.note || '').trim();
    if (
      (request.decision === 'REJECT_FINDING' || request.decision === 'ADD_NOTE') &&
      !trimmedNote
    ) {
      return {
        ok: false,
        report,
        grievance,
        reason:
          request.decision === 'REJECT_FINDING'
            ? 'A reason is required when rejecting an intelligence finding.'
            : 'A non-empty note is required when adding a review note.',
      };
    }

    const targetFinding = report[request.moduleKey];
    const previousReviewState: IntelligenceReviewState = targetFinding.reviewState;
    let nextReviewState: IntelligenceReviewState = previousReviewState;

    if (request.decision === 'ACCEPT_REVIEWED') {
      nextReviewState = 'CONFIRMED_BY_OFFICER';
    } else if (request.decision === 'REJECT_FINDING') {
      nextReviewState = 'REJECTED_SUGGESTION';
    } else if (request.decision === 'DEFER_FINDING') {
      nextReviewState = 'DEFERRED_BY_OFFICER';
    }

    const nowIso = new Date().toISOString();
    const effectiveNote =
      trimmedNote ||
      (request.decision === 'ACCEPT_REVIEWED'
        ? 'Marked as officer-reviewed (AI inference remains unverified fact).'
        : 'Deferred for additional officer review.');

    const reviewRecord: IntelligenceFindingReviewRecord = {
      reviewId: `REV-${Date.now()}-${Math.floor(Math.random() * 1000)}`,
      grievanceId: grievance.grievanceId,
      moduleKey: request.moduleKey,
      findingId: targetFinding.findingId,
      decision: request.decision,
      previousReviewState,
      nextReviewState,
      note: effectiveNote,
      officerName: request.officerName,
      timestamp: nowIso,
      isSimulated: true,
    };

    const updatedReport: ConsolidatedIntelligenceReport = {
      ...report,
      [request.moduleKey]: {
        ...targetFinding,
        reviewState: nextReviewState,
        lastReviewedBy: request.officerName,
        lastReviewedAt: nowIso,
        officerReviewNote: effectiveNote,
      },
      reviewHistory: [...(report.reviewHistory || []), reviewRecord],
    };

    const auditEvent: WorkflowAuditEvent = {
      eventId: `EVT-REV-${Date.now()}-${Math.floor(Math.random() * 1000)}`,
      grievanceId: grievance.grievanceId,
      timestamp: nowIso,
      actorType: 'HUMAN_OFFICER',
      actorName: request.officerName,
      actionType: 'RECORD_HUMAN_REVIEW',
      summary: `Intelligence Review (${request.moduleKey} · ${request.decision}): ${effectiveNote}`,
      previousStatus: grievance.workflowStatus,
      nextStatus: grievance.workflowStatus,
      visibility: 'OFFICER_ONLY',
      isSimulated: true,
    };

    const updatedGrievance: GrievanceRecord = {
      ...grievance,
      lastUpdatedAt: nowIso,
      workflowEvents: [...grievance.workflowEvents, auditEvent],
    };

    state.intelligenceById[reportKey] = updatedReport;
    state.grievances[gIdx] = updatedGrievance;

    if (!saveState(state)) {
      return {
        ok: false,
        report,
        grievance,
        reason: 'Failed to persist intelligence review to local storage.',
      };
    }

    return {
      ok: true,
      report: updatedReport,
      grievance: updatedGrievance,
      reviewRecord,
    };
  },

  getCitizenSafeView(grievanceId: string): CitizenSafeGrievanceView | null {
    const state = loadInitialState();
    const record = state.grievances.find(
      (g) => g.grievanceId.toUpperCase() === grievanceId.toUpperCase()
    );
    if (!record) return null;

    const citizenCommunications = record.workflowEvents.filter(
      (evt) => evt.visibility === 'CITIZEN_VISIBLE'
    );
    const citizenNotifications = (state.notifications || []).filter(
      (n) =>
        n.grievanceId.toUpperCase() === record.grievanceId.toUpperCase() &&
        n.visibility === 'CITIZEN_VISIBLE'
    );

    return {
      grievanceId: record.grievanceId,
      workflowStatus: record.workflowStatus,
      assignedDesk: record.assignedDesk,
      citizenCommunications,
      citizenNotifications,
    };
  },

  listNotifications(filter?: {
    grievanceIds?: string[];
    visibility?: CommunicationVisibility;
  }): GrievanceNotificationItem[] {
    const state = loadInitialState();
    const list = state.notifications || [];
    return list.filter((n) => {
      if (filter?.visibility && n.visibility !== filter.visibility) return false;
      if (filter?.grievanceIds) {
        const set = new Set(filter.grievanceIds.map((id) => id.toUpperCase()));
        if (!set.has(n.grievanceId.toUpperCase())) return false;
      }
      return true;
    });
  },

  resetDemoState(): boolean {
    return saveState(cloneSeedState());
  },
};
