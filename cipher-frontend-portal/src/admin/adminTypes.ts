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
  emergency_assessment_status: 'ASSESSED' | 'NOT_ASSESSED';
  unassigned_grievances: number;
  sla_at_risk: number;
  sla_breached: number;
  sla_unconfigured_count: number;
  sla_provenance_status: 'CONFIGURED' | 'UNCONFIGURED' | 'MIXED';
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
  description_snippet?: string | null;
  summary_status: 'AVAILABLE' | 'UNAVAILABLE';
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
  assigned_officer_label: string | null;
  assigned_role: string | null;
  sla_status: 'ON_TRACK' | 'AT_RISK' | 'BREACHED' | 'UNCONFIGURED' | 'NOT_APPLICABLE';
  sla_hours: number | null;
  sla_remaining_hours: number | null;
  duplicate_link: AdminDuplicateLink | null;
  policy_summary: AdminPolicySummary | null;
  policy_reason_code: string | null;
  ai_confidence: number | null;
  ai_model_name: string | null;
  needs_attention: boolean;
  attention_reasons: string[];
  priority_score?: number;
  priority_level?: 'CRITICAL' | 'HIGH' | 'MEDIUM' | 'LOW';
  priority_reasons?: string[];
  is_overdue?: boolean;
  cluster_size?: number;
  recommended_next_action?: string | null;
  evidence_count: number;
  is_restricted_masked: boolean;
}

export interface AdminQueueResponse {
  items: AdminQueueItem[];
  total: number;
  active_count: number;
  resolved_count: number;
  page: number;
  page_size: number;
  total_pages: number;
  sort_by: string;
  sort_dir: 'asc' | 'desc';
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
  created_at: string | null;
  timestamp_status?: 'VALID' | 'MISSING' | 'INVALID';
}

export interface AdminAuditItem {
  id: number;
  event_type: string;
  actor_ref: string | null;
  details: Record<string, unknown>;
  created_at: string | null;
  timestamp_status?: 'VALID' | 'MISSING' | 'INVALID';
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
  ai_analysis_status: 'AVAILABLE' | 'NOT_ASSESSED';
  case_memory_status: 'READY' | 'NO_CORPUS_AVAILABLE' | 'ACCESS_RESTRICTED';
  related_cases?: Array<{
    case_id: string;
    source_record_id?: string | null;
    domain?: string | null;
    subcategory?: string | null;
    jurisdiction?: string | null;
    similarity_score?: number | null;
    summary?: string | null;
    source_dataset?: string | null;
    has_documented_resolution?: boolean;
  }>;
  allowed_triage_actions: string[];
}

export interface AdminAssignableAdmin {
  identifier: string;
  display_name: string;
  email: string | null;
  role: string;
  allowed_domains: string[];
  department_code: string | null;
  source: 'supabase_auth' | 'cipher_officers' | 'domain_role_queue';
  is_domain_match: boolean;
}

export interface AdminAssignableOptions {
  admins: AdminAssignableAdmin[];
  departments: AdminOptionItem[];
  domain_filter: string | null;
  note: string | null;
}

export interface AdminTriageActionPayload {
  action:
    | 'acknowledge_review'
    | 'update_status'
    | 'record_note'
    | 'assign_admin'
    | 'override_priority'
    | 'reassign_department';
  new_status?: string;
  assigned_officer?: string;
  assigned_department?: string;
  override_priority?: 'P1' | 'P2' | 'P3' | 'P4';
  target_department?: string;
  target_domain?: string;
  reason: string;
  notes?: string;
}

export interface AdminTriageActionResponse {
  grievance_id: string;
  action: string;
  status: string;
  human_review_required: boolean;
  assigned_officer: string | null;
  assigned_officer_label: string | null;
  assigned_role: string | null;
  assigned_department: string | null;
  actor_ref: string;
  audit_event_recorded: boolean;
  executed_at: string;
  message: string;
  priority?: string | null;
  priority_score?: number | null;
  priority_reasons?: string[] | null;
}

export interface GovernanceFlagItem {
  node_name: string;
  is_enabled: boolean;
  fallback_mode: string;
  updated_by: string | null;
  updated_at: string | null;
  reason: string | null;
}

