import { loadLocalSession, localRefresh, saveLocalSession } from '../../auth/localAuthClient';
import { supabase } from '../../auth/supabaseClient';
import { LanguageCode } from '../../../types/cipher';
import { ServiceError, ServiceResult } from '../../domain/types';

export type PortalProcessingMode = 'online' | 'offline';
export type PortalIntakeMethod = 'FREEFORM' | 'GUIDED';

export interface PortalCapabilitiesResponse {
  online: {
    available: boolean;
    llm_provider?: string;
    stt_available?: boolean;
    languages?: string[];
    note?: string;
  };
  offline: {
    available: boolean;
    ollama_reachable?: boolean;
    model?: string;
    model_installed?: boolean;
    stt_available?: boolean;
    languages?: string[];
    note?: string;
  };
}

export interface PortalStructuredFields {
  complaint_narrative: string | null;
  incident_date: string | null;
  incident_time: string | null;
  is_ongoing: string | null;
  incident_location: string | null;
  state: string | null;
  district: string | null;
  city: string | null;
  locality: string | null;
  landmark: string | null;
  involved_entities: string | null;
  impact_summary: string | null;
  prior_action_taken: string | null;
  desired_assistance: string | null;
  payment_platform: string | null;
  platform_name: string | null;
  affected_account_or_service: string | null;
}

export interface PortalCompletenessSummary {
  populated_fields: string[];
  remaining_unasked_fields: string[];
  asked_unanswered_fields: string[];
  unknown_fields: string[];
  review_required_fields: string[];
  completeness_status: string;
}

export interface PortalClassificationProposal {
  domain_id: string | null;
  group_id: string | null;
  subgroup_id: string | null;
  display_label: string;
  status: string;
  confidence: number;
  human_review_required: boolean;
  is_supported?: boolean;
  primary_category?: string | null;
  subcategory?: string | null;
  secondary_categories?: string[];
  classification_reason?: string | null;
  safety_flags?: string[];
  emergency_guidance?: string | null;
  evidence_recommendations?: string[];
  missing_clarification?: string | null;
  assessment_disclaimer?: string;
}

export interface PortalEvidenceItem {
  evidence_id: string;
  original_filename: string;
  evidence_type: string;
  mime_type: string;
  file_size: number;
  sha256_hash: string;
  processing_status: string;
  extraction_status: string;
  extraction_provider: string | null;
  extracted_text: string | null;
  created_at: string;
}

export interface PortalMessageItem {
  message_id: string;
  role: 'citizen' | 'assistant' | 'system';
  input_type: string;
  processing_mode: PortalProcessingMode;
  original_text: string;
  raw_transcript: string | null;
  corrected_transcript: string | null;
  selected_language: string;
  processing_status: string;
  error_code: string | null;
  created_at: string;
}

export interface PortalQuestionLedgerEntry {
  question_key: string;
  question_status: string;
  asked_count: number;
  last_asked_at: string | null;
  answer_value: string | null;
}

export interface CybercrimeFieldProvenance {
  field_key: string;
  value: unknown;
  normalized_value?: unknown;
  source: 'CITIZEN_PROVIDED' | 'EVIDENCE_EXTRACTED' | 'AI_DERIVED' | 'EXTERNALLY_VERIFIED';
  state: 'MISSING' | 'EXTRACTED_UNCONFIRMED' | 'CITIZEN_CONFIRMED' | 'UNKNOWN_DECLARED' | 'NOT_APPLICABLE' | 'CONFLICT';
  confidence?: number | null;
  evidence_ref?: string | null;
  updated_at?: string;
}

export interface CybercrimeTransactionRecord {
  transaction_date?: string | null;
  transaction_time?: string | null;
  amount?: number | null;
  currency?: string;
  transaction_id_or_utr?: string | null;
  originating_bank_or_method?: string | null;
  transaction_status?: string;
}

