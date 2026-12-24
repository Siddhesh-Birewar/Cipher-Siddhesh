import React, { useState } from 'react';
import {
  Copy,
  Check,
  Download,
  ArrowRight,
  Info,
  Clock,
  Building2,
  FileCheck2,
  PlusCircle,
} from 'lucide-react';
import { LanguageCode, SubmittedReport } from '../../types/cipher';
import { UI_COPY } from '../../data/translations';
import { JaaliAccentMotif, SuccessEmblemIllustration } from '../BrandMark';

interface SubmissionSuccessScreenProps {
  language: LanguageCode;
  submittedReport: SubmittedReport;
  onTrackReport: () => void;
  onStartNewReport: () => void;
}

export const SubmissionSuccessScreen: React.FC<SubmissionSuccessScreenProps> = ({
  language,
  submittedReport,
  onTrackReport,
  onStartNewReport,
}) => {
  const copy = UI_COPY[language];
  const [copiedId, setCopiedId] = useState(false);
  const [downloadedAck, setDownloadedAck] = useState(false);

  const handleCopyId = () => {
    navigator.clipboard?.writeText(submittedReport.referenceId);
    setCopiedId(true);
    setTimeout(() => setCopiedId(false), 2200);
  };

  const handleDownloadAcknowledgement = () => {
    const lines = [
      '====================================================================',
      'CIPHER — CITIZEN GRIEVANCE SUBMISSION ACKNOWLEDGEMENT',
      'Criminal Intelligence, Processing, Handling & Evidence Response',
      '====================================================================',
      '',
      `Reference ID        : ${submittedReport.referenceId}`,
      `Submission Date     : ${submittedReport.submittedDate}`,
      `Submission Time     : ${submittedReport.submittedTime}`,
      `Initial Status      : ${submittedReport.status}`,
      `Preliminary Routing : ${submittedReport.department}`,
      '',
      '--- CITIZEN-CONFIRMED SUMMARY ---',
      `Proposed Category   : ${submittedReport.draftSnapshot.category.value}`,
      `Incident Location   : ${submittedReport.draftSnapshot.location.value}`,
      `Incident Date/Time  : ${submittedReport.draftSnapshot.date.value}, ${submittedReport.draftSnapshot.time.value}`,
      `Description         : ${submittedReport.draftSnapshot.description.value}`,
      `Attached Files      : ${submittedReport.evidenceCount}`,
      '',
      'IMPORTANT PROCEDURAL NOTICE:',
      'This CIPHER acknowledgement confirms digital registration of your',
      'grievance on the Citizen Portal. It is NOT an automatic First',
      'Information Report (FIR) and does not by itself signify that a',
      'formal criminal investigation has commenced.',
      '====================================================================',
    ].join('\n');

    const blob = new Blob([lines], { type: 'text/plain;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = `${submittedReport.referenceId}-Acknowledgement.txt`;
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
    URL.revokeObjectURL(url);
    setDownloadedAck(true);
    setTimeout(() => setDownloadedAck(false), 3000);
  };

  return (
    <section
      aria-labelledby="submission-success-heading"
      className="max-w-[820px] mx-auto px-4 sm:px-6 lg:px-8 py-9 sm:py-12"
    >
      <div className="bg-white rounded-2xl border border-[#E8E4DC] shadow-[0_8px_30px_rgba(23,40,62,0.04)] p-6 sm:p-10">
        {/* Centered Emblem & Heading */}
        <div className="text-center max-w-xl mx-auto">
          <SuccessEmblemIllustration />

          <h1
            id="submission-success-heading"
            className="mt-5 font-heading text-[26px] sm:text-[32px] font-bold text-[#17283E] leading-tight devanagari-safe"
          >
            {copy.successHeading}
          </h1>
          <p className="mt-2 text-[15px] text-[#697586] devanagari-safe">
            {copy.successSubheading}
          </p>
        </div>

        {/* Reference ID & Official Metadata Card */}
        <div className="mt-8 rounded-2xl bg-[#F8F7F3] border border-[#E8E4DC] p-5 sm:p-6">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-5 border-b border-[#E8E4DC]">
            <div>
              <span className="text-xs font-medium text-[#697586] uppercase tracking-wider">
                Unique Report Reference ID
              </span>
              <div className="mt-1 font-mono text-2xl sm:text-[26px] font-semibold text-[#17283E] tracking-tight">
                {submittedReport.referenceId}
              </div>
            </div>

            <button
              type="button"
              onClick={handleCopyId}
              className="inline-flex items-center justify-center gap-2 px-4 min-h-[44px] rounded-xl bg-white hover:bg-[#EAE6DE]/70 border border-[#E8E4DC] text-xs font-semibold text-[#17283E] transition-colors shrink-0"
            >
              {copiedId ? (
                <>
                  <Check className="w-4 h-4 text-[#287B69]" />
                  <span className="text-[#287B69]">Reference ID Copied</span>
                </>
              ) : (
                <>
                  <Copy className="w-4 h-4 text-[#B38B52]" />
                  <span>Copy Reference ID</span>
                </>
              )}
            </button>
          </div>

          <dl className="mt-5 grid grid-cols-1 sm:grid-cols-2 gap-4 text-sm">
            <div>
              <dt className="text-xs text-[#697586]">Submission date & time</dt>
              <dd className="mt-1 font-mono text-[13px] font-medium text-[#17283E]">
                {submittedReport.submittedDate} • {submittedReport.submittedTime}
              </dd>
            </div>

            <div>
              <dt className="text-xs text-[#697586]">Initial status</dt>
              <dd className="mt-1">
                <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-semibold bg-[#EDF6F4] text-[#287B69]">
                  <span className="w-1.5 h-1.5 rounded-full bg-[#287B69]" />
                  {submittedReport.status}
                </span>
              </dd>
            </div>

            <div className="sm:col-span-2">
              <dt className="text-xs text-[#697586]">Preliminary routing desk</dt>
              <dd className="mt-1 text-sm font-medium text-[#17283E] flex items-center gap-2">
                <Building2 className="w-4 h-4 text-[#B38B52] shrink-0" />
                <span>{submittedReport.department}</span>
              </dd>
            </div>
          </dl>
        </div>

        {/* Mandatory Procedural & Legal Clarity Notice (Not automatically an FIR) */}
        <div
          role="note"
          className="mt-6 p-4 sm:p-5 rounded-2xl bg-[#F6F1E7]/75 border border-[#B38B52]/40 flex items-start gap-3"
        >
          <Info className="w-5 h-5 text-[#8A6836] shrink-0 mt-0.5" />
          <div className="text-xs sm:text-[13px] text-[#17283E] leading-relaxed">
            <strong className="font-semibold block mb-0.5">
              Important Procedural Clarification
            </strong>
            This acknowledgement confirms that your grievance has been registered on CIPHER for official review.{' '}
            <span className="text-[#697586]">
              It is not automatically a First Information Report (FIR), nor proof that a formal criminal investigation has commenced. If an in-person signature or statutory FIR registration is required, the reviewing officer will notify you through your selected channels.
            </span>
          </div>
        </div>

        {/* Next Steps */}
        <div className="mt-7">
          <h2 className="font-heading text-base font-bold text-[#17283E] mb-3.5">
            What Happens Next
          </h2>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3.5">
            <div className="p-4 rounded-xl bg-[#F8F7F3] border border-[#E8E4DC]">
              <div className="flex items-center gap-2 text-xs font-semibold text-[#17283E]">
                <FileCheck2 className="w-4 h-4 text-[#287B69]" />
                <span>1. Intake Verification</span>
              </div>
              <p className="mt-1.5 text-xs text-[#697586] leading-relaxed">
                A nodal desk officer reviews your statement and any attached files for jurisdiction.
              </p>
            </div>

            <div className="p-4 rounded-xl bg-[#F8F7F3] border border-[#E8E4DC]">
              <div className="flex items-center gap-2 text-xs font-semibold text-[#17283E]">
                <Clock className="w-4 h-4 text-[#B38B52]" />
                <span>2. Status Updates</span>
              </div>
              <p className="mt-1.5 text-xs text-[#697586] leading-relaxed">
                You will receive updates in your preferred language whenever an officer acts or requests clarification.
              </p>
            </div>

            <div className="p-4 rounded-xl bg-[#F8F7F3] border border-[#E8E4DC]">
              <div className="flex items-center gap-2 text-xs font-semibold text-[#17283E]">
                <PlusCircle className="w-4 h-4 text-[#17283E]" />
                <span>3. Add Details Anytime</span>
              </div>
              <p className="mt-1.5 text-xs text-[#697586] leading-relaxed">
                Found an IMEI receipt or CCTV clip later? Attach supplemental files via Track Report.
              </p>
            </div>
          </div>
        </div>

        <div className="my-7 flex justify-center">
          <JaaliAccentMotif />
        </div>

        {/* Primary & Secondary CTAs */}
        <div className="flex flex-col sm:flex-row items-stretch sm:items-center justify-center gap-3.5">
          <button
            type="button"
            onClick={onTrackReport}
            className="inline-flex items-center justify-center gap-2 px-7 min-h-[48px] rounded-xl bg-[#17283E] hover:bg-[#1F3552] text-white text-sm font-semibold transition-colors devanagari-safe"
          >
            <span>{copy.trackReportCta}</span>
            <ArrowRight className="w-4 h-4" />
          </button>

          <button
            type="button"
            onClick={handleDownloadAcknowledgement}
            className="inline-flex items-center justify-center gap-2 px-6 min-h-[48px] rounded-xl bg-white hover:bg-[#F8F7F3] border border-[#E8E4DC] text-sm font-semibold text-[#17283E] transition-colors devanagari-safe"
          >
            {downloadedAck ? (
              <>
                <Check className="w-4 h-4 text-[#287B69]" />
                <span className="text-[#287B69]">Acknowledgement Downloaded</span>
              </>
            ) : (
              <>
                <Download className="w-4 h-4 text-[#B38B52]" />
                <span>{copy.downloadAckCta}</span>
              </>
            )}
          </button>
        </div>

        <div className="mt-6 text-center space-y-2">
          <p className="text-xs text-[#697586]">
            You can continue tracking your report from the CIPHER Citizen Portal.
          </p>
          <button
            type="button"
            onClick={onStartNewReport}
            className="text-xs font-semibold text-[#17283E] underline underline-offset-4 hover:text-[#B38B52]"
          >
            Start another incident report
          </button>
        </div>
      </div>
    </section>
  );
};
