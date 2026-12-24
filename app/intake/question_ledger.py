"""Persistent One-Time Follow-Up Question Engine enforced independently by FastAPI."""

from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.classification.taxonomy_loader import TaxonomyBundle
from app.db.models import IntakeQuestionLedgerRecord
from app.notifications.i18n import resolve_language

# Identity fields come ONLY from authenticated CitizenProfileRecord. Never ask them.
NEVER_ASK_FIELDS: frozenset[str] = frozenset(
    {
        "citizen_id",
        "citizen_name",
        "full_name",
        "citizen_email",
        "email",
        "email_verified",
    }
)

# Forbidden sensitive secrets (OTP, PIN, CVV, password)
_FORBIDDEN_QUESTION_TERMS = ("otp", "upi pin", "cvv", "password", "atm pin", "netbanking password")

_DONT_KNOW_PHRASES = (
    "i don't know",
    "i dont know",
    "don't know",
    "dont know",
    "not sure",
    "no idea",
    "unknown",
    "can't remember",
    "cannot remember",
    "don't remember",
    "not known",
    "पता नहीं",
    "माहित नाही",
)

_DECLINED_PHRASES = (
    "prefer not to share",
    "prefer not to say",
    "don't want to share",
    "skip",
    "decline",
    "rather not say",
)

_COMMON_ORDERED_FIELDS: tuple[str, ...] = (
    "complaint_narrative",
    "incident_date",
    "incident_time",
    "incident_location",
)

_CATEGORY_SPECIFIC_FIELDS: dict[str, tuple[str, ...]] = {
    "ONLINE_FINANCIAL_FRAUD": (
        "payment_platform",
        "financial_loss_amount",
        "transaction_or_ref_id",
    ),
    "IDENTITY_THEFT_IMPERSONATION": (
        "platform_name",
        "impersonated_handle",
    ),
    "CYBERSECURITY_ACCOUNT_ATTACKS": (
        "affected_account_or_service",
    ),
    "ONLINE_HARASSMENT_SOCIAL_MEDIA": (
        "platform_name",
    ),
}

_FALLBACK_PROMPTS: dict[str, dict[str, str]] = {
    "complaint_narrative": {
        "en": "Could you describe what happened in your own words?",
        "hi": "कृपया अपने शब्दों में बताएं कि क्या हुआ?",
        "mr": "कृपया तुमच्या शब्दांत सांगा की नेमके काय घडले?",
    },
    "incident_date": {
        "en": "On which date did this incident happen (or when did you first notice it)?",
        "hi": "यह घटना किस तारीख को हुई (या आपने इसे पहली बार कब देखा)?",
        "mr": "ही घटना कोणत्या तारखेला घडली (किंवा तुम्हाला ती पहिल्यांदा कधी लक्षात आली)?",
    },
    "incident_time": {
        "en": "Could you share the approximate time of the incident, if known?",
        "hi": "यदि ज्ञात हो, तो क्या आप घटना का अनुमानित समय बता सकते हैं?",
        "mr": "माहित असल्यास, घटनेची अंदाजे वेळ सांगू शकाल का?",
    },
    "incident_location": {
        "en": "Could you share the city or area where you were when this happened, if known?",
        "hi": "यदि ज्ञात हो, तो क्या आप वह शहर या क्षेत्र बता सकते हैं जहाँ यह घटना हुई?",
        "mr": "माहित असल्यास, ही घटना घडली तेव्हा तुम्ही कोणत्या शहरात किंवा परिसरात होता?",
    },
    "payment_platform": {
        "en": "Could you share the bank name, UPI app, or wallet involved, if known?",
        "hi": "यदि ज्ञात हो, तो क्या आप संबंधित बैंक, UPI ऐप या वॉलेट का नाम बता सकते हैं?",
        "mr": "माहित असल्यास, संबंधित बँक, UPI अ‍ॅप किंवा वॉलेटचे नाव सांगू शकाल का?",
    },
    "financial_loss_amount": {
        "en": "What approximate financial amount was involved?",
        "hi": "इसमें लगभग कितनी धनराशि शामिल थी?",
        "mr": "यामध्ये अंदाजे किती रक्कम गुंतलेली होती?",
    },
    "transaction_or_ref_id": {
        "en": "Do you have a transaction reference or UTR number, if available?",
        "hi": "यदि उपलब्ध हो, तो क्या आपके पास ट्रांज़ैक्शन रेफरेंस या UTR नंबर है?",
        "mr": "उपलब्ध असल्यास, तुमच्याकडे व्यवहार संदर्भ किंवा UTR क्रमांक आहे का?",
    },
    "platform_name": {
        "en": "Which online platform or app was involved?",
        "hi": "इसमें कौन सा ऑनलाइन प्लेटफॉर्म या ऐप शामिल था?",
        "mr": "यामध्ये कोणते ऑनलाइन प्लॅटफॉर्म किंवा अ‍ॅप समाविष्ट होते?",
    },
    "impersonated_handle": {
        "en": "Can you share the fake profile username or link, if known?",
        "hi": "यदि ज्ञात हो, तो क्या आप नकली प्रोफ़ाइल का यूज़रनेम या लिंक साझा कर सकते हैं?",
        "mr": "माहित असल्यास, बनावट प्रोफाइलचे नाव किंवा लिंक शेअर करू शकाल का?",
    },
    "affected_account_or_service": {
        "en": "Which account or online service was affected?",
        "hi": "कौन सा खाता या ऑनलाइन सेवा प्रभावित हुई?",
        "mr": "कोणते खाते किंवा ऑनलाइन सेवा प्रभावित झाली?",
    },
}


