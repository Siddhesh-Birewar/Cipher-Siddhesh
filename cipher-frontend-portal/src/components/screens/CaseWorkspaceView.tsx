import React, { useState } from 'react';
import {
  Search,
  CheckCircle2,
  Clock,
  ShieldCheck,
  FileText,
  Lock,
  Sparkles,
  MessageSquare,
  AlertCircle,
  Send,
  PlusCircle,
  Info,
  Building2,
  Flag,
  RotateCcw,
} from 'lucide-react';
import {
  CaseCommunicationItem,
  SubmittedReport,
} from '../../types/cipher';
import { CipherAssistantMark } from '../BrandMark';
import { cipherDataService } from '../../services/cipherDataService';
import { GrievanceWorkflowStatus } from '../../types/cipher-intelligence';

const CITIZEN_STATUS_SUMMARY: Record<GrievanceWorkflowStatus, string> = {
  DRAFT: 'Draft saved locally',
  SUBMITTED: 'Queued for preliminary screening',
  TRIAGED: 'Initial triage completed — awaiting assignment',
  HUMAN_REVIEW: 'Under human officer review',
  ASSIGNED: 'Assigned to reviewing desk',
  IN_PROGRESS: 'Active officer review in progress',
  RESOLUTION_PROPOSED: 'Resolution proposed — pending verification',
  VERIFIED: 'Review completed & verified',
  CLOSED: 'Case closed',
  REOPENED: 'Reopened for further review',
};

interface CaseWorkspaceViewProps {
  reports: SubmittedReport[];
  onAddCommunication: (refId: string, message: string) => void;
  onSubmitCaseAction: (
    refId: string,
    actionType: 'additional-info' | 'record-concern' | 'reopen-request',
    detail: string
  ) => void;
  onOpenEvidenceUpload: () => void;
  onStartNewReport: () => void;
}

type WorkspaceTab =
  | 'overview'
  | 'timeline'
  | 'evidence'
  | 'companion'
  | 'communication'
  | 'actions';