export interface CybercrimeSchemaSnapshot {
  schema_version: string;
  subcategory_code: string;
  display_name: string;
  readiness: {
    internal_registration_ready: boolean;
    subcategory_completeness_pct: number;
    evidence_availability: string;
    citizen_confirmation_status: string;
    optional_investigation_pct: number;
    ncrp_reporting_readiness: string;
    missing_mandatory: string[];
    missing_conditional_mandatory: string[];
    missing_recommended: string[];
    activated_conditional_fields: string[];
    unknown_declared_fields: string[];
    conflicts: Array<{ field_key: string; reason: string }>;
    blockers: string[];
    readiness_reasons: string[];
    total_reported_loss: number;
    transaction_count: number;
    is_externally_submitted_to_ncrp: boolean;
  };
  ncrp_package: {
    ncrp_category_mapping: string;
    submission_status: string;
    official_portal_url: string;
    helpline: string;
    evidence_checklist: string[];
    transactions: CybercrimeTransactionRecord[];
    total_reported_loss: number;
    disclaimer: string;
  };
  provenance: Record<string, CybercrimeFieldProvenance>;
}

export interface WomenSafetySchemaSnapshot {
  schema_version: string;
  subcategory_code: string;
  display_name: string;
  readiness: {
    internal_registration_ready: boolean;
    subcategory_completeness_pct: number;
    chronology_completeness: string;
    digital_identity_availability: string;
    evidence_availability: string;
    safety_context_status: string;
    citizen_confirmation_status: string;
    restricted_evidence_handling: string;
    ncrp_reporting_readiness: string;
    missing_mandatory: string[];
    missing_conditional_mandatory: string[];
    linked_online_fraud_activated: boolean;
    is_externally_submitted_to_ncrp: boolean;
    safety_context: {
      activated: boolean;
      emergency_pathway_triggered: boolean;
      financial_extortion_linked: boolean;
      helplines_surfaced: string[];
      advisory_message: string;
    };
    safe_contact: {
      preferred_channel: string;
      current_channel_safe: string;
      notification_detail_level: string;
    };
    restricted_evidence: {
      intimate_media_involved: boolean;
      distribution_state: string;
      quarantined_attachment_refs: string[];
      inline_preview_blocked: boolean;
      standard_ai_processing_blocked: boolean;
    };
    child_safety_referral: {
      referral_required: boolean;
      target_domain: string | null;
      safe_routing_note: string;
    };
  };
  ncrp_package: {
    ncrp_category_mapping: string;
    ncrp_route: string;
    anonymous_route_eligible: boolean;
    submission_status: string;
    official_portal_url: string;
    helplines: string[];
    safe_evidence_refs: string[];
    restricted_evidence_count: number;
    disclaimer: string;
  };
  provenance: Record<string, CybercrimeFieldProvenance>;
}

export interface PortalDraftSession {
  conversation_id: string;
  draft_id: string;
  draft_version: number;
  processing_mode: PortalProcessingMode;
  intake_mode: PortalIntakeMethod;
  online_consent_given: boolean;
  selected_language: string;
  selected_language_code: string;
  state: string;
  session_state: string;
  draft_status: string;
  blocking_artifacts: number;
  grievance_id: string | null;
  profile: {
    citizen_id: string;
    full_name: string | null;
    email: string | null;
  };
  fields: PortalStructuredFields;
  localized_fields?: Record<string, string | null>;
  completeness: PortalCompletenessSummary;
  classification: PortalClassificationProposal;
  messages: PortalMessageItem[];
  evidence: PortalEvidenceItem[];
  question_ledger: PortalQuestionLedgerEntry[];
  field_provenance?: Record<string, string>;
  category_details?: Record<string, unknown>;
  provider_status?: Record<string, unknown>;
  cybercrime_schema?: CybercrimeSchemaSnapshot | null;
  online_fraud_schema?: Record<string, unknown> | null;
  women_safety_schema?: WomenSafetySchemaSnapshot | null;
  created_at?: string;
  updated_at?: string;
}

export interface PortalSessionSummary {
  conversation_id: string;
  draft_id: string;
  processing_mode: PortalProcessingMode;
  intake_mode: PortalIntakeMethod;
  preferred_language: string;
  preferred_language_code: string;
  state: string;
  session_state: string;
  draft_status: string;
  grievance_id: string | null;
  evidence_count?: number;
  summary: string;
  created_at: string | null;
  updated_at: string | null;
}

export interface PortalRegistrationResponse {
  grievance_id: string;
  conversation_id: string;
  draft_id: string;
  status: string;
  already_registered: boolean;
  outbox_id: string | null;
  session: PortalDraftSession;
}

