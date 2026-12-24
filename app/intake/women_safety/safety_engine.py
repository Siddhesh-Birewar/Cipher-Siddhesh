"""Safety-first deterministic helpers for Women Safety intake:
- Emergency pathway guidance (112 / 181 / 1930 / NCRP)
- Child Safety safeguarding boundary (minor / CSAM indicators)
- Restricted non-consensual intimate-media quarantine boundary
- Neutral safe-contact notification previews (en / hi / mr)
"""

from __future__ import annotations

import re
from typing import Any

from app.intake.women_safety.models import (
    ChildSafetyReferralFlag,
    RestrictedEvidenceBoundary,
    SafeContactPreference,
    SafetyContextAssessment,
)

_IMMEDIATE_DANGER_RE = re.compile(
    r"\b(immediate\s+danger|right\s+now|outside\s+my\s+(house|home|door)|following\s+me\s+now|"
    r"kill\s+me|murder|acid|burn\s+me|stab|beat\s+me\s+now|kidnap|abduct|locked\s+in|"
    r"coming\s+to\s+my\s+house|threat.*life|attacking\s+me|unsafe\s+right\s+now)\b"
    r"|(तुरंत\s+खतरा|जान\s+का\s+खतरा|घर\s+के\s+बाहर|एसिड|जान\s+से\s+मार|पीछा\s+कर\s+रहा)"
    r"|(तातडीचा\s+धोका|जीवाचा\s+धोका|घराबाहेर|अॅसिड|जीवे\s+मार|पाठलाग\s+करत)",
    re.IGNORECASE,
)

_PHYSICAL_THREAT_RE = re.compile(
    r"\b(physical\s+(harm|threat|assault|attack)|hurt\s+me|weapon|knife|hit\s+me|"
    r"violence|forced\s+marriage|honor\s+threat|blackmail.*harm|stalking\s+offline)\b"
    r"|(मारपीट|शारीरिक\s+हमला|हिंसा|जबरदस्ती\s+शादी)"
    r"|(मारहाण|शारीरिक\s+हल्ला|हिंसा|जबरदस्तीने\s+लग्न)",
    re.IGNORECASE,
)

_LOCATION_EXPOSED_RE = re.compile(
    r"\b(my\s+address|home\s+address|current\s+location|workplace\s+address|doxx|dox|"
    r"knows\s+where\s+i\s+live|shared\s+my\s+location|tracking\s+me|gps|hostel\s+address)\b"
    r"|(मेरा\s+पता|घर\s+का\s+पता|लोकेशन\s+लीक|पता\s+पता\s+है)"
    r"|(माझा\s+पत्ता|घराचा\s+पत्ता|लोकेशन\s+लीक)",
    re.IGNORECASE,
)

_CHILD_SAFETY_RE = re.compile(
    r"\b(under\s*18|minor|child\s+sexual|csam|csae|school\s*(girl|boy|student)|"
    r"\b(1[0-7]|[5-9])\s*[- ]?(year|yr)s?[- ]?old\b|pocso|juvenile\s+victim|kid\s+photo)\b"
    r"|(नाबालिग|18\s*साल\s*से\s*कम|बच्चे\s*की|पॉक्सो)"
    r"|(अल्पवयीन|18\s*वर्षांपेक्षा\s*कमी|मुलीचे\s*वय\s*1[0-7]|पॉक्सो)",
    re.IGNORECASE,
)

_INTIMATE_MEDIA_RE = re.compile(
    r"\b(intimate\s+(image|photo|video|picture)|nude|naked|explicit\s+(photo|video|media)|"
    r"private\s+(photo|video|image)|sextort|morphed\s+(nude|intimate)|revenge\s+porn|"
    r"non[- ]consensual\s+(image|video|photo)|voyeur|hidden\s+camera\s+bathroom|changing\s+room)\b"
    r"|(निजी\s+तस्वीर|अश्लील\s+फोटो|अश्लील\s+वीडियो|नग्न\s+तस्वीर)"
    r"|(खाजगी\s+फोटो|खाजगी\s+व्हिडिओ|अश्लील\s+फोटो|अश्लील\s+व्हिडिओ)",
    re.IGNORECASE,
)

