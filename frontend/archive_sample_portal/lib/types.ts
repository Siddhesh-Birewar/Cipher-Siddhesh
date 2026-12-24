export interface TestExtractedFields {
  citizen_name: string | null;
  email: string | null;
  complaint_description: string;
  incident_date: string | null;
  incident_time: string | null;
  incident_location: string | null;
  area: string | null;
  city: string | null;
  state: string | null;
}

export interface TestClassificationProposal {
  domain_id: string | null;
  group_id: string | null;
  subgroup_id: string | null;
  status: string;
}

export interface TestMessageItem {
  id: string;
  role: "citizen" | "assistant" | "system";
  text: string;
  original_language: string | null;
  source: "typed" | "voice_transcript" | "llm";
  timestamp: string;
}

export interface TestAttachmentItem {
  attachment_id: string;
  filename: string;
  mime_type: string;
  size_bytes: number;
  status: "locally_staged" | "rejected";
  uploaded_at: string;
}

export interface TestDiagnosticsEvent {
  timestamp: string;
  label: string;
  kind: "info" | "stt" | "llm" | "session" | "error";
  details: Record<string, unknown>;
}

export interface TestSessionState {
  session_id: string;
  selected_language: string;
  selected_language_code: string;
  detected_input_language: string | null;
  stage: "start" | "describe" | "details" | "review" | "saved";
  messages: TestMessageItem[];
  extracted_fields: TestExtractedFields;
  field_provenance: Record<string, string | null>;
  classification_proposal: TestClassificationProposal;
  missing_fields: string[];
  next_question: string;
  completeness_status: string;
  attachments: TestAttachmentItem[];
  events: TestDiagnosticsEvent[];
  last_stt_diag: Record<string, unknown> | null;
  last_llm_diag: Record<string, unknown> | null;
  test_reference_id: string | null;
  taxonomy_configured: boolean;
  created_at: string;
  updated_at: string;
}

export interface TestPortalConfig {
  test_intake_mode: boolean;
  stt_configured: boolean;
  llm_configured: boolean;
  stt_model: string;
  stt_mode: string;
  llm_model: string;
  llm_api_version: string;
  taxonomy_configured: boolean;
}