export interface PortalGrievanceSummaryItem {
  grievance_id: string;
  conversation_id?: string | null;
  draft_id?: string | null;
  status: string;
  category?: string | null;
  location?: string | null;
  description?: string | null;
  language?: string | null;
  created_at: string;
  updated_at?: string | null;
}

export interface PortalUpdateItem {
  outbox_id: string;
  grievance_id?: string | null;
  conversation_id?: string | null;
  channel?: string;
  status?: string;
  payload?: {
    message?: string;
    grievance_id?: string;
    [key: string]: unknown;
  };
  created_at: string;
}

export const LANGUAGE_CODE_TO_BACKEND: Record<LanguageCode, string> = {
  en: 'English',
  hi: 'Hindi',
  mr: 'Marathi',
};

export function backendLanguageToCode(lang: string | null | undefined): LanguageCode {
  const norm = (lang || '').trim().toLowerCase();
  if (norm === 'hi' || norm === 'hindi' || norm.includes('हिन्दी')) return 'hi';
  if (norm === 'mr' || norm === 'marathi' || norm.includes('मराठी')) return 'mr';
  return 'en';
}

async function getBearerToken(): Promise<string | null> {
  try {
    const local = loadLocalSession();
    if (local?.access_token) {
      const now = Math.floor(Date.now() / 1000);
      if (local.expires_at <= now + 30 && local.refresh_token) {
        const refreshed = await localRefresh(local.refresh_token);
        if (refreshed?.access_token) {
          saveLocalSession(refreshed);
          return refreshed.access_token;
        }
        saveLocalSession(null);
        return null;
      }
      return local.access_token;
    }
    const { data } = await supabase.auth.getSession();
    return data.session?.access_token ?? null;
  } catch {
    return null;
  }
}

function mapHttpError(
  status: number,
  detail: unknown,
  isStateChanging: boolean
): ServiceError {
  const msg =
    typeof detail === 'string'
      ? detail
      : detail && typeof detail === 'object' && 'message' in detail
      ? String((detail as { message: unknown }).message)
      : detail && typeof detail === 'object' && 'detail' in detail
      ? String((detail as { detail: unknown }).detail)
      : `Request failed with status ${status}`;

  if (status === 401) return { kind: 'unauthenticated', message: msg };
  if (status === 403) return { kind: 'forbidden', message: msg };
  if (status === 400 || status === 422) return { kind: 'validation', message: msg };
  if (status === 429) return { kind: 'rate_limited', message: msg };
  // Any 5xx on a state-changing request may have occurred after server-side commitment.
  if (isStateChanging && status >= 500 && status <= 599) {
    return {
      kind: 'uncertain',
      message:
        'The server response was interrupted or inconclusive. Commitment status could not be confirmed.',
    };
  }
  if (status === 503 || status === 502 || status === 504) {
    return { kind: 'unavailable', message: msg };
  }
  // Vite dev proxy returns HTTP 500 with an empty body when the backend origin is unreachable.
  if (status === 500 && (detail === null || detail === '')) {
    return { kind: 'unavailable', message: 'CIPHER backend service is currently unreachable.' };
  }
  return { kind: 'unknown', message: msg };
}

async function requestJson<T>(
  path: string,
  options: RequestInit & { requireAuth?: boolean } = {}
): Promise<ServiceResult<T>> {
  const { requireAuth = true, headers: extraHeaders, ...rest } = options;
  const headers = new Headers(extraHeaders);

  if (requireAuth) {
    const token = await getBearerToken();
    if (!token) {
      return {
        ok: false,
        error: {
          kind: 'unauthenticated',
          message: 'Please sign in to access your citizen grievance workspace.',
        },
      };
    }
    headers.set('Authorization', `Bearer ${token}`);
  }

  if (!(rest.body instanceof FormData) && !headers.has('Content-Type') && rest.body !== undefined) {
    headers.set('Content-Type', 'application/json');
  }

  try {
    const resp = await fetch(path, { ...rest, headers });
    const contentType = resp.headers.get('content-type') || '';
    let payload: unknown = null;
    if (contentType.includes('application/json')) {
      payload = await resp.json().catch(() => null);
    } else {
      const text = await resp.text().catch(() => '');
      payload = text || null;
    }

    if (!resp.ok) {
      const method = (rest.method || 'GET').toUpperCase();
      const isStateChanging = method !== 'GET' && method !== 'HEAD';
      const detail =
        payload && typeof payload === 'object' && 'detail' in payload
          ? (payload as { detail: unknown }).detail
          : payload;
      return { ok: false, error: mapHttpError(resp.status, detail, isStateChanging) };
    }

    return { ok: true, data: payload as T };
  } catch (err: unknown) {
    if (err instanceof DOMException && err.name === 'AbortError') {
      return { ok: false, error: { kind: 'cancelled', message: 'Request cancelled.' } };
    }
    return {
      ok: false,
      error: {
        kind: 'network',
        message:
          err instanceof Error
            ? err.message
            : 'Network error while communicating with CIPHER backend.',
      },
    };
  }
}