_HIGH_RISK_SUBCATEGORIES = frozenset({
    "ACID_ATTACKS",
    "DOMESTIC_VIOLENCE",
    "FORCED_MARRIAGE_RELATED_THREATS",
    "PHYSICAL_ASSAULT",
    "SEXUAL_ASSAULT",
    "TRAFFICKING_AND_EXPLOITATION",
})


def get_emergency_advisory(
    language: str = "en",
    *,
    immediate_danger: bool = False,
    include_financial_1930: bool = False,
) -> str:
    """Return official, non-promising safety-first helpline guidance in en / hi / mr."""
    lang = (language or "en").strip().lower()[:2]
    if lang == "hi":
        base = (
            "सुरक्षा सूचना: यदि आप तुरंत शारीरिक खतरे में हैं, तो कृपया तुरंत आपातकालीन सेवा 112 या स्थानीय पुलिस से संपर्क करें। "
            "सहायता के लिए राष्ट्रीय महिला हेल्पलाइन 181 उपलब्ध है। "
        )
        if include_financial_1930:
            base += "वित्तीय साइबर धोखाधड़ी के लिए 1930 पर कॉल करें। "
        base += "आधिकारिक रिपोर्टिंग पोर्टल: https://www.cybercrime.gov.in/ । कृपया ध्यान दें: CIPHER पुलिस नहीं भेज सकता या सुरक्षा की गारंटी नहीं दे सकता।"
        return base
    if lang == "mr":
        base = (
            "सुरक्षा सूचना: जर तुम्ही तातडीच्या शारीरिक धोक्यात असाल, तर कृपया लगेच आपत्कालीन सेवा 112 किंवा स्थानिक पोलिसांशी संपर्क साधा. "
            "मदतीसाठी राष्ट्रीय महिला हेल्पलाइन 181 उपलब्ध आहे. "
        )
        if include_financial_1930:
            base += "आर्थिक सायबर फसवणुकीसाठी 1930 वर कॉल करा. "
        base += "अधिकृत तक्रार पोर्टल: https://www.cybercrime.gov.in/ . कृपया लक्षात ठेवा: CIPHER पोलिस पाठवू शकत नाही किंवा सुरक्षेची हमी देऊ शकत नाही."
        return base
    prefix = "Immediate safety guidance: " if immediate_danger else "Safety guidance: "
    base = (
        f"{prefix}If you are in immediate physical danger, please call emergency services on 112 or contact local police right away. "
        "The National Women Helpline is available on 181. "
    )
    if include_financial_1930:
        base += "If financial cyber fraud is involved, call 1930 immediately. "
    base += (
        "Official reporting portal: https://www.cybercrime.gov.in/. "
        "Note: CIPHER documents your grievance and cannot dispatch police, rescue a person, or guarantee protection."
    )
    return base


