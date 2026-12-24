"""Dynamic LLM-driven batch completion engine for all 14 CIPHER Cybercrime subcategories.

Zero hardcoded question sentences or scripts: the LLM receives the active SubcategoryBlueprint's
field metadata, current draft state, provenance, conflicts, and asked-field history, and dynamically
produces ONE consolidated multilingual follow-up message covering related missing fields.
"""

from __future__ import annotations

import json
import re
import time
from typing import TYPE_CHECKING, Any

from pydantic import ValidationError

from app.ai_runtime.model_manager import AIRuntimeManager
from app.config import Settings
from app.governance.control_plane import NodeDisabledError, check_control_plane_node
from app.governance.security import sanitize_untrusted_text

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncSession
from app.intake.cybercrime.evaluator import evaluate_cybercrime_completion, select_batch_fields
from app.intake.cybercrime.registry import EXACT_CYBERCRIME_CODES, get_cybercrime_blueprint
from app.intake.cybercrime.schema_types import (
    CompletionReadiness,
    DynamicCompletionLLMOutput,
    FieldConflict,
    FieldProvenanceEntry,
    NCRPReportingPackage,
    SubcategoryBlueprint,
    TransactionRecord,
)
from app.notifications.i18n import resolve_language
from app.test_intake.sarvam_client import SarvamAPIError, SarvamClient

_THINK_RE = re.compile(r"<think>.*?</think>", flags=re.DOTALL | re.IGNORECASE)
_FENCE_RE = re.compile(r"^```(?:json)?\s*|\s*```$", flags=re.IGNORECASE)
_FORBIDDEN_SECRET_PATTERNS = re.compile(
    r"\b(share|provide|send|enter|tell me)\s+(?:your\s+)?(?:otp|upi\s*pin|atm\s*pin|mpin|cvv|password|seed\s*phrase|private\s*key)\b",
    re.IGNORECASE,
)


def _clean_json_text(raw: str) -> str:
    txt = _THINK_RE.sub("", raw or "").strip()
    txt = _FENCE_RE.sub("", txt).strip()
    start = txt.find("{")
    end = txt.rfind("}")
    if start != -1 and end != -1 and end > start:
        return txt[start : end + 1]
    return txt


def build_dynamic_completion_prompt(
    *,
    language: str,
    blueprint: SubcategoryBlueprint,
    candidate_missing_fields: list[str],
) -> str:
    """Build schema-driven LLM system prompt with ZERO fixed question templates."""
    lang_name = resolve_language(language).english_name
    catalog_summary = "\n".join(f"- {code}" for code in EXACT_CYBERCRIME_CODES)
    field_specs = [
        {
            "key": f.canonical_key,
            "group": f.field_group,
            "importance": f.importance,
            "type": f.data_type,
            "description": f.semantic_description,
            "condition": f.condition.expression if f.condition else None,
            "allowed_values": f.allowed_values or None,
        }
        for f in blueprint.fields
        if f.canonical_key not in {"evidence_refs"}
    ]
    return (
        "You are CIPHER's dynamic grievance completion engine.\n"
        f"Communicate STRICTLY in {lang_name} for `batch_follow_up_message` and `citizen_narrative`.\n"
        "You MUST select `subcategory_code` EXACTLY from these 14 authoritative CIPHER Cybercrime codes:\n"
        f"{catalog_summary}\n\n"
        "ACTIVE SUBCATEGORY SCHEMA (information requirements only — NOT scripts):\n"
        f"{json.dumps(field_specs, ensure_ascii=False)}\n\n"
        "MANDATORY RULES:\n"
        "1. NEVER ask for OTP, PIN, CVV, password, recovery codes, seed phrases, or private keys.\n"
        "2. NEVER ask for citizen name or email (already verified).\n"
        "3. NEVER ask the citizen to choose a category or subcategory code.\n"
        "4. BATCH QUESTIONING: When multiple related fields in `missing_candidates` remain missing, "
        "ask for them TOGETHER in ONE clear, polite, well-organized numbered message in "
        f"{lang_name}. Allow free-text partial answers.\n"
        "5. NEVER re-ask any field already populated, confirmed, marked unknown, or listed in `already_asked_fields`.\n"
        "6. Extract EVERY supported fact from the citizen's latest message, conversation history, and evidence excerpts.\n"
        "7. For financial/ransom/crypto incidents, populate `transactions` with one object per transfer.\n"
        "8. Never invent missing details. Leave unmentioned fields omitted.\n"
        "9. Never expose internal chain-of-thought. Provide concise `decision_summary` and `field_reasons`.\n"
        f"Suggested unasked fields to batch next (if genuinely missing): {candidate_missing_fields}\n\n"
        "Return ONLY valid JSON matching:\n"
        "{\n"
        '  "primary_category": "CYBERCRIME",\n'
        '  "subcategory_code": "<one of the 14 exact codes>",\n'
        '  "secondary_categories": [],\n'
        '  "classification_confidence": 0.0,\n'
        '  "classification_reason": "...",\n'
        '  "multiple_incidents_detected": false,\n'
        '  "extracted_fields": {},\n'
        '  "transactions": [],\n'
        '  "unknown_fields": [],\n'
        '  "activated_conditions": [],\n'
        '  "missing_batch_fields": [],\n'
        '  "batch_follow_up_message": "...",\n'
        '  "ready_for_review": false,\n'
        '  "decision_summary": "...",\n'
        '  "field_reasons": {},\n'
        '  "detected_language": "en",\n'
        '  "citizen_narrative": "..."\n'
        "}"
    )