export interface GovernanceFlagListResponse {
  flags: GovernanceFlagItem[];
  count: number;
}

export interface DepartmentRegistryItem {
  department_id: string;
  display_name: string;
  clearance_level: string;
  config_json: Record<string, unknown>;
  sop_doc_ids: string[];
  sop_chunk_count: number;
  evidence_sha256: string | null;
  is_active: boolean;
  created_at: string | null;
  updated_at: string | null;
}

export interface DepartmentListResponse {
  departments: DepartmentRegistryItem[];
  count: number;
}

export interface AdminCaseDecisionTrace {
  grievance_id: string;
  primary_domain: string | null;
  subcategory_code: string | null;
  status: string;
  priority: string | null;
  priority_score: number | null;
  priority_reasons: string[];
  is_ood: boolean;
  prompt_injection_flag: boolean;
  syndicate_cluster_id: string | null;
  evidence_sha256: string | null;
  secondary_domains: string[];
  status_events: AdminStatusEvent[];
  recent_audit: AdminAuditItem[];
}

export interface PredictiveSummary {
  total_authorized_grievances: number;
  sla_risk_counts: Record<string, number>;
  actual_breached_count: number;
  predicted_at_risk_count: number;
  predicted_imminent_count: number;
  sla_unconfigured_count: number;
  completed_grievances_count: number;
  resolution_model_status: string;
  active_alerts_count: number;
  persisted_assessments_count: number;
  last_evaluated_at: string;
  ai_generated_disclaimer: string;
  recurrence: {
    capability_status: string;
    total_root_incidents_observed: number;
    total_grouped_grievances: number;
    duplicate_submissions_count: number;
    explanation: string;
    findings: Array<{
      pattern_key: string;
      domain_id: string;
      relationship_type: string;
      distinct_root_incidents: number;
      total_linked_grievances: number;
      explanation: string;
    }>;
  };
  bottlenecks: {
    capability_status: string;
    department_configured_subcategories: number;
    department_unconfigured_subcategories: number;
    explanation: string;
  };
}

export interface OpsSummary {
  configured_departments: number;
  configured_officers: number;
  work_orders_count: number;
  resolution_proposals_count: number;
  executed_actions_count: number;
  pending_human_approvals: number;
  open_disputes_count: number;
  notification_outbox_count: number;
  department_configuration_status: string;
  officer_configuration_status: string;
  external_delivery_mode: string;
  actor_scope_role: string;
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
  grouped_only?: boolean;
  needs_attention_only?: boolean;
  priority_level?: string;
  overdue_only?: boolean;
  assigned_to?: string;
  queue_view?: 'active' | 'resolved' | 'all';
  sort_by?: 'priority' | 'created_at' | 'grievance_id' | 'status' | 'domain_id';
  sort_dir?: 'asc' | 'desc';
  page?: number;
  page_size?: number;
}

export interface HorizonEstimate {
  horizon_hours: number;
  label: string;
  substantive_resolution_prob: number | null;
  overall_closure_prob: number | null;
  overall_survival_prob: number | null;
  cause_specific_survival_prob: number | null;
  supported: boolean;
}

export interface CompetingCausePoint {
  cause: string;
  label: string;
  prob_24h: number | null;
  prob_72h: number | null;
  prob_168h: number | null;
}

export interface PredictedMilestone {
  key: string;
  label: string;
  source: 'ACTUAL' | 'MODEL_DERIVED' | 'STATUTORY_REFERENCE' | 'SUPPORTED_HORIZON';
  target_hours: number | null;
  timestamp_utc: string | null;
  status: 'COMPLETED' | 'CURRENT' | 'PROJECTED' | 'EXCEEDED_ESTIMATE' | 'REFERENCE';
  note: string | null;
}

export interface UncertaintyInterval {
  interval_label: string;
  nominal_coverage: number;
  available: boolean;
  lower_hours: number | null;
  median_hours: number | null;
  upper_hours: number | null;
  calibrator_method: string | null;
  unavailable_reason: string | null;
}

