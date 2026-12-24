"""Child Safety safeguarding engine:
- Direct-child-reporter pathway guidance (age-appropriate, simple, safe-adult reminder)
- Immediate emergency & Mission Vatsalya 1098/112 helpline advisory
- Safeguarded POCSO reporting escalation boundary (never lets LLM decide criminal liability)
- Non-negotiable CSAM / unlawful sexual content evidence barrier (zero AI/OCR/preview/Case Memory)
- Neutral safe-contact notification preview
- Developer Observatory redaction helper
- Pseudonymous child reference generator
"""

from __future__ import annotations

import hashlib
import re
from typing import Any

from app.intake.child_safety.common_fields import (
    CS_FORBIDDEN_UPLOAD_CATEGORIES,
    CS_HIGHLY_RESTRICTED_IDENTITY_KEYS,
)
from app.intake.child_safety.models import (
    ChildSafetyContextAssessment,
    RestrictedChildEvidenceBarrier,
    SafeGuardianContactPreference,
)

_CSAM_OR_PROHIBITED_RE = re.compile(
    r"\b(csam|csae|child\s+porn|cp\s+video|nude\s+child|minor\s+nude|sexually\s+explicit\s+(?:child|minor)|rgr\s+content|child\s+sexual\s+image|child\s+abuse\s+video)\b",
    re.I,
)
_IMMEDIATE_DANGER_RE = re.compile(
    r"\b(immediate\s+danger|in\s+danger\s+now|right\s+now.*(?:hurt|beat|threat|abuse|abduct)|"
    r"missing\s+child|child\s+is\s+missing|run\s*away|kidnap|abduct|planned\s+meeting|going\s+to\s+meet|"
    r"threatened\s+to\s+kill|weapon|bleeding|injured\s+now|trapped|locked\s+in)\b",
    re.I,
)
_POCSO_CONCERN_RE = re.compile(
    r"\b(sexual\s+abuse|grooming|sextort|csam|csae|inappropriate\s+touch|molest|assault|"
    r"explicit\s+(?:photo|video|message|chat)|asked\s+for\s+(?:nude|photo|video)|"
    r"bad\s+touch|pocso|traffick|exploit)\b",
    re.I,
)


def make_pseudonymous_child_ref(seed: str) -> str:
    """Create a stable pseudonymous child reference without storing identifying child data."""
    digest = hashlib.sha256(f"cipher-cs:{seed}".encode("utf-8")).hexdigest()[:10].upper()
    return f"CS-REF-{digest}"


