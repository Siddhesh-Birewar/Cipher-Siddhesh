import React, { useCallback, useEffect, useMemo, useState } from 'react';
import {
  AlertTriangle,
  Building2,
  ChevronDown,
  ChevronUp,
  FileUp,
  Plus,
  Power,
  Shield,
  X,
} from 'lucide-react';
import {
  AdminApiError,
  addDepartmentSops,
  getDepartments,
  getGovernanceFlags,
  onboardDepartment,
  updateGovernanceFlag,
} from './adminApi';
import type { AdminPrincipal, DepartmentRegistryItem, GovernanceFlagItem } from './adminTypes';

export interface AdminGovernancePanelProps {
  token: string;
  principal: AdminPrincipal;
  onClose?: () => void;
  onSignOut?: () => void;
}

interface FlagMetadata {
  title: string;
  impact: string;
}

const FLAG_CATALOG: Record<string, FlagMetadata> = {
  global_ai_nodes: {
    title: 'Master AI Pause (All Assistants)',
    impact:
      'Pauses all AI extractors, priority scorers, and drafting assistants system-wide; switches every workflow to rule-based mode.',
  },
  intake_llm_extractor: {
    title: 'Complaint Reader & Auto-Fill',
    impact:
      'When paused, citizen submissions are recorded verbatim using deterministic capture without AI field extraction.',
  },
  cybercrime_completion_llm: {
    title: 'Cybercrime Case Helper',
    impact:
      'When paused, Cybercrime follow-up questions rely strictly on deterministic readiness checklists without AI phrasing.',
  },
  tier2_priority_tagger: {
    title: 'AI Urgency & Priority Scorer',
    impact:
      'When paused, triage scores rely purely on deterministic Tier 1 safety overrides and structured rubric rules.',
  },
  sop_rag_advisor: {
    title: 'Case Memory & SOP Advisor',
    impact:
      'When paused, automated precedent and department SOP suggestions are skipped while manual officer triage continues.',
  },
  notice_drafter: {
    title: 'Citizen Notice Drafter',
    impact:
      'When paused, automated notice and response draft suggestions are disabled; officers compose communications manually.',
  },
};

const CLEARANCE_OPTIONS = [
  { value: 'STANDARD', label: 'Standard (General Grievance Desk)' },
  { value: 'RESTRICTED_WOMEN_SAFETY', label: 'Sensitive — Women Safety Clearance' },
  { value: 'RESTRICTED_CHILD_SAFETY', label: 'Restricted — Child Safety Clearance' },
  { value: 'RESTRICTED_HIGH_SENSITIVITY', label: 'Restricted — High Sensitivity' },
] as const;

const CLEARANCE_LABELS: Record<string, string> = {
  STANDARD: 'Standard',
  RESTRICTED_WOMEN_SAFETY: 'Sensitive (Women Safety)',
  RESTRICTED_CHILD_SAFETY: 'Restricted (Child Safety)',
  RESTRICTED_HIGH_SENSITIVITY: 'Restricted (High Sensitivity)',
};

function toShortCode(name: string): string {
  return name
    .trim()
    .toUpperCase()
    .replace(/[^A-Z0-9]+/g, '_')
    .replace(/^_+|_+$/g, '')
    .slice(0, 64);
}

function formatFallbackMode(mode: string): string {
  const norm = (mode || 'DETERMINISTIC').trim().toUpperCase();
  if (norm === 'DETERMINISTIC') return 'Safe Fallback: Manual / Rule-Based Mode';
  if (norm === 'HUMAN_REVIEW') return 'Safe Fallback: Route to Human Review';
  if (norm === 'BLOCK') return 'Safe Fallback: Pause & Hold for Officer';
  return `Safe Fallback: ${norm.replace(/_/g, ' ')}`;
}