export interface StatutoryBenchmark {
  domain_key: string;
  police_pendency_all_india_pct: number | null;
  police_pendency_metro_pct: number | null;
  state_police_pendency_pct: number | null;
  matched_state: string | null;
  court_pendency_pct: number | null;
  recovery_rate_pct: number | null;
  statutory_references: Record<string, unknown>;
}

export interface ResolutionTimelinePrediction {
  availability:
    | 'RESEARCH_PREVIEW'
    | 'COMPLETED_TERMINAL'
    | 'SAFEGUARDING_RESTRICTED'
    | 'OUT_OF_SCOPE'
    | 'ENGINE_UNAVAILABLE';
  mode: 'intake' | 'checkpoint';
  model_version: string | null;
  source_type: string;
  fallback_origin: string | null;
  stratum_key: string | null;
  stratum_n_train: number | null;
  operational_status: string;
  operational_reason: string | null;
  applicability_reasons: string[];
  is_estimate_not_promise: boolean;
  is_terminal: boolean;
  domain_mapping_note: string | null;
  elapsed_hours: number;
  actual_resolution_hours: number | null;
  resolved_at_utc: string | null;
  max_supported_horizon_hours: number | null;
  derived_p25_hours: number | null;
  derived_p50_median_hours: number | null;
  derived_p75_hours: number | null;
  derived_quantile_method: string | null;
  remaining_median_hours: number | null;
  progress_pct: number | null;
  horizon_estimates: HorizonEstimate[];
  competing_causes: CompetingCausePoint[];
  uncertainty_intervals: UncertaintyInterval[];
  predicted_milestones: PredictedMilestone[];
  statutory_benchmarks: StatutoryBenchmark | null;
  disclosures: string[];
}

export interface CaseCompletenessItem {
  key: string;
  label: string;
  passed: boolean;
  status_label: string;
  detail: string;
}

export interface CaseCompleteness {
  score_pct: number;
  passed_count: number;
  total_count: number;
  ncrp_readiness_status: 'READY_FOR_MANUAL_FILING' | 'MISSING_REQUIRED_FIELDS' | 'NOT_APPLICABLE';
  items: CaseCompletenessItem[];
}

export interface GrievancePredictionIntel {
  grievance_id: string;
  domain_id: string | null;
  evaluated_at: string;
  sla_risk: {
    capability_status: string;
    risk_state: string;
    is_actual_breach: boolean;
    is_predicted_risk: boolean;
    stage_name: string;
    target_hours: number | null;
    elapsed_hours: number | null;
    remaining_hours: number | null;
    deadline_at: string | null;
    time_consumed_pct: number | null;
    rule_version: string;
    reason_codes: string[];
    explanation: string;
  };
  resolution_time: {
    capability_status: string;
    method: string;
    model_version: string;
    sample_size_completed: number;
    min_required_sample_size: number;
    median_hours: number | null;
    p25_hours: number | null;
    p75_hours: number | null;
    p90_hours: number | null;
    uncertainty_note: string;
    is_estimate_not_promise: boolean;
  };
  priority_assessment: {
    capability_status: string;
    recommended_priority: string;
    severity_input: string | null;
    urgency_input: string | null;
    emergency_flag: boolean;
    sensitive_safeguarding: boolean;
    distinct_affected_grievances: number;
    duplicate_submissions_ignored: number;
    confidence: number | null;
    reason_codes: string[];
    uncertainty_note: string;
    explanation: string;
  };
  ai_generated_disclaimer?: string;
}

export interface AdminAiBrief {
  available: boolean;
  model_name: string | null;
  model_version: string | null;
  detected_language: string | null;
  structured_summary: string | null;
  normalized_description: string | null;
  incident_facts: Record<string, unknown>;
  confidence_metadata: Record<string, unknown>;
  sensitivity_flags: string[];
  related_case_suggestions: Array<Record<string, unknown>>;
  suggested_clarification_questions: string[];
  human_review_status: string | null;
  processing_status?: string | null;
  error_details?: string | null;
  severity?: string | null;
  urgency?: string | null;
  affected_population?: string | null;
  recommended_next_action?: string | null;
  llm_mode?: string | null;
  processing_completed_at: string | null;
}

