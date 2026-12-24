"""CIPHER Multilingual Telephone Voice Intake Service.

Reuses all 4 authoritative domain schema registries (59 subcategories total),
enforces secret redaction, mandatory contact validation, Child Safety CSAM
quarantine + NO_CORPUS_AVAILABLE, Women Safety restricted access, explicit
citizen confirmation, disconnect handling, and idempotent Supabase/SQLAlchemy
persistence (`channel='voice'`).
"""

from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import (
    AuditEventRecord,
    ConversationRecord,
    GrievanceDraftRecord,
    GrievanceRecord,
    OrchestratorOutboxRecord,
)
from app.intake.child_safety.registry import CHILD_SAFETY_SCHEMA_REGISTRY
from app.intake.child_safety.safety_engine import (
    classify_child_safety_evidence_barrier,
    get_child_emergency_advisory,
)
from app.intake.cybercrime.registry import CYBERCRIME_SCHEMA_REGISTRY
from app.intake.cybercrime.schema_types import SubcategoryBlueprint
from app.intake.mandatory_identity import (
    evaluate_mandatory_identity,
    validate_email_address as _shared_validate_email,
    validate_full_name as _shared_validate_full_name,
    validate_mobile_number as _shared_validate_mobile_number,
)
from app.intake.online_fraud.registry import ONLINE_FRAUD_SCHEMA_REGISTRY
from app.intake.voice_agent.schemas import (
    VOICE_SUPPORTED_LANGUAGES,
    VoiceIntakeEvaluateRequest,
    VoiceIntakeEvaluateResponse,
    VoiceRegistrationRequest,
    VoiceRegistrationResponse,
)
from app.intake.women_safety.registry import WOMEN_SAFETY_SCHEMA_REGISTRY

DOMAIN_REGISTRIES: dict[str, dict[str, SubcategoryBlueprint]] = {
    "CYBERCRIME": CYBERCRIME_SCHEMA_REGISTRY,
    "ONLINE_FRAUD": ONLINE_FRAUD_SCHEMA_REGISTRY,
    "WOMEN_SAFETY": WOMEN_SAFETY_SCHEMA_REGISTRY,
    "CHILD_SAFETY": CHILD_SAFETY_SCHEMA_REGISTRY,
}

# Language alias mapping so "hi", "Hindi", "hi-IN" all resolve cleanly.
_LANGUAGE_ALIASES: dict[str, str] = {}
for _code, _meta in VOICE_SUPPORTED_LANGUAGES.items():
    _LANGUAGE_ALIASES[_code.lower()] = _code
    _LANGUAGE_ALIASES[_code.split("-")[0].lower()] = _code
    _LANGUAGE_ALIASES[_meta["name"].lower()] = _code
    _LANGUAGE_ALIASES[_meta["native"].lower()] = _code

_PHONE_RE = re.compile(r"^\+?[0-9][0-9\s\-]{7,18}[0-9]$")
_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

_SECRET_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (
        re.compile(r"(?i)(?:(?:\b(?:otp|one[\s\-]?time[\s\-]?password)\b)|ओटीपी)\s*(?:is|was|:|=)?\s*(\d{4,8})\b"),
        "[REDACTED_OTP]",
    ),
    (
        re.compile(r"(?i)(?:(?:\b(?:cvv|cvc|upi\s*pin|m\s*pin|atm\s*pin|pin)\b)|पिन)\s*(?:is|was|:|=)?\s*(\d{3,6})\b"),
        "[REDACTED_PIN]",
    ),
    (
        re.compile(r"(?i)(?:(?:\b(?:password|passcode)\b)|पासवर्ड)\s*(?:is|was|:|=)?\s*(\S{4,64})"),
        "[REDACTED_PASSWORD]",
    ),
    (
        re.compile(r"\b(?:\d[ -]?){13,19}\b"),
        "[REDACTED_CARD_NUMBER]",
    ),
]

