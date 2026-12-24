import React, { useEffect, useState } from 'react';
import {
  AlertTriangle,
  CheckCircle2,
  Clock,
  ExternalLink,
  FileText,
  GitBranch,
  History,
  Lock,
  Printer,
  ShieldCheck,
  X,
} from 'lucide-react';
import {
  AdminApiError,
  executeAdminTriageAction,
  fetchAdminCaseDetail,
  fetchAssignableAdmins,
  getCaseDecisionTrace,
  getDepartments,
  openAdminCaseSummaryPdf,
} from './adminApi';
import type {
  AdminAssignableOptions,
  AdminCaseDecisionTrace,
  AdminCaseDetail,
  AdminPrincipal,
  DepartmentRegistryItem,
} from './adminTypes';

const DOMAIN_OPTIONS = [
  { id: 'CYBERCRIME', label: 'Cybercrime' },
  { id: 'ONLINE_FRAUD', label: 'Online Fraud' },
  { id: 'WOMEN_SAFETY', label: 'Women Safety' },
  { id: 'CHILD_SAFETY', label: 'Child Safety' },
];

const BUILTIN_DOMAIN_SET = new Set(DOMAIN_OPTIONS.map((d) => d.id));

const SEVERITY_LABELS: Record<string, string> = {
  P1: 'Critical (P1)',
  P2: 'High (P2)',
  P3: 'Standard (P3)',
  P4: 'Low (P4)',
};

function sanitizeDisplayText(raw: string | null | undefined): string {
  if (!raw) return '';
  return raw
    .replace(/\[CIPHER_[A-Z0-9_]+\]\s*/gi, '')
    .replace(/\bSYNTHETIC_ESCALATION_TEST\b/g, 'Automated Escalation Rule')
    .replace(/\bNO_CORPUS_AVAILABLE\b/g, 'No historical precedent corpus indexed')
    .trim();
}

function formatPriorityReason(code: string): string {
  if (code.startsWith('TIER3_HITL_OVERRIDE:')) return 'Supervisor Priority Override';
  if (code.startsWith('TIER3_PRIORITY_')) return `Set to ${code.replace('TIER3_PRIORITY_', '')}`;
  const map: Record<string, string> = {
    TIER1_FRAUD_GOLDEN_WINDOW_4H: '4h Fraud Reporting Window',
    TIER1_ACUTE_PHYSICAL_THREAT: 'Immediate Physical Safety Lock',
    TIER1_CHILD_POCSO_OR_MISSING: 'Child Protection Safety Lock',
    TIER1_EMERGENCY_FLAG: 'Critical Risk Flag',
    OUT_OF_DISTRIBUTION: 'Outside Core 4 Categories',
    NEEDS_HUMAN_TRIAGE: 'Needs Officer Review',
    PROMPT_INJECTION_NEUTRALIZED: 'Prompt Manipulation Neutralized',
    VULNERABILITY_OR_SAFEGUARDING: 'Safeguarding / Vulnerable Victim',
    HARM_TAG_COERCION_EXTORTION: 'Coercion / Extortion Signal',
    HARM_TAG_ACTIVE_FINANCIAL_LOSS: 'Active Financial Loss',
    SYNTHETIC_ESCALATION_TEST: 'Automated Escalation Rule',
  };
  return map[code] || sanitizeDisplayText(code).replace(/_/g, ' ');
}

function formatAuditEventLabel(eventType: string): string {
  const map: Record<string, string> = {
    admin_status_updated: 'Status Updated',
    admin_review_acknowledged: 'Review Acknowledged',
    admin_assigned: 'Officer Assigned',
    admin_department_reassigned: 'Department Reassigned',
    admin_priority_override: 'Priority Overridden',
    admin_triage_note: 'Triage Note Recorded',
  };
  return map[eventType] || eventType.replace(/_/g, ' ').replace(/\b\w/g, (c) => c.toUpperCase());
}

function formatActorLabel(actorRef: string | null): string {
  if (!actorRef) return 'System';
  const [rolePart] = actorRef.split(':');
  return rolePart.replace(/_/g, ' ').replace(/\b\w/g, (c) => c.toUpperCase());
}

function formatCaseMemoryLabel(status: string): string {
  if (status === 'NO_CORPUS_AVAILABLE') return 'No historical precedent corpus indexed';
  if (status === 'ACCESS_RESTRICTED') return 'Restricted access (clearance required)';
  if (status === 'READY') return 'Historical corpus available';
  return status.replace(/_/g, ' ');
}

function formatPolicyDecisionLabel(decision: string): string {
  const map: Record<string, string> = {
    APPROVED: 'Approved',
    HUMAN_REVIEW_REQUIRED: 'Human Review Required',
    DENIED: 'Denied',
    POLICY_EVALUATION_FAILED: 'Policy Check Pending (Manual Review)',
    UNCONFIGURED_POLICY: 'Policy Not Configured',
  };
  return map[decision] || decision.replace(/_/g, ' ');
}

function formatDomainName(dom: string | null): string {
  if (!dom) return 'Pending Review';
  const hit = DOMAIN_OPTIONS.find((d) => d.id === dom);
  return hit ? hit.label : dom.replace(/_/g, ' ');
}

export interface AdminQuickTriageDrawerProps {
  grievanceId: string | null;
  token: string;
  principal: AdminPrincipal;
  onClose: () => void;
  onActionSuccess: () => void;
  onOpenFullDashboard?: (grievanceId: string) => void;
}

const TRANSITION_OPTIONS = [
  { value: 'registered', label: 'Registered' },
  { value: 'pending', label: 'Pending Triage' },
  { value: 'triaged', label: 'Triaged' },
  { value: 'in_review', label: 'In Review' },
  { value: 'under_investigation', label: 'Under Investigation' },
  { value: 'clarification_required', label: 'Clarification Required' },
  { value: 'escalated', label: 'Escalated' },
  { value: 'resolved', label: 'Resolved' },
  { value: 'disputed', label: 'Disputed' },
  { value: 'reopened', label: 'Reopened' },
  { value: 'closed', label: 'Closed' },
];