export interface AdminRelatedIncidentMember {
  grievance_id: string;
  root_incident_id: string;
  primary_domain: string | null;
  status: string;
  relationship_type: string;
  similarity_score: number | null;
  location: string | null;
  created_at: string;
  is_current: boolean;
}

export interface AdminActivityItem {
  id: string;
  category:
    | 'SUBMISSION'
    | 'AI_ANALYSIS'
    | 'POLICY'
    | 'DUPLICATE'
    | 'STATUS'
    | 'COMMUNICATION'
    | 'AUDIT';
  actor_kind: 'AI_SYSTEM' | 'HUMAN_ADMIN' | 'CITIZEN' | 'SYSTEM';
  actor_label: string;
  title: string;
  summary: string | null;
  timestamp: string | null;
  timestamp_status?: 'VALID' | 'MISSING' | 'INVALID';
  metadata: Record<string, unknown>;
}

export interface AdminTimelinePagination {
  total_count: number;
  limit: number;
  has_more: boolean;
  next_cursor: string | null;
}

export interface AdminCaseDashboard {
  detail: AdminCaseDetail;
  resolution_prediction: ResolutionTimelinePrediction;
  predictive_intelligence: GrievancePredictionIntel | null;
  predictive_intelligence_error: string | null;
  completeness: CaseCompleteness;
  assignable_admins: AdminAssignableOptions;
  ai_brief: AdminAiBrief;
  related_incident_members: AdminRelatedIncidentMember[];
  activity_feed: AdminActivityItem[];
  activity_pagination?: AdminTimelinePagination | null;
  generated_at: string;
}

export interface CommunicationChannelInfo {
  channel: 'email' | 'whatsapp' | 'telegram';
  label: string;
  available: boolean;
  verified: boolean;
  is_synthetic: boolean;
  display_value: string | null;
  recipient_ref: string | null;
  external_url: string | null;
  requires_copy: boolean;
  provider_configured: boolean;
  reason_unavailable: string | null;
}

export interface CommunicationTemplate {
  template_id: string;
  label: string;
  subject: string;
  body: string;
  is_redacted_for_safety: boolean;
}

export interface CommunicationHistoryItem {
  outbox_id: string;
  channel: string;
  recipient_ref: string;
  delivery_status: string;
  subject: string | null;
  body_preview: string | null;
  template_id: string | null;
  provider_message_id: string | null;
  last_error: string | null;
  admin_actor: string | null;
  created_at: string;
  delivered_at: string | null;
}

export interface CommunicationContext {
  grievance_id: string;
  domain_id: string | null;
  status_label: string;
  complainant_name: string | null;
  is_sensitive: boolean;
  identity_hiding: boolean;
  is_pii_masked: boolean;
  resend_configured: boolean;
  can_send: boolean;
  channels: CommunicationChannelInfo[];
  templates: CommunicationTemplate[];
  history: CommunicationHistoryItem[];
  safety_notice: string | null;
}

export interface CommunicationSendPayload {
  channel: 'email' | 'whatsapp' | 'telegram';
  template_id?: string;
  subject?: string;
  message: string;
  idempotency_key?: string;
}

export interface CommunicationSendResponse {
  outbox_id: string;
  channel: string;
  delivery_status: string;
  recipient_ref: string;
  provider_message_id: string | null;
  external_url: string | null;
  message: string;
  recorded_at: string;
  audit_event_recorded: boolean;
}

export interface AiBriefGenerateResponse {
  grievance_id: string;
  analysis_id?: string;
  status: string;
  processing_status?: string;
  model_name?: string;
  model_version?: string;
  llm_mode?: string;
  severity?: string;
  urgency?: string;
  error?: string;
  duration_ms?: number;
}

export interface AiBriefBackfillResponse {
  dry_run: boolean;
  total_genuine: number;
  eligible: number;
  already_processed: number;
  restricted_skipped: number;
  missing_text_skipped: number;
  processed: number;
  review_required: number;
  failed: number;
  items: AiBriefGenerateResponse[];
}

export interface ManagedDepartment {
  department_code: string;
  department_name: string;
  supported_domains: string[];
  supported_subcategories_count: number;
  jurisdiction_scope: string;
  is_active: boolean;
  approval_status: string;
  approved_by: string | null;
  provenance: string;
  version: string;
  updated_at: string | null;
}

