import { LanguageCode } from '../types/cipher';

export interface SilenceQuestionItem {
  id: string;
  text: string;
  depth: 'fg' | 'mid';
}

export interface SilenceChapterCopy {
  chapterNum: string;
  chapterLabel: string;
  /** Distinct, non-duplicated questions occupying foreground & middle depth layers */
  questions: SilenceQuestionItem[];
  /** Oversized peripheral background fragments creating monumental spatial depth */
  bgFragments: [string, string, string];
  uncertainty: {
    headline: string;
  };
  recognition: {
    headline: string;
    supporting: string;
  };
  possibility: {
    headline: string;
    handoffCue: string;
  };
}

export const SILENCE_COPY: Record<LanguageCode, SilenceChapterCopy> = {
  en: {
    chapterNum: '02',
    chapterLabel: 'The Weight of Silence',
    bgFragments: ['UNCERTAINTY', 'HEARD?', 'START'],
    questions: [
      { id: 'q1', text: 'Will anyone listen?', depth: 'fg' },
      { id: 'q2', text: 'How do I explain what happened?', depth: 'fg' },
      { id: 'q3', text: 'Who should I contact?', depth: 'mid' },
      { id: 'q4', text: 'What happens next?', depth: 'mid' },
      { id: 'q5', text: 'Will I be understood?', depth: 'mid' },
    ],
    uncertainty: {
      headline: 'Where do I begin?',
    },
    recognition: {
      headline: "Speaking up shouldn't be difficult.",
      supporting: 'The first step should never feel like another obstacle.',
    },
    possibility: {
      headline: 'Every voice deserves a place to start.',
      handoffCue: 'Beyond words',
    },
  },
  hi: {
    chapterNum: '०२',
    chapterLabel: 'मौन का भार',
    bgFragments: ['संकोच', 'सुनवाई?', 'पहल'],
    questions: [
      { id: 'q1', text: 'क्या कोई सुनेगा?', depth: 'fg' },
      { id: 'q2', text: 'अपनी बात कैसे समझाऊँ?', depth: 'fg' },
      { id: 'q3', text: 'किससे संपर्क करूँ?', depth: 'mid' },
      { id: 'q4', text: 'आगे क्या होगा?', depth: 'mid' },
      { id: 'q5', text: 'क्या मेरी स्थिति समझी जाएगी?', depth: 'mid' },
    ],
    uncertainty: {
      headline: 'शुरुआत कहाँ से करूँ?',
    },
    recognition: {
      headline: 'अपनी बात रखना कठिन नहीं होना चाहिए।',
      supporting: 'पहला कदम कभी एक और बाधा नहीं लगना चाहिए।',
    },
    possibility: {
      headline: 'हर आवाज़ को शुरू करने का स्थान मिलना चाहिए।',
      handoffCue: 'शब्दों से आगे',
    },
  },
  mr: {
    chapterNum: '०२',
    chapterLabel: 'मौनाचे ओझे',
    bgFragments: ['संभ्रम', 'ऐकणार?', 'सुरुवात'],
    questions: [
      { id: 'q1', text: 'कोणी ऐकून घेईल का?', depth: 'fg' },
      { id: 'q2', text: 'जे घडले ते कसे समजावून सांगू?', depth: 'fg' },
      { id: 'q3', text: 'कोणाशी संपर्क साधू?', depth: 'mid' },
      { id: 'q4', text: 'पुढे काय होईल?', depth: 'mid' },
      { id: 'q5', text: 'माझी बाजू समजली जाईल का?', depth: 'mid' },
    ],
    uncertainty: {
      headline: 'सुरुवात कुठून करू?',
    },
    recognition: {
      headline: 'बोलणे कधीही कठीण वाटू नये.',
      supporting: 'पहिले पाऊल म्हणजे आणखी एक अडथळा वाटता कामा नये.',
    },
    possibility: {
      headline: 'प्रत्येक आवाजाला सुरुवात करण्याची जागा हवी.',
      handoffCue: 'शब्दांच्या पलीकडे',
    },
  },
};
