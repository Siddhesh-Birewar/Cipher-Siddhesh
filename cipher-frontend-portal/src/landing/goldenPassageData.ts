import { LanguageCode } from '../types/cipher';

export interface PassageMovementCopy {
  code: string;
  label: string;
}

export interface GoldenPassageCopy {
  chapterNum: string;
  chapterLabel: string;
  movements: [PassageMovementCopy, PassageMovementCopy, PassageMovementCopy];
  opening: {
    headline: string;
    subline: string;
  };
  understanding: {
    headline: string;
    body: string;
  };
  responsibility: {
    headlineLines: [string, string];
    body: string;
  };
  connection: {
    headlineLines: [string, string];
    body: string;
    handoffLabel: string;
  };
  scrollCue: string;
  continuityNote: string;
}

export const GOLDEN_PASSAGE_COPY: Record<LanguageCode, GoldenPassageCopy> = {
  en: {
    chapterNum: '06',
    chapterLabel: 'THE GOLDEN PASSAGE',
    movements: [
      { code: '01', label: 'Understanding' },
      { code: '02', label: 'Responsibility' },
      { code: '03', label: 'Connection' },
    ],
    opening: {
      headline: 'A clearer path forward.',
      subline: 'From being heard to reaching the appropriate authority.',
    },
    understanding: {
      headline: 'Understood before directed.',
      body: 'Every grievance deserves to be understood in its own context.',
    },
    responsibility: {
      headlineLines: ['Guided by rules.', 'Governed by people.'],
      body: 'Intelligence assists. Responsibility remains with authorized people.',
    },
    connection: {
      headlineLines: ['The right information,', 'where it matters.'],
      body: 'A clearer connection to the appropriate authority.',
      handoffLabel: 'Into the living grievance journey',
    },
    scrollCue: 'Move through the passage',
    continuityNote: 'From organized evidence toward accountable action',
  },
  hi: {
    chapterNum: '०६',
    chapterLabel: 'स्वर्णिम पथ',
    movements: [
      { code: '01', label: 'समझ' },
      { code: '02', label: 'उत्तरदायित्व' },
      { code: '03', label: 'संपर्क' },
    ],
    opening: {
      headline: 'आगे बढ़ने का स्पष्ट मार्ग।',
      subline: 'सुने जाने से लेकर उपयुक्त प्राधिकार तक पहुँचने की यात्रा।',
    },
    understanding: {
      headline: 'दिशा से पहले समझ।',
      body: 'हर शिकायत अपने वास्तविक संदर्भ में समझे जाने की अधिकारी है।',
    },
    responsibility: {
      headlineLines: ['नियमों से निर्देशित।', 'मनुष्यों द्वारा शासित।'],
      body: 'बुद्धिमत्ता सहायता करती है। उत्तरदायित्व अधिकृत लोगों के पास ही रहता है।',
    },
    connection: {
      headlineLines: ['सही जानकारी,', 'सही स्थान तक।'],
      body: 'उपयुक्त प्राधिकार के साथ एक अधिक स्पष्ट और उत्तरदायी जुड़ाव।',
      handoffLabel: 'जीवंत शिकायत यात्रा की ओर',
    },
    scrollCue: 'इस गलियारे से आगे बढ़ें',
    continuityNote: 'व्यवस्थित साक्ष्य से उत्तरदायी कार्रवाई की ओर',
  },
  mr: {
    chapterNum: '०६',
    chapterLabel: 'सुवर्ण मार्ग',
    movements: [
      { code: '01', label: 'समजूत' },
      { code: '02', label: 'जबाबदारी' },
      { code: '03', label: 'जोडणी' },
    ],
    opening: {
      headline: 'पुढे जाण्याचा स्पष्ट मार्ग.',
      subline: 'ऐकले जाण्यापासून योग्य प्राधिकरणापर्यंत पोहोचण्याचा प्रवास.',
    },
    understanding: {
      headline: 'दिशेआधी सखोल समज.',
      body: 'प्रत्येक तक्रार तिच्या स्वतःच्या संदर्भात समजून घेतली जाण्यास पात्र आहे.',
    },
    responsibility: {
      headlineLines: ['नियमांनी मार्गदर्शित.', 'व्यक्तींकडून नियंत्रित.'],
      body: 'बुद्धिमत्ता सहाय्य करते. अंतिम जबाबदारी अधिकृत व्यक्तींकडेच राहते.',
    },
    connection: {
      headlineLines: ['योग्य माहिती,', 'योग्य ठिकाणी.'],
      body: 'सक्षम प्राधिकरणाशी एक अधिक स्पष्ट आणि विश्वासार्ह जोड.',
      handoffLabel: 'जिवंत तक्रार प्रवासाकडे',
    },
    scrollCue: 'या दालनातून पुढे चला',
    continuityNote: 'संघटित पुराव्यापासून उत्तरदायी कार्यवाहीकडे',
  },
};
