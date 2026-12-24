export interface CipherLanguage {
  code: string;
  englishName: string;
  nativeLabel: string;
}

export const SUPPORTED_LANGUAGES: CipherLanguage[] = [
  { code: "en-IN", englishName: "English", nativeLabel: "English" },
  { code: "hi-IN", englishName: "Hindi", nativeLabel: "हिन्दी" },
  { code: "mr-IN", englishName: "Marathi", nativeLabel: "मराठी" },
  { code: "ta-IN", englishName: "Tamil", nativeLabel: "தமிழ்" },
  { code: "te-IN", englishName: "Telugu", nativeLabel: "తెలుగు" },
  { code: "gu-IN", englishName: "Gujarati", nativeLabel: "ગુજરાતી" },
  { code: "ml-IN", englishName: "Malayalam", nativeLabel: "മലയാളം" },
  { code: "bn-IN", englishName: "Bengali", nativeLabel: "বাংলা" },
  { code: "ur-IN", englishName: "Urdu", nativeLabel: "اردو" },
  { code: "pa-IN", englishName: "Punjabi", nativeLabel: "ਪੰਜਾਬੀ" },
  { code: "kn-IN", englishName: "Kannada", nativeLabel: "ಕನ್ನಡ" },
];

export interface SampleScenario {
  id: string;
  title: string;
  languageCode: string;
  narrative: string;
}

export const SAMPLE_SCENARIOS: SampleScenario[] = [
  {
    id: "upi-fraud",
    title: "Online Financial Fraud (English)",
    languageCode: "en-IN",
    narrative:
      "Yesterday around 4:15 PM, someone called pretending to be bank support and I lost Rs 18,500 via a UPI transfer in Pune.",
  },
  {
    id: "marathi-bank",
    title: "Banking Fraud (Marathi)",
    languageCode: "mr-IN",
    narrative:
      "काल संध्याकाळी सातच्या सुमारास माझ्या बँक खात्यातून परवानगीशिवाय ₹12,000 काढले गेले आहेत. मी पुण्यातील कोथरूड भागात राहतो.",
  },
  {
    id: "hindi-harassment",
    title: "Online Harassment (Hindi)",
    languageCode: "hi-IN",
    narrative:
      "पिछले तीन दिनों से एक अज्ञात सोशल मीडिया अकाउंट से मुझे लगातार धमकी भरे संदेश भेजे जा रहे हैं।",
  },
  {
    id: "physical-theft",
    title: "Physical Theft (English)",
    languageCode: "en-IN",
    narrative:
      "My backpack containing my laptop was stolen from a parked car near MG Road Metro Station in Bengaluru at 7 PM.",
  },
  {
    id: "infra-complaint",
    title: "Public Infrastructure (English)",
    languageCode: "en-IN",
    narrative:
      "A broken water main has been flooding Lane 4 in Kothrud, Pune since Tuesday morning, damaging the road surface.",
  },
];
