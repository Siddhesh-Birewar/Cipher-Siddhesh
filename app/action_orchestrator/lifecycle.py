"""Authoritative grievance state-transition graph & absolute prohibition guards."""

from __future__ import annotations

from app.action_orchestrator.schemas import PROHIBITED_ACTIONS

RESTRICTED_DOMAINS: frozenset[str] = frozenset({"WOMEN_SAFETY", "CHILD_SAFETY"})

# Valid lifecycle transitions consistent with public.grievances.status
VALID_TRANSITIONS: dict[str, frozenset[str]] = {
    "registered": frozenset(
        {"pending", "triaged", "assigned", "in_review", "clarification_required", "escalated", "under_investigation", "resolved"}
    ),
    "pending": frozenset(
        {"triaged", "assigned", "in_review", "clarification_required", "escalated", "under_investigation", "resolved"}
    ),
    "triaged": frozenset(
        {"assigned", "in_review", "under_investigation", "clarification_required", "escalated", "resolved"}
    ),
    "assigned": frozenset(
        {"triaged", "in_review", "under_investigation", "clarification_required", "escalated", "resolved"}
    ),
    "in_review": frozenset(
        {"under_investigation", "clarification_required", "escalated", "resolved", "disputed"}
    ),
    "clarification_required": frozenset(
        {"in_review", "triaged", "under_investigation", "escalated", "resolved"}
    ),
    "under_investigation": frozenset(
        {"clarification_required", "escalated", "resolved", "disputed"}
    ),
    "escalated": frozenset(
        {"in_review", "under_investigation", "resolved", "disputed"}
    ),
    "resolved": frozenset({"disputed", "reopened", "closed"}),
    "disputed": frozenset({"reopened", "in_review", "under_investigation", "escalated"}),
    "reopened": frozenset({"in_review", "under_investigation", "clarification_required", "escalated", "resolved"}),
    "closed": frozenset({"reopened"}),
}


def is_transition_valid(from_status: str, to_status: str) -> bool:
    fs = from_status.strip().lower()
    ts = to_status.strip().lower()
    if fs == ts:
        return True
    allowed = VALID_TRANSITIONS.get(fs, frozenset())
    return ts in allowed


def check_universal_prohibitions(
    *,
    action_type: str,
    requested_actor_kind: str,
    sensitive: bool,
    domain_id: str | None,
    has_open_dispute: bool = False,
) -> tuple[bool, str | None]:
    """Return (blocked, reason_code) if an action violates an unoverridable prohibition."""
    act = action_type.strip().upper()
    dom = (domain_id or "").strip().upper()
    is_restricted = sensitive or (dom in RESTRICTED_DOMAINS)

    if act in PROHIBITED_ACTIONS:
        return True, f"PROHIBITED_ACTION_{act}"

    if act == "AUTO_CLOSE" and is_restricted:
        return True, "SENSITIVE_AUTO_CLOSE_PROHIBITED"

    if act == "AUTO_CLOSE" and has_open_dispute:
        return True, "OPEN_DISPUTE_BLOCKS_AUTO_CLOSE"

    if act in {"APPROVE_RESOLUTION", "CLOSE_GRIEVANCE", "HUMAN_CLOSE"} and requested_actor_kind == "AI_SYSTEM":
        return True, "AI_HUMAN_CLOSURE_IMPERSONATION_PROHIBITED"

    return False, None
