"""Multilingual Cross-Lingual Retrieval Evaluation Suite (10 Languages x 3 Domains)."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

from app.case_memory.pipeline import OllamaEmbedClient

# 150 native-script queries: 10 languages x 3 domains x 5 queries per domain-language pair.
# Each tuple: (query_id, language, cipher_domain, expected_subgroups, query_text)
EVAL_QUERIES: list[tuple[str, str, str, set[str], str]] = [
    # --- ENGLISH (en-IN) ---
    ("Q-EN-CC-1", "en-IN", "CYBERCRIME", {"PROFILE_IDENTITY_THEFT", "UNAUTHORIZED_ACCESS"}, "Someone has taken control of my Instagram account and changed the password."),
    ("Q-EN-CC-2", "en-IN", "CYBERCRIME", {"FAKE_PROFILE", "IMPERSONATION_FRAUD"}, "A fake profile using my photos and name is messaging my friends for money."),
    ("Q-EN-CC-3", "en-IN", "CYBERCRIME", {"CYBER_HARASSMENT_COMBINED", "SOCIAL_MEDIA_OTHER"}, "Unknown accounts are cyberbullying and sending threatening messages online."),
    ("Q-EN-CC-4", "en-IN", "CYBERCRIME", {"UNAUTHORIZED_ACCESS", "PROFILE_IDENTITY_THEFT"}, "My email and Facebook accounts were hacked from an unknown device."),
    ("Q-EN-CC-5", "en-IN", "CYBERCRIME", {"IMPERSONATION_FRAUD", "FAKE_PROFILE"}, "Someone created a duplicate WhatsApp account with my photo to scam contacts."),
    ("Q-EN-OF-1", "en-IN", "ONLINE_FRAUD", {"UPI_FRAUD"}, "Money was deducted from my UPI account without my permission via Google Pay."),
    ("Q-EN-OF-2", "en-IN", "ONLINE_FRAUD", {"VISHING", "BANKING_FRAUD"}, "A fake bank customer support caller sent a link and drained my account."),
    ("Q-EN-OF-3", "en-IN", "ONLINE_FRAUD", {"JOB_FRAUD", "UPI_FRAUD"}, "Fraudsters charged me registration fees for a fake work-from-home job offer."),
    ("Q-EN-OF-4", "en-IN", "ONLINE_FRAUD", {"CREDIT_CARD_FRAUD", "BANKING_FRAUD"}, "Unauthorized international transactions appeared on my credit card after an OTP scam."),
    ("Q-EN-OF-5", "en-IN", "ONLINE_FRAUD", {"INVESTMENT_FRAUD", "UPI_FRAUD"}, "I lost savings in a fake Telegram stock-trading group promising guaranteed returns."),
    ("Q-EN-WS-1", "en-IN", "WOMEN_SAFETY", {"label_groping", "label_commenting", "label_ogling"}, "A man kept staring and groping near the bus stop while I waited."),
    ("Q-EN-WS-2", "en-IN", "WOMEN_SAFETY", {"label_commenting", "label_ogling"}, "A group of men passed lewd comments and followed me near the metro station."),
    ("Q-EN-WS-3", "en-IN", "WOMEN_SAFETY", {"label_groping"}, "Someone touched me inappropriately inside a crowded local bus."),
    ("Q-EN-WS-4", "en-IN", "WOMEN_SAFETY", {"label_commenting", "label_ogling"}, "A stranger kept whistling and making obscene gestures outside my college gate."),
    ("Q-EN-WS-5", "en-IN", "WOMEN_SAFETY", {"label_groping", "label_commenting"}, "A man stalked me down the street and grabbed my arm when I ignored him."),

    # --- HINDI (hi-IN) ---
    ("Q-HI-CC-1", "hi-IN", "CYBERCRIME", {"PROFILE_IDENTITY_THEFT", "UNAUTHORIZED_ACCESS"}, "किसी ने मेरा इंस्टाग्राम अकाउंट हैक कर लिया है और पासवर्ड बदल दिया है।"),
    ("Q-HI-CC-2", "hi-IN", "CYBERCRIME", {"FAKE_PROFILE", "IMPERSONATION_FRAUD"}, "मेरे नाम और तस्वीर से सोशल मीडिया पर फर्जी प्रोफाइल बनाकर लोगों को मैसेज भेजे जा रहे हैं।"),
    ("Q-HI-CC-3", "hi-IN", "CYBERCRIME", {"CYBER_HARASSMENT_COMBINED", "SOCIAL_MEDIA_OTHER"}, "अज्ञात अकाउंट से मुझे ऑनलाइन धमकी और गाली-गलौज भरे संदेश मिल रहे हैं।"),
    ("Q-HI-CC-4", "hi-IN", "CYBERCRIME", {"UNAUTHORIZED_ACCESS", "PROFILE_IDENTITY_THEFT"}, "मेरा जीमेल और फेसबुक अकाउंट किसी अनजान डिवाइस से लॉगिन करके हैक कर लिया गया।"),
    ("Q-HI-CC-5", "hi-IN", "CYBERCRIME", {"IMPERSONATION_FRAUD", "FAKE_PROFILE"}, "मेरी फोटो लगाकर नकली व्हाट्सएप नंबर से मेरे परिचितों से पैसे मांगे जा रहे हैं।"),
    ("Q-HI-OF-1", "hi-IN", "ONLINE_FRAUD", {"UPI_FRAUD", "BANKING_FRAUD"}, "मेरे UPI खाते से मेरी अनुमति के बिना ₹8,500 कट गए हैं।"),
    ("Q-HI-OF-2", "hi-IN", "ONLINE_FRAUD", {"VISHING", "BANKING_FRAUD"}, "फर्जी कस्टमर केयर कॉल करके लिंक भेजा और बैंक से पैसे निकाल लिए।"),
    ("Q-HI-OF-3", "hi-IN", "ONLINE_FRAUD", {"JOB_FRAUD", "UPI_FRAUD"}, "घर बैठे नौकरी दिलाने के नाम पर रजिस्ट्रेशन फीस लेकर मेरे साथ धोखाधड़ी की गई।"),
    ("Q-HI-OF-4", "hi-IN", "ONLINE_FRAUD", {"CREDIT_CARD_FRAUD", "BANKING_FRAUD"}, "ओटीपी पूछकर मेरे क्रेडिट कार्ड से बिना अनुमति ऑनलाइन खरीदारी कर ली गई।"),
    ("Q-HI-OF-5", "hi-IN", "ONLINE_FRAUD", {"INVESTMENT_FRAUD", "UPI_FRAUD"}, "टेलीग्राम पर दोगुने मुनाफे का झांसा देकर निवेश के नाम पर लाखों की ठगी हुई।"),
    ("Q-HI-WS-1", "hi-IN", "WOMEN_SAFETY", {"label_commenting", "label_ogling", "label_groping"}, "एक व्यक्ति बस स्टॉप के पास लगातार पीछा करता है और भद्दे कमेंट करता है।"),
    ("Q-HI-WS-2", "hi-IN", "WOMEN_SAFETY", {"label_groping"}, "भीड़भाड़ वाली बस में एक आदमी ने मेरे साथ गलत तरीके से छेड़छाड़ की।"),
    ("Q-HI-WS-3", "hi-IN", "WOMEN_SAFETY", {"label_ogling", "label_commenting"}, "कॉलेज के बाहर कुछ लड़के रोज़ घूरते हैं और अश्लील टिप्पणियां करते हैं।"),
    ("Q-HI-WS-4", "hi-IN", "WOMEN_SAFETY", {"label_commenting", "label_ogling"}, "शाम को घर लौटते समय एक अजनबी ने मेरा पीछा किया और अश्लील इशारे किए।"),
    ("Q-HI-WS-5", "hi-IN", "WOMEN_SAFETY", {"label_groping", "label_commenting"}, "बाज़ार में एक व्यक्ति ने जानबूझकर धक्का दिया और हाथ पकड़ने की कोशिश की।"),

    # --- MARATHI (mr-IN) ---
    ("Q-MR-CC-1", "mr-IN", "CYBERCRIME", {"PROFILE_IDENTITY_THEFT", "UNAUTHORIZED_ACCESS"}, "माझे सोशल मीडिया अकाउंट कोणीतरी हॅक केले आहे आणि लॉगिन होत नाही."),
    ("Q-MR-CC-2", "mr-IN", "CYBERCRIME", {"FAKE_PROFILE", "IMPERSONATION_FRAUD"}, "माझ्या नावाने बनावट प्रोफाइल तयार करून मित्रांना पैशांची मागणी केली जात आहे."),
    ("Q-MR-CC-3", "mr-IN", "CYBERCRIME", {"CYBER_HARASSMENT_COMBINED", "SOCIAL_MEDIA_OTHER"}, "अनोळखी अकाउंटवरून मला ऑनलाइन धमक्या आणि अश्लील मेसेज पाठवले जात आहेत."),
    ("Q-MR-CC-4", "mr-IN", "CYBERCRIME", {"UNAUTHORIZED_ACCESS", "PROFILE_IDENTITY_THEFT"}, "माझा ईमेल आणि फेसबुक पासवर्ड कोणीतरी परस्पर बदलून अकाउंट ताब्यात घेतले आहे."),
    ("Q-MR-CC-5", "mr-IN", "CYBERCRIME", {"IMPERSONATION_FRAUD", "FAKE_PROFILE"}, "माझा फोटो वापरून बनावट व्हॉट्सॲप अकाउंटवरून नातेवाईकांची फसवणूक होत आहे."),
    ("Q-MR-OF-1", "mr-IN", "ONLINE_FRAUD", {"UPI_FRAUD"}, "माझ्या UPI खात्यातून परवानगीशिवाय पैसे कापले गेले आहेत."),
    ("Q-MR-OF-2", "mr-IN", "ONLINE_FRAUD", {"JOB_FRAUD", "UPI_FRAUD"}, "बनावट नोकरीच्या ऑफरच्या नावाखाली नोंदणी शुल्क म्हणून पैसे उकळले."),
    ("Q-MR-OF-3", "mr-IN", "ONLINE_FRAUD", {"VISHING", "BANKING_FRAUD"}, "बँक अधिकारी असल्याचे भासवून लिंक पाठवली आणि खात्यातून रक्कम काढली."),
    ("Q-MR-OF-4", "mr-IN", "ONLINE_FRAUD", {"CREDIT_CARD_FRAUD", "BANKING_FRAUD"}, "माझ्या क्रेडिट कार्डवरून ओटीपी विचारून अनधिकृत व्यवहार करण्यात आले."),
    ("Q-MR-OF-5", "mr-IN", "ONLINE_FRAUD", {"INVESTMENT_FRAUD", "UPI_FRAUD"}, "जास्त परताव्याचे आमिष दाखवून शेअर बाजाराच्या नावाखाली ऑनलाइन फसवणूक झाली."),
    ("Q-MR-WS-1", "mr-IN", "WOMEN_SAFETY", {"label_commenting", "label_ogling", "label_groping"}, "रस्त्यावर चालताना एक व्यक्ती सतत पाठलाग करते आणि अश्लील शेरेबाजी करते."),
    ("Q-MR-WS-2", "mr-IN", "WOMEN_SAFETY", {"label_groping"}, "गर्दीच्या बसमध्ये एका पुरुषाने माझ्याशी अयोग्य वर्तन करून स्पर्श केला."),
    ("Q-MR-WS-3", "mr-IN", "WOMEN_SAFETY", {"label_ogling", "label_commenting"}, "बस स्थानकावर एक अनोळखी माणूस एकटक पाहत राहतो आणि वाईट बोलतो."),
    ("Q-MR-WS-4", "mr-IN", "WOMEN_SAFETY", {"label_commenting", "label_ogling"}, "महाविद्यालयाबाहेर काही मुले दररोज शिट्ट्या मारून त्रास देतात."),
    ("Q-MR-WS-5", "mr-IN", "WOMEN_SAFETY", {"label_groping", "label_commenting"}, "संध्याकाळी घरी जाताना एका व्यक्तीने माझा रस्ता अडवला आणि हात धरला."),

    # --- GUJARATI (gu-IN) ---
    ("Q-GU-CC-1", "gu-IN", "CYBERCRIME", {"PROFILE_IDENTITY_THEFT", "UNAUTHORIZED_ACCESS"}, "મારું સોશિયલ મીડિયા એકાઉન્ટ કોઈએ હેક કરી લીધું છે અને પાસવર્ડ બદલી નાખ્યો છે."),
    ("Q-GU-CC-2", "gu-IN", "CYBERCRIME", {"CYBER_HARASSMENT_COMBINED", "SOCIAL_MEDIA_OTHER"}, "સોશિયલ મીડિયા પર ખાનગી તસવીરો વાયરલ કરવાની ધમકી આપી બ્લેકમેલ કરે છે."),
    ("Q-GU-CC-3", "gu-IN", "CYBERCRIME", {"FAKE_PROFILE", "IMPERSONATION_FRAUD"}, "મારા નામ અને ફોટાથી નકલી ઇન્સ્ટાગ્રામ પ્રોફાઇલ બનાવીને મિત્રો પાસે પૈસા માંગે છે."),
    ("Q-GU-CC-4", "gu-IN", "CYBERCRIME", {"UNAUTHORIZED_ACCESS", "PROFILE_IDENTITY_THEFT"}, "કોઈ અજાણ્યા વ્યક્તિએ મારું જીમેલ અને ફેસબુક એકાઉન્ટ હેક કરીને કબજો કરી લીધો છે."),
    ("Q-GU-CC-5", "gu-IN", "CYBERCRIME", {"IMPERSONATION_FRAUD", "FAKE_PROFILE"}, "મારી ઓળખનો દુરુપયોગ કરીને નકલી વોટ્સએપ એકાઉન્ટથી લોકોને મેસેજ મોકલે છે."),
    ("Q-GU-OF-1", "gu-IN", "ONLINE_FRAUD", {"UPI_FRAUD"}, "મારા UPI ખાતામાંથી મારી મંજૂરી વગર પૈસા કપાઈ ગયા છે."),
    ("Q-GU-OF-2", "gu-IN", "ONLINE_FRAUD", {"VISHING", "BANKING_FRAUD"}, "નકલી બેંક અધિકારીએ ફોન કરીને લિંક મોકલી અને ખાતામાંથી પૈસા ઉપાડી લીધા."),
    ("Q-GU-OF-3", "gu-IN", "ONLINE_FRAUD", {"JOB_FRAUD", "UPI_FRAUD"}, "ઘરે બેઠા નોકરીની લાલચ આપી રજીસ્ટ્રેશન ફીના નામે ઓનલાઈન છેતરપિંડી થઈ છે."),
    ("Q-GU-OF-4", "gu-IN", "ONLINE_FRAUD", {"CREDIT_CARD_FRAUD", "BANKING_FRAUD"}, "મારા ક્રેડિટ કાર્ડ પરથી મારી જાણ બહાર ઓનલાઈન ટ્રાન્ઝેક્શન થઈ ગયું છે."),
    ("Q-GU-OF-5", "gu-IN", "ONLINE_FRAUD", {"INVESTMENT_FRAUD", "UPI_FRAUD"}, "વધારે નફાની લાલચ આપીને નકલી ટ્રેડિંગ એપ દ્વારા મારી સાથે નાણાકીય ઠગાઈ થઈ."),
    ("Q-GU-WS-1", "gu-IN", "WOMEN_SAFETY", {"label_commenting", "label_ogling", "label_groping"}, "બસ સ્ટોપ પાસે એક અજાણ્યો વ્યક્તિ સતત પીછો કરીને ખરાબ ઈશારા કરે છે."),
    ("Q-GU-WS-2", "gu-IN", "WOMEN_SAFETY", {"label_groping"}, "ભીડભાડવાળી બસમાં એક પુરુષે મારી સાથે અયોગ્ય રીતે અડપલાં કર્યા."),
    ("Q-GU-WS-3", "gu-IN", "WOMEN_SAFETY", {"label_commenting", "label_ogling"}, "કોલેજની બહાર કેટલાક છોકરાઓ રોજ ગંદી કોમેન્ટ કરીને હેરાન કરે છે."),
    ("Q-GU-WS-4", "gu-IN", "WOMEN_SAFETY", {"label_ogling", "label_commenting"}, "રાત્રે ઘરે આવતી વખતે એક વ્યક્તિ સતત ઘૂરીને મારો પીછો કરતો હતો."),
    ("Q-GU-WS-5", "gu-IN", "WOMEN_SAFETY", {"label_groping", "label_commenting"}, "બજારમાં એક શખ્સે જાણીજોઈને ધક્કો મારીને મારો હાથ પકડવાની કોશિશ કરી."),

    # --- MALAYALAM (ml-IN) ---
    ("Q-ML-CC-1", "ml-IN", "CYBERCRIME", {"PROFILE_IDENTITY_THEFT", "UNAUTHORIZED_ACCESS"}, "ആരോ എന്റെ സോഷ്യൽ മീഡിയ അക്കൗണ്ട് ഹാക്ക് ചെയ്തു."),
    ("Q-ML-CC-2", "ml-IN", "CYBERCRIME", {"FAKE_PROFILE", "IMPERSONATION_FRAUD"}, "എന്റെ ഫോട്ടോയും പേരും ഉപയോഗിച്ച് വ്യാജ പ്രൊഫൈൽ ഉണ്ടാക്കി സുഹൃത്തുക്കൾക്ക് സന്ദേശം അയക്കുന്നു."),
    ("Q-ML-CC-3", "ml-IN", "CYBERCRIME", {"CYBER_HARASSMENT_COMBINED", "SOCIAL_MEDIA_OTHER"}, "അജ്ഞാത അക്കൗണ്ടിൽ നിന്ന് എനിക്ക് ഓൺലൈനായി ഭീഷണിയും അശ്ലീല സന്ദേശങ്ങളും ലഭിക്കുന്നു."),
    ("Q-ML-CC-4", "ml-IN", "CYBERCRIME", {"UNAUTHORIZED_ACCESS", "PROFILE_IDENTITY_THEFT"}, "എന്റെ ഇമെയിലും ഇൻസ്റ്റാഗ്രാം അക്കൗണ്ടും ആരോ അനധികൃതമായി ലോഗിൻ ചെയ്ത് പാസ്‌വേഡ് മാറ്റി."),
    ("Q-ML-CC-5", "ml-IN", "CYBERCRIME", {"IMPERSONATION_FRAUD", "FAKE_PROFILE"}, "എന്റെ പേരിൽ വ്യാജ വാട്സ്ആപ്പ് അക്കൗണ്ട് തുടങ്ങി പരിചയക്കാരോട് പണം ആവശ്യപ്പെടുന്നു."),
    ("Q-ML-OF-1", "ml-IN", "ONLINE_FRAUD", {"UPI_FRAUD"}, "എന്റെ സമ്മതമില്ലാതെ എന്റെ UPI അക്കൗണ്ടിൽ നിന്ന് പണം പിൻവലിക്കപ്പെട്ടു."),
    ("Q-ML-OF-2", "ml-IN", "ONLINE_FRAUD", {"VISHING", "BANKING_FRAUD"}, "വ്യാജ കസ്റ്റമർ കെയർ കോൾ വഴി ലിങ്ക് അയച്ച് ബാങ്ക് അക്കൗണ്ടിൽ നിന്ന് പണം തട്ടിയെടുത്തു."),
    ("Q-ML-OF-3", "ml-IN", "ONLINE_FRAUD", {"JOB_FRAUD", "UPI_FRAUD"}, "വ്യാജ ജോലി വാഗ്ദാനം നൽകി രജിസ്ട്രേഷൻ ഫീസ് വാങ്ങി പണം തട്ടിച്ചു."),
    ("Q-ML-OF-4", "ml-IN", "ONLINE_FRAUD", {"CREDIT_CARD_FRAUD", "BANKING_FRAUD"}, "ഒടിപി തട്ടിപ്പിലൂടെ എന്റെ ക്രെഡിറ്റ് കാർഡിൽ നിന്ന് പണം നഷ്ടപ്പെട്ടു."),
    ("Q-ML-OF-5", "ml-IN", "ONLINE_FRAUD", {"INVESTMENT_FRAUD", "UPI_FRAUD"}, "വലിയ ലാഭം വാഗ്ദാനം ചെയ്ത് വ്യാജ ഓൺലൈൻ ട്രേഡിംഗ് വഴി പണം തട്ടിയെടുത്തു."),
    ("Q-ML-WS-1", "ml-IN", "WOMEN_SAFETY", {"label_commenting", "label_ogling", "label_groping"}, "ബസ് സ്റ്റോപ്പിൽ വെച്ച് ഒരാൾ തുടർച്ചയായി എന്നെ പിന്തുടരുകയും അശ്ലീലമായി നോക്കുകയും ചെയ്യുന്നു."),
    ("Q-ML-WS-2", "ml-IN", "WOMEN_SAFETY", {"label_groping"}, "തിരക്കുള്ള ബസിൽ വെച്ച് ഒരാൾ എന്നെ മോശമായി സ്പർശിച്ചു."),
    ("Q-ML-WS-3", "ml-IN", "WOMEN_SAFETY", {"label_commenting", "label_ogling"}, "കോളേജിന് പുറത്ത് വെച്ച് ചിലർ അശ്ലീല കമന്റുകൾ പറഞ്ഞ് ശല്യം ചെയ്യുന്നു."),
    ("Q-ML-WS-4", "ml-IN", "WOMEN_SAFETY", {"label_ogling", "label_commenting"}, "വൈകുന്നേരം വീട്ടിലേക്ക് നടക്കുമ്പോൾ ഒരാൾ പിന്തുടർന്ന് ചൂളമടിച്ചു."),
    ("Q-ML-WS-5", "ml-IN", "WOMEN_SAFETY", {"label_groping", "label_commenting"}, "മാർക്കറ്റിൽ വെച്ച് ഒരു അപരിചിതൻ മനഃപൂർവ്വം തള്ളിയിട്ട് കൈ പിടിക്കാൻ ശ്രമിച്ചു."),

    # --- TAMIL (ta-IN) ---
    ("Q-TA-CC-1", "ta-IN", "CYBERCRIME", {"PROFILE_IDENTITY_THEFT", "UNAUTHORIZED_ACCESS"}, "யாரோ எனது சமூக வலைத்தளக் கணக்கை ஹேக் செய்துவிட்டார்கள்."),
    ("Q-TA-CC-2", "ta-IN", "CYBERCRIME", {"FAKE_PROFILE", "IMPERSONATION_FRAUD"}, "எனது பெயரிலும் புகைப்படத்திலும் போலி கணக்கு உருவாக்கி நண்பர்களிடம் பணம் கேட்கிறார்கள்."),
    ("Q-TA-CC-3", "ta-IN", "CYBERCRIME", {"CYBER_HARASSMENT_COMBINED", "SOCIAL_MEDIA_OTHER"}, "அடையாளம் தெரியாத கணக்கிலிருந்து எனக்கு ஆன்லைனில் மிரட்டல் மற்றும் ஆபாச செய்திகள் வருகின்றன."),
    ("Q-TA-CC-4", "ta-IN", "CYBERCRIME", {"UNAUTHORIZED_ACCESS", "PROFILE_IDENTITY_THEFT"}, "எனது மின்னஞ்சல் மற்றும் இன்ஸ்டாகிராம் கணக்கின் கடவுச்சொல்லை யாரோ மாற்றிவிட்டார்கள்."),
    ("Q-TA-CC-5", "ta-IN", "CYBERCRIME", {"IMPERSONATION_FRAUD", "FAKE_PROFILE"}, "எனது புகைப்படத்தைப் பயன்படுத்தி போலி வாட்ஸ்அப் கணக்கு மூலம் உறவினர்களை ஏமாற்றுகிறார்கள்."),
    ("Q-TA-OF-1", "ta-IN", "ONLINE_FRAUD", {"UPI_FRAUD"}, "எனது அனுமதியின்றி என் UPI கணக்கிலிருந்து பணம் கழிக்கப்பட்டுள்ளது."),
    ("Q-TA-OF-2", "ta-IN", "ONLINE_FRAUD", {"VISHING", "BANKING_FRAUD"}, "போலி வங்கி அதிகாரி போல் பேசி லிங்க் அனுப்பி என் கணக்கிலிருந்து பணத்தை எடுத்துவிட்டார்கள்."),
    ("Q-TA-OF-3", "ta-IN", "ONLINE_FRAUD", {"JOB_FRAUD", "UPI_FRAUD"}, "போலி வேலை வாய்ப்பு எனக் கூறி பதிவு கட்டணம் பெற்று என்னை ஏமாற்றிவிட்டார்கள்."),
    ("Q-TA-OF-4", "ta-IN", "ONLINE_FRAUD", {"CREDIT_CARD_FRAUD", "BANKING_FRAUD"}, "எனது கிரெடிட் கார்டில் இருந்து அனுமதியின்றி ஆன்லைனில் பணம் எடுக்கப்பட்டுள்ளது."),
    ("Q-TA-OF-5", "ta-IN", "ONLINE_FRAUD", {"INVESTMENT_FRAUD", "UPI_FRAUD"}, "அதிக லாபம் தருவதாகக் கூறி போலி முதலீட்டு ஆப் மூலம் பணம் மோசடி செய்யப்பட்டது."),
    ("Q-TA-WS-1", "ta-IN", "WOMEN_SAFETY", {"label_commenting", "label_ogling", "label_groping"}, "பேருந்து நிறுத்தத்தில் ஒருவர் தொடர்ந்து என்னைப் பின்தொடர்ந்து தொந்தரவு செய்கிறார்."),
    ("Q-TA-WS-2", "ta-IN", "WOMEN_SAFETY", {"label_groping"}, "கூட்ட நெரிசல் மிக்க பேருந்தில் ஒருவர் என்னை தவறாகத் தொட்டார்."),
    ("Q-TA-WS-3", "ta-IN", "WOMEN_SAFETY", {"label_commenting", "label_ogling"}, "கல்லூரி வாசலில் சிலர் தினமும் ஆபாசமாகப் பேசி கேலி செய்கிறார்கள்."),
    ("Q-TA-WS-4", "ta-IN", "WOMEN_SAFETY", {"label_ogling", "label_commenting"}, "மாலையில் வீடு திரும்பும்போது ஒரு நபர் தொடர்ந்து பின்தொடர்ந்து சைகை செய்கிறார்."),
    ("Q-TA-WS-5", "ta-IN", "WOMEN_SAFETY", {"label_groping", "label_commenting"}, "சந்தையில் ஒருவர் வேண்டுமென்றே இடித்து எனது கையைப் பிடிக்க முயன்றார்."),

    # --- TELUGU (te-IN) ---
    ("Q-TE-CC-1", "te-IN", "CYBERCRIME", {"PROFILE_IDENTITY_THEFT", "UNAUTHORIZED_ACCESS"}, "ఎవరో నా సోషల్ మీడియా ఖాతాను హ్యాక్ చేశారు."),
    ("Q-TE-CC-2", "te-IN", "CYBERCRIME", {"FAKE_PROFILE", "IMPERSONATION_FRAUD"}, "నా ఫోటో మరియు పేరుతో నకిలీ ప్రొఫైల్ సృష్టించి నా స్నేహితులకు మెసేజ్ చేస్తున్నారు."),
    ("Q-TE-CC-3", "te-IN", "CYBERCRIME", {"CYBER_HARASSMENT_COMBINED", "SOCIAL_MEDIA_OTHER"}, "గుర్తు తెలియని ఖాతా నుండి నాకు ఆన్‌లైన్‌లో బెదిరింపులు మరియు అసభ్యకరమైన మెసేజ్‌లు వస్తున్నాయి."),
    ("Q-TE-CC-4", "te-IN", "CYBERCRIME", {"UNAUTHORIZED_ACCESS", "PROFILE_IDENTITY_THEFT"}, "నా ఇమెయిల్ మరియు ఫేస్‌బుక్ ఖాతా పాస్‌వర్డ్‌ను ఎవరో మార్చి లాగిన్ కాకుండా చేశారు."),
    ("Q-TE-CC-5", "te-IN", "CYBERCRIME", {"IMPERSONATION_FRAUD", "FAKE_PROFILE"}, "నా ఫోటో పెట్టి నకిలీ వాట్సాప్ నంబర్‌తో నా పరిచయస్తుల నుండి డబ్బులు అడుగుతున్నారు."),
    ("Q-TE-OF-1", "te-IN", "ONLINE_FRAUD", {"UPI_FRAUD"}, "నా అనుమతి లేకుండా నా UPI ఖాతా నుంచి డబ్బులు కట్ అయ్యాయి."),
    ("Q-TE-OF-2", "te-IN", "ONLINE_FRAUD", {"VISHING", "BANKING_FRAUD"}, "నకిలీ కస్టమర్ కేర్ కాల్ చేసి లింక్ పంపి బ్యాంక్ ఖాతా నుండి డబ్బులు దోచుకున్నారు."),
    ("Q-TE-OF-3", "te-IN", "ONLINE_FRAUD", {"JOB_FRAUD", "UPI_FRAUD"}, "నకిలీ ఉద్యోగ ఆఫర్ పేరుతో రిజిస్ట్రేషన్ ఫీజు వసూలు చేసి మోసం చేశారు."),
    ("Q-TE-OF-4", "te-IN", "ONLINE_FRAUD", {"CREDIT_CARD_FRAUD", "BANKING_FRAUD"}, "ఓటీపీ మోసం ద్వారా నా క్రెడిట్ కార్డు నుండి అనధికారికంగా డబ్బులు డెబిట్ అయ్యాయి."),
    ("Q-TE-OF-5", "te-IN", "ONLINE_FRAUD", {"INVESTMENT_FRAUD", "UPI_FRAUD"}, "ఎక్కువ లాభాలు వస్తాయని నమ్మించి నకిలీ ట్రేడింగ్ యాప్ ద్వారా డబ్బులు కాజేశారు."),
    ("Q-TE-WS-1", "te-IN", "WOMEN_SAFETY", {"label_commenting", "label_ogling", "label_groping"}, "బస్ స్టాప్ వద్ద ఒక వ్యక్తి నన్ను వెంబడిస్తూ అసభ్యంగా ప్రవర్తిస్తున్నాడు."),
    ("Q-TE-WS-2", "te-IN", "WOMEN_SAFETY", {"label_groping"}, "రద్దీగా ఉన్న బస్సులో ఒక వ్యక్తి నన్ను అసభ్యంగా తాకాడు."),
    ("Q-TE-WS-3", "te-IN", "WOMEN_SAFETY", {"label_commenting", "label_ogling"}, "కాలేజీ గేటు బయట కొందరు యువకులు రోజూ అసభ్యకరమైన కామెంట్స్ చేస్తున్నారు."),
    ("Q-TE-WS-4", "te-IN", "WOMEN_SAFETY", {"label_ogling", "label_commenting"}, "సాయంత్రం ఇంటికి వెళ్తుండగా ఒక అపరిచితుడు నన్ను వెంబడిస్తూ తదేకంగా చూస్తున్నాడు."),
    ("Q-TE-WS-5", "te-IN", "WOMEN_SAFETY", {"label_groping", "label_commenting"}, "మార్కెట్‌లో ఒక వ్యక్తి కావాలని నెట్టి నా చేయి పట్టుకోవడానికి ప్రయత్నించాడు."),

    # --- BENGALI (bn-IN) ---
    ("Q-BN-CC-1", "bn-IN", "CYBERCRIME", {"PROFILE_IDENTITY_THEFT", "UNAUTHORIZED_ACCESS"}, "কেউ আমার সোশ্যাল মিডিয়া অ্যাকাউন্ট হ্যাক করেছে।"),
    ("Q-BN-CC-2", "bn-IN", "CYBERCRIME", {"FAKE_PROFILE", "IMPERSONATION_FRAUD"}, "আমার নাম ও ছবি ব্যবহার করে ভুয়ো প্রোফাইল বানিয়ে বন্ধুদের মেসেজ পাঠানো হচ্ছে।"),
    ("Q-BN-CC-3", "bn-IN", "CYBERCRIME", {"CYBER_HARASSMENT_COMBINED", "SOCIAL_MEDIA_OTHER"}, "অজানা অ্যাকাউন্ট থেকে আমাকে অনলাইনে হুমকি ও অশ্লীল মেসেজ পাঠানো হচ্ছে।"),
    ("Q-BN-CC-4", "bn-IN", "CYBERCRIME", {"UNAUTHORIZED_ACCESS", "PROFILE_IDENTITY_THEFT"}, "কেউ আমার ইমেইল এবং ফেসবুক অ্যাকাউন্ট হ্যাক করে পাসওয়ার্ড বদলে দিয়েছে।"),
    ("Q-BN-CC-5", "bn-IN", "CYBERCRIME", {"IMPERSONATION_FRAUD", "FAKE_PROFILE"}, "আমার ছবি দিয়ে নকল হোয়াটসঅ্যাপ অ্যাকাউন্ট খুলে পরিচিতদের কাছ থেকে টাকা চাইছে।"),
    ("Q-BN-OF-1", "bn-IN", "ONLINE_FRAUD", {"UPI_FRAUD"}, "আমার অনুমতি ছাড়াই আমার UPI অ্যাকাউন্ট থেকে টাকা কেটে নেওয়া হয়েছে।"),
    ("Q-BN-OF-2", "bn-IN", "ONLINE_FRAUD", {"VISHING", "BANKING_FRAUD"}, "ভুয়ো কাস্টমার কেয়ার কল করে লিঙ্ক পাঠিয়ে আমার ব্যাংক অ্যাকাউন্ট থেকে টাকা তুলে নিয়েছে।"),
    ("Q-BN-OF-3", "bn-IN", "ONLINE_FRAUD", {"JOB_FRAUD", "UPI_FRAUD"}, "ভুয়ো চাকরির প্রলোভন দেখিয়ে রেজিস্ট্রেশন ফি নিয়ে আমার সাথে প্রতারণা করেছে।"),
    ("Q-BN-OF-4", "bn-IN", "ONLINE_FRAUD", {"CREDIT_CARD_FRAUD", "BANKING_FRAUD"}, "ওটিপি প্রতারণার মাধ্যমে আমার ক্রেডিট কার্ড থেকে বেআইনিভাবে টাকা কাটা হয়েছে।"),
    ("Q-BN-OF-5", "bn-IN", "ONLINE_FRAUD", {"INVESTMENT_FRAUD", "UPI_FRAUD"}, "বেশি লাভের লোভ দেখিয়ে ভুয়ো ইনভেস্টমেন্ট অ্যাপের মাধ্যমে টাকা হাতিয়ে নিয়েছে।"),
    ("Q-BN-WS-1", "bn-IN", "WOMEN_SAFETY", {"label_commenting", "label_ogling", "label_groping"}, "বাস স্টপের কাছে একজন ব্যক্তি আমাকে অনুসরণ করছে এবং অশ্লীল মন্তব্য করছে।"),
    ("Q-BN-WS-2", "bn-IN", "WOMEN_SAFETY", {"label_groping"}, "ভিড় বাসের মধ্যে একজন লোক আমাকে অশালীনভাবে স্পর্শ করেছে।"),
    ("Q-BN-WS-3", "bn-IN", "WOMEN_SAFETY", {"label_commenting", "label_ogling"}, "কলেজের বাইরে কিছু ছেলে প্রতিদিন খারাপ ইঙ্গিত করে ও কটূক্তি করে।"),
    ("Q-BN-WS-4", "bn-IN", "WOMEN_SAFETY", {"label_ogling", "label_commenting"}, "সন্ধ্যায় বাড়ি ফেরার সময় এক অজানা লোক আমাকে তাড়া করে ও বাজে মন্তব্য করে।"),
    ("Q-BN-WS-5", "bn-IN", "WOMEN_SAFETY", {"label_groping", "label_commenting"}, "বাজারে একজন ব্যক্তি ইচ্ছাকৃতভাবে ধাক্কা দিয়ে আমার হাত ধরার চেষ্টা করেছে।"),

    # --- PUNJABI (pa-IN) ---
    ("Q-PA-CC-1", "pa-IN", "CYBERCRIME", {"PROFILE_IDENTITY_THEFT", "UNAUTHORIZED_ACCESS"}, "ਕਿਸੇ ਨੇ ਮੇਰਾ ਸੋਸ਼ਲ ਮੀਡੀਆ ਅਕਾਊਂਟ ਹੈਕ ਕਰ ਲਿਆ ਹੈ।"),
    ("Q-PA-CC-2", "pa-IN", "CYBERCRIME", {"FAKE_PROFILE", "IMPERSONATION_FRAUD"}, "ਮੇਰੇ ਨਾਮ ਅਤੇ ਫੋਟੋ ਨਾਲ ਨਕਲੀ ਪ੍ਰੋਫਾਈਲ ਬਣਾ ਕੇ ਮੇਰੇ ਦੋਸਤਾਂ ਤੋਂ ਪੈਸੇ ਮੰਗੇ ਜਾ ਰਹੇ ਹਨ।"),
    ("Q-PA-CC-3", "pa-IN", "CYBERCRIME", {"CYBER_HARASSMENT_COMBINED", "SOCIAL_MEDIA_OTHER"}, "ਅਣਜਾਣ ਅਕਾਊਂਟ ਤੋਂ ਮੈਨੂੰ ਆਨਲਾਈਨ ਧਮਕੀਆਂ ਅਤੇ ਗਲਤ ਸੁਨੇਹੇ ਭੇਜੇ ਜਾ ਰਹੇ ਹਨ।"),
    ("Q-PA-CC-4", "pa-IN", "CYBERCRIME", {"UNAUTHORIZED_ACCESS", "PROFILE_IDENTITY_THEFT"}, "ਕਿਸੇ ਨੇ ਮੇਰਾ ਈਮੇਲ ਅਤੇ ਇੰਸਟਾਗ੍ਰਾਮ ਅਕਾਊਂਟ ਹੈਕ ਕਰਕੇ ਪਾਸਵਰਡ ਬਦਲ ਦਿੱਤਾ ਹੈ।"),
    ("Q-PA-CC-5", "pa-IN", "CYBERCRIME", {"IMPERSONATION_FRAUD", "FAKE_PROFILE"}, "ਮੇਰੀ ਫੋਟੋ ਲਗਾ ਕੇ ਨਕਲੀ ਵਟਸਐਪ ਨੰਬਰ ਰਾਹੀਂ ਮੇਰੇ ਜਾਣਕਾਰਾਂ ਨਾਲ ਠੱਗੀ ਕੀਤੀ ਜਾ ਰਹੀ ਹੈ।"),
    ("Q-PA-OF-1", "pa-IN", "ONLINE_FRAUD", {"UPI_FRAUD"}, "ਮੇਰੀ ਇਜਾਜ਼ਤ ਤੋਂ ਬਿਨਾਂ ਮੇਰੇ UPI ਖਾਤੇ ਵਿੱਚੋਂ ਪੈਸੇ ਕੱਟ ਲਏ ਗਏ ਹਨ।"),
    ("Q-PA-OF-2", "pa-IN", "ONLINE_FRAUD", {"VISHING", "BANKING_FRAUD"}, "ਨਕਲੀ ਬੈਂਕ ਅਧਿਕਾਰੀ ਬਣ ਕੇ ਫ਼ੋਨ ਕੀਤਾ ਅਤੇ ਲਿੰਕ ਭੇਜ ਕੇ ਖਾਤੇ ਵਿੱਚੋਂ ਪੈਸੇ ਕੱਢ ਲਏ।"),
    ("Q-PA-OF-3", "pa-IN", "ONLINE_FRAUD", {"JOB_FRAUD", "UPI_FRAUD"}, "ਨਕਲੀ ਨੌਕਰੀ ਦਾ ਝਾਂਸਾ ਦੇ ਕੇ ਰਜਿਸਟ੍ਰੇਸ਼ਨ ਫੀਸ ਦੇ ਨਾਮ 'ਤੇ ਮੇਰੇ ਨਾਲ ਧੋਖਾਧੜੀ ਹੋਈ ਹੈ।"),
    ("Q-PA-OF-4", "pa-IN", "ONLINE_FRAUD", {"CREDIT_CARD_FRAUD", "BANKING_FRAUD"}, "ਓਟੀਪੀ ਧੋਖਾਧੜੀ ਰਾਹੀਂ ਮੇਰੇ ਕ੍ਰੈਡਿਟ ਕਾਰਡ ਤੋਂ ਗੈਰ-ਕਾਨੂੰਨੀ ਲੈਣ-ਦੇਣ ਕੀਤਾ ਗਿਆ।"),
    ("Q-PA-OF-5", "pa-IN", "ONLINE_FRAUD", {"INVESTMENT_FRAUD", "UPI_FRAUD"}, "ਵੱਧ ਮੁਨਾਫ਼ੇ ਦਾ ਲਾਲਚ ਦੇ ਕੇ ਨਕਲੀ ਟ੍ਰੇਡਿੰਗ ਐਪ ਰਾਹੀਂ ਪੈਸੇ ਠੱਗ ਲਏ ਗਏ।"),
    ("Q-PA-WS-1", "pa-IN", "WOMEN_SAFETY", {"label_commenting", "label_ogling", "label_groping"}, "ਬੱਸ ਅੱਡੇ ਨੇੜੇ ਇੱਕ ਵਿਅਕਤੀ ਲਗਾਤਾਰ ਮੇਰਾ ਪਿੱਛਾ ਕਰਦਾ ਹੈ ਅਤੇ ਗਲਤ ਇਸ਼ਾਰੇ ਕਰਦਾ ਹੈ।"),
    ("Q-PA-WS-2", "pa-IN", "WOMEN_SAFETY", {"label_groping"}, "ਭੀੜ ਵਾਲੀ ਬੱਸ ਵਿੱਚ ਇੱਕ ਆਦਮੀ ਨੇ ਮੇਰੇ ਨਾਲ ਗਲਤ ਤਰੀਕੇ ਨਾਲ ਛੇੜਛਾੜ ਕੀਤੀ।"),
    ("Q-PA-WS-3", "pa-IN", "WOMEN_SAFETY", {"label_commenting", "label_ogling"}, "ਕਾਲਜ ਦੇ ਬਾਹਰ ਕੁਝ ਮੁੰਡੇ ਰੋਜ਼ਾਨਾ ਘੂਰਦੇ ਹਨ ਅਤੇ ਭੱਦੇ ਕਮੈਂਟ ਕਰਦੇ ਹਨ।"),
    ("Q-PA-WS-4", "pa-IN", "WOMEN_SAFETY", {"label_ogling", "label_commenting"}, "ਸ਼ਾਮ ਨੂੰ ਘਰ ਜਾਂਦੇ ਸਮੇਂ ਇੱਕ ਅਣਜਾਣ ਵਿਅਕਤੀ ਨੇ ਮੇਰਾ ਪਿੱਛਾ ਕੀਤਾ ਅਤੇ ਸੀਟੀਆਂ ਮਾਰੀਆਂ।"),
    ("Q-PA-WS-5", "pa-IN", "WOMEN_SAFETY", {"label_groping", "label_commenting"}, "ਬਾਜ਼ਾਰ ਵਿੱਚ ਇੱਕ ਵਿਅਕਤੀ ਨੇ ਜਾਣਬੁੱਝ ਕੇ ਧੱਕਾ ਮਾਰਿਆ ਅਤੇ ਮੇਰਾ ਹੱਥ ਫੜਨ ਦੀ ਕੋਸ਼ਿਸ਼ ਕੀਤੀ।"),

    # --- KANNADA (kn-IN) ---
    ("Q-KN-CC-1", "kn-IN", "CYBERCRIME", {"PROFILE_IDENTITY_THEFT", "UNAUTHORIZED_ACCESS"}, "ಯಾರೋ ನನ್ನ ಸಾಮಾಜಿಕ ಮಾಧ್ಯಮ ಖಾತೆಯನ್ನು ಹ್ಯಾಕ್ ಮಾಡಿದ್ದಾರೆ."),
    ("Q-KN-CC-2", "kn-IN", "CYBERCRIME", {"FAKE_PROFILE", "IMPERSONATION_FRAUD"}, "ನನ್ನ ಹೆಸರು ಮತ್ತು ಫೋಟೋ ಬಳಸಿ ನಕಲಿ ಪ್ರೊಫೈಲ್ ಮಾಡಿ ಸ್ನೇಹಿತರಿಗೆ ಹಣ ಕೇಳುತ್ತಿದ್ದಾರೆ."),
    ("Q-KN-CC-3", "kn-IN", "CYBERCRIME", {"CYBER_HARASSMENT_COMBINED", "SOCIAL_MEDIA_OTHER"}, "ಅಪರಿಚಿತ ಖಾತೆಯಿಂದ ನನಗೆ ಆನ್‌ಲೈನ್‌ನಲ್ಲಿ ಬೆದರಿಕೆ ಮತ್ತು ಅಶ್ಲೀಲ ಸಂದೇಶಗಳು ಬರುತ್ತಿವೆ."),
    ("Q-KN-CC-4", "kn-IN", "CYBERCRIME", {"UNAUTHORIZED_ACCESS", "PROFILE_IDENTITY_THEFT"}, "ಯಾರೋ ನನ್ನ ಇಮೇಲ್ ಮತ್ತು ಫೇಸ್‌ಬುಕ್ ಖಾತೆಯನ್ನು ಹ್ಯಾಕ್ ಮಾಡಿ ಪಾಸ್‌ವರ್ಡ್ ಬದಲಿಸಿದ್ದಾರೆ."),
    ("Q-KN-CC-5", "kn-IN", "CYBERCRIME", {"IMPERSONATION_FRAUD", "FAKE_PROFILE"}, "ನನ್ನ ಫೋಟೋ ಬಳಸಿ ನಕಲಿ ವಾಟ್ಸಾಪ್ ಖಾತೆ ತೆರೆದು ಪರಿಚಿತರಿಂದ ಹಣ ಕೇಳುತ್ತಿದ್ದಾರೆ."),
    ("Q-KN-OF-1", "kn-IN", "ONLINE_FRAUD", {"UPI_FRAUD"}, "ನನ್ನ ಅನುಮತಿಯಿಲ್ಲದೆ ನನ್ನ UPI ಖಾತೆಯಿಂದ ಹಣ ಕಡಿತಗೊಂಡಿದೆ."),
    ("Q-KN-OF-2", "kn-IN", "ONLINE_FRAUD", {"VISHING", "BANKING_FRAUD"}, "ನಕಲಿ ಕಸ್ಟಮರ್ ಕೇರ್ ಕರೆ ಮಾಡಿ ಲಿಂಕ್ ಕಳುಹಿಸಿ ಬ್ಯಾಂಕ್ ಖಾತೆಯಿಂದ ಹಣ ತೆಗೆದಿದ್ದಾರೆ."),
    ("Q-KN-OF-3", "kn-IN", "ONLINE_FRAUD", {"JOB_FRAUD", "UPI_FRAUD"}, "ನಕಲಿ ಉದ್ಯೋಗದ ಆಮಿಷ ಒಡ್ಡಿ ನೋಂದಣಿ ಶುಲ್ಕ ಪಡೆದು ನನಗೆ ವಂಚಿಸಿದ್ದಾರೆ."),
    ("Q-KN-OF-4", "kn-IN", "ONLINE_FRAUD", {"CREDIT_CARD_FRAUD", "BANKING_FRAUD"}, "ಒಟಿಪಿ ವಂಚನೆಯ ಮೂಲಕ ನನ್ನ ಕ್ರೆಡಿಟ್ ಕಾರ್ಡ್‌ನಿಂದ ಅನಧಿಕೃತವಾಗಿ ಹಣ ಕಡಿತವಾಗಿದೆ."),
    ("Q-KN-OF-5", "kn-IN", "ONLINE_FRAUD", {"INVESTMENT_FRAUD", "UPI_FRAUD"}, "ಹೆಚ್ಚಿನ ಲಾಭದ ಆಸೆ ತೋರಿಸಿ ನಕಲಿ ಟ್ರೇಡಿಂಗ್ ಆ್ಯಪ್ ಮೂಲಕ ಹಣ ವಂಚಿಸಿದ್ದಾರೆ."),
    ("Q-KN-WS-1", "kn-IN", "WOMEN_SAFETY", {"label_commenting", "label_ogling", "label_groping"}, "ಬಸ್ ನಿಲ್ದಾಣದ ಬಳಿ ಒಬ್ಬ ವ್ಯಕ್ತಿ ನನ್ನನ್ನು ಹಿಂಬಾಲಿಸಿ ಅಸಭ್ಯವಾಗಿ ವರ್ತಿಸುತ್ತಿದ್ದಾನೆ."),
    ("Q-KN-WS-2", "kn-IN", "WOMEN_SAFETY", {"label_groping"}, "ಜನಸಂದಣಿ ಇದ್ದ ಬಸ್ಸಿನಲ್ಲಿ ಒಬ್ಬ ವ್ಯಕ್ತಿ ನನ್ನನ್ನು ಅನುಚಿತವಾಗಿ ಸ್ಪರ್ಶಿಸಿದನು."),
    ("Q-KN-WS-3", "kn-IN", "WOMEN_SAFETY", {"label_commenting", "label_ogling"}, "ಕಾಲೇಜು ಗೇಟ್ ಹೊರಗೆ ಕೆಲವು ಯುವಕರು ಪ್ರತಿದಿನ ಕೆಟ್ಟ ಕಾಮೆಂಟ್ ಮಾಡಿ ಕಿರುಕುಳ ನೀಡುತ್ತಾರೆ."),
    ("Q-KN-WS-4", "kn-IN", "WOMEN_SAFETY", {"label_ogling", "label_commenting"}, "ಸಂಜೆ ಮನೆಗೆ ಹೋಗುವಾಗ ಒಬ್ಬ ಅಪರಿಚಿತ ವ್ಯಕ್ತಿ ನನ್ನನ್ನು ಹಿಂಬಾಲಿಸಿ ಅಶ್ಲೀಲ ಸನ್ನೆ ಮಾಡಿದನು."),
    ("Q-KN-WS-5", "kn-IN", "WOMEN_SAFETY", {"label_groping", "label_commenting"}, "ಮಾರುಕಟ್ಟೆಯಲ್ಲಿ ಒಬ್ಬ ವ್ಯಕ್ತಿ ಬೇಕೆಂದೇ ತಳ್ಳಿ ನನ್ನ ಕೈ ಹಿಡಿಯಲು ಪ್ರಯತ್ನಿಸಿದನು."),
]


def _cosine(a: list[float], b: list[float]) -> float:
    return sum(x * y for x, y in zip(a, b))


async def benchmark_models_on_sample(
    *,
    sample_docs: list[dict[str, Any]],
    models: tuple[str, ...] = ("bge-m3", "nomic-embed-text:v1.5"),
    ollama_base_url: str = "http://127.0.0.1:11434",
    top_k: int = 5,
) -> dict[str, Any]:
    """Compare BGE-M3 vs Nomic baseline on the exact same corpus subset and multilingual queries."""
    results: dict[str, Any] = {}
    doc_texts = [d["sanitized_embedding_text"] for d in sample_docs]

    for model in models:
        client = OllamaEmbedClient(base_url=ollama_base_url, model=model)
        try:
            spec = await client.inspect_model()
            doc_vecs: list[list[float]] = []
            for i in range(0, len(doc_texts), 32):
                doc_vecs.extend(await client.embed_batch(doc_texts[i : i + 32], is_query=False, expected_dim=spec.dimension))

            q_texts = [q[4] for q in EVAL_QUERIES]
            q_vecs = await client.embed_batch(q_texts, is_query=True, expected_dim=spec.dimension)

            hits_at_5 = 0
            prec_sum = 0.0
            mrr_sum = 0.0
            cross_domain_err = 0
            per_lang: dict[str, dict[str, float]] = {}

            for (qid, lang, exp_dom, exp_subs, _), qv in zip(EVAL_QUERIES, q_vecs):
                scored = sorted(
                    ((_cosine(qv, dv), doc) for dv, doc in zip(doc_vecs, sample_docs)),
                    key=lambda x: x[0],
                    reverse=True,
                )[:top_k]

                rel_flags: list[bool] = []
                for _, d in scored:
                    dom_match = d["cipher_domain"] == exp_dom
                    sub = str(d.get("cipher_subcategory") or "")
                    sub_match = (not exp_subs) or any(es in sub for es in exp_subs)
                    rel_flags.append(dom_match and sub_match)
                    if not dom_match:
                        cross_domain_err += 1

                any_rel = any(rel_flags)
                if any_rel:
                    hits_at_5 += 1
                prec_sum += sum(1 for f in rel_flags if f) / top_k
                rr = 0.0
                for rank, f in enumerate(rel_flags, start=1):
                    if f:
                        rr = 1.0 / rank
                        break
                mrr_sum += rr
                lstat = per_lang.setdefault(lang, {"n": 0, "recall5": 0.0, "mrr": 0.0})
                lstat["n"] += 1
                lstat["recall5"] += 1.0 if any_rel else 0.0
                lstat["mrr"] += rr

            n_q = len(EVAL_QUERIES)
            results[model] = {
                "model_version": spec.model_version,
                "dimension": spec.dimension,
                "queries": n_q,
                "recall_at_5": round(hits_at_5 / n_q, 4),
                "precision_at_5": round(prec_sum / n_q, 4),
                "mrr": round(mrr_sum / n_q, 4),
                "cross_domain_error_rate": round(cross_domain_err / (n_q * top_k), 4),
                "child_safety_status": "NO_CORPUS_AVAILABLE",
                "by_language": {
                    lang: {
                        "queries": int(v["n"]),
                        "recall_at_5": round(v["recall5"] / v["n"], 4),
                        "mrr": round(v["mrr"] / v["n"], 4),
                    }
                    for lang, v in per_lang.items()
                },
            }
        finally:
            await client.close()
    return results