def compute_applicable_fields(
    group_id: str | None,
    taxonomy_bundle: TaxonomyBundle | None = None,
) -> list[str]:
    """Return ordered applicable field keys for the draft without inventing taxonomy rules."""
    fields = list(_COMMON_ORDERED_FIELDS)
    if group_id and group_id in _CATEGORY_SPECIFIC_FIELDS:
        for key in _CATEGORY_SPECIFIC_FIELDS[group_id]:
            if key not in fields:
                fields.append(key)
    if taxonomy_bundle and taxonomy_bundle.dashboard_requirements and group_id:
        group_reqs = (
            taxonomy_bundle.dashboard_requirements.get("groups", {})
            .get(group_id, {})
            .get("required_fields", [])
        )
        for key in group_reqs:
            if isinstance(key, str) and key not in NEVER_ASK_FIELDS and key not in fields:
                fields.append(key)
    return fields


def is_field_populated(value: str | None) -> bool:
    if value is None:
        return False
    cleaned = value.strip()
    if not cleaned:
        return False
    return True


def _is_dont_know_reply(text: str) -> bool:
    low = text.strip().lower()
    return any(phrase in low for phrase in _DONT_KNOW_PHRASES)


def _is_declined_reply(text: str) -> bool:
    low = text.strip().lower()
    return any(phrase in low for phrase in _DECLINED_PHRASES)


def _question_is_safe(question_text: str | None) -> bool:
    if not question_text or not question_text.strip():
        return False
    low = question_text.lower()
    if any(term in low for term in _FORBIDDEN_QUESTION_TERMS):
        return False
    if "your name" in low or "your email" in low or "gmail address" in low:
        return False
    return True


