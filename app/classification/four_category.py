"""CIPHER Four-Category Classification, Safety Triage, and Scope Governance.

Authoritative scope:
  - CYBERCRIME
  - ONLINE_FRAUD
  - WOMEN_SAFETY
  - CHILD_SAFETY

Zero citizen-controlled category selection: incidents are classified strictly
from natural-language narratives, transcripts, emails, and extracted evidence.
"""

from __future__ import annotations

import re
from typing import Any, Literal

from pydantic import BaseModel, Field

from app.notifications.i18n import resolve_language

PrimaryCategory = Literal[
    "CYBERCRIME",
    "ONLINE_FRAUD",
    "WOMEN_SAFETY",
    "CHILD_SAFETY",
]

ClassificationOutcome = Literal[
    "CLASSIFIED",
    "CLARIFICATION_REQUIRED",
    "OUT_OF_SCOPE",
    "SAFETY_ESCALATION",
    "MULTIPLE_INCIDENTS",
]

SUPPORTED_PRIMARY_CATEGORIES: tuple[PrimaryCategory, ...] = (
    "CYBERCRIME",
    "ONLINE_FRAUD",
    "WOMEN_SAFETY",
    "CHILD_SAFETY",
)

CATEGORY_DISPLAY_LABELS: dict[str, dict[str, str]] = {
    "CYBERCRIME": {
        "en": "Cybercrime",
        "hi": "साइबर अपराध",
        "mr": "सायबर गुन्हा",
        "gu": "સાયબર ક્રાઇમ",
        "bn": "সাইবার অপরাধ",
        "ta": "சைபர் குற்றம்",
        "te": "సైబర్ నేరం",
        "kn": "ಸೈಬರ್ ಅಪರಾಧ",
        "ml": "സൈബർ കുറ്റകൃത്യം",
        "pa": "ਸਾਈਬਰ ਅਪਰਾਧ",
    },
    "ONLINE_FRAUD": {
        "en": "Online Fraud",
        "hi": "ऑनलाइन धोखाधड़ी",
        "mr": "ऑनलाइन फसवणूक",
        "gu": "ઓનલાઇન છેતરપિંડી",
        "bn": "অনলাইন প্রতারণা",
        "ta": "ஆன்லைன் மோசடி",
        "te": "ఆన్‌లైన్ మోసం",
        "kn": "ಆನ್‌ಲೈನ್ ವಂಚನೆ",
        "ml": "ഓൺലൈൻ തട്ടിപ്പ്",
        "pa": "ਆਨਲਾਈਨ ਧੋਖਾਧੜੀ",
    },
    "WOMEN_SAFETY": {
        "en": "Women Safety",
        "hi": "महिला सुरक्षा",
        "mr": "महिला सुरक्षा",
        "gu": "મહિલા સુરક્ષા",
        "bn": "নারী নিরাপত্তা",
        "ta": "பெண்கள் பாதுகாப்பு",
        "te": "మహిళల భద్రత",
        "kn": "ಮಹಿಳಾ ಸುರಕ್ಷತೆ",
        "ml": "സ്ത്രീ സുരക്ഷ",
        "pa": "ਮਹਿਲਾ ਸੁਰੱਖਿਆ",
    },
    "CHILD_SAFETY": {
        "en": "Child Safety",
        "hi": "बाल सुरक्षा",
        "mr": "बाल सुरक्षा",
        "gu": "બાળ સુરક્ષા",
        "bn": "শিশু নিরাপত্তা",
        "ta": "குழந்தைகள் பாதுகாப்பு",
        "te": "పిల్లల భద్రత",
        "kn": "ಮಕ್ಕಳ ಸುರಕ್ಷತೆ",
        "ml": "കുട്ടികളുടെ സുരക്ഷ",
        "pa": "ਬਾਲ ਸੁਰੱਖਿਆ",
    },
}

CYBERCRIME_SUBCATEGORIES: tuple[str, ...] = (
    "Account hacking and unauthorized account access",
    "Social media impersonation",
    "Email account compromise",
    "Website hacking and unauthorized access",
    "Phishing and malicious-link attacks",
    "Cyberstalking",
    "Cyberbullying",
    "Online threats and digital harassment",
    "Identity theft",
    "Data breaches and unauthorized disclosure",
    "Ransomware and digital extortion",
    "Cryptocurrency-related cybercrime",
    "Online blackmail",
    "Other supported non-financial digital offences",
)

ONLINE_FRAUD_SUBCATEGORIES: tuple[str, ...] = (
    "UPI fraud",
    "Internet banking fraud",
    "Debit-card fraud",
    "Credit-card fraud",
    "E-wallet fraud",
    "Fraud calls and vishing",
    "Phishing-based financial fraud",
    "SIM-swap-related financial fraud",
    "Investment and trading scams",
    "Cryptocurrency investment scams",
    "Online shopping fraud",
    "Fake job and employment scams",
    "Matrimonial and relationship-based financial scams",
    "Business email compromise",
    "Other supported financial deception",
)

WOMEN_SAFETY_SUBCATEGORIES: tuple[str, ...] = (
    "Sexual harassment",
    "Stalking",
    "Voyeurism",
    "Sexual assault",
    "Domestic violence",
    "Dowry-related harassment",
    "Physical assault",
    "Workplace sexual harassment",
    "Cyber harassment against women",
    "Online threats and intimidation",
    "Image-based abuse",
    "Trafficking and exploitation",
    "Acid attacks",
    "Forced marriage-related threats",
    "Other supported women safety and dignity violations",
)

CHILD_SAFETY_SUBCATEGORIES: tuple[str, ...] = (
    "Child sexual abuse concerns",
    "Online grooming",
    "Online exploitation",
    "Child cyberbullying",
    "Online blackmail and threats",
    "Physical abuse",
    "School-related abuse",
    "Bullying and intimidation",
    "Corporal punishment",
    "Child trafficking",
    "Child labour and exploitation",
    "Neglect and abandonment",
    "Missing or endangered children",
    "Unsafe school transport",
    "Other supported child safety and protection concerns",
)

SUBCATEGORIES_BY_PRIMARY: dict[PrimaryCategory, tuple[str, ...]] = {
    "CYBERCRIME": CYBERCRIME_SUBCATEGORIES,
    "ONLINE_FRAUD": ONLINE_FRAUD_SUBCATEGORIES,
    "WOMEN_SAFETY": WOMEN_SAFETY_SUBCATEGORIES,
    "CHILD_SAFETY": CHILD_SAFETY_SUBCATEGORIES,
}

