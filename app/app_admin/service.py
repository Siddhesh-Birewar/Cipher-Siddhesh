"""Centralized system-level escalation service for the Overall Application Administrator.

Strict separation:
- Handles AI uncertainty, low/missing confidence, unresolved AI questions, unknown tool
  selection, tool failures, LLM/DB/OPA/orchestration failures.
- Never routes system exceptions into ordinary departmental admin queues.
- Always idempotent via unique `idempotency_key`.
- Provides sanitized citizen-facing status messages (never leaks stack traces or secrets).
"""

from __future__ import annotations

import hashlib
import json
import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.developer_observatory.redaction import sanitize_text

ALLOWED_ESCALATION_RESOLUTIONS: frozenset[str] = frozenset(
    {"ACKNOWLEDGED", "RESOLVED", "RETRY_APPROVED", "TERMINATED"}
)

CITIZEN_SAFE_FAILURE_MESSAGE = (
    "Your grievance has been safely received and is undergoing additional system review. "
    "No information was lost. Please check back later using your grievance reference ID."
)


def classify_exception_category(exc: BaseException | str, stage: str = "orchestration") -> str:
    """Classify a runtime exception into a canonical system-escalation category."""
    msg = f"{type(exc).__name__}: {exc}" if isinstance(exc, BaseException) else str(exc)
    low = f"{stage} {msg}".lower()
    if "ollama" in low or "qwen" in low or "llm" in low or "chatollama" in low:
        return "OLLAMA_FAILURE"
    if "opa" in low or "policyevaluationerror" in low or "rego" in low:
        return "OPA_FAILURE"
    if "postgres" in low or "asyncpg" in low or "sqlalchemy" in low or "database" in low or "operationalerror" in low:
        return "DATABASE_FAILURE"
    if "unknown_tool" in low or "tool_selection" in low or "no tool" in low:
        return "TOOL_SELECTION_FAILURE"
    if "case_memory" in low or "duplicate" in low or "tool" in low or "routing" in low or "assignment" in low:
        return "TOOL_FAILURE"
    if "worker" in low or "dispatcher" in low or "outbox" in low or "background" in low:
        return "BACKGROUND_WORKER_FAILURE"
    if "langgraph" in low or "checkpoint" in low or "stategraph" in low:
        return "LANGGRAPH_FAILURE"
    return "INTEGRATION_FAILURE"


def safe_citizen_error_message(error_category: str | None = None) -> str:
    """Return a non-technical citizen-safe message — never exposes stack traces or secrets."""
    _ = error_category
    return CITIZEN_SAFE_FAILURE_MESSAGE


async def get_system_escalation(
    session: AsyncSession,
    escalation_id: str,
) -> dict[str, Any] | None:
    """Fetch one sanitized system escalation record for `app_admin` inspection."""
    row = (
        await session.execute(
            text(
                """
                SELECT escalation_id, grievance_id, execution_id, originating_agent,
                       stage, error_category, reason_code, confidence_value,
                       confidence_source, attempted_tool, sanitized_error,
                       checkpoint_ref, retryable, status, admin_question,
                       admin_response, resolved_by, resolved_at, created_at, updated_at
                FROM public.system_escalations
                WHERE escalation_id = :eid
                LIMIT 1
                """
            ),
            {"eid": escalation_id},
        )
    ).mappings().first()
    if not row:
        return None
    return {
        **dict(row),
        "created_at": row["created_at"].isoformat() if hasattr(row["created_at"], "isoformat") else str(row["created_at"]),
        "updated_at": row["updated_at"].isoformat() if hasattr(row["updated_at"], "isoformat") else str(row["updated_at"]),
        "resolved_at": row["resolved_at"].isoformat() if row["resolved_at"] and hasattr(row["resolved_at"], "isoformat") else None,
    }


def build_escalation_idempotency_key(
    *,
    execution_id: str | None,
    stage: str,
    reason_code: str,
    attempted_tool: str | None = None,
) -> str:
    raw = f"{execution_id or 'none'}|{stage.strip().lower()}|{reason_code.strip().upper()}|{(attempted_tool or 'none').strip().lower()}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:64]


