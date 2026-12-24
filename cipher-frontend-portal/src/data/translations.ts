import { LanguageCode } from '../types/cipher';

export interface LanguageMeta {
  code: LanguageCode;
  nativeLabel: string;
  englishLabel: string;
  shortLabel: string;
}

export const LANGUAGES: LanguageMeta[] = [
  { code: 'en', nativeLabel: 'English', englishLabel: 'English', shortLabel: 'EN' },
  { code: 'hi', nativeLabel: 'हिन्दी', englishLabel: 'Hindi', shortLabel: 'हिं' },
  { code: 'mr', nativeLabel: 'मराठी', englishLabel: 'Marathi', shortLabel: 'मरा' },
];

export const UI_COPY: Record<
  LanguageCode,
  {
    tagline: string;
    descriptor: string;
    nav: {
      home: string;
      report: string;
      grievances: string;
      notifications: string;
      help: string;
      profile: string;
    };
    channelHeading: string;
    channelSubheading: string;
    recommended: string;
    emergencyTitle: string;
    emergencyBody: string;
    privacySaved: string;
    assistantSubtitle: string;
    composerPlaceholder: string;
    composerHelper: string;
    draftTitle: string;
    autoSaved: string;
    reportTakingShape: string;
    reviewCta: string;
    voiceHeading: string;
    voicePrompt: string;
    useTranscript: string;
    recordAgain: string;
    evidenceHeading: string;
    evidenceSubheading: string;
    reviewHeading: string;
    reviewSubheading: string;
    confirmationStatement: string;
    confirmSubmit: string;
    backToDetails: string;
    successHeading: string;
    successSubheading: string;
    trackReportCta: string;
    downloadAckCta: string;
    voiceSampleTranscript: string;
  }
