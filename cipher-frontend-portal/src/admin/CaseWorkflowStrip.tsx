import React from 'react';
import { CheckCircle2 } from 'lucide-react';
import type { AdminCaseDetail } from './adminTypes';

export interface CaseWorkflowStripProps {
  detail: AdminCaseDetail;
  hasAiBrief: boolean;
  onJumpToTab: (tab: 'overview' | 'review' | 'duplicates' | 'prediction' | 'activity') => void;
}

interface StageDef {
  id: string;
  label: string;
  done: boolean;
  tab: 'overview' | 'review' | 'duplicates' | 'prediction' | 'activity';
}

export const CaseWorkflowStrip: React.FC<CaseWorkflowStripProps> = ({
  detail,
  hasAiBrief,
  onJumpToTab,
}) => {
  const g = detail.grievance;
  const st = g.status.toLowerCase();
  const isTerminal = st === 'resolved' || st === 'closed';
  const hasOwner = Boolean(g.assigned_officer || g.assigned_department);
  const actionTaken = ['in_review', 'under_investigation', 'clarification_required', 'escalated', 'resolved', 'closed', 'disputed', 'reopened'].includes(st);

  const stages: StageDef[] = [
    { id: 'understand', label: '1. Understand', done: Boolean(detail.description || g.summary), tab: 'overview' },
    { id: 'verify_ai', label: '2. Verify AI', done: !g.human_review_required && (hasAiBrief || detail.policy_history.length > 0), tab: 'review' },
    { id: 'evidence', label: '3. Evidence & Similar', done: detail.evidence.length > 0 || detail.match_events.length > 0, tab: 'duplicates' },
    { id: 'assign', label: '4. Assign Owner', done: hasOwner, tab: 'overview' },
    { id: 'action', label: '5. Take Action', done: actionTaken, tab: 'overview' },
    { id: 'monitor', label: '6. Monitor', done: isTerminal || detail.status_events.length >= 2, tab: 'prediction' },
    { id: 'outcome', label: '7. Verify Outcome', done: isTerminal, tab: 'activity' },
  ];

  const currentIdx = stages.findIndex((s) => !s.done);
  const activeIdx = currentIdx >= 0 ? currentIdx : stages.length - 1;

  return (
    <div className="rounded-xl border border-[#E8E4DC] bg-white px-4 py-3">
      <div className="flex flex-wrap items-center justify-between gap-2 mb-2.5">
        <span className="text-[10px] font-bold uppercase tracking-wider text-[#697586]">
          Guided Handling Workflow
        </span>
        <span className="text-[11px] text-[#536170]">
          Current focus: <strong className="text-[#17283E]">{stages[activeIdx].label}</strong> (all actions remain accessible)
        </span>
      </div>
      <div className="flex flex-wrap gap-1.5">
        {stages.map((stage, idx) => {
          const isCurrent = idx === activeIdx && !isTerminal;
          return (
            <button
              key={stage.id}
              type="button"
              onClick={() => onJumpToTab(stage.tab)}
              className={`inline-flex items-center gap-1 rounded-full border px-2.5 py-1 text-[11px] font-medium transition ${
                stage.done
                  ? 'border-emerald-200 bg-emerald-50 text-emerald-800 hover:bg-emerald-100'
                  : isCurrent
                    ? 'border-[#17283E] bg-[#17283E] text-white'
                    : 'border-[#E8E4DC] bg-[#F8F7F3] text-[#536170] hover:bg-white'
              }`}
            >
              {stage.done && <CheckCircle2 className="h-3 w-3 shrink-0" />}
              {stage.label}
            </button>
          );
        })}
      </div>
    </div>
  );
};
