import { LanguageCode } from '../types/cipher';

export interface OpticalClarityCopy {
  chapterNum: string;
  chapterLabel: string;
  complexityHeadline: string;
  complexitySubline: string;
  clarityHeadline: string;
  claritySubline: string;
  understandingHeadline: string;
  humanEssential: string;
  handoffCue: string;
}

export const OPTICAL_CLARITY_COPY: Record<LanguageCode, OpticalClarityCopy> = {
  en: {
    chapterNum: '04',
    chapterLabel: 'The Moment of Clarity',
    complexityHeadline: 'Complexity.',
    complexitySubline: 'Every detail matters, yet context often arrives entangled.',
    clarityHeadline: 'Made clear.',
    claritySubline: 'Helping make sense of the details that matter.',
    understandingHeadline: 'Intelligence in service of understanding.',
    humanEssential: 'Human judgement remains essential.',
    handoffCue: 'Aligned details enter preservation',
  },
  hi: {
    chapterNum: '०४',
    chapterLabel: 'स्पष्टता का क्षण',
    complexityHeadline: 'जटिलता।',
    complexitySubline: 'हर विवरण महत्वपूर्ण है, पर अक्सर संदर्भ आपस में उलझे हुए आते हैं।',
    clarityHeadline: 'सरल और स्पष्ट।',
    claritySubline: 'महत्वपूर्ण विवरणों को समझने में सहयोग।',
    understandingHeadline: 'समझ की सेवा में बुद्धिमत्ता।',
    humanEssential: 'मानवीय निर्णय सदैव अनिवार्य रहता है।',
    handoffCue: 'सुव्यवस्थित विवरण आगे संरक्षण में बढ़ते हैं',
  },
  mr: {
    chapterNum: '०४',
    chapterLabel: 'स्पष्टतेचा क्षण',
    complexityHeadline: 'गुंतागुंत.',
    complexitySubline: 'प्रत्येक तपशील महत्त्वाचा असतो, पण संदर्भ अनेकदा विस्कळीत स्वरूपात येतात.',
    clarityHeadline: 'स्पष्ट रूपात.',
    claritySubline: 'महत्त्वाचे तपशील समजून घेण्यास मदत.',
    understandingHeadline: 'समजून घेण्याच्या सेवेतील बुद्धिमत्ता.',
    humanEssential: 'मानवी निर्णय नेहमीच अत्यावश्यक राहतो.',
    handoffCue: 'सुसूत्र तपशील जतनाच्या टप्प्याकडे जातात',
  },
};
