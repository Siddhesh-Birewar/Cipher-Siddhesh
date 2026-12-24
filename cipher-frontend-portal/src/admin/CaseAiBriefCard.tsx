import React from 'react';
import {
  AlertTriangle,
  ArrowRight,
  GitBranch,
  Lock,
  RefreshCw,
  ShieldCheck,
  Sparkles,
} from 'lucide-react';
import type {
  AdminAiBrief,
  AdminCaseDetail,
  AdminRelatedIncidentMember,
  GrievancePredictionIntel,
} from './adminTypes';

export interface CaseAiBriefCardProps {
  detail: AdminCaseDetail;
  aiBrief: AdminAiBrief;
  predictiveIntel: GrievancePredictionIntel | null;
  relatedMembers: AdminRelatedIncidentMember[];
  canGenerate?: boolean;
  generating?: boolean;
  generateError?: string | null;
  onGenerateBrief?: (mode: 'auto' | 'online' | 'offline', forceRegenerate: boolean) => void;
  onJumpToTab: (
    tab: 'overview' | 'review' | 'duplicates' | 'prediction' | 'activity',
    suggestedAction?: 'acknowledge_review' | 'assign_admin' | 'update_status' | 'record_note',
  ) => void;
}

function getRecommendedAction(detail: AdminCaseDetail): {
  label: string;
  detail: string;
  tab: 'overview' | 'review' | 'duplicates' | 'prediction' | 'activity';
  action?: 'acknowledge_review' | 'assign_admin' | 'update_status' | 'record_note';
} {
  const g = detail.grievance;
  if (['resolved', 'closed'].includes(g.status.toLowerCase())) {
    return {
      label: 'Verify outcome & close audit',
      detail: 'Case is marked complete. Confirm citizen communication and archival summary.',
      tab: 'activity',
    };
  }
  if (g.human_review_required || g.sensitivity_flag) {
    return {
      label: 'Complete mandatory human review',
      detail: 'Automated handling is paused by policy/sensitivity guardrails. Review triggered rules before advancing.',
      tab: 'review',
      action: 'acknowledge_review',
    };
  }
  if (!g.assigned_officer && !g.assigned_department) {
    return {
      label: 'Await / confirm responsible owner',
      detail: 'No department or officer is assigned yet. District Admin can assign the appropriate handler.',
      tab: 'overview',
      action: 'assign_admin',
    };
  }
  if (g.duplicate_link) {
    return {
      label: 'Review related incident cluster',
      detail: `Linked as ${g.duplicate_link.relationship_type}. Verify before any consolidation decision.`,
      tab: 'duplicates',
    };
  }
  return {
    label: 'Advance review & update citizen',
    detail: 'Verify extracted facts and evidence, record an update, or communicate with the complainant.',
    tab: 'overview',
    action: 'update_status',
  };
}