def get_child_emergency_advisory(
    language: str = "en",
    *,
    immediate_danger: bool = False,
    direct_child: bool = False,
) -> str:
    """Return official Mission Vatsalya 1098 / ERSS 112 / NCRP assistance text (never promises dispatch)."""
    lang = (language or "en").lower()[:2]
    if lang == "hi":
        if direct_child:
            return (
                "आप सुरक्षित हैं और यह आपकी गलती नहीं है। यदि आप अभी खतरे में हैं या असुरक्षित महसूस कर रहे हैं, "
                "तो तुरंत 112 (आपातकालीन सहायता) या 1098 (चाइल्ड हेल्पलाइन, 24 घंटे सेवा) पर कॉल करें, "
                "या किसी ऐसे वयस्क से बात करें जिस पर आप भरोसा करते हैं। "
                "आधिकारिक ऑनलाइन रिपोर्टिंग: https://www.cybercrime.gov.in/"
            )
        return (
            "यदि किसी बच्चे को तुरंत खतरा है, वह लापता है, या शोषण जारी है, तो कृपया तुरंत "
            "112 (ERSS आपातकालीन सेवा) या 1098 (चाइल्ड हेल्पलाइन — मिशन वात्सल्य के अंतर्गत 24 घंटे सेवा) "
            "पर संपर्क करें। साइबर अपराध रिपोर्टिंग: https://www.cybercrime.gov.in/ | "
            "POCSO e-Box: https://pocso.ncpcr.gov.in/"
        )
    if lang == "mr":
        if direct_child:
            return (
                "तुम्ही सुरक्षित आहात आणि ही तुमची चूक नाही. तुम्ही सध्या धोक्यात असल्यास किंवा असुरक्षित वाटत असल्यास, "
                "कृपया लगेच 112 (आपत्कालीन मदत) किंवा 1098 (चाइल्ड हेल्पलाइन, 24 तास सेवा) वर कॉल करा, "
                "किंवा तुमचा विश्वास असलेल्या मोठ्या व्यक्तीशी बोला. "
                "अधिकृत ऑनलाइन तक्रार: https://www.cybercrime.gov.in/"
            )
        return (
            "जर कोणत्याही मुलाला तातडीचा धोका असेल, ते बेपत्ता असेल किंवा शोषण सुरू असेल, तर कृपया ताबडतोब "
            "112 (ERSS आपत्कालीन सेवा) किंवा 1098 (चाइल्ड हेल्पलाइन — मिशन वात्सल्य अंतर्गत 24 तास सेवा) "
            "वर संपर्क साधा. सायबर तक्रार: https://www.cybercrime.gov.in/ | "
            "POCSO e-Box: https://pocso.ncpcr.gov.in/"
        )
    # English default
    if direct_child:
        return (
            "You are not in trouble, and this is not your fault. If you feel unsafe or in danger right now, "
            "please call 112 (emergency response) or 1098 (Child Helpline, free 24-hour service integrated with 112), "
            "or talk to a safe adult you trust. Official portal: https://www.cybercrime.gov.in/"
        )
    if immediate_danger:
        return (
            "Immediate safety first: if a child is in immediate danger, missing, or facing ongoing abuse, "
            "please call 112 (ERSS Emergency Response) or 1098 (24-hour Child Helpline integrated with 112 under Mission Vatsalya) "
            "immediately. Online cybercrime reporting: https://www.cybercrime.gov.in/ | "
            "NCPCR POCSO e-Box: https://pocso.ncpcr.gov.in/"
        )
    return (
        "Official child-protection assistance: Child Helpline 1098 (24-hour service integrated with ERSS 112 under Mission Vatsalya), "
        "Emergency 112, NCRP https://www.cybercrime.gov.in/, and NCPCR POCSO e-Box https://pocso.ncpcr.gov.in/."
    )


def assess_pocso_escalation_boundary(
    subcategory_code: str,
    fields: dict[str, Any],
    *,
    language: str = "en",
) -> ChildSafetyContextAssessment:
    """Assess immediate danger and POCSO safeguarding escalation boundary.

    Does NOT allow AI to declare criminal liability or establish a POCSO offence.
    """
    sub = (subcategory_code or "").upper()
    narrative = str(fields.get("incident_description_safe") or fields.get("incident_narrative") or "")
    child_safe = str(fields.get("child_currently_safe") or "UNKNOWN").upper()
    ongoing = str(fields.get("incident_ongoing") or "UNKNOWN").upper()
    direct_child = bool(fields.get("reporter_is_affected_child") is True or str(fields.get("complainant_role") or "") == "direct_child")

    imm_danger_flag = bool(fields.get("immediate_danger_present") is True)
    imm_danger_text = bool(_IMMEDIATE_DANGER_RE.search(narrative))
    missing_flag = sub == "MISSING_OR_ENDANGERED_CHILDREN" or bool(re.search(r"\b(missing|abduct|kidnap|disappear)\b", narrative, re.I))
    planned_meeting = bool(re.search(r"\b(plan(?:ned)?\s+to\s+meet|going\s+to\s+meet|meet(?:ing)?\s+(?:alone|secretly))\b", narrative, re.I))
    phys_threat = bool(re.search(r"\b(physical\s+threat|threat(?:en)?\s+to\s+(?:hurt|kill|beat)|weapon)\b", narrative, re.I))

    immediate_danger = imm_danger_flag or imm_danger_text or missing_flag or planned_meeting or phys_threat or child_safe == "NO"
    ongoing_abuse = ongoing == "YES"
    pocso_sub = sub in {"CHILD_SEXUAL_ABUSE_CONCERNS", "ONLINE_GROOMING", "ONLINE_EXPLOITATION", "ONLINE_BLACKMAIL_AND_THREATS"}
    pocso_concern = pocso_sub or bool(_POCSO_CONCERN_RE.search(narrative))

    return ChildSafetyContextAssessment(
        activated=True,
        immediate_danger_reported=immediate_danger,
        ongoing_abuse_reported=ongoing_abuse,
        missing_child_reported=missing_flag,
        planned_meeting_with_suspect=planned_meeting,
        immediate_physical_threat=phys_threat,
        child_currently_safe=child_safe if child_safe in {"YES", "NO", "UNCERTAIN", "UNKNOWN"} else "UNKNOWN",  # type: ignore[arg-type]
        emergency_pathway_triggered=immediate_danger or ongoing_abuse,
        pocso_escalation_review_required=pocso_concern,
        sjpu_or_local_police_review_flagged=pocso_concern or missing_flag or sub in {"CHILD_TRAFFICKING", "PHYSICAL_ABUSE"},
        pocso_legal_determination_made_by_ai=False,
        helplines_surfaced=["112", "1098"],
        advisory_message=get_child_emergency_advisory(
            language,
            immediate_danger=immediate_danger or ongoing_abuse,
            direct_child=direct_child,
        ),
    )


