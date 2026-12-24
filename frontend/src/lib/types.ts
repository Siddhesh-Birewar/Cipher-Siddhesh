export type ProcessingMode = "online" | "offline";

export interface CitizenProfile {
  citizen_id: string;
  auth_provider: string;
  full_name: string | null;
  email: string;
  email_verified: boolean;
  account_identity_ref: string | null;
  preferred_language: string;
  profile_complete: boolean;
  profile_issue: string | null;
}

export interface CitizenAuthResponse {
  session_token: string;
  expires_in_seconds: number;
  profile: CitizenProfile;
}

export interface ProcessingModeAvailability {
  mode: ProcessingMode;
  available: boolean;
  provider: string;
  stt_service: string;
  llm_service: string;
  requires_consent: boolean;
  disclosure: string;
  unavailable_reason: string | null;
}

export interface ProcessingModesStatus {
  online: ProcessingModeAvailability;
  offline: ProcessingModeAvailability;
  taxonomy_configured: boolean;
  missing_taxonomy_files: string[];
}

export interface QuestionLedgerEntry {
  field_key: string;
  question_status: string;
  asked_count: number;
  asked_at: string | null;
  answer_received: boolean;
  answer_status: string;
  last_question_text: string | null;
}

export interface EvidenceItem {
  evidence_id: string;
  original_filename: string;
  mime_type: string;
  file_size: number;
  sha256_hash: string;
  evidence_type: string;
  processing_status: string;
  malware_scan_status: string;
  extraction_status: string;
  created_at: string;
}

export interface IntakeMessage {
  message_id: string;
  role: "citizen" | "assistant" | "system";
  input_type: string;
  processing_mode: ProcessingMode;
  original_text: string;
  raw_transcript: string | null;
  corrected_transcript: string | null;
  transcription_language: string | null;
  selected_language: string;
  transcription_provider: string | null;
  stt_request_id: string | null;
  audio_evidence_id: string | null;
  processing_status: string;
  error_details: string | null;
  created_at: string;
}

export interface StructuredFields {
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
  transaction_or_ref_id: string | null;
  financial_loss_amount: string | null;
  financial_currency: string | null;
  impact_summary: string | null;
  prior_action_taken: string | null;
  desired_assistance: string | null;
  payment_platform: string | null;
  platform_name: string | null;
  impersonated_handle: string | null;
  affected_account_or_service: string | null;
}

export interface ClassificationProposal {
  domain_id: string | null;
  group_id: string | null;
  subgroup_id: string | null;
  display_label: string;
  status: string;
  confidence: number;
  human_review_required: boolean;
  taxonomy_configured: boolean;
}

export interface CompletenessSummary {
  populated_fields: string[];
  remaining_unasked_fields: string[];
  asked_unanswered_fields: string[];
  unknown_fields: string[];
  review_required_fields: string[];
  completeness_status:
    | "INITIAL"
    | "PARTIAL"
    | "READY_FOR_REVIEW"
    | "INCOMPLETE_REVIEW_REQUIRED"
    | "REGISTERED";
}

export interface PortalDraftSession {
  conversation_id: string;
  draft_id: string;
  draft_version: number;
  processing_mode: ProcessingMode;
  online_consent_given: boolean;
  selected_language: string;
  selected_language_code: string;
  state: string;
  session_state?: string;
  intake_mode?: "FREEFORM" | "GUIDED";
  citizen_summary?: string | null;
  grievance_id: string | null;
  profile: CitizenProfile;
  fields: StructuredFields;
  field_provenance: Record<string, string>;
  classification: ClassificationProposal;
  completeness: CompletenessSummary;
  question_ledger: QuestionLedgerEntry[];
  current_question_key: string | null;
  messages: IntakeMessage[];
  evidence: EvidenceItem[];
  provider_status: {
    last_provider?: string | null;
    last_error?: string | null;
  };
}

export interface VoiceTranscriptionResponse {
  audio_evidence_id: string;
  raw_transcript: string;
  detected_language: string;
  provider: string;
  request_id: string;
  uncertain: boolean;
}

export interface RegistrationResponse {
  grievance_id: string;
  conversation_id: string;
  draft_id: string;
  status: string;
  already_registered: boolean;
  outbox_id: string | null;
  session: PortalDraftSession;
}