def assess_safety_context(
    *,
    subcategory_code: str,
    fields: dict[str, Any],
    language: str = "en",
) -> SafetyContextAssessment:
    """Detect whether safety-context fields and emergency pathway should activate."""
    narrative = str(fields.get("incident_narrative") or "")
    extra = " ".join(str(fields.get(k) or "") for k in ("threat_content_safe_excerpt", "impact_summary", "suspect_actions"))
    combined = f"{narrative} {extra}"

    immediate = bool(fields.get("immediate_danger")) or bool(_IMMEDIATE_DANGER_RE.search(combined))
    phys_threat = bool(fields.get("physical_harm_threat")) or bool(_PHYSICAL_THREAT_RE.search(combined))
    loc_exposed = bool(fields.get("location_exposed_to_suspect")) or bool(_LOCATION_EXPOSED_RE.search(combined))
    offline_follow = bool(fields.get("offline_following_or_contact")) or (
        subcategory_code == "STALKING" and bool(re.search(r"\b(follow|outside|in person|workplace|home)\b", combined, re.I))
    )
    escalating = str(fields.get("incident_recurrence") or "").lower() == "ongoing"
    financial_linked = bool(fields.get("financial_demand_or_payment")) or bool(
        re.search(r"\b(pay|money|rupees|inr|rs\.?|upi|extort|ransom|demand.*amount)\b", combined, re.I)
    )

    activated = (
        immediate
        or phys_threat
        or loc_exposed
        or offline_follow
        or bool(fields.get("safety_context_triggered"))
        or subcategory_code in _HIGH_RISK_SUBCATEGORIES
    )
    emergency_triggered = immediate or (phys_threat and (escalating or loc_exposed)) or subcategory_code in {
        "ACID_ATTACKS",
        "SEXUAL_ASSAULT",
        "TRAFFICKING_AND_EXPLOITATION",
    }

    helplines: list[str] = []
    if emergency_triggered or activated:
        helplines.extend(["112", "181"])
        if financial_linked:
            helplines.append("1930")
        helplines.append("https://www.cybercrime.gov.in/")
    elif financial_linked:
        helplines.extend(["1930", "181", "https://www.cybercrime.gov.in/"])

    advisory = (
        get_emergency_advisory(language, immediate_danger=emergency_triggered, include_financial_1930=financial_linked)
        if helplines
        else ""
    )

    safe_comm_raw = str(fields.get("current_channel_safe") or "").upper()
    safe_comm: bool | None = None
    if safe_comm_raw == "SAFE":
        safe_comm = True
    elif safe_comm_raw in {"RESTRICTED", "UNSAFE_DO_NOT_CONTACT"}:
        safe_comm = False

    return SafetyContextAssessment(
        activated=activated,
        immediate_danger_reported=immediate,
        physical_harm_threat_reported=phys_threat,
        location_exposed_or_known=loc_exposed,
        offline_following_or_contact=offline_follow,
        escalating_or_ongoing=escalating,
        safe_communication_available=safe_comm,
        emergency_pathway_triggered=emergency_triggered,
        financial_extortion_linked=financial_linked,
        helplines_surfaced=helplines,
        advisory_message=advisory,
    )


def assess_child_safety_boundary(fields: dict[str, Any]) -> ChildSafetyReferralFlag:
    """Detect minor / under-18 / CSAM indicators and enforce strict Child Safety referral."""
    narrative = str(fields.get("incident_narrative") or "")
    age_val = fields.get("affected_person_age")
    triggers: list[str] = []

    if fields.get("involves_minor_under_18") is True:
        triggers.append("Explicit indicator that affected/depicted person may be under 18.")
    if isinstance(age_val, (int, float)) and 0 < age_val < 18:
        triggers.append(f"Reported age ({int(age_val)}) is under 18.")
    if _CHILD_SAFETY_RE.search(narrative):
        triggers.append("Incident text contains possible minor / under-18 / CSAM safeguarding indicator.")

    if not triggers:
        return ChildSafetyReferralFlag()

    return ChildSafetyReferralFlag(
        referral_required=True,
        target_domain="CHILD_SAFETY",
        trigger_reasons=triggers,
        block_women_safety_case_memory=True,
        block_standard_ai_and_ocr=True,
        human_oversight_required=True,
        safe_routing_note=(
            "Possible minor / Child Safety safeguarding issue detected. Do NOT request or process any "
            "explicit media through OCR, vision, embeddings, or ordinary LLM prompts. "
            "Preserve safe metadata only and route to the restricted CHILD_SAFETY safeguarding workflow."
        ),
    )