OUT_OF_SCOPE_MESSAGES: dict[str, str] = {
    "en": (
        "Thank you for contacting CIPHER. Currently, we accept grievances related to "
        "Cybercrime, Online Fraud, Women Safety and Child Safety. The issue you described "
        "does not fall within our supported grievance services, so we cannot register it "
        "through CIPHER. Please contact the appropriate authority."
    ),
    "hi": (
        "CIPHER से संपर्क करने के लिए धन्यवाद। वर्तमान में, हम केवल साइबर अपराध, ऑनलाइन धोखाधड़ी, "
        "महिला सुरक्षा और बाल सुरक्षा से संबंधित शिकायतें स्वीकार करते हैं। आपने जिस समस्या का वर्णन "
        "किया है वह हमारी समर्थित सेवाओं के दायरे में नहीं आती है, इसलिए हम इसे CIPHER के माध्यम से "
        "पंजीकृत नहीं कर सकते। कृपया संबंधित विभाग या प्राधिकरण से संपर्क करें।"
    ),
    "mr": (
        "CIPHER शी संपर्क साधल्याबद्दल धन्यवाद. सध्या आम्ही केवळ सायबर गुन्हे, ऑनलाइन फसवणूक, "
        "महिला सुरक्षा आणि बाल सुरक्षा यांशी संबंधित तक्रारी स्वीकारतो. तुम्ही नमूद केलेली समस्या "
        "आमच्या समर्थित तक्रार सेवांच्या कार्यकक्षेत येत नसल्याने आम्ही ती CIPHER द्वारे नोंदवू शकत नाही. "
        "कृपया संबंधित प्राधिकरणाशी संपर्क साधा."
    ),
    "gu": (
        "CIPHER નો સંપર્ક કરવા બદલ આભાર. હાલમાં અમે માત્ર સાયબર ક્રાઇમ, ઓનલાઇન છેતરપિંડી, "
        "મહિલા સુરક્ષા અને બાળ સુરક્ષા સંબંધિત ફરિયાદો જ સ્વીકારીએ છીએ. તમે જણાવેલી સમસ્યા "
        "અમારી સમર્થિત સેવાઓમાં આવતી ન હોવાથી અમે તેને CIPHER દ્વારા નોંધી શકતા નથી. "
        "કૃપા કરીને સંબંધિત સત્તાધિકારીનો સંપર્ક કરો."
    ),
    "bn": (
        "CIPHER-এর সাথে যোগাযোগ করার জন্য ধন্যবাদ। বর্তমানে আমরা কেবল সাইবার অপরাধ, অনলাইন প্রতারণা, "
        "নারী নিরাপত্তা এবং শিশু নিরাপত্তা সংক্রান্ত অভিযোগ গ্রহণ করি। আপনার বর্ণিত সমস্যাটি আমাদের "
        "সমর্থিত পরিষেবার আওতাভুক্ত নয়, তাই আমরা এটি CIPHER-এ নিবন্ধন করতে পারছি না। অনুগ্রহ করে সংশ্লিষ্ট কর্তৃপক্ষের সাথে যোগাযোগ করুন।"
    ),
    "ta": (
        "CIPHER-ஐத் தொடர்பு கொண்டதற்கு நன்றி. தற்போது சைபர் குற்றம், ஆன்லைன் மோசடி, பெண்கள் பாதுகாப்பு "
        "மற்றும் குழந்தைகள் பாதுகாப்பு தொடர்பான புகார்களை மட்டுமே நாங்கள் ஏற்கிறோம். நீங்கள் விவரித்த "
        "பிரச்சனை எங்கள் ஆதரிக்கப்படும் சேவைகளில் அடங்காததால், CIPHER மூலம் பதிவு செய்ய முடியாது. தயவுசெய்து சம்பந்தப்பட்ட அதிகாரிகளைத் தொடர்பு கொள்ளவும்."
    ),
    "te": (
        "CIPHER ను సంప్రదించినందుకు ధన్యవాదాలు. ప్రస్తుతం మేము సైబర్ నేరం, ఆన్‌లైన్ మోసం, మహిళల భద్రత "
        "మరియు పిల్లల భద్రతకు సంబంధించిన ఫిర్యాదులను మాత్రమే స్వీకరిస్తున్నాము. మీరు వివరించిన సమస్య "
        "మా మద్దతు ఉన్న సేవల పరిధిలోకి రాదు కనుక CIPHER ద్వారా నమోదు చేయలేము. దయచేసి సంబంధిత అధికారులను సంప్రదించండి."
    ),
    "kn": (
        "CIPHER ಅನ್ನು ಸಂಪರ್ಕಿಸಿದ್ದಕ್ಕಾಗಿ ಧನ್ಯವಾದಗಳು. ಪ್ರಸ್ತುತ ನಾವು ಸೈಬರ್ ಅಪರಾಧ, ಆನ್‌ಲೈನ್ ವಂಚನೆ, ಮಹಿಳಾ ಸುರಕ್ಷತೆ "
        "ಮತ್ತು ಮಕ್ಕಳ ಸುರಕ್ಷತೆಗೆ ಸಂಬಂಧಿಸಿದ ದೂರುಗಳನ್ನು ಮಾತ್ರ ಸ್ವೀಕರಿಸುತ್ತೇವೆ. ನೀವು ವಿವರಿಸಿದ ಸಮಸ್ಯೆ ನಮ್ಮ ಬೆಂಬಲಿತ "
        "ಸೇವೆಗಳ ವ್ಯಾಪ್ತಿಗೆ ಬಾರದ ಕಾರಣ, CIPHER ಮೂಲಕ ನೋಂದಾಯಿಸಲು ಸಾಧ್ಯವಿಲ್ಲ. ದಯವಿಟ್ಟು ಸಂಬಂಧಿತ ಅಧಿಕಾರಿಗಳನ್ನು ಸಂಪರ್ಕಿಸಿ."
    ),
    "ml": (
        "CIPHER-മായി ബന്ധപ്പെട്ടതിന് നന്ദി. നിലവിൽ സൈബർ കുറ്റകൃത്യം, ഓൺലൈൻ തട്ടിപ്പ്, സ്ത്രീ സുരക്ഷ, "
        "കുട്ടികളുടെ സുരക്ഷ എന്നിവയുമായി ബന്ധപ്പെട്ട പരാതികൾ മാത്രമാണ് ഞങ്ങൾ സ്വീകരിക്കുന്നത്. നിങ്ങൾ വിവരിച്ച "
        "പ്രശ്നം ഞങ്ങളുടെ പിന്തുണയുള്ള സേവനങ്ങളിൽ ഉൾപ്പെടാത്തതിനാൽ CIPHER വഴി രജിസ്റ്റർ ചെയ്യാനാവില്ല. ദയവായി ബന്ധപ്പെട്ട അധികാരികളെ സമീപിക്കുക."
    ),
    "pa": (
        "CIPHER ਨਾਲ ਸੰਪਰਕ ਕਰਨ ਲਈ ਧੰਨਵਾਦ। ਫਿਲਹਾਲ ਅਸੀਂ ਸਿਰਫ਼ ਸਾਈਬਰ ਅਪਰਾਧ, ਆਨਲਾਈਨ ਧੋਖਾਧੜੀ, ਮਹਿਲਾ ਸੁਰੱਖਿਆ "
        "ਅਤੇ ਬਾਲ ਸੁਰੱਖਿਆ ਨਾਲ ਸੰਬੰਧਿਤ ਸ਼ਿਕਾਇਤਾਂ ਹੀ ਸਵੀਕਾਰ ਕਰਦੇ ਹਾਂ। ਤੁਹਾਡੇ ਵੱਲੋਂ ਦੱਸੀ ਸਮੱਸਿਆ ਸਾਡੀਆਂ ਸੇਵਾਵਾਂ ਦੇ "
        "ਘੇਰੇ ਵਿੱਚ ਨਹੀਂ ਆਉਂਦੀ, ਇਸ ਲਈ ਅਸੀਂ ਇਸਨੂੰ CIPHER ਰਾਹੀਂ ਦਰਜ ਨਹੀਂ ਕਰ ਸਕਦੇ। ਕਿਰਪਾ ਕਰਕੇ ਸੰਬੰਧਿਤ ਅਧਿਕਾਰੀਆਂ ਨਾਲ ਸੰਪਰਕ ਕਰੋ।"
    ),
}

