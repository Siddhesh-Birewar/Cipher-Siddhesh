import { LIVE_CAPABILITY_AVAILABILITY, UNVERIFIED_EXTERNAL_CHANNELS } from '../../config/runtimeConfig';
import {
  CapabilityAvailabilityMap,
  CitizenNotification,
  GrievanceSummary,
  OfficialGrievanceReferenceId,
  RegistrationReceipt,
  ServiceResult,
} from '../../domain/types';
import { CaseLibraryPage, CaseWorkspaceDetail } from '../../cases/caseTypes';
import { CitizenCaseResolution } from '../../cases/resolution/resolutionTypes';
import { validateResolutionPayload } from '../../cases/resolution/resolutionValidation';
import {
  AuthoritativeCitizenNotification,
  NotificationPageResult,
} from '../../notifications/notificationTypes';
import { CitizenServices } from '../contracts';
import {
  backendLanguageToCode,
  LANGUAGE_CODE_TO_BACKEND,
  portalApi,
  PortalGrievanceSummaryItem,
  PortalUpdateItem,
} from './portalApiClient';

let activeServerConversationId: string | null = null;

export function setActiveServerConversationId(conversationId: string | null) {
  activeServerConversationId = conversationId;
}

export function getActiveServerConversationId(): string | null {
  return activeServerConversationId;
}

function mapGrievanceSummary(item: PortalGrievanceSummaryItem): GrievanceSummary {
  return {
    referenceId: item.grievance_id,
    submittedAt: item.created_at,
    status: item.status || 'SUBMITTED',
    // Backend returns `category`, not an officially assigned department.
    department: null,
    summaryText: item.description || 'Submitted grievance',
  };
}

function mapNotification(u: PortalUpdateItem): AuthoritativeCitizenNotification {
  const title = u.grievance_id
    ? `Grievance Registered (${u.grievance_id})`
    : 'CIPHER Grievance Update';
  const body =
    u.payload?.message ||
    (u.grievance_id
      ? `Your grievance ${u.grievance_id} has been recorded (${u.status || 'PENDING'}).`
      : 'Grievance status update.');
  return {
    notificationId: u.outbox_id,
    version: '1',
    createdAt: u.created_at,
    updatedAt: null,
    title,
    summary: body,
    detail: body,
    category: u.grievance_id ? 'registration' : 'administrative',
    urgency: 'normal',
    actionRequired: false,
    readState: 'unread',
    readAt: null,
    caseReference: u.grievance_id ?? null,
    relatedEventId: null,
    relatedCommunicationId: null,
    resolutionId: null,
    decisionId: null,
    decisionVersion: null,
    documentId: null,
    followUpRef: null,
    deadlineAt: null,
    sourceAuthority: 'CIPHER Citizen Portal',
    deliveryChannels: ['web_portal'],
    navigationDescriptors: u.grievance_id
      ? [
          {
            kind: 'case_overview',
            label: 'View grievance',
            caseReference: u.grievance_id,
          },
        ]
      : [],
  };
}

