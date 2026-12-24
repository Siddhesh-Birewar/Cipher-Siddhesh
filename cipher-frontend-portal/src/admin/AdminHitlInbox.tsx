import React, { useMemo } from 'react';
import '../components/affectui/cipher-affectui-theme.css';
import { DecisionInbox, type Decision } from '../components/affectui/decision-inbox-clean';

export interface AdminHitlTask {
  id: string;
  title: string;
  summary: string;
  primaryLabel: string;
  secondaryLabel: string;
  permittedCount: number;
}

export interface AdminHitlInboxProps {
  tasks: AdminHitlTask[];
  /** Backend-confirmed decision handler; reject or return false to keep item visible with retry. */
  onSubmitDecision: (taskId: string, choice: 'primary' | 'secondary') => Promise<boolean>;
  /** Called for tasks requiring more than two choices or correction details. */
  onOpenDetailReview?: (taskId: string) => void;
}

export const AdminHitlInbox: React.FC<AdminHitlInboxProps> = ({
  tasks,
  onSubmitDecision,
  onOpenDetailReview,
}) => {
  const twoChoiceTasks = useMemo(
    () => tasks.filter((t) => t.permittedCount === 2),
    [tasks],
  );
  const multiChoiceTasks = useMemo(
    () => tasks.filter((t) => t.permittedCount !== 2),
    [tasks],
  );

  const decisions = useMemo<Decision[]>(
    () =>
      twoChoiceTasks.map((t) => ({
        id: t.id,
        title: t.title,
        detail: t.summary,
        primary: t.primaryLabel,
        secondary: t.secondaryLabel,
      })),
    [twoChoiceTasks],
  );

  return (
    <div className="space-y-4">
      <DecisionInbox
        decisions={decisions}
        emptyMessage="No two-action HITL decisions pending."
        onDecide={async (decision, answer) => onSubmitDecision(decision.id, answer)}
      />

      {multiChoiceTasks.length > 0 && (
        <div className="rounded-xl border border-[#E8E4DC] bg-white divide-y divide-[#ECE7DD]">
          {multiChoiceTasks.map((t) => (
            <div key={t.id} className="p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3 sm:gap-4 min-w-0">
              <div className="min-w-0 flex-1">
                <p className="font-heading text-[14px] font-semibold text-[#17283E] break-words [overflow-wrap:anywhere]">{t.title}</p>
                <p className="text-[12.5px] text-[#697586] mt-0.5 break-words [overflow-wrap:anywhere]">{t.summary}</p>
              </div>
              {onOpenDetailReview && (
                <button
                  type="button"
                  onClick={() => onOpenDetailReview(t.id)}
                  className="px-3 py-1.5 rounded-lg border border-[#E8E4DC] bg-[#F8F7F3] hover:bg-[#F6F1E7] text-[12.5px] font-medium text-[#17283E] shrink-0 self-start sm:self-center whitespace-nowrap"
                >
                  Review Options
                </button>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
};