class OneTimeQuestionEngine:
    """Backend-enforced persistent one-time question ledger per intake draft."""

    async def load_ledger(
        self,
        session: AsyncSession,
        *,
        draft_id: str,
    ) -> dict[str, IntakeQuestionLedgerRecord]:
        stmt = select(IntakeQuestionLedgerRecord).where(
            IntakeQuestionLedgerRecord.draft_id == draft_id
        )
        rows = (await session.execute(stmt)).scalars().all()
        return {row.field_key: row for row in rows}

    async def ensure_ledger_entries(
        self,
        session: AsyncSession,
        *,
        draft_id: str,
        conversation_id: str,
        applicable_fields: list[str],
    ) -> dict[str, IntakeQuestionLedgerRecord]:
        ledger = await self.load_ledger(session, draft_id=draft_id)
        for key in applicable_fields:
            if key in NEVER_ASK_FIELDS:
                continue
            if key not in ledger:
                rec = IntakeQuestionLedgerRecord(
                    draft_id=draft_id,
                    conversation_id=conversation_id,
                    field_key=key,
                    question_status="NOT_ASKED",
                    asked_count=0,
                    answer_received=False,
                    answer_status="PENDING",
                )
                session.add(rec)
                ledger[key] = rec
        await session.flush()
        return ledger

    async def record_reply_to_active_question(
        self,
        session: AsyncSession,
        *,
        draft_id: str,
        active_question_key: str | None,
        citizen_text: str,
        fields_dict: dict[str, str | None],
    ) -> None:
        """Close out the active asked question so it is NEVER re-asked."""
        if not active_question_key or active_question_key in NEVER_ASK_FIELDS:
            return
        ledger = await self.load_ledger(session, draft_id=draft_id)
        entry = ledger.get(active_question_key)
        if entry is None:
            return

        if _is_dont_know_reply(citizen_text):
            entry.question_status = "CITIZEN_DOES_NOT_KNOW"
            entry.answer_received = True
            entry.answer_status = "UNKNOWN"
            fields_dict[active_question_key] = "UNKNOWN"
        elif _is_declined_reply(citizen_text):
            entry.question_status = "CITIZEN_DECLINED"
            entry.answer_received = True
            entry.answer_status = "DECLINED"
            fields_dict[active_question_key] = "DECLINED"
        elif is_field_populated(fields_dict.get(active_question_key)):
            val = str(fields_dict.get(active_question_key)).strip().upper()
            if val == "UNKNOWN":
                entry.question_status = "CITIZEN_DOES_NOT_KNOW"
                entry.answer_status = "UNKNOWN"
            elif val == "DECLINED":
                entry.question_status = "CITIZEN_DECLINED"
                entry.answer_status = "DECLINED"
            else:
                entry.question_status = "ANSWERED"
                entry.answer_status = "POPULATED"
            entry.answer_received = True
        else:
            # Citizen ignored or gave an ambiguous response; never repeat the same question.
            entry.question_status = "AMBIGUOUS"
            entry.answer_received = False
            entry.answer_status = "AMBIGUOUS"
        await session.flush()

    async def sync_populated_fields(
        self,
        session: AsyncSession,
        *,
        draft_id: str,
        fields_dict: dict[str, str | None],
    ) -> None:
        """Mark already-extracted fields as ANSWERED so they are never queried."""
        ledger = await self.load_ledger(session, draft_id=draft_id)
        for key, entry in ledger.items():
            val = fields_dict.get(key)
            if is_field_populated(val):
                upper_val = str(val).strip().upper()
                if upper_val == "UNKNOWN":
                    entry.question_status = "CITIZEN_DOES_NOT_KNOW"
                    entry.answer_status = "UNKNOWN"
                elif upper_val == "DECLINED":
                    entry.question_status = "CITIZEN_DECLINED"
                    entry.answer_status = "DECLINED"
                elif entry.question_status in {"NOT_ASKED", "ASKED", "AMBIGUOUS"}:
                    entry.question_status = "ANSWERED"
                    entry.answer_status = "POPULATED"
                entry.answer_received = True
        await session.flush()

    async def select_and_mark_next_question(
        self,
        session: AsyncSession,
        *,
        draft_id: str,
        applicable_fields: list[str],
        fields_dict: dict[str, str | None],
        language: str,
        llm_proposed_field: str | None = None,
        llm_proposed_question: str | None = None,
    ) -> tuple[str | None, str | None]:
        """Select at most ONE unasked field, mark it ASKED in DB, and return (field_key, question_text)."""
        ledger = await self.load_ledger(session, draft_id=draft_id)
        lang_code = resolve_language(language).code

        def _is_eligible(field_key: str) -> bool:
            if field_key in NEVER_ASK_FIELDS:
                return False
            if is_field_populated(fields_dict.get(field_key)):
                return False
            entry = ledger.get(field_key)
            if entry is None:
                return True
            return entry.asked_count == 0 and entry.question_status == "NOT_ASKED"

        chosen_field: str | None = None
        if llm_proposed_field and llm_proposed_field in applicable_fields and _is_eligible(llm_proposed_field):
            chosen_field = llm_proposed_field
        else:
            for key in applicable_fields:
                if _is_eligible(key):
                    chosen_field = key
                    break

        if chosen_field is None:
            return None, None

        if chosen_field == llm_proposed_field and _question_is_safe(llm_proposed_question):
            question_text = str(llm_proposed_question).strip()
        else:
            prompt_map = _FALLBACK_PROMPTS.get(chosen_field, {})
            question_text = (
                prompt_map.get(lang_code)
                or prompt_map.get("en")
                or f"Could you provide details for {chosen_field.replace('_', ' ')}, if known?"
            )

        entry = ledger[chosen_field]
        entry.question_status = "ASKED"
        entry.asked_count = int(entry.asked_count or 0) + 1
        entry.asked_at = datetime.now(timezone.utc)
        entry.answer_received = False
        entry.answer_status = "PENDING"
        entry.last_question_text = question_text
        await session.flush()

        return chosen_field, question_text