_IMMEDIATE_DANGER_RE = re.compile(
    r"\b(immediate\s+danger|in\s+danger\s+now|right\s+now|kill\s+me|weapon|bleeding|"
    r"abduct|kidnap|missing\s+child|trapped|locked\s+in|threatening\s+outside)\b",
    re.I,
)

_NON_VALUE_STATES = {"UNKNOWN_DECLARED", "NOT_APPLICABLE"}


def normalize_voice_language(raw: str | None) -> tuple[str, str]:
    """Return canonical (bcp47_code, english_name) for the 10 CIPHER languages."""
    key = (raw or "en-IN").strip().lower()
    code = _LANGUAGE_ALIASES.get(key, "en-IN")
    return code, VOICE_SUPPORTED_LANGUAGES[code]["name"]


def normalize_domain(raw: str | None) -> str:
    val = (raw or "CYBERCRIME").strip().upper().replace(" ", "_").replace("-", "_")
    if val in DOMAIN_REGISTRIES:
        return val
    if "FRAUD" in val or "SCAM" in val or "UPI" in val:
        return "ONLINE_FRAUD"
    if "WOMEN" in val or "WOMAN" in val:
        return "WOMEN_SAFETY"
    if "CHILD" in val or "MINOR" in val or "POCSO" in val:
        return "CHILD_SAFETY"
    return "CYBERCRIME"


def resolve_blueprint(domain: str, subcategory: str | None) -> tuple[str, SubcategoryBlueprint]:
    """Resolve an exact blueprint from the 59 authoritative subcategories."""
    norm_domain = normalize_domain(domain)
    registry = DOMAIN_REGISTRIES[norm_domain]
    if subcategory:
        code = subcategory.strip().upper().replace(" ", "_").replace("-", "_")
        if code in registry:
            return norm_domain, registry[code]
        for k, bp in registry.items():
            if bp.display_name.strip().lower() == subcategory.strip().lower():
                return norm_domain, bp
    # Deterministic fallback to first subcategory in domain (never invent a new code)
    first_key = next(iter(registry.keys()))
    return norm_domain, registry[first_key]


def redact_secrets(text: str) -> tuple[str, bool]:
    """Redact OTP, CVV, PIN, password, and full card numbers."""
    if not text:
        return text, False
    out = text
    redacted = False
    for pattern, repl in _SECRET_PATTERNS:
        new_out, count = pattern.subn(repl, out)
        if count:
            redacted = True
            out = new_out
    return out, redacted


def _redact_mapping(data: dict[str, Any]) -> tuple[dict[str, Any], bool]:
    cleaned: dict[str, Any] = {}
    any_redacted = False
    for k, v in (data or {}).items():
        lk = str(k).lower()
        if any(s in lk for s in ("otp", "cvv", "cvc", "upi_pin", "mpin", "pin", "password", "passcode", "card_number")):
            cleaned[k] = "[REDACTED]"
            any_redacted = True
        elif isinstance(v, str):
            rv, r = redact_secrets(v)
            cleaned[k] = rv
            any_redacted = any_redacted or r
        else:
            cleaned[k] = v
    return cleaned, any_redacted


def validate_phone(phone: str | None) -> bool:
    ok, _norm, _code, _err = _shared_validate_mobile_number(phone)
    return ok


def validate_email(email: str | None) -> bool:
    ok, _norm, _code, _err = _shared_validate_email(email)
    return ok


def _is_condition_active(bp_field: Any, values: dict[str, Any], narrative: str = "") -> bool:
    cond = getattr(bp_field, "condition", None)
    if cond is None or getattr(cond, "always_active", False):
        return True
    if any(values.get(k) not in (None, "", [], {}) for k in (getattr(cond, "trigger_any_field_present", None) or [])):
        return True
    for k, allowed in (getattr(cond, "trigger_field_equals", None) or {}).items():
        actual = values.get(k)
        if actual is not None and str(actual) in {str(a) for a in allowed}:
            return True
    lowered = (narrative or "").lower()
    if any(kw.lower() in lowered for kw in (getattr(cond, "trigger_keywords_in_narrative", None) or [])):
        return True
    return False


