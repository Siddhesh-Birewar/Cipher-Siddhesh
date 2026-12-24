import React, { useCallback, useEffect, useState } from 'react';
import {
  AlertTriangle,
  BookOpen,
  CheckCircle2,
  FileUp,
  LogOut,
  RefreshCw,
  Scale,
  Search,
  ShieldAlert,
  ShieldCheck,
} from 'lucide-react';
import { CipherLogoMark } from '../components/BrandMark';
import { SiteArchitecturalCanvas } from '../components/SiteArchitecturalCanvas';

interface AppAdminSession {
  authenticated: boolean;
  email: string;
  full_name: string;
  role: string;
  expires_at: string;
}

interface EscalationItem {
  escalation_id: string;
  grievance_id: string | null;
  execution_id: string | null;
  originating_agent: string;
  stage: string;
  error_category: string;
  reason_code: string;
  confidence_value: number | null;
  confidence_source: string | null;
  attempted_tool: string | null;
  sanitized_error: string | null;
  checkpoint_ref: string | null;
  retryable: boolean;
  status: string;
  admin_question: string | null;
  admin_response: string | null;
  resolved_by: string | null;
  created_at: string;
}

interface PolicyDocItem {
  document_id: string;
  title: string;
  department_code: string;
  policy_domain?: string | null;
  issuing_authority?: string | null;
  publication_date?: string | null;
  effective_date?: string | null;
  source_filename: string;
  content_sha256?: string | null;
  version: string;
  page_count: number;
  chunk_count?: number;
  candidate_rule_count?: number;
  ocr_pages_count?: number;
  ocr_required_pages_count?: number;
  extraction_warnings_json?: string[];
  status: string;
  uploaded_by: string;
  created_at: string;
}

interface PolicyConflictItem {
  conflict_id: string;
  conflict_type: string;
  severity: string;
  description: string;
  title_a: string | null;
  title_b: string | null;
  resolution_status: string;
}

interface PolicyHit {
  chunk_id: string;
  title: string;
  department_code: string;
  policy_domain?: string | null;
  issuing_authority?: string | null;
  content_sha256?: string | null;
  version: string;
  page_number: number;
  section_heading?: string | null;
  chunk_kind: string;
  content: string;
  advisory_only: boolean;
  binding_authorization: boolean;
}

interface CandidateRuleItem {
  rule_id: string;
  document_title: string;
  source_filename: string;
  department_code: string;
  policy_domain?: string | null;
  issuing_authority?: string | null;
  publication_date?: string | null;
  effective_date?: string | null;
  page_number: number;
  section_ref?: string | null;
  applicability?: string | null;
  ambiguity_notes?: string | null;
  clarification_required?: boolean;
  effective_status?: string | null;
  conflict_flag?: boolean;
  source_provision: string;
  rule_summary: string;
  rego_snippet: string;
  policy_version: string;
  approval_status: string;
  approved_by: string | null;
  validation_note: string | null;
  active_version?: string | null;
  opa_policy_id?: string | null;
  activated_by?: string | null;
  activated_at?: string | null;
  runtime_verification_status?: string | null;
  runtime_verification_note?: string | null;
}

type AppAdminTab = 'escalations' | 'policy-intelligence' | 'opa-candidates';

export interface AppAdminAppProps {
  onReturnToLanding: () => void;
}