async def create_system_escalation(
    session: AsyncSession,
    *,
    grievance_id: str | None,
    execution_id: str | None,
    originating_agent: str = "MASTER",
    stage: str = "orchestration",
    error_category: str,
    reason_code: str,
    confidence_value: float | None = None,
    confidence_source: str | None = None,
    attempted_tool: str | None = None,
    raw_error: str | None = None,
    checkpoint_ref: str | None = None,
    retryable: bool = True,
    admin_question: str | None = None,
) -> dict[str, Any]:
    """Idempotently record a system-level escalation strictly for `app_admin`."""
    idem_key = build_escalation_idempotency_key(
        execution_id=execution_id,
        stage=stage,
        reason_code=reason_code,
        attempted_tool=attempted_tool,
    )
    existing = (
        await session.execute(
            text(
                "SELECT escalation_id, status, reason_code, created_at "
                "FROM public.system_escalations WHERE idempotency_key = :ik LIMIT 1"
            ),
            {"ik": idem_key},
        )
    ).mappings().first()
    if existing:
        return {
            "escalation_id": str(existing["escalation_id"]),
            "status": str(existing["status"]),
            "reason_code": str(existing["reason_code"]),
            "deduplicated": True,
        }

    esc_id = f"sysesc-{uuid.uuid4().hex[:12]}"
    sanitized_err, _, _ = sanitize_text(str(raw_error or "")[:800]) if raw_error else ("", False, False)
    now_utc = datetime.now(timezone.utc)
    await session.execute(
        text(
            """
            INSERT INTO public.system_escalations (
                escalation_id, idempotency_key, grievance_id, execution_id,
                originating_agent, stage, error_category, reason_code,
                confidence_value, confidence_source, attempted_tool,
                sanitized_error, checkpoint_ref, retryable, status,
                admin_question, created_at, updated_at
            ) VALUES (
                :eid, :ik, :gid, :exec_id,
                :agent, :stage, :ecat, :rcode,
                :cval, :csrc, :tool,
                :serr, :cp, :retry, 'OPEN',
                :q, :now, :now
            )
            """
        ),
        {
            "eid": esc_id,
            "ik": idem_key,
            "gid": grievance_id,
            "exec_id": execution_id,
            "agent": originating_agent[:64],
            "stage": stage[:64],
            "ecat": error_category.strip().upper()[:64],
            "rcode": reason_code.strip().upper()[:128],
            "cval": float(confidence_value) if isinstance(confidence_value, (int, float)) and not isinstance(confidence_value, bool) else None,
            "csrc": confidence_source[:64] if confidence_source else None,
            "tool": attempted_tool[:128] if attempted_tool else None,
            "serr": sanitized_err or None,
            "cp": checkpoint_ref[:128] if checkpoint_ref else None,
            "retry": bool(retryable),
            "q": admin_question[:1000] if admin_question else None,
            "now": now_utc,
        },
    )
    await session.commit()
    return {
        "escalation_id": esc_id,
        "status": "OPEN",
        "reason_code": reason_code.strip().upper(),
        "deduplicated": False,
    }


async def resolve_system_escalation(
    session: AsyncSession,
    *,
    escalation_id: str,
    new_status: str,
    admin_response: str,
    actor_email: str,
) -> dict[str, Any]:
    """Update a system escalation with execution-control semantics and an immutable audit event."""
    target_status = new_status.strip().upper()
    if target_status not in ALLOWED_ESCALATION_RESOLUTIONS:
        raise ValueError(f"Unsupported escalation status: {target_status}")

    row = (
        await session.execute(
            text(
                "SELECT escalation_id, grievance_id, execution_id, checkpoint_ref, retryable, status "
                "FROM public.system_escalations WHERE escalation_id = :eid"
            ),
            {"eid": escalation_id},
        )
    ).mappings().first()
    if not row:
        raise LookupError("System escalation not found.")

    if target_status == "RETRY_APPROVED" and not bool(row["retryable"]):
        raise ValueError("This escalation is marked non-retryable and cannot be retried.")

    now_utc = datetime.now(timezone.utc)
    clean_resp, _, _ = sanitize_text((admin_response or "").strip()[:1000])
    execution_id = row["execution_id"]
    checkpoint_ref = row["checkpoint_ref"]
    execution_action = "NONE"

    await session.execute(
        text(
            """
            UPDATE public.system_escalations
            SET status = :st,
                admin_response = :resp,
                resolved_by = :by,
                resolved_at = :now,
                updated_at = :now
            WHERE escalation_id = :eid
            """
        ),
        {
            "st": target_status,
            "resp": clean_resp,
            "by": actor_email[:256],
            "now": now_utc,
            "eid": escalation_id,
        },
    )

    if target_status == "TERMINATED" and execution_id:
        await session.execute(
            text(
                """
                UPDATE public.developer_execution_runs
                SET status = 'TERMINATED', completed_at = :now
                WHERE execution_id = :exec_id
                """
            ),
            {"now": now_utc, "exec_id": str(execution_id)},
        )
        execution_action = "EXECUTION_TERMINATED"
    elif target_status == "RETRY_APPROVED" and execution_id:
        execution_action = "RETRY_ELIGIBLE_FROM_CHECKPOINT" if checkpoint_ref else "RETRY_ELIGIBLE_FRESH"

    # Record atomic audit event
    await session.execute(
        text(
            """
            INSERT INTO public.audit_events (event_type, grievance_id, actor_ref, details_json, created_at)
            VALUES ('SYSTEM_ESCALATION_UPDATED', :gid, :actor, CAST(:details AS jsonb), :now)
            """
        ),
        {
            "gid": row["grievance_id"],
            "actor": f"app_admin:{actor_email}",
            "details": json.dumps(
                {
                    "escalation_id": escalation_id,
                    "execution_id": execution_id,
                    "checkpoint_ref": checkpoint_ref,
                    "previous_status": str(row["status"]),
                    "new_status": target_status,
                    "execution_action": execution_action,
                    "response_summary": clean_resp[:300],
                }
            ),
            "now": now_utc,
        },
    )
    await session.commit()
    return {
        "escalation_id": escalation_id,
        "execution_id": execution_id,
        "checkpoint_ref": checkpoint_ref,
        "status": target_status,
        "execution_action": execution_action,
        "resolved_by": actor_email,
        "admin_response": clean_resp,
    }
