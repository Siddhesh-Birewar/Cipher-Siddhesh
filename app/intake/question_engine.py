"""Configuration-driven Dynamic Question Engine for CIPHER intake."""

from dataclasses import dataclass

from app.classification.taxonomy_loader import TaxonomyBundle
from app.notifications.i18n import resolve_language


@dataclass(frozen=True, slots=True)
class QuestionSpec:
    field_key: str
    required: bool
    prompts: dict[str, str]

    def prompt_for(self, lang_code_or_name: str) -> str:
        code = resolve_language(lang_code_or_name).code
        return self.prompts.get(code) or self.prompts["en"]


# Fallback question specifications used ONLY when DASHBOARD_DATA_REQUIREMENTS.json is missing.
_COMMON_INCIDENT_QUESTIONS: tuple[QuestionSpec, ...] = (
    QuestionSpec(
        field_key="incident_datetime",
        required=True,
        prompts={
            "en": "Approximately when did this incident occur (date and time)?",
            "hi": "यह घटना लगभग कब हुई (तारीख और समय)?",
            "mr": "ही घटना अंदाजे कधी घडली (तारीख आणि वेळ)?",
        },
    ),
    QuestionSpec(
        field_key="incident_location",
        required=True,
        prompts={
            "en": "Where did this happen (city, area, or state)?",
            "hi": "यह घटना कहाँ हुई (शहर, क्षेत्र या राज्य)?",
            "mr": "ही घटना कोठे घडली (शहर, परिसर किंवा राज्य)?",
        },
    ),
    QuestionSpec(
        field_key="is_ongoing",
        required=False,
        prompts={
            "en": "Is this issue still continuing or do you need urgent safety assistance?",
            "hi": "क्या यह समस्या अभी भी जारी है या आपको तत्काल सहायता की आवश्यकता है?",
            "mr": "ही समस्या अजूनही सुरू आहे का किंवा तुम्हाला तातडीच्या मदतीची गरज आहे का?",
        },
    ),
)

