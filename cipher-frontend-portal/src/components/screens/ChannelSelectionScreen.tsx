import React, { useState } from 'react';
import {
  MessageCircle,
  Mic,
  FileImage,
  PhoneCall,
  Mail,
  ArrowRight,
  Lock,
  Phone,
  Check,
  Copy,
  X,
  Shield,
} from 'lucide-react';
import { ChannelId, LanguageCode, ReportStep } from '../../types/cipher';
import { UI_COPY } from '../../data/translations';
import { JaaliAccentMotif, WhatsAppLineIcon } from '../BrandMark';

interface ChannelSelectionScreenProps {
  language: LanguageCode;
  selectedChannel: ChannelId;
  draftId: string;
  onSelectChannel: (channel: ChannelId) => void;
  onNavigateStep: (step: ReportStep) => void;
}

interface ChannelCardConfig {
  id: ChannelId;
  title: string;
  description: string;
  badge?: string;
  icon: React.ReactNode;
  targetStep?: ReportStep;
}

export const ChannelSelectionScreen: React.FC<ChannelSelectionScreenProps> = ({
  language,
  selectedChannel,
  draftId,
  onSelectChannel,
  onNavigateStep,
}) => {
  const copy = UI_COPY[language];
  const [assistedModalChannel, setAssistedModalChannel] = useState<ChannelId | null>(null);
  const [copiedCode, setCopiedCode] = useState(false);

  const channels: ChannelCardConfig[] = [
    {
      id: 'ai-chat',
      title: 'AI Chat',
      description: 'Describe the incident in a natural conversation.',
      badge: copy.recommended,
      icon: <MessageCircle className="w-5 h-5" />,
      targetStep: 'ai-chat',
    },
    {
      id: 'voice-report',
      title: 'Voice Report',
      description: 'Speak in your preferred language: Marathi, Hindi or English.',
      icon: <Mic className="w-5 h-5" />,
      targetStep: 'voice-report',
    },
    {
      id: 'evidence-first',
      title: 'Upload Evidence',
      description: 'Start by sharing photographs, videos or documents.',
      icon: <FileImage className="w-5 h-5" />,
      targetStep: 'evidence-upload',
    },
    {
      id: 'phone-assistance',
      title: 'Phone Assistance',
      description: 'Report through an integrated AI voice service.',
      icon: <PhoneCall className="w-5 h-5" />,
    },
    {
      id: 'whatsapp',
      title: 'Continue on WhatsApp',
      description: 'Report or continue an existing draft through WhatsApp.',
      icon: <WhatsAppLineIcon className="w-5 h-5" />,
    },
    {
      id: 'email',
      title: 'Report via Email',
      description: 'Send your complaint and evidence through email.',
      icon: <Mail className="w-5 h-5" />,
    },
  ];

  const handleCardActivate = (card: ChannelCardConfig) => {
    onSelectChannel(card.id);
    if (card.targetStep) {
      onNavigateStep(card.targetStep);
    } else {
      setAssistedModalChannel(card.id);
    }
  };

  const handleCopyDraftCode = () => {
    navigator.clipboard?.writeText(draftId);
    setCopiedCode(true);
    setTimeout(() => setCopiedCode(false), 2000);
  };

  return (
    <section
      aria-labelledby="channel-selection-heading"
      className="max-w-[1160px] mx-auto px-4 sm:px-6 lg:px-8 py-8 sm:py-12"
    >
      {/* Editorial Header */}
      <div className="max-w-2xl">
        <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-[#EAE6DE]/75 border border-[#E8E4DC] text-xs font-medium text-[#17283E] mb-4">
          <Shield className="w-3.5 h-3.5 text-[#B38B52]" />
          <span className="devanagari-safe">{copy.tagline}</span>
        </div>

        <h1
          id="channel-selection-heading"
          className="font-heading text-[28px] sm:text-[36px] font-bold text-[#17283E] leading-tight devanagari-safe"
        >
          {copy.channelHeading}
        </h1>
        <p className="mt-2.5 text-[15px] sm:text-base text-[#697586] leading-relaxed devanagari-safe">
          {copy.channelSubheading}
        </p>
      </div>

      {/* 6 Reporting Method Cards — 12-col responsive grid (3 cols desktop, 2 cols tablet, 1 col mobile) */}
      <div className="mt-8 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4 sm:gap-5">
        {channels.map((card) => {
          const isSelected = selectedChannel === card.id;

          return (
            <div
              key={card.id}
              role="button"
              tabIndex={0}
              aria-pressed={isSelected}
              onClick={() => handleCardActivate(card)}
              onKeyDown={(e) => {
                if (e.key === 'Enter' || e.key === ' ') {
                  e.preventDefault();
                  handleCardActivate(card);
                }
              }}
              className={`group relative flex flex-col justify-between p-6 rounded-2xl bg-white border transition-all duration-200 text-left min-h-[196px] select-none ${
                isSelected
                  ? 'border-[#B38B52] ring-1 ring-[#B38B52]/40 shadow-[0_8px_24px_rgba(179,139,82,0.09)]'
                  : 'border-[#E8E4DC] hover:border-[#B38B52]/65 hover:-translate-y-0.5 hover:shadow-[0_10px_24px_rgba(23,40,62,0.06)]'
              }`}
            >
              {/* Top Row: Minimal Line Icon + Badge / Selected Indicator */}
              <div>
                <div className="flex items-start justify-between gap-3">
                  <div
                    className={`w-11 h-11 rounded-xl flex items-center justify-center border transition-colors ${
                      isSelected
                        ? 'bg-[#F6F1E7] border-[#B38B52]/45 text-[#17283E]'
                        : 'bg-[#F8F7F3] border-[#E8E4DC] text-[#17283E] group-hover:bg-[#EAE6DE]/65'
                    }`}
                  >
                    {card.icon}
                  </div>

                  <div className="flex items-center gap-2">
                    {card.badge && (
                      <span className="inline-flex items-center px-2.5 py-1 rounded-full text-[11px] font-semibold bg-[#F6F1E7] text-[#8A6836] border border-[#B38B52]/35 devanagari-safe">
                        {card.badge}
                      </span>
                    )}
                    {isSelected && (
                      <span
                        title="Selected channel"
                        className="w-6 h-6 rounded-full bg-[#17283E] text-white flex items-center justify-center"
                      >
                        <Check className="w-3.5 h-3.5" />
                      </span>
                    )}
                  </div>
                </div>

                {/* Title & Description */}
                <h2 className="mt-5 font-heading text-[18px] font-bold text-[#17283E] leading-snug">
                  {card.title}
                </h2>
                <p className="mt-1.5 text-sm text-[#697586] leading-relaxed">
                  {card.description}
                </p>
              </div>

              {/* Bottom Navigation Footer inside card */}
              <div className="mt-5 pt-3.5 border-t border-[#E8E4DC]/65 flex items-center justify-between text-xs font-semibold text-[#17283E]">
                <span className="text-[#697586] group-hover:text-[#17283E] transition-colors">
                  {isSelected ? 'Selected method • Open' : 'Start or continue'}
                </span>
                <span className="inline-flex items-center justify-center w-7 h-7 rounded-lg bg-[#F8F7F3] group-hover:bg-[#17283E] group-hover:text-white transition-all">
                  <ArrowRight className="w-4 h-4 transition-transform group-hover:translate-x-0.5" />
                </span>
              </div>
            </div>
          );
        })}
      </div>

      {/* Assisted Channel Drawer / Card for Phone Assistance, WhatsApp, or Email */}
      {assistedModalChannel && (
        <div
          role="dialog"
          aria-modal="false"
          aria-label="Channel Continuity Details"
          className="mt-6 rounded-2xl bg-white border border-[#B38B52] p-5 sm:p-6 shadow-[0_12px_32px_rgba(23,40,62,0.08)]"
        >
          <div className="flex items-start justify-between gap-4">
            <div>
              <span className="inline-flex items-center px-2.5 py-0.5 rounded-md text-[11px] font-semibold bg-[#F6F1E7] text-[#8A6836] border border-[#B38B52]/30">
                Multi-Channel Draft Sync
              </span>
              <h3 className="mt-2 font-heading text-lg font-bold text-[#17283E]">
                {assistedModalChannel === 'phone-assistance' &&
                  'Report via CIPHER Toll-Free AI Voice Helpline'}
                {assistedModalChannel === 'whatsapp' &&
                  'Continue Securely on Official CIPHER WhatsApp'}
                {assistedModalChannel === 'email' &&
                  'Submit or Attach Evidence via Structured Email'}
              </h3>
              <p className="mt-1 text-sm text-[#697586] max-w-2xl">
                {assistedModalChannel === 'phone-assistance' &&
                  'Call 1800-112-4400 (available in Marathi, Hindi & English) and quote your draft code below so your spoken statement links directly to this session.'}
                {assistedModalChannel === 'whatsapp' &&
                  'Message verified handle +91 20 2612 0100 with your session draft ID. Any voice notes or photos shared there will appear in your portal draft before final confirmation.'}
                {assistedModalChannel === 'email' &&
                  'Send your narrative and attachments to intake@cipher-portal.in with your draft ID in the subject line. You will receive a link to verify and confirm your report.'}
              </p>
            </div>
            <button
              type="button"
              onClick={() => setAssistedModalChannel(null)}
              aria-label="Close channel instructions"
              className="w-10 h-10 rounded-xl border border-[#E8E4DC] flex items-center justify-center text-[#697586] hover:text-[#17283E]"
            >
              <X className="w-4 h-4" />
            </button>
          </div>

          <div className="mt-4 flex flex-wrap items-center justify-between gap-3 pt-4 border-t border-[#E8E4DC]">
            <div className="flex items-center gap-2.5">
              <span className="text-xs text-[#697586]">Session Draft Reference:</span>
              <code className="font-mono text-xs font-semibold px-2.5 py-1.5 rounded-lg bg-[#F8F7F3] border border-[#E8E4DC] text-[#17283E]">
                {draftId}
              </code>
              <button
                type="button"
                onClick={handleCopyDraftCode}
                className="inline-flex items-center gap-1.5 px-3 min-h-[38px] rounded-lg border border-[#E8E4DC] text-xs font-medium text-[#17283E] hover:bg-[#F8F7F3]"
              >
                {copiedCode ? <Check className="w-3.5 h-3.5 text-[#287B69]" /> : <Copy className="w-3.5 h-3.5" />}
                <span>{copiedCode ? 'Copied' : 'Copy Code'}</span>
              </button>
            </div>

            <div className="flex items-center gap-2.5">
              <button
                type="button"
                onClick={() => onNavigateStep('voice-report')}
                className="px-4 min-h-[42px] rounded-xl border border-[#E8E4DC] bg-white hover:bg-[#F8F7F3] text-xs font-semibold text-[#17283E]"
              >
                Use Browser Voice Instead
              </button>
              <button
                type="button"
                onClick={() => onNavigateStep('ai-chat')}
                className="px-4 min-h-[42px] rounded-xl bg-[#17283E] hover:bg-[#1F3552] text-xs font-semibold text-white inline-flex items-center gap-1.5"
              >
                <span>Continue in Web AI Chat</span>
                <ArrowRight className="w-3.5 h-3.5" />
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Subtle Architectural Divider */}
      <div className="my-8 flex justify-center">
        <JaaliAccentMotif />
      </div>

      {/* Visually Distinct Emergency Assistance Banner (restrained signal red accent, not aggressive block) */}
      <div
        role="region"
        aria-label="Emergency services notice"
        className="rounded-2xl bg-white border border-[#E8E4DC] border-l-4 border-l-[#B94B47] p-5 sm:px-6 sm:py-5 flex flex-col sm:flex-row sm:items-center justify-between gap-4"
      >
        <div className="flex items-start sm:items-center gap-3.5">
          <div className="w-11 h-11 rounded-xl bg-[#FCF3F2] border border-[#B94B47]/25 text-[#B94B47] flex items-center justify-center shrink-0">
            <Phone className="w-5 h-5" />
          </div>
          <div>
            <h2 className="font-heading text-base font-bold text-[#17283E] flex items-center gap-2 devanagari-safe">
              <span>{copy.emergencyTitle}</span>
              <span className="font-mono text-xs font-semibold px-2 py-0.5 rounded-md bg-[#FCF3F2] text-[#B94B47] border border-[#B94B47]/20">
                24×7 ERSS
              </span>
            </h2>
            <p className="text-sm text-[#697586] mt-0.5 devanagari-safe">
              {copy.emergencyBody}
            </p>
          </div>
        </div>

        <a
          href="tel:112"
          className="inline-flex items-center justify-center gap-2 px-4 min-h-[44px] rounded-xl border border-[#B94B47]/40 bg-[#FCF3F2] hover:bg-[#B94B47] hover:text-white text-[#B94B47] text-sm font-semibold transition-colors shrink-0"
        >
          <PhoneCall className="w-4 h-4" />
          <span>Dial 112</span>
        </a>
      </div>

      {/* Small Privacy Note */}
      <div className="mt-5 flex flex-wrap items-center justify-between gap-3 text-xs text-[#697586] px-1">
        <div className="flex items-center gap-2">
          <Lock className="w-3.5 h-3.5 text-[#287B69] shrink-0" />
          <span className="devanagari-safe">{copy.privacySaved}</span>
        </div>
        <span className="font-mono text-[11px] text-[#697586]">
          Session Reference: {draftId}
        </span>
      </div>
    </section>
  );
};
