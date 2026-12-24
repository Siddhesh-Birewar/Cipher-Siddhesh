"""Out-of-band Governance Control Plane kill-switches for CIPHER AI/LLM nodes."""

from __future__ import annotations

import inspect
from collections.abc import Callable
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import AgentControlFlagRecord
from app.governance.security import record_audit_event

GLOBAL_KILL_SWITCH_NODE = "global_ai_nodes"


class NodeDisabledError(RuntimeError):
    """Raised when an AI node or global AI kill-switch disables execution."""

    def __init__(
        self,
        node_name: str,
        *,
        fallback_mode: str = "DETERMINISTIC",
        reason: str | None = None,
    ) -> None:
        self.node_name = node_name
        self.fallback_mode = fallback_mode
        self.reason = reason
        msg = f"AI node '{node_name}' is disabled (fallback_mode={fallback_mode})."
        if reason:
            msg = f"{msg} Reason: {reason}"
        super().__init__(msg)


def _flag_to_dict(rec: AgentControlFlagRecord) -> dict[str, Any]:
    return {
        "node_name": rec.node_name,
        "is_enabled": bool(rec.is_enabled),
        "fallback_mode": rec.fallback_mode,
        "updated_by": rec.updated_by,
        "updated_at": rec.updated_at.isoformat() if rec.updated_at else None,
        "reason": rec.reason,
    }


def _is_missing_table_error(exc: BaseException) -> bool:
    msg = str(exc).lower()
    return (
        "agent_control_flags" in msg
        and ("does not exist" in msg or "no such table" in msg or "undefinedtable" in msg)
    )


class AgentControlPlane:
    """Authoritative out-of-band kill-switch manager backed by `agent_control_flags`."""

    async def get_block_info(
        self,
        session: AsyncSession | None,
        node_name: str,
    ) -> tuple[bool, str, str | None, str]:
        """Return (is_enabled, fallback_mode, reason, blocking_node).

        Checks BOTH `global_ai_nodes` and `node_name`. Defaults to enabled (True) when
        no DB session is supplied or when the table/row is not yet present.
        """
        if session is None:
            return True, "DETERMINISTIC", None, node_name

        norm_node = node_name.strip()
        target_names = tuple(dict.fromkeys((GLOBAL_KILL_SWITCH_NODE, norm_node)))
        stmt = select(AgentControlFlagRecord).where(
            AgentControlFlagRecord.node_name.in_(target_names)
        )

        try:
            in_tx = bool(getattr(session, "in_transaction", lambda: False)())
            if in_tx and hasattr(session, "begin_nested"):
                async with session.begin_nested():
                    rows = (await session.execute(stmt)).scalars().all()
            else:
                rows = (await session.execute(stmt)).scalars().all()
        except SQLAlchemyError as exc:
            if _is_missing_table_error(exc):
                return True, "DETERMINISTIC", None, norm_node
            raise

        by_name = {r.node_name: r for r in rows}
        global_rec = by_name.get(GLOBAL_KILL_SWITCH_NODE)
        if global_rec is not None and not bool(global_rec.is_enabled):
            return (
                False,
                global_rec.fallback_mode or "DETERMINISTIC",
                global_rec.reason,
                GLOBAL_KILL_SWITCH_NODE,
            )

        node_rec = by_name.get(norm_node)
        if node_rec is not None and not bool(node_rec.is_enabled):
            return (
                False,
                node_rec.fallback_mode or "DETERMINISTIC",
                node_rec.reason,
                norm_node,
            )

        return True, "DETERMINISTIC", None, norm_node

    async def is_node_enabled(
        self,
        session: AsyncSession | None,
        node_name: str,
    ) -> bool:
        """Return False if `global_ai_nodes` or `node_name` is explicitly disabled; else True."""
        enabled, _, _, _ = await self.get_block_info(session, node_name)
        return enabled

    async def list_flags(self, session: AsyncSession) -> list[dict[str, Any]]:
        """List all persisted governance control-plane flags ordered by node_name."""
        rows = (
            await session.execute(
                select(AgentControlFlagRecord).order_by(AgentControlFlagRecord.node_name.asc())
            )
        ).scalars().all()
        return [_flag_to_dict(r) for r in rows]

    async def set_flag(
        self,
        session: AsyncSession,
        node_name: str,
        is_enabled: bool,
        actor_id: str,
        reason: str | None = None,
        fallback_mode: str = "DETERMINISTIC",
    ) -> dict[str, Any]:
        """Toggle a control-plane flag and record an immutable entry in `audit_events`."""
        norm_node = node_name.strip()
        if not norm_node:
            raise ValueError("node_name must not be empty.")
        norm_fallback = (fallback_mode or "DETERMINISTIC").strip().upper()
        now_utc = datetime.now(timezone.utc)

        rec = await session.get(AgentControlFlagRecord, norm_node)
        previous_enabled = bool(rec.is_enabled) if rec is not None else None
        if rec is None:
            rec = AgentControlFlagRecord(
                node_name=norm_node,
                is_enabled=bool(is_enabled),
                fallback_mode=norm_fallback,
                updated_by=actor_id,
                updated_at=now_utc,
                reason=reason,
            )
            session.add(rec)
        else:
            rec.is_enabled = bool(is_enabled)
            rec.fallback_mode = norm_fallback
            rec.updated_by = actor_id
            rec.updated_at = now_utc
            rec.reason = reason

        await session.flush()
        await record_audit_event(
            session,
            event_type="governance_control_flag_updated",
            actor_ref=actor_id,
            details={
                "node_name": norm_node,
                "previous_is_enabled": previous_enabled,
                "is_enabled": bool(is_enabled),
                "fallback_mode": norm_fallback,
                "reason": reason,
            },
        )
        await session.commit()
        await session.refresh(rec)
        return _flag_to_dict(rec)


async def check_control_plane_node(
    session: AsyncSession | None,
    node_name: str,
    control_plane_checker: AgentControlPlane | Callable[..., Any] | None = None,
) -> tuple[bool, str, str | None, str]:
    """Evaluate kill-switch status via custom checker or default AgentControlPlane."""
    if control_plane_checker is None:
        if session is None:
            return True, "DETERMINISTIC", None, node_name
        return await AgentControlPlane().get_block_info(session, node_name)

    if isinstance(control_plane_checker, AgentControlPlane) or hasattr(
        control_plane_checker, "get_block_info"
    ):
        res = control_plane_checker.get_block_info(session, node_name)
        if inspect.isawaitable(res):
            res = await res
        return res  # type: ignore[return-value]

    if hasattr(control_plane_checker, "is_node_enabled"):
        res = control_plane_checker.is_node_enabled(session, node_name)
        if inspect.isawaitable(res):
            res = await res
        return bool(res), "DETERMINISTIC", None, node_name

    if callable(control_plane_checker):
        res = control_plane_checker(session, node_name)
        if inspect.isawaitable(res):
            res = await res
        return bool(res), "DETERMINISTIC", None, node_name

    return True, "DETERMINISTIC", None, node_name
