"""Configurable Category-Specific Field, Dependency & Question Registry.

Provides one shared authoritative contract across Telegram, Gmail, and Web Portal
for Cybercrime, Online Fraud, Women Safety, and Child Safety.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal

from app.classification.four_category import PrimaryCategory
from app.notifications.i18n import resolve_language

ProvenanceSource = Literal[
    "citizen_statement",
    "telegram_message",
    "gmail_message",
    "web_portal_text",
    "voice_transcription",
    "document_extraction",
    "llm_inference",
    "authenticated_profile",
    "manual_correction",
]

EVIDENCE_RECOMMENDATIONS: dict[PrimaryCategory, list[str]] = {
    "CYBERCRIME": [
        "Screenshots of suspicious messages, fake profiles, or threatening posts",
        "Affected account/profile URLs or handles",
        "Email headers or unauthorized login alert emails",
        "Relevant digital communication logs",
    ],
    "ONLINE_FRAUD": [
        "Payment/transaction receipts or UTR reference records",
        "Payment app screenshots showing debited amount and recipient ID",
        "Fraud call/SMS/message screenshots (with PIN/OTP/CVV hidden)",
        "Bank alert SMS or masked statement",
    ],
    "WOMEN_SAFETY": [
        "Relevant threatening messages or call logs (if safe to share)",
        "Previous police/NCW/Internal Committee reference numbers, if any",
        "Any safe supporting documentation supplied voluntarily",
    ],
    "CHILD_SAFETY": [
        "Safe written incident notes or non-explicit platform identifiers",
        "Relevant URLs/usernames (never explicit or sensitive imagery of minors)",
        "Child Helpline 1098 / SJPU / POCSO reference numbers, if any",
    ],
}


@dataclass(frozen=True, slots=True)
class FieldSpec:
    key: str
    label: str
    data_type: str
    description: str
    mandatory: bool
    category_scope: tuple[PrimaryCategory, ...] | None  # None = common
    conditional_rule: str | None = None
    allowed_values: tuple[str, ...] | None = None
    prompts: dict[str, str] = field(default_factory=dict)

    def prompt_for(self, language: str = "English") -> str:
        code = resolve_language(language).code
        return self.prompts.get(code) or self.prompts.get("en") or f"Please share {self.label}."


CATEGORY_FIELD_REGISTRY: tuple[FieldSpec, ...] = (
    # ---- Common core fields ----
    FieldSpec(
        key="complaint_narrative",
        label="Incident Description",
        data_type="string",
        description="Citizen's original description of what happened.",
        mandatory=True,
        category_scope=None,
        prompts={
            "en": "Could you briefly describe what happened?",
            "hi": "कृपया संक्षेप में बताएं कि क्या हुआ?",
            "mr": "नेमके काय घडले ते कृपया थोडक्यात सांगाल का?",
            "gu": "શું બન્યું તે ટૂંકમાં જણાવશો?",
            "bn": "কী ঘটেছে তা সংক্ষেপে জানাবেন কি?",
            "ta": "என்ன நடந்தது என்பதைச் சுருக்கமாக விவரிக்க முடியுமா?",
            "te": "ఏమి జరిగిందో క్లుప్తంగా వివరించగలరా?",
            "kn": "ಏನಾಯಿತು ಎಂಬುದನ್ನು ದಯವಿಟ್ಟು ಸಂಕ್ಷಿಪ್ತವಾಗಿ ವಿವರಿಸುವಿರಾ?",
            "ml": "എന്താണ് സംഭവിച്ചതെന്ന് ചുരുക്കത്തിൽ വിവരിക്കാമോ?",
            "pa": "ਕਿਰਪਾ ਕਰਕੇ ਸੰਖੇਪ ਵਿੱਚ ਦੱਸੋ ਕਿ ਕੀ ਹੋਇਆ?",
        },
    ),
    FieldSpec(
        key="incident_date",
        label="Incident Date / Timeline",
        data_type="string",
        description="Date or approximate timeline when the incident started or occurred.",
        mandatory=True,
        category_scope=None,
        prompts={
            "en": "Approximately when did this incident occur or start?",
            "hi": "यह घटना लगभग कब हुई या कब से शुरू हुई?",
            "mr": "ही घटना अंदाजे कधी घडली किंवा कधीपासून सुरू झाली?",
            "gu": "આ ઘટના અંદાજે ક્યારે બની અથવા ક્યારથી શરૂ થઈ?",
            "bn": "ঘটনাটি আনুমানিক কখন ঘটেছে বা শুরু হয়েছে?",
            "ta": "இந்தச் சம்பவம் எப்போது நடந்தது அல்லது தொடங்கியது?",
            "te": "ఈ సంఘటన సుమారు ఎప్పుడు జరిగింది లేదా మొదలైంది?",
            "kn": "ಈ ಘಟನೆ ಅಂದಾಜು ಯಾವಾಗ ನಡೆಯಿತು ಅಥವಾ ಪ್ರಾರಂಭವಾಯಿತು?",
            "ml": "ഈ സംഭവം ഏകദേശം എപ്പോഴാണ് നടന്നത് അല്ലെങ്കിൽ ആരംഭിച്ചത്?",
            "pa": "ਇਹ ਘਟਨਾ ਲਗਭਗ ਕਦੋਂ ਵਾਪਰੀ ਜਾਂ ਸ਼ੁਰੂ ਹੋਈ?",
        },
    ),
    # ---- WOMEN_SAFETY & CHILD_SAFETY priority safety checks ----
    FieldSpec(
        key="is_currently_safe",
        label="Current Safety Status",
        data_type="string",
        description="Whether the affected woman is currently in a safe place and whether safe contact is possible.",
        mandatory=True,
        category_scope=("WOMEN_SAFETY",),
        prompts={
            "en": "Are you (or the affected woman) currently safe, and is this behaviour still continuing?",
            "hi": "क्या आप (या प्रभावित महिला) अभी सुरक्षित हैं, और क्या यह व्यवहार अभी भी जारी है?",
            "mr": "तुम्ही (किंवा संबंधित महिला) सध्या सुरक्षित आहात का, आणि हा त्रास अजूनही सुरू आहे का?",
            "gu": "શું તમે (અથવા પ્રભાવિત મહિલા) હાલમાં સુરક્ષિત છો, અને શું આ વર્તન હજુ પણ ચાલુ છે?",
        },
    ),
    FieldSpec(
        key="is_child_safe",
        label="Child's Current Safety",
        data_type="string",
        description="Whether the child is currently safe and free from immediate danger.",
        mandatory=True,
        category_scope=("CHILD_SAFETY",),
        prompts={
            "en": "Is the child currently in a safe place, or does the child need immediate emergency assistance?",
            "hi": "क्या बच्चा अभी सुरक्षित स्थान पर है, या उसे तत्काल आपातकालीन सहायता की आवश्यकता है?",
            "mr": "मूल सध्या सुरक्षित ठिकाणी आहे का, की मुलासाठी तातडीच्या मदतीची गरज आहे?",
            "gu": "શું બાળક હાલમાં સુરક્ષિત જગ્યાએ છે, કે તેને તાત્કાલિક કટોકટી સહાયની જરૂર છે?",
        },
    ),
    FieldSpec(
        key="child_context_setting",
        label="Incident Setting (School / Online / Home / Transport / Public)",
        data_type="string",
        description="Where the child-safety incident occurred without requiring sensitive child PII.",
        mandatory=True,
        category_scope=("CHILD_SAFETY",),
        allowed_values=("Online platform", "School", "Home/Family", "School transport", "Public place", "Other"),
        prompts={
            "en": "Where did this occur (for example, on an online platform, at school, during school transport, or elsewhere)?",
            "hi": "यह घटना किस स्थान पर हुई (जैसे ऑनलाइन प्लेटफॉर्म, स्कूल, स्कूल वाहन या कहीं और)?",
            "mr": "ही घटना कोठे घडली (उदा. ऑनलाइन प्लॅटफॉर्मवर, शाळेत, शालेय वाहनात किंवा इतरत्र)?",
            "gu": "આ ઘટના ક્યાં બની (જેમ કે ઓનલાઈન પ્લેટફોર્મ, શાળા, સ્કૂલ વાહન કે અન્ય સ્થળે)?",
        },
    ),
    FieldSpec(
        key="reporter_relationship",
        label="Reporter Relationship",
        data_type="string",
        description="Whether reporting on own behalf or relationship to the affected woman/child.",
        mandatory=False,
        category_scope=("WOMEN_SAFETY", "CHILD_SAFETY"),
        prompts={
            "en": "Are you reporting this for yourself, or on behalf of the affected person (and what is your relationship)?",
            "hi": "क्या आप यह शिकायत स्वयं के लिए दर्ज कर रहे हैं या प्रभावित व्यक्ति की ओर से?",
            "mr": "तुम्ही ही तक्रार स्वतःसाठी नोंदवत आहात की प्रभावित व्यक्तीच्या वतीने?",
            "gu": "શું તમે આ ફરિયાદ તમારા પોતાના માટે નોંધાવી રહ્યા છો કે પ્રભાવિત વ્યક્તિ વતી?",
        },
    ),
    # ---- ONLINE_FRAUD fields ----
    FieldSpec(
        key="financial_loss_amount",
        label="Total Financial Loss",
        data_type="string",
        description="Approximate monetary amount lost or involved.",
        mandatory=True,
        category_scope=("ONLINE_FRAUD",),
        prompts={
            "en": "What approximate financial amount was involved or deducted?",
            "hi": "इसमें लगभग कितनी धनराशि शामिल थी या कटी?",
            "mr": "यामध्ये अंदाजे किती रक्कम वजा झाली किंवा गुंतलेली होती?",
            "gu": "આમાં અંદાજે કેટલી રકમ કપાઈ કે સંકળાયેલી હતી?",
            "bn": "এতে আনুমানিক কত টাকা কাটা হয়েছে বা জড়িত ছিল?",
            "ta": "இதில் சுமார் எவ்வளவு தொகை கழிக்கப்பட்டது அல்லது இழந்தது?",
            "te": "ఇందులో సుమారు ఎంత మొత్తం కట్ అయింది లేదా పోయింది?",
            "kn": "ಇದರಲ್ಲಿ ಅಂದಾಜು ಎಷ್ಟು ಹಣ ಕಡಿತಗೊಂಡಿದೆ ಅಥವಾ ಕಳೆದುಹೋಗಿದೆ?",
            "ml": "ഇതിൽ ഏകദേശം എത്ര തുകയാണ് നഷ്ടപ്പെട്ടത് അല്ലെങ്കിൽ കുറഞ്ഞത്?",
            "pa": "ਇਸ ਵਿੱਚ ਲਗਭਗ ਕਿੰਨੀ ਰਕਮ ਕੱਟੀ ਗਈ ਜਾਂ ਸ਼ਾਮਲ ਸੀ?",
        },
    ),
    FieldSpec(
        key="payment_platform",
        label="Bank / Payment App / Wallet",
        data_type="string",
        description="Bank, UPI app, card network, or trading/shopping platform used.",
        mandatory=True,
        category_scope=("ONLINE_FRAUD",),
        conditional_rule="mandatory_unless_platform_name_present",
        prompts={
            "en": "Which bank, payment application (e.g., Google Pay, PhonePe, Paytm), or platform was involved? (Do NOT share PIN, OTP, CVV, or passwords.)",
            "hi": "इसमें कौन सा बैंक, पेमेंट ऐप या प्लेटफॉर्म शामिल था? (कृपया PIN, OTP, CVV या पासवर्ड साझा न करें।)",
            "mr": "यामध्ये कोणती बँक, पेमेंट अ‍ॅप किंवा प्लॅटफॉर्म वापरला गेला? (कृपया PIN, OTP, CVV किंवा पासवर्ड शेअर करू नका.)",
            "gu": "આમાં કઈ બેંક, પેમેન્ટ એપ કે પ્લેટફોર્મ સામેલ હતું? (કૃપા કરીને PIN, OTP, CVV કે પાસવર્ડ શેર કરશો નહીં.)",
            "bn": "এতে কোন ব্যাংক, পেমেন্ট অ্যাপ বা প্ল্যাটফর্ম জড়িত ছিল? (PIN, OTP, CVV বা পাসওয়ার্ড শেয়ার করবেন না।)",
            "ta": "இதில் எந்த வங்கி, கட்டண செயலி அல்லது தளம் பயன்படுத்தப்பட்டது? (PIN, OTP, CVV அல்லது கடவுச்சொல்லைப் பகிர வேண்டாம்.)",
            "te": "ఇందులో ఏ బ్యాంకు, పేమెంట్ యాప్ లేదా ప్లాట్‌ఫారమ్ ఉంది? (PIN, OTP, CVV లేదా పాస్‌వర్డ్ పంచుకోకండి.)",
            "kn": "ಇದರಲ್ಲಿ ಯಾವ ಬ್ಯಾಂಕ್, ಪೇಮೆಂಟ್ ಆ್ಯಪ್ ಅಥವಾ ವೇದಿಕೆ ಇತ್ತು? (PIN, OTP, CVV ಅಥವಾ ಪಾಸ್‌ವರ್ಡ್ ಹಂಚಿಕೊಳ್ಳಬೇಡಿ.)",
            "ml": "ഇതിൽ ഏത് ബാങ്ക്, പേയ്‌മെന്റ് ആപ്പ് അല്ലെങ്കിൽ പ്ലാറ്റ്‌ഫോം ആണ് ഉൾപ്പെട്ടത്? (PIN, OTP, CVV, പാസ്‌വേഡ് എന്നിവ പങ്കുവയ്ക്കരുത്.)",
            "pa": "ਇਸ ਵਿੱਚ ਕਿਹੜਾ ਬੈਂਕ, ਪੇਮੈਂਟ ਐਪ ਜਾਂ ਪਲੇਟਫਾਰਮ ਸ਼ਾਮਲ ਸੀ? (PIN, OTP, CVV ਜਾਂ ਪਾਸਵਰਡ ਸਾਂਝਾ ਨਾ ਕਰੋ।)",
        },
    ),
    FieldSpec(
        key="transaction_or_ref_id",
        label="Transaction Reference / UTR",
        data_type="string",
        description="Optional transaction/UTR/order ID if available.",
        mandatory=False,
        category_scope=("ONLINE_FRAUD",),
        conditional_rule="optional_only_for_financial_loss",
        prompts={
            "en": "Do you have a transaction reference or UTR number, if available?",
            "hi": "यदि उपलब्ध हो, तो क्या आपके पास ट्रांज़ैक्शन रेफरेंस या UTR नंबर है?",
            "mr": "उपलब्ध असल्यास तुमच्याकडे व्यवहार संदर्भ किंवा UTR क्रमांक आहे का?",
            "gu": "જો ઉપલબ્ધ હોય તો શું તમારી પાસે ટ્રાન્ઝેક્શન રેફરન્સ કે UTR નંબર છે?",
        },
    ),
    # ---- CYBERCRIME fields ----
    FieldSpec(
        key="platform_name",
        label="Affected Platform / Account / Website",
        data_type="string",
        description="Digital platform, social media app, email service, or website involved.",
        mandatory=True,
        category_scope=("CYBERCRIME",),
        prompts={
            "en": "Which platform, app, email service, or website was affected (and is the account still accessible to you)?",
            "hi": "कौन सा प्लेटफॉर्म, ऐप, ईमेल सेवा या वेबसाइट प्रभावित हुई है (और क्या खाता अभी भी आपके पास है)?",
            "mr": "कोणते प्लॅटफॉर्म, अ‍ॅप, ईमेल सेवा किंवा वेबसाइट प्रभावित झाली आहे (आणि खात्याचा प्रवेश अजूनही तुमच्याकडे आहे का)?",
            "gu": "કયું પ્લેટફોર્મ, એપ, ઈમેલ સેવા કે વેબસાઈટ પ્રભાવિત થઈ છે?",
            "bn": "কোন প্ল্যাটফর্ম, অ্যাপ, ইমেইল বা ওয়েবসাইট প্রভাবিত হয়েছে?",
            "ta": "எந்த தளம், செயலி, மின்னஞ்சல் அல்லது இணையதளம் பாதிக்கப்பட்டுள்ளது?",
            "te": "ఏ ప్లాట్‌ఫారమ్, యాప్, ఇమెయిల్ లేదా వెబ్‌సైట్ ప్రభావితమైంది?",
            "kn": "ಯಾವ ವೇದಿಕೆ, ಆ್ಯಪ್, ಇಮೇಲ್ ಅಥವಾ ವೆಬ್‌ಸೈಟ್ ಪ್ರಭಾವಿತವಾಗಿದೆ?",
            "ml": "ഏത് പ്ലാറ്റ്‌ഫോം, ആപ്പ്, ഇമെയിൽ അല്ലെങ്കിൽ വെബ്‌സൈറ്റാണ് ബാധിക്കപ്പെട്ടത്?",
            "pa": "ਕਿਹੜਾ ਪਲੇਟਫਾਰਮ, ਐਪ, ਈਮੇਲ ਜਾਂ ਵੈੱਬਸਾਈਟ ਪ੍ਰਭਾਵਿਤ ਹੋਈ ਹੈ?",
        },
    ),
    # ---- Location (mandatory for physical Women Safety / non-online Child Safety; optional for digital-only) ----
    FieldSpec(
        key="incident_location",
        label="Incident Location / City / Area",
        data_type="string",
        description="City, locality, or workplace/school location where physical or safety events occurred.",
        mandatory=True,
        category_scope=("WOMEN_SAFETY", "CHILD_SAFETY"),
        conditional_rule="optional_for_online_only",
        prompts={
            "en": "In which city or area did this occur?",
            "hi": "यह घटना किस शहर या क्षेत्र में हुई?",
            "mr": "ही घटना कोणत्या शहर किंवा परिसरात घडली?",
            "gu": "આ ઘટના કયા શહેર કે વિસ્તारમાં બની?",
        },
    ),
)

_REGISTRY_BY_KEY: dict[str, FieldSpec] = {f.key: f for f in CATEGORY_FIELD_REGISTRY}


def _has_value(val: Any) -> bool:
    if val is None:
        return False
    s = str(val).strip()
    return bool(s) and s.upper() != "NULL"


def get_fields_for_category(primary_category: PrimaryCategory) -> list[FieldSpec]:
    """Return applicable common + category-specific FieldSpecs for a primary category."""
    return [
        spec
        for spec in CATEGORY_FIELD_REGISTRY
        if spec.category_scope is None or primary_category in spec.category_scope
    ]


def validate_category_completeness(
    *,
    primary_category: PrimaryCategory | None,
    fields_dict: dict[str, Any],
    asked_or_closed_fields: set[str] | list[str] | None = None,
    language: str = "English",
    intake_mode: str = "FREEFORM",
) -> dict[str, Any]:
    """Deterministically evaluate mandatory/recommended fields for the classified category."""
    closed = set(asked_or_closed_fields or ())

    if primary_category is None:
        return {
            "ready_for_review": False,
            "missing_mandatory_fields": ["incident_clarification"],
            "missing_recommended_fields": [],
            "next_question_field": None,
            "next_question_prompt": None,
            "evidence_recommendations": [],
        }

    specs = get_fields_for_category(primary_category)
    missing_mandatory: list[str] = []
    missing_recommended: list[str] = []

    for spec in specs:
        key = spec.key
        # Alias handling so equivalent extracted keys satisfy the requirement
        populated = _has_value(fields_dict.get(key))
        if key == "payment_platform" and not populated:
            populated = _has_value(fields_dict.get("platform_name")) or _has_value(
                fields_dict.get("affected_account_or_service")
            )
        if key == "platform_name" and not populated:
            populated = _has_value(fields_dict.get("affected_account_or_service")) or _has_value(
                fields_dict.get("payment_platform")
            )
        if key == "incident_location" and not populated:
            populated = _has_value(fields_dict.get("city")) or _has_value(fields_dict.get("state"))
        if key == "child_context_setting" and not populated:
            # If platform_name or physical incident_location is already populated for child safety, context is known
            populated = _has_value(fields_dict.get("platform_name")) or _has_value(
                fields_dict.get("incident_location")
            )

        # Conditional dependencies
        if key == "incident_location" and primary_category == "CHILD_SAFETY":
            setting = str(fields_dict.get("child_context_setting") or "").lower()
            if "online" in setting or _has_value(fields_dict.get("platform_name")):
                # Online-only child safety does not force a street address
                if not populated:
                    missing_recommended.append(key)
                continue

        if key == "transaction_or_ref_id":
            if primary_category != "ONLINE_FRAUD" and not _has_value(fields_dict.get("financial_loss_amount")):
                # Never request UTR when no financial loss exists
                continue

        if populated or key in closed:
            continue

        if spec.mandatory:
            missing_mandatory.append(key)
        else:
            missing_recommended.append(key)

    # Next question selection: ask at most ONE highest-priority unasked missing mandatory field;
    # in GUIDED mode, also consider up to 1 key recommended field if mandatory is satisfied and nothing else asked
    next_key: str | None = missing_mandatory[0] if missing_mandatory else None
    if next_key is None and str(intake_mode).upper() == "GUIDED" and missing_recommended:
        if "transaction_or_ref_id" in missing_recommended and primary_category == "ONLINE_FRAUD":
            next_key = "transaction_or_ref_id"
        elif "reporter_relationship" in missing_recommended and primary_category in ("WOMEN_SAFETY", "CHILD_SAFETY"):
            next_key = "reporter_relationship"

    next_prompt = _REGISTRY_BY_KEY[next_key].prompt_for(language) if next_key and next_key in _REGISTRY_BY_KEY else None

    return {
        "ready_for_review": len(missing_mandatory) == 0,
        "missing_mandatory_fields": missing_mandatory,
        "missing_recommended_fields": missing_recommended,
        "next_question_field": next_key,
        "next_question_prompt": next_prompt,
        "evidence_recommendations": EVIDENCE_RECOMMENDATIONS.get(primary_category, []),
    }


def build_category_details_objects(
    *,
    primary_category: PrimaryCategory | None,
    secondary_categories: list[PrimaryCategory],
    fields_dict: dict[str, Any],
) -> dict[str, Any]:
    """Construct canonical category-specific detail objects ONLY for relevant classifications."""
    active_cats = set(secondary_categories or ())
    if primary_category:
        active_cats.add(primary_category)

    details: dict[str, Any] = {
        "cybercrime_details": None,
        "financial_fraud_details": None,
        "women_safety_details": None,
        "child_safety_details": None,
    }

    if "CYBERCRIME" in active_cats:
        details["cybercrime_details"] = {
            "affected_platform": fields_dict.get("platform_name") or fields_dict.get("affected_account_or_service"),
            "account_handle_or_url": fields_dict.get("impersonated_handle"),
            "incident_date": fields_dict.get("incident_date"),
            "incident_time": fields_dict.get("incident_time"),
            "is_ongoing": fields_dict.get("is_ongoing"),
            "suspect_identifiers": fields_dict.get("involved_entities"),
            "prior_action_taken": fields_dict.get("prior_action_taken"),
        }

    if "ONLINE_FRAUD" in active_cats:
        details["financial_fraud_details"] = {
            "financial_loss_amount": fields_dict.get("financial_loss_amount"),
            "currency": fields_dict.get("financial_currency") or "INR",
            "payment_app_or_bank": fields_dict.get("payment_platform") or fields_dict.get("platform_name"),
            "transaction_or_utr_id": fields_dict.get("transaction_or_ref_id"),
            "incident_date": fields_dict.get("incident_date"),
            "incident_time": fields_dict.get("incident_time"),
            "prior_reporting": fields_dict.get("prior_action_taken"),
        }

    if "WOMEN_SAFETY" in active_cats:
        details["women_safety_details"] = {
            "is_currently_safe": fields_dict.get("is_currently_safe"),
            "reporter_relationship": fields_dict.get("reporter_relationship"),
            "incident_location": fields_dict.get("incident_location"),
            "is_ongoing": fields_dict.get("is_ongoing"),
            "suspect_or_respondent": fields_dict.get("involved_entities"),
            "prior_reporting": fields_dict.get("prior_action_taken"),
        }

    if "CHILD_SAFETY" in active_cats:
        details["child_safety_details"] = {
            "is_child_safe": fields_dict.get("is_child_safe"),
            "context_setting": fields_dict.get("child_context_setting"),
            "reporter_relationship": fields_dict.get("reporter_relationship"),
            "affected_platform": fields_dict.get("platform_name"),
            "incident_location": fields_dict.get("incident_location"),
            "prior_reporting": fields_dict.get("prior_action_taken"),
        }

    return details
