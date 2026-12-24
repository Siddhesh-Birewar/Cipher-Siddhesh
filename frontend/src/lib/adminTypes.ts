export interface AdminPrincipal {
  subject: string;
  email: string;
  display_name: string;
  role: string;
  allowed_domains: string[];
  sensitive_clearance: boolean;
  can_view_restricted_content: boolean;
  can_view_cross_domain_aggregates: boolean;
  can_mutate: boolean;
  is_read_only: boolean;
  department_code: string | null;
  jurisdiction_scope: string | null;
  workspace_slug: string;
  profile_label: string;
  auth_source: string;
}

export interface AdminLoginResponse {
  access_token: string;
  refresh_token: string | null;
  expires_in: number | null;
  principal: AdminPrincipal;
  redirect_path: string;
}

export interface AdminOptionItem {
  value: string;
  label: string;
  domain_id: string | null;
  count: number | null;
  is_restricted: boolean;
}

export interface AdminFilterOptions {
  domains: AdminOptionItem[];
  subcategories: AdminOptionItem[];
  statuses: AdminOptionItem[];
  channels: AdminOptionItem[];
  departments: AdminOptionItem[];
  sla_states: AdminOptionItem[];
  taxonomy_source: string;
  department_configuration_status: string;
  sla_configuration_status: string;
}

export interface AdminKpis {
  total_accessible_grievances: number;
  open_grievances: number;
  emergency_flagged: number;
  emergency_assessment_status: "ASSESSED" | "NOT_ASSESSED";
  unassigned_grievances: number;
  sla_at_risk: number;
  sla_breached: number;
  sla_unconfigured_count: number;
  sla_provenance_status: "CONFIGURED" | "UNCONFIGURED" | "MIXED";
  resolved_in_period: number;
  period_start: string;
  period_end: string;
  period_days: number;
  human_review_required_count: number;
  duplicate_or_grouped_grievances: number;
  unique_root_incidents: number;
  policy_decisions_count: number;
  last_refreshed_at: string;
  scope_domains: string[];
  restricted_content_included: boolean;
  kpi_definitions: Record<string, string>;
}

export interface AdminDuplicateLink {
  root_incident_id: string;
  relationship_type: string;
  similarity_score: number | null;
  decision_status: string | null;
  confidence: number | null;
  human_approval_status: string | null;
  active: boolean;
}

export interface AdminPolicySummary {
  decision_id: string;
  decision: string;
  policy_version: string | null;
  sensitive: boolean;
  identity_hiding: boolean;
  human_review_required: boolean;
  reason_codes: string[];
  decision_rationale: string | null;
  created_at: string;
}

export interface AdminQueueItem {
  grievance_id: string;
  primary_domain: string | null;
  category: string;
  subcategory_code: string | null;
  summary: string | null;
  summary_status: "AVAILABLE" | "UNAVAILABLE";
  status: string;
  status_label: string;
  originating_channel: string;
  language: string;
  location: string | null;
  created_at: string;
  severity: string | null;
  urgency: string | null;
  priority: string | null;
  is_emergency: boolean;
  emergency_source: string | null;
  sensitivity_flag: boolean;
  identity_hiding: boolean;
  human_review_required: boolean;
  assigned_department: string | null;
  assigned_officer: string | null;
  sla_status: "ON_TRACK" | "AT_RISK" | "BREACHED" | "UNCONFIGURED" | "NOT_APPLICABLE";
  sla_hours: number | null;
  sla_remaining_hours: number | null;
  duplicate_link: AdminDuplicateLink | null;
  policy_summary: AdminPolicySummary | null;
  evidence_count: number;
  is_restricted_masked: boolean;
}

export interface AdminQueueResponse {
  items: AdminQueueItem[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
  sort_by: string;
  sort_dir: "asc" | "desc";
  last_refreshed_at: string;
  applied_scope_domains: string[];
}

export interface AdminAnalyticsBucket {
  key: string;
  label: string;
  count: number;
  is_restricted: boolean;
}

export interface AdminAnalytics {
  total_grievances: number;
  by_domain: AdminAnalyticsBucket[];
  by_status: AdminAnalyticsBucket[];
  by_channel: AdminAnalyticsBucket[];
  by_review_state: AdminAnalyticsBucket[];
  by_policy_approval: AdminAnalyticsBucket[];
  by_duplicate_relationship: AdminAnalyticsBucket[];
  unique_root_incidents: number;
  sla_configured_subcategories: number;
  sla_unconfigured_subcategories: number;
  restricted_aggregate_note: string | null;
  last_refreshed_at: string;
}

export interface AdminMatchEvent {
  match_event_id: string;
  root_incident_id: string | null;
  relationship_type: string;
  confidence: number | null;
  decision_status: string;
  reason_codes: string[];
  explanation: string | null;
  embedding_model: string | null;
  audit_actor: string | null;
  created_at: string;
}

export interface AdminEvidenceItem {
  evidence_id: string;
  original_filename: string;
  detected_mime_type: string;
  file_size: number;
  malware_scan_status: string;
  processing_status: string;
  evidence_type: string;
  uploaded_at: string;
}

export interface AdminStatusEvent {
  id: number;
  from_state: string | null;
  to_state: string;
  reason: string | null;
  created_at: string;
}

export interface AdminAuditItem {
  id: number;
  event_type: string;
  actor_ref: string | null;
  details: Record<string, unknown>;
  created_at: string;
}

export interface AdminCaseDetail {
  grievance: AdminQueueItem;
  description: string | null;
  original_text: string | null;
  normalized_text: string | null;
  citizen_name: string | null;
  citizen_email_masked: string | null;
  email_verification_status: string | null;
  classification_status: string | null;
  taxonomy_version: string | null;
  missing_fields: string[];
  policy_history: AdminPolicySummary[];
  match_events: AdminMatchEvent[];
  evidence: AdminEvidenceItem[];
  status_events: AdminStatusEvent[];
  recent_audit: AdminAuditItem[];
  ai_analysis_status: "AVAILABLE" | "NOT_ASSESSED";
  case_memory_status: "READY" | "NO_CORPUS_AVAILABLE" | "ACCESS_RESTRICTED";
  allowed_triage_actions: string[];
}

export interface AdminTriageActionPayload {
  action: "acknowledge_review" | "update_status" | "record_note";
  new_status?: string;
  reason: string;
}

export interface AdminTriageActionResponse {
  grievance_id: string;
  action: string;
  status: string;
  human_review_required: boolean;
  actor_ref: string;
  audit_event_recorded: boolean;
  executed_at: string;
  message: string;
}

export interface AdminQueueQueryParams {
  search?: string;
  domain?: string;
  subcategory?: string;
  status?: string;
  channel?: string;
  sla_status?: string;
  human_review_only?: boolean;
  unassigned_only?: boolean;
  emergency_only?: boolean;
  sensitivity_only?: boolean;
  grouped_only?: boolean;
  sort_by?: "created_at" | "grievance_id" | "status" | "domain_id";
  sort_dir?: "asc" | "desc";
  page?: number;
  page_size?: number;
}
