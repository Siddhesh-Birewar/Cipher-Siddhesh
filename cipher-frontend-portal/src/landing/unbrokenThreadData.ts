import { LanguageCode } from '../types/cipher';

export interface ThreadMovementCopy {
  code: string;
  label: string;
}

export interface UnbrokenThreadCopy {
  chapterNum: string;
  chapterLabel: string;
  movements: [ThreadMovementCopy, ThreadMovementCopy, ThreadMovementCopy];
  details: {
    headline: string;
    supporting: string;
  };
  connection: {
    headlineLines: [string, string];
    supporting: string;
  };
  continuation: {
    headline: string;
    supporting: string;
    handoffCue: string;
  };
  artifacts: {
    photoAlt: string;
    statementLineA: string;
    statementLineB: string;
    voiceLabel: string;
  };
  scrollCue: string;
  continuityCaption: string;
}

export const UNBROKEN_THREAD_COPY: Record<LanguageCode, UnbrokenThreadCopy> = {
  en: {
    chapterNum: '05',
    chapterLabel: 'THE UNBROKEN THREAD',
    movements: [
      { code: '01', label: 'The details' },
      { code: '02', label: 'The connection' },
      { code: '03', label: 'The continuation' },
    ],
    details: {
      headline: 'Every detail has meaning.',
      supporting: 'A photograph. A statement. A moment remembered.',
    },
    connection: {
      headlineLines: ['Nothing meaningful', 'should be overlooked.'],
      supporting: 'Different details contribute to a clearer understanding.',
    },
    continuation: {
      headline: 'Preserved with purpose.',
      supporting: 'Handled responsibly as the grievance moves forward.',
      handoffCue: 'Into the golden passage',
    },
    artifacts: {
      photoAlt: 'Evening light across a quiet civic transit shelter representing an illustrative place remembered.',
      statementLineA: 'In a citizen’s own words,',
      statementLineB: 'what felt small at the time becomes clearer later.',
      voiceLabel: 'A moment spoken aloud',
    },
    scrollCue: 'Follow the strands forward',
    continuityCaption: 'Illustrative storytelling · Supporting details remain distinct',
  },
  hi: {
    chapterNum: '०५',
    chapterLabel: 'अटूट सूत्र',
    movements: [
      { code: '01', label: 'सूक्ष्म विवरण' },
      { code: '02', label: 'परस्पर जुड़ाव' },
      { code: '03', label: 'सतत प्रवाह' },
    ],
    details: {
      headline: 'हर विवरण का अपना अर्थ है।',
      supporting: 'एक तस्वीर। एक कथन। एक सहेजा हुआ क्षण।',
    },
    connection: {
      headlineLines: ['कोई भी सार्थक संकेत', 'अनदेखा न रहे।'],
      supporting: 'अलग-अलग विवरण मिलकर एक स्पष्ट समझ रचते हैं।',
    },
    continuation: {
      headline: 'उद्देश्य के साथ सहेजा गया।',
      supporting: 'आगे बढ़ती शिकायत के साथ उत्तरदायित्वपूर्ण संरक्षण।',
      handoffCue: 'स्वर्णिम पथ की ओर',
    },
    artifacts: {
      photoAlt: 'संध्या के समय शांत बस शेल्टर का दृश्य, जो किसी महत्वपूर्ण क्षण की स्मृति दर्शाता है।',
      statementLineA: 'नागरिक के अपने शब्दों में,',
      statementLineB: 'जो बात तब छोटी लगी थी, बाद में वही संदर्भ स्पष्ट करती है।',
      voiceLabel: 'कही गई बात की ध्वनि',
    },
    scrollCue: 'सूत्रों के साथ आगे बढ़ें',
    continuityCaption: 'प्रतीकात्मक कथा · मूल विवरण और संदर्भ पृथक रहते हैं',
  },
  mr: {
    chapterNum: '०५',
    chapterLabel: 'अखंड धागा',
    movements: [
      { code: '01', label: 'सूक्ष्म तपशील' },
      { code: '02', label: 'संदर्भ जोड' },
      { code: '03', label: 'पुढील प्रवाह' },
    ],
    details: {
      headline: 'प्रत्येक तपशीलाला अर्थ असतो.',
      supporting: 'एक छायाचित्र. एक निवेदन. एक आठवलेला क्षण.',
    },
    connection: {
      headlineLines: ['कोणतीही अर्थपूर्ण बाब', 'दुर्लक्षित राहू नये.'],
      supporting: 'वेगवेगळे तपशील एकत्र येऊन अधिक स्पष्ट समजूत घडवतात.',
    },
    continuation: {
      headline: 'उद्देशाने जतन केलेले.',
      supporting: 'तक्रार पुढे जाताना जबाबदारीने सांभाळलेले संदर्भ.',
      handoffCue: 'सुवर्ण मार्गाकडे',
    },
    artifacts: {
      photoAlt: 'सायंकाळच्या शांत बस थांब्याचे छायाचित्र, जे एका महत्त्वाच्या प्रसंगाची आठवण दर्शवते.',
      statementLineA: 'नागरिकाच्या स्वतःच्या शब्दांत,',
      statementLineB: 'जी गोष्ट तेव्हा किरकोळ वाटली, ती पुढे संपूर्ण अर्थ उलगडते.',
      voiceLabel: 'सांगितलेला क्षण',
    },
    scrollCue: 'सोनेरी धाग्यासोबत पुढे चला',
    continuityCaption: 'प्रतीकात्मक मांडणी · मूळ तपशील स्वतंत्र राहतात',
  },
};
