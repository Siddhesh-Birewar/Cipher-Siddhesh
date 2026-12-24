import React from 'react';
import { AlertTriangle, CheckCircle2, ExternalLink, ShieldAlert } from 'lucide-react';
import type { CybercrimeSchemaSnapshot } from '../services/live/portalApiClient';

interface CybercrimeSchemaPreviewCardProps {
  snapshot: CybercrimeSchemaSnapshot;
}

const SOURCE_STYLE: Record<string, string> = {
  CITIZEN_PROVIDED: 'bg-[#ECF6F3] text-[#1E6354] border-[#B7DCD2]',
  EVIDENCE_EXTRACTED: 'bg-[#EEF2F7] text-[#1F3552] border-[#C6D1E0]',
  AI_DERIVED: 'bg-[#FDF4DE] text-[#8A6836] border-[#EAD3A0]',
  EXTERNALLY_VERIFIED: 'bg-[#ECF6F3] text-[#1E6354] border-[#B7DCD2]',
};

export const CybercrimeSchemaPreviewCard: React.FC<CybercrimeSchemaPreviewCardProps> = ({
  snapshot,
}) => {
  const { readiness, ncrp_package, provenance } = snapshot;
  const provEntries = Object.values(provenance || {});

  return (
    <section className="pb-5 border-b border-[var(--citizen-border)] space-y-3">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <span className="citizen-eyebrow block text-[10px]">
            Cybercrime Subcategory Blueprint · {snapshot.schema_version}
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

      {/* 6-dimension readiness grid */}
      <div className="grid grid-cols-2 sm:grid-cols-3 gap-2 text-[11.5px]">
        <div className="rounded-lg border border-[#EAE6DE] bg-[#FBF9F4] p-2">
          <p className="font-mono text-[9.5px] uppercase text-[#697586]">CIPHER Registration</p>
          <p className="font-semibold text-[#17283E] mt-0.5">
            {readiness.internal_registration_ready ? 'Ready' : 'Needs details'}
          </p>
        </div>
        <div className="rounded-lg border border-[#EAE6DE] bg-[#FBF9F4] p-2">
          <p className="font-mono text-[9.5px] uppercase text-[#697586]">Evidence</p>
          <p className="font-semibold text-[#17283E] mt-0.5">{readiness.evidence_availability}</p>
        </div>
        <div className="rounded-lg border border-[#EAE6DE] bg-[#FBF9F4] p-2">
          <p className="font-mono text-[9.5px] uppercase text-[#697586]">Confirmation</p>
          <p className="font-semibold text-[#17283E] mt-0.5">
            {readiness.citizen_confirmation_status}
          </p>
        </div>
        <div className="rounded-lg border border-[#EAE6DE] bg-[#FBF9F4] p-2">
          <p className="font-mono text-[9.5px] uppercase text-[#697586]">Investigation Info</p>
          <p className="font-semibold text-[#17283E] mt-0.5">
            {readiness.optional_investigation_pct}%
          </p>
        </div>
        <div className="rounded-lg border border-[#EAE6DE] bg-[#FBF9F4] p-2 col-span-2">
          <p className="font-mono text-[9.5px] uppercase text-[#697586]">NCRP Readiness</p>
          <p className="font-semibold text-[#17283E] mt-0.5">
            {readiness.ncrp_reporting_readiness.replace(/_/g, ' ')}
          </p>
        </div>
      </div>

      {/* Conflicts warning */}
      {readiness.conflicts.length > 0 && (
        <div className="rounded-xl border border-[#E7C6C4] bg-[#FCF3F2] p-3 text-xs text-[#8B2F2B] space-y-1">
          <p className="font-semibold inline-flex items-center gap-1.5">
            <ShieldAlert className="w-3.5 h-3.5" />
            Please confirm conflicting details before submitting:
          </p>
          <ul className="list-disc pl-5 space-y-0.5">
            {readiness.conflicts.map((c, idx) => (
              <li key={`${c.field_key}-${idx}`}>
                <span className="font-mono">{c.field_key}</span>: {c.reason}
              </li>
            ))}
          </ul>
        </div>
      )}

      {/* Transactions table (financial cybercrime) */}
      {ncrp_package.transactions.length > 0 && (
        <div className="rounded-xl border border-[#E8E4DC] bg-white overflow-x-auto">
          <div className="px-3 py-2 border-b border-[#EFECE4] bg-[#FBF9F4] flex items-center justify-between text-[11px]">
            <span className="font-mono uppercase tracking-[0.1em] text-[#8A6836] font-semibold">
              Reported Transactions ({readiness.transaction_count})
            </span>
            <span className="font-mono font-bold text-[#17283E]">
              Total: ₹{readiness.total_reported_loss.toLocaleString()}
            </span>
          </div>
          <table className="w-full text-left text-[11.5px]">
            <thead className="bg-[#F8F7F3] text-[#5C6778] font-mono text-[10px]">
              <tr>
                <th className="px-2.5 py-1.5">Date</th>
                <th className="px-2.5 py-1.5">Amount</th>
                <th className="px-2.5 py-1.5">Ref / UTR</th>
                <th className="px-2.5 py-1.5">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#EFECE4]">
              {ncrp_package.transactions.map((tx, idx) => (
                <tr key={idx}>
                  <td className="px-2.5 py-1.5 font-mono">{tx.transaction_date || '—'}</td>
                  <td className="px-2.5 py-1.5 font-mono">
                    {tx.amount != null ? `${tx.currency || 'INR'} ${tx.amount}` : '—'}
                  </td>
                  <td className="px-2.5 py-1.5 font-mono">{tx.transaction_id_or_utr || '—'}</td>
                  <td className="px-2.5 py-1.5">{tx.transaction_status || 'UNKNOWN'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {/* Field Provenance chips */}
      {provEntries.length > 0 && (
        <div className="space-y-1.5">
          <p className="font-mono text-[10px] uppercase tracking-[0.1em] text-[#697586]">
            Field Source & Confirmation
          </p>
          <div className="flex flex-wrap gap-1.5">
            {provEntries.map((p) => (
              <span
                key={p.field_key}
                className={`inline-flex items-center gap-1 rounded-md border px-2 py-0.5 text-[10.5px] font-mono ${
                  p.state === 'CONFLICT'
                    ? 'bg-[#FCF3F2] text-[#8B2F2B] border-[#E7C6C4]'
                    : SOURCE_STYLE[p.source] || 'bg-[#F3F1EC] text-[#4F5D71] border-[#DCD6C9]'
                }`}
              >
                {p.field_key.replace(/_/g, ' ')} · {p.source.replace(/_/g, ' ')}
              </span>
            ))}
          </div>
        </div>
      )}

      {/* Honest NCRP manual-submission package notice */}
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
          {ncrp_package.disclaimer} Helpline: <strong>{ncrp_package.helpline}</strong>.
        </p>
      </div>
    </section>
  );
};