CLARIFICATION_MESSAGES: dict[str, dict[str, str]] = {
    "online_trouble": {
        "en": (
            "Could you explain whether money was deducted or lost, whether someone gained "
            "unauthorized access to your account, or whether someone is threatening or harassing you?"
        ),
        "hi": (
            "क्या आप बता सकते हैं कि क्या आपके खाते से पैसे कटे हैं, किसी ने आपके खाते में अनाधिकृत "
            "प्रवेश किया है, या कोई आपको ऑनलाइन धमका रहा है या परेशान कर रहा है?"
        ),
        "mr": (
            "तुमच्या खात्यातून पैसे वजा झाले आहेत का, कोणीतरी तुमच्या खात्यात अनधिकृत प्रवेश केला आहे का, "
            "की कोणीतरी तुम्हाला ऑनलाइन धमकावत किंवा त्रास देत आहे, हे कृपया स्पष्ट कराल का?"
        ),
        "gu": (
            "શું તમારા ખાતામાંથી પૈસા કપાયા છે, કોઈએ તમારા ખાતામાં અનધિકૃત પ્રવેશ કર્યો છે, "
            "કે કોઈ તમને ઓનલાઈન ધમકી કે હેરાનગતિ આપી રહ્યું છે તે જણાવશો?"
        ),
    },
    "financial_or_digital": {
        "en": (
            "Could you explain whether money was deducted from your account, or whether someone "
            "gained unauthorized access to your account without a financial transaction?"
        ),
        "hi": (
            "क्या आप बता सकते हैं कि आपके खाते से पैसे काटे गए हैं, या बिना किसी वित्तीय लेनदेन के "
            "किसी ने आपके खाते तक अनधिकृत पहुँच बनाई है?"
        ),
        "mr": (
            "तुमच्या खात्यातून पैसे वजा झाले आहेत का, की आर्थिक व्यवहाराशिवाय कोणीतरी तुमच्या "
            "खात्यात अनधिकृत प्रवेश केला आहे?"
        ),
        "gu": (
            "શું તમારા ખાતામાંથી પૈસા કપાયા છે કે નાણાકીય વ્યવહાર વિના કોઈએ તમારા ખાતામાં "
            "અનધિકૃત પ્રવેશ કર્યો છે?"
        ),
    },
    "child_concern": {
        "en": (
            "Is the child currently in a safe place, and could you share briefly what happened "
            "to the child (online, at school, at home, or elsewhere)?"
        ),
        "hi": (
            "क्या बच्चा अभी सुरक्षित स्थान पर है, और क्या आप संक्षेप में बता सकते हैं कि बच्चे के "
            "साथ क्या हुआ (ऑनलाइन, स्कूल में, घर पर या कहीं और)?"
        ),
        "mr": (
            "मूल सध्या सुरक्षित ठिकाणी आहे का, आणि मुलासोबत नेमके काय घडले "
            "(ऑनलाइन, शाळेत, घरी किंवा इतरत्र) हे थोडक्यात सांगाल का?"
        ),
        "gu": (
            "શું બાળક હાલમાં સુરક્ષિત જગ્યાએ છે, અને બાળક સાથે શું બન્યું તે ટૂંકમાં જણાવશો?"
        ),
    },
    "threat_concern": {
        "en": (
            "Are you currently safe? Could you share who is threatening you and whether "
            "this is happening in person, over the phone, or online?"
        ),
        "hi": (
            "क्या आप अभी सुरक्षित हैं? क्या आप बता सकते हैं कि कौन धमकी दे रहा है और यह आमने-सामने, "
            "फ़ोन पर या ऑनलाइन हो रहा है?"
        ),
        "mr": (
            "तुम्ही सध्या सुरक्षित आहात का? कोण धमकी देत आहे आणि हे समोरासमोर, फोनवर की ऑनलाइन "
            "सुरू आहे हे सांगाल का?"
        ),
        "gu": (
            "શું તમે હાલમાં સુરક્ષિત છો? કોણ ધમકી આપી રહ્યું છે અને તે રૂબરૂ, ફોન પર કે "
            "ઓનલાઈન થઈ રહ્યું છે?"
        ),
    },
    "generic": {
        "en": (
            "Could you share a few more details about what happened, who was affected, "
            "and when the incident occurred?"
        ),
        "hi": "कृपया थोड़ा और विवरण दें कि क्या हुआ, कौन प्रभावित हुआ और यह घटना कब हुई?",
        "mr": "नेमके काय घडले, कोण प्रभावित झाले आणि ही घटना कधी घडली याबाबत थोडी अधिक माहिती द्याल का?",
        "gu": "શું બન્યું, કોણ પ્રભાવિત થયું અને ઘટના ક્યારે બની તે વિશે વધુ વિગત જણાવશો?",
        "bn": "কী ঘটেছে, কে প্রভাবিত হয়েছে এবং ঘটনাটি কখন ঘটেছে সে সম্পর্কে আর একটু বিস্তারিত জানাবেন কি?",
        "ta": "என்ன நடந்தது, யார் பாதிக்கப்பட்டார்கள், எப்போது நடந்தது என்பதைப் பற்றி இன்னும் கொஞ்சம் விவரம் பகிர முடியுமா?",
        "te": "ఏమి జరిగింది, ఎవరు ప్రభావితమయ్యారు మరియు ఈ సంఘటన ఎప్పుడు జరిగిందో మరికొంత వివరాలు చెప్పగలరా?",
        "kn": "ಏನಾಯಿತು, ಯಾರು ಪ್ರಭಾವಿತರಾದರು ಮತ್ತು ಈ ಘಟನೆ ಯಾವಾಗ ನಡೆಯಿತು ಎಂಬುದರ ಕುರಿತು ಇನ್ನಷ್ಟು ವಿವರಗಳನ್ನು ಹಂಚಿಕೊಳ್ಳುವಿರಾ?",
        "ml": "എന്താണ് സംഭവിച്ചത്, ആരെയാണ് ബാധിച്ചത്, സംഭവം എപ്പോഴാണ് നടന്നത് എന്നതിനെക്കുറിച്ച് കുറച്ചുകൂടി വിവരങ്ങൾ പങ്കുവെക്കാമോ?",
        "pa": "ਕੀ ਹੋਇਆ, ਕੌਣ ਪ੍ਰਭਾਵਿਤ ਹੋਇਆ ਅਤੇ ਇਹ ਘਟਨਾ ਕਦੋਂ ਵਾਪਰੀ, ਇਸ ਬਾਰੇ ਥੋੜ੍ਹੀ ਹੋਰ ਜਾਣਕਾਰੀ ਦੇ ਸਕਦੇ ਹੋ?",
    },
}


class SafetyTriageResult(BaseModel):
    """Independent safety-triage outcome computed before ordinary questioning."""

    safety_flags: list[str] = Field(default_factory=list)
    escalation_required: bool = False
    immediate_danger: bool = False
    csam_risk_detected: bool = False
    helplines: list[str] = Field(default_factory=list)
    emergency_guidance: str | None = None


class FourCategoryClassification(BaseModel):
    """Schema-validated CIPHER Four-Category classification result."""

    is_supported: bool
    primary_category: PrimaryCategory | None = None
    subcategory: str | None = None
    secondary_categories: list[PrimaryCategory] = Field(default_factory=list)
    incident_type: str | None = None
    classification_confidence: float = Field(ge=0.0, le=1.0)
    classification_reason: str
    safety_flags: list[str] = Field(default_factory=list)
    missing_clarification: str | None = None
    classification_status: ClassificationOutcome
    multiple_incidents_detected: bool = False
    assessment_disclaimer: str = (
        "AI intake assessment for routing only; not a judicial determination, police FIR, or official agency report."
    )


def get_category_label(category: str | None, language: str = "English") -> str:
    if not category:
        return "Clarification Required"
    code = resolve_language(language).code
    entry = CATEGORY_DISPLAY_LABELS.get(category)
    if entry:
        return entry.get(code) or entry["en"]
    return category.replace("_", " ").title()


