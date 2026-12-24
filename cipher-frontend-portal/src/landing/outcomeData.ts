import { LanguageCode } from '../types/cipher';

export interface OutcomeChapterCopy {
  chapterNum: string;
  chapterLabel: string;
  personEyebrow: string;
  headlineLines: [string, string];
  supporting: string;
  reportCta: string;
  portalCta: string;
  fallbackLabel: string;
}

export const OUTCOME_COPY: Record<LanguageCode, OutcomeChapterCopy> = {
  en: {
    chapterNum: '08',
    chapterLabel: 'Built Around You',
    personEyebrow: 'Behind every grievance is a person.',
    headlineLines: ['Technology.', 'With a human purpose.'],
    supporting: 'Designed to help people be heard, understood and guided responsibly.',
    reportCta: 'Report an incident',
    portalCta: 'Citizen portal',
    fallbackLabel: 'CIPHER Architectural Identity Emblem',
  },
  hi: {
    chapterNum: '०८',
    chapterLabel: 'आपके इर्द-गिर्द निर्मित',
    personEyebrow: 'हर शिकायत के पीछे एक व्यक्ति होता है।',
    headlineLines: ['प्रौद्योगिकी।', 'मानवीय उद्देश्य के साथ।'],
    supporting: 'ताकि लोगों की बात सुनी जाए, समझी जाए और जिम्मेदारी से सही दिशा मिले।',
    reportCta: 'घटना दर्ज करें',
    portalCta: 'नागरिक पोर्टल',
    fallbackLabel: 'CIPHER संस्थागत पहचान प्रतीक',
  },
  mr: {
    chapterNum: '०८',
    chapterLabel: 'तुमच्याभोवती घडवलेले',
    personEyebrow: 'प्रत्येक तक्रारीमागे एक माणूस असतो.',
    headlineLines: ['तंत्रज्ञान.', 'मानवी हेतूने प्रेरित.'],
    supporting: 'लोकांचे ऐकले जावे, समजून घेतले जावे आणि जबाबदारीने योग्य दिशा मिळावी म्हणून घडवलेले.',
    reportCta: 'तक्रार नोंदवा',
    portalCta: 'नागरिक पोर्टल',
    fallbackLabel: 'CIPHER संस्थागत ओळख चिन्ह',
  },
};
