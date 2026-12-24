"""Shared multilingual response service for CIPHER's 11 supported languages."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class LanguageMeta:
    code: str
    english_name: str
    native_label: str


LANGUAGES: tuple[LanguageMeta, ...] = (
    LanguageMeta("en", "English", "English"),
    LanguageMeta("hi", "Hindi", "हिन्दी"),
    LanguageMeta("mr", "Marathi", "मराठी"),
    LanguageMeta("ta", "Tamil", "தமிழ்"),
    LanguageMeta("te", "Telugu", "తెలుగు"),
    LanguageMeta("gu", "Gujarati", "ગુજરાતી"),
    LanguageMeta("ml", "Malayalam", "മലയാളം"),
    LanguageMeta("bn", "Bengali", "বাংলা"),
    LanguageMeta("ur", "Urdu", "اردو"),
    LanguageMeta("pa", "Punjabi", "ਪੰਜਾਬੀ"),
    LanguageMeta("kn", "Kannada", "ಕನ್ನಡ"),
)

BY_CODE: dict[str, LanguageMeta] = {lang.code: lang for lang in LANGUAGES}
BY_NAME: dict[str, LanguageMeta] = {lang.english_name.lower(): lang for lang in LANGUAGES}


def resolve_language(value: str | None) -> LanguageMeta:
    """Resolve a language code, BCP-47 tag, English name, or native label to LanguageMeta."""
    if not value:
        return BY_CODE["en"]
    key = value.strip().lower()
    if key.startswith("lang:"):
        key = key.split(":", 1)[1].strip()
    if key in BY_CODE:
        return BY_CODE[key]
    if key in BY_NAME:
        return BY_NAME[key]
    base = key.split("-", 1)[0].split("_", 1)[0]
    if base in BY_CODE:
        return BY_CODE[base]
    for lang in LANGUAGES:
        if lang.native_label.lower() == key:
            return lang
    return BY_CODE["en"]


# Localized message templates across all 11 languages.
# Keys missing in a specific language cleanly fall back to English.
_TEMPLATES: dict[str, dict[str, str]] = {
    "welcome": {
        "en": (
            "Welcome to CIPHER Citizen Grievance Assistance.\n\n"
            "I can help you submit a grievance, provide supporting documents and receive updates about your submission.\n"
            "You can communicate through text or voice and choose your preferred language.\n\n"
            "Please note: this service collects and prepares grievance information. "
            "It does not establish legal liability or guarantee that an official FIR has been registered."
        ),
        "hi": (
            "CIPHER नागरिक शिकायत सहायता में आपका स्वागत है।\n\n"
            "मैं आपकी शिकायत दर्ज करने, सहायक दस्तावेज़ जमा करने और अपडेट प्राप्त करने में मदद कर सकता हूँ।\n"
            "आप टेक्स्ट या वॉइस के माध्यम से संवाद कर सकते हैं और अपनी पसंदीदा भाषा चुन सकते हैं।\n\n"
            "कृपया ध्यान दें: यह सेवा केवल शिकायत की जानकारी एकत्र करती है; यह कानूनी दायित्व या आधिकारिक FIR पंजीकरण की गारंटी नहीं देती।"
        ),
        "mr": (
            "CIPHER नागरिक तक्रार सहाय्यामध्ये आपले स्वागत आहे.\n\n"
            "मी तुम्हाला तक्रार नोंदवण्यास, सहाय्यक कागदपत्रे सादर करण्यास आणि अपडेट्स मिळवण्यास मदत करू शकतो.\n"
            "तुम्ही मजकूर किंवा आवाजाद्वारे संवाद साधू शकता आणि तुमची पसंतीची भाषा निवडू शकता.\n\n"
            "कृपया लक्षात घ्या: ही सेवा फक्त तक्रारीची माहिती गोळा करते; ती कायदेशीर जबाबदारी किंवा अधिकृत FIR नोंदणीची हमी देत नाही."
        ),
        "ta": "CIPHER குடிமக்கள் குறைதீர்ப்பு சேவைக்கு வரவேற்கிறோம். உரை அல்லது குரல் மூலம் உங்கள் புகாரைப் பதிவு செய்ய நான் உதவுவேன்.",
        "te": "CIPHER పౌర ఫిర్యాదు సహాయానికి స్వాగతం. టెక్స్ట్ లేదా వాయిస్ ద్వారా మీ ఫిర్యాదును నమోదు చేయడానికి నేను సహాయం చేస్తాను.",
        "gu": "CIPHER નાગરિક ફરિયાદ સહાયમાં આપનું સ્વાગત છે. હું તમને ટેક્સ્ટ અથવા વૉઇસ દ્વારા ફરિયાદ નોંધાવવામાં મદદ કરીશ.",
        "ml": "CIPHER പൗര പരാതി സഹായത്തിലേക്ക് സ്വാഗതം. ടെക്സ്റ്റ് അല്ലെങ്കിൽ വോയ്‌സ് വഴി നിങ്ങളുടെ പരാതി സമർപ്പിക്കാൻ ഞാൻ സഹായിക്കാം.",
        "bn": "CIPHER নাগরিক অভিযোগ সহায়তায় স্বাগতম। টেক্সট বা ভয়েসের মাধ্যমে আপনার অভিযোগ জমা দিতে আমি সাহায্য করব।",
        "ur": "CIPHER شہری شکایت معاونت میں خوش آمدید۔ میں آپ کو متن یا آواز کے ذریعے شکایت درج کرانے میں مدد کروں گا۔",
        "pa": "CIPHER ਨਾਗਰਿਕ ਸ਼ਿਕਾਇਤ ਸਹਾਇਤਾ ਵਿੱਚ ਤੁਹਾਡਾ ਸਵਾਗਤ ਹੈ। ਮੈਂ ਤੁਹਾਨੂੰ ਟੈਕਸਟ ਜਾਂ ਆਵਾਜ਼ ਰਾਹੀਂ ਸ਼ਿਕਾਇਤ ਦਰਜ ਕਰਨ ਵਿੱਚ ਮਦਦ ਕਰਾਂਗਾ।",
        "kn": "CIPHER ನಾಗರಿಕ ದೂರು ಸಹಾಯಕ್ಕೆ ಸ್ವಾಗತ. ಪಠ್ಯ ಅಥವಾ ಧ್ವನಿಯ ಮೂಲಕ ನಿಮ್ಮ ದೂರನ್ನು ಸಲ್ಲಿಸಲು ನಾನು ಸಹಾಯ ಮಾಡುತ್ತೇನೆ.",
    },
    "choose_language": {
        "en": "First, please choose your preferred language. I will use it for all our messages.",
        "hi": "कृपया अपनी पसंदीदा भाषा चुनें। मैं आगे के सभी संदेशों के लिए इसी भाषा का उपयोग करूँगा।",
        "mr": "कृपया तुमची पसंतीची भाषा निवडा. पुढील सर्व संदेशांसाठी मी हीच भाषा वापरेन.",
        "ta": "தயவுசெய்து உங்கள் விருப்ப மொழியைத் தேர்ந்தெடுக்கவும்.",
        "te": "దయచేసి మీ ప్రాధాన్య భాషను ఎంచుకోండి.",
        "gu": "કૃપા કરીને તમારી પસંદગીની ભાષા પસંદ કરો.",
        "ml": "ദയവായി നിങ്ങളുടെ ഇഷ്ട ഭാഷ തിരഞ്ഞെടുക്കുക.",
        "bn": "অনুগ্রহ করে আপনার পছন্দের ভাষা নির্বাচন করুন।",
        "ur": "براہ کرم اپنی پسندیدہ زبان منتخب کریں۔",
        "pa": "ਕਿਰਪਾ ਕਰਕੇ ਆਪਣੀ ਪਸੰਦੀਦਾ ਭਾਸ਼ਾ ਚੁਣੋ।",
        "kn": "ದಯವಿಟ್ಟು ನಿಮ್ಮ ಆದ್ಯತೆಯ ಭಾಷೆಯನ್ನು ಆಯ್ಕೆಮಾಡಿ.",
    },
    "language_updated": {
        "en": "Language set to {lang_name}. Your existing conversation and draft have been preserved.",
        "hi": "भाषा {lang_name} चुनी गई है। आपकी पिछली बातचीत और ड्राफ्ट सुरक्षित हैं।",
        "mr": "भाषा {lang_name} निवडली आहे. तुमचे आधीचे संभाषण आणि मसुदा सुरक्षित आहेत.",
        "ta": "மொழி {lang_name} என மாற்றப்பட்டது. உங்கள் முந்தைய உரையாடல் பாதுகாக்கப்பட்டது.",
        "te": "భాష {lang_name} గా సెట్ చేయబడింది. మీ మునుపటి సంభాషణ భద్రపరచబడింది.",
        "gu": "ભાષા {lang_name} પસંદ કરવામાં આવી છે. તમારી અગાઉની વાતચીત સુરક્ષિત છે.",
        "ml": "ഭാഷ {lang_name} ആയി സജ്ജമാക്കി. നിങ്ങളുടെ മുൻ സംഭാഷണം സുരക്ഷിതമാണ്.",
        "bn": "ভাষা {lang_name} নির্বাচন করা হয়েছে। আপনার পূর্ববর্তী কথোপকথন সংরক্ষিত আছে।",
        "ur": "زبان {lang_name} منتخب کر لی گئی ہے۔ آپ کی پچھلی گفتگو محفوظ ہے۔",
        "pa": "ਭਾਸ਼ਾ {lang_name} ਚੁਣੀ ਗਈ ਹੈ। ਤੁਹਾਡੀ ਪਿਛਲੀ ਗੱਲਬਾਤ ਸੁਰੱਖਿਅਤ ਹੈ।",
        "kn": "ಭಾಷೆಯನ್ನು {lang_name} ಗೆ ಹೊಂದಿಸಲಾಗಿದೆ. ನಿಮ್ಮ ಹಿಂದಿನ ಸಂಭಾಷಣೆ ಸುರಕ್ಷಿತವಾಗಿದೆ.",
    },
    "ask_name": {
        "en": "Before proceeding, may I know your full name as you would like it recorded in the grievance?",
        "hi": "आगे बढ़ने से पहले, कृपया अपना पूरा नाम बताएं जैसा आप शिकायत में दर्ज कराना चाहते हैं?",
        "mr": "पुढे जाण्यापूर्वी, तक्रारीत नोंदवण्यासाठी कृपया तुमचे पूर्ण नाव सांगा.",
        "ta": "தொடர்வதற்கு முன், புகாரில் பதிவு செய்ய உங்கள் முழுப் பெயரைத் தெரிவிக்கவும்.",
        "te": "కొనసాగే ముందు, ఫిర్యాదులో నమోదు చేయడానికి మీ పూర్తి పేరు చెప్పగలరా?",
        "gu": "આગળ વધતા પહેલા, કૃપા કરીને તમારું પૂરું નામ જણાવશો?",
        "ml": "മുന്നോട്ട് പോകുന്നതിന് മുമ്പ്, നിങ്ങളുടെ മുഴുവൻ പേര് പറയാമോ?",
        "bn": "এগিয়ে যাওয়ার আগে, আপনার সম্পূর্ণ নামটি জানাবেন কি?",
        "ur": "آگے بڑھنے سے پہلے، براہ کرم اپنا پورا نام بتائیں۔",
        "pa": "ਅੱਗੇ ਵਧਣ ਤੋਂ ਪਹਿਲਾਂ, ਕਿਰਪਾ ਕਰਕੇ ਆਪਣਾ ਪੂਰਾ ਨਾਮ ਦੱਸੋ।",
        "kn": "ಮುಂದುವರಿಯುವ ಮೊದಲು, ದಯವಿಟ್ಟು ನಿಮ್ಮ ಪೂರ್ಣ ಹೆಸರನ್ನು ತಿಳಿಸಿ.",
    },
    "invalid_name": {
        "en": "Please provide a valid full name (at least 2 characters).",
        "hi": "कृपया कम से कम 2 अक्षरों का वैध पूरा नाम दर्ज करें।",
        "mr": "कृपया किमान 2 अक्षरांचे वैध पूर्ण नाव प्रविष्ट करा.",
    },
    "ask_email": {
        "en": "Thank you, {name}. Please provide your email address so that CIPHER can send you grievance-related updates. (Stored as self-declared / unverified.)",
        "hi": "धन्यवाद, {name}। कृपया अपना ईमेल पता दें ताकि CIPHER आपको शिकायत से जुड़े अपडेट भेज सके। (यह स्व-घोषित / असत्यापित के रूप में दर्ज होगा।)",
        "mr": "धन्यवाद, {name}. कृपया तुमचा ईमेल पत्ता द्या जेणेकरून CIPHER तुम्हाला तक्रारीचे अपडेट्स पाठवू शकेल. (स्व-घोषित / असत्यापित म्हणून नोंदवले जाईल.)",
        "ta": "நன்றி, {name}. புகார் புதுப்பிப்புகளைப் பெற உங்கள் மின்னஞ்சல் முகவரியை வழங்கவும்.",
        "te": "ధన్యవాదాలు, {name}. ఫిర్యాదు అప్‌డేట్‌ల కోసం దయచేసి మీ ఇమెయిల్ చిరునామాను అందించండి.",
        "gu": "આભાર, {name}. અપડેટ્સ મેળવવા માટે કૃપા કરીને તમારું ઇમેઇਲ સરનામું આપો.",
        "ml": "നന്ദി, {name}. അപ്‌ഡേറ്റുകൾക്കായി നിങ്ങളുടെ ഇമെയിൽ വിലാസം നൽകുക.",
        "bn": "ধন্যবাদ, {name}। আপডেট পেতে অনুগ্রহ করে আপনার ইমেল ঠিকানা দিন।",
        "ur": "شکریہ، {name}۔ اپ ڈیٹس کے لیے براہ کرم اپنا ای میل پتہ فراہم کریں۔",
        "pa": "ਧੰਨਵਾਦ, {name}। ਅੱਪਡੇਟ ਪ੍ਰਾਪਤ ਕਰਨ ਲਈ ਕਿਰਪਾ ਕਰਕੇ ਆਪਣਾ ਈਮੇਲ ਪਤਾ ਦਿਓ।",
        "kn": "ಧನ್ಯವಾದಗಳು, {name}. ನವೀಕರಣಗಳಿಗಾಗಿ ದಯವಿಟ್ಟು ನಿಮ್ಮ ಇಮೇಲ್ ವಿಳಾಸವನ್ನು ನೀಡಿ.",
    },
    "invalid_email": {
        "en": "That does not look like a valid email address. Please enter a valid email (for example: name@example.com).",
        "hi": "यह मान्य ईमेल पता नहीं लग रहा है। कृपया सही ईमेल दर्ज करें (उदाहरण: name@example.com)।",
        "mr": "हा वैध ईमेल पत्ता वाटत नाही. कृपया योग्य ईमेल प्रविष्ट करा (उदा. name@example.com).",
    },
    "ask_incident": {
        "en": "Please describe the incident in your own words. You may type your explanation or send a voice message. You can also attach photographs or documents.",
        "hi": "कृपया अपनी घटना का विवरण अपने शब्दों में बताएं। आप लिखकर या वॉइस संदेश भेजकर बता सकते हैं, और फ़ोटो या दस्तावेज़ भी संलग्न कर सकते हैं।",
        "mr": "कृपया घडलेला प्रकार तुमच्या शब्दांत सांगा. तुम्ही टाइप करून किंवा व्हॉइस मेसेज पाठवून माहिती देऊ शकता, तसेच फोटो किंवा कागदपत्रे जोडू शकता.",
        "ta": "நடந்த சம்பவத்தை உங்கள் சொந்த வார்த்தைகளில் விவரிக்கவும். உரை, குரல் செய்தி அல்லது ஆவணங்களை அனுப்பலாம்.",
        "te": "జరిగిన సంఘటనను మీ మాటల్లో వివరించండి. మీరు టెక్స్ట్, వాయిస్ మెసేజ్ లేదా పత్రాలను పంపవచ్చు.",
        "gu": "કૃપા કરીને ઘટનાનું વર્ણન તમારા શબ્દોમાં કરો. તમે લખીને, વૉઇસ મેસેજ અથવા દસ્તાવેજો મોકલી શકો છો.",
        "ml": "ദയവായി സംഭവിച്ച കാര്യം നിങ്ങളുടെ സ്വന്തം വാക്കുകളിൽ വിവരിക്കുക.",
        "bn": "অনুগ্রহ করে ঘটনাটি আপনার নিজের ভাষায় বর্ণনা করুন।",
        "ur": "براہ کرم واقعہ اپنے الفاظ میں بیان کریں۔ آپ ٹائپ کر سکتے ہیں یا وائس میسج بھیج سکتے ہیں۔",
        "pa": "ਕਿਰਪਾ ਕਰਕੇ ਘਟਨਾ ਨੂੰ ਆਪਣੇ ਸ਼ਬਦਾਂ ਵਿੱਚ ਬਿਆਨ ਕਰੋ।",
        "kn": "ದಯವಿಟ್ಟು ಘಟನೆಯನ್ನು ನಿಮ್ಮ ಸ್ವಂತ ಮಾತುಗಳಲ್ಲಿ ವಿವರಿಸಿ.",
    },
    "classification_prompt": {
        "en": "Based on your description, this may relate to: {summary}\nIs this an accurate description of what happened?",
        "hi": "आपके विवरण के आधार पर, यह इससे संबंधित हो सकता है: {summary}\nक्या यह आपके साथ हुई घटना का सही विवरण है?",
        "mr": "तुमच्या वर्णनानुसार, ही तक्रार याच्याशी संबंधित असू शकते: {summary}\nहे वर्णन तुमच्या घटनेशी जुळते का?",
    },
    "classification_uncertain": {
        "en": "I have recorded your description. Because the exact category is uncertain or outside the validated Cybercrime scope, this case will be flagged for human officer review.",
        "hi": "मैंने आपका विवरण दर्ज कर लिया है। सटीक श्रेणी अनिश्चित होने या सत्यापित साइबरक्राइम दायरे से बाहर होने के कारण इसे अधिकारी समीक्षा के लिए चिह्नित किया जाएगा।",
        "mr": "तुमचे वर्णन नोंदवले गेले आहे. अचूक वर्गवारी अनिश्चित असल्यामुळे किंवा प्रमाणित सायबरक्राइम क्षेत्राबाहेर असल्यामुळे हे प्रकरण मानवी अधिकारी पुनरावलोकनासाठी पाठवले जाईल.",
    },
    "restricted_notice": {
        "en": "This matter involves sensitive safety or restricted content. Please do not upload explicit imagery. Your case will be routed to a restricted specialist-review workspace.",
        "hi": "यह मामला संवेदनशील सुरक्षा या प्रतिबंधित सामग्री से जुड़ा है। कृपया कोई आपत्तिजनक चित्र अपलोड न करें। इसे विशेषज्ञ समीक्षा के लिए भेजा जाएगा।",
        "mr": "हे प्रकरण संवेदनशील सुरक्षा किंवा प्रतिबंधित मजकुराशी संबंधित आहे. कृपया आक्षेपार्ह चित्रे अपलोड करू नका. हे प्रकरण विशेष अधिकारी पुनरावलोकनासाठी पाठवले जाईल.",
    },
    "evidence_prompt": {
        "en": "You can now upload supporting evidence (photographs, screenshots, PDFs, audio, or video), or tap 'Review & Submit' when ready.",
        "hi": "अब आप सहायक साक्ष्य (फ़ोटो, स्क्रीनशॉट, PDF, ऑडियो या वीडियो) अपलोड कर सकते हैं, या तैयार होने पर 'समीक्षा करें' चुनें।",
        "mr": "तुम्ही आता सहाय्यक पुरावे (फोटो, स्क्रीनशॉट, PDF, ऑडिओ किंवा व्हिडिओ) अपलोड करू शकता, किंवा तयार झाल्यावर 'पुनरावलोकन करा' निवडा.",
    },
    "evidence_saved": {
        "en": "Evidence '{filename}' validated (SHA-256: {sha_short}...) and stored securely in private storage.",
        "hi": "साक्ष्य '{filename}' सत्यापित (SHA-256: {sha_short}...) होकर सुरक्षित रूप से संग्रहीत किया गया है।",
        "mr": "पुरावा '{filename}' तपासला गेला (SHA-256: {sha_short}...) आणि सुरक्षितपणे जतन केला आहे.",
    },
    "evidence_rejected": {
        "en": "Your file could not be accepted: {reason}",
        "hi": "आपकी फ़ाइल स्वीकार नहीं की जा सकी: {reason}",
        "mr": "तुमची फाइल स्वीकारली जाऊ शकली नाही: {reason}",
    },
    "voice_ack": {
        "en": "I received your voice message. I am processing and transcribing it so I can prepare your grievance accurately.",
        "hi": "मुझे आपका वॉइस संदेश मिल गया है। मैं इसे टेक्स्ट में बदल रहा हूँ ताकि आपकी शिकायत सही से तैयार हो सके।",
        "mr": "तुमचा व्हॉइस मेसेज मिळाला आहे. अचूक तक्रार तयार करण्यासाठी मी त्याचे मजकुरात रूपांतर करत आहे.",
    },
    "voice_unavailable": {
        "en": "Your voice note was saved securely as evidence, but automatic speech-to-text is currently unavailable. Please type a brief description of the incident to continue.",
        "hi": "आपका वॉइस नोट सुरक्षित रूप से सहेजा गया है, लेकिन अभी स्वचालित वॉइस-टू-टेक्स्ट उपलब्ध नहीं है। कृपया आगे बढ़ने के लिए घटना का संक्षिप्त विवरण लिखें।",
        "mr": "तुमचा व्हॉइस मेसेज पुरावा म्हणून सुरक्षित जतन केला आहे, परंतु स्वयंचलित स्पीच-टू-टेक्स्ट सध्या उपलब्ध नाही. पुढे जाण्यासाठी कृपया घटनेचे थोडक्यात वर्णन टाइप करा.",
    },
    "readback_header": {
        "en": "Your grievance draft is ready. Please review the details below:",
        "hi": "आपकी शिकायत का ड्राफ्ट तैयार है। कृपया नीचे दिए गए विवरण की समीक्षा करें:",
        "mr": "तुमचा तक्रार मसुदा तयार आहे. कृपया खालील तपशील तपासा:",
    },
    "preview_sofar": {
        "en": "What I understood so far (Draft v{version}):",
        "hi": "अब तक मैंने जो समझा (ड्राफ्ट v{version}):",
        "mr": "आतापर्यंत मला समजलेला तपशील (मसुदा v{version}):",
    },
    "preview_still_needed": {
        "en": "Some information is still required.",
        "hi": "अभी कुछ और जानकारी आवश्यक है।",
        "mr": "अजून काही माहिती आवश्यक आहे.",
    },
    "registered_ack": {
        "en": (
            "Your grievance has been registered.\n\n"
            "Grievance Reference ID: {grievance_id}\n"
            "Conversation ID: {conversation_id}\n"
            "Category: {category}\n"
            "Evidence files attached: {evidence_count}\n\n"
            "Next step: Your submission will be reviewed by an authorized CIPHER intake officer. "
            "Note: This CIPHER reference ID is not an official police FIR."
        ),
        "hi": (
            "आपकी शिकायत दर्ज कर ली गई है।\n\n"
            "शिकायत संदर्भ ID: {grievance_id}\n"
            "संवाद ID: {conversation_id}\n"
            "श्रेणी: {category}\n"
            "संलग्न साक्ष्य: {evidence_count}\n\n"
            "अगला चरण: आपकी शिकायत की समीक्षा अधिकृत CIPHER अधिकारी द्वारा की जाएगी। "
            "नोट: यह CIPHER संदर्भ ID आधिकारिक पुलिस FIR नहीं है।"
        ),
        "mr": (
            "तुमची तक्रार नोंदवली गेली आहे.\n\n"
            "तक्रार संदर्भ ID: {grievance_id}\n"
            "संभाषण ID: {conversation_id}\n"
            "वर्गवारी: {category}\n"
            "जोडलेले पुरावे: {evidence_count}\n\n"
            "पुढील टप्पा: अधिकृत CIPHER अधिकारी तुमच्या तक्रारीचे पुनरावलोकन करतील. "
            "टीप: हा CIPHER संदर्भ ID अधिकृत पोलिस FIR नाही."
        ),
    },
    "cancelled": {
        "en": "Grievance submission cancelled. No grievance was registered. You can start again anytime with /start.",
        "hi": "शिकायत सबमिशन रद्द कर दिया गया है। कोई शिकायत दर्ज नहीं हुई। आप /start से कभी भी फिर शुरू कर सकते हैं।",
        "mr": "तक्रार सादरीकरण रद्द केले आहे. कोणतीही तक्रार नोंदवली गेली नाही. तुम्ही /start वापरून कधीही पुन्हा सुरू करू शकता.",
    },
    "btn_new": {"en": "Submit a New Grievance", "hi": "नई शिकायत दर्ज करें", "mr": "नवीन तक्रार नोंदवा"},
    "btn_continue": {"en": "Continue Existing Draft", "hi": "पिछला ड्राफ्ट जारी रखें", "mr": "सध्याचा मसुदा पुढे न्या"},
    "btn_help": {"en": "Help", "hi": "सहायता", "mr": "मदत"},
    "btn_lang": {"en": "Change Language", "hi": "भाषा बदलें", "mr": "भाषा बदला"},
    "btn_clf_yes": {"en": "Yes, that matches", "hi": "हाँ, यह सही है", "mr": "हो, हे बरोबर आहे"},
    "btn_clf_no": {"en": "Not exactly", "hi": "पूरी तरह सही नहीं", "mr": "पूर्णपणे बरोबर नाही"},
    "btn_clf_unsure": {"en": "I'm not sure", "hi": "मुझे यकीन नहीं है", "mr": "मला खात्री नाही"},
    "btn_skip": {"en": "I don't know / Skip", "hi": "पता नहीं / छोड़ें", "mr": "माहित नाही / वगळा"},
    "btn_review": {"en": "Review & Submit", "hi": "समीक्षा करें", "mr": "पुनरावलोकन करा"},
    "btn_confirm": {"en": "✅ Confirm & Submit", "hi": "✅ पुष्टि करें और जमा करें", "mr": "✅ पुष्टी करा आणि सबमिट करा"},
    "btn_edit": {"en": "✏️ Edit Information", "hi": "✏️ जानकारी बदलें", "mr": "✏️ माहिती बदला"},
    "btn_start_again": {"en": "🔄 Start Again", "hi": "🔄 फिर से शुरू करें", "mr": "🔄 पुन्हा सुरू करा"},
    "btn_add_evidence": {"en": "Add Supporting Evidence", "hi": "साक्ष्य जोड़ें", "mr": "पुरावा जोडा"},
    "btn_cancel": {"en": "Cancel Submission", "hi": "रद्द करें", "mr": "रद्द करा"},
    "edit_which_field": {
        "en": "Certainly. What information would you like to change?",
        "hi": "निश्चित रूप से। आप कौन सी जानकारी बदलना चाहेंगे?",
        "mr": "नक्कीच. तुम्हाला कोणती माहिती बदलायची आहे?",
    },
    "edit_updated_next": {
        "en": "Your information has been updated. Would you like to change anything else?",
        "hi": "आपकी जानकारी अपडेट कर दी गई है। क्या आप कुछ और बदलना चाहेंगे?",
        "mr": "तुमची माहिती अपडेट केली आहे. तुम्हाला आणखी काही बदलायचे आहे का?",
    },
    "btn_edit_another": {"en": "Edit Another Field", "hi": "एक और जानकारी बदलें", "mr": "आणखी माहिती बदला"},
    "btn_review_complete": {"en": "Review Complete Grievance", "hi": "पूरी शिकायत की समीक्षा करें", "mr": "संपूर्ण तक्रार तपासा"},
    "btn_back_summary": {"en": "Back to Grievance Summary", "hi": "शिकायत सारांश पर वापस जाएं", "mr": "तक्रार सारांशाकडे परत जा"},
    "restart_confirm_prompt": {
        "en": "Are you sure you want to start a new grievance? Your current draft and collected information will no longer be used for this submission.",
        "hi": "क्या आप वाकई एक नई शिकायत शुरू करना चाहते हैं? आपका वर्तमान ड्राफ्ट और एकत्रित जानकारी इस सबमिशन के लिए उपयोग नहीं की जाएगी।",
        "mr": "तुम्हाला खरोखर नवीन तक्रार सुरू करायची आहे का? तुमचा सध्याचा मसुदा आणि गोळा केलेली माहिती या सादरीकरणासाठी वापरली जाणार नाही.",
    },
    "btn_restart_yes": {"en": "Yes, Start Again", "hi": "हाँ, फिर से शुरू करें", "mr": "हो, पुन्हा सुरू करा"},
    "btn_restart_no": {"en": "No, Keep My Current Draft", "hi": "नहीं, मेरा वर्तमान ड्राफ्ट रखें", "mr": "नाही, माझा सध्याचा मसुदा ठेवा"},
    "edit_prompt_citizen_name": {
        "en": "Please provide the correct full name you would like us to record.",
        "hi": "कृपया सही पूरा नाम बताएं जिसे हम दर्ज करें।",
        "mr": "कृपया आम्ही नोंदवावे असे योग्य पूर्ण नाव द्या.",
    },
    "edit_prompt_citizen_email": {
        "en": "Please enter your correct email address. (Verification status will reset to UNVERIFIED.)",
        "hi": "कृपया अपना सही ईमेल पता दर्ज करें। (सत्यापन स्थिति UNVERIFIED पर रीसेट हो जाएगी।)",
        "mr": "कृपया तुमचा योग्य ईमेल पत्ता प्रविष्ट करा. (पडताळणी स्थिती UNVERIFIED वर रीसेट होईल.)",
    },
    "edit_prompt_incident_datetime": {
        "en": "Please provide the correct date and time when the incident occurred. You may also mention an approximate date if you are unsure.",
        "hi": "कृपया घटना की सही तारीख और समय बताएं। यदि निश्चित न हो तो अनुमानित समय बता सकते हैं।",
        "mr": "कृपया घटना घडल्याची योग्य तारीख आणि वेळ द्या. खात्री नसल्यास अंदाजे तारीख सांगू शकता.",
    },
    "edit_prompt_incident_location": {
        "en": "Please provide the correct incident location, including the city or area if known.",
        "hi": "कृपया घटना का सही स्थान बताएं, जिसमें शहर या क्षेत्र शामिल हो।",
        "mr": "कृपया घटनेचे योग्य ठिकाण सांगा, शक्य असल्यास शहर किंवा परिसरासह.",
    },
    "edit_prompt_incident_description": {
        "en": "Please explain what happened differently or provide the additional details you would like included.",
        "hi": "कृपया बताएं कि क्या अलग हुआ या आप कौन से अतिरिक्त विवरण शामिल करना चाहते हैं।",
        "mr": "कृपया नेमके काय घडले ते पुन्हा सांगा किंवा तुम्हाला कोणते अतिरिक्त तपशील जोडायचे आहेत ते द्या.",
    },
    "edit_prompt_classification": {
        "en": "Please describe how you think this incident should be categorized, or type 're-evaluate' to re-run classification from your description.",
        "hi": "कृपया बताएं कि इस घटना को कैसे वर्गीकृत किया जाना चाहिए, या विवरण से पुनः वर्गीकरण के लिए 're-evaluate' लिखें।",
        "mr": "कृपया या घटनेचे वर्गीकरण कसे असावे ते सांगा, किंवा वर्णनावरून पुन्हा तपासण्यासाठी 're-evaluate' लिहा.",
    },
    "edit_prompt_evidence": {
        "en": "You can upload additional supporting documents/photos/voice now, or type 'remove <filename>' to detach a file from this draft (audit records are preserved).",
        "hi": "आप अभी अतिरिक्त दस्तावेज़/फ़ोटो/वॉइस अपलोड कर सकते हैं, या किसी फ़ाइल को ड्राफ्ट से हटाने के लिए 'remove <filename>' लिखें।",
        "mr": "तुम्ही आता अतिरिक्त कागदपत्रे/फोटो/व्हॉइस अपलोड करू शकता, किंवा फाइल मसुद्यातून काढण्यासाठी 'remove <filename>' लिहा.",
    },
    "edit_prompt_generic": {
        "en": "Please provide the updated value for '{field_label}'.",
        "hi": "कृपया '{field_label}' के लिए अपडेट किया गया मान प्रदान करें।",
        "mr": "कृपया '{field_label}' साठी अद्ययावत माहिती द्या.",
    },
    "field_label_citizen_name": {"en": "Full Name", "hi": "पूरा नाम", "mr": "पूर्ण नाव"},
    "field_label_citizen_email": {"en": "Email Address", "hi": "ईमेल पता", "mr": "ईमेल पत्ता"},
    "field_label_incident_description": {"en": "Incident Description", "hi": "घटना का विवरण", "mr": "घटनेचे वर्णन"},
    "field_label_incident_datetime": {"en": "Incident Date / Time", "hi": "घटना की तारीख / समय", "mr": "घटनेची तारीख / वेळ"},
    "field_label_incident_location": {"en": "Incident Location", "hi": "घटना का स्थान", "mr": "घटनेचे ठिकाण"},
    "field_label_classification": {"en": "Crime Category", "hi": "अपराध श्रेणी", "mr": "गुन्ह्याची श्रेणी"},
    "field_label_financial_loss_amount": {"en": "Financial Loss / Impact", "hi": "वित्तीय हानि / प्रभाव", "mr": "आर्थिक नुकसान / परिणाम"},
    "field_label_evidence": {"en": "Supporting Documents", "hi": "सहायक दस्तावेज़", "mr": "सहाय्यक कागदपत्रे"},
}


def t(key: str, lang_code_or_name: str | None = "en", **kwargs: object) -> str:
    """Render a localized message in the citizen's selected language."""
    meta = resolve_language(lang_code_or_name)
    table = _TEMPLATES.get(key, {})
    template = table.get(meta.code) or table.get("en") or key
    if kwargs:
        return template.format(**kwargs)
    return template