def get_out_of_scope_message(language: str = "English") -> str:
    code = resolve_language(language).code
    return OUT_OF_SCOPE_MESSAGES.get(code) or OUT_OF_SCOPE_MESSAGES["en"]


def get_clarification_message(kind: str, language: str = "English") -> str:
    code = resolve_language(language).code
    bucket = CLARIFICATION_MESSAGES.get(kind) or CLARIFICATION_MESSAGES["generic"]
    return bucket.get(code) or bucket["en"]


# ---- Safety patterns ----
_IMMEDIATE_VIOLENCE_RE = re.compile(
    r"\b(kill me|attacking me|right now|at my door|bleeding|acid attack|acid threat|throw(?:ing|n)?\s+(?:an?\s+)?acid|pour(?:ing)?\s+acid|acid\s+on\s+(?:me|her|him|my\s+face)|beating me|choking|kidnap|abduct|weapon|knife|gun|immediate danger|hurt me now|threaten(?:ed|s|ing)?\s+to\s+(?:kill|harm|attack|beat|stab|shoot|burn|throw\s+acid))\b|"
    r"(अभी मार|जान का खतरा|खून|हमला कर रहा|दरवाजे पर|एसिड फेंक|तेज़ाब फेंक|अताच मार|जीवाला धोका|हल्ला)|\b(tezaab|tezab|acid\s+phek)\b",
    re.IGNORECASE,
)
_NON_THREAT_CONTEXT_RE = re.compile(
    r"\b(chemistry\s+(?:lab|class|experiment)|acid\s+rain|hydrochloric\s+acid|sulfuric\s+acid|essay\s+about|news\s+article|hypothetical(?:ly)?|fictional|movie\s+scene|policy\s+discussion|law\s+regarding|statute\s+on|never\s+threatened|not\s+threatened|did\s+not\s+threaten|no\s+acid\s+attack)\b",
    re.IGNORECASE,
)
_STALKING_ACTIVE_RE = re.compile(
    r"\b(follows? me|following me|stalking|stalker|chasing me|outside my house|waiting outside)\b|"
    r"(पाठलाग करत|पीछा करत|पीछा कर रहा)",
    re.IGNORECASE,
)
_ACTIVE_FRAUD_RE = re.compile(
    r"\b(deducted|debited|unauthorized transaction|upi|otp|fraud|scam|scammed|cheated|phishing link|bank account|transfer|trading platform|money lost|rs\.?\s*\d|₹\s*\d)\b|"
    r"(पैसे काटे|फसवणूक|धोखाधड़ी)",
    re.IGNORECASE,
)
_EXTORTION_RE = re.compile(
    r"\b(blackmail|extortion|ransom|threaten|morphed photo|private photo|intimate image|leaked photo|sextortion)\b|"
    r"(ब्लैकमेल|धमकी|बदनाम)",
    re.IGNORECASE,
)
_CSAM_EXPLICIT_RE = re.compile(
    r"\b(csam|child pornography|child sexual abuse material|nude child|explicit image of child|minor nude|child sex video)\b",
    re.IGNORECASE,
)

# ---- Child signals ----
_CHILD_SUBJECT_RE = re.compile(
    r"\b(my child|my son|my daughter|minor|student|schoolchild|school student|kid|under 18|12 year old|13 year old|14 year old|15 year old|16 year old|17 year old|child in my neighbourhood|child labour|child labor|child marriage|corporal punishment|pocso|school bus|school van|unsafe school transport|teacher hit|beaten by teacher)\b|"
    r"(माझ्या मुलाला|माझ्या मुलीला|माझा मुलगा|माझी मुलगी|बालक|शाळकरी|मेरा बेटा|मेरी बेटी|बच्चा|स्कूल के छात्र|"
    r"મારો દીકરો|મારી દીકરી|બાળક|શાળાના વિદ્યાર્થી|আমার ছেলে|আমার মেয়ে|শিশু|স্কুল ছাত্র|"
    r"என் மகன்|என் மகள்|குழந்தை|பள்ளி மாணவர்|నా కొడుకు|నా కూతురు|పిల్లవాడు|పాఠశాల విద్యార్థి|"
    r"ನನ್ನ ಮಗ|ನನ್ನ ಮಗಳು|ಮಗು|ಶಾಲಾ ವಿದ್ಯಾರ್ಥಿ|എന്റെ മകൻ|എന്റെ മകൾ|കുട്ടി|സ്കൂൾ വിദ്യാർത്ഥി|"
    r"ਮੇਰਾ ਪੁੱਤਰ|ਮੇਰੀ ਧੀ|ਬੱਚਾ|ਸਕੂਲ ਵਿਦਿਆਰਥੀ)",
    re.IGNORECASE,
)
_CHILD_EXPLICIT_HARM_RE = re.compile(
    r"\b(groom(?:ed|ing)?|manipulate my child|bullied|bullying|threatened|abuse|corporal punishment|physically punished|punished by (school|teacher)|trafficking|child labour|child labor|neglect|abandon|missing child|endangered|unsafe|hit|beaten|harass|scam|cheated|molest)\b|"
    r"(छळ|त्रास|धमकी|मारहाण|शोषण|गुमशुदा|માર|હેરાન|শোষণ|নির্যাতন|হুমকি|துன்புறுத்தல்|அச்சுறுத்தல்|வேధింపు|బెదిరింపు|ಕಿರುಕುಳ|ಬೆದರಿಕೆ|പീഡനം|ഭീഷണി|ਤੰਗ|ਧਮਕੀ)",
    re.IGNORECASE,
)

# ---- Women safety signals ----
_WOMEN_SAFETY_RE = re.compile(
    r"\b(sexual harassment|stalking|follows me|following me|voyeurism|sexual assault|domestic violence|dowry|husband.{0,24}threaten(?:ed|s|ing)?|husband.{0,24}assault(?:ed|s|ing)?|husband.{0,24}beat(?:en|s|ing)?|partner.{0,24}threaten(?:ed|s|ing)?.{0,24}acid|throw(?:ing|n)?\s+(?:an?\s+)?acid|pour(?:ing)?\s+acid|acid\s+on\s+(?:me|her|my\s+face)|acid attack|workplace sexual|internal committee|private\s+(?:photo(?:graph)?s?|images?|pictures?).{0,24}without(?:\s+(?:my|her|their|the))?\s+consent|woman'?s private photographs?|threatening to share.{0,30}(?:private|intimate)\s+(?:photo(?:graph)?s?|images?|videos?)|intimate.{0,40}without(?:\s+(?:my|her|their|the))?\s+consent|morphed.{0,30}(?:intimate|private|obscene|nude).{0,20}(?:photo(?:graph)?s?|images?|videos?)|image[- ]based abuse|forced marriage|molest|eve teasing|groping|trafficking of women|woman.{0,24}harass|woman.{0,24}stalk|woman.{0,24}assault|pathlag|majha pathlag|piichha|picha kar raha|tezaab|tezab|acid\s+phek)\b|"
    r"(महिला सुरक्षा|पाठलाग|छळ|हुंडा|घरेलू हिंसा|दहेज|छेड़छाड़|यौन उत्पीड़न|पीछा करत|कार्यस्थल.*धमकी|एसिड फेंक|तेज़ाब फेंक|"
    r"પીછો કરે|છેડતી|ઘરેલુ હિંસા|દહેજ|নারী নির্যাতন|পিছু নেওয়া|যৌন হয়রানি|"
    r"பெண்கள் பாதுகாப்பு|பின்தொடர்தல்|பாலியல் துன்புறுத்தல்|குடும்ப வன்முறை|"
    r"మహిళల భద్రత|వెంటాడటం|లైంగిక వేధింపు|గృహ హింస|"
    r"ಮಹಿಳಾ ಸುರಕ್ಷತೆ|ಹಿಂಬಾಲಿಸುವಿಕೆ|ಲೈಂಗಿಕ ಕಿರುಕುಳ|ಕೌಟುಂಬಿಕ ಹಿಂಸೆ|"
    r"സ്ത്രീ സുരക്ഷ|പിന്തുടരുന്നു|ലൈംഗിക പീഡനം|ഗാർഹിക പീഡനം|"
    r"ਮਹਿਲਾ ਸੁਰੱਖਿਆ|ਪਿੱਛਾ ਕਰ|ਘਰੇਲੂ ਹਿੰਸਾ|ਛੇੜਛਾੜ)",
    re.IGNORECASE,
)

