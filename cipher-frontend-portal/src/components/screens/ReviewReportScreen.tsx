import React, { useState } from 'react';
import {
  Pencil,
  Check,
  ArrowLeft,
  ShieldCheck,
  Sparkles,
  AlertCircle,
  FileCheck,
  Loader2,
  Lock,
} from 'lucide-react';
import {
  EvidenceItem,
  FieldOrigin,
  IncidentDraft,
  LanguageCode,
  ReportStep,
} from '../../types/cipher';
import { LANGUAGES, UI_COPY } from '../../data/translations';

interface ReviewReportScreenProps {
  language: LanguageCode;
  draft: IncidentDraft;
  evidenceItems: EvidenceItem[];
  onUpdateDraftField: (
    field: keyof Pick<
      IncidentDraft,
      'category' | 'location' | 'date' | 'time' | 'description' | 'additionalInfo'
    >,
    value: string,
    origin?: FieldOrigin
  ) => void;
  onUpdateContactPrefs: (prefs: IncidentDraft['contactPreference']) => void;
  onNavigateStep: (step: ReportStep) => void;
  onConfirmSubmit: () => void;
}

export const ReviewReportScreen: React.FC<ReviewReportScreenProps> = ({
  language,
  draft,
  evidenceItems,
  onUpdateDraftField,
  onUpdateContactPrefs,
  onNavigateStep,
  onConfirmSubmit,
}) => {
  const copy = UI_COPY[language];
  const [isConfirmedChecked, setIsConfirmedChecked] = useState(false);
  const [showValidationHint, setShowValidationHint] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [editingSection1, setEditingSection1] = useState(false);
  const [editingAdditional, setEditingAdditional] = useState(false);

  // Local inline edit buffers for Section 1
  const [locBuf, setLocBuf] = useState(draft.location.value);
  const [dateBuf, setDateBuf] = useState(draft.date.value);
  const [timeBuf, setTimeBuf] = useState(draft.time.value);
  const [descBuf, setDescBuf] = useState(draft.description.value);
  const [addInfoBuf, setAddInfoBuf] = useState(
    draft.additionalInfo.origin === 'pending' ? '' : draft.additionalInfo.value
  );

  const completedEvidence = evidenceItems.filter((e) => e.status === 'complete');

  const missingItems: string[] = [];
  if (completedEvidence.length === 0) {
    missingItems.push(
      'Supporting photographs or purchase receipts (Optional — can also be shared later during review)'
    );
  }
  if (draft.additionalInfo.origin === 'pending' || draft.additionalInfo.value === 'Pending.') {
    missingItems.push(
      'Device serial / IMEI or witness details (Optional — helpful if available)'
    );
  }

  const saveSection1Edits = () => {
    onUpdateDraftField('location', locBuf.trim() || draft.location.value, 'confirmed');
    onUpdateDraftField('date', dateBuf.trim() || draft.date.value, 'confirmed');
    onUpdateDraftField('time', timeBuf.trim() || draft.time.value, 'confirmed');
    onUpdateDraftField('description', descBuf.trim() || draft.description.value, 'confirmed');
    setEditingSection1(false);
  };

  const saveAdditionalEdits = () => {
    if (addInfoBuf.trim()) {
      onUpdateDraftField('additionalInfo', addInfoBuf.trim(), 'confirmed');
    }
    setEditingAdditional(false);
  };

  const handleTriggerSubmit = () => {
    if (!isConfirmedChecked) {
      setShowValidationHint(true);
      return;
    }
    setShowValidationHint(false);
    setIsSubmitting(true);
    setTimeout(() => {
      setIsSubmitting(false);
      onConfirmSubmit();
    }, 1150);
  };

  const prefLangLabel =
    LANGUAGES.find((l) => l.code === draft.contactPreference.preferredLanguage)
      ?.nativeLabel || 'English';

  return (
    <section
      aria-labelledby="review-report-heading"
      className="max-w-[960px] mx-auto px-4 sm:px-6 lg:px-8 py-8 sm:py-10 pb-28 sm:pb-12"
    >
      {/* Page Heading */}
      <div className="max-w-2xl mb-8">
        <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-[#EAE6DE] text-xs font-semibold text-[#17283E] mb-3">
          Mandatory Citizen Verification Stage
        </span>
        <h1
          id="review-report-heading"
          className="font-heading text-[26px] sm:text-[34px] font-bold text-[#17283E] leading-tight devanagari-safe"
        >
          {copy.reviewHeading}
        </h1>
        <p className="mt-2 text-[15px] text-[#697586] leading-relaxed devanagari-safe">
          {copy.reviewSubheading}
        </p>
      </div>

      <div className="space-y-6">
        {/* SECTION 1 — Incident Details */}
        <div className="bg-white rounded-2xl border border-[#E8E4DC] p-6 sm:p-7">
          <div className="flex items-center justify-between gap-4 pb-4 border-b border-[#E8E4DC]">
            <div>
              <span className="font-mono text-[11px] uppercase tracking-wider text-[#697586]">
                Section 01
              </span>
              <h2 className="font-heading text-lg font-bold text-[#17283E]">
                Incident Details
              </h2>
            </div>

            {!editingSection1 ? (
              <button
                type="button"
                onClick={() => setEditingSection1(true)}
                className="inline-flex items-center gap-1.5 px-3.5 min-h-[40px] rounded-xl border border-[#E8E4DC] bg-[#F8F7F3] hover:bg-[#EAE6DE] text-xs font-semibold text-[#17283E] transition-colors"
              >
                <Pencil className="w-3.5 h-3.5" />
                <span>Edit</span>
              </button>
            ) : (
              <button
                type="button"
                onClick={saveSection1Edits}
                className="inline-flex items-center gap-1.5 px-4 min-h-[40px] rounded-xl bg-[#17283E] text-white text-xs font-semibold"
              >
                <Check className="w-3.5 h-3.5" />
                <span>Save Changes</span>
              </button>
            )}
          </div>

          {editingSection1 ? (
            <div className="mt-5 grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div>
                <label className="block text-xs font-medium text-[#697586] mb-1">
                  Incident Date
                </label>
                <input
                  type="text"
                  value={dateBuf}
                  onChange={(e) => setDateBuf(e.target.value)}
                  className="w-full min-h-[42px] px-3.5 rounded-xl bg-[#F8F7F3] border border-[#E8E4DC] text-sm text-[#17283E]"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-[#697586] mb-1">
                  Approximate Time
                </label>
                <input
                  type="text"
                  value={timeBuf}
                  onChange={(e) => setTimeBuf(e.target.value)}
                  className="w-full min-h-[42px] px-3.5 rounded-xl bg-[#F8F7F3] border border-[#E8E4DC] text-sm text-[#17283E]"
                />
              </div>
              <div className="sm:col-span-2">
                <label className="block text-xs font-medium text-[#697586] mb-1">
                  Location
                </label>
                <input
                  type="text"
                  value={locBuf}
                  onChange={(e) => setLocBuf(e.target.value)}
                  className="w-full min-h-[42px] px-3.5 rounded-xl bg-[#F8F7F3] border border-[#E8E4DC] text-sm text-[#17283E]"
                />
              </div>
              <div className="sm:col-span-2">
                <label className="block text-xs font-medium text-[#697586] mb-1">
                  Incident Description
                </label>
                <textarea
                  rows={3}
                  value={descBuf}
                  onChange={(e) => setDescBuf(e.target.value)}
                  className="w-full p-3.5 rounded-xl bg-[#F8F7F3] border border-[#E8E4DC] text-sm text-[#17283E]"
                />
              </div>
            </div>
          ) : (
            <dl className="mt-5 grid grid-cols-1 sm:grid-cols-2 gap-x-8 gap-y-5">
              <div>
                <dt className="text-xs font-medium text-[#697586]">Incident type</dt>
                <dd className="mt-1 text-sm font-semibold text-[#17283E] flex items-center gap-2">
                  <span>{draft.category.value}</span>
                  {draft.category.origin === 'proposed' && (
                    <span className="px-2 py-0.5 rounded-md text-[10.5px] font-semibold bg-[#F6F1E7] text-[#8A6836] border border-[#B38B52]/30">
                      AI Suggested
                    </span>
                  )}
                </dd>
              </div>

              <div>
                <dt className="text-xs font-medium text-[#697586]">Date and time</dt>
                <dd className="mt-1 text-sm font-semibold text-[#17283E]">
                  {draft.date.value} • {draft.time.value}
                </dd>
              </div>

              <div className="sm:col-span-2">
                <dt className="text-xs font-medium text-[#697586]">Location</dt>
                <dd className="mt-1 text-sm font-semibold text-[#17283E]">
                  {draft.location.value}
                </dd>
              </div>

              <div className="sm:col-span-2 pt-3 border-t border-[#E8E4DC]/70">
                <dt className="text-xs font-medium text-[#697586]">Incident description</dt>
                <dd className="mt-1.5 text-[14.5px] text-[#17283E] leading-relaxed devanagari-safe">
                  {draft.description.value}
                </dd>
              </div>
            </dl>
          )}
        </div>

        {/* SECTION 2 — Supporting Information */}
        <div className="bg-white rounded-2xl border border-[#E8E4DC] p-6 sm:p-7">
          <div className="flex items-center justify-between gap-4 pb-4 border-b border-[#E8E4DC]">
            <div>
              <span className="font-mono text-[11px] uppercase tracking-wider text-[#697586]">
                Section 02
              </span>
              <h2 className="font-heading text-lg font-bold text-[#17283E]">
                Supporting Information
              </h2>
            </div>

            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={() => setEditingAdditional((p) => !p)}
                className="inline-flex items-center gap-1.5 px-3.5 min-h-[40px] rounded-xl border border-[#E8E4DC] bg-[#F8F7F3] hover:bg-[#EAE6DE] text-xs font-semibold text-[#17283E]"
              >
                <Pencil className="w-3.5 h-3.5" />
                <span>{editingAdditional ? 'Cancel' : 'Edit Notes'}</span>
              </button>
              <button
                type="button"
                onClick={() => onNavigateStep('evidence-upload')}
                className="inline-flex items-center gap-1.5 px-3.5 min-h-[40px] rounded-xl border border-[#E8E4DC] bg-white hover:bg-[#F8F7F3] text-xs font-semibold text-[#17283E]"
              >
                <span>Manage Files</span>
              </button>
            </div>
          </div>

          <div className="mt-5 space-y-5">
            {/* Evidence Attachments */}
            <div>
              <h3 className="text-xs font-medium text-[#697586]">Evidence attachments</h3>
              {completedEvidence.length === 0 ? (
                <p className="mt-1 text-sm text-[#697586] italic">
                  No supporting files attached yet.
                </p>
              ) : (
                <ul className="mt-2 space-y-2">
                  {completedEvidence.map((item) => (
                    <li
                      key={item.id}
                      className="flex flex-wrap items-center justify-between gap-2 p-3 rounded-xl bg-[#F8F7F3] border border-[#E8E4DC] text-sm"
                    >
                      <div className="flex items-center gap-2.5 min-w-0">
                        <FileCheck className="w-4 h-4 text-[#287B69] shrink-0" />
                        <span className="font-medium text-[#17283E] truncate">
                          {item.name}
                        </span>
                        <span className="font-mono text-xs text-[#697586]">
                          ({item.sizeLabel})
                        </span>
                      </div>
                      {item.citizenDescription && (
                        <span className="text-xs text-[#697586]">
                          “{item.citizenDescription}”
                        </span>
                      )}
                    </li>
                  ))}
                </ul>
              )}
            </div>

            {/* Additional Information */}
            <div className="pt-4 border-t border-[#E8E4DC]/70">
              <h3 className="text-xs font-medium text-[#697586]">Additional information</h3>
              {editingAdditional ? (
                <div className="mt-2 flex flex-col sm:flex-row gap-2">
                  <input
                    type="text"
                    value={addInfoBuf}
                    onChange={(e) => setAddInfoBuf(e.target.value)}
                    placeholder="Add handset model, IMEI, witness details, or other context..."
                    className="flex-1 min-h-[42px] px-3.5 rounded-xl bg-[#F8F7F3] border border-[#E8E4DC] text-sm text-[#17283E]"
                  />
                  <button
                    type="button"
                    onClick={saveAdditionalEdits}
                    className="px-4 min-h-[42px] rounded-xl bg-[#17283E] text-white text-xs font-semibold"
                  >
                    Save Note
                  </button>
                </div>
              ) : (
                <p className="mt-1 text-sm text-[#17283E] devanagari-safe">
                  {draft.additionalInfo.value}
                </p>
              )}
            </div>

            {/* Contact Preferences */}
            <div className="pt-4 border-t border-[#E8E4DC]/70">
              <div className="flex flex-wrap items-center justify-between gap-2 mb-2.5">
                <h3 className="text-xs font-medium text-[#697586]">
                  Contact preferences for status updates
                </h3>
                <span className="text-xs text-[#697586]">
                  Preferred language:{' '}
                  <strong className="text-[#17283E] devanagari-safe">{prefLangLabel}</strong>
                </span>
              </div>

              <div className="flex flex-wrap gap-2.5">
                {(
                  [
                    { key: 'sms', label: `SMS (${draft.contactPreference.phone})` },
                    { key: 'whatsapp', label: 'Official WhatsApp Updates' },
                    { key: 'email', label: `Email (${draft.contactPreference.emailAddress})` },
                  ] as const
                ).map((ch) => {
                  const active = draft.contactPreference[ch.key];
                  return (
                    <button
                      key={ch.key}
                      type="button"
                      role="checkbox"
                      aria-checked={active}
                      onClick={() =>
                        onUpdateContactPrefs({
                          ...draft.contactPreference,
                          [ch.key]: !active,
                        })
                      }
                      className={`inline-flex items-center gap-2 px-3.5 min-h-[40px] rounded-xl border text-xs font-medium transition-colors ${
                        active
                          ? 'bg-[#EDF6F4] border-[#287B69]/40 text-[#17283E] font-semibold'
                          : 'bg-[#F8F7F3] border-[#E8E4DC] text-[#697586]'
                      }`}
                    >
                      <span
                        className={`w-4 h-4 rounded flex items-center justify-center border ${
                          active
                            ? 'bg-[#287B69] border-[#287B69] text-white'
                            : 'bg-white border-[#697586]/50'
                        }`}
                      >
                        {active && <Check className="w-3 h-3" />}
                      </span>
                      <span>{ch.label}</span>
                    </button>
                  );
                })}
              </div>
            </div>
          </div>
        </div>

        {/* SECTION 3 — Report Summary */}
        <div className="bg-white rounded-2xl border border-[#E8E4DC] p-6 sm:p-7">
          <div className="flex items-center justify-between gap-4 pb-4 border-b border-[#E8E4DC]">
            <div>
              <span className="font-mono text-[11px] uppercase tracking-wider text-[#697586]">
                Section 03
              </span>
              <h2 className="font-heading text-lg font-bold text-[#17283E]">
                Report Summary & Routing Transparency
              </h2>
            </div>

            <button
              type="button"
              onClick={() => onNavigateStep('ai-chat')}
              className="inline-flex items-center gap-1.5 px-3.5 min-h-[40px] rounded-xl border border-[#E8E4DC] bg-[#F8F7F3] hover:bg-[#EAE6DE] text-xs font-semibold text-[#17283E]"
            >
              <Pencil className="w-3.5 h-3.5" />
              <span>Edit in Chat</span>
            </button>
          </div>

          <div className="mt-5 space-y-4">
            {/* AI-Suggested Category Clarification */}
            <div className="p-4 rounded-xl bg-[#F6F1E7]/75 border border-[#B38B52]/35 flex items-start gap-3">
              <Sparkles className="w-4 h-4 text-[#B38B52] shrink-0 mt-0.5" />
              <div className="text-sm">
                <p className="font-semibold text-[#17283E]">
                  AI-Suggested Administrative Category: {draft.category.value}
                </p>
                <p className="mt-1 text-xs text-[#697586] leading-relaxed">
                  This category is suggested solely to help route your grievance to the appropriate desk (Pune Station / Shivajinagar jurisdiction). It is not a legal determination or statutory section assignment.
                </p>
              </div>
            </div>

            {/* Missing / Optional Information */}
            <div>
              <h3 className="text-xs font-medium text-[#697586] mb-1.5">
                Optional / Missing information check
              </h3>
              {missingItems.length === 0 ? (
                <p className="text-sm text-[#287B69] font-medium flex items-center gap-1.5">
                  <ShieldCheck className="w-4 h-4" />
                  All primary and optional supporting details have been provided.
                </p>
              ) : (
                <ul className="space-y-1.5">
                  {missingItems.map((m, idx) => (
                    <li
                      key={idx}
                      className="flex items-start gap-2 text-xs text-[#697586]"
                    >
                      <AlertCircle className="w-3.5 h-3.5 text-[#C58A25] shrink-0 mt-0.5" />
                      <span>{m}</span>
                    </li>
                  ))}
                </ul>
              )}
            </div>

            {/* Relevant Privacy Information */}
            <div className="pt-3 border-t border-[#E8E4DC]/70 flex items-start gap-2.5 text-xs text-[#697586]">
              <Lock className="w-4 h-4 text-[#287B69] shrink-0 mt-0.5" />
              <p className="leading-relaxed">
                <strong className="text-[#17283E] font-semibold">Privacy & Data Handling:</strong>{' '}
                Your report, original uploaded files, and confirmation timestamp are encrypted and shared exclusively with authorized grievance redressal personnel. CIPHER never submits unconfirmed drafts.
              </p>
            </div>
          </div>
        </div>

        {/* MANDATORY CITIZEN CONFIRMATION CARD */}
        <div
          className={`rounded-2xl p-6 transition-colors border ${
            isConfirmedChecked
              ? 'bg-[#EDF6F4]/60 border-[#287B69]/45'
              : showValidationHint
              ? 'bg-[#FCF3F2]/60 border-[#B94B47]'
              : 'bg-white border-[#B38B52]/55'
          }`}
        >
          <label
            htmlFor="citizen-confirmation-checkbox"
            className="flex items-start gap-3.5 cursor-pointer select-none min-h-[44px]"
          >
            <div className="pt-0.5">
              <input
                id="citizen-confirmation-checkbox"
                type="checkbox"
                checked={isConfirmedChecked}
                onChange={(e) => {
                  setIsConfirmedChecked(e.target.checked);
                  if (e.target.checked) setShowValidationHint(false);
                }}
                className="sr-only"
              />
              <span
                aria-hidden="true"
                className={`w-6 h-6 rounded-lg flex items-center justify-center border-2 transition-colors ${
                  isConfirmedChecked
                    ? 'bg-[#17283E] border-[#17283E] text-white'
                    : 'bg-white border-[#17283E]/50'
                }`}
              >
                {isConfirmedChecked && <Check className="w-4 h-4 stroke-[2.5]" />}
              </span>
            </div>

            <div>
              <span className="font-heading text-[15px] font-bold text-[#17283E] leading-snug block devanagari-safe">
                {copy.confirmationStatement}
              </span>
              <span className="mt-1 block text-xs text-[#697586]">
                Explicit citizen confirmation is required before CIPHER registers your grievance.
              </span>
            </div>
          </label>

          {showValidationHint && !isConfirmedChecked && (
            <p
              role="alert"
              className="mt-3 text-xs font-semibold text-[#B94B47] flex items-center gap-1.5"
            >
              <AlertCircle className="w-4 h-4 shrink-0" />
              Please review and check the confirmation box above before submitting your report.
            </p>
          )}
        </div>

        {/* Primary & Secondary Action Bar (Sticky on Mobile, Inline on Desktop) */}
        <div className="fixed sm:static bottom-0 inset-x-0 z-30 bg-white sm:bg-transparent border-t sm:border-t-0 border-[#E8E4DC] p-4 sm:p-0 flex flex-col-reverse sm:flex-row items-stretch sm:items-center justify-between gap-3">
          <button
            type="button"
            disabled={isSubmitting}
            onClick={() => onNavigateStep('ai-chat')}
            className="inline-flex items-center justify-center gap-2 px-5 min-h-[48px] rounded-xl bg-white hover:bg-[#F8F7F3] border border-[#E8E4DC] text-sm font-semibold text-[#17283E] transition-colors devanagari-safe"
          >
            <ArrowLeft className="w-4 h-4" />
            <span>{copy.backToDetails}</span>
          </button>

          <button
            type="button"
            disabled={isSubmitting}
            onClick={handleTriggerSubmit}
            aria-disabled={!isConfirmedChecked || isSubmitting}
            className={`inline-flex items-center justify-center gap-2.5 px-8 min-h-[50px] rounded-xl text-sm font-semibold transition-all shadow-xs devanagari-safe ${
              isConfirmedChecked
                ? 'bg-[#17283E] hover:bg-[#1F3552] text-white'
                : 'bg-[#17283E]/75 hover:bg-[#17283E] text-white/95'
            }`}
          >
            {isSubmitting ? (
              <>
                <Loader2 className="w-4 h-4 animate-spin" />
                <span>Registering Report Securely...</span>
              </>
            ) : (
              <>
                <ShieldCheck className="w-4 h-4" />
                <span>{copy.confirmSubmit}</span>
              </>
            )}
          </button>
        </div>
      </div>
    </section>
  );
};
