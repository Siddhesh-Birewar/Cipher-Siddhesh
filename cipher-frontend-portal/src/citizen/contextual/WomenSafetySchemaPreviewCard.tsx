import React from 'react';
import { AlertTriangle, CheckCircle2, ExternalLink, Lock, PhoneCall, ShieldAlert } from 'lucide-react';
import type { WomenSafetySchemaSnapshot } from '../services/live/portalApiClient';

interface WomenSafetySchemaPreviewCardProps {
  snapshot: WomenSafetySchemaSnapshot;
}

export const WomenSafetySchemaPreviewCard: React.FC<WomenSafetySchemaPreviewCardProps> = ({
  snapshot,
}) => {
  const { readiness, ncrp_package } = snapshot;
  const { safety_context, safe_contact, restricted_evidence, child_safety_referral } = readiness;

  return (
    <section className="pb-5 border-b border-[var(--citizen-border)] space-y-3">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <span className="citizen-eyebrow block text-[10px]">
            Women Safety Blueprint · {snapshot.schema_version}
          </span>
          <h4 className="font-heading text-sm font-bold text-[var(--citizen-navy)] mt-0.5">
            {snapshot.display_name}
          </h4>
        </div>
        <span
          className={`inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 font-mono text-[10px] font-semibold ${
            readiness.internal_registration_ready
              ? 'bg-[#ECF6F3] text-[#1E6354] border-[#B7DCD2]'
              : 'bg-[#FDF4DE] text-[#8A6836] border-[#EAD3A0]'
          }`}
        >
          {readiness.internal_registration_ready ? (
            <CheckCircle2 className="w-3 h-3" />
          ) : (
            <AlertTriangle className="w-3 h-3" />
          )}
          {readiness.subcategory_completeness_pct}% Complete
        </span>
      </div>

      {/* Emergency safety-first advisory banner */}
      {safety_context.helplines_surfaced.length > 0 && (
        <div className="rounded-xl border border-[#E7C6C4] bg-[#FCF3F2] p-3 text-xs text-[#8B2F2B] space-y-1">
          <p className="font-semibold inline-flex items-center gap-1.5">
            <PhoneCall className="w-3.5 h-3.5" />
            {safety_context.emergency_pathway_triggered
              ? 'Immediate Safety Support (112 / 181)'
              : 'Official Support Helplines'}
          </p>
          <p className="leading-relaxed">{safety_context.advisory_message}</p>
        </div>
      )}

      {/* Child Safety safeguarding referral notice */}
      {child_safety_referral.referral_required && (
        <div className="rounded-xl border border-[#D8BD91] bg-[#FDF4DE] p-3 text-xs text-[#70521B] space-y-1">
          <p className="font-semibold inline-flex items-center gap-1.5">
            <ShieldAlert className="w-3.5 h-3.5" />
            Safeguarding Boundary Activated — Child Safety Review Required
          </p>
          <p className="leading-relaxed">{child_safety_referral.safe_routing_note}</p>
        </div>
      )}

      {/* Restricted evidence protection banner (never previews intimate media) */}
      {(restricted_evidence.intimate_media_involved ||
        restricted_evidence.quarantined_attachment_refs.length > 0) && (
        <div className="rounded-xl border border-[#C6D1E0] bg-[#EEF2F7] p-3 text-[11.5px] text-[#1F3552] space-y-1">
          <p className="font-semibold inline-flex items-center gap-1.5">
            <Lock className="w-3.5 h-3.5" />
            Restricted Evidence Protection Active
          </p>
          <p className="leading-relaxed">
            Intimate or explicit media is never required and is blocked from inline chat previews,
            ordinary AI/OCR processing, and automated notifications.
            {restricted_evidence.quarantined_attachment_refs.length > 0 && (
              <>
                {' '}
                <strong>{restricted_evidence.quarantined_attachment_refs.length}</strong>{' '}
                sensitive attachment(s) isolated for restricted specialist handling.
              </>
            )}
          </p>
        </div>
      )}

      {/* 9-dimension readiness grid */}
      <div className="grid grid-cols-2 sm:grid-cols-3 gap-2 text-[11.5px]">
        <div className="rounded-lg border border-[#EAE6DE] bg-[#FBF9F4] p-2">
          <p className="font-mono text-[9.5px] uppercase text-[#697586]">CIPHER Registration</p>
          <p className="font-semibold text-[#17283E] mt-0.5">
            {readiness.internal_registration_ready ? 'Ready' : 'Needs details'}
          </p>
        </div>
        <div className="rounded-lg border border-[#EAE6DE] bg-[#FBF9F4] p-2">
          <p className="font-mono text-[9.5px] uppercase text-[#697586]">Chronology</p>
          <p className="font-semibold text-[#17283E] mt-0.5">{readiness.chronology_completeness}</p>
        </div>
        <div className="rounded-lg border border-[#EAE6DE] bg-[#FBF9F4] p-2">
          <p className="font-mono text-[9.5px] uppercase text-[#697586]">Digital IDs</p>
          <p className="font-semibold text-[#17283E] mt-0.5">
            {readiness.digital_identity_availability.replace(/_/g, ' ')}
          </p>
        </div>
        <div className="rounded-lg border border-[#EAE6DE] bg-[#FBF9F4] p-2">
          <p className="font-mono text-[9.5px] uppercase text-[#697586]">Evidence</p>
          <p className="font-semibold text-[#17283E] mt-0.5">
            {readiness.evidence_availability.replace(/_/g, ' ')}
          </p>
        </div>
        <div className="rounded-lg border border-[#EAE6DE] bg-[#FBF9F4] p-2">
          <p className="font-mono text-[9.5px] uppercase text-[#697586]">Safe Contact</p>
          <p className="font-semibold text-[#17283E] mt-0.5">
            {safe_contact.preferred_channel.replace(/_/g, ' ')} · {safe_contact.current_channel_safe}
          </p>
        </div>
        <div className="rounded-lg border border-[#EAE6DE] bg-[#FBF9F4] p-2">
          <p className="font-mono text-[9.5px] uppercase text-[#697586]">Confirmation</p>
          <p className="font-semibold text-[#17283E] mt-0.5">
            {readiness.citizen_confirmation_status}
          </p>
        </div>
        <div className="rounded-lg border border-[#EAE6DE] bg-[#FBF9F4] p-2 col-span-2 sm:col-span-3">
          <p className="font-mono text-[9.5px] uppercase text-[#697586]">
            NCRP Manual Reporting Readiness
          </p>
          <p className="font-semibold text-[#17283E] mt-0.5">
            {readiness.ncrp_reporting_readiness.replace(/_/g, ' ')}
            {readiness.linked_online_fraud_activated ? ' · Financial extortion link active (1930)' : ''}
          </p>
        </div>
      </div>

      {/* Honest NCRP manual-submission notice */}
      <div className="rounded-xl border border-[#D8BD91]/70 bg-[#FBF8F1] p-3 text-[11.5px] text-[#4F5D71] space-y-1.5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <span className="font-mono text-[10px] font-semibold uppercase tracking-[0.12em] text-[#8A6836]">
            NCRP Package — Not Submitted Externally
          </span>
          <a
            href={ncrp_package.official_portal_url}
            target="_blank"
            rel="noreferrer"
            className="inline-flex items-center gap-1 font-medium text-[#17283E] hover:underline"
          >
            cybercrime.gov.in <ExternalLink className="w-3 h-3" />
          </a>
        </div>
        <p className="leading-relaxed">
          Mapped category: <strong className="text-[#17283E]">{ncrp_package.ncrp_category_mapping}</strong>.{' '}
          Route: <span className="font-mono text-[10.5px]">{ncrp_package.ncrp_route}</span>
          {ncrp_package.anonymous_route_eligible
            ? ' (NCRP anonymous reporting may be eligible for this category).'
            : ' (authenticated Report & Track or local police/181 route).'}
        </p>
        <p className="leading-relaxed">{ncrp_package.disclaimer}</p>
      </div>
    </section>
  );
};