def evaluate_restricted_evidence_boundary(
    *,
    subcategory_code: str,
    fields: dict[str, Any],
    evidence_metadata: list[dict[str, Any]] | None = None,
    child_referral: ChildSafetyReferralFlag | None = None,
) -> RestrictedEvidenceBoundary:
    """Quarantine intimate/explicit or CSAM-suspected media before any normal AI/OCR/preview."""
    narrative = str(fields.get("incident_narrative") or "")
    intimate_involved = (
        subcategory_code in {"IMAGE_BASED_ABUSE", "VOYEURISM"}
        or bool(fields.get("intimate_media_involved"))
        or bool(_INTIMATE_MEDIA_RE.search(narrative))
    )

    quarantined: list[str] = []
    reasons: list[str] = []
    for meta in evidence_metadata or []:
        ref = str(meta.get("ref") or meta.get("evidence_id") or meta.get("filename") or "unknown_attachment")
        tag = str(meta.get("classification") or meta.get("content_type_flag") or "").lower()
        name = str(meta.get("filename") or "").lower()
        flagged = (
            bool(meta.get("is_intimate_or_explicit"))
            or bool(meta.get("is_csam_suspected"))
            or tag in {"intimate", "explicit", "csam", "restricted_media", "nude"}
            or any(tok in name for tok in ("nude", "explicit", "intimate", "csam"))
        )
        if flagged:
            quarantined.append(ref)
            reasons.append(f"Attachment '{ref}' flagged as restricted sensitive media and isolated from standard processing.")

    if child_referral and child_referral.referral_required:
        reasons.append("Child Safety safeguarding boundary blocks standard AI/OCR processing on sensitive media.")

    dist_state = str(fields.get("media_distribution_status") or "").upper()
    valid_states = {
        "THREATENED_DISTRIBUTION",
        "ACTUAL_DISTRIBUTION",
        "PRIVATE_RECEIPT",
        "PUBLIC_CIRCULATION",
        "UNKNOWN",
    }
    if not intimate_involved:
        resolved_dist = "NOT_APPLICABLE"
    elif dist_state in valid_states:
        resolved_dist = dist_state
    else:
        resolved_dist = "UNKNOWN"

    block = bool(quarantined) or (child_referral.referral_required if child_referral else False)
    return RestrictedEvidenceBoundary(
        intimate_media_involved=intimate_involved,
        distribution_state=resolved_dist,  # type: ignore[arg-type]
        quarantined_attachment_refs=quarantined,
        inline_preview_blocked=block or intimate_involved,
        standard_ai_processing_blocked=block,
        notification_forwarding_blocked=True if (block or intimate_involved) else False,
        restricted_handling_reasons=reasons,
    )


def build_neutral_notification_preview(
    pref: SafeContactPreference,
    language: str = "en",
    reference_id: str | None = None,
) -> dict[str, str]:
    """Generate safe, neutral notification wording with zero sensitive incident details."""
    lang = (language or "en").strip().lower()[:2]
    ref_text = f" ({reference_id})" if reference_id else ""
    if pref.current_channel_safe == "UNSAFE_DO_NOT_CONTACT":
        return {
            "send_allowed": "false",
            "subject": "",
            "body": "Suppressed because complainant marked this channel unsafe.",
        }
    if lang == "hi":
        return {
            "send_allowed": "true",
            "subject": "CIPHER पोर्टल अपडेट",
            "body": f"आपके CIPHER खाते{ref_text} पर एक नया अपडेट उपलब्ध है। कृपया सुरक्षित रूप से पोर्टल में लॉग इन करके देखें।",
        }
    if lang == "mr":
        return {
            "send_allowed": "true",
            "subject": "CIPHER पोर्टल अपडेट",
            "body": f"तुमच्या CIPHER खात्यावर{ref_text} एक नवीन अपडेट उपलब्ध आहे. कृपया सुरक्षितपणे पोर्टलवर लॉग इन करून तपासा.",
        }
    return {
        "send_allowed": "true",
        "subject": "CIPHER Portal Update",
        "body": f"An update is available in your CIPHER portal account{ref_text}. Please sign in safely to view it.",
    }
