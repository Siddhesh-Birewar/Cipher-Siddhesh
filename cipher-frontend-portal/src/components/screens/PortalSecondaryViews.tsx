import React, { useState } from 'react';
import {
  ArrowRight,
  Search,
  ShieldCheck,
  CheckCircle2,
  Clock,
  PhoneCall,
  Globe,
  FileText,
  Sparkles,
  HelpCircle,
  Lock,
} from 'lucide-react';
import {
  IncidentDraft,
  LanguageCode,
  PortalNotification,
  ReportStep,
  SubmittedReport,
  TopNavSection,
} from '../../types/cipher';
import { LANGUAGES, UI_COPY } from '../../data/translations';

/* ============================================================================
 * 1. CITIZEN PORTAL HOME VIEW (Prototype Start -> Report an Incident)
 * ========================================================================== */
interface HomeViewProps {
  language: LanguageCode;
  draft: IncidentDraft;
  submittedReport: SubmittedReport | null;
  onStartReporting: (step?: ReportStep) => void;
  onNavigateNav: (nav: TopNavSection) => void;
}

export const HomeView: React.FC<HomeViewProps> = ({
  language,
  draft,
  submittedReport,
  onStartReporting,
  onNavigateNav,
}) => {
  const copy = UI_COPY[language];

  return (
    <div className="max-w-[1200px] mx-auto px-4 sm:px-6 lg:px-8 py-10 sm:py-14 space-y-12">
      {/* Editorial Hero */}
      <section className="relative bg-white rounded-3xl border border-[#E8E4DC] p-7 sm:p-12 overflow-hidden shadow-[0_8px_30px_rgba(23,40,62,0.03)]">
        <div className="max-w-3xl">
          <h1 className="font-heading text-[32px] sm:text-[46px] font-extrabold text-[#17283E] leading-[1.15] tracking-tight devanagari-safe">
            {copy.tagline}
          </h1>

          <p className="mt-4 text-base sm:text-lg text-[#697586] leading-relaxed max-w-2xl">
            Report criminal incidents calmly in English, हिन्दी, or मराठी. CIPHER helps structure your statement, preserve original evidence, and track official progress—while keeping every word subject to your confirmation.
          </p>

          <div className="mt-8 flex flex-wrap items-center gap-3.5">
            <button
              type="button"
              onClick={() => onStartReporting('channel-selection')}
              className="inline-flex items-center justify-center gap-2.5 px-7 min-h-[50px] rounded-xl bg-[#17283E] hover:bg-[#1F3552] text-white text-sm font-semibold transition-colors shadow-xs devanagari-safe"
            >
              <span>{copy.nav.report}</span>
              <ArrowRight className="w-4 h-4" />
            </button>

            <button
              type="button"
              onClick={() => onNavigateNav('grievances')}
              className="inline-flex items-center justify-center gap-2 px-6 min-h-[50px] rounded-xl bg-[#F8F7F3] hover:bg-[#EAE6DE] border border-[#E8E4DC] text-sm font-semibold text-[#17283E] transition-colors devanagari-safe"
            >
              <Search className="w-4 h-4 text-[#B38B52]" />
              <span>{copy.nav.grievances}</span>
            </button>
          </div>
        </div>

        {/* Resume Active Draft Strip */}
        <div className="mt-10 pt-7 border-t border-[#E8E4DC] flex flex-wrap items-center justify-end gap-2.5">
          {submittedReport && (
            <button
              type="button"
              onClick={() => onNavigateNav('grievances')}
              className="px-3.5 min-h-[40px] rounded-xl bg-[#EDF6F4] text-[#287B69] text-xs font-semibold"
            >
              View {submittedReport.referenceId}
            </button>
          )}
          <button
            type="button"
            onClick={() => onStartReporting('ai-chat')}
            className="inline-flex items-center gap-1.5 px-4 min-h-[40px] rounded-xl border border-[#B38B52]/50 bg-[#F6F1E7] hover:bg-[#EAE6DE] text-xs font-semibold text-[#17283E]"
          >
            <span>Resume AI Conversation</span>
            <ArrowRight className="w-3.5 h-3.5" />
          </button>
        </div>
      </section>

      {/* Three Core Citizen Commitments */}
      <section className="grid grid-cols-1 md:grid-cols-3 gap-5">
        <div className="bg-white rounded-2xl border border-[#E8E4DC] p-6">
          <div className="w-10 h-10 rounded-xl bg-[#F8F7F3] border border-[#E8E4DC] flex items-center justify-center text-[#17283E]">
            <Globe className="w-5 h-5 text-[#B38B52]" />
          </div>
          <h2 className="mt-4 font-heading text-base font-bold text-[#17283E]">
            Speak or Type Naturally
          </h2>
          <p className="mt-1.5 text-sm text-[#697586] leading-relaxed">
            Communicate in Marathi, Hindi, or English without needing to know legal sections or technical terminology.
          </p>
        </div>

        <div className="bg-white rounded-2xl border border-[#E8E4DC] p-6">
          <div className="w-10 h-10 rounded-xl bg-[#F8F7F3] border border-[#E8E4DC] flex items-center justify-center text-[#17283E]">
            <ShieldCheck className="w-5 h-5 text-[#287B69]" />
          </div>
          <h2 className="mt-4 font-heading text-base font-bold text-[#17283E]">
            Citizen-Confirmed Accuracy
          </h2>
          <p className="mt-1.5 text-sm text-[#697586] leading-relaxed">
            AI suggestions are clearly marked as proposed. Nothing is submitted without your review and explicit confirmation.
          </p>
        </div>

        <div className="bg-white rounded-2xl border border-[#E8E4DC] p-6">
          <div className="w-10 h-10 rounded-xl bg-[#F8F7F3] border border-[#E8E4DC] flex items-center justify-center text-[#17283E]">
            <Lock className="w-5 h-5 text-[#17283E]" />
          </div>
          <h2 className="mt-4 font-heading text-base font-bold text-[#17283E]">
            Unaltered Evidence Custody
          </h2>
          <p className="mt-1.5 text-sm text-[#697586] leading-relaxed">
            Uploaded photographs, receipts, and voice recordings are preserved in original form with timestamped logs.
          </p>
        </div>
      </section>
    </div>
  );
};

