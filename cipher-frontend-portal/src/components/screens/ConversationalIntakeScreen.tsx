import React, { useState, useRef, useEffect } from 'react';
import {
  Send,
  Mic,
  Paperclip,
  CheckCircle2,
  MapPin,
  Calendar,
  Clock,
  FileText,
  FolderOpen,
  Info,
  Tag,
  Pencil,
  Check,
  X,
  ChevronUp,
  ChevronDown,
  ArrowRight,
  Sparkles,
  Square,
  Globe,
} from 'lucide-react';
import {
  ChatMessage,
  EvidenceItem,
  FieldOrigin,
  IncidentDraft,
  LanguageCode,
  ReportStep,
} from '../../types/cipher';
import { LANGUAGES, UI_COPY } from '../../data/translations';
import { CipherAssistantMark } from '../BrandMark';

interface ConversationalIntakeScreenProps {
  language: LanguageCode;
  onChangeLanguage: (lang: LanguageCode) => void;
  messages: ChatMessage[];
  onSendMessage: (text: string) => void;
  isAssistantTyping: boolean;
  draft: IncidentDraft;
  onUpdateDraftField: (
    field: keyof Pick<
      IncidentDraft,
      'category' | 'location' | 'date' | 'time' | 'description' | 'additionalInfo'
    >,
    value: string,
    origin?: FieldOrigin
  ) => void;
  evidenceItems: EvidenceItem[];
  onNavigateStep: (step: ReportStep) => void;
  onQuickAttachSample: () => void;
}

type EditableFieldKey =
  | 'category'
  | 'location'
  | 'date'
  | 'time'
  | 'description'
  | 'additionalInfo';