export const AppAdminApp: React.FC<AppAdminAppProps> = ({ onReturnToLanding }) => {
  const [session, setSession] = useState<AppAdminSession | null>(null);
  const [checking, setChecking] = useState(true);
  const [tab, setTab] = useState<AppAdminTab>('escalations');

  // Login form
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [loginError, setLoginError] = useState<string | null>(null);
  const [loginBusy, setLoginBusy] = useState(false);

  // Data
  const [escalations, setEscalations] = useState<EscalationItem[]>([]);
  const [docs, setDocs] = useState<PolicyDocItem[]>([]);
  const [conflicts, setConflicts] = useState<PolicyConflictItem[]>([]);
  const [candidates, setCandidates] = useState<CandidateRuleItem[]>([]);
  const [ragQuery, setRagQuery] = useState('');
  const [ragHits, setRagHits] = useState<PolicyHit[]>([]);
  const [domainFilter, setDomainFilter] = useState('');
  const [authorityFilter, setAuthorityFilter] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [versionFilter, setVersionFilter] = useState('');
  const [batchBusy, setBatchBusy] = useState(false);
  const [statusNote, setStatusNote] = useState<string | null>(null);
  const [errorNote, setErrorNote] = useState<string | null>(null);

  // PDF upload
  const [docTitle, setDocTitle] = useState('');
  const [docDept, setDocDept] = useState('ONLINE_FRAUD');
  const [docVer, setDocVer] = useState('v1.0.0');
  const [docFile, setDocFile] = useState<File | null>(null);
  const [uploading, setUploading] = useState(false);

  const loadData = useCallback(async () => {
    try {
      const qs = new URLSearchParams();
      if (domainFilter) qs.set('domain', domainFilter);
      if (authorityFilter) qs.set('authority', authorityFilter);
      if (statusFilter) qs.set('status', statusFilter);
      if (versionFilter) qs.set('version', versionFilter);
      const qStr = qs.toString() ? `?${qs.toString()}` : '';
      const [eRes, dRes, cRes, cfRes] = await Promise.all([
        fetch('/api/v1/app-admin/escalations', { credentials: 'include' }),
        fetch(`/api/v1/app-admin/policy-documents${qStr}`, { credentials: 'include' }),
        fetch(`/api/v1/app-admin/policy-rules/candidates${qStr}`, { credentials: 'include' }),
        fetch('/api/v1/app-admin/policy-conflicts', { credentials: 'include' }),
      ]);
      if (eRes.ok) setEscalations(((await eRes.json()) as { items: EscalationItem[] }).items || []);
      if (dRes.ok) setDocs(((await dRes.json()) as { items: PolicyDocItem[] }).items || []);
      if (cRes.ok) setCandidates(((await cRes.json()) as { items: CandidateRuleItem[] }).items || []);
      if (cfRes.ok) setConflicts(((await cfRes.json()) as { items: PolicyConflictItem[] }).items || []);
      setErrorNote(null);
    } catch (err) {
      setErrorNote(err instanceof Error ? err.message : 'Unable to refresh data.');
    }
  }, [authorityFilter, domainFilter, statusFilter, versionFilter]);

  const handleBatchIngest = async () => {
    setBatchBusy(true);
    setStatusNote(null);
    setErrorNote(null);
    try {
      const res = await fetch('/api/v1/app-admin/policy-documents/batch-ingest', {
        method: 'POST',
        credentials: 'include',
      });
      const body = await res.json().catch(() => ({}));
      if (!res.ok) throw new Error(body.detail || `Batch ingestion failed (${res.status})`);
      setStatusNote(
        `Batch complete: discovered=${body.total_discovered}, ingested=${body.ingested}, skipped=${body.skipped_duplicates}, failed=${body.failed}, chunks=${body.total_chunks_added}, candidates=${body.total_candidate_rules_added}, conflicts=${body.unresolved_conflicts}.`,
      );
      await loadData();
    } catch (err) {
      setErrorNote(err instanceof Error ? err.message : 'Batch ingestion failed.');
    } finally {
      setBatchBusy(false);
    }
  };

  useEffect(() => {
    let active = true;
    fetch('/api/v1/app-admin/auth/me', { credentials: 'include' })
      .then(async (r) => {
        if (!active) return;
        if (r.ok) {
          const s = (await r.json()) as AppAdminSession;
          setSession(s);
          void loadData();
        } else {
          setSession(null);
        }
      })
      .finally(() => {
        if (active) setChecking(false);
      });
    return () => {
      active = false;
    };
  }, [loadData]);

  const handleLogin = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoginBusy(true);
    setLoginError(null);
    try {
      const res = await fetch('/api/v1/app-admin/auth/login', {
        method: 'POST',
        credentials: 'include',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email, password }),
      });
      const body = await res.json().catch(() => ({}));
      if (!res.ok) throw new Error(body.detail || `Login failed (HTTP ${res.status})`);
      setPassword('');
      setSession(body as AppAdminSession);
      await loadData();
    } catch (err) {
      setLoginError(err instanceof Error ? err.message : 'Authentication failed.');
    } finally {
      setLoginBusy(false);
    }
  };

  const handleLogout = async () => {
    await fetch('/api/v1/app-admin/auth/logout', { method: 'POST', credentials: 'include' });
    setSession(null);
  };

  const handleUploadPolicy = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!docFile || !docTitle.trim()) return;
    setUploading(true);
    setStatusNote(null);
    setErrorNote(null);
    try {
      const fd = new FormData();
      fd.append('title', docTitle.trim());
      fd.append('department_code', docDept);
      fd.append('version', docVer.trim() || 'v1.0.0');
      fd.append('file', docFile);
      const res = await fetch('/api/v1/app-admin/policy-documents/ingest', {
        method: 'POST',
        credentials: 'include',
        body: fd,
      });
      const body = await res.json().catch(() => ({}));
      if (!res.ok) throw new Error(body.detail || `Upload failed (HTTP ${res.status})`);
      setStatusNote(
        `Ingested ${body.title}: ${body.guidance_chunks_indexed} advisory chunks indexed, ${body.candidate_rules_created} PENDING_APPROVAL OPA candidate rule(s) created.`,
      );
      setDocTitle('');
      setDocFile(null);
      await loadData();
    } catch (err) {
      setErrorNote(err instanceof Error ? err.message : 'Policy upload failed.');
    } finally {
      setUploading(false);
    }
  };

  const handleRetrieve = async (e: React.FormEvent) => {
    e.preventDefault();
    if (ragQuery.trim().length < 2) return;
    const res = await fetch(
      `/api/v1/app-admin/policy-intelligence/retrieve?q=${encodeURIComponent(ragQuery.trim())}`,
      { credentials: 'include' },
    );
    if (res.ok) {
      const body = (await res.json()) as { items: PolicyHit[] };
      setRagHits(body.items || []);
    }
  };

  const handleApproveRule = async (ruleId: string) => {
    setStatusNote(null);
    setErrorNote(null);
    const res = await fetch(`/api/v1/app-admin/policy-rules/${encodeURIComponent(ruleId)}/approve`, {
      method: 'POST',
      credentials: 'include',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ note: 'Approved via Overall Application Administration console' }),
    });
    const body = await res.json().catch(() => ({}));
    if (!res.ok) {
      setErrorNote(body.detail || `Approval failed (${res.status})`);
      return;
    }
    setStatusNote(`Rule ${ruleId} validated with opa check --strict and APPROVED (not yet active in OPA).`);
    await loadData();
  };

  const handleActivateRule = async (ruleId: string) => {
    setStatusNote(null);
    setErrorNote(null);
    const res = await fetch(`/api/v1/app-admin/policy-rules/${encodeURIComponent(ruleId)}/activate`, {
      method: 'POST',
      credentials: 'include',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ note: 'Activated via Overall Application Administration console' }),
    });
    const body = await res.json().catch(() => ({}));
    if (!res.ok) {
      setErrorNote(body.detail || `Activation failed (${res.status})`);
      await loadData();
      return;
    }
    setStatusNote(`Rule ${ruleId} is now ACTIVE in live OPA (${body.active_version}, verified at ${body.query_path}).`);
    await loadData();
  };

  const handleRollbackRule = async (ruleId: string) => {
    setStatusNote(null);
    setErrorNote(null);
    const res = await fetch(`/api/v1/app-admin/policy-rules/${encodeURIComponent(ruleId)}/rollback`, {
      method: 'POST',
      credentials: 'include',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ note: 'Rolled back via Overall Application Administration console' }),
    });
    const body = await res.json().catch(() => ({}));
    if (!res.ok) {
      setErrorNote(body.detail || `Rollback failed (${res.status})`);
      return;
    }
    setStatusNote(
      `Rule ${ruleId} ROLLED_BACK (removed_from_opa=${String(body.removed_from_opa)}, inactive_verified=${String(body.post_rollback_verified)}).`,
    );
    await loadData();
  };

  const handleResolveEsc = async (escId: string, newStatus: string) => {
    setStatusNote(null);
    setErrorNote(null);
    const res = await fetch(`/api/v1/app-admin/escalations/${encodeURIComponent(escId)}/resolve`, {
      method: 'POST',
      credentials: 'include',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ status: newStatus, admin_response: `Marked ${newStatus} by ${session?.email}` }),
    });
    const body = await res.json().catch(() => ({}));
    if (!res.ok) {
      setErrorNote(body.detail || `Update failed (${res.status})`);
      return;
    }
    setStatusNote(`Escalation ${escId} updated to ${newStatus} (${body.execution_action || 'audited'}).`);
    await loadData();
  };

  if (checking) {
    return (
      <div className="relative min-h-screen flex items-center justify-center text-sm text-[#536170]">
        <SiteArchitecturalCanvas mode="welcome" fixed />
        <span className="relative z-10">Checking Overall Application Administrator session…</span>
      </div>
    );
  }

  if (!session) {
    return (
      <div className="relative min-h-screen flex flex-col items-center justify-center p-6">
        <SiteArchitecturalCanvas mode="welcome" fixed />
        <div className="relative z-10 w-full max-w-md rounded-2xl border border-[#E8E4DC] bg-white p-7 shadow-sm space-y-5">
          <div className="flex items-center gap-3">
            <CipherLogoMark className="w-8 h-8" />
            <div>
              <p className="font-mono text-[10px] uppercase tracking-[0.16em] text-[#8A6836]">
                Overall Application Administrator
              </p>
              <h1 className="font-heading text-[20px] font-bold text-[#17283E]">
                CIPHER System Administration
              </h1>
            </div>
          </div>
          <p className="text-[12.5px] text-[#697586] leading-relaxed">
            Strictly reserved for explicitly provisioned <code className="font-mono">app_admin</code> accounts.
            Separate from Department Admin and Developer Observatory.
          </p>
          <form onSubmit={(e) => void handleLogin(e)} className="space-y-3">
            <div>
              <label htmlFor="aa-email" className="block font-mono text-[10.5px] uppercase text-[#697586] mb-1">
                Email
              </label>
              <input
                id="aa-email"
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                className="w-full px-3 py-2 rounded-lg border border-[#E8E4DC] text-[13px]"
                placeholder="app-admin-local@cipher.local"
              />
            </div>
            <div>
              <label htmlFor="aa-password" className="block font-mono text-[10.5px] uppercase text-[#697586] mb-1">
                Password
              </label>
              <input
                id="aa-password"
                type="password"
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                className="w-full px-3 py-2 rounded-lg border border-[#E8E4DC] text-[13px]"
              />
            </div>
            {loginError && (
              <p className="text-[12px] text-[#B94B47] bg-[#FCF3F2] border border-[#EAC9C7] rounded-lg px-3 py-2">
                {loginError}
              </p>
            )}
            <button
              type="submit"
              disabled={loginBusy}
              className="w-full py-2 rounded-lg bg-[#17283E] text-white text-[13.5px] font-medium hover:bg-[#1F3552] disabled:opacity-60"
            >
              {loginBusy ? 'Signing in…' : 'Sign In as App Admin'}
            </button>
          </form>
          <button
            type="button"
            onClick={onReturnToLanding}
            className="w-full text-center text-[12px] text-[#697586] hover:text-[#17283E]"
          >
            Return to Landing Page
          </button>
        </div>
      </div>
    );
  }

  return (
    <div className="relative min-h-screen text-[#17283E]">
      <SiteArchitecturalCanvas mode="supporting" fixed />
      <header className="relative z-10 bg-white/90 backdrop-blur-sm border-b border-[#E8E4DC] px-6 py-3.5 flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <CipherLogoMark className="w-7 h-7" />
          <div>
            <p className="font-mono text-[10px] uppercase tracking-[0.16em] text-[#8A6836]">
              Overall Application Administrator · app_admin
            </p>
            <h1 className="font-heading text-[18px] font-bold text-[#17283E]">
              System Escalations &amp; Policy Lifecycle
            </h1>
          </div>
        </div>
        <div className="flex flex-wrap items-center gap-2.5">
          <span className="font-mono text-[11px] text-[#536170]">{session.email}</span>
          <button
            type="button"
            onClick={() => void loadData()}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-[#E8E4DC] bg-white text-[12.5px] hover:bg-[#F6F1E7]"
          >
            <RefreshCw className="w-3.5 h-3.5" /> Refresh
          </button>
          <button
            type="button"
            onClick={() => void handleLogout()}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-[#17283E] text-white text-[12.5px]"
          >
            <LogOut className="w-3.5 h-3.5" /> Sign Out
          </button>
        </div>
      </header>

      <main className="relative z-10 max-w-[1320px] mx-auto p-6 space-y-5">
        <div className="flex flex-wrap gap-2 border-b border-[#E8E4DC] pb-3">
          {[
            { id: 'escalations' as const, label: `System Escalations (${escalations.length})`, icon: ShieldAlert },
            { id: 'policy-intelligence' as const, label: `Policy Intelligence RAG (${docs.length})`, icon: BookOpen },
            { id: 'opa-candidates' as const, label: `OPA Rule Candidates (${candidates.length})`, icon: Scale },
          ].map((item) => {
            const Icon = item.icon;
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => setTab(item.id)}
                className={`inline-flex items-center gap-2 px-3.5 py-2 rounded-lg text-[13px] font-medium transition-colors ${
                  tab === item.id
                    ? 'bg-[#17283E] text-white'
                    : 'bg-white border border-[#E8E4DC] text-[#394658] hover:bg-[#F6F1E7]'
                }`}
              >
                <Icon className="w-4 h-4" />
                {item.label}
              </button>
            );
          })}
        </div>

        {statusNote && (
          <div className="rounded-xl border border-[#CFE5DF] bg-[#EDF6F4] px-4 py-2.5 text-[13px] text-[#1F5E50] flex items-center gap-2">
            <CheckCircle2 className="w-4 h-4 shrink-0" /> {statusNote}
          </div>
        )}
        {errorNote && (
          <div className="rounded-xl border border-[#EAC9C7] bg-[#FCF3F2] px-4 py-2.5 text-[13px] text-[#8B2F2B] flex items-center gap-2">
            <AlertTriangle className="w-4 h-4 shrink-0" /> {errorNote}
          </div>
        )}

        {tab === 'escalations' && (
          <div className="rounded-xl border border-[#E8E4DC] bg-white overflow-x-auto">
            <table className="w-full text-left text-[12.5px] min-w-[900px]">
              <thead className="bg-[#FAF8F4] border-b border-[#E8E4DC] font-mono text-[10.5px] uppercase text-[#697586]">
                <tr>
                  <th className="px-3.5 py-2.5">Escalation / Exec</th>
                  <th className="px-3.5 py-2.5">Category &amp; Reason</th>
                  <th className="px-3.5 py-2.5">Stage / Tool</th>
                  <th className="px-3.5 py-2.5">Confidence</th>
                  <th className="px-3.5 py-2.5">Status</th>
                  <th className="px-3.5 py-2.5 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#F0ECE4]">
                {escalations.length === 0 ? (
                  <tr>
                    <td colSpan={6} className="px-4 py-8 text-center text-[#697586]">
                      No system-level orchestrator/agent/tool escalations recorded yet.
                    </td>
                  </tr>
                ) : (
                  escalations.map((esc) => (
                    <tr key={esc.escalation_id} className="align-top">
                      <td className="px-3.5 py-3 font-mono text-[11px]">
                        <div className="font-semibold text-[#17283E]">{esc.escalation_id}</div>
                        <div className="text-[#697586]">{esc.execution_id || '—'}</div>
                        {esc.grievance_id && <div className="text-[#8A6836]">{esc.grievance_id}</div>}
                      </td>
                      <td className="px-3.5 py-3 max-w-[300px]">
                        <div className="font-mono text-[11px] font-semibold text-[#B94B47]">{esc.error_category}</div>
                        <div className="font-mono text-[11px] text-[#17283E]">{esc.reason_code}</div>
                        {esc.sanitized_error && <p className="text-[11px] text-[#697586] mt-0.5">{esc.sanitized_error}</p>}
                        {esc.admin_question && <p className="text-[11.5px] text-[#17283E] mt-1">Q: {esc.admin_question}</p>}
                      </td>
                      <td className="px-3.5 py-3 font-mono text-[11px]">
                        <div>{esc.stage}</div>
                        <div className="text-[#697586]">{esc.attempted_tool || esc.originating_agent}</div>
                      </td>
                      <td className="px-3.5 py-3 font-mono text-[11px]">
                        <div>{esc.confidence_value != null ? esc.confidence_value : 'Missing'}</div>
                        <div className="text-[#697586]">{esc.confidence_source || '—'}</div>
                      </td>
                      <td className="px-3.5 py-3 font-mono text-[10.5px]">
                        <span className="px-2 py-0.5 rounded border border-[#E3DFD6] bg-[#F8F7F3]">{esc.status}</span>
                      </td>
                      <td className="px-3.5 py-3 text-right space-x-1.5 whitespace-nowrap">
                        <button
                          type="button"
                          onClick={() => void handleResolveEsc(esc.escalation_id, 'ACKNOWLEDGED')}
                          className="px-2 py-1 rounded border border-[#E3DFD6] bg-white text-[#17283E] text-[11px]"
                        >
                          Acknowledge
                        </button>
                        <button
                          type="button"
                          onClick={() => void handleResolveEsc(esc.escalation_id, 'RESOLVED')}
                          className="px-2 py-1 rounded bg-[#17283E] text-white text-[11px]"
                        >
                          Resolve
                        </button>
                        {esc.retryable && (
                          <button
                            type="button"
                            onClick={() => void handleResolveEsc(esc.escalation_id, 'RETRY_APPROVED')}
                            className="px-2 py-1 rounded border border-[#CFE5DF] bg-[#EDF6F4] text-[#1F5E50] text-[11px]"
                          >
                            Retry
                          </button>
                        )}
                        <button
                          type="button"
                          onClick={() => void handleResolveEsc(esc.escalation_id, 'TERMINATED')}
                          className="px-2 py-1 rounded border border-[#EAC9C7] text-[#8B2F2B] text-[11px]"
                        >
                          Terminate
                        </button>
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        )}

        {tab === 'policy-intelligence' && (
          <div className="space-y-5">
            <form onSubmit={(e) => void handleUploadPolicy(e)} className="rounded-xl border border-[#E8E4DC] bg-white p-5 space-y-3">
              <div className="flex items-center gap-2 text-[#17283E] font-semibold text-[14px]">
                <FileUp className="w-4 h-4 text-[#8A6836]" /> Upload Authorized Departmental Policy PDF
              </div>
              <p className="text-[12px] text-[#697586]">
                Procedural guidance is indexed into <strong>advisory RAG</strong> (cannot override OPA). Critical
                provisions generate <strong>PENDING_APPROVAL</strong> OPA candidate rules for explicit review.
              </p>
              <div className="grid grid-cols-1 md:grid-cols-4 gap-3">
                <input
                  type="text"
                  required
                  value={docTitle}
                  onChange={(e) => setDocTitle(e.target.value)}
                  placeholder="Document title"
                  className="px-3 py-2 rounded-lg border border-[#E8E4DC] text-[13px]"
                />
                <select
                  value={docDept}
                  onChange={(e) => setDocDept(e.target.value)}
                  className="px-3 py-2 rounded-lg border border-[#E8E4DC] text-[13px]"
                >
                  <option value="ONLINE_FRAUD">ONLINE_FRAUD</option>
                  <option value="CYBERCRIME">CYBERCRIME</option>
                  <option value="WOMEN_SAFETY">WOMEN_SAFETY</option>
                  <option value="CHILD_SAFETY">CHILD_SAFETY</option>
                </select>
                <input
                  type="text"
                  value={docVer}
                  onChange={(e) => setDocVer(e.target.value)}
                  placeholder="Version (v1.0.0)"
                  className="px-3 py-2 rounded-lg border border-[#E8E4DC] text-[13px] font-mono"
                />
                <input
                  type="file"
                  accept=".pdf,.txt,.md"
                  required
                  onChange={(e) => setDocFile(e.target.files?.[0] || null)}
                  className="text-[12px] self-center"
                />
              </div>
              <button
                type="submit"
                disabled={uploading}
                className="px-4 py-2 rounded-lg bg-[#17283E] text-white text-[13px] font-medium disabled:opacity-60"
              >
                {uploading ? 'Ingesting…' : 'Ingest Policy Document'}
              </button>
              <button
                type="button"
                disabled={batchBusy}
                onClick={() => void handleBatchIngest()}
                className="ml-2 px-4 py-2 rounded-lg border border-[#17283E] text-[#17283E] text-[13px] font-medium disabled:opacity-60"
              >
                {batchBusy ? 'Running Batch…' : 'Run Idempotent Batch Ingest'}
              </button>
            </form>

            <div className="rounded-xl border border-[#E8E4DC] bg-white p-4 grid grid-cols-1 md:grid-cols-4 gap-2.5">
              <input
                type="text"
                value={domainFilter}
                onChange={(e) => setDomainFilter(e.target.value)}
                placeholder="Filter domain (e.g. ONLINE_FRAUD_UPI)"
                className="px-3 py-1.5 rounded-lg border border-[#E8E4DC] text-[12px]"
              />
              <input
                type="text"
                value={authorityFilter}
                onChange={(e) => setAuthorityFilter(e.target.value)}
                placeholder="Filter issuing authority"
                className="px-3 py-1.5 rounded-lg border border-[#E8E4DC] text-[12px]"
              />
              <input
                type="text"
                value={statusFilter}
                onChange={(e) => setStatusFilter(e.target.value)}
                placeholder="Filter status (INDEXED / ACTIVE)"
                className="px-3 py-1.5 rounded-lg border border-[#E8E4DC] text-[12px]"
              />
              <input
                type="text"
                value={versionFilter}
                onChange={(e) => setVersionFilter(e.target.value)}
                placeholder="Filter version"
                className="px-3 py-1.5 rounded-lg border border-[#E8E4DC] text-[12px]"
              />
            </div>

            {conflicts.length > 0 && (
              <div className="rounded-xl border border-[#E9DFC9] bg-[#FBF6EA] p-4 space-y-2">
                <p className="font-mono text-[11px] uppercase font-semibold text-[#8A6836]">
                  Cross-Document Conflicts &amp; Effective-Date Alerts ({conflicts.length})
                </p>
                {conflicts.map((cf) => (
                  <div key={cf.conflict_id} className="text-[12px] text-[#17283E] border-t border-[#ECE2CC] pt-2">
                    <span className="font-mono text-[10.5px] font-semibold text-[#8B2F2B]">
                      [{cf.severity}] {cf.conflict_type}
                    </span>{' '}
                    — {cf.title_a} vs {cf.title_b}: {cf.description}
                  </div>
                ))}
              </div>
            )}

            <div className="rounded-xl border border-[#E8E4DC] bg-white overflow-x-auto">
              <table className="w-full text-left text-[12px] min-w-[920px]">
                <thead className="bg-[#FAF8F4] border-b border-[#E8E4DC] font-mono text-[10px] uppercase text-[#697586]">
                  <tr>
                    <th className="px-3 py-2">Document &amp; Authority</th>
                    <th className="px-3 py-2">Domain / Version</th>
                    <th className="px-3 py-2">Pub / Effective</th>
                    <th className="px-3 py-2">Pages / Chunks / Rules</th>
                    <th className="px-3 py-2">OCR / Warnings</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#F0ECE4]">
                  {docs.map((d) => (
                    <tr key={d.document_id} className="align-top">
                      <td className="px-3 py-2.5">
                        <div className="font-semibold text-[#17283E]">{d.title}</div>
                        <div className="font-mono text-[10.5px] text-[#697586]">{d.issuing_authority || 'Unspecified'} · {d.source_filename}</div>
                      </td>
                      <td className="px-3 py-2.5 font-mono text-[10.5px]">
                        <div>{d.policy_domain || d.department_code}</div>
                        <div className="text-[#697586]">{d.version}</div>
                      </td>
                      <td className="px-3 py-2.5 font-mono text-[10.5px]">
                        <div>pub: {d.publication_date || '—'}</div>
                        <div className="text-[#8A6836]">eff: {d.effective_date || 'unspecified'}</div>
                      </td>
                      <td className="px-3 py-2.5 font-mono text-[10.5px]">
                        {d.page_count}p / {d.chunk_count ?? 0}c / {d.candidate_rule_count ?? 0}r
                      </td>
                      <td className="px-3 py-2.5 font-mono text-[10px] text-[#697586]">
                        <div>ocr: {d.ocr_pages_count ?? 0}/{d.ocr_required_pages_count ?? 0}</div>
                        {(d.extraction_warnings_json || []).length > 0 && (
                          <div className="text-[#8B2F2B]">{(d.extraction_warnings_json || []).join('; ')}</div>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            <form onSubmit={(e) => void handleRetrieve(e)} className="rounded-xl border border-[#E8E4DC] bg-white p-5 space-y-3">
              <div className="flex flex-wrap gap-2">
                <input
                  type="search"
                  value={ragQuery}
                  onChange={(e) => setRagQuery(e.target.value)}
                  placeholder="Search advisory departmental guidance…"
                  className="flex-1 min-w-[220px] px-3 py-2 rounded-lg border border-[#E8E4DC] text-[13px]"
                />
                <button
                  type="submit"
                  className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-[#17283E] text-white text-[13px]"
                >
                  <Search className="w-4 h-4" /> Retrieve
                </button>
              </div>
              {ragHits.length > 0 && (
                <div className="space-y-2 pt-2">
                  {ragHits.map((h) => (
                    <div key={h.chunk_id} className="rounded-lg border border-[#ECE7DD] bg-[#FAF8F4] p-3 text-[12.5px]">
                      <div className="flex flex-wrap items-center justify-between gap-2 font-mono text-[10.5px] text-[#8A6836]">
                        <span>{h.title} · {h.issuing_authority || 'Unspecified'} · {h.version} · p.{h.page_number} · {h.chunk_kind}</span>
                        <span className="text-[#287B69]">ADVISORY ONLY — CANNOT OVERRIDE OPA</span>
                      </div>
                      {h.section_heading && <div className="font-mono text-[10px] text-[#697586] mt-0.5">§ {h.section_heading}</div>}
                      <p className="text-[#17283E] mt-1">{h.content}</p>
                    </div>
                  ))}
                </div>
              )}
            </form>
          </div>
        )}

        {tab === 'opa-candidates' && (
          <div className="space-y-3">
            {candidates.length === 0 ? (
              <div className="rounded-xl border border-[#E8E4DC] bg-white p-8 text-center text-sm text-[#697586]">
                No candidate OPA rules pending review. Upload a departmental policy PDF to extract critical provisions.
              </div>
            ) : (
              candidates.map((r) => (
                <div key={r.rule_id} className="rounded-xl border border-[#E8E4DC] bg-white p-5 space-y-3">
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div>
                      <p className="font-mono text-[10.5px] text-[#8A6836]">
                        {r.rule_id} · {r.document_title} ({r.source_filename}, p.{r.page_number}) · {r.policy_version}
                      </p>
                      <p className="font-mono text-[10px] text-[#697586] mt-0.5">
                        {r.issuing_authority || 'Unspecified'} · {r.policy_domain || r.department_code} · eff: {r.effective_date || 'unspecified'} ({r.effective_status || 'CURRENT'})
                        {r.conflict_flag ? ' · CONFLICT_FLAGGED' : ''}
                        {r.clarification_required ? ' · CLARIFICATION_REQUIRED' : ''}
                      </p>
                      <p className="text-[13px] font-semibold text-[#17283E] mt-1">{r.rule_summary}</p>
                      {r.ambiguity_notes && (
                        <p className="text-[11px] text-[#8A6836] mt-1">Note: {r.ambiguity_notes}</p>
                      )}
                    </div>
                    <div className="flex flex-col items-end gap-1">
                      <span
                        className={`inline-flex items-center gap-1 px-2 py-0.5 rounded border font-mono text-[10.5px] ${
                          r.approval_status === 'ACTIVE'
                            ? 'border-[#CFE5DF] bg-[#EDF6F4] text-[#1F5E50]'
                            : r.approval_status === 'APPROVED'
                            ? 'border-[#E9DFC9] bg-[#FBF6EA] text-[#8A6836]'
                            : r.approval_status === 'ACTIVATION_FAILED'
                            ? 'border-[#EAC9C7] bg-[#FCF3F2] text-[#8B2F2B]'
                            : 'border-[#E3DFD6] bg-[#F8F7F3] text-[#536170]'
                        }`}
                      >
                        <ShieldCheck className="w-3.5 h-3.5" />
                        {r.approval_status === 'APPROVED'
                          ? 'APPROVED (Inactive)'
                          : r.approval_status === 'ACTIVE'
                          ? 'ACTIVE (Live OPA Verified)'
                          : r.approval_status}
                      </span>
                      {r.active_version && (
                        <span className="font-mono text-[10px] text-[#697586]">
                          v:{r.active_version} · {r.runtime_verification_status || 'UNVERIFIED'}
                        </span>
                      )}
                    </div>
                  </div>
                  {r.runtime_verification_note && (
                    <p className="font-mono text-[10.5px] text-[#536170] bg-[#FAF8F4] border border-[#ECE7DD] rounded px-2.5 py-1.5">
                      {r.runtime_verification_note}
                    </p>
                  )}
                  <pre className="rounded-lg bg-[#0F141B] text-[#E2E8F0] p-3 text-[11px] font-mono overflow-x-auto">
                    {r.rego_snippet}
                  </pre>
                  <div className="flex flex-wrap gap-2">
                    {r.approval_status === 'PENDING_APPROVAL' && (
                      <button
                        type="button"
                        onClick={() => void handleApproveRule(r.rule_id)}
                        className="px-3 py-1.5 rounded-lg bg-[#17283E] text-white text-[12px] font-medium"
                      >
                        Validate (OPA Strict) &amp; Approve
                      </button>
                    )}
                    {['APPROVED', 'ACTIVATION_FAILED', 'ROLLED_BACK'].includes(r.approval_status) && (
                      <button
                        type="button"
                        onClick={() => void handleActivateRule(r.rule_id)}
                        className="px-3 py-1.5 rounded-lg bg-[#1F5E50] text-white text-[12px] font-medium"
                      >
                        Activate in Live OPA
                      </button>
                    )}
                    {['APPROVED', 'ACTIVE'].includes(r.approval_status) && (
                      <button
                        type="button"
                        onClick={() => void handleRollbackRule(r.rule_id)}
                        className="px-3 py-1.5 rounded-lg border border-[#EAC9C7] text-[#8B2F2B] text-[12px] font-medium"
                      >
                        Rollback Rule
                      </button>
                    )}
                  </div>
                </div>
              ))
            )}
          </div>
        )}
      </main>
    </div>
  );
};

export default AppAdminApp;