/* ============================================================================
 * 2. TRACK REPORT VIEW (Destination from Screen 07 "Track My Report")
 * ========================================================================== */
interface TrackReportViewProps {
  submittedReport: SubmittedReport | null;
  onOpenEvidenceUpload: () => void;
  onStartNewReport: () => void;
}

export const TrackReportView: React.FC<TrackReportViewProps> = ({
  submittedReport,
  onOpenEvidenceUpload,
  onStartNewReport,
}) => {
  const activeRef = submittedReport?.referenceId || 'CIP-2026-00125';
  const [queryId, setQueryId] = useState(activeRef);
  const [searchedId, setSearchedId] = useState(activeRef);

  const timeline = [
    {
      title: 'Grievance Registered by Citizen',
      time: submittedReport
        ? `${submittedReport.submittedDate} • ${submittedReport.submittedTime}`
        : '18 Apr 2026 • 10:42 IST',
      detail:
        'Citizen reviewed and explicitly confirmed incident report and supporting metadata.',
      status: 'done',
    },
    {
      title: 'Preliminary Jurisdiction & Category Verification',
      time: 'In Queue • Estimated within 24 hours',
      detail:
        'Assigned to Pune City Grievance Cell (Pune Station / Shivajinagar jurisdiction) for officer screening.',
      status: 'current',
    },
    {
      title: 'Officer Action / Citizen Communication',
      time: 'Upcoming',
      detail:
        'You will be notified via SMS/WhatsApp if additional details or an in-person FIR signature is required.',
      status: 'upcoming',
    },
  ];

  return (
    <div className="max-w-[920px] mx-auto px-4 sm:px-6 lg:px-8 py-9 sm:py-12 space-y-6">
      <div>
        <h1 className="font-heading text-[28px] sm:text-[34px] font-bold text-[#17283E]">
          Track Grievance Status
        </h1>
        <p className="mt-1.5 text-sm sm:text-base text-[#697586]">
          Enter your CIPHER reference ID to view real-time administrative review milestones.
        </p>
      </div>

      {/* Lookup Bar */}
      <form
        onSubmit={(e) => {
          e.preventDefault();
          if (queryId.trim()) setSearchedId(queryId.trim().toUpperCase());
        }}
        className="bg-white rounded-2xl border border-[#E8E4DC] p-4 flex flex-col sm:flex-row gap-3"
      >
        <div className="flex-1 relative">
          <label htmlFor="track-ref-input" className="sr-only">
            Reference ID
          </label>
          <input
            id="track-ref-input"
            type="text"
            value={queryId}
            onChange={(e) => setQueryId(e.target.value)}
            placeholder="e.g., CIP-2026-00125"
            className="w-full min-h-[46px] px-4 rounded-xl bg-[#F8F7F3] border border-[#E8E4DC] font-mono text-sm text-[#17283E] focus:bg-white focus:border-[#17283E] focus:outline-none"
          />
        </div>
        <button
          type="submit"
          className="inline-flex items-center justify-center gap-2 px-6 min-h-[46px] rounded-xl bg-[#17283E] hover:bg-[#1F3552] text-white text-sm font-semibold"
        >
          <Search className="w-4 h-4" />
          <span>Check Status</span>
        </button>
      </form>

      {/* Status Detail Card */}
      <div className="bg-white rounded-2xl border border-[#E8E4DC] p-6 sm:p-8 space-y-6">
        <div className="flex flex-wrap items-start justify-between gap-4 pb-5 border-b border-[#E8E4DC]">
          <div>
            <span className="text-xs text-[#697586]">Grievance Reference</span>
            <h2 className="font-mono text-2xl font-semibold text-[#17283E] mt-0.5">
              {searchedId}
            </h2>
            <p className="text-xs text-[#697586] mt-1">
              Location: Pune Station bus stop • Proposed Routing: Property / Theft Desk
            </p>
          </div>
          <span className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full text-xs font-semibold bg-[#EDF6F4] text-[#287B69]">
            <span className="w-2 h-2 rounded-full bg-[#287B69]" />
            Registered — Pending Preliminary Review
          </span>
        </div>

        {/* Transparent Step-by-Step Timeline */}
        <div className="space-y-5">
          {timeline.map((item, idx) => (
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
                {idx < timeline.length - 1 && (
                  <div className="w-px h-12 bg-[#E8E4DC] my-1" />
                )}
              </div>

              <div className="pb-2">
                <h3 className="font-heading text-sm font-bold text-[#17283E]">
                  {item.title}
                </h3>
                <p className="font-mono text-[11px] text-[#697586] mt-0.5">{item.time}</p>
                <p className="text-sm text-[#697586] mt-1 leading-relaxed">{item.detail}</p>
              </div>
            </div>
          ))}
        </div>

        {/* Procedural Clarity & Supplemental Action */}
        <div className="pt-5 border-t border-[#E8E4DC] flex flex-wrap items-center justify-between gap-3">
          <p className="text-xs text-[#697586] max-w-lg">
            Note: Digital registration on CIPHER is an official grievance intake record and does not automatically constitute a statutory FIR until verified by the competent officer.
          </p>

          <div className="flex items-center gap-2.5">
            <button
              type="button"
              onClick={onOpenEvidenceUpload}
              className="px-4 min-h-[42px] rounded-xl bg-[#F8F7F3] hover:bg-[#EAE6DE] border border-[#E8E4DC] text-xs font-semibold text-[#17283E]"
            >
              + Add Supplemental Evidence
            </button>
            <button
              type="button"
              onClick={onStartNewReport}
              className="px-4 min-h-[42px] rounded-xl bg-[#17283E] text-white text-xs font-semibold"
            >
              New Report
            </button>
          </div>
        </div>
      </div>
    </div>
  );
};

/* ============================================================================
 * 3. AWARENESS & HELP VIEWS
 * ========================================================================== */
export const AwarenessView: React.FC<{ onStartReport: () => void }> = ({
  onStartReport,
}) => (
  <div className="max-w-[1040px] mx-auto px-4 sm:px-6 lg:px-8 py-10 space-y-8">
    <div className="max-w-2xl">
      <h1 className="font-heading text-[28px] sm:text-[34px] font-bold text-[#17283E]">
        Citizen Safety & Reporting Awareness
      </h1>
      <p className="mt-2 text-sm sm:text-base text-[#697586]">
        Practical steps to protect yourself immediately after an incident before or alongside filing your CIPHER report.
      </p>
    </div>

    <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
      <div className="bg-white rounded-2xl border border-[#E8E4DC] border-l-4 border-l-[#B94B47] p-6">
        <div className="flex items-center gap-2.5 text-[#B94B47] font-heading font-bold text-base">
          <PhoneCall className="w-5 h-5" />
          <h2>Life-Threatening Emergencies: Dial 112</h2>
        </div>
        <p className="mt-2 text-sm text-[#697586] leading-relaxed">
          If an incident is currently unfolding, someone is injured, or you are in physical danger, call India’s Emergency Response Support System (112) immediately rather than filling out an online report.
        </p>
      </div>

      <div className="bg-white rounded-2xl border border-[#E8E4DC] p-6">
        <h2 className="font-heading font-bold text-base text-[#17283E]">
          Lost or Stolen Mobile Handset Checklist
        </h2>
        <p className="mt-2 text-sm text-[#697586] leading-relaxed">
          1. Request your telecom carrier to block your SIM card and UPI-linked access immediately.
          <br />
          2. Keep your 15-digit IMEI number (printed on the retail box or GST invoice) handy to include in your CIPHER report and CEIR handset block request.
        </p>
      </div>

      <div className="bg-white rounded-2xl border border-[#E8E4DC] p-6">
        <h2 className="font-heading font-bold text-base text-[#17283E]">
          Preserving Digital & Photographic Evidence
        </h2>
        <p className="mt-2 text-sm text-[#697586] leading-relaxed">
          Upload original image files or PDF statements rather than cropped screenshots whenever possible. CIPHER retains the unaltered file alongside your description.
        </p>
      </div>

      <div className="bg-white rounded-2xl border border-[#E8E4DC] p-6 flex flex-col justify-between">
        <div>
          <h2 className="font-heading font-bold text-base text-[#17283E]">
            Ready to document a non-emergency grievance?
          </h2>
          <p className="mt-2 text-sm text-[#697586]">
            Start in Marathi, Hindi, or English using chat, voice, or evidence upload.
          </p>
        </div>
        <button
          type="button"
          onClick={onStartReport}
          className="mt-4 self-start inline-flex items-center gap-2 px-5 min-h-[44px] rounded-xl bg-[#17283E] text-white text-xs font-semibold"
        >
          <span>Report an Incident</span>
          <ArrowRight className="w-3.5 h-3.5" />
        </button>
      </div>
    </div>
  </div>
);

export const HelpView: React.FC = () => {
  const faqs = [
    {
      q: 'Do I need to know legal sections (BNS / IPC) to report an incident?',
      a: 'No. Simply describe what happened in your own words by typing or speaking. CIPHER extracts key details into a structured draft and suggests an administrative routing category that remains subject to officer review.',
    },
    {
      q: 'Does CIPHER submit anything automatically using AI?',
      a: 'Never. Every AI-extracted field or media summary is clearly marked as Proposed/Unverified. You can edit any field and must review and check an explicit confirmation statement before submission.',
    },
    {
      q: 'Is a CIPHER Reference ID the same as an FIR?',
      a: 'No. Your CIPHER Reference ID (for example, CIP-2026-00125) acknowledges that your grievance has been officially registered for preliminary review. If statutory FIR registration or an in-person signature is required, the assigned officer will guide you.',
    },
    {
      q: 'Can I switch from Voice to AI Chat without losing my progress?',
      a: 'Yes. Your draft is auto-saved across channels within your session so you can record a voice statement, refine details in chat, and attach documents seamlessly.',
    },
  ];

  return (
    <div className="max-w-[960px] mx-auto px-4 sm:px-6 lg:px-8 py-10 space-y-6">
      <div>
        <h1 className="font-heading text-[28px] sm:text-[34px] font-bold text-[#17283E]">
          Help, Safety & Transparency
        </h1>
        <p className="mt-1.5 text-sm sm:text-base text-[#697586]">
          Emergency guidance, evidence preservation tips, and how CIPHER safeguards your agency and privacy.
        </p>
      </div>

      <div className="bg-white rounded-2xl border border-[#E8E4DC] border-l-4 border-l-[#B94B47] p-6">
        <div className="flex items-center gap-2.5 text-[#B94B47] font-heading font-bold text-base">
          <PhoneCall className="w-5 h-5" />
          <h2>Life-Threatening Emergencies in India: Dial 112</h2>
        </div>
        <p className="mt-2 text-sm text-[#697586] leading-relaxed">
          If an incident is currently unfolding, someone is injured, or you are in physical danger, call India’s Emergency Response Support System (112) immediately rather than filling out an online report.
        </p>
      </div>

      <div className="space-y-4">
        {faqs.map((item, idx) => (
          <div
            key={idx}
            className="bg-white rounded-2xl border border-[#E8E4DC] p-6"
          >
            <h2 className="font-heading text-base font-bold text-[#17283E] flex items-start gap-2.5">
              <HelpCircle className="w-5 h-5 text-[#B38B52] shrink-0 mt-0.5" />
              <span>{item.q}</span>
            </h2>
            <p className="mt-2 pl-7 text-sm text-[#697586] leading-relaxed">
              {item.a}
            </p>
          </div>
        ))}
      </div>
    </div>
  );
};

/* ============================================================================
 * 3B. NOTIFICATIONS & CITIZEN PROFILE VIEWS
 * ========================================================================== */
export const NotificationsView: React.FC<{
  notifications: PortalNotification[];
  onMarkAllRead: () => void;
  onOpenGrievance: () => void;
}> = ({ notifications, onMarkAllRead, onOpenGrievance }) => {
  const [filter, setFilter] = useState<'all' | 'official' | 'draft'>('all');
  const filtered = notifications.filter((n) => (filter === 'all' ? true : n.kind === filter));

  return (
    <div className="max-w-[920px] mx-auto px-4 sm:px-6 lg:px-8 py-10 space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="font-heading text-[28px] sm:text-[34px] font-bold text-[#17283E]">
            Notifications
          </h1>
          <p className="mt-1 text-sm text-[#697586]">
            Draft reminders, local submission records, and official department updates.
          </p>
        </div>
        <button
          type="button"
          onClick={onMarkAllRead}
          className="px-4 min-h-[40px] rounded-xl bg-white border border-[#E8E4DC] hover:border-[#B38B52] text-xs font-semibold text-[#17283E]"
        >
          Mark all as read
        </button>
      </div>

      <div className="flex gap-2">
        {(['all', 'official', 'draft'] as const).map((f) => (
          <button
            key={f}
            type="button"
            onClick={() => setFilter(f)}
            className={`px-3.5 py-2 rounded-xl text-xs font-semibold capitalize border ${
              filter === f
                ? 'bg-[#17283E] text-white border-[#17283E]'
                : 'bg-white text-[#697586] border-[#E8E4DC]'
            }`}
          >
            {f}
          </button>
        ))}
      </div>

      <div className="space-y-3">
        {filtered.length === 0 ? (
          <div className="p-8 rounded-2xl bg-white border border-[#E8E4DC] text-center text-sm text-[#697586]">
            No notifications in this category.
          </div>
        ) : (
          filtered.map((n) => (
            <div
              key={n.id}
              className={`p-5 rounded-2xl bg-white border transition-colors ${
                n.read ? 'border-[#E8E4DC]' : 'border-[#B38B52]/60 bg-[#F6F1E7]/30'
              }`}
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  {!n.read && <span className="w-2 h-2 rounded-full bg-[#B38B52]" />}
                  <h2 className="font-heading text-sm font-bold text-[#17283E]">{n.title}</h2>
                </div>
                <span className="font-mono text-[11px] text-[#697586]">{n.timestamp}</span>
              </div>
              <p className="mt-1.5 text-sm text-[#697586] leading-relaxed">{n.body}</p>
              {n.referenceId && (
                <button
                  type="button"
                  onClick={onOpenGrievance}
                  className="mt-3 inline-flex items-center gap-1.5 text-xs font-semibold text-[#17283E] underline underline-offset-4 hover:text-[#B38B52]"
                >
                  Open {n.referenceId} in Case Workspace
                </button>
              )}
            </div>
          ))
        )}
      </div>
    </div>
  );
};

export const ProfileView: React.FC<{
  language: LanguageCode;
  onChangeLanguage: (l: LanguageCode) => void;
  draft: IncidentDraft;
  onUpdateContactPrefs: (prefs: IncidentDraft['contactPreference']) => void;
}> = ({ language, onChangeLanguage, draft, onUpdateContactPrefs }) => {
  const [phone, setPhone] = useState(draft.contactPreference.phone);
  const [email, setEmail] = useState(draft.contactPreference.emailAddress);
  const [savedMsg, setSavedMsg] = useState('');

  const handleSave = (e: React.FormEvent) => {
    e.preventDefault();
    onUpdateContactPrefs({
      ...draft.contactPreference,
      phone: phone.trim() || draft.contactPreference.phone,
      emailAddress: email.trim() || draft.contactPreference.emailAddress,
      preferredLanguage: language,
    });
    setSavedMsg('Preferences saved locally in your session.');
    setTimeout(() => setSavedMsg(''), 3000);
  };

  return (
    <div className="max-w-[820px] mx-auto px-4 sm:px-6 lg:px-8 py-10 space-y-6">
      <div>
        <h1 className="font-heading text-[28px] sm:text-[34px] font-bold text-[#17283E]">
          Citizen Profile & Preferences
        </h1>
        <p className="mt-1 text-sm text-[#697586]">
          Manage your preferred language and status-update channels.
        </p>
      </div>

      <form onSubmit={handleSave} className="bg-white rounded-2xl border border-[#E8E4DC] p-6 sm:p-8 space-y-6">
        <div className="flex items-center gap-4 pb-5 border-b border-[#E8E4DC]">
          <div className="w-12 h-12 rounded-2xl bg-[#EAE6DE] text-[#17283E] font-heading font-bold text-base flex items-center justify-center border border-[#B38B52]/30">
            AK
          </div>
          <div>
            <p className="font-heading text-base font-bold text-[#17283E]">Aarav Kulkarni</p>
            <p className="text-xs text-[#287B69] font-medium flex items-center gap-1.5 mt-0.5">
              <ShieldCheck className="w-4 h-4" />
              Local Session Profile · Pune, Maharashtra
            </p>
          </div>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div>
            <label htmlFor="profile-phone" className="block text-xs font-semibold text-[#17283E] mb-1.5">
              Mobile Number (for SMS / WhatsApp)
            </label>
            <input
              id="profile-phone"
              type="text"
              value={phone}
              onChange={(e) => setPhone(e.target.value)}
              className="w-full min-h-[44px] px-3.5 rounded-xl bg-[#F8F7F3] border border-[#E8E4DC] font-mono text-sm text-[#17283E]"
            />
          </div>
          <div>
            <label htmlFor="profile-email" className="block text-xs font-semibold text-[#17283E] mb-1.5">
              Email Address
            </label>
            <input
              id="profile-email"
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className="w-full min-h-[44px] px-3.5 rounded-xl bg-[#F8F7F3] border border-[#E8E4DC] text-sm text-[#17283E]"
            />
          </div>
        </div>

        <div>
          <span className="block text-xs font-semibold text-[#17283E] mb-2">Preferred Language</span>
          <div className="flex flex-wrap gap-2">
            {LANGUAGES.map((l) => (
              <button
                key={l.code}
                type="button"
                onClick={() => onChangeLanguage(l.code)}
                className={`px-4 min-h-[42px] rounded-xl text-sm font-semibold border devanagari-safe ${
                  language === l.code
                    ? 'bg-[#17283E] text-white border-[#17283E]'
                    : 'bg-[#F8F7F3] text-[#17283E] border-[#E8E4DC]'
                }`}
              >
                {l.nativeLabel}
              </button>
            ))}
          </div>
        </div>

        {savedMsg && (
          <p role="status" className="text-xs font-semibold text-[#287B69]">
            {savedMsg}
          </p>
        )}

        <button
          type="submit"
          className="px-6 min-h-[44px] rounded-xl bg-[#17283E] hover:bg-[#293D53] text-white text-sm font-semibold"
        >
          Save Preferences
        </button>
      </form>
    </div>
  );
};