def list_voice_taxonomy() -> dict[str, Any]:
    """Return all 4 domains and 59 authoritative subcategories plus 10 supported languages."""
    domains_out: dict[str, list[dict[str, Any]]] = {}
    total = 0
    for domain_code, registry in DOMAIN_REGISTRIES.items():
        items: list[dict[str, Any]] = []
        for code, bp in registry.items():
            items.append(
                {
                    "subcategory_code": code,
                    "display_name": bp.display_name,
                    "description": bp.description,
                    "schema_version": bp.schema_version,
                    "field_count": len(bp.fields),
                    "mandatory_fields": [
                        f.canonical_key for f in bp.fields if f.importance == "mandatory"
                    ],
                    "recommended_evidence": list(bp.recommended_evidence),
                    "case_memory_status": (
                        "NO_CORPUS_AVAILABLE" if domain_code == "CHILD_SAFETY" else "SCOPED_AVAILABLE"
                    ),
                    "restricted_access": domain_code in ("WOMEN_SAFETY", "CHILD_SAFETY"),
                }
            )
            total += 1
        domains_out[domain_code] = items
    return {
        "total_domains": len(domains_out),
        "total_subcategories": total,
        "supported_languages": VOICE_SUPPORTED_LANGUAGES,
        "domains": domains_out,
    }


def _check_child_safety_barrier(
    domain: str,
    text: str,
    evidence_metadata: list[dict[str, Any]],
) -> tuple[str | None, list[dict[str, Any]]]:
    """Enforce zero-AI/zero-preview CSAM quarantine barrier on voice intake metadata."""
    if domain != "CHILD_SAFETY":
        return None, evidence_metadata
    barrier = classify_child_safety_evidence_barrier(evidence_metadata or [])
    blocked_set = set(barrier.blocked_evidence_refs or [])
    sanitized_meta: list[dict[str, Any]] = []
    for idx, item in enumerate(evidence_metadata or []):
        ref = str(item.get("evidence_id") or item.get("ref") or f"ev-{idx}")
        if ref in blocked_set:
            sanitized_meta.append(
                {
                    "evidence_id": ref,
                    "type": "QUARANTINED_PROHIBITED_REF",
                    "status": "BLOCKED_NO_AI_PROCESSING",
                    "note": "Media reference withheld from STT/LLM/TTS/OCR/Case Memory.",
                }
            )
        else:
            sanitized_meta.append(item)
    if barrier.prohibited_content_suspected:
        return "BLOCKED_QUARANTINED_NO_AI", sanitized_meta
    if text:
        text_barrier = classify_child_safety_evidence_barrier(
            [{"evidence_id": "verbal-report", "description": text}]
        )
        if text_barrier.prohibited_content_suspected:
            return "BLOCKED_QUARANTINED_NO_AI", sanitized_meta
    return "SAFE_METADATA_ONLY", sanitized_meta


