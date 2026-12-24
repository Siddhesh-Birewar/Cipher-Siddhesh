"""Database-backed shared emergency-stop and credential-revocation controls for MASTER.

All backend workers read the same authoritative tables created by migration
`0026_master_security_controls` (`master_security_control_state` and
`master_credential_revocations`). No stale in-memory cache is used for checks.
If the security-state database is unreachable, checks FAIL CLOSED.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import text

from app.governance.security import record_audit_event
from app.policy.authority_policy import POLICY_VERSION, is_emergency_paused as _local_is_paused

logger = logging.getLogger(__name__)

REQUIRED_SECURITY_PERMISSION = "master_security:manage"


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _require_security_operator(actor_ref: str, actor_permissions: set[str] | frozenset[str] | tuple[str, ...] | list[str]) -> None:
    if not actor_ref or not actor_ref.strip():
        raise PermissionError("Authenticated actor_ref is required for security-control mutation.")
    perms = {str(p).strip() for p in (actor_permissions or ())}
    if REQUIRED_SECURITY_PERMISSION not in perms:
        raise PermissionError(
            f"Actor '{actor_ref}' lacks required permission '{REQUIRED_SECURITY_PERMISSION}'."
        )


async def check_security_controls(
    session_factory: Any | None,
    *,
    tool_name: str | None = None,
    scope: str | None = None,
) -> tuple[bool, str]:
    """Check both process-local and shared database security controls.

    Returns `(blocked, reason)`. Always FAILS CLOSED if the database cannot be read.
    """
    local_blocked, local_reason = _local_is_paused(tool_name)
    if local_blocked:
        return True, local_reason
    if scope:
        local_scope_blocked, local_scope_reason = _local_is_paused(scope)
        if local_scope_blocked:
            return True, local_scope_reason

    if session_factory is None:
        return False, ""

    control_keys = ["global"]
    if tool_name:
        control_keys.append(f"tool:{tool_name}")

    rev_keys: list[str] = []
    if tool_name:
        rev_keys.append(tool_name)
    if scope and scope not in rev_keys:
        rev_keys.append(scope)

    try:
        async with session_factory() as db:
            # 1. Check global and per-tool emergency-stop state
            for ck in control_keys:
                row = (
                    await db.execute(
                        text(
                            "SELECT control_key, paused, reason FROM master_security_control_state "
                            "WHERE control_key = :ck"
                        ),
                        {"ck": ck},
                    )
                ).mappings().first()
                if row is not None and bool(row["paused"]):
                    return (
                        True,
                        f"EMERGENCY_STOP_ACTIVE ({row['control_key']}): {row['reason'] or 'MASTER paused.'}",
                    )

            # 2. Check persistent credential/scope revocations
            for rk in rev_keys:
                rrow = (
                    await db.execute(
                        text(
                            "SELECT scope_key, revoked, reason FROM master_credential_revocations "
                            "WHERE scope_key = :rk AND revoked = TRUE"
                        ),
                        {"rk": rk},
                    )
                ).mappings().first()
                if rrow is not None:
                    return (
                        True,
                        f"CREDENTIAL_REVOKED ({rrow['scope_key']}): {rrow['reason'] or 'Scope revoked.'}",
                    )
    except Exception as exc:
        logger.error("Shared security-control state unavailable (failing closed): %s", type(exc).__name__)
        return (
            True,
            f"SECURITY_STATE_DB_UNAVAILABLE: Failing closed ({type(exc).__name__}).",
        )

    return False, ""


async def set_emergency_stop(
    session_factory: Any,
    *,
    control_key: str = "global",
    paused: bool,
    reason: str,
    actor_ref: str,
    actor_permissions: set[str] | frozenset[str] | tuple[str, ...] | list[str],
) -> dict[str, Any]:
    """Activate or clear a persistent emergency stop with strict permission and audit event."""
    _require_security_operator(actor_ref, actor_permissions)
    clean_key = (control_key or "global").strip()[:64]
    clean_reason = (reason or "").strip()[:300]
    if not clean_reason:
        raise ValueError("Explicit reason is required to change emergency-stop state.")

    now = _utc_now()
    event_type = "master_emergency_stop_activated" if paused else "master_emergency_stop_cleared"

    async with session_factory() as db:
        if paused:
            await db.execute(
                text(
                    """
                    INSERT INTO master_security_control_state
                        (control_key, paused, reason, triggered_by, triggered_at, policy_version, updated_at)
                    VALUES (:ck, TRUE, :reason, :actor, :ts, :pv, :ts)
                    ON CONFLICT (control_key) DO UPDATE SET
                        paused = TRUE,
                        reason = EXCLUDED.reason,
                        triggered_by = EXCLUDED.triggered_by,
                        triggered_at = EXCLUDED.triggered_at,
                        policy_version = EXCLUDED.policy_version,
                        updated_at = EXCLUDED.updated_at
                    """
                ),
                {"ck": clean_key, "reason": clean_reason, "actor": actor_ref, "ts": now, "pv": POLICY_VERSION},
            )
        else:
            await db.execute(
                text(
                    """
                    INSERT INTO master_security_control_state
                        (control_key, paused, reason, cleared_by, cleared_at, policy_version, updated_at)
                    VALUES (:ck, FALSE, :reason, :actor, :ts, :pv, :ts)
                    ON CONFLICT (control_key) DO UPDATE SET
                        paused = FALSE,
                        reason = EXCLUDED.reason,
                        cleared_by = EXCLUDED.cleared_by,
                        cleared_at = EXCLUDED.cleared_at,
                        policy_version = EXCLUDED.policy_version,
                        updated_at = EXCLUDED.updated_at
                    """
                ),
                {"ck": clean_key, "reason": clean_reason, "actor": actor_ref, "ts": now, "pv": POLICY_VERSION},
            )

        await record_audit_event(
            db,
            event_type=event_type,
            actor_ref=actor_ref,
            details={
                "control_key": clean_key,
                "paused": paused,
                "reason": clean_reason,
                "policy_version": POLICY_VERSION,
                "scope": "shared_database",
            },
        )
        await db.commit()

    return {
        "control_key": clean_key,
        "paused": paused,
        "reason": clean_reason,
        "actor_ref": actor_ref,
        "updated_at": now.isoformat(),
        "policy_version": POLICY_VERSION,
        "scope": "shared_database",
    }


async def set_credential_revocation(
    session_factory: Any,
    *,
    scope_key: str,
    revoked: bool,
    reason: str,
    actor_ref: str,
    actor_permissions: set[str] | frozenset[str] | tuple[str, ...] | list[str],
) -> dict[str, Any]:
    """Persistently revoke or restore a credential/tool scope (never stores secrets)."""
    _require_security_operator(actor_ref, actor_permissions)
    clean_scope = (scope_key or "").strip()[:160]
    clean_reason = (reason or "").strip()[:300]
    if not clean_scope:
        raise ValueError("scope_key is required.")
    if not clean_reason:
        raise ValueError("Explicit reason is required to revoke or restore a scope.")

    now = _utc_now()
    event_type = "master_credential_revoked" if revoked else "master_credential_restored"

    async with session_factory() as db:
        if revoked:
            await db.execute(
                text(
                    """
                    INSERT INTO master_credential_revocations
                        (scope_key, revoked, reason, revoked_by, revoked_at, policy_version, updated_at)
                    VALUES (:sk, TRUE, :reason, :actor, :ts, :pv, :ts)
                    ON CONFLICT (scope_key) DO UPDATE SET
                        revoked = TRUE,
                        reason = EXCLUDED.reason,
                        revoked_by = EXCLUDED.revoked_by,
                        revoked_at = EXCLUDED.revoked_at,
                        policy_version = EXCLUDED.policy_version,
                        updated_at = EXCLUDED.updated_at
                    """
                ),
                {"sk": clean_scope, "reason": clean_reason, "actor": actor_ref, "ts": now, "pv": POLICY_VERSION},
            )
        else:
            await db.execute(
                text(
                    """
                    INSERT INTO master_credential_revocations
                        (scope_key, revoked, reason, revoked_by, restored_by, restored_at, policy_version, updated_at)
                    VALUES (:sk, FALSE, :reason, :actor, :actor, :ts, :pv, :ts)
                    ON CONFLICT (scope_key) DO UPDATE SET
                        revoked = FALSE,
                        reason = EXCLUDED.reason,
                        restored_by = EXCLUDED.restored_by,
                        restored_at = EXCLUDED.restored_at,
                        policy_version = EXCLUDED.policy_version,
                        updated_at = EXCLUDED.updated_at
                    """
                ),
                {"sk": clean_scope, "reason": clean_reason, "actor": actor_ref, "ts": now, "pv": POLICY_VERSION},
            )

        await record_audit_event(
            db,
            event_type=event_type,
            actor_ref=actor_ref,
            details={
                "scope_key": clean_scope,
                "revoked": revoked,
                "reason": clean_reason,
                "policy_version": POLICY_VERSION,
                "scope": "shared_database",
            },
        )
        await db.commit()

    return {
        "scope_key": clean_scope,
        "revoked": revoked,
        "reason": clean_reason,
        "actor_ref": actor_ref,
        "updated_at": now.isoformat(),
        "policy_version": POLICY_VERSION,
        "scope": "shared_database",
    }


async def get_security_controls_snapshot(session_factory: Any) -> dict[str, Any]:
    """Read-only snapshot of shared emergency-stop controls and active revocations."""
    async with session_factory() as db:
        controls = (
            await db.execute(
                text(
                    "SELECT control_key, paused, reason, triggered_by, triggered_at, "
                    "cleared_by, cleared_at, policy_version, updated_at "
                    "FROM master_security_control_state ORDER BY control_key"
                )
            )
        ).mappings().all()
        revs = (
            await db.execute(
                text(
                    "SELECT scope_key, revoked, reason, revoked_by, revoked_at, "
                    "restored_by, restored_at, policy_version, updated_at "
                    "FROM master_credential_revocations WHERE revoked = TRUE ORDER BY scope_key"
                )
            )
        ).mappings().all()

    def _fmt(row: Any) -> dict[str, Any]:
        return {
            k: (v.isoformat() if hasattr(v, "isoformat") else v)
            for k, v in dict(row).items()
        }

    return {
        "scope": "shared_database",
        "policy_version": POLICY_VERSION,
        "controls": [_fmt(r) for r in controls],
        "active_revocations": [_fmt(r) for r in revs],
    }