export const CaseWorkspaceView: React.FC<CaseWorkspaceViewProps> = ({
  reports,
  onAddCommunication,
  onSubmitCaseAction,
  onOpenEvidenceUpload,
  onStartNewReport,
}) => {
  const [selectedRef, setSelectedRef] = useState<string>(
    reports[0]?.referenceId || 'CIP-2026-00125'
  );
  const [queryId, setQueryId] = useState('');
  const [activeTab, setActiveTab] = useState<WorkspaceTab>('overview');
  const [replyText, setReplyText] = useState('');
  const [replyError, setReplyError] = useState('');

  // Actions tab state
  const [actionType, setActionType] = useState<'additional-info' | 'record-concern' | 'reopen-request'>('additional-info');
  const [actionDetail, setActionDetail] = useState('');
  const [actionError, setActionError] = useState('');
  const [actionFeedback, setActionFeedback] = useState('');

  // Case Companion Q&A
  const [companionQuestion, setCompanionQuestion] = useState<number>(0);

  const activeCase =
    reports.find((r) => r.referenceId.toUpperCase() === selectedRef.toUpperCase()) ||
    reports[0];

  const safeView = cipherDataService.getCitizenSafeView(activeCase.referenceId);
  const currentWorkflowStatus = safeView?.workflowStatus;
  const headerStatusText = currentWorkflowStatus
    ? `${currentWorkflowStatus.replace(/_/g, ' ')} (Shared Record)`
    : activeCase.status;
  const latestUpdateText = currentWorkflowStatus
    ? CITIZEN_STATUS_SUMMARY[currentWorkflowStatus]
    : activeCase.status || 'Status unavailable';
  const beyondSubmitted =
    Boolean(currentWorkflowStatus) &&
    currentWorkflowStatus !== 'DRAFT' &&
    currentWorkflowStatus !== 'SUBMITTED';
  const isCompletedStatus =
    currentWorkflowStatus === 'VERIFIED' || currentWorkflowStatus === 'CLOSED';

  const tabs: { id: WorkspaceTab; label: string }[] = [
    { id: 'overview', label: 'Overview' },
    { id: 'timeline', label: 'Timeline' },
    { id: 'evidence', label: 'Evidence Vault' },
    { id: 'companion', label: 'Case Companion' },
    { id: 'communication', label: 'Communication' },
    { id: 'actions', label: 'Actions' },
  ];

  const companionQA = [
    {
      q: 'What does my current status mean?',
      a: `Your grievance (${activeCase.referenceId}) is registered in the portal and queued for preliminary jurisdictional screening at ${activeCase.department}. No official decision has been recorded yet.`,
    },
    {
      q: 'Is this an official FIR?',
      a: 'No. Digital registration on CIPHER is a grievance intake record. If a statutory FIR or in-person verification is required under law, the assigned officer will notify you.',
    },
    {
      q: 'What can I do while waiting?',
      a: 'You can attach supporting documents (such as a purchase invoice or IMEI details) in the Evidence Vault or submit additional information from the Actions tab.',
    },
  ];

  const milestones = [
    {
      title: 'Grievance Registered by Citizen',
      time: `${activeCase.submittedDate} • ${activeCase.submittedTime}`,
      detail:
        'Citizen reviewed and explicitly confirmed incident statement, location, and contact preferences.',
      kind: 'official' as const,
      status: 'done' as const,
    },
    {
      title: 'Preliminary Jurisdiction & Category Screening',
      time: beyondSubmitted ? 'Completed' : 'In Queue • Pending officer review',
      detail: `Routed to ${safeView?.assignedDesk || activeCase.department}. AI-suggested category (${activeCase.draftSnapshot.category.value}) awaits human verification.`,
      kind: 'official' as const,
      status: (beyondSubmitted ? 'done' : 'current') as 'done' | 'current',
    },
    {
      title: 'Department Response / Officer Review',
      time: latestUpdateText,
      detail:
        'Official officer status updates and citizen-visible clarification requests appear here once recorded.',
      kind: 'official' as const,
      status: (isCompletedStatus ? 'done' : beyondSubmitted ? 'current' : 'upcoming') as
        | 'done'
        | 'current'
        | 'upcoming',
    },
  ];

  const communications: CaseCommunicationItem[] = activeCase.communications || [
    {
      id: 'comm-1',
      sender: 'system',
      author: 'CIPHER Intake System (Local Preview)',
      message: `Acknowledgement issued for ${activeCase.referenceId}. Pending backend sync to department desk.`,
      timestamp: `${activeCase.submittedDate} • ${activeCase.submittedTime}`,
    },
  ];

  const evidenceList = activeCase.evidenceSnapshot || [];

  const handleSendReply = (e: React.FormEvent) => {
    e.preventDefault();
    if (!replyText.trim()) {
      setReplyError('Please enter a message before sending.');
      return;
    }
    setReplyError('');
    onAddCommunication(activeCase.referenceId, replyText.trim());
    setReplyText('');
  };

  const handleSubmitAction = (e: React.FormEvent) => {
    e.preventDefault();
    if (actionDetail.trim().length < 10) {
      setActionError('Please enter at least 10 characters describing your request or information.');
      return;
    }
    setActionError('');
    onSubmitCaseAction(activeCase.referenceId, actionType, actionDetail.trim());
    setActionDetail('');
    setActionFeedback(
      'Recorded in your local case workspace. Note: Backend department API integration is pending—this action is saved locally in your session.'
    );
  };

  return (
    <div className="max-w-[1200px] mx-auto px-4 sm:px-6 lg:px-8 py-8 sm:py-10 space-y-6">
      {/* Header + Lookup */}
      <div className="flex flex-col md:flex-row md:items-end justify-between gap-4">
        <div>
          <h1 className="font-heading text-[26px] sm:text-[32px] font-bold text-[#17283E]">
            My Grievances & Case Workspace
          </h1>
          <p className="mt-1 text-sm sm:text-[15px] text-[#697586]">
            Track official milestones, inspect preserved evidence, and review Case Companion guidance.
          </p>
        </div>

        <button
          type="button"
          onClick={onStartNewReport}
          className="self-start md:self-auto inline-flex items-center gap-2 px-5 min-h-[44px] rounded-xl bg-[#17283E] hover:bg-[#293D53] text-white text-xs sm:text-sm font-semibold transition-colors"
        >
          <PlusCircle className="w-4 h-4 text-[#D8BD91]" />
          <span>New Grievance</span>
        </button>
      </div>

      {/* Reference ID Lookup + Saved Grievances Selector */}
      <div className="bg-white rounded-2xl border border-[#E8E4DC] p-4 space-y-3">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            if (queryId.trim()) setSelectedRef(queryId.trim().toUpperCase());
          }}
          className="flex flex-col sm:flex-row gap-3"
        >
          <div className="flex-1">
            <label htmlFor="case-lookup-input" className="sr-only">
              Search by Grievance Reference ID
            </label>
            <input
              id="case-lookup-input"
              type="text"
              value={queryId}
              onChange={(e) => setQueryId(e.target.value)}
              placeholder="Search by Reference ID (e.g., CIP-2026-00125)"
              className="w-full min-h-[44px] px-4 rounded-xl bg-[#F8F7F3] border border-[#E8E4DC] font-mono text-sm text-[#17283E] focus:bg-white focus:border-[#17283E] focus:outline-none"
            />
          </div>
          <button
            type="submit"
            className="inline-flex items-center justify-center gap-2 px-5 min-h-[44px] rounded-xl bg-[#17283E] hover:bg-[#293D53] text-white text-sm font-semibold"
          >
            <Search className="w-4 h-4" />
            <span>Open Case</span>
          </button>
        </form>

        <div className="flex flex-wrap items-center gap-2 pt-1">
          <span className="text-xs font-medium text-[#697586]">Your recorded cases:</span>
          {reports.map((rep) => {
            const active = rep.referenceId === activeCase.referenceId;
            return (
              <button
                key={rep.referenceId}
                type="button"
                onClick={() => setSelectedRef(rep.referenceId)}
                className={`px-3 py-1.5 rounded-lg font-mono text-xs font-semibold border transition-colors ${
                  active
                    ? 'bg-[#17283E] text-white border-[#17283E]'
                    : 'bg-[#F8F7F3] text-[#17283E] border-[#E8E4DC] hover:border-[#B38B52]'
                }`}
              >
                {rep.referenceId}
              </button>
            );
          })}
        </div>
      </div>

      {/* Active Case Header Card */}
      <div className="bg-white rounded-2xl border border-[#E8E4DC] overflow-hidden">
        <div className="p-5 sm:p-7 border-b border-[#E8E4DC] flex flex-wrap items-start justify-between gap-4">
          <div>
            <div className="flex items-center gap-2.5">
              <span className="font-mono text-xl sm:text-2xl font-bold text-[#17283E]">
                {activeCase.referenceId}
              </span>
              <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-[11px] font-semibold bg-[#EDF6F4] text-[#287B69]">
                <span className="w-1.5 h-1.5 rounded-full bg-[#287B69]" />
                {headerStatusText}
              </span>
            </div>
            <p className="mt-1.5 text-xs sm:text-sm text-[#697586] flex items-center gap-1.5">
              <Building2 className="w-4 h-4 text-[#B38B52] shrink-0" />
              <span>{activeCase.department}</span>
            </p>
          </div>

          <div className="text-left sm:text-right">
            <span className="text-[11px] uppercase tracking-wider text-[#697586] block">
              Submitted
            </span>
            <span className="font-mono text-xs font-semibold text-[#17283E]">
              {activeCase.submittedDate} • {activeCase.submittedTime}
            </span>
          </div>
        </div>

        {/* Workspace Navigation Tabs */}
        <div
          role="tablist"
          aria-label="Case workspace sections"
          className="flex overflow-x-auto no-scrollbar border-b border-[#E8E4DC] bg-[#F8F7F3]/70 px-4 sm:px-6 gap-1"
        >
          {tabs.map((tab) => {
            const active = activeTab === tab.id;
            return (
              <button
                key={tab.id}
                type="button"
                role="tab"
                aria-selected={active}
                onClick={() => setActiveTab(tab.id)}
                className={`px-4 py-3.5 text-xs sm:text-[13px] font-semibold whitespace-nowrap border-b-2 transition-colors ${
                  active
                    ? 'border-[#17283E] text-[#17283E] bg-white'
                    : 'border-transparent text-[#697586] hover:text-[#17283E]'
                }`}
              >
                {tab.label}
              </button>
            );
          })}
        </div>

        {/* Tab Panels */}
        <div className="p-5 sm:p-7">
          {activeTab === 'overview' && (
            <div className="space-y-6">
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
                <div className="p-4 rounded-xl bg-[#F8F7F3] border border-[#E8E4DC]">
                  <span className="text-[11px] text-[#697586] uppercase tracking-wider">Reference ID</span>
                  <p className="mt-1 font-mono text-sm font-bold text-[#17283E]">{activeCase.referenceId}</p>
                </div>
                <div className="p-4 rounded-xl bg-[#F8F7F3] border border-[#E8E4DC]">
                  <span className="text-[11px] text-[#697586] uppercase tracking-wider">Proposed Category</span>
                  <p className="mt-1 text-sm font-semibold text-[#8A6836]">
                    {activeCase.draftSnapshot.category.value}
                  </p>
                  <span className="text-[10px] font-mono text-[#697586]">AI-suggested · Unverified</span>
                </div>
                <div className="p-4 rounded-xl bg-[#F8F7F3] border border-[#E8E4DC]">
                  <span className="text-[11px] text-[#697586] uppercase tracking-wider">Location</span>
                  <p className="mt-1 text-sm font-semibold text-[#17283E]">
                    {activeCase.draftSnapshot.location.value}
                  </p>
                </div>
                <div className="p-4 rounded-xl bg-[#F8F7F3] border border-[#E8E4DC]">
                  <span className="text-[11px] text-[#697586] uppercase tracking-wider">Latest Update</span>
                  <p className="mt-1 text-sm font-semibold text-[#17283E]">
                    {latestUpdateText}
                  </p>
                </div>
              </div>

              <div className="p-4 rounded-xl bg-[#F8F7F3] border border-[#E8E4DC]">
                <h2 className="text-xs font-semibold uppercase tracking-wider text-[#697586]">
                  Citizen-Confirmed Incident Statement
                </h2>
                <p className="mt-2 text-sm text-[#17283E] leading-relaxed devanagari-safe">
                  {activeCase.draftSnapshot.description.value}
                </p>
              </div>

              <div className="p-4 rounded-xl bg-[#F6F1E7]/75 border border-[#B38B52]/35 flex items-start gap-3 text-xs text-[#17283E]">
                <Info className="w-4 h-4 text-[#8A6836] shrink-0 mt-0.5" />
                <p className="leading-relaxed">
                  <strong>Procedural Notice:</strong> Digital registration on CIPHER is an official intake record and is not automatically a statutory FIR. Backend case-sync APIs are not yet connected in this environment; milestones shown reflect your local submission record.
                </p>
              </div>
            </div>
          )}

          {activeTab === 'timeline' && (
            <div className="space-y-5">
              <div className="flex items-center justify-between">
                <h2 className="font-heading text-base font-bold text-[#17283E]">
                  Recorded Case Milestones
                </h2>
                <span className="font-mono text-[11px] text-[#697586]">Audit history preserved</span>
              </div>
              <div className="space-y-5">
                {milestones.map((item, idx) => (
                  <div key={idx} className="flex items-start gap-4">
                    <div className="flex flex-col items-center">
                      <div
                        className={`w-8 h-8 rounded-full flex items-center justify-center border ${
                          item.status === 'done'
                            ? 'bg-[#EDF6F4] border-[#287B69] text-[#287B69]'
                            : item.status === 'current'
                            ? 'bg-[#F6F1E7] border-[#B38B52] text-[#8A6836]'
                            : 'bg-[#F8F7F3] border-[#E8E4DC] text-[#697586]'
                        }`}
                      >
                        {item.status === 'done' ? (
                          <CheckCircle2 className="w-4 h-4" />
                        ) : (
                          <Clock className="w-4 h-4" />
                        )}
                      </div>
                      {idx < milestones.length - 1 && (
                        <div className="w-px h-10 bg-[#E8E4DC] my-1" />
                      )}
                    </div>
                    <div className="pb-2">
                      <div className="flex flex-wrap items-center gap-2">
                        <h3 className="font-heading text-sm font-bold text-[#17283E]">{item.title}</h3>
                        <span className="px-2 py-0.5 rounded bg-[#EDF6F4] text-[#287B69] font-mono text-[10px] font-semibold">
                          OFFICIAL RECORD
                        </span>
                      </div>
                      <p className="font-mono text-[11px] text-[#697586] mt-0.5">{item.time}</p>
                      <p className="text-sm text-[#697586] mt-1 leading-relaxed">{item.detail}</p>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}

          {activeTab === 'evidence' && (
            <div className="space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <h2 className="font-heading text-base font-bold text-[#17283E]">
                    Case Evidence Vault ({evidenceList.length})
                  </h2>
                  <p className="text-xs text-[#697586]">
                    Files are preserved unaltered. Upload does not imply metadata or authenticity verification.
                  </p>
                </div>
                <button
                  type="button"
                  onClick={onOpenEvidenceUpload}
                  className="px-4 min-h-[40px] rounded-xl bg-[#F8F7F3] hover:bg-[#EAE6DE] border border-[#E8E4DC] text-xs font-semibold text-[#17283E]"
                >
                  + Stage Supplemental Evidence
                </button>
              </div>

              {evidenceList.length === 0 ? (
                <div className="p-6 rounded-2xl bg-[#F8F7F3] border border-[#E8E4DC] text-center text-sm text-[#697586]">
                  No supporting files were attached to this submission.
                </div>
              ) : (
                <ul className="space-y-3">
                  {evidenceList.map((ev) => (
                    <li
                      key={ev.id}
                      className="p-4 rounded-xl bg-[#F8F7F3] border border-[#E8E4DC] flex flex-wrap items-center justify-between gap-3"
                    >
                      <div className="flex items-center gap-3 min-w-0">
                        <FileText className="w-5 h-5 text-[#17283E] shrink-0" />
                        <div className="min-w-0">
                          <p className="text-sm font-semibold text-[#17283E] truncate">{ev.name}</p>
                          <p className="font-mono text-[11px] text-[#697586]">
                            {ev.mimeLabel} • {ev.sizeLabel} • {ev.uploadedAt}
                          </p>
                        </div>
                      </div>
                      <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-white border border-[#E8E4DC] font-mono text-[10.5px] font-semibold text-[#17283E]">
                        <Lock className="w-3 h-3 text-[#287B69]" />
                        Preserved · Pending Verification
                      </span>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          )}

          {activeTab === 'companion' && (
            <div className="space-y-5">
              <div className="p-4 rounded-xl bg-[#F6F1E7]/75 border border-[#B38B52]/40 flex items-start gap-3">
                <Sparkles className="w-5 h-5 text-[#B38B52] shrink-0 mt-0.5" />
                <div className="text-xs text-[#17283E]">
                  <span className="font-semibold block">
                    AI Case Companion Explanation (Not an Official Order)
                  </span>
                  <span className="text-[#697586]">
                    Plain-language guidance to help you understand next steps. Official decisions appear only in the Timeline and Communication tabs.
                  </span>
                </div>
              </div>

              <div className="flex items-start gap-3 p-5 rounded-2xl bg-[#F8F7F3] border border-[#E8E4DC]">
                <CipherAssistantMark size={32} />
                <div className="space-y-2">
                  <p className="text-xs font-semibold text-[#17283E]">
                    {companionQA[companionQuestion].q}
                  </p>
                  <p className="text-sm text-[#17283E] leading-relaxed">
                    {companionQA[companionQuestion].a}
                  </p>
                </div>
              </div>

              <div className="flex flex-wrap gap-2">
                {companionQA.map((item, idx) => (
                  <button
                    key={item.q}
                    type="button"
                    onClick={() => setCompanionQuestion(idx)}
                    className={`px-3.5 py-2 rounded-xl text-xs font-semibold border transition-colors ${
                      companionQuestion === idx
                        ? 'bg-[#17283E] text-white border-[#17283E]'
                        : 'bg-white text-[#17283E] border-[#E8E4DC] hover:border-[#B38B52]'
                    }`}
                  >
                    {item.q}
                  </button>
                ))}
              </div>
            </div>
          )}

          {activeTab === 'communication' && (
            <div className="space-y-5">
              <div className="space-y-3">
                {communications.map((c) => (
                  <div
                    key={c.id}
                    className={`p-4 rounded-xl border ${
                      c.sender === 'citizen'
                        ? 'bg-[#EAE6DE]/60 border-[#E8E4DC] ml-auto max-w-[85%]'
                        : 'bg-[#F8F7F3] border-[#E8E4DC] max-w-[85%]'
                    }`}
                  >
                    <div className="flex items-center justify-between gap-3 text-[11px] text-[#697586]">
                      <span className="font-semibold text-[#17283E]">{c.author}</span>
                      <span className="font-mono">{c.timestamp}</span>
                    </div>
                    <p className="mt-1.5 text-sm text-[#17283E] leading-relaxed">{c.message}</p>
                  </div>
                ))}
              </div>

              <form onSubmit={handleSendReply} className="pt-4 border-t border-[#E8E4DC] space-y-2.5">
                <label htmlFor="case-comm-input" className="block text-xs font-semibold text-[#17283E]">
                  Send clarification or response (Local session log)
                </label>
                <div className="flex flex-col sm:flex-row gap-2.5">
                  <input
                    id="case-comm-input"
                    type="text"
                    value={replyText}
                    onChange={(e) => {
                      setReplyText(e.target.value);
                      if (replyError) setReplyError('');
                    }}
                    placeholder="Write a clarification for the reviewing desk…"
                    className="flex-1 min-h-[44px] px-4 rounded-xl bg-[#F8F7F3] border border-[#E8E4DC] text-sm text-[#17283E] focus:bg-white focus:border-[#17283E] focus:outline-none"
                  />
                  <button
                    type="submit"
                    className="inline-flex items-center justify-center gap-2 px-5 min-h-[44px] rounded-xl bg-[#17283E] hover:bg-[#293D53] text-white text-xs font-semibold"
                  >
                    <Send className="w-3.5 h-3.5" />
                    <span>Send Message</span>
                  </button>
                </div>
                {replyError && (
                  <p role="alert" className="text-xs font-medium text-[#B94B47]">
                    {replyError}
                  </p>
                )}
              </form>
            </div>
          )}

          {activeTab === 'actions' && (
            <form onSubmit={handleSubmitAction} className="space-y-5 max-w-2xl">
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                {[
                  { id: 'additional-info' as const, label: 'Provide Additional Info', icon: MessageSquare },
                  { id: 'record-concern' as const, label: 'Raise Record Concern', icon: Flag },
                  { id: 'reopen-request' as const, label: 'Request Reopening', icon: RotateCcw },
                ].map((opt) => {
                  const Icon = opt.icon;
                  const active = actionType === opt.id;
                  return (
                    <button
                      key={opt.id}
                      type="button"
                      onClick={() => {
                        setActionType(opt.id);
                        setActionFeedback('');
                      }}
                      className={`p-3.5 rounded-xl border text-left transition-colors ${
                        active
                          ? 'bg-[#F6F1E7] border-[#B38B52] text-[#17283E]'
                          : 'bg-[#F8F7F3] border-[#E8E4DC] text-[#697586] hover:text-[#17283E]'
                      }`}
                    >
                      <Icon className="w-4 h-4 text-[#B38B52]" />
                      <p className="mt-2 text-xs font-semibold text-[#17283E]">{opt.label}</p>
                    </button>
                  );
                })}
              </div>

              <div>
                <label htmlFor="case-action-detail" className="block text-xs font-semibold text-[#17283E] mb-1.5">
                  Details for this action
                </label>
                <textarea
                  id="case-action-detail"
                  rows={4}
                  value={actionDetail}
                  onChange={(e) => {
                    setActionDetail(e.target.value);
                    if (actionError) setActionError('');
                  }}
                  placeholder="Enter additional facts, correction details, or reason for reopening…"
                  className="w-full p-3.5 rounded-xl bg-[#F8F7F3] border border-[#E8E4DC] text-sm text-[#17283E] focus:bg-white focus:border-[#17283E] focus:outline-none"
                />
                {actionError && (
                  <p role="alert" className="mt-1.5 text-xs font-medium text-[#B94B47] flex items-center gap-1.5">
                    <AlertCircle className="w-3.5 h-3.5" />
                    {actionError}
                  </p>
                )}
              </div>

              {actionFeedback && (
                <div role="status" className="p-3.5 rounded-xl bg-[#EDF6F4] border border-[#287B69]/30 text-xs text-[#287B69] flex items-start gap-2">
                  <ShieldCheck className="w-4 h-4 shrink-0 mt-0.5" />
                  <span>{actionFeedback}</span>
                </div>
              )}

              <button
                type="submit"
                className="inline-flex items-center gap-2 px-6 min-h-[44px] rounded-xl bg-[#17283E] hover:bg-[#293D53] text-white text-xs sm:text-sm font-semibold"
              >
                <span>Record Action</span>
              </button>
            </form>
          )}
        </div>
      </div>
    </div>
  );
};