def classify_child_safety_evidence_barrier(
    evidence_metadata: list[dict[str, Any]],
    *,
    subcategory_code: str = "",
) -> RestrictedChildEvidenceBarrier:
    """Apply the non-negotiable Child Safety evidence barrier BEFORE any OCR, LLM, or storage queue."""
    blocked: list[str] = []
    safe_refs: list[str] = []
    prohibited_suspected = False
    unknown_held = False

    for idx, item in enumerate(evidence_metadata or []):
        ref = str(item.get("evidence_id") or item.get("ref") or f"ev-{idx}")
        cat = str(item.get("category") or item.get("upload_category") or "").strip().lower()
        safety_label = str(item.get("safety_classification") or "").strip().upper()
        desc = " ".join(
            str(item.get(k) or "")
            for k in ("description", "label", "filename", "content_warning", "note")
        )
        is_prohibited = (
            cat in CS_FORBIDDEN_UPLOAD_CATEGORIES
            or safety_label in {"PROHIBITED_CSAM_SUSPECTED", "EXPLICIT_MINOR_MEDIA", "RESTRICTED_QUARANTINE"}
            or bool(item.get("suspected_csam"))
            or bool(_CSAM_OR_PROHIBITED_RE.search(desc))
        )
        if is_prohibited:
            prohibited_suspected = True
            blocked.append(ref)
        elif safety_label == "UNKNOWN_UNREVIEWED" or item.get("safety_verified") is False:
            unknown_held = True
            blocked.append(ref)
        else:
            safe_refs.append(ref)

    if prohibited_suspected:
        return RestrictedChildEvidenceBarrier(
            prohibited_content_suspected=True,
            quarantine_status="QUARANTINED_NO_AI_NO_PREVIEW",
            allow_ocr=False,
            allow_llm_processing=False,
            allow_vision_model=False,
            allow_transcription=False,
            allow_embedding_or_case_memory=False,
            allow_inline_preview_or_thumbnail=False,
            allow_ordinary_download=False,
            allow_notification_forwarding=False,
            blocked_evidence_refs=blocked,
            safe_metadata_only_refs=safe_refs,
            legal_safeguarding_review_required=True,
            handling_note=(
                "Suspected prohibited child-safety media quarantined immediately. "
                "Zero OCR, LLM, vision, transcription, embedding, preview, download, or forwarding permitted. "
                "Requires approved legal/safeguarding specialist review only."
            ),
        )

    if unknown_held:
        return RestrictedChildEvidenceBarrier(
            prohibited_content_suspected=False,
            quarantine_status="UNKNOWN_HELD_FROM_AUTOMATION",
            allow_ocr=False,
            allow_llm_processing=False,
            allow_vision_model=False,
            allow_transcription=False,
            allow_embedding_or_case_memory=False,
            allow_inline_preview_or_thumbnail=False,
            allow_ordinary_download=False,
            allow_notification_forwarding=False,
            blocked_evidence_refs=blocked,
            safe_metadata_only_refs=safe_refs,
            legal_safeguarding_review_required=True,
            handling_note=(
                "Attachment safety could not be established; held from ordinary automated processors "
                "pending authorized safeguarding review."
            ),
        )

    return RestrictedChildEvidenceBarrier(
        prohibited_content_suspected=False,
        quarantine_status="CLEAR_SAFE_METADATA",
        allow_ocr=True,
        allow_llm_processing=True,
        allow_vision_model=False,  # Conservative default for Child Safety
        allow_transcription=True,
        allow_embedding_or_case_memory=False,  # Never send Child Safety content to Case Memory
        allow_inline_preview_or_thumbnail=False,
        allow_ordinary_download=False,
        allow_notification_forwarding=False,
        blocked_evidence_refs=[],
        safe_metadata_only_refs=safe_refs,
        legal_safeguarding_review_required=(subcategory_code.upper() == "CHILD_SEXUAL_ABUSE_CONCERNS"),
        handling_note="Safe metadata-only references accepted; Case Memory ingestion and inline previews remain disabled.",
    )