def evaluate_voice_turn(req: VoiceIntakeEvaluateRequest) -> VoiceIntakeEvaluateResponse:
    """Evaluate collected call facts against the exact CIPHER subcategory blueprint."""
    lang_code, _ = normalize_voice_language(req.citizen_language)
    domain, bp = resolve_blueprint(req.domain, req.subcategory)

    orig_clean, r1 = redact_secrets(req.original_complaint)
    eng_clean, r2 = redact_secrets(req.english_complaint)
    fields_clean, r3 = _redact_mapping(req.structured_fields)
    any_redacted = r1 or r2 or r3

    combined_text = f"{orig_clean}\n{eng_clean}"
    immediate_danger = bool(_IMMEDIATE_DANGER_RE.search(combined_text))
    barrier_status, _ = _check_child_safety_barrier(domain, combined_text, req.evidence_metadata)

    id_check = evaluate_mandatory_identity(
        full_name=req.citizen_name,
        mobile_number=req.mobile_number,
        email=req.email,
        name_provenance="CITIZEN_PROVIDED",
        name_source="voice_caller_response",
        mobile_provenance="CITIZEN_PROVIDED",
        mobile_source="voice_caller_response",
        email_provenance="CITIZEN_PROVIDED",
        email_source="voice_caller_response",
    )
    validation_errors: dict[str, str] = dict(id_check.invalid_fields)

    # Mandatory common caller contact requirements (shared across all 5 CIPHER channels)
    missing_mandatory: list[str] = []
    if id_check.full_name.status != "VALID":
        missing_mandatory.append("citizen_name")
    if id_check.mobile_number.status != "VALID":
        missing_mandatory.append("mobile_number")
    if id_check.email.status != "VALID":
        missing_mandatory.append("email")
    if not (eng_clean.strip() or orig_clean.strip()):
        missing_mandatory.append("incident_description")
    if not (req.location and req.location.strip()):
        missing_mandatory.append("location")

    # Merge top-level fields for blueprint condition evaluation
    merged_values: dict[str, Any] = dict(fields_clean)
    for k, v in (
        ("citizen_name", req.citizen_name),
        ("mobile_number", req.mobile_number),
        ("email", req.email),
        ("location", req.location),
        ("incident_date", req.incident_date),
        ("incident_time", req.incident_time),
        ("incident_duration", req.incident_duration),
    ):
        if v:
            merged_values.setdefault(k, v)

    field_states: dict[str, str] = dict(req.field_states or {})
    field_provenance: dict[str, str] = dict(req.field_provenance or {})
    missing_conditional: list[str] = []
    missing_optional: list[str] = []

    for f in bp.fields:
        key = f.canonical_key
        state = field_states.get(key)
        has_value = merged_values.get(key) not in (None, "", [], {})
        if has_value:
            field_states.setdefault(key, "CITIZEN_CONFIRMED")
            field_provenance.setdefault(key, "CITIZEN_PROVIDED")
            continue
        if state in _NON_VALUE_STATES:
            continue
        if not _is_condition_active(f, merged_values, combined_text):
            continue
        if f.importance == "mandatory":
            if key not in missing_mandatory:
                missing_mandatory.append(key)
        elif f.importance == "conditional":
            missing_conditional.append(key)
        else:
            missing_optional.append(key)

    # Multi-transaction check hint for Online Fraud
    if domain == "ONLINE_FRAUD" and req.multiple_transactions:
        field_states["multiple_transactions"] = "CITIZEN_CONFIRMED"
        field_provenance["multiple_transactions"] = "CITIZEN_PROVIDED"

    # Follow-up batch (max 2-3 cohesive questions per voice turn)
    asked = set(req.asked_fields or [])
    candidate_follow_ups = [k for k in missing_mandatory if k not in asked] + [
        k for k in missing_conditional if k not in asked
    ]
    recommended_batch = candidate_follow_ups[:3]

    # Helplines & advisories
    helplines = ["112", "1930"] if domain in ("CYBERCRIME", "ONLINE_FRAUD") else ["112", "1098"]
    advisory: str | None = None
    if domain == "CHILD_SAFETY":
        advisory = get_child_emergency_advisory(
            lang_code,
            immediate_danger=immediate_danger,
            direct_child=False,
        )
        helplines = ["1098", "112"]
    elif domain == "WOMEN_SAFETY":
        helplines = ["181", "112", "1091"]
        if immediate_danger:
            advisory = (
                "If you are in immediate danger, please call 112 (Emergency) or 181 (Women Helpline) "
                "immediately. CIPHER does not dispatch police automatically."
            )
    elif immediate_danger:
        advisory = "If there is immediate danger, please call 112 immediately."

    ready = len(missing_mandatory) == 0 and len(validation_errors) == 0

    return VoiceIntakeEvaluateResponse(
        domain=domain,
        subcategory=bp.subcategory_code,
        schema_version=bp.schema_version,
        citizen_language=lang_code,
        ready_for_confirmation=ready,
        missing_mandatory_fields=missing_mandatory,
        missing_conditional_fields=missing_conditional[:12],
        missing_optional_fields=missing_optional[:12],
        recommended_follow_up_batch=recommended_batch,
        validation_errors=validation_errors,
        field_states=field_states,
        field_provenance=field_provenance,
        secret_redacted=any_redacted,
        immediate_danger=immediate_danger,
        emergency_advisory=advisory,
        helplines=helplines,
        restricted_access=domain in ("WOMEN_SAFETY", "CHILD_SAFETY"),
        human_review_required=True,
        case_memory_status="NO_CORPUS_AVAILABLE" if domain == "CHILD_SAFETY" else "SCOPED_AVAILABLE",
        evidence_quarantine_status=barrier_status,
    )