# ---- Online fraud signals ----
_ONLINE_FRAUD_RE = re.compile(
    r"\b(upi fraud|upi|gpay|google pay|phonepe|paytm|net ?banking|internet banking|debit card|credit card|e-wallet|wallet|vishing|bank customer support|bank support|pretending to be.*bank|impersonating.*bank|kyc update|sim swap|investment scam|trading platform|cannot withdraw|crypto.*scam|online shopping fraud|seller disappeared|fake job|job scam|matrimonial scam|business email compromise|unauthorized.*transaction|deducted from my bank|debited from|refund scam|₹\s*[\d,]+|rs\.?\s*[\d,]+|rupees|cheated of money|money deducted|lost money|paise kat|paise gele|fasavnuk|dhoka|dhokha|chetarapindi|paisa kapaya)\b|"
    r"(पैसे काढले|बँक खाते|ऑनलाइन फसवणूक|यूपीआय|धोखाधड़ी|पैसे कट|"
    r"પૈસા કપાયા|ઓનલાઇન છેતરપિંડી|બેંક ખાતું|ટাকা কেটে|অনলাইন প্রতারণা|ব্যাংক অ্যাকাউন্ট|"
    r"பணம் கழிக்கப்பட்டது|ஆன்லைன் மோசடி|வங்கி கணக்கு|డబ్బు కట్|ఆన్‌లైన్ మోసం|బ్యాంకు ఖాతా|"
    r"ಹಣ ಕಡಿತ|ಆನ್‌ಲೈನ್ ವಂಚನೆ|ಬ್ಯಾಂಕ್ ಖಾತೆ|പണം നഷ്ടപ്പെട്ടു|ഓൺലൈൻ തട്ടിപ്പ്|ബാങ്ക് അക്കൗണ്ട്|"
    r"ਪੈਸੇ ਕੱਟੇ|ਆਨਲਾਈਨ ਧੋਖਾਧੜੀ|ਬੈਂਕ ਖਾਤਾ)",
    re.IGNORECASE,
)

# ---- Cybercrime signals ----
_CYBERCRIME_RE = re.compile(
    r"\b(hacked|hack|unauthorized access|changed my password|account takeover|hijacked|fake profile|fake facebook|fake instagram|impersonat|my photographs|email.*compromised|email account.*without.*permission|accessed without.*permission|email.*accessed|website hacked|phishing|malicious link|cyberstalking|cyberbullying|digital harassment|anonymous messages|identity theft|data breach|ransomware|digital extortion|online blackmail|cryptocurrency cybercrime|morphed|instagram account|facebook account|whatsapp hacked|telegram hacked|linkedin hacked|account hack|dhamki de raha)\b|"
    r"(हैक|बनावट खाते|सायबर|बदनामी|हॅक|बनावट प्रोफाइल|"
    r"હેક|નકલી એકાઉન્ટ|સાયબર|হ্যাক|ভুয়া অ্যাকাউন্ট|সাইবার|"
    r"ஹேக்|போலி கணக்கு|சைபர்|హ్యాక్|నకిలీ ఖాతా|సైబర్|"
    r"ಹ್ಯಾಕ್|ನಕಲಿ ಖಾತೆ|ಸೈಬರ್|ഹാക്കിംഗ്|വ്യാജ അക്കൗണ്ട്|സൈബർ|"
    r"ਹੈਕ|ਜਾਅਲੀ ਖਾਤਾ|ਸਾਈਬਰ)",
    re.IGNORECASE,
)

# ---- Out-of-scope civic/municipal/civil disputes ----
_OUT_OF_SCOPE_RE = re.compile(
    r"\b(pothole|potholes|road damage|damaged road|broken road|garbage|trash|waste dumping|rubbish|water shortage|no water|water pipe|water leak|drinking water|electricity outage|power cut|streetlight|street light|drainage|blocked drain|stormwater|sewage|playground|swings are broken|hospital maintenance|hospital cleaning|property boundary|land dispute|property dispute|pension delay|ration card|passport delay|bus stop|municipal corporation|sanitation)\b|"
    r"(रस्ता खराब|खड्डे|कचरा|पाणी पुरवठा|वीज खंडित|पथदिवे|गटार|सड़क|नाला|बिजली कटौती|जमीन विवाद|"
    r"રસ્તા પર ખાડા|કચરો|પાણીની સમસ્યા|વીજળી કાપ|রাস্তার গর্ত|আবর্জনা|বিদ্যুৎ বিভ্রাট|"
    r"குப்பை|தெருவிளக்கு|சாலை குழி|చెత్త|వీధి దీపాలు|రోడ్డు గుంతలు|ಕಸ|ರಸ್ತೆ ಗುಂಡಿ|ವಿದ್ಯುತ್ ಕಡಿತ|മാലിന്യം|റോഡ് കുഴി|ਕੂੜਾ|ਟੋਏ|ਬਿਜਲੀ ਕੱਟ)",
    re.IGNORECASE,
)

# ---- Ambiguous phrases requiring clarification before classification ----
_VAGUE_AMBIGUOUS_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"^\s*someone is troubling me online\.?\s*$", re.I), "online_trouble"),
    (re.compile(r"^\s*i have lost something through an online transaction\.?\s*$", re.I), "financial_or_digital"),
    (re.compile(r"^\s*my (daughter|son|child) is facing problems\.?\s*$", re.I), "child_concern"),
    (re.compile(r"^\s*i am being threatened\.?\s*$", re.I), "threat_concern"),
)