export function createLiveCitizenServices(): CitizenServices {
  return {
    capabilities: {
      async getAvailability(signal): Promise<ServiceResult<CapabilityAvailabilityMap>> {
        const res = await portalApi.getCapabilities(signal);
        if (!res.ok) {
          return { ok: true, data: LIVE_CAPABILITY_AVAILABILITY };
        }
        const anyAi = res.data.online.available || res.data.offline.available;
        const sttAvailable = Boolean(
          res.data.online.stt_available || res.data.offline.stt_available
        );
        const modeSummary = [
          res.data.online.available ? 'Online AI (Sarvam)' : null,
          res.data.offline.available ? `Offline AI (${res.data.offline.model || 'Ollama'})` : null,
        ]
          .filter(Boolean)
          .join(' & ');

        return {
          ok: true,
          data: {
            ...LIVE_CAPABILITY_AVAILABILITY,
            session: {
              available: true,
              state: 'supported',
              reason: 'Supabase Auth citizen session active.',
            },
            profile: {
              available: true,
              state: 'supported',
              reason: 'Citizen portal profile is connected.',
            },
            intake: {
              available: anyAi,
              state: anyAi ? 'supported' : 'temporarily_unavailable',
              reason: anyAi
                ? `Connected: ${modeSummary}`
                : 'Neither Online AI nor Offline AI is currently reachable.',
            },
            voiceTranscription: {
              available: sttAvailable,
              state: sttAvailable ? 'supported' : 'temporarily_unavailable',
              reason: sttAvailable
                ? 'Speech-to-text available (Sarvam STT online / Whisper offline).'
                : 'Speech-to-text is currently unavailable.',
            },
            evidenceUpload: {
              available: true,
              state: 'supported',
              reason: 'Evidence files are persisted securely in CIPHER backend storage.',
            },
            review: {
              available: true,
              state: 'supported',
              reason: 'Authoritative backend completeness validation active.',
            },
            registration: {
              available: true,
              state: 'supported',
              reason: 'Official atomic grievance registration is active.',
            },
            grievances: {
              available: true,
              state: 'supported',
              reason: 'Connected to citizen grievance records.',
            },
            notifications: {
              available: true,
              state: 'supported',
              reason: 'Connected to citizen grievance updates.',
            },
          },
        };
      },

      async getExternalChannels() {
        return { ok: true, data: UNVERIFIED_EXTERNAL_CHANNELS };
      },
    },

    session: {
      async getProfile(signal) {
        const res = await portalApi.getCitizenProfile(signal);
        if (!res.ok) return res;
        const prof = res.data.profile;
        return {
          ok: true,
          data: {
            citizenId: prof?.auth_user_id ?? '',
            displayName: prof?.full_name ?? null,
            maskedPhone: prof?.mobile_number ?? null,
            maskedEmail: prof?.email ?? res.data.email ?? null,
            preferredLanguage: backendLanguageToCode(prof?.preferred_language),
          },
        };
      },
    },

    intake: {
      async sendMessage(request) {
        let convId = activeServerConversationId;
        if (!convId) {
          const created = await portalApi.createSession(
            {
              processing_mode: 'online',
              intake_mode: 'FREEFORM',
              online_consent_given: true,
              preferred_language: LANGUAGE_CODE_TO_BACKEND[request.language] || 'English',
            },
            request.signal
          );
          if (!created.ok) return created;
          convId = created.data.conversation_id;
          activeServerConversationId = convId;
        }

        const res = await portalApi.sendMessage(
          convId,
          {
            message_text: request.messageText,
            idempotency_key: request.correlationId,
          },
          request.signal
        );
        if (!res.ok) return res;

        const lastAssistant = [...res.data.messages]
          .reverse()
          .find((m) => m.role === 'assistant');

        return {
          ok: true,
          data: {
            assistantMessage: {
              id: lastAssistant?.message_id || `msg-sys-${Date.now()}`,
              sender: 'assistant',
              text:
                lastAssistant?.original_text ||
                'Your message has been recorded in your grievance draft.',
              timestamp: lastAssistant?.created_at || new Date().toISOString(),
              language: backendLanguageToCode(
                lastAssistant?.selected_language || res.data.selected_language
              ),
              provenance: 'backend_extracted',
              sourceKind: 'backend_assistant',
              operationStatus: 'completed',
            },
            reviewHints: {
              proposedCategory: res.data.classification.display_label,
              proposedDepartment: null,
              proposedUrgency: null,
              authoritativeReviewAvailable: true,
            },
          },
        };
      },

      async transcribeAudio(audioBlob, language, signal) {
        let convId = activeServerConversationId;
        if (!convId) {
          const created = await portalApi.createSession(
            {
              processing_mode: 'online',
              intake_mode: 'FREEFORM',
              online_consent_given: true,
              preferred_language: LANGUAGE_CODE_TO_BACKEND[language] || 'English',
            },
            signal
          );
          if (!created.ok) return created;
          convId = created.data.conversation_id;
          activeServerConversationId = convId;
        }
        const res = await portalApi.transcribeVoice(convId, audioBlob, 'voice_note.webm', signal);
        if (!res.ok) return res;
        const directTranscript = (res.data.raw_transcript || '').trim();
        const lastVoice = Array.isArray(res.data.messages)
          ? [...res.data.messages].reverse().find((m) => m.input_type === 'voice')
          : undefined;
        return {
          ok: true,
          data: {
            transcript:
              directTranscript ||
              lastVoice?.corrected_transcript ||
              lastVoice?.raw_transcript ||
              '',
            detectedLanguage: backendLanguageToCode(
              res.data.detected_language || res.data.transcription_language
            ),
          },
        };
      },
    },

    evidence: {
      async uploadAttachment(_attachment, file, signal) {
        let convId = activeServerConversationId;
        if (!convId) {
          const created = await portalApi.createSession(
            {
              processing_mode: 'online',
              intake_mode: 'FREEFORM',
              online_consent_given: true,
              preferred_language: 'English',
            },
            signal
          );
          if (!created.ok) return created;
          convId = created.data.conversation_id;
          activeServerConversationId = convId;
        }
        const res = await portalApi.uploadEvidence(convId, file, signal);
        if (!res.ok) return res;
        const lastEv = res.data.evidence[res.data.evidence.length - 1];
        return {
          ok: true,
          data: { serverEvidenceId: lastEv?.evidence_id || '' },
        };
      },
    },

    registration: {
      async requestReview(_draft, _attachments, signal) {
        if (!activeServerConversationId) {
          return {
            ok: false,
            error: {
              kind: 'validation',
              message: 'No active grievance draft session found.',
            },
          };
        }
        const res = await portalApi.getSession(activeServerConversationId, signal);
        if (!res.ok) return res;
        return {
          ok: true,
          data: {
            proposedCategory: res.data.classification.display_label,
            proposedUrgency: null,
            proposedDepartment: null,
            proposedJurisdiction: res.data.fields.incident_location,
            missingInformation: res.data.completeness.review_required_fields.map((k) => ({
              fieldKey: k,
              prompt: k,
              required: true,
              provenance: 'backend_confirmed',
            })),
            authoritativeReviewAvailable: true,
          },
        };
      },

      async confirmSubmission(_draft, _attachments, _correlationId, signal) {
        if (!activeServerConversationId) {
          return {
            ok: false,
            error: {
              kind: 'validation',
              message: 'No active grievance draft session to submit.',
            },
          };
        }
        const res = await portalApi.registerSession(activeServerConversationId, true, signal);
        if (!res.ok) return res;
        const receipt: RegistrationReceipt = {
          officialReferenceId: res.data.grievance_id as OfficialGrievanceReferenceId,
          registeredAt: res.data.session?.updated_at || new Date().toISOString(),
          initialStatus: res.data.status,
          assignedDepartment: null,
        };
        return { ok: true, data: receipt };
      },

      /**
       * Strictly read-only recovery check using existing session and grievance endpoints.
       * Never invokes /register and never treats a missing grievance_id as proof of non-commitment.
       */
      async reconcileSubmission(_correlationId, signal) {
        if (!activeServerConversationId) {
          return { ok: true, data: null };
        }
        const sessRes = await portalApi.getSession(activeServerConversationId, signal);
        if (!sessRes.ok) return sessRes;
        const grievanceId = sessRes.data.grievance_id;
        if (!grievanceId) {
          return { ok: true, data: null };
        }
        const grievRes = await portalApi.getGrievance(grievanceId, signal);
        if (!grievRes.ok) return grievRes;
        const g = grievRes.data.grievance;
        const receipt: RegistrationReceipt = {
          officialReferenceId: String(g.grievance_id || grievanceId) as OfficialGrievanceReferenceId,
          registeredAt: String(g.created_at || new Date().toISOString()),
          initialStatus: String(g.status || 'registered'),
          assignedDepartment: null,
        };
        return { ok: true, data: receipt };
      },
    },

    grievances: {
      async list(signal) {
        const res = await portalApi.listGrievances(signal);
        if (!res.ok) return res;
        return { ok: true, data: res.data.grievances.map(mapGrievanceSummary) };
      },

      async listPage(query, signal): Promise<ServiceResult<CaseLibraryPage>> {
        const res = await portalApi.listGrievances(signal);
        if (!res.ok) return res;
        let items = res.data.grievances.map(mapGrievanceSummary);
        const search = (query?.searchText || '').trim().toLowerCase();
        if (search) {
          items = items.filter(
            (it) =>
              it.referenceId.toLowerCase().includes(search) ||
              it.summaryText.toLowerCase().includes(search) ||
              (it.department || '').toLowerCase().includes(search)
          );
        }
        if (query?.sortOrder === 'oldest') {
          items = [...items].reverse();
        }
        return {
          ok: true,
          data: {
            items,
            pagination: {
              mode: 'unpaged',
              nextCursor: null,
              hasMore: false,
              totalCount: items.length,
            },
            scope: 'server',
          },
        };
      },

      async getByReference(referenceId, signal): Promise<ServiceResult<CaseWorkspaceDetail | null>> {
        const res = await portalApi.getGrievance(referenceId, signal);
        if (!res.ok) {
          if (res.error.message.toLowerCase().includes('not found')) {
            return { ok: true, data: null };
          }
          return res;
        }
        const d = res.data.grievance;
        const detail: CaseWorkspaceDetail = {
          referenceId: String(d.grievance_id || referenceId),
          submittedAt: String(d.created_at || new Date().toISOString()),
          status: String(d.status || 'SUBMITTED'),
          // Backend returns `category`, not an officially assigned department.
          department: null,
          summaryText: String(d.description || ''),
          registeredNarrative: String(d.description || ''),
          location: d.location ? String(d.location) : null,
          proposedCategory: d.category ? String(d.category) : null,
          events: [],
          communications: [],
          resolutionSummary: null,
          allowedActions: [{ kind: 'refresh_case', label: 'Refresh' }],
        };
        return { ok: true, data: detail };
      },

      async listEvents(referenceId, cursor, signal) {
        const res = await portalApi.getGrievanceEvents(referenceId, cursor, 50, signal);
        if (!res.ok) return res;
        const events = (res.data.events || []).map((ev) => ({
          eventId: String(ev.eventId || ''),
          timestamp: typeof ev.timestamp === 'string' ? ev.timestamp : '',
          title: String(ev.title || ''),
          detail: typeof ev.detail === 'string' ? ev.detail : '',
          provenance:
            ev.provenance === 'citizen_provided'
              ? ('citizen_provided' as const)
              : ('backend_confirmed' as const),
          ...(ev.timestampStatus === 'MISSING' || ev.timestampStatus === 'INVALID'
            ? { timestampStatus: ev.timestampStatus }
            : {}),
        }));
        return {
          ok: true,
          data: {
            events,
            nextCursor: res.data.next_cursor ?? null,
            hasMore: Boolean(res.data.has_more),
          },
        };
      },

      async sendCommunication() {
        return {
          ok: false,
          error: {
            kind: 'unsupported',
            message: 'Post-submission department messaging is not enabled in this phase.',
          },
        };
      },
    },

    resolution: {
      async getByReference(referenceId, signal): Promise<ServiceResult<CitizenCaseResolution | null>> {
        const res = await portalApi.getGrievanceResolution(referenceId, signal);
        if (!res.ok) return res;
        const raw = res.data?.resolution ?? null;
        if (raw === null) return { ok: true, data: null };
        const validated = validateResolutionPayload(raw, referenceId);
        if (!validated) {
          return {
            ok: false,
            error: {
              kind: 'unknown',
              message: 'Resolution data could not be validated.',
            },
          };
        }
        return { ok: true, data: validated };
      },
    },

    notifications: {
      async list(signal): Promise<ServiceResult<CitizenNotification[]>> {
        const res = await portalApi.listUpdates(signal);
        if (!res.ok) return res;
        return {
          ok: true,
          data: res.data.updates.map((u) => ({
            notificationId: u.outbox_id,
            title: u.grievance_id
              ? `Grievance Registered (${u.grievance_id})`
              : 'CIPHER Grievance Update',
            body:
              u.payload?.message ||
              (u.grievance_id
                ? `Your grievance ${u.grievance_id} has been recorded.`
                : 'Grievance update.'),
            timestamp: u.created_at,
            read: false,
            referenceId: u.grievance_id ?? undefined,
          })),
        };
      },

      async listPage(_cursor, signal): Promise<ServiceResult<NotificationPageResult>> {
        const res = await portalApi.listUpdates(signal);
        if (!res.ok) return res;
        return {
          ok: true,
          data: {
            items: res.data.updates.map(mapNotification),
            nextCursor: null,
            hasMore: false,
          },
        };
      },

      async getUnreadCount(signal) {
        const res = await portalApi.listUpdates(signal);
        if (!res.ok) return res;
        return { ok: true, data: res.data.updates.length };
      },

      async markAllRead() {
        return {
          ok: false,
          error: {
            kind: 'unsupported',
            message: LIVE_CAPABILITY_AVAILABILITY.notificationReadMutation.reason,
          },
        };
      },
    },
  };
}