export const AdminQuickTriageDrawer: React.FC<AdminQuickTriageDrawerProps> = ({
  grievanceId,
  token,
  principal,
  onClose,
  onActionSuccess,
  onOpenFullDashboard,
}) => {
  const [detail, setDetail] = useState<AdminCaseDetail | null>(null);
  const [decisionTrace, setDecisionTrace] = useState<AdminCaseDecisionTrace | null>(null);
  const [registeredDepts, setRegisteredDepts] = useState<DepartmentRegistryItem[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [errorStatus, setErrorStatus] = useState<number | null>(null);

  const [actionType, setActionType] = useState<
    | 'acknowledge_review'
    | 'update_status'
    | 'assign_admin'
    | 'reassign_department'
    | 'override_priority'
    | 'record_note'
  >('record_note');
  const [newStatus, setNewStatus] = useState('in_review');
  const [assignableOpts, setAssignableOpts] = useState<AdminAssignableOptions | null>(null);
  const [assignedOfficer, setAssignedOfficer] = useState('');
  const [assignedDepartment, setAssignedDepartment] = useState('');
  const [overridePriority, setOverridePriority] = useState<'P1' | 'P2' | 'P3' | 'P4'>('P2');
  const [targetDepartment, setTargetDepartment] = useState('CYBERCRIME');
  const [reason, setReason] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [printing, setPrinting] = useState(false);
  const [actionMessage, setActionMessage] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [ccEval, setCcEval] = useState<{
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
    };
    ncrp_package: {
      ncrp_category_mapping: string;
      submission_status: string;
      official_portal_url: string;
    };
  } | null>(null);
  const [wsEval, setWsEval] = useState<{
    schema_version: string;
    subcategory_code: string;
    display_name: string;
    readiness: {
      internal_registration_ready: boolean;
      subcategory_completeness_pct: number;
      chronology_completeness: string;
      evidence_availability: string;
      safety_context_status: string;
      restricted_evidence_handling: string;
      ncrp_reporting_readiness: string;
      linked_online_fraud_activated: boolean;
      safety_context: { helplines_surfaced: string[] };
      restricted_evidence: { quarantined_attachment_refs: string[]; intimate_media_involved: boolean };
      child_safety_referral: { referral_required: boolean; target_domain: string | null };
    };
    ncrp_package: {
      ncrp_category_mapping: string;
      ncrp_route: string;
      anonymous_route_eligible: boolean;
      submission_status: string;
    };
  } | null>(null);

  const canAssignAdmin =
    principal.can_mutate &&
    !principal.is_read_only &&
    (principal.role === 'district_admin' || principal.role === 'admin');

  useEffect(() => {
    if (!grievanceId) return;
    const controller = new AbortController();
    setLoading(true);
    setError(null);
    setErrorStatus(null);
    setActionMessage(null);
    setActionError(null);
    setReason('');

    fetchAdminCaseDetail(token, grievanceId, controller.signal)
      .then((res) => {
        setDetail(res);
        setNewStatus(res.grievance.status);
        setAssignedOfficer(res.grievance.assigned_officer || '');
        setAssignedDepartment(res.grievance.assigned_department || '');
        setTargetDepartment(
          res.grievance.assigned_department || res.grievance.primary_domain || 'CYBERCRIME',
        );
        const normStatus = res.grievance.status.trim().toLowerCase();
        const isTerminal = normStatus === 'resolved' || normStatus === 'closed';
        const alreadyAcked = res.recent_audit.some(
          (a) => a.event_type === 'admin_review_acknowledged',
        );
        setActionType(
          res.grievance.human_review_required && !isTerminal && !alreadyAcked
            ? 'acknowledge_review'
            : 'record_note',
        );
        if (canAssignAdmin) {
          void fetchAssignableAdmins(token, res.grievance.primary_domain, controller.signal)
            .then((opts) => {
              if (!controller.signal.aborted) setAssignableOpts(opts);
            })
            .catch(() => {
              if (!controller.signal.aborted) setAssignableOpts(null);
            });
        } else {
          setAssignableOpts(null);
        }
        void getCaseDecisionTrace(token, grievanceId, controller.signal)
          .then((tr) => {
            if (!controller.signal.aborted) {
              setDecisionTrace(tr);
              if (tr.priority && ['P1', 'P2', 'P3', 'P4'].includes(tr.priority)) {
                setOverridePriority(tr.priority as 'P1' | 'P2' | 'P3' | 'P4');
              }
            }
          })
          .catch(() => {
            if (!controller.signal.aborted) setDecisionTrace(null);
          });
        void getDepartments(token, controller.signal)
          .then((dRes) => {
            if (!controller.signal.aborted) setRegisteredDepts(dRes.departments);
          })
          .catch(() => {});
        if (res.grievance.primary_domain === 'CYBERCRIME' || res.grievance.primary_domain === 'WOMEN_SAFETY') {
          void fetch(`/api/v1/admin/cases/${encodeURIComponent(grievanceId)}/evaluate`, {
            headers: { Authorization: `Bearer ${token}` },
            signal: controller.signal,
          })
            .then((r) => (r.ok ? r.json() : null))
            .then((data) => {
              if (!data || controller.signal.aborted) return;
              if (data.domain === 'CYBERCRIME') {
                setCcEval(data);
                setWsEval(null);
              } else if (data.domain === 'WOMEN_SAFETY') {
                setWsEval(data);
                setCcEval(null);
              }
            })
            .catch(() => {});
        } else {
          setCcEval(null);
          setWsEval(null);
        }
      })
      .catch((err) => {
        if (controller.signal.aborted) return;
        if (err instanceof AdminApiError) {
          setError(err.message);
          setErrorStatus(err.status);
        } else {
          setError('Unable to load grievance details from backend.');
        }
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });

    return () => controller.abort();
  }, [grievanceId, token, canAssignAdmin]);

  useEffect(() => {
    if (!grievanceId) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose();
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [grievanceId, onClose]);

  if (!grievanceId) return null;

  async function handleSubmitAction(e: React.FormEvent) {
    e.preventDefault();
    if (!grievanceId) return;
    if (reason.trim().length < 3) {
      setActionError('Please enter a concise triage reason (at least 3 characters).');
      return;
    }
    setSubmitting(true);
    setActionError(null);
    setActionMessage(null);
    try {
      const targetDeptNorm = targetDepartment.trim().toUpperCase();
      const res = await executeAdminTriageAction(token, grievanceId, {
        action: actionType,
        new_status: actionType === 'update_status' ? newStatus : undefined,
        assigned_officer: actionType === 'assign_admin' ? assignedOfficer : undefined,
        assigned_department: actionType === 'assign_admin' ? assignedDepartment : undefined,
        override_priority: actionType === 'override_priority' ? overridePriority : undefined,
        target_department: actionType === 'reassign_department' ? targetDeptNorm : undefined,
        target_domain:
          actionType === 'reassign_department' && BUILTIN_DOMAIN_SET.has(targetDeptNorm)
            ? targetDeptNorm
            : undefined,
        reason: reason.trim(),
        notes: reason.trim(),
      });
      setActionMessage(`${res.message} (${formatActorLabel(res.actor_ref)})`);
      setReason('');
      const [updated, updatedTrace] = await Promise.all([
        fetchAdminCaseDetail(token, grievanceId),
        getCaseDecisionTrace(token, grievanceId).catch(() => null),
      ]);
      setDetail(updated);
      setNewStatus(updated.grievance.status);
      setAssignedOfficer(updated.grievance.assigned_officer || '');
      setAssignedDepartment(updated.grievance.assigned_department || '');
      if (updatedTrace) setDecisionTrace(updatedTrace);
      onActionSuccess();
    } catch (err) {
      setActionError(
        err instanceof AdminApiError ? err.message : 'Failed to execute triage action.',
      );
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div
      className="fixed inset-0 z-50 flex justify-end bg-[#17283E]/40 backdrop-blur-[1px]"
      role="dialog"
      aria-modal="true"
      aria-label={`Quick Triage — ${grievanceId}`}
    >
      <div className="flex h-full w-full max-w-xl flex-col border-l border-[#E8E4DC] bg-[#F8F7F3] shadow-2xl">
        <div className="flex items-center justify-between border-b border-[#E8E4DC] bg-white px-5 py-4">
          <div className="min-w-0">
            <p className="font-mono text-[10px] font-semibold uppercase tracking-[0.14em] text-[#B38B52]">
              Quick Triage Drawer
            </p>
            <h2 className="truncate font-mono text-sm font-semibold text-[#17283E]">
              {grievanceId}
            </h2>
          </div>
          <div className="flex items-center gap-2">
            <button
              type="button"
              disabled={printing}
              onClick={() => {
                setPrinting(true);
                void openAdminCaseSummaryPdf(token, grievanceId, false)
                  .catch((e) => setError(e instanceof Error ? e.message : 'Unable to open PDF summary.'))
                  .finally(() => setPrinting(false));
              }}
              className="inline-flex items-center gap-1 rounded-lg border border-[#B38B52]/40 bg-[#FBF5EA] px-2.5 py-1.5 text-[11px] font-semibold text-[#7A5B2B] hover:bg-[#F3E7D1] disabled:opacity-60"
            >
              <Printer className="h-3 w-3" />
              {printing ? 'PDF...' : 'Summary PDF'}
            </button>
            {onOpenFullDashboard && (
              <button
                type="button"
                onClick={() => onOpenFullDashboard(grievanceId)}
                className="inline-flex items-center gap-1 rounded-lg bg-[#17283E] px-2.5 py-1.5 text-[11px] font-semibold text-white hover:bg-[#1F3552]"
              >
                Full Dashboard
                <ExternalLink className="h-3 w-3" />
              </button>
            )}
            <button
              type="button"
              onClick={onClose}
              aria-label="Close quick triage drawer"
              className="rounded-lg p-1.5 text-[#697586] hover:bg-[#EAE6DE]/60 hover:text-[#17283E]"
            >
              <X className="h-4 w-4" />
            </button>
          </div>
        </div>

        <div className="flex-1 overflow-y-auto px-5 py-4 space-y-4">
          {loading ? (
            <div className="space-y-3">
              {[1, 2, 3, 4].map((n) => (
                <div
                  key={n}
                  className="h-16 animate-pulse rounded-xl border border-[#E8E4DC] bg-white"
                />
              ))}
            </div>
          ) : error ? (
            <div className="rounded-xl border border-[#B94B47]/30 bg-[#FCF3F2] p-4 text-sm text-[#B94B47]">
              <p className="font-semibold">
                {errorStatus === 404
                  ? 'Case Not Found or Restricted'
                  : 'Unable to Load Case Detail'}
              </p>
              <p className="mt-1 text-xs">{error}</p>
            </div>
          ) : detail ? (
            (() => {
              const normStatus = detail.grievance.status.trim().toLowerCase();
              const isTerminal = normStatus === 'resolved' || normStatus === 'closed';
              const resolvedPriority =
                decisionTrace?.priority ||
                detail.grievance.priority ||
                (detail.grievance.is_emergency ? 'P1' : null);
              const standardizedSeverity = resolvedPriority
                ? SEVERITY_LABELS[resolvedPriority] || resolvedPriority
                : detail.grievance.is_emergency
                ? 'Critical (P1)'
                : null;
              const derivedDept =
                detail.grievance.assigned_department ||
                (detail.grievance.assigned_officer
                  ? `${formatDomainName(detail.grievance.primary_domain)} (Officer Assigned)`
                  : 'Unassigned');

              return (
            <>
              <div className="flex flex-wrap items-center gap-1.5">
                {standardizedSeverity && !isTerminal && (
                  <span
                    className={`inline-flex items-center gap-1 rounded border px-2 py-0.5 text-[11px] font-semibold ${
                      resolvedPriority === 'P1' || detail.grievance.is_emergency
                        ? 'border-[#B94B47]/40 bg-[#FCF3F2] text-[#B94B47]'
                        : 'border-[#C58A25]/40 bg-[#FBF5EA] text-[#9A6A17]'
                    }`}
                  >
                    <AlertTriangle className="h-3 w-3" />
                    {standardizedSeverity}
                  </span>
                )}
                {detail.grievance.sensitivity_flag && (
                  <span className="inline-flex items-center gap-1 rounded border border-[#B94B47]/35 bg-[#FCF3F2] px-2 py-0.5 text-[11px] font-semibold text-[#B94B47]">
                    <Lock className="h-3 w-3" />
                    Sensitive
                  </span>
                )}
                {isTerminal ? (
                  <span className="rounded border border-[#E8E4DC] bg-[#F8F7F3] px-2 py-0.5 text-[11px] text-[#697586]">
                    Alerts Archived ({detail.grievance.status_label})
                  </span>
                ) : (
                  detail.grievance.human_review_required && (
                    <span className="rounded border border-[#C58A25]/40 bg-[#FBF5EA] px-2 py-0.5 text-[11px] font-semibold text-[#9A6A17]">
                      Human Review Required
                    </span>
                  )
                )}
                <span className="rounded border border-[#E8E4DC] bg-white px-2 py-0.5 font-mono text-[10px] font-semibold text-[#17283E]">
                  {formatDomainName(detail.grievance.primary_domain)}
                </span>
                <span className="rounded border border-[#287B69]/30 bg-[#EDF6F4] px-2 py-0.5 text-[11px] font-medium text-[#287B69]">
                  {detail.grievance.status_label}
                </span>
                <span className="rounded border border-[#E8E4DC] bg-[#F6F1E7] px-2 py-0.5 text-[11px] text-[#7D5D2E]">
                  SLA:{' '}
                  {detail.grievance.sla_status === 'UNCONFIGURED' ||
                  detail.grievance.sla_status === 'NOT_APPLICABLE'
                    ? isTerminal
                      ? 'Closed'
                      : 'Not Configured'
                    : detail.grievance.sla_status.replace(/_/g, ' ')}
                </span>
              </div>

              <section className="rounded-xl border border-[#E8E4DC] bg-white p-4">
                <h3 className="font-mono text-[10px] font-semibold uppercase tracking-[0.12em] text-[#697586]">
                  Grievance Information
                </h3>
                <p className="mt-1.5 text-sm font-semibold text-[#17283E]">
                  {detail.grievance.category}
                  {detail.grievance.subcategory_code
                    ? ` · ${detail.grievance.subcategory_code.replace(/_/g, ' ')}`
                    : ''}
                </p>
                {detail.grievance.summary_status === 'AVAILABLE' && detail.grievance.summary && (
                  <p className="mt-2 text-xs text-[#536170]">
                    {sanitizeDisplayText(detail.grievance.summary)}
                  </p>
                )}
                {detail.description ? (
                  <p className="mt-2.5 rounded-lg border border-[#EAE6DE] bg-[#F8F7F3] p-3 text-xs leading-relaxed text-[#17283E]">
                    {sanitizeDisplayText(detail.description)}
                  </p>
                ) : (
                  <p className="mt-2 text-xs italic text-[#697586]">
                    Complaint narrative withheld under identity-hiding policy.
                  </p>
                )}
                <dl className="mt-3 grid grid-cols-2 gap-x-4 gap-y-2 text-xs">
                  <div>
                    <dt className="text-[#697586]">Channel</dt>
                    <dd className="font-medium text-[#17283E]">
                      {detail.grievance.originating_channel.replace(/_/g, ' ')}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-[#697586]">Language</dt>
                    <dd className="font-medium text-[#17283E]">
                      {detail.grievance.language}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-[#697586]">Department</dt>
                    <dd className="font-medium text-[#17283E]">{derivedDept}</dd>
                  </div>
                  <div>
                    <dt className="text-[#697586]">Officer</dt>
                    <dd className="font-medium text-[#17283E]">
                      {detail.grievance.assigned_officer_label ||
                        detail.grievance.assigned_officer ||
                        'Unassigned'}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-[#697586]">Complainant</dt>
                    <dd className="font-medium text-[#17283E]">
                      {detail.citizen_name ||
                        detail.citizen_email_masked ||
                        'Protected / Unavailable'}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-[#697586]">Case Memory Corpus</dt>
                    <dd className="text-[11px] font-medium text-[#17283E]">
                      {formatCaseMemoryLabel(detail.case_memory_status)}
                    </dd>
                  </div>
                </dl>
              </section>

              {ccEval && (
                <section className="rounded-xl border border-[#D8BD91]/70 bg-[#FBF8F1] p-4 space-y-2.5">
                  <div className="flex items-center justify-between gap-2">
                    <h3 className="font-mono text-[10px] font-semibold uppercase tracking-[0.12em] text-[#8A6836]">
                      Cybercrime Completeness & NCRP Readiness
                    </h3>
                    <span className="rounded-full border border-[#D8BD91] bg-white px-2 py-0.5 font-mono text-[10px] font-semibold text-[#17283E]">
                      {ccEval.readiness.subcategory_completeness_pct}%
                    </span>
                  </div>
                  <p className="text-xs font-medium text-[#17283E]">
                    {ccEval.display_name}{' '}
                    <span className="font-mono text-[10px] text-[#697586]">
                      ({ccEval.subcategory_code})
                    </span>
                  </p>
                  <div className="grid grid-cols-2 gap-2 text-[11px]">
                    <div className="rounded-lg border border-[#EAE6DE] bg-white p-2">
                      <span className="block font-mono text-[9.5px] uppercase text-[#697586]">
                        Internal Ready
                      </span>
                      <span className="font-semibold text-[#17283E]">
                        {ccEval.readiness.internal_registration_ready ? 'YES' : 'NO'}
                      </span>
                    </div>
                    <div className="rounded-lg border border-[#EAE6DE] bg-white p-2">
                      <span className="block font-mono text-[9.5px] uppercase text-[#697586]">
                        Evidence / Confirm
                      </span>
                      <span className="font-semibold text-[#17283E]">
                        {ccEval.readiness.evidence_availability} ·{' '}
                        {ccEval.readiness.citizen_confirmation_status}
                      </span>
                    </div>
                  </div>
                  {ccEval.readiness.missing_mandatory.length > 0 && (
                    <p className="text-[11px] text-[#8B2F2B]">
                      Missing required: {ccEval.readiness.missing_mandatory.join(', ')}
                    </p>
                  )}
                  <p className="text-[11px] text-[#536170]">
                    NCRP Mapping: <strong>{ccEval.ncrp_package.ncrp_category_mapping}</strong> ·{' '}
                    <span className="font-mono text-[10px]">
                      {ccEval.ncrp_package.submission_status}
                    </span>
                  </p>
                </section>
              )}

              {wsEval && (
                <section className="rounded-xl border border-[#C6D1E0] bg-[#F5F7FA] p-4 space-y-2">
                  <div className="flex items-center justify-between gap-2">
                    <h3 className="font-mono text-[10px] font-semibold uppercase tracking-[0.12em] text-[#1F3552]">
                      Women Safety Completeness & Safeguarding
                    </h3>
                    <span className="rounded-full border border-[#C6D1E0] bg-white px-2 py-0.5 font-mono text-[10px] font-semibold text-[#17283E]">
                      {wsEval.readiness.subcategory_completeness_pct}% Complete
                    </span>
                  </div>
                  <div className="grid grid-cols-2 gap-2 text-[11px]">
                    <div className="rounded-lg bg-white border border-[#DCE3EC] p-2">
                      <span className="block font-mono text-[9px] uppercase text-[#697586]">Safety Context</span>
                      <span className="font-semibold text-[#17283E]">{wsEval.readiness.safety_context_status}</span>
                    </div>
                    <div className="rounded-lg bg-white border border-[#DCE3EC] p-2">
                      <span className="block font-mono text-[9px] uppercase text-[#697586]">Restricted Handling</span>
                      <span className="font-semibold text-[#17283E]">{wsEval.readiness.restricted_evidence_handling}</span>
                    </div>
                  </div>
                  {wsEval.readiness.child_safety_referral.referral_required && (
                    <p className="text-[11px] font-semibold text-[#8B2F2B]">
                      Child Safety referral triggered ({wsEval.readiness.child_safety_referral.target_domain}).
                    </p>
                  )}
                  <p className="text-[11px] text-[#536170]">
                    NCRP Route: <span className="font-mono text-[10px]">{wsEval.ncrp_package.ncrp_route}</span> ·{' '}
                    <span className="font-mono text-[10px]">{wsEval.ncrp_package.submission_status}</span>
                    {wsEval.ncrp_package.anonymous_route_eligible ? ' · Anonymous eligible' : ''}
                  </p>
                  <p className="text-[10.5px] text-[#697586]">
                    Restricted media is never previewed inline.
                  </p>
                </section>
              )}

              <section className="rounded-xl border border-[#E8E4DC] bg-white p-4">
                <h3 className="flex items-center gap-1.5 font-mono text-[10px] font-semibold uppercase tracking-[0.12em] text-[#697586]">
                  <ShieldCheck className="h-3.5 w-3.5 text-[#B38B52]" />
                  Policy Enforcement ({detail.policy_history.length})
                </h3>
                {detail.policy_history.length === 0 ? (
                  <p className="mt-2 text-xs text-[#697586]">Not assessed.</p>
                ) : (
                  <div className="mt-2 space-y-2">
                    {detail.policy_history.slice(0, 3).map((p) => (
                      <div
                        key={p.decision_id}
                        className="rounded-lg border border-[#EAE6DE] bg-[#F8F7F3] p-2.5 text-xs"
                      >
                        <div className="flex items-center justify-between gap-2">
                          <span className="font-semibold text-[#17283E]">
                            {formatPolicyDecisionLabel(p.decision)}
                          </span>
                          <span className="font-mono text-[10px] text-[#697586]">
                            {new Date(p.created_at).toLocaleString()}
                          </span>
                        </div>
                        {p.decision_rationale && (
                          <p className="mt-1 text-[#536170]">{sanitizeDisplayText(p.decision_rationale)}</p>
                        )}
                        {p.reason_codes.length > 0 && (
                          <div className="mt-1.5 flex flex-wrap gap-1">
                            {p.reason_codes.map((rc) => (
                              <span
                                key={rc}
                                className="rounded border border-[#E8E4DC] bg-white px-1.5 py-0.5 text-[10px] text-[#17283E]"
                              >
                                {formatPriorityReason(rc)}
                              </span>
                            ))}
                          </div>
                        )}
                      </div>
                    ))}
                  </div>
                )}
              </section>

              <section className="rounded-xl border border-[#E8E4DC] bg-white p-4">
                <h3 className="flex items-center gap-1.5 font-mono text-[10px] font-semibold uppercase tracking-[0.12em] text-[#697586]">
                  <GitBranch className="h-3.5 w-3.5 text-[#B38B52]" />
                  Duplicate & Incident Grouping ({detail.match_events.length})
                </h3>
                {detail.grievance.duplicate_link ? (
                  <div className="mt-2 rounded-lg border border-[#B38B52]/35 bg-[#F6F1E7] p-3 text-xs text-[#17283E]">
                    <p className="font-semibold">
                      {detail.grievance.duplicate_link.relationship_type === 'DUPLICATE_SUBMISSION'
                        ? 'Duplicate Submission (Linked to Root Case)'
                        : 'Related Incident Group (Same Underlying Event)'}
                    </p>
                    <p className="mt-0.5 font-mono text-[11px] text-[#7D5D2E]">
                      Root Incident Cluster: {detail.grievance.duplicate_link.root_incident_id}
                    </p>
                    {detail.grievance.duplicate_link.similarity_score !== null && (
                      <p className="mt-0.5 text-[11px] text-[#536170]">
                        Similarity:{' '}
                        {(detail.grievance.duplicate_link.similarity_score * 100).toFixed(1)}%
                      </p>
                    )}
                  </div>
                ) : (
                  <p className="mt-2 text-xs text-[#697586]">
                    Standalone grievance (not grouped as a duplicate submission).
                  </p>
                )}
              </section>

              <section className="rounded-xl border border-[#E8E4DC] bg-white p-4">
                <h3 className="flex items-center gap-1.5 font-mono text-[10px] font-semibold uppercase tracking-[0.12em] text-[#697586]">
                  <Clock className="h-3.5 w-3.5 text-[#B38B52]" />
                  Status Timeline ({detail.status_events.length})
                </h3>
                {detail.status_events.length === 0 ? (
                  <p className="mt-2 text-xs text-[#697586]">
                    No status transitions recorded yet. Open Full Dashboard for predicted resolution timeline.
                  </p>
                ) : (
                  <ol className="mt-2.5 relative border-l-2 border-[#B38B52]/35 ml-2 space-y-2.5">
                    {detail.status_events.map((ev) => (
                      <li key={ev.id} className="ml-4">
                        <span className="absolute -left-[5px] mt-1 h-2 w-2 rounded-full bg-[#17283E]" />
                        <div className="flex items-center justify-between gap-2 text-[11px]">
                          <span className="font-semibold text-[#17283E]">
                            {ev.from_state ? `${ev.from_state} → ` : ''}
                            {ev.to_state}
                          </span>
                          <span className="shrink-0 font-mono text-[10px] text-[#697586]">
                            {ev.created_at && !Number.isNaN(new Date(ev.created_at).getTime())
                              ? new Date(ev.created_at).toLocaleString()
                              : ev.timestamp_status === 'INVALID'
                                ? 'Invalid timestamp'
                                : 'Timestamp unavailable'}
                          </span>
                        </div>
                        {ev.reason && (
                          <p className="mt-0.5 text-[11px] text-[#536170]">{ev.reason}</p>
                        )}
                      </li>
                    ))}
                  </ol>
                )}
              </section>

              <section className="rounded-xl border border-[#E8E4DC] bg-white p-4">
                <h3 className="flex items-center gap-1.5 font-mono text-[10px] font-semibold uppercase tracking-[0.12em] text-[#697586]">
                  <FileText className="h-3.5 w-3.5 text-[#B38B52]" />
                  Evidence Metadata ({detail.evidence.length})
                </h3>
                {detail.evidence.length === 0 ? (
                  <p className="mt-2 text-xs text-[#697586]">
                    No attached evidence records.
                  </p>
                ) : (
                  <ul className="mt-2 space-y-1.5 text-xs">
                    {detail.evidence.map((ev) => (
                      <li
                        key={ev.evidence_id}
                        className="flex items-center justify-between rounded-lg bg-[#F8F7F3] px-3 py-2 border border-[#EAE6DE]"
                      >
                        <span className="truncate font-medium text-[#17283E]">
                          {ev.original_filename}
                        </span>
                        <span className="shrink-0 font-mono text-[10px] uppercase text-[#697586]">
                          {ev.malware_scan_status} · {Math.round(ev.file_size / 1024)} KB
                        </span>
                      </li>
                    ))}
                  </ul>
                )}
              </section>

              {decisionTrace && (
                <section className="rounded-xl border border-[#E8E4DC] bg-white p-4 space-y-2.5">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <h3 className="flex items-center gap-1.5 font-mono text-[10px] font-semibold uppercase tracking-[0.12em] text-[#697586]">
                      <ShieldCheck className="h-3.5 w-3.5 text-[#B38B52]" />
                      Decision Trace & Priority Assessment
                    </h3>
                    <div className="flex items-center gap-1.5">
                      {standardizedSeverity && (
                        <span className="rounded-full bg-[#17283E] px-2.5 py-0.5 text-[10px] font-semibold text-white">
                          {standardizedSeverity}
                        </span>
                      )}
                      {decisionTrace.priority_score !== null && (
                        <span className="rounded-full border border-[#E8E4DC] bg-[#F8F7F3] px-2 py-0.5 font-mono text-[10px] font-semibold text-[#17283E]">
                          Score: {decisionTrace.priority_score}/100
                        </span>
                      )}
                    </div>
                  </div>

                  {(decisionTrace.is_ood || decisionTrace.prompt_injection_flag) && (
                    <div className="flex flex-wrap gap-1.5">
                      {decisionTrace.is_ood && (
                        <span className="rounded-full border border-[#B38B52]/40 bg-[#F6F1E7] px-2.5 py-0.5 text-[10px] font-semibold text-[#7D5D2E]">
                          Outside Core 4 Domains · Needs Officer Review
                        </span>
                      )}
                      {decisionTrace.prompt_injection_flag && (
                        <span className="rounded-full border border-[#B94B47]/40 bg-[#FCF3F2] px-2.5 py-0.5 text-[10px] font-semibold text-[#B94B47]">
                          Prompt Manipulation Guard Triggered
                        </span>
                      )}
                    </div>
                  )}

                  {decisionTrace.priority_reasons.length > 0 ? (
                    <div className="flex flex-wrap gap-1">
                      {decisionTrace.priority_reasons.map((r) => (
                        <span
                          key={r}
                          title={r}
                          className="rounded border border-[#EAE6DE] bg-[#F8F7F3] px-2 py-0.5 text-[10.5px] text-[#17283E]"
                        >
                          {formatPriorityReason(r)}
                        </span>
                      ))}
                    </div>
                  ) : (
                    <p className="text-[11px] text-[#697586]">
                      No automated priority factor tags recorded yet.
                    </p>
                  )}

                  <div
                    className={`grid gap-2 text-[11px] ${
                      detail.evidence.length > 0 || decisionTrace.evidence_sha256
                        ? 'grid-cols-2'
                        : 'grid-cols-1'
                    }`}
                  >
                    <div className="rounded-lg border border-[#EAE6DE] bg-[#F8F7F3] px-2.5 py-1.5">
                      <span className="block font-mono text-[9.5px] uppercase text-[#697586]">
                        Syndicate / Pattern Cluster
                      </span>
                      <span className="font-mono text-[11px] font-medium text-[#17283E]">
                        {decisionTrace.syndicate_cluster_id || 'Not linked to syndicate'}
                      </span>
                    </div>
                    {(detail.evidence.length > 0 || decisionTrace.evidence_sha256) && (
                      <div className="rounded-lg border border-[#EAE6DE] bg-[#F8F7F3] px-2.5 py-1.5">
                        <span className="block font-mono text-[9.5px] uppercase text-[#697586]">
                          Evidence Integrity SHA-256
                        </span>
                        <span
                          title={decisionTrace.evidence_sha256 || undefined}
                          className="font-mono text-[11px] font-medium text-[#17283E]"
                        >
                          {decisionTrace.evidence_sha256
                            ? `${decisionTrace.evidence_sha256.slice(0, 12)}...`
                            : 'Pending hash'}
                        </span>
                      </div>
                    )}
                  </div>
                </section>
              )}

              <section className="rounded-xl border border-[#E8E4DC] bg-[#F6F1E7]/65 p-4">
                <h3 className="font-mono text-[10px] font-semibold uppercase tracking-[0.12em] text-[#17283E]">
                  Authorized Triage Action
                </h3>
                {principal.is_read_only || !principal.can_mutate ? (
                  <p className="mt-2 text-xs text-[#697586]">
                    Read-only role ({principal.profile_label}). Triage mutations are disabled.
                  </p>
                ) : (
                  <form onSubmit={handleSubmitAction} className="mt-3 space-y-3">
                    <div className="grid grid-cols-2 gap-2 sm:grid-cols-3">
                      {(
                        [
                          { id: 'acknowledge_review' as const, label: 'Acknowledge Review' },
                          ...(canAssignAdmin
                            ? [{ id: 'assign_admin' as const, label: 'Assign Admin' }]
                            : []),
                          { id: 'update_status' as const, label: 'Update Status' },
                          { id: 'reassign_department' as const, label: 'Reassign Department' },
                          { id: 'override_priority' as const, label: 'Override Priority' },
                          { id: 'record_note' as const, label: 'Record Note' },
                        ]
                      ).map((opt) => (
                        <button
                          key={opt.id}
                          type="button"
                          onClick={() => setActionType(opt.id)}
                          className={`rounded-lg border px-2.5 py-1.5 text-center text-xs font-medium transition-colors ${
                            actionType === opt.id
                              ? 'border-[#17283E] bg-[#17283E] text-white'
                              : 'border-[#E8E4DC] bg-white text-[#17283E] hover:bg-[#EAE6DE]/50'
                          }`}
                        >
                          {opt.label}
                        </button>
                      ))}
                    </div>

                    {canAssignAdmin && actionType === 'assign_admin' && (
                      <div className="space-y-2.5">
                        <div>
                          <label className="block text-[11px] font-medium text-[#17283E]">
                            Assign to Grievance Admin / Officer
                          </label>
                          <select
                            aria-label="Assign to grievance admin"
                            value={assignedOfficer}
                            onChange={(e) => {
                              const val = e.target.value;
                              setAssignedOfficer(val);
                              const match = assignableOpts?.admins.find(
                                (a) => a.identifier === val,
                              );
                              if (match?.department_code && !assignedDepartment) {
                                setAssignedDepartment(match.department_code);
                              }
                            }}
                            className="mt-1 w-full rounded-lg border border-[#E8E4DC] bg-white px-2.5 py-2 text-xs text-[#17283E]"
                          >
                            <option value="">Unassigned (clear current assignment)</option>
                            {(assignableOpts?.admins ?? []).map((a) => (
                              <option key={a.identifier} value={a.identifier}>
                                {a.is_domain_match ? '★ ' : ''}
                                {a.display_name} — {a.role}
                                {a.source === 'supabase_auth'
                                  ? ' · Live Account'
                                  : a.source === 'cipher_officers'
                                  ? ' · Officer'
                                  : ' · Domain Queue'}
                                {a.department_code ? ` (${a.department_code})` : ''}
                              </option>
                            ))}
                          </select>
                        </div>

                        {assignableOpts && assignableOpts.departments.length > 0 && (
                          <div>
                            <label className="block text-[11px] font-medium text-[#17283E]">
                              Department (optional)
                            </label>
                            <select
                              aria-label="Assign department"
                              value={assignedDepartment}
                              onChange={(e) => setAssignedDepartment(e.target.value)}
                              className="mt-1 w-full rounded-lg border border-[#E8E4DC] bg-white px-2.5 py-2 text-xs text-[#17283E]"
                            >
                              <option value="">No department selected</option>
                              {assignableOpts.departments.map((d) => (
                                <option key={d.value} value={d.value}>
                                  {d.label} ({d.value})
                                </option>
                              ))}
                            </select>
                          </div>
                        )}

                        {assignableOpts?.note && (
                          <p className="rounded-lg border border-[#E8E4DC] bg-white px-2.5 py-1.5 text-[10.5px] text-[#697586]">
                            {assignableOpts.note}
                          </p>
                        )}
                      </div>
                    )}

                    {actionType === 'update_status' && (
                      <div>
                        <label className="block text-[11px] font-medium text-[#17283E]">
                          Target Status
                        </label>
                        <select
                          value={newStatus}
                          onChange={(e) => setNewStatus(e.target.value)}
                          className="mt-1 w-full rounded-lg border border-[#E8E4DC] bg-white px-2.5 py-2 text-xs text-[#17283E]"
                        >
                          {TRANSITION_OPTIONS.map((o) => (
                            <option key={o.value} value={o.value}>
                              {o.label}
                            </option>
                          ))}
                        </select>
                      </div>
                    )}

                    {actionType === 'reassign_department' && (
                      <div>
                        <label className="block text-[11px] font-medium text-[#17283E]">
                          Assign / Transfer Department
                        </label>
                        <select
                          value={targetDepartment}
                          onChange={(e) => setTargetDepartment(e.target.value)}
                          className="mt-1 w-full rounded-lg border border-[#E8E4DC] bg-white px-2.5 py-2 text-xs text-[#17283E]"
                        >
                          {DOMAIN_OPTIONS.map((d) => (
                            <option key={d.id} value={d.id}>
                              {d.label} ({d.id})
                            </option>
                          ))}
                          {registeredDepts.map((rd) => (
                            <option key={rd.department_id} value={rd.department_id}>
                              {rd.display_name} ({rd.department_id})
                            </option>
                          ))}
                        </select>
                      </div>
                    )}

                    {actionType === 'override_priority' && (
                      <div>
                        <label className="block text-[11px] font-medium text-[#17283E]">
                          Supervisor Priority Override
                        </label>
                        <select
                          value={overridePriority}
                          onChange={(e) =>
                            setOverridePriority(e.target.value as 'P1' | 'P2' | 'P3' | 'P4')
                          }
                          className="mt-1 w-full rounded-lg border border-[#E8E4DC] bg-white px-2.5 py-2 text-xs text-[#17283E]"
                        >
                          <option value="P1">Critical (P1) — Immediate Escalation</option>
                          <option value="P2">High (P2) — Expedited Action</option>
                          <option value="P3">Standard (P3) — Normal Queue</option>
                          <option value="P4">Low (P4) — Routine Handling</option>
                        </select>
                      </div>
                    )}

                    <div>
                      <label className="block text-[11px] font-medium text-[#17283E]">
                        Audit Reason / Note
                      </label>
                      <textarea
                        rows={2}
                        value={reason}
                        onChange={(e) => setReason(e.target.value)}
                        placeholder="Describe your triage decision or note..."
                        className="mt-1 w-full rounded-lg border border-[#E8E4DC] bg-white px-3 py-2 text-xs text-[#17283E]"
                      />
                    </div>

                    {actionError && (
                      <p className="rounded-lg border border-[#B94B47]/30 bg-[#FCF3F2] px-3 py-2 text-xs text-[#B94B47]">
                        {actionError}
                      </p>
                    )}
                    {actionMessage && (
                      <p className="flex items-center gap-1.5 rounded-lg border border-[#287B69]/30 bg-[#EDF6F4] px-3 py-2 text-xs text-[#287B69]">
                        <CheckCircle2 className="h-3.5 w-3.5 shrink-0" />
                        {actionMessage}
                      </p>
                    )}

                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <button
                        type="submit"
                        disabled={submitting}
                        className="rounded-xl bg-[#17283E] px-4 py-2 text-xs font-semibold text-white hover:bg-[#1F3552] disabled:opacity-60"
                      >
                        {submitting ? 'Persisting...' : 'Submit Action (Audited)'}
                      </button>
                      {!canAssignAdmin && (
                        <span className="text-[10px] text-[#697586]">
                          Assignment: District Admin only
                        </span>
                      )}
                    </div>
                  </form>
                )}
              </section>

              <section className="rounded-xl border border-[#E8E4DC] bg-white p-4">
                <h3 className="flex items-center gap-1.5 font-mono text-[10px] font-semibold uppercase tracking-[0.12em] text-[#697586]">
                  <History className="h-3.5 w-3.5 text-[#B38B52]" />
                  Recent Audit Events ({detail.recent_audit.length})
                </h3>
                {detail.recent_audit.length === 0 ? (
                  <p className="mt-2 text-xs text-[#697586]">No audit events recorded yet.</p>
                ) : (
                  <ul className="mt-2 space-y-1.5 text-xs">
                    {detail.recent_audit.slice(0, 6).map((a) => (
                      <li
                        key={a.id}
                        className="rounded-lg border border-[#EAE6DE] bg-[#F8F7F3] px-3 py-2"
                      >
                        <div className="flex items-center justify-between gap-2">
                          <span className="text-[11px] font-semibold text-[#17283E]">
                            {formatAuditEventLabel(a.event_type)}
                          </span>
                          <span className="font-mono text-[10px] text-[#697586]">
                            {a.created_at && !Number.isNaN(new Date(a.created_at).getTime())
                              ? new Date(a.created_at).toLocaleString()
                              : a.timestamp_status === 'INVALID'
                                ? 'Invalid timestamp'
                                : 'Timestamp unavailable'}
                          </span>
                        </div>
                        {a.actor_ref && (
                          <p
                            title={a.actor_ref}
                            className="mt-0.5 text-[10px] text-[#697586]"
                          >
                            By {formatActorLabel(a.actor_ref)}
                          </p>
                        )}
                      </li>
                    ))}
                  </ul>
                )}
              </section>
            </>
              );
            })()
          ) : null}
        </div>
      </div>
    </div>
  );
};