> = {
  en: {
    tagline: 'Justice begins with being heard.',
    descriptor: 'Criminal Intelligence, Processing, Handling & Evidence Response',
    nav: {
      home: 'Home',
      report: 'Report a Grievance',
      grievances: 'My Grievances',
      notifications: 'Notifications',
      help: 'Help & Support',
      profile: 'Profile',
    },
    channelHeading: 'Report an Incident',
    channelSubheading:
      'Choose the most convenient way to tell us what happened. You can switch between methods anytime.',
    recommended: 'Recommended',
    emergencyTitle: 'Immediate danger? Call 112.',
    emergencyBody:
      'For life-threatening situations, contact emergency services immediately.',
    privacySaved: 'Your draft is saved securely. You can continue later.',
    assistantSubtitle: 'Your reporting assistant',
    composerPlaceholder: 'Describe what happened in your own words...',
    composerHelper:
      "You can speak naturally. You don't need to know the legal category of your incident.",
    draftTitle: 'Your Incident Report',
    autoSaved: 'Auto-saved',
    reportTakingShape: 'Your report is taking shape.',
    reviewCta: 'Review My Report',
    voiceHeading: 'Voice Report',
    voicePrompt: 'Tell us what happened in your own words.',
    useTranscript: 'Use This Transcript',
    recordAgain: 'Record Again',
    evidenceHeading: 'Supporting Evidence',
    evidenceSubheading:
      'Add photographs, videos, documents or other information that may help explain the incident.',
    reviewHeading: 'Review Your Report',
    reviewSubheading:
      'Please verify that the information below accurately represents your incident before submitting.',
    confirmationStatement:
      'I have reviewed this information and confirm that it accurately represents my report.',
    confirmSubmit: 'Confirm & Submit',
    backToDetails: 'Back to Details',
    successHeading: 'Your report has been submitted.',
    successSubheading: 'Your grievance has been successfully registered with CIPHER.',
    trackReportCta: 'Track My Report',
    downloadAckCta: 'Download Acknowledgement',
    voiceSampleTranscript:
      'Yesterday around 7:30 PM at the Pune Station PMPML bus stop, while I was boarding a crowded bus towards Kothrud, someone took my black Samsung Galaxy S23 phone from my side pocket. I noticed it missing immediately after stepping onto the bus and blocked my SIM card.',
  },
  hi: {
    tagline: 'न्याय की शुरुआत आपकी बात सुने जाने से होती है।',
    descriptor: 'क्रिमिनल इंटेलिजेंस, प्रोसेसिंग, हैंडलिंग एवं एविडेंस रिस्पॉन्स',
    nav: {
      home: 'मुख्य पृष्ठ',
      report: 'शिकायत दर्ज करें',
      grievances: 'मेरी शिकायतें',
      notifications: 'सूचनाएं',
      help: 'सहायता',
      profile: 'प्रोफ़ाइल',
    },
    channelHeading: 'घटना की रिपोर्ट करें',
    channelSubheading:
      'जो हुआ उसे बताने के लिए सबसे सुविधाजनक माध्यम चुनें। आप किसी भी समय माध्यम बदल सकते हैं।',
    recommended: 'अनुशंसित',
    emergencyTitle: 'तत्काल ख़तरा है? 112 पर कॉल करें।',
    emergencyBody:
      'जानलेवा या आपातकालीन स्थिति में तुरंत आपातकालीन सेवाओं से संपर्क करें।',
    privacySaved: 'आपका ड्राफ्ट सुरक्षित रूप से सहेजा गया है। आप बाद में भी जारी रख सकते हैं।',
    assistantSubtitle: 'आपका रिपोर्टिंग सहायक',
    composerPlaceholder: 'अपने शब्दों में बताएं कि क्या हुआ...',
    composerHelper:
      'आप सहज रूप से बात कर सकते हैं। आपको घटना की कानूनी धारा जानने की आवश्यकता नहीं है।',
    draftTitle: 'आपकी घटना रिपोर्ट',
    autoSaved: 'स्वतः सहेजा गया',
    reportTakingShape: 'आपकी रिपोर्ट तैयार हो रही है।',
    reviewCta: 'मेरी रिपोर्ट जांचें',
    voiceHeading: 'आवाज़ द्वारा रिपोर्ट',
    voicePrompt: 'अपने शब्दों में बताएं कि क्या हुआ।',
    useTranscript: 'इस ट्रांसक्रिप्ट का उपयोग करें',
    recordAgain: 'पुनः रिकॉर्ड करें',
    evidenceHeading: 'सहायक साक्ष्य',
    evidenceSubheading:
      'घटना को स्पष्ट करने में सहायक फ़ोटो, वीडियो, दस्तावेज़ या अन्य जानकारी जोड़ें।',
    reviewHeading: 'अपनी रिपोर्ट की समीक्षा करें',
    reviewSubheading:
      'सबमिट करने से पहले कृपया जांच लें कि नीचे दी गई जानकारी आपकी घटना का सही विवरण है।',
    confirmationStatement:
      'मैंने इस जानकारी की समीक्षा कर ली है और पुष्टि करता/करती हूँ कि यह मेरी रिपोर्ट का सटीक विवरण है।',
    confirmSubmit: 'पुष्टि करें और सबमिट करें',
    backToDetails: 'विवरण पर वापस जाएं',
    successHeading: 'आपकी रिपोर्ट सबमिट हो गई है।',
    successSubheading: 'आपकी शिकायत CIPHER पोर्टल पर सफलतापूर्वक दर्ज कर ली गई है।',
    trackReportCta: 'मेरी रिपोर्ट ट्रैक करें',
    downloadAckCta: 'पावती डाउनलोड करें',
    voiceSampleTranscript:
      'कल शाम लगभग 7:30 बजे पुणे स्टेशन बस स्टॉप पर बस में चढ़ते समय भीड़ में किसी ने मेरी जेब से मेरा काला सैमसंग फ़ोन निकाल लिया। बस में चढ़ने के तुरंत बाद मुझे पता चला और मैंने अपना सिम ब्लॉक करवाया।',
  },
  mr: {
    tagline: 'न्यायाची सुरुवात तुमचे म्हणणे ऐकून घेण्यातून होते.',
    descriptor: 'क्रिमिनल इंटेलिजन्स, प्रोसेसिंग, हँडलिंग आणि एव्हिडन्स रिस्पॉन्स',
    nav: {
      home: 'मुख्यपृष्ठ',
      report: 'तक्रार नोंदवा',
      grievances: 'माझ्या तक्रारी',
      notifications: 'सूचना',
      help: 'मदत व सहाय्य',
      profile: 'प्रोफाइल',
    },
    channelHeading: 'घटनेची नोंद करा',
    channelSubheading:
      'नेमके काय घडले हे सांगण्यासाठी सर्वात सोयीस्कर पर्याय निवडा. आपण कधीही पर्याय बदलू शकता.',
    recommended: 'शिफारस केलेले',
    emergencyTitle: 'तातडीचा धोका आहे? 112 वर कॉल करा.',
    emergencyBody:
      'जीवावर बेतणाऱ्या आपत्कालीन परिस्थितीत तात्काळ आपत्कालीन सेवेशी संपर्क साधा.',
    privacySaved: 'तुमचा मसुदा सुरक्षितपणे जतन केला आहे. आपण नंतरही पूर्ण करू शकता.',
    assistantSubtitle: 'तुमचा तक्रार सहाय्यक',
    composerPlaceholder: 'काय घडले ते तुमच्या शब्दांत सांगा...',
    composerHelper:
      'तुम्ही नैसर्गिकपणे बोलू शकता. घटनेचे कायदेशीर कलम माहित असण्याची गरज नाही.',
    draftTitle: 'तुमचा घटना अहवाल',
    autoSaved: 'स्वयं-जतन केले',
    reportTakingShape: 'तुमचा अहवाल आकार घेत आहे.',
    reviewCta: 'माझा अहवाल तपासा',
    voiceHeading: 'आवाजाद्वारे तक्रार',
    voicePrompt: 'काय घडले ते तुमच्या स्वतःच्या शब्दांत सांगा.',
    useTranscript: 'हा मजकूर वापरा',
    recordAgain: 'पुन्हा रेकॉर्ड करा',
    evidenceHeading: 'पूरक पुरावे',
    evidenceSubheading:
      'घटना स्पष्ट करण्यास मदत करणारे फोटो, व्हिडिओ, कागदपत्रे किंवा इतर माहिती जोडा.',
    reviewHeading: 'तुमच्या अहवालाचे पुनरावलोकन करा',
    reviewSubheading:
      'सादर करण्यापूर्वी खालील माहिती तुमच्या घटनेचे अचूक वर्णन करते याची कृपया खात्री करा.',
    confirmationStatement:
      'मी या माहितीचे पुनरावलोकन केले आहे आणि ती माझ्या तक्रारीचे अचूक प्रतिनिधित्व करते याची पुष्टी करतो/करते.',
    confirmSubmit: 'पुष्टी करा आणि सादर करा',
    backToDetails: 'तपशीलांकडे परत जा',
    successHeading: 'तुमचा अहवाल सादर झाला आहे.',
    successSubheading: 'तुमची तक्रार CIPHER प्रणालीमध्ये यशस्वीरित्या नोंदवली गेली आहे.',
    trackReportCta: 'माझा अहवाल ट्रॅक करा',
    downloadAckCta: 'पोचपावती डाउनलोड करा',
    voiceSampleTranscript:
      'काल संध्याकाळी साधारण ७:३० च्या सुमारास पुणे स्टेशन बस थांब्यावर कोथरूडकडे जाणाऱ्या बसमध्ये चढत असताना गर्दीत कोणीतरी माझ्या खिशातून माझा काळा सॅमसंग मोबाईल फोन चोरला. लक्षात येताच मी माझे सिम कार्ड ब्लॉक केले.',
  },
};
