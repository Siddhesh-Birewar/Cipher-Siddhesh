"""Shared multi-channel CIPHER Grievance Conversation Engine (Phase 3 / Unified Engine).

Single authoritative domain/session/barrier engine used by Workflow 00 across
Telegram, Gmail, WhatsApp, and the Web Portal.
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Literal

from app.classification.four_category import (
    SUPPORTED_PRIMARY_CATEGORIES,
    classify_four_category_deterministic,
    evaluate_safety_triage,
    get_category_label,
    get_out_of_scope_message,
)
from app.intake.field_registry import validate_category_completeness
from app.intake.telegram_sarvam_agent import (
    LANGUAGE_CATALOG,
    detect_and_redact_sensitive_input,
    get_language_capability,
    resolve_language_selection,
)

ChannelName = Literal["telegram", "gmail", "whatsapp", "web_portal"]
ProcessingMode = Literal["online", "local"]
IntakeMode = Literal["FREEFORM", "GUIDED"]

SESSION_STATES = (
    "NEW",
    "COLLECTING",
    "PROCESSING_ARTIFACTS",
    "AWAITING_DETAILS",
    "AWAITING_MORE_EVIDENCE",
    "AWAITING_REVIEW",
    "AWAITING_CONFIRMATION",
    "OUT_OF_SCOPE",
    "SUBMITTED",
    "NEEDS_HUMAN_REVIEW",
    "FAILED_RETRYABLE",
    "CANCELLED",
)

ARTIFACT_STATUSES = (
    "PENDING",
    "PROCESSING",
    "SUCCEEDED",
    "FAILED_RETRYABLE",
    "UNSUPPORTED",
    "NEEDS_MANUAL_REVIEW",
)

FIELD_VALUE_STATUSES = (
    "PROVIDED",
    "UNAVAILABLE",
    "DECLINED",
    "NOT_APPLICABLE",
    "CONFLICTING",
)

FAILURE_CATEGORIES = (
    "PROVIDER_FAILURE",
    "TIMEOUT",
    "INVALID_REQUEST",
    "UNSUPPORTED_FILE",
    "EXHAUSTED_RETRIES",
    "DATABASE_FAILURE",
    "AUTHORIZATION_FAILURE",
    "SCHEMA_VALIDATION_FAILURE",
)

VALID_SESSION_TRANSITIONS: dict[str, set[str]] = {
    "NEW": {"COLLECTING", "PROCESSING_ARTIFACTS", "AWAITING_DETAILS", "NEEDS_HUMAN_REVIEW", "FAILED_RETRYABLE", "CANCELLED"},
    "COLLECTING": {"PROCESSING_ARTIFACTS", "AWAITING_DETAILS", "AWAITING_MORE_EVIDENCE", "NEEDS_HUMAN_REVIEW", "FAILED_RETRYABLE", "CANCELLED"},
    "PROCESSING_ARTIFACTS": {"AWAITING_DETAILS", "AWAITING_MORE_EVIDENCE", "AWAITING_REVIEW", "NEEDS_HUMAN_REVIEW", "FAILED_RETRYABLE", "CANCELLED"},
    "AWAITING_DETAILS": {"COLLECTING", "PROCESSING_ARTIFACTS", "AWAITING_MORE_EVIDENCE", "AWAITING_REVIEW", "NEEDS_HUMAN_REVIEW", "FAILED_RETRYABLE", "CANCELLED"},
    "AWAITING_MORE_EVIDENCE": {"PROCESSING_ARTIFACTS", "AWAITING_DETAILS", "AWAITING_REVIEW", "NEEDS_HUMAN_REVIEW", "FAILED_RETRYABLE", "CANCELLED"},
    "AWAITING_REVIEW": {"COLLECTING", "PROCESSING_ARTIFACTS", "AWAITING_DETAILS", "AWAITING_MORE_EVIDENCE", "AWAITING_CONFIRMATION", "NEEDS_HUMAN_REVIEW", "CANCELLED"},
    "AWAITING_CONFIRMATION": {"COLLECTING", "PROCESSING_ARTIFACTS", "AWAITING_DETAILS", "AWAITING_REVIEW", "SUBMITTED", "NEEDS_HUMAN_REVIEW", "FAILED_RETRYABLE", "CANCELLED"},
    "SUBMITTED": set(),
    "NEEDS_HUMAN_REVIEW": {"COLLECTING", "AWAITING_DETAILS", "AWAITING_REVIEW", "CANCELLED"},
    "FAILED_RETRYABLE": {"COLLECTING", "PROCESSING_ARTIFACTS", "AWAITING_DETAILS", "AWAITING_REVIEW", "AWAITING_CONFIRMATION", "NEEDS_HUMAN_REVIEW", "CANCELLED"},
    "CANCELLED": set(),
}

DOMAIN_SCHEMA_VERSION = "CIPHER-DOMAIN-V1"

COMMON_FIELD_SPECS: tuple[dict[str, str], ...] = (
    {"key": "title", "level": "mandatory", "prompt": "Short title summarizing your grievance"},
    {"key": "incident_description", "level": "mandatory", "prompt": "What happened and how it occurred"},
    {"key": "incident_date", "level": "mandatory", "prompt": "Date or approximate timeframe when the incident occurred"},
    {"key": "location", "level": "mandatory", "prompt": "Location (city, locality, or office) where it occurred"},
    {"key": "affected_persons", "level": "conditional", "prompt": "Who is affected by this issue"},
    {"key": "involved_parties", "level": "conditional", "prompt": "People, officials, or organizations involved"},
    {"key": "impact", "level": "mandatory", "prompt": "Impact or loss caused (without sharing PINs/OTPs/passwords)"},
    {"key": "requested_resolution", "level": "mandatory", "prompt": "What resolution or action are you requesting"},
    {"key": "references", "level": "optional", "prompt": "Relevant reference/application/case numbers (if available)"},
    {"key": "urgency", "level": "optional", "prompt": "Urgency level (low, medium, high, critical)"},
    {"key": "supporting_evidence", "level": "optional", "prompt": "Any supporting documents, photos, or voice notes"},
)

DOMAIN_SPECIFIC_FIELDS: dict[str, tuple[dict[str, str], ...]] = {
    "land_property": (
        {"key": "survey_or_parcel_number", "level": "conditional", "prompt": "Survey/plot/khasra/property number if available"},
        {"key": "sub_registrar_or_tehsil", "level": "conditional", "prompt": "Tehsil, taluka, or sub-registrar office"},
    ),
    "pensions": (
        {"key": "ppo_or_pension_id", "level": "conditional", "prompt": "PPO or pension account reference (no PIN/password)"},
        {"key": "sanctioning_authority", "level": "conditional", "prompt": "Department or treasury disbursing the pension"},
    ),
    "public_utilities": (
        {"key": "utility_service_type", "level": "mandatory", "prompt": "Utility type (water, electricity, sanitation, roads)"},
        {"key": "consumer_or_ward_ref", "level": "conditional", "prompt": "Ward number or consumer connection ID if known"},
    ),
    "education": (
        {"key": "institution_name", "level": "mandatory", "prompt": "School, college, or university name"},
        {"key": "academic_issue_type", "level": "conditional", "prompt": "Issue category (scholarship, fee, exam, certificate)"},
    ),
    "police_public_safety": (
        {"key": "police_station_jurisdiction", "level": "conditional", "prompt": "Nearest police station or jurisdiction"},
        {"key": "incident_safety_risk", "level": "mandatory", "prompt": "Whether there is any ongoing safety threat"},
    ),
    "employment": (
        {"key": "employer_or_department", "level": "mandatory", "prompt": "Employer, contractor, or department name"},
        {"key": "employment_issue_type", "level": "conditional", "prompt": "Issue (unpaid wages, termination, safety, benefits)"},
    ),
    "financial_fraud": (
        {"key": "payment_platform", "level": "conditional", "prompt": "Payment app or bank name (never share UPI PIN/OTP/CVV)"},
        {"key": "disputed_amount", "level": "conditional", "prompt": "Disputed transaction amount if applicable"},
    ),
}

_GMAIL_QUOTE_MARKERS = (
    re.compile(r"\r?\nOn\s.+?wrote:\s*\r?\n", re.IGNORECASE | re.DOTALL),
    re.compile(r"\r?\n-{2,}\s*Original Message\s*-{2,}\r?\n", re.IGNORECASE),
    re.compile(r"\r?\nFrom:\s.+\r?\nSent:\s.+", re.IGNORECASE | re.DOTALL),
)
_QUOTED_LINE_RE = re.compile(r"^>.*$", re.MULTILINE)
_AUTO_SENDER_RE = re.compile(r"(mailer-daemon|postmaster|no-?reply|noreply|auto-?reply|bounce)", re.IGNORECASE)
_SECRET_LEAK_RE = re.compile(r"(sk_[A-Za-z0-9_]+|EAA[A-Za-z0-9]{20,}|eyJhbGci[A-Za-z0-9_.-]+|postgresql://\S+)")


class ChannelIsolationError(ValueError):
    """Raised when a messaging channel attempts disallowed local CLI/Ollama routing."""


class LocalModeUnavailableError(RuntimeError):
    """Raised when portal selects local processing and local Ollama/CLI is offline (no silent fallback)."""


class ConcurrencyLockError(RuntimeError):
    """Raised when a session is actively locked by another concurrent message execution."""


class RegistrationProtocolError(ValueError):
    """Raised when grievance registration is attempted out of order or before barrier clearance."""


@dataclass(frozen=True)
class UnifiedIntakeEnvelope:
    session_id: str
    channel: ChannelName
    message_id: str
    citizen_id: str | None
    message_text: str
    source_language: str
    processing_mode: ProcessingMode
    intake_mode: IntakeMode
    artifact_ids: tuple[str, ...] = ()
    action: str = "message"
    provider_reply_context: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.session_id.strip():
            raise ValueError("session_id is required")
        if not self.message_id.strip():
            raise ValueError("message_id is required")
        if self.channel not in {"telegram", "gmail", "whatsapp", "web_portal"}:
            raise ValueError(f"Unsupported channel: {self.channel}")
        if self.intake_mode not in {"FREEFORM", "GUIDED"}:
            raise ValueError(f"Unsupported intake_mode: {self.intake_mode}")
        enforce_processing_mode(self.channel, self.processing_mode)


@dataclass(frozen=True)
class UnifiedIntakeResponse:
    session_id: str
    channel: ChannelName
    session_state: str
    intake_mode: IntakeMode
    processing_mode: ProcessingMode
    domain_code: str
    communication_language: str
    reply_text: str
    next_question_key: str | None
    missing_mandatory_fields: tuple[str, ...]
    unresolved_artifact_ids: tuple[str, ...]
    contradictions: tuple[dict[str, Any], ...]
    english_draft: dict[str, Any] | None
    citizen_summary: str | None
    requires_explicit_confirmation: bool = True
    official_grievance_id: str | None = None
    safe_error_code: str | None = None


def enforce_processing_mode(channel: ChannelName, processing_mode: ProcessingMode) -> ProcessingMode:
    """Enforce that messaging channels exclusively use online Sarvam processing."""
    if channel in {"telegram", "gmail", "whatsapp"} and processing_mode != "online":
        raise ChannelIsolationError(
            f"Channel '{channel}' is restricted to online Sarvam processing; local mode is forbidden."
        )
    if processing_mode not in {"online", "local"}:
        raise ValueError(f"Invalid processing_mode: {processing_mode}")
    return processing_mode


def route_evidence_queue(channel: ChannelName, requested_mode: ProcessingMode) -> dict[str, str]:
    """Determine isolated Workflow 04 queue and provider credentials without silent fallback."""
    mode = enforce_processing_mode(channel, requested_mode)
    if mode == "online":
        return {
            "queue": "online_sarvam",
            "processing_mode": "online",
            "llm_credential": "CIPHER Sarvam LLM",
            "voice_credential": "CIPHER Sarvam Voice",
            "document_credential": "CIPHER Sarvam Document",
            "vision_credential": "CIPHER Sarvam Vision",
            "translation_credential": "CIPHER Sarvam Translation",
        }
    return {
        "queue": "local_cli",
        "processing_mode": "local",
        "cli_entrypoint": "python -m app.evidence.cli --mode extract",
        "local_llm": "ollama:qwen3:8b",
        "local_vision": "ollama:glm-ocr:latest",
    }


def validate_state_transition(from_state: str, to_state: str) -> None:
    """Validate 11-state grievance session transitions."""
    if from_state not in SESSION_STATES or to_state not in SESSION_STATES:
        raise ValueError(f"Unknown session state transition: {from_state} -> {to_state}")
    if from_state == to_state:
        return
    if to_state not in VALID_SESSION_TRANSITIONS.get(from_state, set()):
        raise RegistrationProtocolError(f"Invalid state transition: {from_state} -> {to_state}")


def strip_gmail_quoted_reply(body_text: str) -> str:
    """Remove quoted previous-thread content from Gmail replies while keeping original text separate."""
    cleaned = body_text or ""
    for pat in _GMAIL_QUOTE_MARKERS:
        m = pat.search(cleaned)
        if m:
            cleaned = cleaned[: m.start()]
    cleaned = _QUOTED_LINE_RE.sub("", cleaned)
    return "\n".join(line.rstrip() for line in cleaned.splitlines()).strip()


def is_automated_email_sender(sender: str, headers: dict[str, str] | None = None) -> bool:
    """Detect automated bounces, auto-replies, and system notifications."""
    if _AUTO_SENDER_RE.search(sender or ""):
        return True
    hdrs = {k.lower(): v for k, v in (headers or {}).items()}
    auto_submitted = (hdrs.get("auto-submitted") or "").strip().lower()
    if auto_submitted and auto_submitted != "no":
        return True
    if hdrs.get("x-autoreply") or hdrs.get("x-autorespond"):
        return True
    return False


def build_storage_object_key(channel: str, session_id: str, artifact_id: str, ext: str, now: datetime | None = None) -> str:
    """Construct PII-free Supabase Storage object path: {channel}/{YYYY-MM}/{session_id}/{random_artifact_id}.{ext}."""
    dt = now or datetime.now(timezone.utc)
    safe_chan = re.sub(r"[^a-z0-9_-]", "", channel.lower()) or "unknown"
    safe_sess = re.sub(r"[^A-Za-z0-9_-]", "_", session_id)[:64]
    safe_art = re.sub(r"[^A-Za-z0-9_-]", "", artifact_id)[:64]
    safe_ext = re.sub(r"[^a-z0-9]", "", ext.lower().lstrip(".")) or "bin"
    return f"{safe_chan}/{dt.strftime('%Y-%m')}/{safe_sess}/{safe_art}.{safe_ext}"


def get_domain_field_specs(domain_code: str) -> list[dict[str, str]]:
    """Return merged versioned schema fields for common + domain-specific requirements."""
    specs = [dict(x) for x in COMMON_FIELD_SPECS]
    extra = DOMAIN_SPECIFIC_FIELDS.get(domain_code, ())
    seen = {x["key"] for x in specs}
    for item in extra:
        if item["key"] not in seen:
            specs.append(dict(item))
            seen.add(item["key"])
    return specs


def classify_domain_from_text(text: str) -> str:
    """Authoritative 4-category domain classifier (CYBERCRIME, ONLINE_FRAUD, WOMEN_SAFETY, CHILD_SAFETY, or OUT_OF_SCOPE)."""
    res = classify_four_category_deterministic(text or "")
    if not res.is_supported or res.classification_status == "OUT_OF_SCOPE":
        return "OUT_OF_SCOPE"
    return res.primary_category or "CLARIFICATION_REQUIRED"


def check_evidence_completion_barrier(artifacts: list[dict[str, Any]]) -> tuple[bool, list[str], list[str]]:
    """Verify whether all submitted artifacts are resolved (block final draft if any PENDING/PROCESSING)."""
    blocking: list[str] = []
    manual_or_failed: list[str] = []
    for art in artifacts:
        aid = str(art.get("artifact_id") or art.get("evidence_id") or "unknown")
        st = str(art.get("artifact_status") or art.get("processing_status") or "PENDING").upper()
        if st in {"PENDING", "QUEUED", "PROCESSING"}:
            blocking.append(aid)
        elif st in {"FAILED_RETRYABLE", "UNSUPPORTED", "NEEDS_MANUAL_REVIEW"}:
            manual_or_failed.append(aid)
    return len(blocking) == 0, blocking, manual_or_failed


def merge_and_detect_contradictions(
    existing_fields: dict[str, dict[str, Any]],
    new_values: dict[str, Any],
    *,
    source: str,
    source_artifact_id: str | None = None,
) -> tuple[dict[str, dict[str, Any]], list[dict[str, Any]], bool]:
    """Merge extracted/supplied field values, preserving conflicts and both original values."""
    merged = {k: dict(v) for k, v in existing_fields.items()}
    contradictions: list[dict[str, Any]] = []
    changed = False

    for key, raw_val in new_values.items():
        if raw_val is None or str(raw_val).strip() == "":
            continue
        val_str = str(raw_val).strip()
        sens = detect_and_redact_sensitive_input(val_str, current_question_key=key)
        if sens.detected:
            val_str = sens.redacted_text

        prev = merged.get(key)
        if prev and prev.get("value_status") == "PROVIDED":
            prev_val = str(prev.get("value_text") or "").strip()
            if prev_val and prev_val.lower() != val_str.lower() and source != "citizen_correction":
                originals = list(prev.get("original_values") or [{"value": prev_val, "source": prev.get("source", "citizen")}])
                originals.append({"value": val_str, "source": source, "artifact_id": source_artifact_id})
                merged[key] = {
                    **prev,
                    "value_status": "CONFLICTING",
                    "original_values": originals,
                    "provenance": {"latest_source": source, "artifact_id": source_artifact_id},
                }
                contradictions.append({"field_key": key, "values": originals})
                changed = True
                continue
            if prev_val.lower() == val_str.lower():
                continue

        merged[key] = {
            "value_text": val_str,
            "value_status": "PROVIDED",
            "source": source,
            "source_artifact_id": source_artifact_id,
            "original_values": [{"value": val_str, "source": source, "artifact_id": source_artifact_id}],
        }
        changed = True

    return merged, contradictions, changed


def compute_missing_fields(domain_code: str, fields_map: dict[str, dict[str, Any]]) -> list[dict[str, str]]:
    """Return mandatory/conflicting fields that remain unresolved."""
    missing: list[dict[str, str]] = []
    for spec in get_domain_field_specs(domain_code):
        entry = fields_map.get(spec["key"]) or {}
        st = entry.get("value_status")
        if st == "CONFLICTING":
            missing.append({"key": spec["key"], "reason": "CONFLICTING", "prompt": f"Please clarify {spec['key']}: {spec['prompt']}"})
        elif spec["level"] == "mandatory" and st not in {"PROVIDED", "UNAVAILABLE", "DECLINED", "NOT_APPLICABLE"}:
            missing.append({"key": spec["key"], "reason": "MISSING_MANDATORY", "prompt": spec["prompt"]})
    return missing


def verify_local_processing_available(ollama_reachable: bool) -> None:
    """Enforce no silent fallback when local mode is selected."""
    if not ollama_reachable:
        raise LocalModeUnavailableError(
            "Local AI mode was selected, but Ollama / local extraction runtime is unavailable. "
            "Pending work has been preserved without falling back to online Sarvam."
        )


def check_registration_preconditions(
    session_state: str,
    domain_code: str,
    fields_map: dict[str, dict[str, Any]],
    artifacts: list[dict[str, Any]],
    explicit_confirmation: bool,
    already_registered_grievance_id: str | None = None,
) -> dict[str, Any]:
    """Strict atomic gate executed inside registration flow (returns existing ID on idempotent retry)."""
    if already_registered_grievance_id:
        return {"ok": True, "already_registered": True, "grievance_id": already_registered_grievance_id}
    if not explicit_confirmation:
        raise RegistrationProtocolError("Explicit citizen confirmation is required before registration.")
    if session_state == "OUT_OF_SCOPE" or str(domain_code).upper() == "OUT_OF_SCOPE":
        raise RegistrationProtocolError("Out-of-scope complaint cannot be registered through CIPHER.")
    if session_state != "AWAITING_CONFIRMATION":
        raise RegistrationProtocolError(
            f"Cannot register grievance from state '{session_state}'; must be AWAITING_CONFIRMATION."
        )
    barrier_ok, blocking, _ = check_evidence_completion_barrier(artifacts)
    if not barrier_ok:
        raise RegistrationProtocolError(f"Artifacts still pending/processing: {', '.join(blocking)}")
    missing = compute_missing_fields(domain_code, fields_map)
    if missing:
        raise RegistrationProtocolError(f"Unresolved mandatory/conflicting fields: {[m['key'] for m in missing]}")
    return {"ok": True, "already_registered": False}


def sanitize_error_for_log(raw_error: str) -> str:
    """Strip any API keys, tokens, or Postgres URLs before saving failure logs."""
    return _SECRET_LEAK_RE.sub("[REDACTED_SECRET]", (raw_error or "")[:500])


def build_channel_outbox_record(
    *,
    outbox_id: str,
    grievance_id: str,
    conversation_id: str,
    channel: ChannelName,
    recipient_ref: str,
    reply_context: dict[str, Any],
    language_code: str,
) -> dict[str, Any]:
    """Create deterministic idempotent notification outbox payload for originating channel."""
    ack_text = (
        f"Your grievance has been officially registered under CIPHER Reference ID {grievance_id}. "
        "Note: A CIPHER grievance reference is not an official police FIR."
    )
    idem_key = f"reg_ack:{grievance_id}:{channel}"
    return {
        "outbox_id": outbox_id,
        "grievance_id": grievance_id,
        "conversation_id": conversation_id,
        "channel": channel,
        "recipient_ref": recipient_ref,
        "reply_context_json": json.dumps(reply_context, sort_keys=True),
        "payload_json": json.dumps({"grievance_id": grievance_id, "language_code": language_code, "message": ack_text}),
        "idempotency_key": idem_key,
        "status": "PENDING",
    }


def compute_operational_metrics(
    *,
    sessions: list[dict[str, Any]],
    artifact_jobs: list[dict[str, Any]],
    outbox_items: list[dict[str, Any]],
    latencies_ms: list[float],
) -> dict[str, Any]:
    """Compute secret-free operational monitoring metrics."""
    active_sessions = sum(1 for s in sessions if s.get("session_state") not in {"SUBMITTED", "CANCELLED"})
    pending_citizen_responses = sum(
        1 for s in sessions if s.get("session_state") in {"AWAITING_DETAILS", "AWAITING_MORE_EVIDENCE", "AWAITING_REVIEW", "AWAITING_CONFIRMATION"}
    )
    registered_grievances = sum(1 for s in sessions if s.get("session_state") == "SUBMITTED")
    pending_artifacts = sum(1 for j in artifact_jobs if j.get("artifact_status") in {"PENDING", "PROCESSING"})
    failed_artifacts = sum(1 for j in artifact_jobs if j.get("artifact_status") in {"FAILED_RETRYABLE", "NEEDS_MANUAL_REVIEW"})
    local_failures = sum(1 for j in artifact_jobs if j.get("processing_mode") == "local" and j.get("artifact_status") == "FAILED_RETRYABLE")
    notification_failures = sum(1 for o in outbox_items if o.get("status") == "FAILED")
    avg_latency = round(sum(latencies_ms) / len(latencies_ms), 2) if latencies_ms else 0.0

    sarvam_by_service: dict[str, int] = {}
    for j in artifact_jobs:
        if j.get("processing_mode") == "online":
            prov = str(j.get("provider_name") or "sarvam")
            sarvam_by_service[prov] = sarvam_by_service.get(prov, 0) + 1

    return {
        "active_intake_sessions": active_sessions,
        "pending_artifacts": pending_artifacts,
        "failed_artifact_jobs": failed_artifacts,
        "average_processing_latency_ms": avg_latency,
        "sarvam_consumption_by_service": sarvam_by_service,
        "local_model_failures": local_failures,
        "retry_counts": sum(int(j.get("attempt_count") or 0) for j in artifact_jobs),
        "pending_citizen_responses": pending_citizen_responses,
        "registered_grievances": registered_grievances,
        "notification_failures": notification_failures,
    }


def compute_snapshot_digest(fields_map: dict[str, Any], artifact_ids: list[str]) -> str:
    """Deterministic digest binding explicit confirmation to current draft revision & artifacts."""
    canonical = json.dumps({"fields": fields_map, "artifacts": sorted(artifact_ids)}, sort_keys=True)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


# ---------------------------------------------------------------------------
# Canonical Guided / Freeform Completeness Validator & Orchestrator Helpers
# ---------------------------------------------------------------------------

MANDATORY_REGISTRATION_FIELDS: tuple[dict[str, str], ...] = (
    {
        "key": "incident_description",
        "label": "Problem description",
        "prompt": "What problem are you facing? Please describe what happened.",
    },
    {
        "key": "location",
        "label": "Location and nearby landmark",
        "prompt": "Where exactly is this problem occurring? Please share the area, road or building name, and a nearby landmark.",
    },
    {
        "key": "incident_duration",
        "label": "Issue duration or date",
        "prompt": "Since when have you been facing this problem?",
    },
    {
        "key": "requested_resolution",
        "label": "Requested resolution",
        "prompt": "What action would you like the concerned department to take?",
    },
    {
        "key": "citizen_name",
        "label": "Your full name",
        "prompt": "What is your full name for the grievance record?",
    },
    {
        "key": "citizen_phone",
        "label": "Contact mobile number",
        "prompt": "What mobile number should the concerned department use to contact you about this complaint?",
    },
)

OPTIONAL_GRIEVANCE_FIELDS: tuple[str, ...] = (
    "category",
    "responsible_department",
    "impact",
    "citizen_email",
    "supporting_evidence",
)

_PHONE_RE = re.compile(r"(?:\+?91[\s-]?)?([6-9](?:[\s-]?\d){9})\b")
_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_DURATION_RE = re.compile(
    r"(?:for\s+the\s+past|for|since|past|last|from|on)\s+(\d+\s+(?:day|days|week|weeks|month|months|year|years)|\d{1,2}\s+(?:January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{4}|yesterday|today|\d{1,2}[/-]\d{1,2}[/-]\d{2,4})",
    re.IGNORECASE,
)
_PAUSE_RE = re.compile(
    r"\b(not\s+now|do\s+not\s+want\s+to\s+file|don'?t\s+want\s+to\s+file|save\s+for\s+later|pause|later)\b",
    re.IGNORECASE,
)
_RESUME_RE = re.compile(
    r"^(?:resume|continue|continue\s+grievance|file\s+my\s+grievance|resume\s+my\s+grievance)$",
    re.IGNORECASE,
)
_CANCEL_RE = re.compile(
    r"\b(cancel\s+grievance|discard\s+draft|delete\s+my\s+draft|cancel\s+my\s+draft)\b",
    re.IGNORECASE,
)
_MISSING_INQUIRY_RE = re.compile(
    r"\b(what\s+(?:more|else|other)?\s*(?:required\s+)?details\s+(?:are\s+)?(?:needed|missing|required)|what\s+is\s+missing|remaining\s+details)\b",
    re.IGNORECASE,
)
_CONFIRM_EXPLICIT_RE = re.compile(r"^(?:confirm\s+and\s+submit|confirm\s+submit|yes,?\s*submit)$", re.IGNORECASE)


_NON_NAME_WORDS = {
    "concerned", "that", "the", "this", "these", "those", "phone", "mobile", "email", "gmail",
    "grievance", "complaint", "stolen", "missing", "misused", "facing", "reporting", "writing",
    "calling", "having", "worried", "willing", "unable", "not", "here", "from", "with", "for",
    "and", "but", "about", "regarding", "near", "yesterday", "today", "please", "help", "register",
    "investigate", "recover", "department", "police", "online", "paytm", "mode", "freeform", "guided",
}


def validate_person_name(raw_name: str) -> tuple[bool, str | None]:
    """Validate that a citizen name is a plausible person name rather than a sentence fragment."""
    cleaned = re.sub(r"\s+", " ", (raw_name or "").strip(" .,;:\"'"))
    if not cleaned or len(cleaned) < 2 or len(cleaned) > 64:
        return False, None
    if "@" in cleaned or re.search(r"\d", cleaned):
        return False, None
    if cleaned.startswith("/") or cleaned.lower().startswith(("mode:", "confirm:", "lang:")):
        return False, None
    words = cleaned.split()
    if len(words) > 4:
        return False, None
    low_words = [w.lower().strip(".,") for w in words]
    if any(w in _NON_NAME_WORDS for w in low_words):
        return False, None
    if re.search(r"[@#$%^&*+=<>/\\|_~`{}\[\]()!?,;:]", cleaned):
        return False, None
    if not all(any(ch.isalpha() for ch in w) for w in words):
        return False, None
    return True, cleaned


def validate_incident_description(raw_desc: str) -> tuple[bool, str | None]:
    """Validate that incident_description is a genuine grievance narrative rather than contact metadata."""
    cleaned = re.sub(r"\s+", " ", (raw_desc or "").strip())
    if not cleaned or len(cleaned) < 15:
        return False, None
    if cleaned.startswith("/") or cleaned.lower().startswith(("mode:", "confirm:", "lang:")):
        return False, None
    if re.match(r"^(?:give|show|send|view|check)\s+(?:me\s+)?(?:my\s+)?(?:grievance|griviance|complaint|summary|draft|details)\b", cleaned, re.IGNORECASE):
        return False, None
    if re.fullmatch(r"[\w.+-]+@[\w-]+\.[\w.-]+", cleaned):
        return False, None
    if re.match(r"^(?:my\s+)?(?:e?-?mail|gmail|phone|mobile|contact|number|name)\s*(?:is|:|-)\s*", cleaned, re.IGNORECASE):
        without_email = _EMAIL_RE.sub("", cleaned)
        without_phone = _PHONE_RE.sub("", without_email)
        if len(without_phone.split()) < 6:
            return False, None
    if _EMAIL_RE.search(cleaned) and len(_EMAIL_RE.sub("", cleaned).split()) < 5:
        return False, None
    if len(cleaned.split()) < 3:
        return False, None
    return True, cleaned


def validate_citizen_email(raw_email: str) -> tuple[bool, str | None]:
    """Validate standard email syntax."""
    cleaned = (raw_email or "").strip()
    if not cleaned:
        return True, None
    if re.fullmatch(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", cleaned):
        return True, cleaned
    return False, None


def validate_citizen_phone(raw_phone: str) -> tuple[bool, str | None]:
    """Validate Indian 10-digit mobile number (optional +91 prefix)."""
    cleaned = re.sub(r"[\s()-]+", "", raw_phone or "")
    m = re.search(r"(?:\+?91)?([6-9]\d{9})$", cleaned)
    if not m:
        return False, None
    return True, m.group(1)


def infer_category_and_department(text: str) -> tuple[str, str]:
    """Infer four-category label and recommended agency (intake assessment only)."""
    cls_4 = classify_four_category_deterministic(text or "")
    if not cls_4.is_supported or not cls_4.primary_category:
        return "Out of Scope", "Appropriate External Authority"
    dept_map = {
        "CYBERCRIME": "National Cyber Crime Reporting Portal / State Cyber Cell",
        "ONLINE_FRAUD": "Cyber Financial Fraud Helpline 1930 / Bank & NCRP Cell",
        "WOMEN_SAFETY": "Women Safety Cell / NCW & Local Police (Helpline 181)",
        "CHILD_SAFETY": "Child Protection Unit / Childline 1098 & NCPCR",
    }
    return (
        f"{get_category_label(cls_4.primary_category)}" + (f" – {cls_4.subcategory}" if cls_4.subcategory else ""),
        dept_map.get(cls_4.primary_category, "Concerned Authority"),
    )


def _field_val(fields_map: dict[str, Any], key: str) -> str:
    entry = fields_map.get(key)
    if isinstance(entry, dict):
        return str(entry.get("value_text") or "").strip()
    if entry is None:
        return ""
    return str(entry).strip()


def validate_grievance_completeness(fields_map: dict[str, Any]) -> dict[str, Any]:
    """Single deterministic completeness validator aligned with mandatory registration fields."""
    missing: list[dict[str, str]] = []
    invalid: list[dict[str, str]] = []
    captured: dict[str, str] = {}

    for spec in MANDATORY_REGISTRATION_FIELDS:
        key = spec["key"]
        val = _field_val(fields_map, key)
        if not val:
            missing.append({"key": key, "label": spec["label"], "prompt": spec["prompt"], "reason": "MISSING_MANDATORY"})
            continue
        if key == "incident_description":
            ok_desc, norm_desc = validate_incident_description(val)
            if not ok_desc:
                invalid.append(
                    {
                        "key": key,
                        "label": spec["label"],
                        "prompt": "Your grievance description appears incomplete or contains contact details instead of the issue. Could you briefly describe what happened?",
                        "reason": "INVALID_DESCRIPTION",
                    }
                )
                continue
            captured[key] = norm_desc or val
        elif key == "citizen_name":
            ok_name, norm_name = validate_person_name(val)
            if not ok_name:
                invalid.append(
                    {
                        "key": key,
                        "label": spec["label"],
                        "prompt": "I could not identify your full name from the information provided. Could you please share your full name?",
                        "reason": "INVALID_NAME",
                    }
                )
                continue
            captured[key] = norm_name or val
        elif key == "citizen_phone":
            ok, normalized_phone = validate_citizen_phone(val)
            if not ok:
                invalid.append(
                    {
                        "key": key,
                        "label": spec["label"],
                        "prompt": "That mobile number does not look valid. Please share a 10-digit mobile number (for example, 9876543210).",
                        "reason": "INVALID_FORMAT",
                    }
                )
                continue
            captured[key] = normalized_phone or val
        else:
            captured[key] = val

    for opt_key in OPTIONAL_GRIEVANCE_FIELDS:
        val = _field_val(fields_map, opt_key)
        if val:
            if opt_key == "citizen_email":
                ok_em, norm_em = validate_citizen_email(val)
                if ok_em and norm_em:
                    captured[opt_key] = norm_em
            else:
                captured[opt_key] = val

    unresolved = invalid + missing
    return {
        "is_complete": len(unresolved) == 0,
        "missing_fields": missing,
        "invalid_fields": invalid,
        "unresolved_fields": unresolved,
        "next_question_key": unresolved[0]["key"] if unresolved else None,
        "next_question_prompt": unresolved[0]["prompt"] if unresolved else None,
        "captured_fields": captured,
    }


def extract_structured_fields_deterministic(
    text: str,
    *,
    current_question_key: str | None = None,
) -> dict[str, str]:
    """Extract labeled, contact, and single-turn guided answers without payment-keyword contamination."""
    raw = (text or "").strip()
    if not raw:
        return {}
    out: dict[str, str] = {}

    # 1. Labeled fields (case-insensitive)
    label_patterns = {
        "category": r"(?:^|\n)\s*\*{0,2}Grievance\s+Category\s*:?\*{0,2}\s*(.+)",
        "location": r"(?:^|\n)\s*\*{0,2}Location\s*:?\*{0,2}\s*(.+)",
        "incident_duration": r"(?:^|\n)\s*\*{0,2}(?:Issue\s+Duration|Duration|Since\s+When)\s*:?\*{0,2}\s*(.+)",
        "responsible_department": r"(?:^|\n)\s*\*{0,2}Responsible\s+Department\s*:?\*{0,2}\s*(.+)",
        "requested_resolution": r"(?:^|\n|\.\s+)\s*\*{0,2}Requested\s+Resolution\s*:?\*{0,2}\s*(.+)",
        "citizen_name": r"(?:^|\n)\s*\*{0,2}(?:Name|Full\s+Name)\s*:?\*{0,2}\s*(.+)",
        "citizen_email": r"(?:^|\n)\s*\*{0,2}Email\s*:?\*{0,2}\s*(.+)",
    }
    for field_key, pat in label_patterns.items():
        m = re.search(pat, raw, re.IGNORECASE)
        if m and m.group(1).strip():
            out[field_key] = m.group(1).strip().rstrip(".")

    # 2. Contact extraction (phone & optional email)
    pm = _PHONE_RE.search(raw)
    if pm:
        out["citizen_phone"] = re.sub(r"[\s-]+", "", pm.group(1))
    em = _EMAIL_RE.search(raw)
    if em:
        out["citizen_email"] = em.group(0)

    # 3. Name heuristics when explicitly stated ("my name is ...") or as guided answer — never sentence fragments
    if "citizen_name" not in out:
        nm = re.search(r"(?:my\s+name\s+is|full\s+name\s*[-:]|name\s*[-:])\s*([A-Z][A-Za-z .'-]{1,60})", raw, re.IGNORECASE)
        if nm:
            candidate = re.split(r"[.,;\n]|\b(?:phone|mobile|email|gmail|number)\b", nm.group(1), flags=re.IGNORECASE)[0].strip()
            ok_name, norm_name = validate_person_name(candidate)
            if ok_name and norm_name:
                out["citizen_name"] = norm_name
        elif current_question_key == "citizen_name" and not pm and not em:
            ok_name, norm_name = validate_person_name(raw)
            if ok_name and norm_name:
                out["citizen_name"] = norm_name

    # 4. Natural-language duration extraction
    if "incident_duration" not in out:
        dm = _DURATION_RE.search(raw)
        if dm:
            out["incident_duration"] = dm.group(1).strip()

    # 5. Natural-language location extraction
    if "location" not in out:
        lm = re.search(r"\b(?:from|in|at|near)\s+([A-Z][A-Za-z0-9 ,.-]{2,80}?)(?=\s*(?:,|for\s+the\s+past|\.|have\s+not|has\s+not|$))", raw)
        if lm and len(raw) > 25:
            out["location"] = lm.group(1).strip(" ,.")

    # 6. Natural-language requested resolution extraction
    if "requested_resolution" not in out:
        rm = re.search(r"\b(?:request(?:ing)?(?:\s+the\s+[A-Za-z ]+)?\s+to|please)\s+([^.\n]{8,160})", raw, re.IGNORECASE)
        if rm and "begin the grievance intake" not in rm.group(1).lower():
            out["requested_resolution"] = rm.group(1).strip(" .")

    # 7. Guided single-turn assignment for the active pending question (never overwrite description with contact-only input)
    if current_question_key and current_question_key not in out:
        if current_question_key == "incident_description":
            ok_desc, norm_desc = validate_incident_description(raw)
            if ok_desc and norm_desc and not em and not pm:
                out["incident_description"] = norm_desc
        elif current_question_key in {"location", "incident_duration", "requested_resolution"}:
            out[current_question_key] = raw
        elif current_question_key == "citizen_phone":
            out["citizen_phone"] = raw

    # 8. Long natural-language narrative sets incident_description if valid and not contact-only
    if "incident_description" not in out:
        ok_desc, norm_desc = validate_incident_description(raw)
        if ok_desc and norm_desc and len(raw) >= 45 and not (pm and len(raw) < 90) and not (em and len(raw) < 90):
            out["incident_description"] = norm_desc

    # 9. Infer category & responsible department when grievance text exists
    basis = out.get("incident_description") or (raw if len(raw) >= 35 else "")
    if basis:
        cat, dept = infer_category_and_department(basis)
        out.setdefault("category", cat)
        out.setdefault("responsible_department", dept)

    return out


def build_grievance_review_summary(fields_map: dict[str, Any]) -> str:
    """Format a clear citizen-facing Grievance Summary before explicit confirmation."""
    comp = validate_grievance_completeness(fields_map)
    c = comp["captured_fields"]
    lines = [
        "Grievance Summary",
        f"- Problem: {c.get('incident_description', '')}",
        f"- Category: {c.get('category', 'General Public Grievance')}",
        f"- Location: {c.get('location', '')}",
        f"- Issue duration: {c.get('incident_duration', '')}",
    ]
    if c.get("impact"):
        lines.append(f"- Impact: {c['impact']}")
    lines.extend(
        [
            f"- Responsible department: {c.get('responsible_department', 'Concerned Grievance Redressal Officer')}",
            f"- Requested resolution: {c.get('requested_resolution', '')}",
            f"- Citizen name: {c.get('citizen_name', '')}",
            f"- Contact number: {c.get('citizen_phone', '')}",
            f"- Email: {c.get('citizen_email') or 'Optional — not provided'}",
            f"- Supporting evidence: {c.get('supporting_evidence') or 'Optional — not provided'}",
            "",
            "Please review the details above and choose Confirm and Submit to register this grievance.",
        ]
    )
    return "\n".join(lines)


def build_contextual_question(
    completeness: dict[str, Any],
    *,
    newly_captured_labels: list[str] | None = None,
    prefix: str = "",
) -> str:
    """Build a single natural, jargon-free contextual question for the next unresolved field."""
    parts: list[str] = []
    if prefix:
        parts.append(prefix.strip())
    elif newly_captured_labels:
        parts.append(f"Thank you. I have recorded your {', '.join(newly_captured_labels)}.")

    next_prompt = completeness.get("next_question_prompt")
    if next_prompt:
        parts.append(next_prompt)
    return "\n\n".join(parts)


def process_grievance_turn(
    *,
    message_text: str,
    intake_mode: IntakeMode = "FREEFORM",
    session_state: str = "NEW",
    draft_status: str = "ACTIVE",
    existing_fields: dict[str, dict[str, Any]] | None = None,
    current_question_key: str | None = None,
    llm_extracted: dict[str, Any] | None = None,
    source: str = "citizen",
) -> dict[str, Any]:
    """Authoritative turn processor shared across Telegram and backend tests."""
    raw = (message_text or "").strip()
    fields = {k: dict(v) for k, v in (existing_fields or {}).items()}
    mode: IntakeMode = "GUIDED" if str(intake_mode).upper() == "GUIDED" else "FREEFORM"

    # 1. Explicit mode-selection callbacks
    if raw == "mode:guided":
        mode = "GUIDED"
        comp = validate_grievance_completeness(fields)
        if comp["is_complete"]:
            return {
                "intake_mode": mode,
                "session_state": "AWAITING_CONFIRMATION",
                "draft_status": "ACTIVE",
                "fields": fields,
                "current_question_key": None,
                "completeness": comp,
                "reply_text": build_grievance_review_summary(fields),
                "show_review_buttons": True,
                "should_register": False,
            }
        return {
            "intake_mode": mode,
            "session_state": "AWAITING_DETAILS",
            "draft_status": "ACTIVE",
            "fields": fields,
            "current_question_key": comp["next_question_key"],
            "completeness": comp,
            "reply_text": f"Guided Grievance Registration selected.\n\n{comp['next_question_prompt']}",
            "show_review_buttons": False,
            "should_register": False,
        }

    if raw == "mode:freeform":
        mode = "FREEFORM"
        comp = validate_grievance_completeness(fields)
        return {
            "intake_mode": mode,
            "session_state": "AWAITING_DETAILS",
            "draft_status": "ACTIVE",
            "fields": fields,
            "current_question_key": comp["next_question_key"],
            "completeness": comp,
            "reply_text": (
                "Explain My Grievance selected.\n\n"
                "Please describe your grievance in your own words, including what happened, "
                "where it occurred, since when, and what action you are requesting."
            ),
            "show_review_buttons": False,
            "should_register": False,
        }

    # 2. Sensitive-credential guard BEFORE any extraction/intent routing
    sens = detect_and_redact_sensitive_input(raw, current_question_key=current_question_key)
    if sens.detected:
        comp = validate_grievance_completeness(fields)
        pending_q = comp.get("next_question_prompt") or "Please review your grievance summary above."
        return {
            "intake_mode": mode,
            "session_state": session_state if session_state != "NEW" else "AWAITING_DETAILS",
            "draft_status": draft_status,
            "fields": fields,
            "current_question_key": comp["next_question_key"],
            "completeness": comp,
            "sensitive_credential_detected": True,
            "reply_text": (
                "For your safety, please do not share PINs, OTPs, passwords, or other private credentials. "
                "I have ignored that information. We can continue with your grievance.\n\n"
                f"{pending_q}"
            ),
            "show_review_buttons": False,
            "should_register": False,
        }

    # 3. Pause / Save for Later
    if raw == "confirm:pause" or _PAUSE_RE.search(raw):
        comp = validate_grievance_completeness(fields)
        return {
            "intake_mode": mode,
            "session_state": "AWAITING_DETAILS",
            "draft_status": "PAUSED",
            "fields": fields,
            "current_question_key": comp["next_question_key"],
            "completeness": comp,
            "reply_text": "Your grievance draft has been saved. You can resume anytime by sending 'File my grievance' or 'Resume'.",
            "show_review_buttons": False,
            "should_register": False,
        }

    # 4. Explicit Cancellation
    if _CANCEL_RE.search(raw):
        comp = validate_grievance_completeness(fields)
        return {
            "intake_mode": mode,
            "session_state": "CANCELLED",
            "draft_status": "CANCELLED",
            "fields": fields,
            "current_question_key": None,
            "completeness": comp,
            "reply_text": "Your grievance draft has been cancelled. Send /start whenever you wish to begin a new grievance.",
            "show_review_buttons": False,
            "should_register": False,
        }

    # 5. Resume / "File my grievance" (never constitutes registration consent!)
    if raw == "confirm:resume" or _RESUME_RE.match(raw):
        comp = validate_grievance_completeness(fields)
        if comp["is_complete"]:
            return {
                "intake_mode": mode,
                "session_state": "AWAITING_CONFIRMATION",
                "draft_status": "ACTIVE",
                "fields": fields,
                "current_question_key": None,
                "completeness": comp,
                "reply_text": build_grievance_review_summary(fields),
                "show_review_buttons": True,
                "should_register": False,
            }
        return {
            "intake_mode": mode,
            "session_state": "AWAITING_DETAILS",
            "draft_status": "ACTIVE",
            "fields": fields,
            "current_question_key": comp["next_question_key"],
            "completeness": comp,
            "reply_text": build_contextual_question(
                comp,
                prefix="Welcome back. I have restored your saved grievance draft.",
            ),
            "show_review_buttons": False,
            "should_register": False,
        }

    # 6. Edit Details callback
    if raw == "confirm:edit":
        comp = validate_grievance_completeness(fields)
        return {
            "intake_mode": mode,
            "session_state": "AWAITING_DETAILS",
            "draft_status": "ACTIVE",
            "fields": fields,
            "current_question_key": "edit_choice",
            "completeness": comp,
            "reply_text": "Sure. Please tell me which detail you would like to update (for example: Location, Duration, Resolution, Name, or Mobile number) and the new value.",
            "show_review_buttons": False,
            "should_register": False,
        }

    # 7. Explicit Confirmation Gate
    if raw == "confirm:submit" or (session_state == "AWAITING_CONFIRMATION" and _CONFIRM_EXPLICIT_RE.match(raw)):
        comp = validate_grievance_completeness(fields)
        if not comp["is_complete"]:
            return {
                "intake_mode": mode,
                "session_state": "AWAITING_DETAILS",
                "draft_status": "ACTIVE",
                "fields": fields,
                "current_question_key": comp["next_question_key"],
                "completeness": comp,
                "reply_text": build_contextual_question(comp, prefix="Some required information is still missing before registration."),
                "show_review_buttons": False,
                "should_register": False,
            }
        return {
            "intake_mode": mode,
            "session_state": "AWAITING_CONFIRMATION",
            "draft_status": "ACTIVE",
            "fields": fields,
            "current_question_key": None,
            "completeness": comp,
            "reply_text": "Submitting your confirmed grievance...",
            "show_review_buttons": False,
            "should_register": True,
        }

    # 8. Missing-field inquiry ("What more required details are needed?")
    if _MISSING_INQUIRY_RE.search(raw):
        comp = validate_grievance_completeness(fields)
        if comp["is_complete"]:
            return {
                "intake_mode": mode,
                "session_state": "AWAITING_CONFIRMATION",
                "draft_status": "ACTIVE",
                "fields": fields,
                "current_question_key": None,
                "completeness": comp,
                "reply_text": build_grievance_review_summary(fields),
                "show_review_buttons": True,
                "should_register": False,
            }
        missing_list = "\n".join(f"- {m['label']}" for m in comp["unresolved_fields"])
        return {
            "intake_mode": mode,
            "session_state": "AWAITING_DETAILS",
            "draft_status": "ACTIVE",
            "fields": fields,
            "current_question_key": comp["next_question_key"],
            "completeness": comp,
            "reply_text": f"Here are the remaining details needed for your grievance:\n{missing_list}\n\n{comp['next_question_prompt']}",
            "show_review_buttons": False,
            "should_register": False,
        }

    # 9. Extract fields (deterministic + LLM) and merge with existing draft
    det = extract_structured_fields_deterministic(raw, current_question_key=current_question_key)
    combined: dict[str, Any] = dict(det)
    for k, v in (llm_extracted or {}).items():
        if v is not None and str(v).strip() and k not in combined:
            combined[k] = str(v).strip()

    # Keep active grievance context: never invent payment_platform from unrelated words like Paytm/Online
    combined.pop("payment_platform", None)

    effective_source = "citizen_correction" if session_state == "AWAITING_CONFIRMATION" else source
    merged, contradictions, _ = merge_and_detect_contradictions(fields, combined, source=effective_source)
    narrative_for_cls = _field_val(merged, "problem_description") or _field_val(merged, "complaint_narrative") or raw
    cls_4 = classify_four_category_deterministic(narrative_for_cls)
    safety = evaluate_safety_triage(narrative_for_cls, primary_category=cls_4.primary_category)
    safety_prefix = f"{safety.emergency_guidance}\n\n" if safety.emergency_guidance else ""

    if not cls_4.is_supported or cls_4.classification_status == "OUT_OF_SCOPE":
        return {
            "intake_mode": mode,
            "session_state": "OUT_OF_SCOPE",
            "draft_status": "OUT_OF_SCOPE",
            "fields": merged,
            "current_question_key": None,
            "classification": cls_4.model_dump(),
            "safety_flags": safety.safety_flags,
            "emergency_guidance": safety.emergency_guidance,
            "contradictions": contradictions,
            "reply_text": get_out_of_scope_message("en"),
            "show_review_buttons": False,
            "should_register": False,
        }

    comp = validate_grievance_completeness(merged)
    if cls_4.primary_category in SUPPORTED_PRIMARY_CATEGORIES:
        cat_comp = validate_category_completeness(
            primary_category=cls_4.primary_category,
            fields_dict={
                "complaint_narrative": narrative_for_cls,
                "incident_date": _field_val(merged, "incident_date"),
                "incident_location": _field_val(merged, "incident_location"),
                "platform_name": _field_val(merged, "platform_name"),
                "payment_platform": _field_val(merged, "payment_platform"),
                "financial_loss_amount": _field_val(merged, "financial_loss_amount"),
                "is_currently_safe": _field_val(merged, "is_currently_safe"),
                "is_child_safe": _field_val(merged, "is_child_safe"),
                "child_context_setting": _field_val(merged, "child_context_setting"),
            },
        )
    else:
        cat_comp = None

    if comp["is_complete"]:
        return {
            "intake_mode": mode,
            "session_state": "AWAITING_CONFIRMATION",
            "draft_status": "ACTIVE",
            "fields": merged,
            "current_question_key": None,
            "completeness": comp,
            "classification": cls_4.model_dump(),
            "category_completeness": cat_comp,
            "safety_flags": safety.safety_flags,
            "emergency_guidance": safety.emergency_guidance,
            "contradictions": contradictions,
            "reply_text": f"{safety_prefix}{build_grievance_review_summary(merged)}",
            "show_review_buttons": True,
            "should_register": False,
        }

    label_map = {s["key"]: s["label"].lower() for s in MANDATORY_REGISTRATION_FIELDS}
    newly_labels = [label_map[k] for k in combined if k in label_map]
    return {
        "intake_mode": mode,
        "session_state": "AWAITING_DETAILS",
        "draft_status": "ACTIVE",
        "fields": merged,
        "current_question_key": comp["next_question_key"],
        "completeness": comp,
        "classification": cls_4.model_dump(),
        "category_completeness": cat_comp,
        "safety_flags": safety.safety_flags,
        "emergency_guidance": safety.emergency_guidance,
        "contradictions": contradictions,
        "reply_text": f"{safety_prefix}{build_contextual_question(comp, newly_captured_labels=newly_labels)}",
        "show_review_buttons": False,
        "should_register": False,
    }


def resolve_authoritative_language_context(
    *,
    selected_code: str | None = None,
    selection_source: str = "explicit_selection",
    selected_at: str | None = None,
) -> dict[str, Any]:
    """Return authoritative language context for Workflow 00/02 and bilingual persistence."""
    from datetime import datetime, timezone

    resolved_code = resolve_language_selection(selected_code or "") or "en-IN"
    meta = LANGUAGE_CATALOG.get(resolved_code, LANGUAGE_CATALOG["en-IN"])
    return {
        "language_code": resolved_code,
        "language_name": meta["name"],
        "native_name": meta["native"],
        "selection_source": selection_source,
        "selected_at": selected_at or datetime.now(timezone.utc).isoformat(),
        "translation_model": "mayura:v1" if resolved_code != "ur-IN" else "sarvam-translate:v1",
        "llm_model": "sarvam-105b-conversations",
    }


def apply_language_switch_to_session(
    *,
    session_fields: dict[str, Any],
    original_complaint_text: str,
    normalized_complaint_text: str,
    new_language_code: str,
    session_state: str,
    current_question_key: str | None,
    source_language_code: str = "mr-IN",
) -> dict[str, Any]:
    """Switch citizen language mid-session without losing draft fields or original-language text."""
    ctx = resolve_authoritative_language_context(selected_code=new_language_code, selection_source="mid_session_switch")
    comp = validate_grievance_completeness(session_fields)
    return {
        "language_context": ctx,
        "fields": dict(session_fields),
        "original_complaint_text": original_complaint_text,
        "original_source_language": source_language_code,
        "normalized_complaint_text": normalized_complaint_text,
        "session_state": "AWAITING_CONFIRMATION" if comp["is_complete"] and session_state == "AWAITING_CONFIRMATION" else session_state,
        "current_question_key": None if comp["is_complete"] else (current_question_key or comp["next_question_key"]),
        "requires_review_regeneration": comp["is_complete"] or session_state == "AWAITING_CONFIRMATION",
        "draft_preserved": True,
    }


def build_bilingual_grievance_payload(
    *,
    citizen_language_code: str,
    original_text: str,
    normalized_english_text: str,
    structured_fields: dict[str, Any],
    translation_provenance: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Construct the bilingual registration payload keeping citizen language primary and English derived."""
    ctx = resolve_authoritative_language_context(selected_code=citizen_language_code)
    primary_text = (original_text or "").strip() or (normalized_english_text or "").strip()
    derived_english = (normalized_english_text or "").strip() or primary_text
    return {
        "language": ctx["language_name"],
        "language_code": ctx["language_code"],
        "description": primary_text,
        "original_text": primary_text,
        "normalized_text": derived_english,
        "structured_grievance": structured_fields,
        "provenance": {
            "language_context": ctx,
            "translation_provenance": translation_provenance or {},
        },
    }