export const ConversationalIntakeScreen: React.FC<ConversationalIntakeScreenProps> = ({
  language,
  onChangeLanguage,
  messages,
  onSendMessage,
  isAssistantTyping,
  draft,
  onUpdateDraftField,
  evidenceItems,
  onNavigateStep,
  onQuickAttachSample,
}) => {
  const copy = UI_COPY[language];
  const [composerText, setComposerText] = useState('');
  const [inlineVoiceActive, setInlineVoiceActive] = useState(false);
  const [inlineVoiceSeconds, setInlineVoiceSeconds] = useState(0);
  const [editingField, setEditingField] = useState<EditableFieldKey | null>(null);
  const [editingValue, setEditingValue] = useState('');
  const [mobileSheetOpen, setMobileSheetOpen] = useState(false);

  const chatEndRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    chatEndRef.current?.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
  }, [messages.length, isAssistantTyping]);

  useEffect(() => {
    if (!inlineVoiceActive) {
      setInlineVoiceSeconds(0);
      return;
    }
    const interval = setInterval(() => {
      setInlineVoiceSeconds((s) => s + 1);
    }, 1000);
    return () => clearInterval(interval);
  }, [inlineVoiceActive]);

  const handleSubmitMessage = (e?: React.FormEvent) => {
    e?.preventDefault();
    const trimmed = composerText.trim();
    if (!trimmed) return;
    onSendMessage(trimmed);
    setComposerText('');
  };

  const handleFinishInlineVoice = () => {
    setInlineVoiceActive(false);
    const spokenByLang: Record<LanguageCode, string> = {
      en: 'It is a black Samsung Galaxy S23 handset. I have the purchase invoice and blocked my SIM immediately.',
      hi: 'यह काला सैमसंग गैलेक्सी S23 फ़ोन है। मेरे पास बिल है और मैंने तुरंत सिम ब्लॉक करवा दिया।',
      mr: 'हा काळा सॅमसंग गॅलेक्सी S23 फोन आहे. माझ्याकडे खरेदीची पावती आहे आणि मी लगेच सिम ब्लॉक केले.',
    };
    setComposerText(spokenByLang[language]);
  };

  const startEditing = (key: EditableFieldKey, currentVal: string) => {
    setEditingField(key);
    setEditingValue(currentVal);
  };

  const saveEditing = (key: EditableFieldKey) => {
    if (editingValue.trim()) {
      onUpdateDraftField(key, editingValue.trim(), 'confirmed');
    }
    setEditingField(null);
  };

  const uploadedCompleteCount = evidenceItems.filter((i) => i.status === 'complete').length;

  // Calculate draft completeness
  const fieldsList = [
    draft.category,
    draft.location,
    draft.date,
    draft.time,
    draft.description,
    draft.additionalInfo,
  ];
  const populatedFields =
    fieldsList.filter((f) => f.origin !== 'pending' && f.value !== 'Pending.').length +
    (uploadedCompleteCount > 0 ? 1 : 0);
  const totalFields = 7;
  const progressPercent = Math.min(100, Math.round((populatedFields / totalFields) * 100));

  const quickSuggestions: Record<LanguageCode, string[]> = {
    en: [
      'It is a black Samsung Galaxy S23; I have the IMEI & invoice.',
      'Two commuters nearby saw a person in a grey jacket run off.',
      'I want to upload the purchase bill now.',
    ],
    hi: [
      'फ़ोन काला सैमसंग S23 था, मेरे पास IMEI नंबर और बिल है।',
      'पुणे स्टेशन के प्लेटफ़ॉर्म 1 के बाहर बस स्टॉप पर हुआ।',
    ],
    mr: [
      'माझा फोन काळा सॅमसंग S23 होता, माझ्याकडे IMEI आणि बिल आहे.',
      'बस थांब्याजवळ सीसीटीव्ही कॅमेरा होता.',
    ],
  };

  const renderOriginBadge = (origin: FieldOrigin, isCategory = false) => {
    if (origin === 'confirmed') {
      return (
        <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md text-[10.5px] font-semibold bg-[#EDF6F4] text-[#287B69] border border-[#287B69]/20">
          <Check className="w-3 h-3" />
          Confirmed by you
        </span>
      );
    }
    if (origin === 'proposed') {
      return (
        <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md text-[10.5px] font-semibold bg-[#F6F1E7] text-[#8A6836] border border-[#B38B52]/35">
          <Sparkles className="w-2.5 h-2.5 text-[#B38B52]" />
          {isCategory ? 'Proposed • Not a legal finding' : 'AI Extracted'}
        </span>
      );
    }
    return (
      <span className="inline-flex items-center px-2 py-0.5 rounded-md text-[10.5px] font-medium bg-[#F8F7F3] text-[#697586] border border-[#E8E4DC]">
        Pending
      </span>
    );
  };

  const structuredRows: {
    key: EditableFieldKey;
    label: string;
    field: IncidentDraft[EditableFieldKey];
    icon: React.ReactNode;
    isCategory?: boolean;
  }[] = [
    {
      key: 'category',
      label: 'Incident category',
      field: draft.category,
      icon: <Tag className="w-4 h-4 text-[#B38B52]" />,
      isCategory: true,
    },
    {
      key: 'location',
      label: 'Incident location',
      field: draft.location,
      icon: <MapPin className="w-4 h-4 text-[#697586]" />,
    },
    {
      key: 'date',
      label: 'Incident date',
      field: draft.date,
      icon: <Calendar className="w-4 h-4 text-[#697586]" />,
    },
    {
      key: 'time',
      label: 'Incident time',
      field: draft.time,
      icon: <Clock className="w-4 h-4 text-[#697586]" />,
    },
    {
      key: 'description',
      label: 'Description',
      field: draft.description,
      icon: <FileText className="w-4 h-4 text-[#697586]" />,
    },
    {
      key: 'additionalInfo',
      label: 'Additional information',
      field: draft.additionalInfo,
      icon: <Info className="w-4 h-4 text-[#697586]" />,
    },
  ];

  const renderDraftPanelContent = () => (
    <div className="flex flex-col h-full">
      {/* Panel Header */}
      <div className="p-5 border-b border-[#E8E4DC] bg-white rounded-t-2xl">
        <div className="flex items-center justify-between gap-2">
          <h2 className="font-heading text-[17px] font-bold text-[#17283E] devanagari-safe">
            {copy.draftTitle}
          </h2>
          <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-[11px] font-semibold bg-[#EDF6F4] text-[#287B69] border border-[#287B69]/20">
            <CheckCircle2 className="w-3.5 h-3.5" />
            {copy.autoSaved}
          </span>
        </div>

        {/* Progress Indicator */}
        <div className="mt-3.5">
          <div className="flex items-center justify-between text-xs mb-1.5">
            <span className="font-medium text-[#17283E] devanagari-safe">
              {copy.reportTakingShape}
            </span>
            <span className="font-mono text-[11px] text-[#697586]">
              {populatedFields}/{totalFields} structured
            </span>
          </div>
          <div className="w-full h-1.5 rounded-full bg-[#EAE6DE] overflow-hidden">
            <div
              className="h-full bg-[#287B69] rounded-full transition-all duration-300"
              style={{ width: `${progressPercent}%` }}
            />
          </div>
        </div>

        {/* Origin Distinction Micro-Legend */}
        <p className="mt-3 text-[11.5px] text-[#697586] leading-relaxed">
          AI-extracted details are marked <strong className="text-[#8A6836] font-semibold">Proposed</strong> until edited or confirmed by you.
        </p>
      </div>

      {/* Structured Fields List */}
      <div className="p-4 sm:p-5 space-y-3 overflow-y-auto flex-1">
        {structuredRows.map((row) => {
          const isEditing = editingField === row.key;
          const isPending = row.field.origin === 'pending';

          return (
            <div
              key={row.key}
              className={`p-3.5 rounded-xl border transition-colors ${
                isEditing
                  ? 'bg-white border-[#17283E]'
                  : row.isCategory
                  ? 'bg-[#F8F7F3]/75 border-[#E8E4DC]'
                  : 'bg-white border-[#E8E4DC]'
              }`}
            >
              <div className="flex items-start justify-between gap-2">
                <div className="flex items-center gap-2 text-xs font-medium text-[#697586]">
                  {row.icon}
                  <span>{row.label}</span>
                </div>

                <div className="flex items-center gap-1.5">
                  {!isEditing && row.field.origin === 'proposed' && (
                    <button
                      type="button"
                      onClick={() =>
                        onUpdateDraftField(
                          row.key,
                          row.isCategory
                            ? row.field.value.replace(' — Proposed', '')
                            : row.field.value,
                          'confirmed'
                        )
                      }
                      title="Confirm this extracted value"
                      className="px-2 py-0.5 rounded-md text-[11px] font-medium text-[#287B69] hover:bg-[#EDF6F4] transition-colors"
                    >
                      Confirm
                    </button>
                  )}
                  {!isEditing && (
                    <button
                      type="button"
                      onClick={() => startEditing(row.key, row.field.value)}
                      aria-label={`Edit ${row.label}`}
                      className="inline-flex items-center gap-1 px-2 py-1 rounded-md text-[11px] font-medium text-[#17283E] hover:bg-[#EAE6DE]/70 transition-colors"
                    >
                      <Pencil className="w-3 h-3" />
                      <span>Edit</span>
                    </button>
                  )}
                </div>
              </div>

              {isEditing ? (
                <div className="mt-2 space-y-2">
                  <textarea
                    rows={row.key === 'description' || row.key === 'additionalInfo' ? 2 : 1}
                    value={editingValue}
                    onChange={(e) => setEditingValue(e.target.value)}
                    className="w-full px-3 py-2 rounded-lg border border-[#17283E]/40 bg-[#F8F7F3] text-sm text-[#17283E] focus:outline-none focus:border-[#17283E]"
                  />
                  <div className="flex items-center justify-end gap-2">
                    <button
                      type="button"
                      onClick={() => setEditingField(null)}
                      className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg text-xs font-medium text-[#697586] hover:bg-[#F8F7F3]"
                    >
                      <X className="w-3.5 h-3.5" />
                      Cancel
                    </button>
                    <button
                      type="button"
                      onClick={() => saveEditing(row.key)}
                      className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-[#17283E] text-white text-xs font-semibold"
                    >
                      <Check className="w-3.5 h-3.5" />
                      Save
                    </button>
                  </div>
                </div>
              ) : (
                <div className="mt-1.5">
                  <p
                    className={`text-sm leading-snug devanagari-safe ${
                      isPending ? 'text-[#697586] italic' : 'text-[#17283E] font-medium'
                    }`}
                  >
                    {row.field.value}
                  </p>
                  <div className="mt-2 flex items-center justify-between gap-2">
                    {renderOriginBadge(row.field.origin, row.isCategory)}
                    {row.isCategory && (
                      <span className="text-[10.5px] text-[#697586]">
                        Subject to official review
                      </span>
                    )}
                  </div>
                </div>
              )}
            </div>
          );
        })}

        {/* Evidence Structured Row */}
        <div className="p-3.5 rounded-xl border border-[#E8E4DC] bg-white">
          <div className="flex items-center justify-between gap-2">
            <div className="flex items-center gap-2 text-xs font-medium text-[#697586]">
              <FolderOpen className="w-4 h-4 text-[#697586]" />
              <span>Evidence</span>
            </div>
            <button
              type="button"
              onClick={() => onNavigateStep('evidence-upload')}
              className="inline-flex items-center gap-1 px-2 py-1 rounded-md text-[11px] font-semibold text-[#17283E] hover:bg-[#EAE6DE]/70 transition-colors"
            >
              <span>{evidenceItems.length > 0 ? 'Manage' : '+ Add files'}</span>
            </button>
          </div>
          <p
            className={`mt-1.5 text-sm ${
              evidenceItems.length > 0 ? 'text-[#17283E] font-medium' : 'text-[#697586] italic'
            }`}
          >
            {evidenceItems.length > 0
              ? `${evidenceItems.length} file${evidenceItems.length > 1 ? 's' : ''} attached (${uploadedCompleteCount} uploaded)`
              : 'Not added.'}
          </p>
          <div className="mt-2">
            {evidenceItems.length > 0 ? (
              <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md text-[10.5px] font-semibold bg-[#EDF6F4] text-[#287B69] border border-[#287B69]/20">
                <Check className="w-3 h-3" />
                Original files preserved
              </span>
            ) : (
              <span className="inline-flex items-center px-2 py-0.5 rounded-md text-[10.5px] font-medium bg-[#F8F7F3] text-[#697586] border border-[#E8E4DC]">
                Optional
              </span>
            )}
          </div>
        </div>
      </div>

      {/* Panel Footer Actions */}
      <div className="p-4 sm:p-5 border-t border-[#E8E4DC] bg-white rounded-b-2xl space-y-2.5">
        <button
          type="button"
          onClick={() => onNavigateStep('evidence-upload')}
          className="w-full min-h-[44px] px-4 rounded-xl border border-[#E8E4DC] bg-[#F8F7F3] hover:bg-[#EAE6DE]/70 text-sm font-semibold text-[#17283E] transition-colors flex items-center justify-center gap-2"
        >
          <Paperclip className="w-4 h-4 text-[#697586]" />
          <span>Supporting Evidence ({evidenceItems.length})</span>
        </button>

        <button
          type="button"
          onClick={() => onNavigateStep('review-report')}
          className="w-full min-h-[48px] px-5 rounded-xl bg-[#17283E] hover:bg-[#1F3552] text-white text-sm font-semibold shadow-xs transition-colors flex items-center justify-center gap-2 devanagari-safe"
        >
          <span>{copy.reviewCta}</span>
          <ArrowRight className="w-4 h-4" />
        </button>
      </div>
    </div>
  );

  const currentLangMeta = LANGUAGES.find((l) => l.code === language) || LANGUAGES[0];

  return (
    <section
      aria-label="AI Conversational Intake Workspace"
      className="max-w-[1360px] mx-auto px-4 sm:px-6 lg:px-8 py-5 sm:py-7 pb-24 lg:pb-8"
    >
      {/* Desktop 68% Conversation / 32% Live Draft Split */}
      <div className="grid grid-cols-1 lg:grid-cols-[68fr_32fr] gap-6 items-start">
        {/* LEFT (68%): SCREEN 02 — AI Conversational Intake */}
        <div className="bg-white rounded-2xl border border-[#E8E4DC] shadow-[0_4px_20px_rgba(23,40,62,0.03)] flex flex-col min-h-[640px] max-h-[780px]">
          {/* Conversation Header */}
          <div className="px-4 sm:px-6 py-4 border-b border-[#E8E4DC] flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-3">
              <CipherAssistantMark size={38} />
              <div>
                <div className="flex items-center gap-2">
                  <h1 className="font-heading text-base font-bold text-[#17283E]">
                    CIPHER AI Assistant
                  </h1>
                  <span className="inline-flex items-center gap-1.5 px-2 py-0.5 rounded-full text-[11px] font-medium bg-[#EDF6F4] text-[#287B69]">
                    <span className="w-1.5 h-1.5 rounded-full bg-[#287B69]" />
                    Ready
                  </span>
                </div>
                <p className="text-xs text-[#697586] devanagari-safe">{copy.assistantSubtitle}</p>
              </div>
            </div>

            <div className="flex items-center gap-2">
              {/* Language Indicator Pill */}
              <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg bg-[#F8F7F3] border border-[#E8E4DC] text-xs font-medium text-[#17283E] devanagari-safe">
                <Globe className="w-3.5 h-3.5 text-[#B38B52]" />
                {currentLangMeta.nativeLabel}
              </span>

              {/* Switch to Voice Mode Shortcut */}
              <button
                type="button"
                onClick={() => onNavigateStep('voice-report')}
                className="inline-flex items-center gap-1.5 px-3 min-h-[36px] rounded-lg bg-[#F8F7F3] hover:bg-[#EAE6DE] border border-[#E8E4DC] text-xs font-semibold text-[#17283E] transition-colors"
              >
                <Mic className="w-3.5 h-3.5 text-[#B38B52]" />
                <span className="hidden sm:inline">Voice Mode</span>
              </button>

              {/* Auto-save status */}
              <span className="hidden md:inline-flex items-center gap-1 font-mono text-[11px] text-[#287B69] px-2 py-1 rounded-md bg-[#EDF6F4]/70">
                Auto-saved • {draft.lastSaved}
              </span>
            </div>
          </div>

          {/* Conversation Messages Stream */}
          <div
            role="log"
            aria-live="polite"
            className="flex-1 overflow-y-auto px-4 sm:px-6 py-6 space-y-5 bg-[#F8F7F3]/45"
          >
            {messages.map((msg) => {
              const isAssistant = msg.sender === 'assistant';

              return (
                <div
                  key={msg.id}
                  className={`flex items-start gap-3 ${
                    isAssistant ? 'justify-start' : 'justify-end'
                  }`}
                >
                  {isAssistant && <CipherAssistantMark size={30} />}

                  <div
                    className={`max-w-[85%] sm:max-w-[76%] rounded-2xl px-4 py-3.5 ${
                      isAssistant
                        ? 'bg-white border border-[#E8E4DC] text-[#17283E] rounded-tl-md shadow-[0_1px_3px_rgba(23,40,62,0.03)]'
                        : 'bg-[#EAE6DE] border border-[#B38B52]/25 text-[#17283E] rounded-tr-md'
                    }`}
                  >
                    <p className="text-[14.5px] leading-relaxed devanagari-safe">{msg.text}</p>

                    {msg.attachmentName && (
                      <div className="mt-2.5 inline-flex items-center gap-2 px-3 py-1.5 rounded-lg bg-white/85 border border-[#E8E4DC] text-xs font-medium text-[#17283E]">
                        <Paperclip className="w-3.5 h-3.5 text-[#B38B52]" />
                        <span>{msg.attachmentName}</span>
                      </div>
                    )}

                    {msg.extractedNote && (
                      <div className="mt-2.5 pt-2 border-t border-[#E8E4DC] flex items-center gap-1.5 text-[11.5px] text-[#287B69] font-medium">
                        <CheckCircle2 className="w-3.5 h-3.5 shrink-0" />
                        <span>{msg.extractedNote}</span>
                      </div>
                    )}

                    <div className="mt-1.5 flex items-center justify-end gap-2">
                      <span className="font-mono text-[10.5px] text-[#697586]">
                        {msg.timestamp}
                      </span>
                    </div>
                  </div>
                </div>
              );
            })}

            {/* Assistant Typing Indicator */}
            {isAssistantTyping && (
              <div className="flex items-start gap-3 justify-start">
                <CipherAssistantMark size={30} />
                <div className="bg-white border border-[#E8E4DC] rounded-2xl rounded-tl-md px-4 py-3.5 flex items-center gap-2">
                  <span className="w-2 h-2 rounded-full bg-[#B38B52] animate-bounce [animation-delay:-0.25s]" />
                  <span className="w-2 h-2 rounded-full bg-[#17283E]/60 animate-bounce [animation-delay:-0.12s]" />
                  <span className="w-2 h-2 rounded-full bg-[#B38B52] animate-bounce" />
                  <span className="text-xs text-[#697586] ml-1">
                    CIPHER is updating your draft...
                  </span>
                </div>
              </div>
            )}

            <div ref={chatEndRef} />
          </div>

          {/* Quick Citizen Prompt Chips */}
          <div className="px-4 sm:px-6 py-2.5 bg-white border-t border-[#E8E4DC]/70 flex items-center gap-2 overflow-x-auto">
            <span className="text-[11px] font-medium text-[#697586] shrink-0">
              Quick reply:
            </span>
            {quickSuggestions[language].map((chip, i) => (
              <button
                key={i}
                type="button"
                onClick={() => onSendMessage(chip)}
                className="px-3 py-1.5 rounded-full bg-[#F8F7F3] hover:bg-[#EAE6DE] border border-[#E8E4DC] text-xs text-[#17283E] whitespace-nowrap transition-colors devanagari-safe"
              >
                {chip}
              </button>
            ))}
          </div>

          {/* Message Composer */}
          <div className="p-4 sm:px-6 sm:py-4 bg-white border-t border-[#E8E4DC] rounded-b-2xl">
            {inlineVoiceActive ? (
              /* Inline Voice Recording State inside Composer */
              <div className="p-3.5 rounded-xl bg-[#F6F1E7] border border-[#B38B52] flex flex-wrap items-center justify-between gap-3">
                <div className="flex items-center gap-3">
                  <span className="w-3 h-3 rounded-full bg-[#B94B47] animate-pulse" />
                  <span className="font-mono text-xs font-semibold text-[#17283E]">
                    00:{String(inlineVoiceSeconds).padStart(2, '0')}
                  </span>
                  <div className="flex items-center gap-1 h-5" aria-hidden="true">
                    {[12, 20, 14, 22, 16, 10, 18, 14].map((h, idx) => (
                      <span
                        key={idx}
                        style={{
                          height: `${h}px`,
                          animationDelay: `${idx * 0.1}s`,
                        }}
                        className="w-1 rounded-full bg-[#B38B52] waveform-bar"
                      />
                    ))}
                  </div>
                  <span className="text-xs font-medium text-[#17283E]">
                    Listening in {currentLangMeta.nativeLabel}...
                  </span>
                </div>

                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    onClick={() => setInlineVoiceActive(false)}
                    className="px-3 min-h-[38px] rounded-lg border border-[#E8E4DC] bg-white text-xs font-medium text-[#697586]"
                  >
                    Cancel
                  </button>
                  <button
                    type="button"
                    onClick={handleFinishInlineVoice}
                    className="inline-flex items-center gap-1.5 px-3.5 min-h-[38px] rounded-lg bg-[#17283E] text-white text-xs font-semibold"
                  >
                    <Square className="w-3 h-3 fill-current" />
                    <span>Transcribe</span>
                  </button>
                </div>
              </div>
            ) : (
              <form onSubmit={handleSubmitMessage} className="space-y-2.5">
                <div className="flex items-end gap-2">
                  {/* Language Switcher inside Composer */}
                  <div
                    role="group"
                    aria-label="Composer language switcher"
                    className="hidden sm:flex items-center bg-[#F8F7F3] border border-[#E8E4DC] rounded-xl p-1 shrink-0"
                  >
                    {LANGUAGES.map((l) => (
                      <button
                        key={l.code}
                        type="button"
                        onClick={() => onChangeLanguage(l.code)}
                        className={`px-2 py-1.5 min-h-[34px] rounded-lg text-xs font-semibold transition-colors devanagari-safe ${
                          language === l.code
                            ? 'bg-white text-[#17283E] shadow-2xs border border-[#E8E4DC]'
                            : 'text-[#697586] hover:text-[#17283E]'
                        }`}
                      >
                        {l.shortLabel}
                      </button>
                    ))}
                  </div>

                  {/* Text Input */}
                  <div className="flex-1 relative">
                    <label htmlFor="cipher-chat-input" className="sr-only">
                      Describe what happened
                    </label>
                    <input
                      id="cipher-chat-input"
                      type="text"
                      value={composerText}
                      onChange={(e) => setComposerText(e.target.value)}
                      placeholder={copy.composerPlaceholder}
                      className="w-full min-h-[46px] px-4 py-2.5 rounded-xl bg-[#F8F7F3] border border-[#E8E4DC] focus:bg-white focus:border-[#17283E] focus:outline-none text-sm text-[#17283E] placeholder:text-[#697586] devanagari-safe"
                    />
                  </div>

                  {/* Attachment Button */}
                  <button
                    type="button"
                    onClick={onQuickAttachSample}
                    title="Attach receipt or open evidence uploader"
                    aria-label="Attach supporting evidence"
                    className="inline-flex items-center justify-center w-11 h-[46px] rounded-xl bg-[#F8F7F3] hover:bg-[#EAE6DE] border border-[#E8E4DC] text-[#17283E] transition-colors shrink-0"
                  >
                    <Paperclip className="w-4 h-4" />
                  </button>

                  {/* Microphone Button */}
                  <button
                    type="button"
                    onClick={() => setInlineVoiceActive(true)}
                    title="Record voice note in composer"
                    aria-label="Start voice recording"
                    className="inline-flex items-center justify-center w-11 h-[46px] rounded-xl bg-[#F8F7F3] hover:bg-[#F6F1E7] border border-[#E8E4DC] hover:border-[#B38B52] text-[#17283E] transition-colors shrink-0"
                  >
                    <Mic className="w-4 h-4 text-[#B38B52]" />
                  </button>

                  {/* Primary Send Button */}
                  <button
                    type="submit"
                    disabled={!composerText.trim()}
                    aria-label="Send message"
                    className="inline-flex items-center justify-center gap-1.5 px-4 h-[46px] rounded-xl bg-[#17283E] hover:bg-[#1F3552] disabled:bg-[#EAE6DE] disabled:text-[#697586] text-white text-sm font-semibold transition-colors shrink-0"
                  >
                    <Send className="w-4 h-4" />
                    <span className="hidden md:inline">Send</span>
                  </button>
                </div>

                {/* Small Reassuring Helper */}
                <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-[#697586] px-1">
                  <p className="devanagari-safe">{copy.composerHelper}</p>
                  <button
                    type="button"
                    onClick={() => onNavigateStep('voice-report')}
                    className="text-[#17283E] font-medium underline underline-offset-2 hover:text-[#B38B52]"
                  >
                    Open full-screen Voice Recorder
                  </button>
                </div>
              </form>
            )}
          </div>
        </div>

        {/* RIGHT (32% on Desktop): SCREEN 03 — Live Grievance Draft Panel */}
        <aside
          aria-label="Live Incident Report Draft"
          className="hidden lg:block bg-white rounded-2xl border border-[#E8E4DC] shadow-[0_4px_20px_rgba(23,40,62,0.03)] sticky top-[92px]"
        >
          {renderDraftPanelContent()}
        </aside>
      </div>

      {/* MOBILE (< 1024px): Collapsible Bottom Sheet for Live Grievance Draft */}
      <div className="lg:hidden fixed bottom-0 inset-x-0 z-30">
        {mobileSheetOpen && (
          <div
            className="fixed inset-0 bg-[#17283E]/25 backdrop-blur-[1px]"
            onClick={() => setMobileSheetOpen(false)}
            aria-hidden="true"
          />
        )}
        <div className="relative bg-white border-t border-[#E8E4DC] rounded-t-2xl shadow-[0_-8px_28px_rgba(23,40,62,0.1)]">
          {/* Handle & Summary Bar */}
          <button
            type="button"
            onClick={() => setMobileSheetOpen((prev) => !prev)}
            aria-expanded={mobileSheetOpen}
            className="w-full px-4 py-3.5 flex items-center justify-between gap-3 text-left min-h-[56px]"
          >
            <div>
              <div className="flex items-center gap-2">
                <span className="font-heading text-sm font-bold text-[#17283E] devanagari-safe">
                  {copy.draftTitle}
                </span>
                <span className="px-2 py-0.5 rounded-full text-[10.5px] font-semibold bg-[#EDF6F4] text-[#287B69]">
                  {copy.autoSaved}
                </span>
              </div>
              <p className="text-xs text-[#697586]">
                {populatedFields} of {totalFields} sections structured • Tap to {mobileSheetOpen ? 'collapse' : 'inspect & edit'}
              </p>
            </div>

            <div className="flex items-center gap-2">
              <span className="inline-flex items-center justify-center w-9 h-9 rounded-xl bg-[#F8F7F3] border border-[#E8E4DC] text-[#17283E]">
                {mobileSheetOpen ? (
                  <ChevronDown className="w-4 h-4" />
                ) : (
                  <ChevronUp className="w-4 h-4" />
                )}
              </span>
            </div>
          </button>

          {mobileSheetOpen && (
            <div className="max-h-[72vh] overflow-y-auto border-t border-[#E8E4DC]">
              {renderDraftPanelContent()}
            </div>
          )}
        </div>
      </div>
    </section>
  );
};