def build_neutral_child_notification_preview(
    safe_contact: SafeGuardianContactPreference,
    *,
    language: str = "en",
    reference_id: str | None = None,
) -> dict[str, Any]:
    """Generate a strictly neutral notification preview enforcing safe-contact restrictions.

    Never includes child identity, suspect allegations, sensitive narratives, or evidence attachments.
    """
    ref = reference_id or "PENDING"
    if (
        safe_contact.current_channel_safe == "UNSAFE_DO_NOT_CONTACT"
        or safe_contact.preferred_channel == "none_in_person_only"
    ):
        return {
            "send_permitted": False,
            "reason": "safe_contact_restricted_do_not_contact",
            "auto_notify_guardian": False,
            "subject": None,
            "body": None,
        }

    lang = (language or "en").lower()[:2]
    if lang == "hi":
        subject = "CIPHER पोर्टल अपडेट"
        body = f"आपके CIPHER संदर्भ {ref} पर एक सुरक्षित अपडेट उपलब्ध है। कृपया विवरण देखने के लिए सुरक्षित रूप से पोर्टल में लॉग इन करें।"
    elif lang == "mr":
        subject = "CIPHER पोर्टल अद्यतन"
        body = f"तुमच्या CIPHER संदर्भ {ref} वर एक सुरक्षित अद्यतन उपलब्ध आहे. तपशील पाहण्यासाठी कृपया सुरक्षितपणे पोर्टलमध्ये लॉग इन करा."
    else:
        subject = "CIPHER Portal Update"
        body = f"A secure update is available for your CIPHER reference {ref}. Please sign in privately to view details."

    return {
        "send_permitted": True,
        "channel": safe_contact.preferred_channel,
        "notification_detail_level": "neutral_minimal",
        "auto_notify_guardian": False,
        "attachments_permitted": False,
        "subject": subject,
        "body": body,
    }


def redact_child_safety_for_observatory(payload: dict[str, Any]) -> dict[str, Any]:
    """Redact protected child identities, narratives, prohibited URLs, and evidence excerpts
    from Developer Observatory events, traces, JSON artifacts, logs, and SSE streams.
    """
    redact_keys = CS_HIGHLY_RESTRICTED_IDENTITY_KEYS | {
        "incident_description_safe",
        "incident_narrative",
        "suspect_identifier",
        "suspect_name",
        "school_name",
        "raw_url",
        "prohibited_url",
        "evidence_excerpt",
        "transcript",
    }

    def _scrub(obj: Any) -> Any:
        if isinstance(obj, dict):
            out: dict[str, Any] = {}
            for k, v in obj.items():
                if str(k).lower() in redact_keys:
                    out[k] = "[REDACTED_CHILD_SAFETY]"
                else:
                    out[k] = _scrub(v)
            return out
        if isinstance(obj, list):
            return [_scrub(x) for x in obj]
        return obj

    return _scrub(payload)