export const portalApi = {
  getCapabilities(signal?: AbortSignal) {
    return requestJson<PortalCapabilitiesResponse>('/api/v1/intake/capabilities', {
      method: 'GET',
      requireAuth: false,
      signal,
    });
  },

  getCitizenProfile(signal?: AbortSignal) {
    return requestJson<{
      profile: {
        auth_user_id: string;
        email: string | null;
        full_name: string | null;
        gender: string | null;
        mobile_number?: string | null;
        profile_status?: string | null;
        preferred_language?: string | null;
      } | null;
      initialized: boolean;
      email?: string | null;
    }>('/api/v1/citizen/auth/profile', { method: 'GET', signal });
  },

  listSessions(signal?: AbortSignal) {
    return requestJson<{ sessions: PortalSessionSummary[] }>('/api/v1/intake/sessions', {
      method: 'GET',
      signal,
    });
  },

  createSession(
    body: {
      processing_mode: PortalProcessingMode;
      intake_mode: PortalIntakeMethod;
      online_consent_given: boolean;
      preferred_language: string;
    },
    signal?: AbortSignal
  ) {
    return requestJson<PortalDraftSession>('/api/v1/intake/sessions', {
      method: 'POST',
      body: JSON.stringify(body),
      signal,
    });
  },

  getSession(conversationId: string, signal?: AbortSignal) {
    return requestJson<PortalDraftSession>(
      `/api/v1/intake/sessions/${encodeURIComponent(conversationId)}`,
      { method: 'GET', signal }
    );
  },

  switchProcessingMode(
    conversationId: string,
    body: { processing_mode: PortalProcessingMode; online_consent_given: boolean },
    signal?: AbortSignal
  ) {
    return requestJson<PortalDraftSession>(
      `/api/v1/intake/sessions/${encodeURIComponent(conversationId)}/mode`,
      {
        method: 'POST',
        body: JSON.stringify(body),
        signal,
      }
    );
  },

  switchIntakeMethod(
    conversationId: string,
    intakeMode: PortalIntakeMethod,
    signal?: AbortSignal
  ) {
    return requestJson<PortalDraftSession>(
      `/api/v1/intake/sessions/${encodeURIComponent(conversationId)}/intake-method`,
      {
        method: 'POST',
        body: JSON.stringify({ intake_mode: intakeMode }),
        signal,
      }
    );
  },

  updateLanguage(conversationId: string, language: string, signal?: AbortSignal) {
    return requestJson<PortalDraftSession>(
      `/api/v1/intake/sessions/${encodeURIComponent(conversationId)}/language`,
      {
        method: 'PATCH',
        body: JSON.stringify({ preferred_language: language }),
        signal,
      }
    );
  },

  sendMessage(
    conversationId: string,
    body: { message_text: string; idempotency_key?: string },
    signal?: AbortSignal
  ) {
    return requestJson<PortalDraftSession>(
      `/api/v1/intake/sessions/${encodeURIComponent(conversationId)}/messages`,
      {
        method: 'POST',
        body: JSON.stringify(body),
        signal,
      }
    );
  },

  transcribeVoice(
    conversationId: string,
    audioBlob: Blob,
    filename = 'voice_note.webm',
    signal?: AbortSignal
  ) {
    const form = new FormData();
    form.append('audio', audioBlob, filename);
    return requestJson<{
      audio_evidence_id?: string;
      raw_transcript?: string;
      detected_language?: string;
      transcription_language?: string;
      provider?: string;
      request_id?: string;
      uncertain?: boolean;
      messages?: PortalDraftSession['messages'];
    }>(
      `/api/v1/intake/sessions/${encodeURIComponent(conversationId)}/voice/transcribe`,
      {
        method: 'POST',
        body: form,
        signal,
      }
    );
  },

  uploadEvidence(conversationId: string, file: File, signal?: AbortSignal) {
    const form = new FormData();
    form.append('file', file, file.name);
    return requestJson<PortalDraftSession>(
      `/api/v1/intake/sessions/${encodeURIComponent(conversationId)}/evidence`,
      {
        method: 'POST',
        body: form,
        signal,
      }
    );
  },

  removeEvidence(conversationId: string, evidenceId: string, signal?: AbortSignal) {
    return requestJson<PortalDraftSession>(
      `/api/v1/intake/sessions/${encodeURIComponent(conversationId)}/evidence/${encodeURIComponent(evidenceId)}`,
      { method: 'DELETE', signal }
    );
  },

  getEvidenceStatus(conversationId: string, evidenceId: string, signal?: AbortSignal) {
    return requestJson<PortalEvidenceItem>(
      `/api/v1/intake/sessions/${encodeURIComponent(conversationId)}/evidence/${encodeURIComponent(evidenceId)}/status`,
      { method: 'GET', signal }
    );
  },

  updateField(
    conversationId: string,
    fieldKey: string,
    value: string | null,
    signal?: AbortSignal
  ) {
    return requestJson<PortalDraftSession>(
      `/api/v1/intake/sessions/${encodeURIComponent(conversationId)}/fields`,
      {
        method: 'PATCH',
        body: JSON.stringify({ field_key: fieldKey, value }),
        signal,
      }
    );
  },

  pauseSession(conversationId: string, signal?: AbortSignal) {
    return requestJson<PortalDraftSession>(
      `/api/v1/intake/sessions/${encodeURIComponent(conversationId)}/pause`,
      { method: 'POST', signal }
    );
  },

  resumeSession(conversationId: string, signal?: AbortSignal) {
    return requestJson<PortalDraftSession>(
      `/api/v1/intake/sessions/${encodeURIComponent(conversationId)}/resume`,
      { method: 'POST', signal }
    );
  },

  deleteSession(conversationId: string, signal?: AbortSignal) {
    return requestJson<{ deleted: boolean; conversation_id: string; deleted_evidence_count: number }>(
      `/api/v1/intake/sessions/${encodeURIComponent(conversationId)}`,
      { method: 'DELETE', signal }
    );
  },

  registerSession(conversationId: string, confirmed: boolean, signal?: AbortSignal) {
    return requestJson<PortalRegistrationResponse>(
      `/api/v1/intake/sessions/${encodeURIComponent(conversationId)}/register`,
      {
        method: 'POST',
        body: JSON.stringify({ confirmed }),
        signal,
      }
    );
  },

  listGrievances(signal?: AbortSignal) {
    return requestJson<{ grievances: PortalGrievanceSummaryItem[] }>('/api/v1/intake/grievances', {
      method: 'GET',
      signal,
    });
  },

  getGrievance(grievanceId: string, signal?: AbortSignal) {
    return requestJson<{ grievance: Record<string, unknown> }>(
      `/api/v1/intake/grievances/${encodeURIComponent(grievanceId)}`,
      { method: 'GET', signal }
    );
  },

  getGrievanceResolution(grievanceId: string, signal?: AbortSignal) {
    return requestJson<{ resolution: Record<string, unknown> | null }>(
      `/api/v1/intake/grievances/${encodeURIComponent(grievanceId)}/resolution`,
      { method: 'GET', signal }
    );
  },

  getGrievanceEvents(
    grievanceId: string,
    cursor?: string | null,
    limit = 50,
    signal?: AbortSignal
  ) {
    const qs = new URLSearchParams();
    qs.set('limit', String(limit));
    if (cursor) qs.set('cursor', cursor);
    return requestJson<{
      grievance_id: string;
      events: Array<Record<string, unknown>>;
      has_more: boolean;
      next_cursor: string | null;
      total_count: number;
    }>(
      `/api/v1/intake/grievances/${encodeURIComponent(grievanceId)}/events?${qs.toString()}`,
      { method: 'GET', signal }
    );
  },

  listUpdates(signal?: AbortSignal) {
    return requestJson<{ updates: PortalUpdateItem[] }>('/api/v1/intake/updates', {
      method: 'GET',
      signal,
    });
  },
};
