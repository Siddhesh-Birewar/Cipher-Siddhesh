import { LanguageCode } from '../types/cipher';

export interface BeyondWordsMovementCopy {
  code: string;
  label: string;
}

export interface BeyondWordsChapterCopy {
  chapterNum: string;
  chapterLabel: string;
  movements: [
    BeyondWordsMovementCopy,
    BeyondWordsMovementCopy,
    BeyondWordsMovementCopy,
  ];
  expression: {
    headline: string;
    supporting: string;
  };
  language: {
    headline: string;
  };
  meaning: {
    headline: string;
    handoffCue: string;
  };
  multilingualExpressions: {
    en: string;
    hi: string;
    mr: string;
  };
  scrollCue: string;
}

export const BEYOND_WORDS_COPY: Record<LanguageCode, BeyondWordsChapterCopy> = {
  en: {
    chapterNum: '03',
    chapterLabel: 'BEYOND WORDS',
    movements: [
      { code: '01', label: 'Expression' },
      { code: '02', label: 'Language' },
      { code: '03', label: 'Meaning' },
    ],
    expression: {
      headline: 'Understanding begins with listening.',
      supporting: 'Express yourself in the way that feels natural to you.',
    },
    language: {
      headline: 'In your language.',
    },
    meaning: {
      headline: 'In your own words.',
      handoffCue: 'Complexity, made clear',
    },
    multilingualExpressions: {
      en: 'My voice matters.',
      hi: 'मेरी आवाज़ मायने रखती है।',
      mr: 'माझा आवाज महत्त्वाचा आहे.',
    },
    scrollCue: 'Listen as voice finds form',
  },
  hi: {
    chapterNum: '०३',
    chapterLabel: 'शब्दों से आगे',
    movements: [
      { code: '01', label: 'अभिव्यक्ति' },
      { code: '02', label: 'आपकी भाषा' },
      { code: '03', label: 'अर्थ' },
    ],
    expression: {
      headline: 'समझ की शुरुआत सुनने से होती है।',
      supporting: 'जिस तरह से सहज लगे, उसी तरह अपनी बात कहें।',
    },
    language: {
      headline: 'आपकी भाषा में।',
    },
    meaning: {
      headline: 'आपके अपने शब्दों में।',
      handoffCue: 'जटिलता से स्पष्टता की ओर',
    },
    multilingualExpressions: {
      en: 'My voice matters.',
      hi: 'मेरी आवाज़ मायने रखती है।',
      mr: 'माझा आवाज महत्त्वाचा आहे.',
    },
    scrollCue: 'आवाज़ को आकार लेते देखें',
  },
  mr: {
    chapterNum: '०३',
    chapterLabel: 'शब्दांच्या पलीकडे',
    movements: [
      { code: '01', label: 'अभिव्यक्ती' },
      { code: '02', label: 'तुमची भाषा' },
      { code: '03', label: 'अर्थ' },
    ],
    expression: {
      headline: 'समजूतदारपणाची सुरुवात ऐकण्यापासून होते.',
      supporting: 'तुम्हाला जे नैसर्गिक वाटेल त्या पद्धतीने व्यक्त व्हा.',
    },
    language: {
      headline: 'तुमच्या भाषेत.',
    },
    meaning: {
      headline: 'तुमच्या स्वतःच्या शब्दांत.',
      handoffCue: 'गुंतागुंतीतून स्पष्टतेकडे',
    },
    multilingualExpressions: {
      en: 'My voice matters.',
      hi: 'मेरी आवाज़ मायने रखती है।',
      mr: 'माझा आवाज महत्त्वाचा आहे.',
    },
    scrollCue: 'आवाजाला आकार येताना पहा',
  },
};