def _make_ids(call_id: str, session_id: str, submission_id: str) -> tuple[str, str, str, str]:
    conv_id = "conv-voice-" + hashlib.sha256(call_id.encode("utf-8")).hexdigest()[:16]
    draft_id = "draft-voice-" + hashlib.sha256(f"{call_id}:{session_id}".encode("utf-8")).hexdigest()[:16]
    idem_key = hashlib.sha256(f"{call_id}:{submission_id}".encode("utf-8")).hexdigest()
    day = datetime.now(timezone.utc).strftime("%Y%m%d")
    grv_id = f"CIPHER-{day}-V{idem_key[:6].upper()}"
    return conv_id, draft_id, idem_key, grv_id


async def register_voice_grievance(
    session: AsyncSession,
    req: VoiceRegistrationRequest,
) -> VoiceRegistrationResponse:
    """Persist voice intake with strict confirmation gate, disconnect handling, and idempotency."""
    lang_code, lang_name = normalize_voice_language(req.citizen_language)
    domain, bp = resolve_blueprint(req.domain, req.subcategory)
    conv_id, draft_id, idem_key, grv_id = _make_ids(req.call_id, req.session_id, req.submission_id)

    orig_clean, r1 = redact_secrets(req.original_complaint)
    eng_clean, r2 = redact_secrets(req.english_complaint)
    fields_clean, r3 = _redact_mapping(req.structured_fields)
    any_redacted = r1 or r2 or r3

    combined_text = f"{orig_clean}\n{eng_clean}"
    barrier_status, safe_evidence = _check_child_safety_barrier(domain, combined_text, req.evidence_metadata)
    restricted = domain in ("WOMEN_SAFETY", "CHILD_SAFETY")
    case_memory_status = "NO_CORPUS_AVAILABLE" if domain == "CHILD_SAFETY" else "SCOPED_AVAILABLE"

    # 1. Check idempotency first (duplicate webhook delivery)
    existing_grv = await session.get(GrievanceRecord, grv_id)
    if existing_grv is not None:
        return VoiceRegistrationResponse(
            status="already_registered",
            registered=True,
            grievance_id=existing_grv.grievance_id,
            conversation_id=existing_grv.conversation_id,
            draft_id=existing_grv.draft_id or draft_id,
            already_registered=True,
            domain=existing_grv.domain_id or domain,
            subcategory=existing_grv.subgroup_id or bp.subcategory_code,
            citizen_language=lang_code,
            human_review_required=bool(existing_grv.human_review_required),
            sensitivity_flag=bool(existing_grv.sensitivity_flag),
            case_memory_status=case_memory_status,
            secret_redacted=any_redacted,
            spoken_confirmation_hint=(
                f"Your grievance is already registered with reference ID {existing_grv.grievance_id}."
            ),
        )

    # Also check by conversation_id + idem_key in provenance in case date rolled over
    prev_rows = await session.execute(
        select(GrievanceRecord).where(GrievanceRecord.conversation_id == conv_id)
    )
    for row in prev_rows.scalars().all():
        try:
            prov = json.loads(row.provenance_json or "{}")
        except json.JSONDecodeError:
            prov = {}
        if prov.get("idempotency_key") == idem_key:
            return VoiceRegistrationResponse(
                status="already_registered",
                registered=True,
                grievance_id=row.grievance_id,
                conversation_id=row.conversation_id,
                draft_id=row.draft_id or draft_id,
                already_registered=True,
                domain=row.domain_id or domain,
                subcategory=row.subgroup_id or bp.subcategory_code,
                citizen_language=lang_code,
                human_review_required=bool(row.human_review_required),
                sensitivity_flag=bool(row.sensitivity_flag),
                case_memory_status=case_memory_status,
                secret_redacted=any_redacted,
                spoken_confirmation_hint=(
                    f"Your grievance is already registered with reference ID {row.grievance_id}."
                ),
            )

    # Ensure ConversationRecord exists
    conv = await session.get(ConversationRecord, conv_id)
    if conv is None:
        conv = ConversationRecord(
            conversation_id=conv_id,
            draft_id=draft_id,
            channel="voice",
            external_user_id=req.mobile_number or req.call_id,
            external_chat_id=req.call_id,
            preferred_language=lang_name,
            preferred_language_code=lang_code,
            detected_input_language=lang_name,
            citizen_name=req.citizen_name,
            citizen_email=req.email,
            state="voice_intake",
            draft_status="ACTIVE",
            voice_response_enabled=True,
            intake_mode="VOICE",
            session_state="IN_PROGRESS",
            processing_mode="online",
            domain_code=domain,
            last_execution_id=req.n8n_execution_id,
        )
        session.add(conv)
        await session.flush()

    # Ensure GrievanceDraftRecord exists
    draft = await session.get(GrievanceDraftRecord, draft_id)
    structured_payload = {
        "source": "VOICE",
        "call_id": req.call_id,
        "session_id": req.session_id,
        "submission_id": req.submission_id,
        "citizen_language": lang_code,
        "citizen_name": req.citizen_name,
        "mobile_number": req.mobile_number,
        "email": req.email,
        "location": req.location,
        "incident_date": req.incident_date,
        "incident_time": req.incident_time,
        "incident_duration": req.incident_duration,
        "domain": domain,
        "subcategory": bp.subcategory_code,
        "structured_fields": fields_clean,
        "multiple_transactions": [t.model_dump() for t in req.multiple_transactions],
        "field_states": req.field_states,
        "field_provenance": req.field_provenance,
        "evidence_quarantine_status": barrier_status,
        "case_memory_status": case_memory_status,
        "secret_redacted": any_redacted,
    }
    if draft is None:
        draft = GrievanceDraftRecord(
            draft_id=draft_id,
            conversation_id=conv_id,
            telegram_user_id=req.mobile_number or req.call_id,
            telegram_chat_id=req.call_id,
            original_complaint_text=orig_clean or eng_clean,
            normalized_complaint_text=eng_clean or orig_clean,
            structured_grievance_json=json.dumps(structured_payload, ensure_ascii=False),
            provisional_classification_json=json.dumps(
                {"domain_id": domain, "subgroup_id": bp.subcategory_code, "schema_version": bp.schema_version}
            ),
            evidence_references_json=json.dumps(safe_evidence, ensure_ascii=False),
            missing_fields_json="[]",
            processing_status="DRAFTING",
            citizen_confirmation_status="PENDING",
        )
        session.add(draft)
        await session.flush()

    # 2. Handle call disconnect before explicit confirmation (requirement #17)
    if req.call_disconnected_before_confirmation:
        conv.session_state = "INCOMPLETE_CALL_DISCONNECTED"
        conv.draft_status = "INCOMPLETE"
        draft.processing_status = "INCOMPLETE_CALL_DISCONNECTED"
        draft.citizen_confirmation_status = "DISCONNECTED"
        session.add(
            AuditEventRecord(
                event_type="VOICE_CALL_DISCONNECTED",
                conversation_id=conv_id,
                actor_ref="AI_SYSTEM",
                details_json=json.dumps(
                    {"call_id": req.call_id, "draft_id": draft_id, "domain": domain, "registered": False}
                ),
            )
        )
        await session.commit()
        return VoiceRegistrationResponse(
            status="incomplete_call_disconnected",
            registered=False,
            grievance_id=None,
            conversation_id=conv_id,
            draft_id=draft_id,
            domain=domain,
            subcategory=bp.subcategory_code,
            citizen_language=lang_code,
            policy_decision="DEFERRED_INCOMPLETE_CALL",
            human_review_required=True,
            sensitivity_flag=restricted,
            case_memory_status=case_memory_status,
            secret_redacted=any_redacted,
            spoken_confirmation_hint="Call disconnected before confirmation. Draft saved as incomplete; no grievance was registered.",
        )

    # 3. Validate mandatory fields + explicit citizen confirmation gate (shared validator)
    missing: list[str] = []
    val_errors: dict[str, str] = {}
    if not req.citizen_confirmation:
        val_errors["citizen_confirmation"] = "Explicit citizen confirmation is required before registering a grievance."
        missing.append("citizen_confirmation")
    reg_id_check = evaluate_mandatory_identity(
        full_name=req.citizen_name,
        mobile_number=req.mobile_number,
        email=req.email,
        name_provenance="CITIZEN_PROVIDED",
        name_source="voice_caller_response",
        mobile_provenance="CITIZEN_PROVIDED",
        mobile_source="voice_caller_response",
        email_provenance="CITIZEN_PROVIDED",
        email_source="voice_caller_response",
    )
    if reg_id_check.full_name.status != "VALID":
        missing.append("citizen_name")
        if reg_id_check.full_name.error_message:
            val_errors["citizen_name"] = reg_id_check.full_name.error_message
    if reg_id_check.mobile_number.status != "VALID":
        missing.append("mobile_number")
        val_errors["mobile_number"] = reg_id_check.mobile_number.error_message or "Valid mobile number is required."
    if reg_id_check.email.status != "VALID":
        missing.append("email")
        val_errors["email"] = reg_id_check.email.error_message or "Valid email address is required."
    if not (eng_clean.strip() or orig_clean.strip()):
        missing.append("english_complaint")
    if not (req.location and req.location.strip()):
        missing.append("location")

    if missing or val_errors:
        draft.missing_fields_json = json.dumps(missing)
        draft.citizen_confirmation_status = "PENDING"
        await session.commit()
        return VoiceRegistrationResponse(
            status="validation_failed",
            registered=False,
            grievance_id=None,
            conversation_id=conv_id,
            draft_id=draft_id,
            domain=domain,
            subcategory=bp.subcategory_code,
            citizen_language=lang_code,
            policy_decision="BLOCKED_INCOMPLETE_OR_UNCONFIRMED",
            human_review_required=True,
            sensitivity_flag=restricted,
            case_memory_status=case_memory_status,
            secret_redacted=any_redacted,
            missing_fields=missing,
            validation_errors=val_errors,
            spoken_confirmation_hint="Missing required details or explicit citizen confirmation. Grievance was not registered.",
        )

    # 4. Register canonical English grievance (preserving original citizen-language text separately)
    canonical_english = eng_clean.strip() or orig_clean.strip()
    original_statement = orig_clean.strip() or canonical_english
    provenance = {
        "source": "VOICE",
        "platform": "dograh_twilio_sarvam_n8n",
        "call_id": req.call_id,
        "session_id": req.session_id,
        "submission_id": req.submission_id,
        "idempotency_key": idem_key,
        "citizen_language": lang_code,
        "citizen_language_name": lang_name,
        "mobile_number": req.mobile_number,
        "confirmation_timestamp": (
            req.confirmation_timestamp.isoformat()
            if req.confirmation_timestamp
            else datetime.now(timezone.utc).isoformat()
        ),
        "n8n_execution_id": req.n8n_execution_id,
        "field_provenance": req.field_provenance,
        "field_states": req.field_states,
        "structured_fields": fields_clean,
        "multiple_transactions": [t.model_dump() for t in req.multiple_transactions],
        "case_memory_status": case_memory_status,
        "evidence_quarantine_status": barrier_status,
        "secret_redacted": any_redacted,
        "human_review_required": True,
    }

    grv = GrievanceRecord(
        grievance_id=grv_id,
        draft_id=draft_id,
        conversation_id=conv_id,
        status="registered",
        citizen_name=req.citizen_name.strip() if req.citizen_name else None,
        citizen_email=req.email.strip() if req.email else None,
        email_verification_status="UNVERIFIED",
        category=bp.display_name,
        domain_id=domain,
        group_id=domain,
        subgroup_id=bp.subcategory_code,
        classification_status="CONFIRMED_AT_INTAKE",
        taxonomy_version=bp.schema_version,
        human_review_required=True,
        sensitivity_flag=restricted,
        location=req.location.strip() if req.location else "Unspecified",
        description=canonical_english,
        language=lang_name,
        original_text=original_statement,
        normalized_text=canonical_english,
        provenance_json=json.dumps(provenance, ensure_ascii=False),
        evidence_ids_json=json.dumps(safe_evidence, ensure_ascii=False),
        originating_channel="voice",
        originating_chat_id=req.call_id,
        priority_score=90 if domain == "CHILD_SAFETY" else (80 if domain == "WOMEN_SAFETY" else 55),
        priority_reasons=(
            ["child_safety_mandatory_review"]
            if domain == "CHILD_SAFETY"
            else (["women_safety_restricted"] if domain == "WOMEN_SAFETY" else ["voice_intake_confirmed"])
        ),
    )
    session.add(grv)

    conv.state = "submitted"
    conv.session_state = "SUBMITTED"
    conv.draft_status = "SUBMITTED"
    conv.grievance_id = grv_id
    conv.citizen_name = grv.citizen_name
    conv.citizen_email = grv.citizen_email

    draft.processing_status = "SUBMITTED"
    draft.citizen_confirmation_status = "CONFIRMED"
    draft.normalized_complaint_text = canonical_english
    draft.original_complaint_text = original_statement

    outbox = OrchestratorOutboxRecord(
        outbox_id="outbox-voice-" + idem_key[:16],
        grievance_id=grv_id,
        correlation_id=req.n8n_execution_id or req.call_id,
        payload_json=json.dumps(
            {
                "grievance_id": grv_id,
                "channel": "voice",
                "domain_id": domain,
                "subgroup_id": bp.subcategory_code,
                "case_memory_status": case_memory_status,
                "restricted_access": restricted,
            }
        ),
        status="PENDING",
    )
    session.add(outbox)

    session.add(
        AuditEventRecord(
            event_type="VOICE_GRIEVANCE_REGISTERED",
            conversation_id=conv_id,
            grievance_id=grv_id,
            actor_ref="AI_SYSTEM",
            details_json=json.dumps(
                {
                    "source": "VOICE",
                    "domain": domain,
                    "subcategory": bp.subcategory_code,
                    "citizen_language": lang_code,
                    "n8n_execution_id": req.n8n_execution_id,
                    "case_memory_status": case_memory_status,
                    "secret_redacted": any_redacted,
                }
            ),
        )
    )

    await session.commit()

    advisory = (
        get_child_emergency_advisory(lang_code, immediate_danger=False, direct_child=False)
        if domain == "CHILD_SAFETY"
        else None
    )

    return VoiceRegistrationResponse(
        status="registered",
        registered=True,
        grievance_id=grv_id,
        conversation_id=conv_id,
        draft_id=draft_id,
        already_registered=False,
        domain=domain,
        subcategory=bp.subcategory_code,
        citizen_language=lang_code,
        policy_decision="ALLOW_WITH_HUMAN_REVIEW",
        human_review_required=True,
        sensitivity_flag=restricted,
        case_memory_status=case_memory_status,
        secret_redacted=any_redacted,
        emergency_advisory=advisory,
        spoken_confirmation_hint=(
            f"Your grievance has been registered successfully. "
            f"Your reference number is {grv_id}. Please keep it for tracking."
        ),
    )
