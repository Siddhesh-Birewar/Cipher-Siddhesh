import React from 'react';
import {
  ArrowLeft,
  Check,
  MessageCircle,
  Mic,
  FileUp,
  ClipboardCheck,
  Sparkles,
  CheckCircle2,
  BookmarkCheck,
} from 'lucide-react';
import { ReportStep } from '../types/cipher';

interface WorkflowBarProps {
  currentStep: ReportStep;
  onSelectStep: (step: ReportStep) => void;
  onSaveAndExit: () => void;
  draftId: string;
  lastSaved: string;
  evidenceCount: number;
}

export const WorkflowBar: React.FC<WorkflowBarProps> = ({
  currentStep,
  onSelectStep,
  onSaveAndExit,
  draftId,
  lastSaved,
  evidenceCount,
}) => {
  const steps: {
    id: ReportStep;
    shortTitle: string;
    screenCode: string;
    icon: React.ReactNode;
  }[] = [
    {
      id: 'channel-selection',
      shortTitle: '1. Method',
      screenCode: '01',
      icon: <Sparkles className="w-3.5 h-3.5" />,
    },
    {
      id: 'ai-chat',
      shortTitle: '2. Incident & AI Intake',
      screenCode: '02',
      icon: <MessageCircle className="w-3.5 h-3.5" />,
    },
    {
      id: 'voice-report',
      shortTitle: 'Voice Intake',
      screenCode: 'Voice',
      icon: <Mic className="w-3.5 h-3.5" />,
    },
    {
      id: 'evidence-upload',
      shortTitle: `3. Evidence${evidenceCount > 0 ? ` (${evidenceCount})` : ''}`,
      screenCode: '03',
      icon: <FileUp className="w-3.5 h-3.5" />,
    },
    {
      id: 'review-report',
      shortTitle: '4. Review & Confirm',
      screenCode: '04',
      icon: <ClipboardCheck className="w-3.5 h-3.5" />,
    },
    {
      id: 'submission-success',
      shortTitle: '5. Acknowledgement',
      screenCode: '05',
      icon: <CheckCircle2 className="w-3.5 h-3.5" />,
    },
  ];

  const getBackTarget = (): ReportStep | null => {
    switch (currentStep) {
      case 'ai-chat':
      case 'voice-report':
        return 'channel-selection';
      case 'evidence-upload':
        return 'ai-chat';
      case 'review-report':
        return 'evidence-upload';
      default:
        return null;
    }
  };

  const progressByStep: Record<ReportStep, number> = {
    'channel-selection': 16,
    'ai-chat': 38,
    'voice-report': 38,
    'evidence-upload': 62,
    'review-report': 84,
    'submission-success': 100,
  };

  const backTarget = getBackTarget();
  const currentIndex = steps.findIndex((s) => s.id === currentStep);
  const progressPct = progressByStep[currentStep];

  return (
    <div className="relative z-20 bg-white/90 backdrop-blur-xs border-b border-[#E8E4DC]">
      <div className="max-w-[1360px] mx-auto px-4 sm:px-6 lg:px-8 py-2.5 flex flex-wrap items-center justify-between gap-3">
        {/* Left: Back Navigation + Compact Stepper */}
        <div className="flex items-center gap-2 overflow-x-auto no-scrollbar py-0.5 max-w-full">
          {backTarget && (
            <button
              type="button"
              onClick={() => onSelectStep(backTarget)}
              className="inline-flex items-center gap-1.5 px-3 min-h-[38px] rounded-lg border border-[#E8E4DC] bg-[#F8F7F3] hover:border-[#17283E]/30 text-xs font-medium text-[#17283E] shrink-0 transition-colors"
            >
              <ArrowLeft className="w-3.5 h-3.5" />
              <span>Back</span>
            </button>
          )}

          <nav
            aria-label="Reporting workflow stages"
            className="flex items-center gap-1 sm:gap-1.5"
          >
            {steps.map((step, idx) => {
              const isActive = step.id === currentStep;
              const isCompleted =
                currentStep === 'submission-success'
                  ? idx < steps.length - 1
                  : idx < currentIndex && step.id !== 'voice-report';

              return (
                <button
                  key={step.id}
                  type="button"
                  onClick={() => onSelectStep(step.id)}
                  aria-current={isActive ? 'step' : undefined}
                  className={`inline-flex items-center gap-1.5 px-2.5 sm:px-3 min-h-[38px] rounded-lg text-xs font-medium transition-all shrink-0 border ${
                    isActive
                      ? 'bg-[#17283E] text-white border-[#17283E] shadow-xs'
                      : isCompleted
                      ? 'bg-[#EDF6F4] text-[#287B69] border-[#287B69]/25 hover:bg-[#EDF6F4]/80'
                      : 'bg-white text-[#697586] border-[#E8E4DC] hover:text-[#17283E] hover:border-[#B38B52]/60'
                  }`}
                >
                  {isCompleted && !isActive ? (
                    <Check className="w-3.5 h-3.5 text-[#287B69]" />
                  ) : (
                    step.icon
                  )}
                  <span className="hidden md:inline">{step.shortTitle}</span>
                  <span className="md:hidden font-mono text-[11px]">{step.screenCode}</span>
                </button>
              );
            })}
          </nav>
        </div>

        {/* Right: Draft ID & Save/Exit */}
        {currentStep !== 'submission-success' && (
          <div className="flex items-center gap-2.5 text-xs text-[#697586] shrink-0">
            <span className="font-mono text-[11px] text-[#697586] hidden xl:inline">
              {draftId}
            </span>
            <button
              type="button"
              onClick={onSaveAndExit}
              className="inline-flex items-center gap-1.5 px-3 min-h-[36px] rounded-lg border border-[#E8E4DC] bg-[#F8F7F3] hover:bg-[#EAE6DE] text-xs font-semibold text-[#17283E] transition-colors"
            >
              <BookmarkCheck className="w-3.5 h-3.5 text-[#B38B52]" />
              <span>Save & Exit</span>
            </button>
          </div>
        )}
      </div>

      {/* Persistent Workflow Progress Bar */}
      <div
        className="w-full h-1 bg-[#EAE6DE]"
        role="progressbar"
        aria-label="Grievance submission progress"
        aria-valuenow={progressPct}
        aria-valuemin={0}
        aria-valuemax={100}
      >
        <div
          className="h-full bg-[#B38B52] transition-all duration-300"
          style={{ width: `${progressPct}%` }}
        />
      </div>
    </div>
  );
};