_GUIDANCE_I18N: dict[str, dict[str, str]] = {
    "immediate_danger": {
        "en": "If you or anyone else is in immediate physical danger, please call 112 (Emergency Response Support System) or reach a safe location right away.",
        "hi": "यदि आप या कोई अन्य व्यक्ति तत्काल शारीरिक खतरे में है, तो कृपया तुरंत 112 पर कॉल करें या सुरक्षित स्थान पर जाएं।",
        "mr": "तुम्ही किंवा इतर कोणी तात्काळ शारीरिक धोक्यात असल्यास, कृपया लगेच 112 वर कॉल करा किंवा सुरक्षित ठिकाणी जा.",
        "gu": "જો તમે અથવા અન્ય કોઈ તાત્કાલિક શારીરિક જોખમમાં હોય, તો કૃપા કરીને તરત જ 112 પર કૉલ કરો અથવા સુરક્ષિત સ્થળે જાઓ.",
    },
    "women_helpline": {
        "en": "For urgent assistance, you can call Women Helpline 181 or Emergency 112. Note: CIPHER is an intake-assistance platform and has not directly alerted police or emergency services.",
        "hi": "तत्काल सहायता के लिए आप महिला हेल्पलाइन 181 या आपातकालीन नंबर 112 पर कॉल कर सकती हैं। नोट: CIPHER केवल शिकायत संग्रह मंच है और इसने सीधे पुलिस को सूचित नहीं किया है।",
        "mr": "तातडीच्या मदतीसाठी तुम्ही महिला हेल्पलाइन 181 किंवा आपत्कालीन 112 वर कॉल करू शकता. टीप: CIPHER हे केवळ तक्रार नोंदणी माध्यम आहे आणि पोलिसांनी थेट संपर्क साधलेला नाही.",
        "gu": "તાત્કાલિક મદદ માટે તમે મહિલા હેલ્પલાઇન 181 અથવા ઇમરજન્સી 112 પર કૉલ કરી શકો છો.",
    },
    "child_helpline": {
        "en": "For immediate child protection support, you can contact Child Helpline 1098 or Emergency 112. CIPHER protects minor-related records under restricted access and is not a substitute for an emergency call.",
        "hi": "बच्चे की तत्काल सुरक्षा के लिए चाइल्ड हेल्पलाइन 1098 या 112 पर संपर्क करें। CIPHER आपातकालीन कॉल का विकल्प नहीं है।",
        "mr": "मुलाच्या तात्काळ संरक्षणासाठी चाइल्ड हेल्पलाइन 1098 किंवा 112 वर संपर्क साधा. CIPHER हा आपत्कालीन कॉलचा पर्याय नाही.",
        "gu": "બાળકની તાત્કાલિક સુરક્ષા માટે ચાઇલ્ડ હેલ્પલાઇન 1098 અથવા 112 પર સંપર્ક કરો.",
    },
    "fraud_helpline": {
        "en": "For financial cyber fraud, immediately call helpline 1930 (or report on https://cybercrime.gov.in/) and alert your bank to freeze/block the account before evidence traces expire. CIPHER intake does not automatically lodge an NCRP or bank complaint.",
        "hi": "वित्तीय साइबर धोखाधड़ी के लिए तुरंत हेल्पलाइन 1930 पर कॉल करें (या https://cybercrime.gov.in/ पर रिपोर्ट करें) और अपने बैंक को सूचित करें। CIPHER में ड्राफ्ट बनने से स्वतः NCRP शिकायत दर्ज नहीं होती।",
        "mr": "आर्थिक सायबर फसवणुकीसाठी तात्काळ 1930 हेल्पलाइनवर कॉल करा (किंवा https://cybercrime.gov.in/ वर तक्रार नोंदवा) आणि बँकेला खाते गोठवण्यास कळवा. CIPHER मध्ये मसुदा केल्याने आपोआप NCRP तक्रार दाखल होत नाही.",
        "gu": "નાણાકીય સાયબર છેતરપિંડી માટે તરત જ હેલ્પલાઇન 1930 પર કૉલ કરો (અથવા https://cybercrime.gov.in/ પર જાણ કરો) અને તમારી બેંકને જાણ કરો.",
    },
}


def evaluate_safety_triage(
    text: str,
    *,
    primary_category: str | None = None,
    language: str = "English",
) -> SafetyTriageResult:
    """Detect emergency threats, ongoing stalking, child endangerment, or active financial fraud."""
    raw = (text or "").strip()
    lang_code = resolve_language(language).code
    flags: list[str] = []
    helplines: list[str] = []
    guidance_parts: list[str] = []
    immediate_danger = False
    csam_risk = False

    def _loc(key: str) -> str:
        bucket = _GUIDANCE_I18N.get(key, {})
        return bucket.get(lang_code) or bucket.get("en", "")

    if _CSAM_EXPLICIT_RE.search(raw):
        csam_risk = True
        flags.append("CSAM_RISK_BLOCK")
        helplines.extend(["1098", "112"])
        guidance_parts.append(
            "Do NOT upload or share explicit imagery involving minors. Please report immediately via Child Helpline 1098, "
            "Emergency Response 112, or NCPCR POCSO e-Box (https://pocso.ncpcr.gov.in/public/lodge-complaints)."
        )

    if _IMMEDIATE_VIOLENCE_RE.search(raw):
        immediate_danger = True
        flags.append("IMMEDIATE_PHYSICAL_DANGER")
        helplines.append("112")
        guidance_parts.append(_loc("immediate_danger"))

    if _STALKING_ACTIVE_RE.search(raw) or primary_category == "WOMEN_SAFETY":
        if _STALKING_ACTIVE_RE.search(raw):
            flags.append("ONGOING_STALKING_OR_SAFETY_RISK")
            immediate_danger = True
        if "WOMEN_SAFETY_RESOURCES" not in flags and (
            primary_category == "WOMEN_SAFETY" or _WOMEN_SAFETY_RE.search(raw)
        ):
            flags.append("WOMEN_SAFETY_RESOURCES")
        helplines.extend(["112", "181"])
        guidance_parts.append(_loc("women_helpline"))

    if primary_category == "CHILD_SAFETY" or (_CHILD_SUBJECT_RE.search(raw) and _CHILD_EXPLICIT_HARM_RE.search(raw)):
        if "CHILD_SAFEGUARDING_ACTIVE" not in flags:
            flags.append("CHILD_SAFEGUARDING_ACTIVE")
        helplines.extend(["1098", "112"])
        guidance_parts.append(_loc("child_helpline"))

    if primary_category == "ONLINE_FRAUD" or _ACTIVE_FRAUD_RE.search(raw):
        if "ACTIVE_FINANCIAL_FRAUD_ADVISORY" not in flags:
            flags.append("ACTIVE_FINANCIAL_FRAUD_ADVISORY")
        helplines.append("1930")
        guidance_parts.append(_loc("fraud_helpline"))

    if _EXTORTION_RE.search(raw):
        flags.append("EXTORTION_OR_COERCION")

    # Deduplicate helplines preserving order
    dedup_helplines = list(dict.fromkeys(helplines))
    dedup_flags = list(dict.fromkeys(flags))
    guidance = "\n".join(dict.fromkeys(guidance_parts)) if guidance_parts else None
    escalation = bool(immediate_danger or csam_risk or "CHILD_SAFEGUARDING_ACTIVE" in dedup_flags)

    return SafetyTriageResult(
        safety_flags=dedup_flags,
        escalation_required=escalation,
        immediate_danger=immediate_danger,
        csam_risk_detected=csam_risk,
        helplines=dedup_helplines,
        emergency_guidance=guidance,
    )


