import React, { useState } from 'react';
import { ChevronDown, PhoneCall } from 'lucide-react';
import { LanguageCode } from '../../types/cipher';
import { EditorialArrival } from '../components/motion/EditorialArrival';
import { EMERGENCY_INFO } from '../config/runtimeConfig';
import { CITIZEN_COPY } from '../i18n/citizenCopy';

interface HelpPageProps {
  language: LanguageCode;
}

export const HelpPage: React.FC<HelpPageProps> = ({ language }) => {
  const copy = CITIZEN_COPY[language].pages;
  const [openIndex, setOpenIndex] = useState<number | null>(0);

  return (
    <section aria-labelledby="help-heading" className="max-w-[820px] space-y-10 pb-8">
      <EditorialArrival
        titleId="help-heading"
        title={copy.helpTitle}
        subtitle={copy.helpSubtitle}
      />

      {/* Distinct horizontal emergency assistance callout (verified 112 ERSS) */}
      <div className="py-5 px-5 sm:px-6 rounded-[var(--citizen-radius-lg)] bg-[var(--citizen-surface)] border border-[var(--citizen-border)] border-l-[3px] border-l-[var(--citizen-error-text)] flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div className="space-y-1.5 citizen-reading-measure">
          <div className="flex items-center gap-2.5 text-[var(--citizen-error-text)] font-heading font-bold text-base devanagari-safe">
            <PhoneCall className="w-5 h-5 shrink-0" aria-hidden="true" />
            <h2>{copy.helpEmergencyTitle}</h2>
          </div>
          <p className="text-sm text-[var(--citizen-text-secondary)] leading-relaxed devanagari-safe">
            {copy.helpEmergencyBody}
          </p>
        </div>

        <a
          href={EMERGENCY_INFO.telHref}
          className="inline-flex items-center justify-center gap-2 px-4 min-h-[44px] rounded-[var(--citizen-radius-md)] border border-[var(--citizen-error-border)] bg-[var(--citizen-error-bg)] hover:bg-[#f7e5e4] text-[var(--citizen-error-text)] text-sm font-semibold shrink-0 transition-colors devanagari-safe"
        >
          <PhoneCall className="w-4 h-4" aria-hidden="true" />
          <span>{copy.helpDialLabel}</span>
        </a>
      </div>

      {/* Editorial FAQ Disclosure List (replaces stacked generic cards) */}
      <div className="space-y-4">
        <h2 className="citizen-eyebrow devanagari-safe">{copy.helpFaqHeading}</h2>

        <div className="divide-y divide-[var(--citizen-border)] border-y border-[var(--citizen-border)]">
          {copy.helpFaqs.map((item, idx) => {
            const isOpen = openIndex === idx;
            const panelId = `cipher-help-faq-panel-${idx}`;
            return (
              <div key={item.q} className="py-1">
                <button
                  type="button"
                  aria-expanded={isOpen}
                  aria-controls={panelId}
                  onClick={() => setOpenIndex(isOpen ? null : idx)}
                  className="w-full py-4 flex items-center justify-between gap-4 text-left font-heading text-[15px] sm:text-base font-bold text-[var(--citizen-navy)] hover:text-[var(--citizen-navy-hover)] transition-colors devanagari-safe"
                >
                  <span>{item.q}</span>
                  <ChevronDown
                    className={`w-4 h-4 shrink-0 text-[var(--citizen-brass-text)] transition-transform duration-[180ms] ${
                      isOpen ? 'rotate-180' : ''
                    }`}
                    aria-hidden="true"
                  />
                </button>
                {isOpen && (
                  <div
                    id={panelId}
                    className="pb-4 pr-6 text-sm text-[var(--citizen-text-secondary)] leading-[1.7] citizen-reading-measure devanagari-safe"
                  >
                    {item.a}
                  </div>
                )}
              </div>
            );
          })}
        </div>
      </div>
    </section>
  );
};

export default HelpPage;