_GROUP_QUESTIONS: dict[str, tuple[QuestionSpec, ...]] = {
    "ONLINE_FINANCIAL_FRAUD": (
        QuestionSpec(
            field_key="payment_platform",
            required=True,
            prompts={
                "en": "Which payment app, bank, or wallet was involved? (Please do NOT share your UPI PIN, OTP, CVV, or password.)",
                "hi": "इसमें कौन सा पेमेंट ऐप, बैंक या वॉलेट शामिल था? (कृपया UPI PIN, OTP, CVV या पासवर्ड साझा न करें।)",
                "mr": "यामध्ये कोणते पेमेंट अ‍ॅप, बँक किंवा वॉलेट वापरले गेले? (कृपया UPI PIN, OTP, CVV किंवा पासवर्ड शेअर करू नका.)",
            },
        ),
        QuestionSpec(
            field_key="financial_loss_amount",
            required=True,
            prompts={
                "en": "What approximate financial amount was involved?",
                "hi": "इसमें लगभग कितनी धनराशि शामिल थी?",
                "mr": "यामध्ये अंदाजे किती रक्कम गुंतलेली होती?",
            },
        ),
        QuestionSpec(
            field_key="transaction_reference",
            required=False,
            prompts={
                "en": "Do you have a transaction reference / UTR number? (You can tap Skip if you don't know, or upload a screenshot next.)",
                "hi": "क्या आपके पास ट्रांज़ैक्शन रेफरेंस / UTR नंबर है? (पता न हो तो छोड़ें।)",
                "mr": "तुमच्याकडे व्यवहार संदर्भ / UTR क्रमांक आहे का? (माहित नसल्यास वगळा.)",
            },
        ),
    ),
    "IDENTITY_THEFT_IMPERSONATION": (
        QuestionSpec(
            field_key="platform_name",
            required=True,
            prompts={
                "en": "Which platform or service was used for the impersonation (e.g., Instagram, Facebook, WhatsApp)?",
                "hi": "पहचान के दुरुपयोग के लिए किस प्लेटफॉर्म या सेवा का उपयोग किया गया?",
                "mr": "तोतयागिरीसाठी कोणते प्लॅटफॉर्म किंवा सेवा वापरली गेली?",
            },
        ),
        QuestionSpec(
            field_key="impersonated_handle",
            required=False,
            prompts={
                "en": "Can you share the fake profile username or public link, if available?",
                "hi": "यदि उपलब्ध हो, तो क्या आप नकली प्रोफ़ाइल का यूज़रनेम या लिंक साझा कर सकते हैं?",
                "mr": "उपलब्ध असल्यास बनावट प्रोफाइलचे नाव किंवा लिंक शेअर करू शकता का?",
            },
        ),
    ),
    "CYBERSECURITY_ACCOUNT_ATTACKS": (
        QuestionSpec(
            field_key="affected_account",
            required=True,
            prompts={
                "en": "Which account, device, or system was affected? (Never share passwords or reset codes.)",
                "hi": "कौन सा खाता, डिवाइस या सिस्टम प्रभावित हुआ? (पासवर्ड या रीसेट कोड कभी साझा न करें।)",
                "mr": "कोणते खाते, डिव्हाइस किंवा प्रणाली प्रभावित झाली? (पासवर्ड किंवा रीसेट कोड कधीही शेअर करू नका.)",
            },
        ),
        QuestionSpec(
            field_key="access_status",
            required=False,
            prompts={
                "en": "Can you still access the account, and did you notice any unauthorized activity?",
                "hi": "क्या आप अभी भी खाते तक पहुँच पा रहे हैं, और क्या कोई अनधिकृत गतिविधि दिखी?",
                "mr": "तुम्हाला अजूनही खात्यात प्रवेश मिळतो का आणि काही अनधिकृत हालचाल दिसली का?",
            },
        ),
    ),
    "ONLINE_HARASSMENT_SOCIAL_MEDIA": (
        QuestionSpec(
            field_key="platform_name",
            required=True,
            prompts={
                "en": "Which social media platform or messaging app was involved?",
                "hi": "इसमें कौन सा सोशल मीडिया प्लेटफॉर्म या मैसेजिंग ऐप शामिल था?",
                "mr": "यामध्ये कोणते सोशल मीडिया प्लॅटफॉर्म किंवा मेसेजिंग अ‍ॅप वापरले गेले?",
            },
        ),
        QuestionSpec(
            field_key="harassment_impact",
            required=False,
            prompts={
                "en": "How has this affected you, and is the activity still ongoing?",
                "hi": "इसका आप पर क्या प्रभाव पड़ा है, और क्या यह गतिविधि अभी भी जारी है?",
                "mr": "याचा तुमच्यावर काय परिणाम झाला आहे आणि हा प्रकार अजूनही सुरू आहे का?",
            },
        ),
    ),
}


class DynamicQuestionEngine:
    """Selects the next single unanswered question based on classification & config."""

    def __init__(self, taxonomy_bundle: TaxonomyBundle | None = None) -> None:
        self._bundle = taxonomy_bundle

    def get_question_sequence(self, group_id: str | None, *, restricted: bool = False) -> list[QuestionSpec]:
        if restricted:
            # Minimize sensitive details for restricted cases; collect only basic context.
            return [
                _COMMON_INCIDENT_QUESTIONS[0],
                _COMMON_INCIDENT_QUESTIONS[1],
                _COMMON_INCIDENT_QUESTIONS[2],
            ]

        # If DASHBOARD_DATA_REQUIREMENTS.json is present, honor its configured fields first.
        if self._bundle and self._bundle.dashboard_requirements and group_id:
            group_cfg = self._bundle.dashboard_requirements.get("groups", {}).get(group_id)
            if isinstance(group_cfg, dict) and isinstance(group_cfg.get("fields"), list):
                configured: list[QuestionSpec] = []
                for field_item in group_cfg["fields"]:
                    key = str(field_item.get("key", "")).strip()
                    prompt = str(field_item.get("prompt", "")).strip()
                    req = bool(field_item.get("required", False))
                    if key and prompt:
                        configured.append(QuestionSpec(key, req, {"en": prompt}))
                if configured:
                    return list(_COMMON_INCIDENT_QUESTIONS) + configured

        specific = list(_GROUP_QUESTIONS.get(group_id or "", ()))
        return list(_COMMON_INCIDENT_QUESTIONS) + specific

    def next_question(
        self,
        *,
        group_id: str | None,
        collected_fields: dict[str, str],
        skipped_fields: set[str],
        restricted: bool = False,
    ) -> QuestionSpec | None:
        for spec in self.get_question_sequence(group_id, restricted=restricted):
            if spec.field_key in collected_fields or spec.field_key in skipped_fields:
                continue
            return spec
        return None