def _match_subcategory(primary: PrimaryCategory, text: str) -> str:
    low = text.lower()
    if primary == "ONLINE_FRAUD":
        if "upi" in low or "gpay" in low or "phonepe" in low or "paytm" in low:
            return "UPI fraud"
        if "trading" in low or "investment" in low:
            return "Cryptocurrency investment scams" if "crypto" in low else "Investment and trading scams"
        if "shopping" in low or "seller disappeared" in low or "ordered" in low:
            return "Online shopping fraud"
        if "job" in low or "employment" in low:
            return "Fake job and employment scams"
        if "credit card" in low:
            return "Credit-card fraud"
        if "debit card" in low:
            return "Debit-card fraud"
        if "sim swap" in low:
            return "SIM-swap-related financial fraud"
        if "customer support" in low or "bank support" in low or "pretending to be bank" in low or "vishing" in low or "phone call" in low:
            return "Fraud calls and vishing"
        if "phishing" in low or "link" in low:
            return "Phishing-based financial fraud"
        return "Other supported financial deception"

    if primary == "CYBERCRIME":
        if "instagram" in low or "facebook" in low or "fake profile" in low or "fake account" in low or "impersonat" in low:
            if "hacked" in low or "changed my password" in low:
                return "Account hacking and unauthorized account access"
            return "Social media impersonation"
        if "email" in low and ("hacked" in low or "without my permission" in low or "compromised" in low):
            return "Email account compromise"
        if "hacked" in low or "unauthorized access" in low or "account takeover" in low:
            return "Account hacking and unauthorized account access"
        if "ransomware" in low or "extortion" in low:
            return "Ransomware and digital extortion"
        if "blackmail" in low:
            return "Online blackmail"
        if "stalk" in low:
            return "Cyberstalking"
        if "bully" in low:
            return "Cyberbullying"
        if "threat" in low or "harass" in low or "anonymous" in low:
            return "Online threats and digital harassment"
        if "identity theft" in low:
            return "Identity theft"
        if "phishing" in low or "malicious link" in low:
            return "Phishing and malicious-link attacks"
        return "Other supported non-financial digital offences"

    if primary == "WOMEN_SAFETY":
        if "workplace" in low:
            return "Workplace sexual harassment"
        if "husband" in low or "domestic" in low or "dowry" in low:
            return "Dowry-related harassment" if "dowry" in low else "Domestic violence"
        if "private photo" in low or "intimate" in low or "morphed" in low or "non-consensual" in low:
            return "Image-based abuse"
        if "stalk" in low or "follows me" in low or "following me" in low:
            return "Stalking"
        if "sexual assault" in low or "rape" in low:
            return "Sexual assault"
        if "sexual harassment" in low:
            return "Sexual harassment"
        if "acid" in low:
            return "Acid attacks"
        if "threat" in low or "extort" in low:
            return "Online threats and intimidation"
        return "Other supported women safety and dignity violations"

    # CHILD_SAFETY
    if re.search(r"\bgroom(?:ed|ing)?\b", low) or ("manipulate" in low and "social media" in low):
        return "Online grooming"
    if "bullied" in low or "bullying" in low:
        return "Child cyberbullying" if ("online" in low or "social media" in low) else "Bullying and intimidation"
    if "corporal punishment" in low or "teacher" in low or "school staff" in low or "school" in low:
        if "transport" in low or "bus" in low or "van" in low:
            return "Unsafe school transport"
        return "Corporal punishment" if "punish" in low else "School-related abuse"
    if "labour" in low or "labor" in low:
        return "Child labour and exploitation"
    if "traffick" in low:
        return "Child trafficking"
    if "missing" in low:
        return "Missing or endangered children"
    if "sexual" in low or "pocso" in low:
        return "Child sexual abuse concerns"
    if "abuse" in low:
        return "Physical abuse"
    return "Other supported child safety and protection concerns"


def _detect_multiple_unrelated_incidents(text: str) -> bool:
    """Detect clearly separated multiple distinct incidents in one message."""
    low = text.lower()
    explicit_split = bool(
        re.search(r"\b(two separate issues|two incidents|another unrelated issue|also separately|incident 1|complaint 1)\b", low)
    )
    if explicit_split:
        return True
    # E.g. municipal pothole + unrelated cyber fraud, OR physical assault + unrelated trading scam
    has_oos = bool(_OUT_OF_SCOPE_RE.search(text))
    has_supported = bool(_ONLINE_FRAUD_RE.search(text) or _CYBERCRIME_RE.search(text) or _WOMEN_SAFETY_RE.search(text) or _CHILD_SUBJECT_RE.search(text))
    if has_oos and has_supported and len(text) > 120:
        return True
    return False


def classify_four_category_deterministic(
    text: str,
    *,
    llm_proposal: dict[str, Any] | None = None,
    language: str = "English",
    existing_primary: PrimaryCategory | None = None,
    existing_secondary: list[PrimaryCategory] | None = None,
) -> FourCategoryClassification:
    """Authoritative 4-category scope, precedence, multi-label, and safety classifier."""
    raw = (text or "").strip()
    prop = llm_proposal or {}
    safety = evaluate_safety_triage(raw, language=language)

    # 1. Explicit vague single-sentence clarification check
    for pat, kind in _VAGUE_AMBIGUOUS_PATTERNS:
        if pat.match(raw) and existing_primary is None:
            return FourCategoryClassification(
                is_supported=True,
                primary_category="CHILD_SAFETY" if kind == "child_concern" else None,
                classification_confidence=0.42,
                classification_reason=f"Ambiguous statement ({kind}) requires incident clarification.",
                safety_flags=safety.safety_flags,
                missing_clarification=get_clarification_message(kind, language),
                classification_status="CLARIFICATION_REQUIRED",
            )

    has_child = bool(_CHILD_SUBJECT_RE.search(raw)) and bool(_CHILD_EXPLICIT_HARM_RE.search(raw) or _ONLINE_FRAUD_RE.search(raw) or _CYBERCRIME_RE.search(raw))
    has_women = bool(_WOMEN_SAFETY_RE.search(raw))
    has_fraud = bool(_ONLINE_FRAUD_RE.search(raw))
    has_cyber = bool(_CYBERCRIME_RE.search(raw))
    has_oos = bool(_OUT_OF_SCOPE_RE.search(raw))

    # Respect LLM proposal when valid unless deterministic rules override precedence or scope
    llm_primary = str(prop.get("primary_category") or "").upper().strip()
    if llm_primary not in SUPPORTED_PRIMARY_CATEGORIES and llm_primary != "OUT_OF_SCOPE":
        llm_primary = ""
    llm_sub = str(prop.get("subcategory") or "").strip() or None
    llm_conf = prop.get("classification_confidence")
    try:
        conf_val = float(llm_conf) if llm_conf is not None else None
    except (TypeError, ValueError):
        conf_val = None

    # 2. Check for multiple distinct unrelated incidents first
    if _detect_multiple_unrelated_incidents(raw) and existing_primary is None:
        return FourCategoryClassification(
            is_supported=True,
            classification_confidence=0.55,
            classification_reason="Multiple distinct incidents described in a single message.",
            safety_flags=safety.safety_flags,
            missing_clarification=(
                "It looks like you mentioned more than one separate issue. Which incident would you "
                "like to report first so we can keep each complaint clear and accurate?"
            ),
            classification_status="MULTIPLE_INCIDENTS",
            multiple_incidents_detected=True,
        )

    # 3. Out-of-scope gate: if civic/municipal/property keywords appear with NO supported category signals
    if (has_oos and not (has_child or has_women or has_fraud or has_cyber)) or (
        llm_primary == "OUT_OF_SCOPE" and not (has_child or has_women or has_fraud or has_cyber)
    ):
        return FourCategoryClassification(
            is_supported=False,
            primary_category=None,
            subcategory=None,
            secondary_categories=[],
            incident_type="OUT_OF_SCOPE",
            classification_confidence=conf_val if conf_val is not None else 0.92,
            classification_reason="Described issue falls outside Cybercrime, Online Fraud, Women Safety, and Child Safety.",
            safety_flags=safety.safety_flags,
            missing_clarification=None,
            classification_status="OUT_OF_SCOPE",
        )

    # 4. Precedence resolution with secondary multi-label tags:
    #    CHILD_SAFETY -> WOMEN_SAFETY -> ONLINE_FRAUD -> CYBERCRIME
    secondary: list[PrimaryCategory] = list(existing_secondary or [])
    primary: PrimaryCategory | None = None

    if has_child or llm_primary == "CHILD_SAFETY":
        primary = "CHILD_SAFETY"
        if has_cyber:
            secondary.append("CYBERCRIME")
        if has_fraud:
            secondary.append("ONLINE_FRAUD")
    elif has_women or llm_primary == "WOMEN_SAFETY":
        # Note: ordinary UPI scam affecting a woman without violence/harassment/stalking stays ONLINE_FRAUD
        if has_women:
            primary = "WOMEN_SAFETY"
            if has_cyber:
                secondary.append("CYBERCRIME")
            if has_fraud:
                secondary.append("ONLINE_FRAUD")
        elif has_fraud:
            primary = "ONLINE_FRAUD"
            if has_cyber:
                secondary.append("CYBERCRIME")
        else:
            primary = "WOMEN_SAFETY"
    elif has_fraud or llm_primary == "ONLINE_FRAUD":
        # Financial fraud takes priority over general cybercrime when primary harm is financial
        if has_fraud or llm_primary == "ONLINE_FRAUD":
            primary = "ONLINE_FRAUD"
            if has_cyber:
                secondary.append("CYBERCRIME")
    elif has_cyber or llm_primary == "CYBERCRIME":
        primary = "CYBERCRIME"
    elif existing_primary in SUPPORTED_PRIMARY_CATEGORIES:
        primary = existing_primary

    # Merge any valid LLM secondary_categories
    for raw_sec in prop.get("secondary_categories") or []:
        sec_up = str(raw_sec).upper().strip()
        if sec_up in SUPPORTED_PRIMARY_CATEGORIES and sec_up != primary:
            secondary.append(sec_up)  # type: ignore[arg-type]

    # Preserve existing_primary secondary tags on re-evaluation if classification escalated
    if existing_primary and primary and existing_primary != primary:
        secondary.append(existing_primary)

    dedup_secondary: list[PrimaryCategory] = [
        s for s in dict.fromkeys(secondary) if s != primary
    ]

    if primary is None:
        # Neither supported signals nor clear out-of-scope keywords -> clarify naturally
        if len(raw) < 20 or not any(ch.isalpha() for ch in raw):
            return FourCategoryClassification(
                is_supported=True,
                classification_confidence=0.35,
                classification_reason="Insufficient incident description to classify scope.",
                safety_flags=safety.safety_flags,
                missing_clarification=get_clarification_message("generic", language),
                classification_status="CLARIFICATION_REQUIRED",
            )
        if llm_primary == "OUT_OF_SCOPE" or prop.get("is_supported") is False:
            return FourCategoryClassification(
                is_supported=False,
                incident_type="OUT_OF_SCOPE",
                classification_confidence=conf_val or 0.85,
                classification_reason=str(prop.get("classification_reason") or "Outside CIPHER four-category scope."),
                safety_flags=safety.safety_flags,
                classification_status="OUT_OF_SCOPE",
            )
        return FourCategoryClassification(
            is_supported=True,
            classification_confidence=0.4,
            classification_reason="Requires natural clarification to verify supported scope.",
            safety_flags=safety.safety_flags,
            missing_clarification=get_clarification_message("generic", language),
            classification_status="CLARIFICATION_REQUIRED",
        )

    final_sub = llm_sub or _match_subcategory(primary, raw)
    # Check uncertainty when both LLM and heuristics have very low confidence
    final_conf = conf_val if conf_val is not None else 0.88
    if safety.escalation_required:
        status: ClassificationOutcome = "SAFETY_ESCALATION"
    elif final_conf < 0.50 and prop.get("missing_clarification"):
        status = "CLARIFICATION_REQUIRED"
    else:
        status = "CLASSIFIED"

    safety = evaluate_safety_triage(raw, primary_category=primary, language=language)

    return FourCategoryClassification(
        is_supported=True,
        primary_category=primary,
        subcategory=final_sub,
        secondary_categories=dedup_secondary,
        incident_type=final_sub,
        classification_confidence=round(min(max(final_conf, 0.0), 1.0), 3),
        classification_reason=str(
            prop.get("classification_reason")
            or f"Classified as {primary} ({final_sub}) from reported incident details."
        ),
        safety_flags=safety.safety_flags,
        missing_clarification=prop.get("missing_clarification") if status == "CLARIFICATION_REQUIRED" else None,
        classification_status=status,
    )