export const AdminGovernancePanel: React.FC<AdminGovernancePanelProps> = ({
  token,
  principal,
  onClose,
  onSignOut,
}) => {
  const isDistrictAdmin = principal.role === 'admin' || principal.role === 'district_admin';

  const [activeTab, setActiveTab] = useState<'controls' | 'departments'>('controls');
  const [flags, setFlags] = useState<GovernanceFlagItem[]>([]);
  const [departments, setDepartments] = useState<DepartmentRegistryItem[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [sessionExpiredError, setSessionExpiredError] = useState(false);

  const [flagReasons, setFlagReasons] = useState<Record<string, string>>({});
  const [togglingNode, setTogglingNode] = useState<string | null>(null);
  const [pendingMasterConfirm, setPendingMasterConfirm] = useState(false);
  const [flagMessage, setFlagMessage] = useState<string | null>(null);

  // Plain-English department onboarding form state
  const [deptName, setDeptName] = useState('');
  const [shortCode, setShortCode] = useState('');
  const [shortCodeEdited, setShortCodeEdited] = useState(false);
  const [clearanceLevel, setClearanceLevel] = useState<string>('STANDARD');
  const [slaHours, setSlaHours] = useState<number>(48);
  const [sopFiles, setSopFiles] = useState<File[]>([]);
  const [showRawJson, setShowRawJson] = useState(false);
  const [rawJsonOverride, setRawJsonOverride] = useState<string | null>(null);

  const [onboarding, setOnboarding] = useState(false);
  const [onboardResult, setOnboardResult] = useState<string | null>(null);
  const [addingSopDept, setAddingSopDept] = useState<string | null>(null);

  const generatedPayloadJson = useMemo(() => {
    const code = shortCode.trim() || toShortCode(deptName);
    return JSON.stringify(
      {
        department_id: code || 'NEW_DEPARTMENT',
        display_name: deptName.trim() || 'New Department',
        clearance_level: clearanceLevel,
        intake_fields: ['incident_description', 'incident_location', 'incident_date'],
        tier1_hard_overrides:
          clearanceLevel === 'STANDARD' ? [] : ['IMMEDIATE_PHYSICAL_DANGER'],
        default_sla_hours: Number.isFinite(slaHours) && slaHours >= 1 ? slaHours : 48,
        roles:
          clearanceLevel === 'STANDARD'
            ? ['district_admin', 'supervisor', 'intake_officer']
            : ['district_admin', 'restricted_specialist'],
      },
      null,
      2,
    );
  }, [deptName, shortCode, clearanceLevel, slaHours]);

  const effectiveConfigJson = rawJsonOverride ?? generatedPayloadJson;

  const loadGovernance = useCallback(
    (signal?: AbortSignal) => {
      setLoading(true);
      setError(null);
      setSessionExpiredError(false);
      Promise.all([getGovernanceFlags(token, signal), getDepartments(token, signal)])
        .then(([fRes, dRes]) => {
          if (signal?.aborted) return;
          setFlags(fRes.flags);
          setDepartments(dRes.departments);
        })
        .catch((err) => {
          if (signal?.aborted) return;
          if (err instanceof AdminApiError && err.status === 401) {
            setSessionExpiredError(true);
            setError('Session expired — please sign in again.');
          } else {
            setError(
              err instanceof AdminApiError
                ? `${err.message} (HTTP ${err.status})`
                : 'Failed to load governance controls.',
            );
          }
        })
        .finally(() => {
          if (!signal?.aborted) setLoading(false);
        });
    },
    [token],
  );

  useEffect(() => {
    const controller = new AbortController();
    loadGovernance(controller.signal);
    return () => controller.abort();
  }, [loadGovernance]);

  async function executeFlagToggle(flag: GovernanceFlagItem) {
    const reason = (flagReasons[flag.node_name] || '').trim();
    if (reason.length < 3) {
      const label = FLAG_CATALOG[flag.node_name]?.title || flag.node_name;
      setError(`Please enter a short audit reason (at least 3 characters) before updating "${label}".`);
      return;
    }
    setPendingMasterConfirm(false);
    setTogglingNode(flag.node_name);
    setError(null);
    setFlagMessage(null);
    try {
      const updated = await updateGovernanceFlag(
        token,
        flag.node_name,
        !flag.is_enabled,
        reason,
        flag.fallback_mode,
      );
      setFlags((prev) => prev.map((f) => (f.node_name === updated.node_name ? updated : f)));
      setFlagReasons((prev) => ({ ...prev, [flag.node_name]: '' }));
      const label = FLAG_CATALOG[updated.node_name]?.title || updated.node_name;
      setFlagMessage(
        `${label} is now ${updated.is_enabled ? 'ACTIVE' : 'PAUSED'} (${formatFallbackMode(updated.fallback_mode)}).`,
      );
    } catch (err) {
      if (err instanceof AdminApiError && err.status === 401) {
        setSessionExpiredError(true);
        setError('Session expired — please sign in again.');
      } else {
        setError(err instanceof AdminApiError ? err.message : 'Unable to update AI safety setting.');
      }
    } finally {
      setTogglingNode(null);
    }
  }

  function handleToggleClick(flag: GovernanceFlagItem) {
    if (flag.node_name === 'global_ai_nodes' && flag.is_enabled) {
      const reason = (flagReasons[flag.node_name] || '').trim();
      if (reason.length < 3) {
        setError(
          'Please enter a short audit reason (at least 3 characters) before pausing all AI assistants.',
        );
        return;
      }
      setError(null);
      setPendingMasterConfirm(true);
      return;
    }
    void executeFlagToggle(flag);
  }

  async function handleOnboardSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!rawJsonOverride) {
      if (deptName.trim().length < 2) {
        setError('Please enter a Department Name (at least 2 characters).');
        return;
      }
      if ((shortCode.trim() || toShortCode(deptName)).length < 2) {
        setError('Please enter a valid Short Code (at least 2 alphanumeric characters).');
        return;
      }
    }
    setOnboarding(true);
    setError(null);
    setOnboardResult(null);
    try {
      const created = await onboardDepartment(
        token,
        effectiveConfigJson,
        sopFiles.length > 0 ? sopFiles : null,
      );
      setOnboardResult(
        `Registered "${created.display_name}" (${created.department_id}) · ${
          CLEARANCE_LABELS[created.clearance_level] || created.clearance_level
        } · ${created.sop_doc_ids.length} SOP rulebook reference(s) indexed.`,
      );
      setDeptName('');
      setShortCode('');
      setShortCodeEdited(false);
      setClearanceLevel('STANDARD');
      setSlaHours(48);
      setSopFiles([]);
      setRawJsonOverride(null);
      loadGovernance();
    } catch (err) {
      if (err instanceof AdminApiError && err.status === 401) {
        setSessionExpiredError(true);
        setError('Session expired — please sign in again.');
      } else {
        setError(err instanceof AdminApiError ? err.message : 'Department onboarding failed.');
      }
    } finally {
      setOnboarding(false);
    }
  }

  async function handleAddAdditionalSops(departmentId: string, files: FileList | null) {
    if (!files || files.length === 0) return;
    const selected = Array.from(files);
    setAddingSopDept(departmentId);
    setError(null);
    setOnboardResult(null);
    try {
      const updated = await addDepartmentSops(token, departmentId, selected);
      setOnboardResult(
        `Attached ${selected.length} additional SOP rulebook(s) to ${updated.display_name} (${updated.sop_doc_ids.length} total SOP docs).`,
      );
      loadGovernance();
    } catch (err) {
      if (err instanceof AdminApiError && err.status === 401) {
        setSessionExpiredError(true);
        setError('Session expired — please sign in again.');
      } else {
        setError(err instanceof AdminApiError ? err.message : 'Failed to attach SOP PDF(s).');
      }
    } finally {
      setAddingSopDept(null);
    }
  }

  return (
    <section
      aria-label="Governance Controls and Department Management"
      className="rounded-xl border border-[#E8E4DC] bg-white p-5 shadow-sm space-y-4"
    >
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#E8E4DC] pb-3">
        <div className="flex items-center gap-2.5">
          <Shield className="h-4 w-4 text-[#B38B52]" />
          <div>
            <h2 className="font-brand text-sm font-bold text-[#17283E]">
              System Governance & Department Onboarding
            </h2>
            <p className="text-[11px] text-[#697586]">
              Manage AI assistant safety switches and register new departments with SOP rulebooks.
            </p>
          </div>
        </div>

        <div className="flex items-center gap-2">
          <div className="inline-flex rounded-lg border border-[#E8E4DC] bg-[#F8F7F3] p-0.5 text-xs">
            <button
              type="button"
              onClick={() => setActiveTab('controls')}
              className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 font-medium transition ${
                activeTab === 'controls'
                  ? 'bg-[#17283E] text-white shadow-xs'
                  : 'text-[#17283E] hover:bg-white'
              }`}
            >
              <Power className="h-3.5 w-3.5" />
              AI Safety & Controls
            </button>
            <button
              type="button"
              onClick={() => setActiveTab('departments')}
              className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 font-medium transition ${
                activeTab === 'departments'
                  ? 'bg-[#17283E] text-white shadow-xs'
                  : 'text-[#17283E] hover:bg-white'
              }`}
            >
              <Building2 className="h-3.5 w-3.5" />
              Departments & SOPs
            </button>
          </div>

          {onClose && (
            <button
              type="button"
              onClick={onClose}
              aria-label="Close governance panel"
              className="rounded-lg p-1.5 text-[#697586] hover:bg-[#EAE6DE]/60 hover:text-[#17283E]"
            >
              <X className="h-4 w-4" />
            </button>
          )}
        </div>
      </div>

      {sessionExpiredError ? (
        <div className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-[#B94B47]/40 bg-[#FCF3F2] px-4 py-3 text-xs text-[#B94B47]">
          <span className="font-medium">Session expired — please sign in again.</span>
          {onSignOut && (
            <button
              type="button"
              onClick={onSignOut}
              className="rounded-lg bg-[#B94B47] px-3 py-1 text-[11px] font-semibold text-white hover:bg-[#9C3B37]"
            >
              Sign In Again
            </button>
          )}
        </div>
      ) : (
        error && (
          <div className="rounded-lg border border-[#B94B47]/30 bg-[#FCF3F2] px-3 py-2 text-xs text-[#B94B47]">
            {error}
          </div>
        )
      )}

      {flagMessage && (
        <div className="rounded-lg border border-[#287B69]/30 bg-[#EDF6F4] px-3 py-2 text-xs text-[#287B69]">
          {flagMessage}
        </div>
      )}

      {onboardResult && (
        <div className="rounded-lg border border-[#287B69]/30 bg-[#EDF6F4] px-3 py-2 text-xs text-[#287B69]">
          {onboardResult}
        </div>
      )}

      {/* TAB 1: AI SAFETY & CONTROLS */}
      {activeTab === 'controls' && (
        <div className="space-y-3 rounded-xl border border-[#EAE6DE] bg-[#F8F7F3] p-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h3 className="flex items-center gap-1.5 font-mono text-[10px] font-semibold uppercase tracking-[0.12em] text-[#17283E]">
              <Power className="h-3.5 w-3.5 text-[#B38B52]" />
              AI Assistant Safety Switches ({flags.length})
            </h3>
            {!isDistrictAdmin && (
              <span className="font-mono text-[10px] text-[#697586]">
                View Only — District Administrator approval required to pause or resume AI nodes
              </span>
            )}
          </div>

          {pendingMasterConfirm && (
            <div className="rounded-xl border border-[#B94B47]/45 bg-[#FCF3F2] p-3.5 text-xs space-y-2.5">
              <div className="flex items-start gap-2 text-[#B94B47]">
                <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
                <div>
                  <p className="font-semibold">
                    Confirm Master AI Pause (All Assistants)?
                  </p>
                  <p className="mt-0.5 text-[#536170]">
                    This immediately pauses every AI extractor, priority scorer, and drafting helper
                    across CIPHER. Citizens can still submit complaints via safe rule-based intake.
                  </p>
                </div>
              </div>
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={() => {
                    const masterFlag = flags.find((f) => f.node_name === 'global_ai_nodes');
                    if (masterFlag) void executeFlagToggle(masterFlag);
                  }}
                  className="rounded-lg bg-[#B94B47] px-3 py-1.5 text-[11px] font-semibold text-white hover:bg-[#9C3B37]"
                >
                  Confirm Pause All AI
                </button>
                <button
                  type="button"
                  onClick={() => setPendingMasterConfirm(false)}
                  className="rounded-lg border border-[#E8E4DC] bg-white px-3 py-1.5 text-[11px] font-medium text-[#17283E] hover:bg-[#F8F7F3]"
                >
                  Cancel
                </button>
              </div>
            </div>
          )}

          {sessionExpiredError ? null : loading && flags.length === 0 ? (
            <p className="text-xs text-[#697586]">Loading AI safety controls...</p>
          ) : flags.length === 0 ? (
            <p className="text-xs text-[#697586]">No AI safety controls are configured.</p>
          ) : (
            <div className="grid gap-3 md:grid-cols-2">
              {flags.map((flag) => {
                const meta = FLAG_CATALOG[flag.node_name];
                const title =
                  meta?.title || flag.node_name.replace(/_/g, ' ').replace(/\b\w/g, (c) => c.toUpperCase());
                const impact =
                  meta?.impact || 'Controls automated AI processing for this pipeline component.';
                const isMaster = flag.node_name === 'global_ai_nodes';
                return (
                  <div
                    key={flag.node_name}
                    className={`rounded-lg border bg-white p-3.5 space-y-2 ${
                      isMaster ? 'border-[#B38B52]/60 md:col-span-2' : 'border-[#E8E4DC]'
                    }`}
                  >
                    <div className="flex items-start justify-between gap-2">
                      <div className="min-w-0 space-y-0.5">
                        <p className="text-xs font-semibold text-[#17283E]">{title}</p>
                        <p className="text-[11px] leading-snug text-[#536170]">{impact}</p>
                        <p className="pt-0.5 font-mono text-[10px] text-[#697586]">
                          {formatFallbackMode(flag.fallback_mode)} · Technical ID: {flag.node_name}
                        </p>
                      </div>
                      <span
                        className={`shrink-0 rounded-full px-2.5 py-0.5 font-mono text-[10px] font-semibold ${
                          flag.is_enabled
                            ? 'bg-[#EDF6F4] text-[#287B69]'
                            : 'bg-[#FCF3F2] text-[#B94B47]'
                        }`}
                      >
                        {flag.is_enabled ? 'ACTIVE' : 'PAUSED'}
                      </span>
                    </div>

                    {isDistrictAdmin && (
                      <div className="flex items-center gap-2 pt-1">
                        <input
                          type="text"
                          value={flagReasons[flag.node_name] || ''}
                          onChange={(e) =>
                            setFlagReasons((prev) => ({
                              ...prev,
                              [flag.node_name]: e.target.value,
                            }))
                          }
                          placeholder="Reason for audit log (required)..."
                          className="min-w-0 flex-1 rounded-lg border border-[#E8E4DC] bg-[#F8F7F3] px-2.5 py-1.5 text-xs text-[#17283E]"
                        />
                        <button
                          type="button"
                          disabled={togglingNode === flag.node_name}
                          onClick={() => handleToggleClick(flag)}
                          className={`shrink-0 rounded-lg px-3 py-1.5 text-[11px] font-semibold text-white transition disabled:opacity-60 ${
                            flag.is_enabled
                              ? 'bg-[#B94B47] hover:bg-[#9C3B37]'
                              : 'bg-[#287B69] hover:bg-[#1F6354]'
                          }`}
                        >
                          {togglingNode === flag.node_name
                            ? 'Saving...'
                            : flag.is_enabled
                            ? 'Pause'
                            : 'Resume'}
                        </button>
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          )}
        </div>
      )}

      {/* TAB 2: DEPARTMENTS & SOPS */}
      {activeTab === 'departments' && (
        <div className="grid gap-5 lg:grid-cols-2">
          {/* Existing Registered Departments */}
          <div className="space-y-3 rounded-xl border border-[#EAE6DE] bg-[#F8F7F3] p-4">
            <h3 className="flex items-center gap-1.5 font-mono text-[10px] font-semibold uppercase tracking-[0.12em] text-[#17283E]">
              <Building2 className="h-3.5 w-3.5 text-[#B38B52]" />
              Registered Departments ({departments.length})
            </h3>

            {departments.length === 0 ? (
              <p className="rounded-lg border border-dashed border-[#E8E4DC] bg-white py-6 text-center text-xs text-[#697586]">
                No custom departments onboarded yet. Use the registration form to add one.
              </p>
            ) : (
              <div className="space-y-2 max-h-96 overflow-y-auto pr-1">
                {departments.map((dept) => {
                  const sla = Number(dept.config_json?.default_sla_hours) || null;
                  return (
                    <div
                      key={dept.department_id}
                      className="rounded-lg border border-[#E8E4DC] bg-white p-3 text-xs space-y-2"
                    >
                      <div className="flex items-start justify-between gap-2">
                        <div className="min-w-0">
                          <p className="truncate font-semibold text-[#17283E]">
                            {dept.display_name}
                          </p>
                          <p className="font-mono text-[10px] text-[#697586]">
                            Code: {dept.department_id}
                            {sla ? ` · SLA: ${sla}h` : ''}
                          </p>
                        </div>
                        <span className="shrink-0 rounded-full border border-[#E8E4DC] bg-[#F6F1E7] px-2 py-0.5 font-mono text-[10px] font-medium text-[#7D5D2E]">
                          {CLEARANCE_LABELS[dept.clearance_level] || dept.clearance_level}
                        </span>
                      </div>

                      <div className="flex flex-wrap items-center justify-between gap-2 pt-1 border-t border-[#EAE6DE]/60">
                        <span className="font-mono text-[10px] text-[#697586]">
                          SOP Rulebooks: <strong className="text-[#17283E]">{dept.sop_doc_ids.length}</strong>
                          {dept.sop_chunk_count > 0 ? ` (${dept.sop_chunk_count} indexed sections)` : ''}
                        </span>
                        {isDistrictAdmin && (
                          <label className="inline-flex cursor-pointer items-center gap-1 rounded-md border border-[#E8E4DC] bg-[#F8F7F3] px-2.5 py-1 text-[11px] font-medium text-[#17283E] hover:bg-[#EAE6DE]/50">
                            <Plus className="h-3 w-3 text-[#B38B52]" />
                            {addingSopDept === dept.department_id ? 'Uploading...' : 'Add Additional SOP'}
                            <input
                              type="file"
                              accept="application/pdf,.pdf"
                              multiple
                              disabled={addingSopDept === dept.department_id}
                              onChange={(e) => {
                                void handleAddAdditionalSops(dept.department_id, e.target.files);
                                e.target.value = '';
                              }}
                              className="hidden"
                            />
                          </label>
                        )}
                      </div>
                    </div>
                  );
                })}
              </div>
            )}
          </div>

          {/* Plain-English Registration Form */}
          <div className="space-y-3 rounded-xl border border-[#EAE6DE] bg-[#F8F7F3] p-4">
            <h3 className="font-mono text-[10px] font-semibold uppercase tracking-[0.12em] text-[#17283E]">
              Register New Department & SOP Rulebooks
            </h3>

            {isDistrictAdmin ? (
              <form onSubmit={handleOnboardSubmit} className="space-y-3">
                <div className="grid gap-3 sm:grid-cols-2">
                  <div>
                    <label className="block text-[11px] font-medium text-[#17283E]">
                      Department Name
                    </label>
                    <input
                      type="text"
                      value={deptName}
                      onChange={(e) => {
                        const nextName = e.target.value;
                        setDeptName(nextName);
                        if (!shortCodeEdited) {
                          setShortCode(toShortCode(nextName));
                        }
                        setRawJsonOverride(null);
                      }}
                      placeholder="e.g., Senior Citizen Protection Desk"
                      className="mt-1 w-full rounded-lg border border-[#E8E4DC] bg-white px-2.5 py-1.5 text-xs text-[#17283E]"
                    />
                  </div>
                  <div>
                    <label className="block text-[11px] font-medium text-[#17283E]">
                      Short Code (UPPER_SNAKE_CASE)
                    </label>
                    <input
                      type="text"
                      value={shortCode}
                      onChange={(e) => {
                        setShortCodeEdited(true);
                        setShortCode(toShortCode(e.target.value));
                        setRawJsonOverride(null);
                      }}
                      placeholder="SENIOR_CITIZEN_SAFETY"
                      className="mt-1 w-full rounded-lg border border-[#E8E4DC] bg-white px-2.5 py-1.5 font-mono text-xs text-[#17283E]"
                    />
                  </div>
                </div>

                <div className="grid gap-3 sm:grid-cols-2">
                  <div>
                    <label className="block text-[11px] font-medium text-[#17283E]">
                      Security Clearance
                    </label>
                    <select
                      value={clearanceLevel}
                      onChange={(e) => {
                        setClearanceLevel(e.target.value);
                        setRawJsonOverride(null);
                      }}
                      className="mt-1 w-full rounded-lg border border-[#E8E4DC] bg-white px-2.5 py-1.5 text-xs text-[#17283E]"
                    >
                      {CLEARANCE_OPTIONS.map((opt) => (
                        <option key={opt.value} value={opt.value}>
                          {opt.label}
                        </option>
                      ))}
                    </select>
                  </div>
                  <div>
                    <label className="block text-[11px] font-medium text-[#17283E]">
                      Response Deadline / SLA (hours)
                    </label>
                    <input
                      type="number"
                      min={1}
                      max={8760}
                      value={slaHours}
                      onChange={(e) => {
                        setSlaHours(Number(e.target.value) || 48);
                        setRawJsonOverride(null);
                      }}
                      className="mt-1 w-full rounded-lg border border-[#E8E4DC] bg-white px-2.5 py-1.5 text-xs text-[#17283E]"
                    />
                  </div>
                </div>

                <div>
                  <label className="block text-[11px] font-medium text-[#17283E]">
                    Department SOP Rulebooks (PDF — multiple allowed)
                  </label>
                  <div className="mt-1 flex flex-wrap items-center gap-2">
                    <label className="inline-flex cursor-pointer items-center gap-1.5 rounded-lg border border-[#E8E4DC] bg-white px-3 py-1.5 text-xs text-[#17283E] hover:bg-[#EAE6DE]/40">
                      <FileUp className="h-3.5 w-3.5 text-[#B38B52]" />
                      <span>
                        {sopFiles.length > 0
                          ? `${sopFiles.length} PDF file(s) selected`
                          : 'Choose SOP PDF file(s)'}
                      </span>
                      <input
                        type="file"
                        accept="application/pdf,.pdf"
                        multiple
                        onChange={(e) => setSopFiles(Array.from(e.target.files || []))}
                        className="hidden"
                      />
                    </label>
                    {sopFiles.length > 0 && (
                      <span className="truncate text-[11px] text-[#536170] max-w-[220px]">
                        {sopFiles.map((f) => f.name).join(', ')}
                      </span>
                    )}
                  </div>
                </div>

                <div>
                  <button
                    type="button"
                    onClick={() => setShowRawJson((v) => !v)}
                    className="inline-flex items-center gap-1 font-mono text-[10px] font-medium text-[#697586] hover:text-[#17283E]"
                  >
                    {showRawJson ? (
                      <ChevronUp className="h-3 w-3" />
                    ) : (
                      <ChevronDown className="h-3 w-3" />
                    )}
                    Advanced: View/Edit Raw JSON
                  </button>
                  {showRawJson && (
                    <textarea
                      rows={6}
                      value={effectiveConfigJson}
                      onChange={(e) => setRawJsonOverride(e.target.value)}
                      className="mt-1.5 w-full rounded-lg border border-[#E8E4DC] bg-white p-2.5 font-mono text-[11px] text-[#17283E]"
                    />
                  )}
                </div>

                <div className="flex justify-end">
                  <button
                    type="submit"
                    disabled={onboarding}
                    className="rounded-lg bg-[#17283E] px-4 py-2 text-xs font-semibold text-white hover:bg-[#1F3552] disabled:opacity-60"
                  >
                    {onboarding ? 'Registering...' : 'Register Department & SOPs'}
                  </button>
                </div>
              </form>
            ) : (
              <p className="text-xs text-[#697586]">
                Only District Administrators may register new modular departments.
              </p>
            )}
          </div>
        </div>
      )}
    </section>
  );
};