__all__ = [
    "ARTIFACT_STATUSES",
    "COMMON_FIELD_SPECS",
    "ChannelIsolationError",
    "ConcurrencyLockError",
    "DOMAIN_SCHEMA_VERSION",
    "DOMAIN_SPECIFIC_FIELDS",
    "FAILURE_CATEGORIES",
    "FIELD_VALUE_STATUSES",
    "LANGUAGE_CATALOG",
    "LocalModeUnavailableError",
    "RegistrationProtocolError",
    "SESSION_STATES",
    "UnifiedIntakeEnvelope",
    "UnifiedIntakeResponse",
    "VALID_SESSION_TRANSITIONS",
    "build_channel_outbox_record",
    "build_storage_object_key",
    "check_evidence_completion_barrier",
    "check_registration_preconditions",
    "classify_domain_from_text",
    "compute_missing_fields",
    "compute_operational_metrics",
    "compute_snapshot_digest",
    "enforce_processing_mode",
    "get_domain_field_specs",
    "get_language_capability",
    "is_automated_email_sender",
    "merge_and_detect_contradictions",
    "resolve_language_selection",
    "route_evidence_queue",
    "sanitize_error_for_log",
    "strip_gmail_quoted_reply",
    "validate_state_transition",
    "verify_local_processing_available",
]