export interface ManagedOfficer {
  officer_id: string;
  identity_ref: string;
  display_name: string;
  department_code: string | null;
  allowed_domains: string[];
  jurisdiction_scope: string;
  sensitive_clearance: boolean;
  capacity_limit: number;
  active_caseload: number;
  utilization_pct: number;
  is_active: boolean;
  approval_status: string;
  approved_by: string | null;
  updated_at: string | null;
}

export interface OfficerRecommendation {
  officer_id: string;
  identity_ref: string;
  display_name: string;
  department_code: string | null;
  active_caseload: number;
  capacity_limit: number;
  utilization_pct: number;
  is_domain_match: boolean;
  sensitive_clearance: boolean;
  score: number;
  reason: string;
}

export interface WorkOrderItem {
  work_order_id: string;
  grievance_id: string;
  department_code: string | null;
  assigned_officer_id: string | null;
  title: string;
  description: string;
  priority: string;
  status: string;
  due_at: string | null;
  created_by: string;
  created_at: string | null;
  updated_at: string | null;
}

export interface ResolutionProposalItem {
  proposal_id: string;
  grievance_id: string;
  proposed_by: string;
  proposal_source: string;
  outcome_summary: string;
  approval_status: string;
  approved_by: string | null;
  citizen_confirmation: string;
  created_at: string | null;
  updated_at: string | null;
}

export interface ActionExecutionItem {
  action_id: string;
  grievance_id: string;
  action_type: string;
  status: string;
  actor_id: string;
  actor_role: string;
  inputs: Record<string, unknown>;
  result: Record<string, unknown>;
  error_message: string | null;
  created_at: string | null;
  updated_at: string | null;
}

export interface PredictiveAlertItem {
  alert_id: string;
  idempotency_key: string;
  alert_type: string;
  grievance_id: string | null;
  root_incident_id: string | null;
  domain_id: string | null;
  severity: string;
  status: string;
  recipient_scope: string;
  reason_codes: string[];
  evidence: Record<string, unknown>;
  audit_actor: string;
  created_at: string;
}

export interface SlaConfigItem {
  sla_config_id: string;
  config_version: string;
  category_code: string;
  subcategory_code: string | null;
  department_code: string;
  stage_name: string;
  target_hours: number;
  calendar_mode: string;
  at_risk_threshold_pct: number;
  imminent_threshold_pct: number;
  approval_status: string;
  approved_by: string | null;
  source_reference: string | null;
  effective_from: string | null;
  updated_at: string | null;
}

export interface AssignmentHistoryItem {
  actor_ref: string;
  from_officer: string | null;
  to_officer: string | null;
  from_department: string | null;
  to_department: string | null;
  reason: string | null;
  created_at: string | null;
}

export interface CaseOpsBundle {
  grievance_id: string;
  work_orders: WorkOrderItem[];
  proposals: ResolutionProposalItem[];
  executions: ActionExecutionItem[];
  assignment_history: AssignmentHistoryItem[];
  departments: ManagedDepartment[];
  officers: ManagedOfficer[];
}

export interface CaseActionPlan {
  grievance_id: string;
  domain_id: string;
  is_sensitive_restricted: boolean;
  evidence_checklist: string[];
  recommended_steps: Array<{
    step: number;
    action: string;
    label: string;
    requires_human_approval: boolean;
  }>;
  communication_templates: string[];
  note: string;
}

export interface OperationalReport {
  period_days: number;
  generated_at: string;
  metrics: {
    total_authorized: number;
    new_grievances: number;
    critical_cases: number;
    high_priority_cases: number;
    unassigned_cases: number;
    overdue_cases: number;
    pending_approvals: number;
    completed_resolutions: number;
    recurring_cluster_grievances: number;
  };
  by_priority: Array<{ key: string; count: number }>;
  by_domain: Array<{ key: string; count: number }>;
  geographic_hotspots: Array<{ location: string; count: number }>;
  department_workload: Array<{
    department_or_domain: string;
    pending_count: number;
    breached_count: number;
  }>;
  actionable_insights: string[];
}