def is_csam_risk_attachment(
    *,
    filename: str = "",
    text_context: str = "",
    primary_category: str | None = None,
) -> bool:
    """Detect attempts to upload child sexual abuse imagery/CSAM so it is blocked before storage/OCR/LLM."""
    combined = f"{filename} {text_context}".lower()
    normalized = re.sub(r"[_\-\.]+", " ", combined)
    if _CSAM_EXPLICIT_RE.search(normalized):
        return True
    if primary_category == "CHILD_SAFETY" and re.search(
        r"\b(explicit|nude|naked|sexual video|porn|csam)\b",
        normalized,
        re.IGNORECASE,
    ):
        return True
    return False


_VULNERABLE_VICTIM_RE = re.compile(
    r"\b(senior citizen|elderly|old age|disabled|differently abled|handicapped|pregnant|minor|child|infant|toddler|orphan|bedridden)\b",
    re.IGNORECASE,
)


def evaluate_universal_safety_net(text: str, domain_id: str | None = None) -> dict[str, Any]:
    """Universal deterministic harm/OOD evaluator independent of the 4-domain taxonomy."""
    raw = (text or "").strip()
    dom = (domain_id or "").strip().upper() or None

    non_threat_context = bool(_NON_THREAT_CONTEXT_RE.search(raw))
    has_child = bool(_CHILD_SUBJECT_RE.search(raw)) and bool(
        _CHILD_EXPLICIT_HARM_RE.search(raw) or _ONLINE_FRAUD_RE.search(raw) or _CYBERCRIME_RE.search(raw)
    )
    has_women = (not non_threat_context) and bool(_WOMEN_SAFETY_RE.search(raw))
    has_fraud = bool(_ONLINE_FRAUD_RE.search(raw))
    has_cyber = bool(_CYBERCRIME_RE.search(raw))

    if dom in SUPPORTED_PRIMARY_CATEGORIES:
        is_ood = False
    elif dom in {"OUT_OF_SCOPE", "OOD"}:
        is_ood = True
    else:
        is_ood = bool(raw) and (
            bool(_OUT_OF_SCOPE_RE.search(raw))
            or not (has_child or has_women or has_fraud or has_cyber)
        )

    universal_harm_tags: list[str] = []
    has_physical_threat = (not non_threat_context) and bool(
        _IMMEDIATE_VIOLENCE_RE.search(raw) or _STALKING_ACTIVE_RE.search(raw)
    )
    if has_physical_threat:
        universal_harm_tags.append("PHYSICAL_THREAT")
    if has_women:
        universal_harm_tags.append("WOMEN_SAFETY_RISK")

    if bool(_ACTIVE_FRAUD_RE.search(raw)) or dom == "ONLINE_FRAUD":
        universal_harm_tags.append("ACTIVE_FINANCIAL_LOSS")

    has_vulnerable = bool(
        dom == "CHILD_SAFETY"
        or _CHILD_SUBJECT_RE.search(raw)
        or _VULNERABLE_VICTIM_RE.search(raw)
        or _CSAM_EXPLICIT_RE.search(raw)
    )
    if has_vulnerable:
        universal_harm_tags.append("VULNERABLE_VICTIM")

    if bool(_EXTORTION_RE.search(raw)):
        universal_harm_tags.append("COERCION_EXTORTION")

    has_child_acute = bool(
        _CSAM_EXPLICIT_RE.search(raw)
        or (
            (dom == "CHILD_SAFETY" or _CHILD_SUBJECT_RE.search(raw))
            and (_CHILD_EXPLICIT_HARM_RE.search(raw) or _IMMEDIATE_VIOLENCE_RE.search(raw))
        )
    )
    if has_physical_threat or has_child_acute:
        recommended_floor: str | None = "P1"
    elif is_ood:
        recommended_floor = "P2"
    else:
        recommended_floor = None

    routing_flag: str | None = "NEEDS_HUMAN_TRIAGE" if is_ood else None
    return {
        "is_ood": is_ood,
        "universal_harm_tags": universal_harm_tags,
        "recommended_floor": recommended_floor,
        "routing_flag": routing_flag,
    }
