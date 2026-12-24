import { LanguageCode } from '../types/cipher';

export interface HorizonChapterCopy {
  chapterNum: string;
  chapterLabel: string;
  visibilityHeadline: [string, string];
  continuityHeadline: string;
  reassuranceHeadline: string;
  supporting: string;
  portalCta: string;
  handoffCue: string;
}

export const HORIZON_COPY: Record<LanguageCode, HorizonChapterCopy> = {
  en: {
    chapterNum: '07',
    chapterLabel: 'Never Left in the Dark',
    visibilityHeadline: ['Know where your', 'journey stands.'],
    continuityHeadline: 'Stay informed as things move forward.',
    reassuranceHeadline: 'You deserve clarity at every step.',
    supporting: 'Clarity should continue beyond the moment you report.',
    portalCta: 'Open Citizen Portal',
    handoffCue: 'Technology returns to human purpose',
  },
  hi: {
    chapterNum: '०७',
    chapterLabel: 'कभी अंधेरे में न रहें',
    visibilityHeadline: ['जानें कि आपकी', 'यात्रा कहाँ है।'],
    continuityHeadline: 'जैसे-जैसे प्रक्रिया आगे बढ़ती है, सूचित रहें।',
    reassuranceHeadline: 'आप हर चरण में स्पष्टता के अधिकारी हैं।',
    supporting: 'स्पष्टता केवल रिपोर्ट दर्ज करने के क्षण तक सीमित नहीं रहनी चाहिए।',
    portalCta: 'नागरिक पोर्टल खोलें',
    handoffCue: 'मानवीय उद्देश्य की ओर वापसी',
  },
  mr: {
    chapterNum: '०७',
    chapterLabel: 'कधीही अंधारात नाही',
    visibilityHeadline: ['तुमचा प्रवास कुठे आहे', 'ते स्पष्ट जाणून घ्या.'],
    continuityHeadline: 'प्रक्रिया पुढे सरकत असताना माहितीपूर्ण राहा.',
    reassuranceHeadline: 'प्रत्येक टप्प्यावर स्पष्टता मिळण्याचा तुम्हाला हक्क आहे.',
    supporting: 'तक्रार नोंदवण्याच्या क्षणापुरतीच स्पष्टता मर्यादित नसावी.',
    portalCta: 'नागरिक पोर्टल उघडा',
    handoffCue: 'मानवी हेतूच्या केंद्राकडे',
  },
};