export const CaseAiBriefCard: React.FC<CaseAiBriefCardProps> = ({
  detail,
  aiBrief,
  predictiveIntel,
  relatedMembers,
  canGenerate = false,
  generating = false,
  generateError = null,
  onGenerateBrief,
  onJumpToTab,
}) => {
  const [genMode, setGenMode] = React.useState<'auto' | 'online' | 'offline'>('auto');
  const g = detail.grievance;
  const recommended = getRecommendedAction(detail);
  const factsEntries = Object.entries(aiBrief.incident_facts || {}).filter(
    ([, v]) => v !== null && v !== undefined && String(v).trim() !== '',
  );
  const similarCount =
    (aiBrief.related_case_suggestions?.length || 0) +
    Math.max(0, relatedMembers.filter((m) => !m.is_current).length);
  const policy = g.policy_summary;
  const prio = predictiveIntel?.priority_assessment?.recommended_priority || g.priority || 'Pending';

  return (
    <section className="rounded-2xl border border-[#17283E]/15 bg-white shadow-xs overflow-hidden">
      {/* Calm Navy Brief Header clearly labeling AI vs Verified */}
      <div className="flex flex-wrap items-center justify-between gap-2 bg-[#17283E] px-5 py-3 text-white">
        <div className="flex items-center gap-2">
          <Sparkles className="h-4 w-4 text-[#E5D4B8]" />
          <h2 className="text-xs font-bold uppercase tracking-wider">AI Case Brief</h2>
          <span className="rounded-full bg-white/15 px-2 py-0.5 text-[10px] font-medium text-[#F8F7F3]">
            {aiBrief.available
              ? `AI-Generated (${aiBrief.model_name || 'Assessed'}) — Verify Before Action`
              : 'Intake Record Only — No AI Brief Stored'}
          </span>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {canGenerate && onGenerateBrief && (
            <div className="flex items-center gap-1.5">
              <select
                aria-label="AI Brief generation mode"
                value={genMode}
                onChange={(e) => setGenMode(e.target.value as 'auto' | 'online' | 'offline')}
                disabled={generating}
                className="rounded-md border border-white/20 bg-white/10 px-2 py-1 text-[10px] font-medium text-white focus:outline-none"
              >
                <option value="auto" className="text-[#17283E]">Auto (Online → Offline)</option>
                <option value="online" className="text-[#17283E]">Online (Sarvam)</option>
                <option value="offline" className="text-[#17283E]">Offline (Qwen3 8B)</option>
              </select>
              <button
                type="button"
                disabled={generating}
                onClick={() => onGenerateBrief(genMode, aiBrief.available)}
                className="inline-flex items-center gap-1 rounded-md bg-[#B38B52] px-2.5 py-1 text-[10px] font-semibold text-white hover:bg-[#9E7843] disabled:opacity-60"
              >
                <RefreshCw className={`h-3 w-3 ${generating ? 'animate-spin' : ''}`} />
                {generating ? 'Generating...' : aiBrief.available ? 'Regenerate' : 'Generate AI Brief'}
              </button>
            </div>
          )}
          <span className="rounded-full bg-[#B38B52]/30 px-2.5 py-0.5 text-[10px] font-semibold text-[#F6F1E7]">
            Not Verified Legal Fact
          </span>
        </div>
      </div>

      <div className="p-5 space-y-4">
        {/* Top Row: What happened + What the system understood */}
        <div className="grid gap-4 md:grid-cols-2">
          <div className="rounded-xl border border-[#EAE6DE] bg-[#F8F7F3] p-4 space-y-1.5">
            <div className="flex items-center justify-between gap-2">
              <p className="text-[11px] font-bold uppercase tracking-wider text-[#17283E]">
                What Happened?
              </p>
              <span className="rounded bg-white border border-[#E8E4DC] px-1.5 py-0.5 text-[9px] font-semibold uppercase text-[#287B69]">
                Verified Intake Record
              </span>
            </div>
            <p className="text-xs leading-relaxed text-[#17283E]/90 line-clamp-4">
              {detail.description || 'Narrative masked under identity-protection policy.'}
            </p>
            <p className="text-[10px] text-[#697586]">
              Original language: <strong>{g.language}</strong> · Channel:{' '}
              <strong>{g.originating_channel}</strong>
            </p>
          </div>

          <div className="rounded-xl border border-indigo-200/70 bg-indigo-50/35 p-4 space-y-1.5">
            <div className="flex items-center justify-between gap-2">
              <p className="text-[11px] font-bold uppercase tracking-wider text-[#17283E]">
                What the System Understood
              </p>
              <span className="rounded bg-white border border-indigo-200 px-1.5 py-0.5 text-[9px] font-semibold uppercase text-indigo-800">
                AI Interpretation
              </span>
            </div>
            <p className="text-xs leading-relaxed text-[#17283E]/90">
              {aiBrief.structured_summary ||
                g.summary ||
                (aiBrief.processing_status === 'FAILED'
                  ? `Last AI brief generation failed: ${aiBrief.error_details || 'Unknown error'}. Click Generate AI Brief to retry.`
                  : 'Structured AI summary has not been generated for this grievance yet. Review the original complaint record directly or click Generate AI Brief.')}
            </p>
            {generateError && (
              <p className="text-[11px] font-medium text-rose-700 bg-rose-50 border border-rose-200 rounded px-2 py-1">
                {generateError}
              </p>
            )}
            {(aiBrief.severity || aiBrief.urgency || aiBrief.llm_mode) && (
              <div className="flex flex-wrap gap-1.5 pt-0.5 text-[10px]">
                {aiBrief.severity && (
                  <span className="rounded bg-white border border-indigo-200 px-1.5 py-0.5 font-semibold text-[#17283E]">
                    Severity: {aiBrief.severity}
                  </span>
                )}
                {aiBrief.urgency && (
                  <span className="rounded bg-white border border-indigo-200 px-1.5 py-0.5 font-semibold text-[#17283E]">
                    Urgency: {aiBrief.urgency}
                  </span>
                )}
                {aiBrief.llm_mode && (
                  <span className="rounded bg-white border border-indigo-200 px-1.5 py-0.5 font-mono text-indigo-800">
                    mode: {aiBrief.llm_mode}
                  </span>
                )}
              </div>
            )}
            {aiBrief.recommended_next_action && (
              <p className="text-[10px] text-[#536170]">
                <strong>AI Next Step Suggestion:</strong> {aiBrief.recommended_next_action}
              </p>
            )}
            {g.ai_confidence != null && (
              <p className="text-[10px] text-[#536170]">
                Classification confidence:{' '}
                <strong className="font-mono">{Math.round(g.ai_confidence * 100)}%</strong>
              </p>
            )}
          </div>
        </div>

        {/* Middle Compact Grid: Extracted Details / Severity / Flags / Similar Cases / Policy */}
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4 text-xs">
          <div className="rounded-xl border border-[#EAE6DE] bg-white p-3 space-y-1">
            <p className="text-[10px] font-semibold uppercase tracking-wider text-[#697586]">
              Severity &amp; Urgency
            </p>
            <p className="font-semibold text-[#17283E]">
              {prio} · {g.severity || 'Not assessed'}
            </p>
            <p className="text-[11px] text-[#536170]">
              {g.is_emergency ? 'Emergency flagged' : `Urgency: ${g.urgency || 'Standard'}`}
            </p>
          </div>

          <div className="rounded-xl border border-[#EAE6DE] bg-white p-3 space-y-1">
            <p className="text-[10px] font-semibold uppercase tracking-wider text-[#697586]">
              Safeguards &amp; Flags
            </p>
            <div className="flex flex-wrap gap-1 pt-0.5">
              {g.sensitivity_flag && (
                <span className="inline-flex items-center gap-0.5 rounded bg-rose-50 border border-rose-200 px-1.5 py-0.5 text-[10px] font-semibold text-rose-800">
                  <Lock className="h-2.5 w-2.5" /> Sensitive
                </span>
              )}
              {g.identity_hiding && (
                <span className="rounded bg-amber-50 border border-amber-200 px-1.5 py-0.5 text-[10px] font-semibold text-amber-800">
                  Identity Masked
                </span>
              )}
              {g.human_review_required && (
                <span className="inline-flex items-center gap-0.5 rounded bg-[#FBF5EA] border border-[#B38B52]/40 px-1.5 py-0.5 text-[10px] font-semibold text-[#7A5B2B]">
                  <AlertTriangle className="h-2.5 w-2.5" /> Human Review
                </span>
              )}
              {!g.sensitivity_flag && !g.identity_hiding && !g.human_review_required && (
                <span className="text-[11px] text-[#536170]">Standard handling</span>
              )}
            </div>
          </div>

          <button
            type="button"
            onClick={() => onJumpToTab('duplicates')}
            className="rounded-xl border border-[#EAE6DE] bg-white p-3 space-y-1 text-left transition hover:border-[#B38B52]"
          >
            <p className="text-[10px] font-semibold uppercase tracking-wider text-[#697586] flex items-center gap-1">
              <GitBranch className="h-3 w-3 text-[#B38B52]" /> Similar Cases
            </p>
            <p className="font-semibold text-[#17283E]">
              {similarCount > 0 ? `${similarCount} linked / suggested` : 'None linked yet'}
            </p>
            <p className="text-[11px] text-[#536170]">
              {g.duplicate_link ? g.duplicate_link.relationship_type.replace(/_/g, ' ') : 'View cluster check'}
            </p>
          </button>

          <button
            type="button"
            onClick={() => onJumpToTab('review')}
            className="rounded-xl border border-[#EAE6DE] bg-white p-3 space-y-1 text-left transition hover:border-[#B38B52]"
          >
            <p className="text-[10px] font-semibold uppercase tracking-wider text-[#697586] flex items-center gap-1">
              <ShieldCheck className="h-3 w-3 text-[#B38B52]" /> Policy Check
            </p>
            <p className="font-semibold text-[#17283E]">
              {policy ? policy.decision.replace(/_/g, ' ') : 'Not evaluated'}
            </p>
            <p className="text-[11px] text-[#536170] truncate">
              {policy?.reason_codes?.[0] ? policy.reason_codes[0].replace(/_/g, ' ') : 'No restrictions triggered'}
            </p>
          </button>
        </div>

        {/* Extracted Facts (if present) */}
        {factsEntries.length > 0 && (
          <div className="rounded-xl border border-[#EAE6DE] bg-[#F8F7F3] px-4 py-3">
            <p className="text-[10px] font-semibold uppercase tracking-wider text-[#697586] mb-1.5">
              Important Extracted Details (AI-Extracted — Verify)
            </p>
            <div className="grid gap-2 sm:grid-cols-2 md:grid-cols-3 text-xs">
              {factsEntries.slice(0, 6).map(([k, v]) => (
                <div key={k}>
                  <span className="text-[#697586] capitalize">{k.replace(/_/g, ' ')}: </span>
                  <span className="font-medium text-[#17283E]">
                    {typeof v === 'object' ? JSON.stringify(v) : String(v)}
                  </span>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* Recommended Next Administrative Action Bar */}
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[#B38B52]/35 bg-[#FBF5EA] px-4 py-3">
          <div className="min-w-0">
            <p className="text-[10px] font-bold uppercase tracking-wider text-[#7A5B2B]">
              Recommended Next Step
            </p>
            <p className="text-xs font-semibold text-[#17283E] mt-0.5">{recommended.label}</p>
            <p className="text-[11px] text-[#5C4319]">{recommended.detail}</p>
          </div>
          <button
            type="button"
            onClick={() => onJumpToTab(recommended.tab, recommended.action)}
            className="inline-flex items-center gap-1.5 rounded-lg bg-[#17283E] px-3.5 py-2 text-xs font-semibold text-white hover:bg-[#223956]"
          >
            Go to Step
            <ArrowRight className="h-3.5 w-3.5" />
          </button>
        </div>
      </div>
    </section>
  );
};