def _filter_unsafe_follow_up(text: str) -> str:
    if not text:
        return ""
    if _FORBIDDEN_SECRET_PATTERNS.search(text):
        return _FORBIDDEN_SECRET_PATTERNS.sub("[removed secret request]", text)
    return text.strip()


async def run_dynamic_cybercrime_completion(
    *,
    mode: str,
    settings: Settings,
    ai_runtime: AIRuntimeManager | None,
    sarvam_client: SarvamClient | None,
    language: str,
    user_message: str,
    current_subcategory: str | None,
    current_fields: dict[str, Any],
    provenance_map: dict[str, FieldProvenanceEntry],
    transactions: list[TransactionRecord],
    evidence_refs: list[str],
    evidence_excerpts: list[dict[str, Any]],
    asked_fields: list[str],
    recent_history: list[dict[str, str]],
    max_retries: int = 2,
    db_session: AsyncSession | None = None,
    control_plane_checker: Any | None = None,
) -> dict[str, Any]:
    """Run one dynamic LLM-reasoned Cybercrime batch completion turn with strict validation."""
    safe_msg = sanitize_untrusted_text(user_message)
    combined_fields = dict(current_fields)
    if not combined_fields.get("complaint_narrative") and safe_msg:
        combined_fields["complaint_narrative"] = safe_msg

    bp, pre_readiness, _ = evaluate_cybercrime_completion(
        subcategory_code=current_subcategory,
        fields=combined_fields,
        provenance_map=provenance_map,
        transactions=transactions,
        evidence_refs=evidence_refs,
        asked_fields=asked_fields,
    )
    batch_defs = select_batch_fields(
        bp,
        pre_readiness,
        asked_fields=set(asked_fields),
        max_batch_size=5,
    )
    candidate_keys = [f.canonical_key for f in batch_defs]

    enabled, fallback_mode, block_reason, blocking_node = await check_control_plane_node(
        db_session,
        "cybercrime_completion_llm",
        control_plane_checker=control_plane_checker,
    )
    if not enabled:
        if fallback_mode.upper() == "BLOCK":
            raise NodeDisabledError(
                blocking_node,
                fallback_mode=fallback_mode,
                reason=block_reason,
            )
        return {
            "ok": False,
            "fallback_used": True,
            "provider_name": "Deterministic Fallback (Kill-Switch)",
            "model_name": f"kill-switch:{blocking_node}",
            "duration_ms": 0,
            "error": f"NODE_DISABLED:{blocking_node}",
            "message": "Automated Cybercrime AI completion is currently paused by governance controls. Your draft has been safely preserved for deterministic review.",
            "blueprint": bp.model_dump(),
            "readiness": pre_readiness.model_dump(),
            "missing_fields": candidate_keys,
        }

    system_prompt = build_dynamic_completion_prompt(
        language=language,
        blueprint=bp,
        candidate_missing_fields=candidate_keys,
    )
    user_prompt = json.dumps(
        {
            "preferred_language": language,
            "current_subcategory": bp.subcategory_code,
            "current_fields": combined_fields,
            "existing_transactions": [t.model_dump() for t in transactions],
            "already_asked_fields": asked_fields,
            "missing_candidates": candidate_keys,
            "evidence_excerpts": evidence_excerpts,
            "recent_conversation": recent_history[-6:],
            "latest_citizen_message": safe_msg,
        },
        ensure_ascii=False,
    )

    provider_name = "Sarvam AI" if mode == "online" else "Ollama"
    model_name = settings.sarvam_llm_model if mode == "online" else settings.ollama_chat_model
    t0 = time.monotonic()
    last_error: str | None = None
    parsed_output: DynamicCompletionLLMOutput | None = None

    for _attempt in range(max_retries):
        try:
            if mode == "online":
                if sarvam_client is None or not settings.get_sarvam_llm_key() or not settings.sarvam_llm_enabled:
                    raise RuntimeError("Sarvam LLM is not configured on the backend.")
                resp = await sarvam_client._client.post(
                    sarvam_client.llm_endpoint,
                    headers={
                        "api-subscription-key": sarvam_client._llm_key or "",
                        "Content-Type": "application/json",
                    },
                    json={
                        "model": sarvam_client._llm_model,
                        "messages": [
                            {"role": "system", "content": system_prompt},
                            {"role": "user", "content": user_prompt},
                        ],
                        "temperature": sarvam_client._llm_temperature,
                        "max_tokens": sarvam_client._llm_max_tokens,
                    },
                )
                if resp.status_code != 200:
                    raise SarvamAPIError(f"Sarvam HTTP {resp.status_code}", http_status=resp.status_code)
                raw_text = resp.json()["choices"][0]["message"]["content"]
                raw_dict = json.loads(_clean_json_text(raw_text))
            else:
                if ai_runtime is None:
                    raise RuntimeError("Local Ollama runtime is not initialized.")
                raw_dict = await ai_runtime.scheduler.run(
                    lambda: ai_runtime.ollama.chat_json(system_prompt=system_prompt, user_prompt=user_prompt)
                )

            # Enforce exact subcategory catalog code
            sub_raw = str(raw_dict.get("subcategory_code") or "").strip().upper()
            if sub_raw not in EXACT_CYBERCRIME_CODES:
                raw_dict["subcategory_code"] = bp.subcategory_code
            parsed_output = DynamicCompletionLLMOutput.model_validate(raw_dict)
            parsed_output.batch_follow_up_message = _filter_unsafe_follow_up(
                parsed_output.batch_follow_up_message
            )
            last_error = None
            break
        except (ValidationError, json.JSONDecodeError, SarvamAPIError, Exception) as exc:
            last_error = f"{type(exc).__name__}: {exc}"

    duration_ms = int((time.monotonic() - t0) * 1000)

    if parsed_output is None:
        return {
            "ok": False,
            "provider_name": provider_name,
            "model_name": model_name,
            "duration_ms": duration_ms,
            "error": last_error or "LLM unavailable",
            "message": "Intelligent completion is temporarily unavailable. Your draft has been safely preserved; please try again shortly.",
            "blueprint": bp.model_dump(),
            "readiness": pre_readiness.model_dump(),
        }

    return {
        "ok": True,
        "provider_name": provider_name,
        "model_name": model_name,
        "duration_ms": duration_ms,
        "output": parsed_output,
        "batch_candidates": candidate_keys,
    }
