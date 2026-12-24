import { LanguageCode } from '../types/cipher';

export interface HeroImprintCopy {
  words: [string, string, string];
  srSummary: string;
}

export const LANDING_COPY: Record<
  LanguageCode,
  {
    nav: { home: string; how: string; features: string; mission: string };
    signIn: string;
    report: string;
    heroChapterTag: string;
    heroEyebrow: string;
    heroHeadline: string[];
    heroBody: string;
    heroSecondary: string;
    heroScrollCue: string;
    heroImprint: HeroImprintCopy;
    finalHeadline: string;
    explore: string;
    emergency: string;
  }
> = {
  en: {
    nav: { home: 'Home', how: 'How It Works', features: 'Features', mission: 'Our Mission' },
    signIn: 'Sign In',
    report: 'Report an Incident',
    heroChapterTag: 'INTELLIGENCE WITH PURPOSE',
    heroEyebrow: 'HEARD · UNDERSTOOD · GUIDED',
    heroHeadline: ['Every voice.', 'Every grievance.', 'Understood.'],
    heroBody:
      'Intelligent grievance assistance, designed around people.',
    heroSecondary: 'Explore the journey',
    heroScrollCue: 'Scroll the journey',
    heroImprint: {
      words: ['LISTEN.', 'UNDERSTAND.', 'REVIEW.'],
      srSummary:
        'Three foundational capabilities behind CIPHER: Listen to natural citizen voices in their own language, understand details and evidence in context, and support accountable human review.',
    },
    finalHeadline: 'Your voice. Your evidence. Your right to be heard.',
    explore: 'Explore CIPHER',
    emergency: 'For immediate danger in India, contact 112.',
  },
  hi: {
    nav: { home: 'मुख्य पृष्ठ', how: 'यह कैसे काम करता है', features: 'विशेषताएँ', mission: 'हमारा उद्देश्य' },
    signIn: 'साइन इन',
    report: 'घटना दर्ज करें',
    heroChapterTag: 'उद्देश्यपूर्ण बुद्धिमत्ता',
    heroEyebrow: 'सुना गया · समझा गया · सही दिशा मिली',
    heroHeadline: ['हर आवाज़।', 'हर शिकायत।', 'समझी गई।'],
    heroBody:
      'लोगों की सुविधा और सम्मान के अनुरूप रची गई संवेदनशील शिकायत सहायता।',
    heroSecondary: 'यात्रा का अनुभव करें',
    heroScrollCue: 'यात्रा आगे देखें',
    heroImprint: {
      words: ['सुनना।', 'समझना।', 'समीक्षा।'],
      srSummary:
        'CIPHER की तीन आधारभूत क्षमताएँ: नागरिक की अपनी भाषा में आवाज़ सुनना, विवरण और साक्ष्यों को संदर्भ में समझना, और जिम्मेदार मानवीय समीक्षा सुनिश्चित करना।',
    },
    finalHeadline: 'आपकी आवाज़। आपके साक्ष्य। सुने जाने का आपका अधिकार।',
    explore: 'CIPHER देखें',
    emergency: 'भारत में तत्काल ख़तरे की स्थिति में 112 पर संपर्क करें।',
  },
  mr: {
    nav: { home: 'मुख्यपृष्ठ', how: 'हे कसे कार्य करते', features: 'वैशिष्ट्ये', mission: 'आमचे ध्येय' },
    signIn: 'साइन इन',
    report: 'तक्रार नोंदवा',
    heroChapterTag: 'उद्देशपूर्ण बुद्धिमत्ता',
    heroEyebrow: 'ऐकले गेले · समजून घेतले · योग्य दिशा दिली',
    heroHeadline: ['प्रत्येक आवाज.', 'प्रत्येक तक्रार.', 'समजून घेतली जाते.'],
    heroBody:
      'माणसांच्या सोयीसाठी आणि विश्वासासाठी घडवलेले संवेदनशील तक्रार साहाय्य.',
    heroSecondary: 'प्रवास अनुभवा',
    heroScrollCue: 'पुढील प्रवास पहा',
    heroImprint: {
      words: ['ऐकणे.', 'समजून घेणे.', 'पुनरावलोकन.'],
      srSummary:
        'CIPHER च्या तीन मूलभूत क्षमता: नागरिकाचा आवाज स्वतःच्या भाषेत ऐकणे, तपशील व पुरावे संदर्भासह समजून घेणे आणि जबाबदार मानवी पुनरावलोकन सुनिश्चित करणे.',
    },
    finalHeadline: 'तुमचा आवाज. तुमचे पुरावे. ऐकले जाण्याचा तुमचा हक्क.',
    explore: 'CIPHER पहा',
    emergency: 'भारतात तातडीच्या धोक्यासाठी 112 वर संपर्क साधा.',
  },
};

export const CHAPTERS = [
  { id: 'home', num: '01', title: 'The living identity' },
  { id: 'problem', num: '02', title: 'The weight of silence' },
  { id: 'intake', num: '03', title: 'Beyond words' },
  { id: 'intelligence', num: '04', title: 'The moment of clarity' },
  { id: 'evidence', num: '05', title: 'The unbroken thread' },
  { id: 'routing', num: '06', title: 'The golden passage' },
  { id: 'tracking', num: '07', title: 'Never left in the dark' },
  { id: 'mission', num: '08', title: 'Built around you' },
] as const;

export type ChapterId = (typeof CHAPTERS)[number]['id'];
