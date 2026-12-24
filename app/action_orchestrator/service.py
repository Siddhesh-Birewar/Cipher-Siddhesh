"""Central ActionOrchestratorService for controlled, policy-gated backend execution.

Key guarantees:
- Strict allowlist of typed operations; never executes arbitrary SQL/shell/unvalidated actions.
- Enforces universal prohibitions (AI_REJECT, AI_DETERMINE_LIABILITY, sensitive AUTO_CLOSE,
  AI_HUMAN_CLOSURE_IMPERSONATION, OPEN_DISPUTE_BLOCKS_AUTO_CLOSE).
- Requires explicit human approval for restricted, pending-policy, or unconfigured operations.
- Persists idempotent execution logs in public.agent_action_executions.
- Preserves original grievance records on every failure path.
"""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from typing import Any, get_args

from fastapi import HTTPException, status
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.action_orchestrator.lifecycle import (
    RESTRICTED_DOMAINS,
    check_universal_prohibitions,
    is_transition_valid,
)
from app.action_orchestrator.notifications import enqueue_simulated_notification
from app.action_orchestrator.schemas import (
    ActionAuthorization,
    ActionExecutionResult,
    ActionRequest,
    ActionType,
    CitizenResolutionReviewRequest,
    DepartmentCreateRequest,
    ExecutionDecisionRequest,
    OfficerCreateRequest,
    ProposalReviewRequest,
    ResolutionProposalCreateRequest,
    WorkOrderCreateRequest,
    WorkOrderUpdateRequest,
)
from app.admin_dashboard.authz import DISTRICT_ADMIN_ROLES, AdminScope
from app.governance.security import record_audit_event

MAX_EXECUTION_RETRIES = 3

ALLOWED_ACTION_TYPES: frozenset[str] = frozenset(get_args(ActionType))
ALWAYS_HUMAN_APPROVAL_ACTIONS: frozenset[str] = frozenset(
    {
        "APPROVE_RESOLUTION",
        "REJECT_RESOLUTION_PROPOSAL",
        "ASSIGN_DEPARTMENT",
        "ASSIGN_OFFICER",
        "REASSIGN_GRIEVANCE",
    }
)


def _safe_json(raw: Any) -> Any:
    if raw is None or raw == "":
        return None
    if isinstance(raw, (dict, list)):
        return raw
    try:
        return json.loads(raw)
    except (TypeError, ValueError):
        return None


class ActionOrchestratorService:
    """Policy-gated, transactional, auditable execution service for CIPHER actions."""

    def authorize_action(
        self,
        *,
        req: ActionRequest,
        scope: AdminScope,
        domain_id: str | None,
        sensitive: bool,
        has_open_dispute: bool,
    ) -> ActionAuthorization:
        act = req.action_type.strip().upper()

        # 1. Universal unoverridable prohibitions
        blocked, block_reason = check_universal_prohibitions(
            action_type=act,
            requested_actor_kind=req.requested_actor_kind,
            sensitive=sensitive,
            domain_id=domain_id,
            has_open_dispute=has_open_dispute,
        )
        if blocked:
            return ActionAuthorization(
                authorization_status="DENIED",
                policy_decision_id=req.policy_decision_id,
                permitted_scope=None,
                human_approval_required=True,
                reason_codes=[block_reason or "PROHIBITED_ACTION"],
                rationale=f"Action '{act}' blocked by universal CIPHER safety prohibition.",
            )

        # 2. Strict allowlist check
        if act not in ALLOWED_ACTION_TYPES:
            return ActionAuthorization(
                authorization_status="DENIED",
                policy_decision_id=req.policy_decision_id,
                reason_codes=["UNKNOWN_ACTION_TYPE"],
                rationale=f"Action '{act}' is not in the typed CIPHER action allowlist.",
            )

        # 3. Domain & restricted-case actor scope check
        if not scope.can_access_grievance_row(domain_id, sensitive):
            return ActionAuthorization(
                authorization_status="DENIED",
                policy_decision_id=req.policy_decision_id,
                reason_codes=["UNAUTHORIZED_DOMAIN_OR_CLEARANCE"],
                rationale="Actor lacks domain or sensitive-data clearance for this grievance.",
            )

        # 4. Read-only auditor cannot execute mutations
        if scope.is_read_only or not scope.can_mutate:
            return ActionAuthorization(
                authorization_status="DENIED",
                policy_decision_id=req.policy_decision_id,
                reason_codes=["READ_ONLY_ROLE"],
                rationale="Read-only role cannot execute backend mutations.",
            )

        # 5. Sensitive / restricted or consequential actions require explicit human approval
        is_restricted = sensitive or ((domain_id or "").upper() in RESTRICTED_DOMAINS)
        needs_human = (
            is_restricted
            or act in ALWAYS_HUMAN_APPROVAL_ACTIONS
            or req.requested_actor_kind == "AI_SYSTEM"
        )
        if needs_human and not req.human_approved:
            return ActionAuthorization(
                authorization_status="REQUIRES_HUMAN_APPROVAL",
                policy_decision_id=req.policy_decision_id,
                permitted_scope=domain_id,
                human_approval_required=True,
                reason_codes=["HUMAN_APPROVAL_REQUIRED"],
                rationale=(
                    f"Action '{act}' requires explicit human approval "
                    f"(restricted={is_restricted}, actor_kind={req.requested_actor_kind})."
                ),
            )

        return ActionAuthorization(
            authorization_status="AUTHORIZED",
            policy_decision_id=req.policy_decision_id,
            permitted_scope=domain_id,
            human_approval_required=needs_human,
            reason_codes=["AUTHORIZED_POLICY_GATED"],
            rationale=f"Action '{act}' authorized for actor '{scope.actor_ref}'.",
        )

    async def execute_action(
        self,
        session: AsyncSession,
        scope: AdminScope,
        req: ActionRequest,
    ) -> ActionExecutionResult:
        now_utc = datetime.now(timezone.utc)
        act = req.action_type.strip().upper()

        # Idempotent replay check
        existing = (
            await session.execute(
                text(
                    "SELECT action_id, status, result_json, actor_id, policy_decision_id, trace_id, created_at "
                    "FROM public.agent_action_executions WHERE idempotency_key = :idem"
                ),
                {"idem": req.idempotency_key},
            )
        ).mappings().first()
        if existing:
            res_obj = _safe_json(existing.get("result_json")) or {}
            return ActionExecutionResult(
                action_id=str(existing["action_id"]),
                grievance_id=req.grievance_id,
                action_type=act,
                status=str(existing["status"]),  # type: ignore[arg-type]
                authorization=ActionAuthorization(
                    authorization_status="AUTHORIZED" if existing["status"] == "EXECUTED" else "DENIED",
                    policy_decision_id=existing.get("policy_decision_id"),
                    reason_codes=["IDEMPOTENT_REPLAY"],
                    rationale="Returned previously persisted execution result for idempotency key.",
                ),
                persisted_state_ref=res_obj.get("persisted_state_ref"),
                actor_ref=str(existing["actor_id"]),
                audit_event_recorded=True,
                idempotent_replay=True,
                trace_id=existing.get("trace_id"),
                executed_at=existing["created_at"],
            )

        row = (
            await session.execute(
                text(
                    "SELECT grievance_id, conversation_id, status, domain_id, sensitivity_flag "
                    "FROM public.grievances WHERE grievance_id = :gid"
                ),
                {"gid": req.grievance_id},
            )
        ).mappings().first()
        if not row:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Grievance not found.")

        dom = str(row["domain_id"]).strip().upper() if row["domain_id"] else None
        is_sens = bool(row["sensitivity_flag"])
        cid = str(row["conversation_id"])
        curr_status = str(row["status"])

        open_disputes = (
            await session.execute(
                text(
                    "SELECT COUNT(*) FROM public.grievance_disputes "
                    "WHERE grievance_id = :gid AND status = 'OPEN'"
                ),
                {"gid": req.grievance_id},
            )
        ).scalar() or 0

        auth = self.authorize_action(
            req=req,
            scope=scope,
            domain_id=dom,
            sensitive=is_sens,
            has_open_dispute=bool(open_disputes > 0),
        )

        action_id = req.action_id or f"act-{uuid.uuid4().hex[:16]}"
        actor_label = "AI_SYSTEM" if req.requested_actor_kind == "AI_SYSTEM" else scope.actor_ref

        if auth.authorization_status != "AUTHORIZED":
            exec_status = (
                "REQUIRES_HUMAN_APPROVAL"
                if auth.authorization_status == "REQUIRES_HUMAN_APPROVAL"
                else auth.authorization_status
            )
            await session.execute(
                text(
                    """
                    INSERT INTO public.agent_action_executions (
                        action_id, idempotency_key, grievance_id, trace_id, action_type,
                        status, actor_id, actor_role, policy_decision_id, inputs_json,
                        result_json, error_message, created_at, updated_at
                    ) VALUES (
                        :aid, :idem, :gid, :tid, :atype,
                        :st, :actor, :role, :pdid, :injson,
                        :resjson, :err, :now, :now
                    )
                    """
                ),
                {
                    "aid": action_id,
                    "idem": req.idempotency_key,
                    "gid": req.grievance_id,
                    "tid": req.trace_id,
                    "atype": act,
                    "st": exec_status,
                    "actor": actor_label,
                    "role": scope.role,
                    "pdid": req.policy_decision_id,
                    "injson": json.dumps(req.payload, default=str),
                    "resjson": json.dumps({"reason_codes": auth.reason_codes}),
                    "err": auth.rationale,
                    "now": now_utc,
                },
            )
            await session.commit()
            return ActionExecutionResult(
                action_id=action_id,
                grievance_id=req.grievance_id,
                action_type=act,
                status=exec_status,  # type: ignore[arg-type]
                authorization=auth,
                actor_ref=actor_label,
                audit_event_recorded=False,
                trace_id=req.trace_id,
                error_detail=auth.rationale,
                executed_at=now_utc,
            )

        # Execute permitted typed action
        persisted_ref: str | None = req.grievance_id
        if act == "UPDATE_GRIEVANCE_STATUS":
            target = str(req.payload.get("new_status") or "").strip().lower()
            reason = str(req.payload.get("reason") or "Action Orchestrator status update").strip()
            if not is_transition_valid(curr_status, target):
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail=f"Invalid lifecycle transition from '{curr_status}' to '{target}'.",
                )
            await session.execute(
                text("UPDATE public.grievances SET status = :ts WHERE grievance_id = :gid"),
                {"ts": target, "gid": req.grievance_id},
            )
            await session.execute(
                text(
                    "INSERT INTO public.grievance_status_events "
                    "(conversation_id, grievance_id, from_state, to_state, reason, created_at) "
                    "VALUES (:cid, :gid, :fs, :ts, :rsn, :now)"
                ),
                {
                    "cid": cid,
                    "gid": req.grievance_id,
                    "fs": curr_status,
                    "ts": target,
                    "rsn": reason,
                    "now": now_utc,
                },
            )
        elif act == "ACKNOWLEDGE_GRIEVANCE":
            await session.execute(
                text("UPDATE public.grievances SET human_review_required = false WHERE grievance_id = :gid"),
                {"gid": req.grievance_id},
            )
        elif act == "CREATE_ESCALATION":
            await session.execute(
                text(
                    "INSERT INTO public.grievance_status_events "
                    "(conversation_id, grievance_id, from_state, to_state, reason, created_at) "
                    "VALUES (:cid, :gid, :fs, 'escalated', :rsn, :now)"
                ),
                {
                    "cid": cid,
                    "gid": req.grievance_id,
                    "fs": curr_status,
                    "rsn": str(req.payload.get("reason") or "Authorized escalation"),
                    "now": now_utc,
                },
            )
            await session.execute(
                text("UPDATE public.grievances SET status = 'escalated' WHERE grievance_id = :gid"),
                {"gid": req.grievance_id},
            )
        elif act == "DISPATCH_NOTIFICATION":
            notif = await enqueue_simulated_notification(
                session,
                grievance_id=req.grievance_id,
                conversation_id=cid,
                event_type=str(req.payload.get("event_type") or "STATUS_UPDATE"),
                recipient_ref=str(req.payload.get("recipient_ref") or "citizen-portal-test"),
                message=str(req.payload.get("message") or f"Update for {req.grievance_id}"),
                identity_hiding=is_sens or (dom in RESTRICTED_DOMAINS),
                sensitive=is_sens,
                idempotency_key=f"notif:{req.idempotency_key}",
            )
            persisted_ref = str(notif["outbox_id"])
        elif act in {"ASSIGN_DEPARTMENT", "ASSIGN_OFFICER", "REASSIGN_GRIEVANCE"}:
            # Fail closed unless target department/officer exists and is APPROVED
            dept_code = str(req.payload.get("department_code") or "").strip()
            officer_id = str(req.payload.get("officer_id") or "").strip()
            if dept_code:
                d_row = (
                    await session.execute(
                        text(
                            "SELECT department_code, approval_status FROM public.cipher_departments "
                            "WHERE department_code = :dc AND is_active = true"
                        ),
                        {"dc": dept_code},
                    )
                ).mappings().first()
                if not d_row or d_row["approval_status"] != "APPROVED":
                    return ActionExecutionResult(
                        action_id=action_id,
                        grievance_id=req.grievance_id,
                        action_type=act,
                        status="NOT_CONFIGURED",
                        authorization=auth,
                        actor_ref=actor_label,
                        error_detail=f"Department '{dept_code}' is not configured or not approved.",
                        trace_id=req.trace_id,
                        executed_at=now_utc,
                    )
            if officer_id:
                o_row = (
                    await session.execute(
                        text(
                            "SELECT officer_id, approval_status, sensitive_clearance "
                            "FROM public.cipher_officers WHERE officer_id = :oid AND is_active = true"
                        ),
                        {"oid": officer_id},
                    )
                ).mappings().first()
                if not o_row or o_row["approval_status"] != "APPROVED":
                    return ActionExecutionResult(
                        action_id=action_id,
                        grievance_id=req.grievance_id,
                        action_type=act,
                        status="NOT_CONFIGURED",
                        authorization=auth,
                        actor_ref=actor_label,
                        error_detail=f"Officer '{officer_id}' is not configured or not approved.",
                        trace_id=req.trace_id,
                        executed_at=now_utc,
                    )
                if (is_sens or dom in RESTRICTED_DOMAINS) and not o_row["sensitive_clearance"]:
                    raise HTTPException(
                        status_code=status.HTTP_403_FORBIDDEN,
                        detail="Cannot assign restricted grievance to officer without sensitive clearance.",
                    )

        await session.execute(
            text(
                """
                INSERT INTO public.agent_action_executions (
                    action_id, idempotency_key, grievance_id, trace_id, action_type,
                    status, actor_id, actor_role, policy_decision_id, inputs_json,
                    result_json, created_at, updated_at
                ) VALUES (
                    :aid, :idem, :gid, :tid, :atype,
                    'EXECUTED', :actor, :role, :pdid, :injson,
                    :resjson, :now, :now
                )
                """
            ),
            {
                "aid": action_id,
                "idem": req.idempotency_key,
                "gid": req.grievance_id,
                "tid": req.trace_id,
                "atype": act,
                "actor": actor_label,
                "role": scope.role,
                "pdid": req.policy_decision_id,
                "injson": json.dumps(req.payload, default=str),
                "resjson": json.dumps({"persisted_state_ref": persisted_ref}),
                "now": now_utc,
            },
        )
        await session.execute(
            text(
                "INSERT INTO public.audit_events "
                "(event_type, conversation_id, grievance_id, actor_ref, details_json, created_at) "
                "VALUES (:et, :cid, :gid, :ar, :dj, :now)"
            ),
            {
                "et": f"action_{act.lower()}",
                "cid": cid,
                "gid": req.grievance_id,
                "ar": actor_label,
                "dj": json.dumps(
                    {
                        "action_id": action_id,
                        "action_type": act,
                        "trace_id": req.trace_id,
                        "policy_decision_id": req.policy_decision_id,
                        "persisted_state_ref": persisted_ref,
                    }
                ),
                "now": now_utc,
            },
        )
        await session.commit()

        return ActionExecutionResult(
            action_id=action_id,
            grievance_id=req.grievance_id,
            action_type=act,
            status="EXECUTED",
            authorization=auth,
            persisted_state_ref=persisted_ref,
            actor_ref=actor_label,
            audit_event_recorded=True,
            trace_id=req.trace_id,
            executed_at=now_utc,
        )

    async def create_work_order(
        self,
        session: AsyncSession,
        scope: AdminScope,
        req: WorkOrderCreateRequest,
    ) -> dict[str, Any]:
        now_utc = datetime.now(timezone.utc)
        g_row = (
            await session.execute(
                text("SELECT grievance_id, conversation_id, domain_id, sensitivity_flag FROM public.grievances WHERE grievance_id = :gid"),
                {"gid": req.grievance_id},
            )
        ).mappings().first()
        if not g_row:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Grievance not found.")
        dom = str(g_row["domain_id"]).strip().upper() if g_row.get("domain_id") else None
        is_sens = bool(g_row.get("sensitivity_flag")) or (dom in RESTRICTED_DOMAINS)
        if not scope.can_access_grievance_row(dom, bool(g_row.get("sensitivity_flag"))):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Grievance not found.")

        dept_code = req.department_code.strip().upper() if req.department_code else None
        off_id = req.assigned_officer_id.strip() if req.assigned_officer_id else None
        if off_id:
            off_row = (
                await session.execute(
                    text(
                        "SELECT officer_id, is_active, approval_status, sensitive_clearance "
                        "FROM public.cipher_officers "
                        "WHERE LOWER(officer_id) = LOWER(:oid) OR LOWER(identity_ref) = LOWER(:oid) "
                        "LIMIT 1"
                    ),
                    {"oid": off_id},
                )
            ).mappings().first()
            if not off_row:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="Assigned officer does not exist in cipher_officers.",
                )
            if not bool(off_row["is_active"]) or str(off_row["approval_status"]) != "APPROVED":
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="Cannot assign work order to an inactive or unapproved officer.",
                )
            if is_sens and not bool(off_row["sensitive_clearance"]):
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Officer lacks sensitive-data clearance for this grievance.",
                )
            off_id = str(off_row["officer_id"])

        wo_id = f"wo-{uuid.uuid4().hex[:14]}"
        act_id = f"act-{uuid.uuid4().hex[:16]}"
        trace_id = req.trace_id or f"wo-{wo_id}"
        await session.execute(
            text(
                """
                INSERT INTO public.cipher_work_orders (
                    work_order_id, grievance_id, root_incident_id, department_code,
                    assigned_officer_id, title, description, priority, status,
                    due_at, created_by, trace_id, created_at, updated_at
                ) VALUES (
                    :wid, :gid, :rid, :dc, :oid, :ttl, :desc, :prio, 'OPEN',
                    :due, :by, :tid, :now, :now
                )
                """
            ),
            {
                "wid": wo_id,
                "gid": req.grievance_id,
                "rid": req.root_incident_id,
                "dc": dept_code,
                "oid": off_id,
                "ttl": req.title.strip(),
                "desc": req.description.strip(),
                "prio": req.priority,
                "due": req.due_at,
                "by": scope.actor_ref,
                "tid": trace_id,
                "now": now_utc,
            },
        )
        await session.execute(
            text(
                """
                INSERT INTO public.agent_action_executions (
                    action_id, idempotency_key, grievance_id, trace_id, action_type,
                    status, actor_id, actor_role, inputs_json, result_json, created_at, updated_at
                ) VALUES (
                    :aid, :idem, :gid, :tid, 'CREATE_WORK_ORDER',
                    'EXECUTED', :actor, :role, CAST(:inp AS jsonb), CAST(:res AS jsonb), :now, :now
                )
                """
            ),
            {
                "aid": act_id,
                "idem": f"wo:{wo_id}",
                "gid": req.grievance_id,
                "tid": trace_id,
                "actor": scope.actor_ref,
                "role": scope.role,
                "inp": json.dumps({"title": req.title.strip(), "department_code": dept_code, "assigned_officer_id": off_id, "priority": req.priority}),
                "res": json.dumps({"persisted_state_ref": wo_id, "work_order_status": "OPEN"}),
                "now": now_utc,
            },
        )
        await record_audit_event(
            session,
            event_type="work_order_created",
            conversation_id=str(g_row["conversation_id"]),
            grievance_id=req.grievance_id,
            actor_ref=scope.actor_ref,
            details={"work_order_id": wo_id, "action_id": act_id, "department_code": dept_code, "assigned_officer_id": off_id, "priority": req.priority},
        )
        await session.commit()
        return {
            "work_order_id": wo_id,
            "action_id": act_id,
            "grievance_id": req.grievance_id,
            "department_code": dept_code,
            "assigned_officer_id": off_id,
            "status": "OPEN",
            "created_by": scope.actor_ref,
            "created_at": now_utc.isoformat(),
        }

    async def list_work_orders(
        self,
        session: AsyncSession,
        scope: AdminScope,
        *,
        grievance_id: str | None = None,
        status_filter: str | None = None,
        limit: int = 50,
    ) -> list[dict[str, Any]]:
        clauses: list[str] = []
        params: dict[str, Any] = {"lim": max(1, min(200, limit))}
        if grievance_id:
            clauses.append("w.grievance_id = :gid")
            params["gid"] = grievance_id
        if status_filter:
            clauses.append("UPPER(w.status) = :st")
            params["st"] = status_filter.strip().upper()
        where_sql = ("WHERE " + " AND ".join(clauses)) if clauses else ""
        rows = (
            await session.execute(
                text(
                    f"""
                    SELECT w.work_order_id, w.grievance_id, w.root_incident_id, w.department_code,
                           w.assigned_officer_id, w.title, w.description, w.priority, w.status,
                           w.due_at, w.created_by, w.trace_id, w.created_at, w.updated_at,
                           g.domain_id, g.sensitivity_flag
                    FROM public.cipher_work_orders w
                    JOIN public.grievances g ON g.grievance_id = w.grievance_id
                    {where_sql}
                    ORDER BY w.created_at DESC
                    LIMIT :lim
                    """
                ),
                params,
            )
        ).mappings().all()
        out: list[dict[str, Any]] = []
        for r in rows:
            dom = str(r["domain_id"]).upper() if r.get("domain_id") else None
            if not scope.can_access_grievance_row(dom, bool(r.get("sensitivity_flag"))):
                continue
            out.append(
                {
                    "work_order_id": str(r["work_order_id"]),
                    "grievance_id": str(r["grievance_id"]),
                    "department_code": str(r["department_code"]) if r.get("department_code") else None,
                    "assigned_officer_id": str(r["assigned_officer_id"]) if r.get("assigned_officer_id") else None,
                    "title": str(r["title"]),
                    "description": str(r["description"]),
                    "priority": str(r["priority"]),
                    "status": str(r["status"]),
                    "due_at": r["due_at"].isoformat() if r.get("due_at") else None,
                    "created_by": str(r["created_by"]),
                    "created_at": r["created_at"].isoformat() if r.get("created_at") else None,
                    "updated_at": r["updated_at"].isoformat() if r.get("updated_at") else None,
                }
            )
        return out

    async def update_work_order(
        self,
        session: AsyncSession,
        scope: AdminScope,
        work_order_id: str,
        req: WorkOrderUpdateRequest,
    ) -> dict[str, Any]:
        row = (
            await session.execute(
                text(
                    "SELECT w.work_order_id, w.grievance_id, w.status, w.assigned_officer_id, w.department_code, "
                    "g.conversation_id, g.domain_id, g.sensitivity_flag "
                    "FROM public.cipher_work_orders w "
                    "JOIN public.grievances g ON g.grievance_id = w.grievance_id "
                    "WHERE w.work_order_id = :wid"
                ),
                {"wid": work_order_id},
            )
        ).mappings().first()
        if not row:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Work order not found.")
        dom = str(row["domain_id"]).upper() if row.get("domain_id") else None
        is_sens = bool(row.get("sensitivity_flag")) or (dom in RESTRICTED_DOMAINS)
        if not scope.can_access_grievance_row(dom, bool(row.get("sensitivity_flag"))):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Work order not found.")

        new_st = (req.status or str(row["status"])).upper()
        new_off = row["assigned_officer_id"]
        if req.assigned_officer_id is not None:
            candidate = req.assigned_officer_id.strip()
            if candidate:
                off_row = (
                    await session.execute(
                        text(
                            "SELECT officer_id, is_active, approval_status, sensitive_clearance "
                            "FROM public.cipher_officers "
                            "WHERE LOWER(officer_id) = LOWER(:oid) OR LOWER(identity_ref) = LOWER(:oid) LIMIT 1"
                        ),
                        {"oid": candidate},
                    )
                ).mappings().first()
                if not off_row or not bool(off_row["is_active"]) or str(off_row["approval_status"]) != "APPROVED":
                    raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Invalid, inactive, or unapproved officer.")
                if is_sens and not bool(off_row["sensitive_clearance"]):
                    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Officer lacks sensitive-data clearance.")
                new_off = str(off_row["officer_id"])
            else:
                new_off = None
        new_dept = row["department_code"] if req.department_code is None else (req.department_code.strip().upper() or None)
        now_utc = datetime.now(timezone.utc)
        await session.execute(
            text(
                "UPDATE public.cipher_work_orders "
                "SET status = :st, assigned_officer_id = :oid, department_code = :dc, updated_at = :now "
                "WHERE work_order_id = :wid"
            ),
            {"st": new_st, "oid": new_off, "dc": new_dept, "now": now_utc, "wid": work_order_id},
        )
        await record_audit_event(
            session,
            event_type="work_order_updated",
            conversation_id=str(row["conversation_id"]),
            grievance_id=str(row["grievance_id"]),
            actor_ref=scope.actor_ref,
            details={"work_order_id": work_order_id, "from_status": row["status"], "to_status": new_st, "assigned_officer_id": new_off, "reason": req.reason},
        )
        await session.commit()
        return {"work_order_id": work_order_id, "status": new_st, "assigned_officer_id": new_off, "department_code": new_dept, "updated_at": now_utc.isoformat()}

    async def create_resolution_proposal(
        self,
        session: AsyncSession,
        scope: AdminScope,
        req: ResolutionProposalCreateRequest,
    ) -> dict[str, Any]:
        now_utc = datetime.now(timezone.utc)
        g_row = (
            await session.execute(
                text("SELECT grievance_id, conversation_id, domain_id, sensitivity_flag FROM public.grievances WHERE grievance_id = :gid"),
                {"gid": req.grievance_id},
            )
        ).mappings().first()
        if not g_row:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Grievance not found.")
        dom = str(g_row["domain_id"]).upper() if g_row.get("domain_id") else None
        if not scope.can_access_grievance_row(dom, bool(g_row.get("sensitivity_flag"))):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Grievance not found.")

        pid = f"prop-{uuid.uuid4().hex[:14]}"
        act_id = f"act-{uuid.uuid4().hex[:16]}"
        trace_id = req.trace_id or f"prop-{pid}"
        actor = "AI_SYSTEM" if req.proposal_source == "AI_SUGGESTION" else scope.actor_ref
        await session.execute(
            text(
                """
                INSERT INTO public.cipher_resolution_proposals (
                    proposal_id, grievance_id, proposed_by, proposal_source,
                    outcome_summary, evidence_refs_json, approval_status,
                    citizen_confirmation, trace_id, created_at, updated_at
                ) VALUES (
                    :pid, :gid, :by, :src, :sum, :evs,
                    'PENDING_HUMAN_APPROVAL', 'PENDING', :tid, :now, :now
                )
                """
            ),
            {
                "pid": pid,
                "gid": req.grievance_id,
                "by": actor,
                "src": req.proposal_source,
                "sum": req.outcome_summary.strip(),
                "evs": json.dumps(req.evidence_refs),
                "tid": trace_id,
                "now": now_utc,
            },
        )
        await session.execute(
            text(
                """
                INSERT INTO public.agent_action_executions (
                    action_id, idempotency_key, grievance_id, trace_id, action_type,
                    status, actor_id, actor_role, inputs_json, result_json, created_at, updated_at
                ) VALUES (
                    :aid, :idem, :gid, :tid, 'GENERATE_RESOLUTION_PROPOSAL',
                    'REQUIRES_HUMAN_APPROVAL', :actor, :role, CAST(:inp AS jsonb), CAST(:res AS jsonb), :now, :now
                )
                """
            ),
            {
                "aid": act_id,
                "idem": f"prop:{pid}",
                "gid": req.grievance_id,
                "tid": trace_id,
                "actor": actor,
                "role": scope.role,
                "inp": json.dumps({"proposal_source": req.proposal_source}),
                "res": json.dumps({"persisted_state_ref": pid, "approval_status": "PENDING_HUMAN_APPROVAL"}),
                "now": now_utc,
            },
        )
        await record_audit_event(
            session,
            event_type="resolution_proposal_created",
            conversation_id=str(g_row["conversation_id"]),
            grievance_id=req.grievance_id,
            actor_ref=actor,
            details={"proposal_id": pid, "proposal_source": req.proposal_source, "action_id": act_id},
        )
        await session.commit()
        return {
            "proposal_id": pid,
            "action_id": act_id,
            "grievance_id": req.grievance_id,
            "approval_status": "PENDING_HUMAN_APPROVAL",
            "citizen_confirmation": "PENDING",
            "proposed_by": actor,
            "created_at": now_utc.isoformat(),
        }

    async def list_resolution_proposals(
        self,
        session: AsyncSession,
        scope: AdminScope,
        *,
        grievance_id: str | None = None,
        limit: int = 50,
    ) -> list[dict[str, Any]]:
        where_sql = "WHERE p.grievance_id = :gid" if grievance_id else ""
        params: dict[str, Any] = {"lim": max(1, min(200, limit))}
        if grievance_id:
            params["gid"] = grievance_id
        rows = (
            await session.execute(
                text(
                    f"""
                    SELECT p.proposal_id, p.grievance_id, p.proposed_by, p.proposal_source,
                           p.outcome_summary, p.approval_status, p.approved_by,
                           p.citizen_confirmation, p.created_at, p.updated_at,
                           g.domain_id, g.sensitivity_flag
                    FROM public.cipher_resolution_proposals p
                    JOIN public.grievances g ON g.grievance_id = p.grievance_id
                    {where_sql}
                    ORDER BY p.created_at DESC LIMIT :lim
                    """
                ),
                params,
            )
        ).mappings().all()
        out: list[dict[str, Any]] = []
        for r in rows:
            dom = str(r["domain_id"]).upper() if r.get("domain_id") else None
            if not scope.can_access_grievance_row(dom, bool(r.get("sensitivity_flag"))):
                continue
            out.append(
                {
                    "proposal_id": str(r["proposal_id"]),
                    "grievance_id": str(r["grievance_id"]),
                    "proposed_by": str(r["proposed_by"]),
                    "proposal_source": str(r["proposal_source"]),
                    "outcome_summary": str(r["outcome_summary"]),
                    "approval_status": str(r["approval_status"]),
                    "approved_by": str(r["approved_by"]) if r.get("approved_by") else None,
                    "citizen_confirmation": str(r["citizen_confirmation"]),
                    "created_at": r["created_at"].isoformat() if r.get("created_at") else None,
                    "updated_at": r["updated_at"].isoformat() if r.get("updated_at") else None,
                }
            )
        return out

    async def review_resolution_proposal(
        self,
        session: AsyncSession,
        scope: AdminScope,
        proposal_id: str,
        req: ProposalReviewRequest,
    ) -> dict[str, Any]:
        row = (
            await session.execute(
                text(
                    "SELECT p.proposal_id, p.grievance_id, p.approval_status, g.conversation_id, "
                    "g.domain_id, g.sensitivity_flag "
                    "FROM public.cipher_resolution_proposals p "
                    "JOIN public.grievances g ON g.grievance_id = p.grievance_id "
                    "WHERE p.proposal_id = :pid"
                ),
                {"pid": proposal_id},
            )
        ).mappings().first()
        if not row:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Resolution proposal not found.")
        dom = str(row["domain_id"]).upper() if row.get("domain_id") else None
        if not scope.can_access_grievance_row(dom, bool(row.get("sensitivity_flag"))):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Resolution proposal not found.")
        now_utc = datetime.now(timezone.utc)
        await session.execute(
            text(
                "UPDATE public.cipher_resolution_proposals "
                "SET approval_status = :st, approved_by = :by, updated_at = :now "
                "WHERE proposal_id = :pid"
            ),
            {"st": req.decision, "by": scope.actor_ref, "now": now_utc, "pid": proposal_id},
        )
        act_type = "APPROVE_RESOLUTION" if req.decision == "APPROVED" else "REJECT_RESOLUTION_PROPOSAL"
        act_id = f"act-{uuid.uuid4().hex[:16]}"
        grievance_status_after: str | None = None
        if req.decision == "APPROVED":
            gr_row = (
                await session.execute(
                    text("SELECT status FROM public.grievances WHERE grievance_id = :gid"),
                    {"gid": str(row["grievance_id"])},
                )
            ).mappings().first()
            cur_status = str(gr_row["status"] or "") if gr_row else ""
            if is_transition_valid(cur_status, "resolved"):
                await session.execute(
                    text("UPDATE public.grievances SET status = 'resolved' WHERE grievance_id = :gid"),
                    {"gid": str(row["grievance_id"])},
                )
                grievance_status_after = "resolved"
        await session.execute(
            text(
                """
                INSERT INTO public.agent_action_executions (
                    action_id, idempotency_key, grievance_id, trace_id, action_type,
                    status, actor_id, actor_role, inputs_json, result_json, created_at, updated_at
                ) VALUES (
                    :aid, :idem, :gid, :tid, :at,
                    'EXECUTED', :actor, :role, CAST(:inp AS jsonb), CAST(:res AS jsonb), :now, :now
                )
                """
            ),
            {
                "aid": act_id,
                "idem": f"proprev:{proposal_id}:{req.decision}",
                "gid": str(row["grievance_id"]),
                "tid": f"prop-{proposal_id}",
                "at": act_type,
                "actor": scope.actor_ref,
                "role": scope.role,
                "inp": json.dumps({"proposal_id": proposal_id, "reason": req.reason}),
                "res": json.dumps({
                    "persisted_state_ref": proposal_id,
                    "decision": req.decision,
                    "grievance_status": grievance_status_after,
                }),
                "now": now_utc,
            },
        )
        await record_audit_event(
            session,
            event_type="resolution_proposal_reviewed",
            conversation_id=str(row["conversation_id"]),
            grievance_id=str(row["grievance_id"]),
            actor_ref=scope.actor_ref,
            details={
                "proposal_id": proposal_id,
                "decision": req.decision,
                "reason": req.reason,
                "grievance_status": grievance_status_after,
            },
        )
        await session.commit()
        return {
            "proposal_id": proposal_id,
            "approval_status": req.decision,
            "approved_by": scope.actor_ref,
            "action_id": act_id,
            "grievance_status": grievance_status_after,
        }

    async def list_executions(
        self,
        session: AsyncSession,
        scope: AdminScope,
        *,
        grievance_id: str | None = None,
        limit: int = 50,
    ) -> list[dict[str, Any]]:
        where_sql = "WHERE e.grievance_id = :gid" if grievance_id else ""
        params: dict[str, Any] = {"lim": max(1, min(200, limit))}
        if grievance_id:
            params["gid"] = grievance_id
        rows = (
            await session.execute(
                text(
                    f"""
                    SELECT e.action_id, e.grievance_id, e.action_type, e.status, e.actor_id,
                           e.actor_role, e.inputs_json, e.result_json, e.error_message,
                           e.trace_id, e.created_at, e.updated_at,
                           g.domain_id, g.sensitivity_flag
                    FROM public.agent_action_executions e
                    JOIN public.grievances g ON g.grievance_id = e.grievance_id
                    {where_sql}
                    ORDER BY e.created_at DESC LIMIT :lim
                    """
                ),
                params,
            )
        ).mappings().all()
        out: list[dict[str, Any]] = []
        for r in rows:
            dom = str(r["domain_id"]).upper() if r.get("domain_id") else None
            if not scope.can_access_grievance_row(dom, bool(r.get("sensitivity_flag"))):
                continue
            out.append(
                {
                    "action_id": str(r["action_id"]),
                    "grievance_id": str(r["grievance_id"]),
                    "action_type": str(r["action_type"]),
                    "status": str(r["status"]),
                    "actor_id": str(r["actor_id"]),
                    "actor_role": str(r["actor_role"]),
                    "inputs": _safe_json(r.get("inputs_json")) or {},
                    "result": _safe_json(r.get("result_json")) or {},
                    "error_message": str(r["error_message"]) if r.get("error_message") else None,
                    "created_at": r["created_at"].isoformat() if r.get("created_at") else None,
                    "updated_at": r["updated_at"].isoformat() if r.get("updated_at") else None,
                }
            )
        return out

    async def approve_or_retry_execution(
        self,
        session: AsyncSession,
        scope: AdminScope,
        action_id: str,
        req: ExecutionDecisionRequest,
    ) -> ActionExecutionResult:
        existing = (
            await session.execute(
                text(
                    "SELECT action_id, grievance_id, action_type, status, inputs_json, "
                    "policy_decision_id, trace_id "
                    "FROM public.agent_action_executions WHERE action_id = :aid"
                ),
                {"aid": action_id},
            )
        ).mappings().first()
        if not existing:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Action execution not found.")

        cur_status = str(existing["status"])
        if req.mode == "approve" and cur_status != "REQUIRES_HUMAN_APPROVAL":
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=f"Action status '{cur_status}' does not await approval.")
        if req.mode == "retry" and cur_status not in ("FAILED", "RETRY_PENDING"):
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=f"Action status '{cur_status}' is not retryable.")

        retry_count = (
            await session.execute(
                text(
                    "SELECT COUNT(*) FROM public.agent_action_executions "
                    "WHERE trace_id = :tid AND idempotency_key LIKE :pfx"
                ),
                {"tid": str(existing["trace_id"]), "pfx": f"retry:{action_id}:%"},
            )
        ).scalar() or 0
        if req.mode == "retry" and int(retry_count) >= MAX_EXECUTION_RETRIES:
            raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail=f"Maximum retry limit ({MAX_EXECUTION_RETRIES}) reached.")

        inputs = _safe_json(existing.get("inputs_json")) or {}
        if not isinstance(inputs, dict):
            inputs = {}
        idem = f"approve:{action_id}" if req.mode == "approve" else f"retry:{action_id}:{int(retry_count) + 1}"
        new_req = ActionRequest(
            grievance_id=str(existing["grievance_id"]),
            action_type=str(existing["action_type"]),
            payload={**inputs, "reason": req.reason, "source_action_id": action_id},
            requested_actor_kind="HUMAN",
            policy_decision_id=existing.get("policy_decision_id"),
            human_approved=True if req.mode == "approve" else False,
            trace_id=str(existing["trace_id"]),
            idempotency_key=idem,
        )
        return await self.execute_action(session, scope, new_req)

    async def citizen_review_resolution(
        self,
        session: AsyncSession,
        *,
        citizen_id: str,
        citizen_email: str | None = None,
        req: CitizenResolutionReviewRequest,
        commit: bool = True,
    ) -> dict[str, Any]:
        now_utc = datetime.now(timezone.utc)
        row = (
            await session.execute(
                text(
                    "SELECT g.grievance_id, g.conversation_id, g.status, g.domain_id, "
                    "g.sensitivity_flag, g.citizen_email, c.external_user_id, c.channel, "
                    "c.citizen_email AS conv_email "
                    "FROM public.grievances g "
                    "LEFT JOIN public.conversations c ON c.conversation_id = g.conversation_id "
                    "WHERE g.grievance_id = :gid"
                ),
                {"gid": req.grievance_id},
            )
        ).mappings().first()
        if not row:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Grievance not found.")

        # Strict server-side ownership verification — never trust grievance_id alone!
        norm_email = (citizen_email or "").strip().lower()
        row_email = str(row.get("citizen_email") or "").strip().lower()
        conv_email = str(row.get("conv_email") or "").strip().lower()
        owner_uid = str(row.get("external_user_id") or "").strip()
        owns_by_conv = bool(owner_uid and owner_uid == citizen_id)
        owns_by_email = bool(norm_email and (row_email == norm_email or conv_email == norm_email))
        if not (owns_by_conv or owns_by_email):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Grievance not found.")

        cid = str(row["conversation_id"])
        curr_status = str(row["status"])
        dom = str(row.get("domain_id") or "").strip().upper()
        is_sens = bool(row["sensitivity_flag"]) or (dom in RESTRICTED_DOMAINS)

        if req.decision == "DISPUTE":
            notif_idem = f"disp:{req.idempotency_key}"
            existing_outbox = (
                await session.execute(
                    text("SELECT outbox_id FROM public.delivery_outbox WHERE idempotency_key = :idem"),
                    {"idem": notif_idem},
                )
            ).mappings().first()
            if existing_outbox:
                return {
                    "grievance_id": req.grievance_id,
                    "status": curr_status,
                    "idempotent_replay": True,
                }

            dispute_id = f"disp-{uuid.uuid4().hex[:14]}"
            await session.execute(
                text(
                    """
                    INSERT INTO public.grievance_disputes (
                        dispute_id, grievance_id, citizen_id, reason,
                        evidence_refs_json, previous_status, status, created_at
                    ) VALUES (
                        :did, :gid, :cit, :rsn, :evs, :prev, 'OPEN', :now
                    )
                    """
                ),
                {
                    "did": dispute_id,
                    "gid": req.grievance_id,
                    "cit": citizen_id,
                    "rsn": req.reason,
                    "evs": json.dumps(req.evidence_refs),
                    "prev": curr_status,
                    "now": now_utc,
                },
            )
            await session.execute(
                text("UPDATE public.grievances SET status = 'disputed', human_review_required = true WHERE grievance_id = :gid"),
                {"gid": req.grievance_id},
            )
            await session.execute(
                text(
                    "INSERT INTO public.grievance_status_events "
                    "(conversation_id, grievance_id, from_state, to_state, reason, created_at) "
                    "VALUES (:cid, :gid, :fs, 'disputed', :rsn, :now)"
                ),
                {"cid": cid, "gid": req.grievance_id, "fs": curr_status, "rsn": req.reason, "now": now_utc},
            )
            await session.execute(
                text(
                    "INSERT INTO public.audit_events "
                    "(event_type, conversation_id, grievance_id, actor_ref, details_json, created_at) "
                    "VALUES ('citizen_dispute_opened', :cid, :gid, :ar, :dj, :now)"
                ),
                {
                    "cid": cid,
                    "gid": req.grievance_id,
                    "ar": citizen_id,
                    "dj": json.dumps({"dispute_id": dispute_id, "previous_status": curr_status}),
                    "now": now_utc,
                },
            )
            await enqueue_simulated_notification(
                session,
                grievance_id=req.grievance_id,
                conversation_id=cid,
                event_type="CITIZEN_DISPUTE_OPENED",
                recipient_ref=citizen_id,
                message=f"Dispute {dispute_id} recorded for {req.grievance_id}; reopened for human review.",
                identity_hiding=is_sens,
                sensitive=is_sens,
                idempotency_key=notif_idem,
            )
            if commit:
                await session.commit()
            return {"grievance_id": req.grievance_id, "status": "disputed", "dispute_id": dispute_id}

        await session.execute(
            text(
                "INSERT INTO public.audit_events "
                "(event_type, conversation_id, grievance_id, actor_ref, details_json, created_at) "
                "VALUES ('citizen_resolution_confirmed', :cid, :gid, :ar, :dj, :now)"
            ),
            {
                "cid": cid,
                "gid": req.grievance_id,
                "ar": citizen_id,
                "dj": json.dumps({"status": curr_status, "idempotency_key": req.idempotency_key}),
                "now": now_utc,
            },
        )
        await enqueue_simulated_notification(
            session,
            grievance_id=req.grievance_id,
            conversation_id=cid,
            event_type="CITIZEN_RESOLUTION_CONFIRMED",
            recipient_ref=citizen_id,
            message=f"Citizen confirmed resolution for {req.grievance_id}.",
            identity_hiding=is_sens,
            sensitive=is_sens,
            idempotency_key=f"conf:{req.idempotency_key}",
        )
        if commit:
            await session.commit()
        return {"grievance_id": req.grievance_id, "status": curr_status, "citizen_confirmation": "CONFIRMED"}

    async def get_ops_summary(self, session: AsyncSession, scope: AdminScope) -> dict[str, Any]:
        depts = (await session.execute(text("SELECT COUNT(*) FROM public.cipher_departments"))).scalar() or 0
        officers = (await session.execute(text("SELECT COUNT(*) FROM public.cipher_officers"))).scalar() or 0
        work_orders = (await session.execute(text("SELECT COUNT(*) FROM public.cipher_work_orders"))).scalar() or 0
        proposals = (await session.execute(text("SELECT COUNT(*) FROM public.cipher_resolution_proposals"))).scalar() or 0
        actions = (await session.execute(text("SELECT COUNT(*) FROM public.agent_action_executions"))).scalar() or 0
        pending_approvals = (
            await session.execute(
                text("SELECT COUNT(*) FROM public.agent_action_executions WHERE status = 'REQUIRES_HUMAN_APPROVAL'")
            )
        ).scalar() or 0
        disputes_open = (
            await session.execute(text("SELECT COUNT(*) FROM public.grievance_disputes WHERE status = 'OPEN'"))
        ).scalar() or 0
        outbox = (await session.execute(text("SELECT COUNT(*) FROM public.delivery_outbox"))).scalar() or 0

        return {
            "configured_departments": int(depts),
            "configured_officers": int(officers),
            "work_orders_count": int(work_orders),
            "resolution_proposals_count": int(proposals),
            "executed_actions_count": int(actions),
            "pending_human_approvals": int(pending_approvals),
            "open_disputes_count": int(disputes_open),
            "notification_outbox_count": int(outbox),
            "department_configuration_status": "CONFIGURED" if depts > 0 else "UNCONFIGURED",
            "officer_configuration_status": "CONFIGURED" if officers > 0 else "UNCONFIGURED",
            "external_delivery_mode": "SIMULATED_LOCAL_OUTBOX",
            "actor_scope_role": scope.role,
        }

    async def register_department(
        self,
        session: AsyncSession,
        scope: AdminScope,
        req: DepartmentCreateRequest,
    ) -> dict[str, Any]:
        if scope.role not in DISTRICT_ADMIN_ROLES:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only District Administrators may configure departments.")
        dc = req.department_code.strip().upper()
        dn = req.department_name.strip()
        doms = [d.upper() for d in req.supported_domains]
        subs = [s.upper() for s in req.supported_subcategories]
        await session.execute(
            text(
                """
                INSERT INTO public.cipher_departments (
                    department_code, department_name, supported_domains_json,
                    supported_subcategories_json, jurisdiction_scope, provenance, approval_status
                ) VALUES (:dc, :dn, :doms, :subs, :jur, :prov, 'PENDING_APPROVAL')
                ON CONFLICT (department_code) DO NOTHING
                """
            ),
            {
                "dc": dc,
                "dn": dn,
                "doms": json.dumps(doms),
                "subs": json.dumps(subs),
                "jur": req.jurisdiction_scope,
                "prov": req.provenance,
            },
        )
        await session.execute(
            text(
                """
                INSERT INTO public.departments_registry (
                    department_id, display_name, clearance_level, config_json, sop_doc_ids, is_active
                ) VALUES (:did, :dn, :cl, CAST(:cfg AS jsonb), '[]'::jsonb, true)
                ON CONFLICT (department_id) DO NOTHING
                """
            ),
            {
                "did": dc,
                "dn": dn,
                "cl": "RESTRICTED" if any(d in RESTRICTED_DOMAINS for d in doms) else "STANDARD",
                "cfg": json.dumps({"domains": doms, "provenance": req.provenance}),
            },
        )
        await session.commit()
        return {"department_code": dc, "approval_status": "PENDING_APPROVAL"}

    async def register_officer(
        self,
        session: AsyncSession,
        scope: AdminScope,
        req: OfficerCreateRequest,
    ) -> dict[str, Any]:
        if scope.role not in DISTRICT_ADMIN_ROLES:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only District Administrators may configure officers.")
        await session.execute(
            text(
                """
                INSERT INTO public.cipher_officers (
                    officer_id, identity_ref, display_name, department_code,
                    allowed_domains_json, jurisdiction_scope, sensitive_clearance,
                    capacity_limit, approval_status
                ) VALUES (:oid, :iref, :dn, :dc, :doms, :jur, :sc, :cap, 'PENDING_APPROVAL')
                ON CONFLICT (officer_id) DO NOTHING
                """
            ),
            {
                "oid": req.officer_id.strip(),
                "iref": req.identity_ref.strip(),
                "dn": req.display_name.strip(),
                "dc": req.department_code,
                "doms": json.dumps([d.upper() for d in req.allowed_domains]),
                "jur": req.jurisdiction_scope,
                "sc": req.sensitive_clearance,
                "cap": req.capacity_limit,
            },
        )
        await session.commit()
        return {"officer_id": req.officer_id.strip(), "approval_status": "PENDING_APPROVAL"}

    async def get_case_ops_bundle(
        self,
        session: AsyncSession,
        scope: AdminScope,
        grievance_id: str,
    ) -> dict[str, Any]:
        """Single-round-trip CTE fetching work orders, proposals, executions, history, depts & officers."""
        g_row = (
            await session.execute(
                text(
                    "SELECT domain_id, sensitivity_flag FROM public.grievances WHERE grievance_id = :gid"
                ),
                {"gid": grievance_id},
            )
        ).mappings().first()
        if not g_row:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Grievance not found.")
        dom = str(g_row["domain_id"]).upper() if g_row.get("domain_id") else None
        if not scope.can_access_grievance_row(dom, bool(g_row.get("sensitivity_flag"))):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Grievance not found.")

        bundle = (
            await session.execute(
                text(
                    """
                    SELECT
                      COALESCE((
                        SELECT jsonb_agg(to_jsonb(w) ORDER BY w.created_at DESC)
                        FROM (SELECT work_order_id, grievance_id, department_code, assigned_officer_id,
                                     title, description, priority, status, due_at, created_by,
                                     created_at, updated_at
                              FROM public.cipher_work_orders
                              WHERE grievance_id = :gid ORDER BY created_at DESC LIMIT 30) w
                      ), '[]'::jsonb) AS work_orders,
                      COALESCE((
                        SELECT jsonb_agg(to_jsonb(p) ORDER BY p.created_at DESC)
                        FROM (SELECT proposal_id, grievance_id, proposed_by, proposal_source,
                                     outcome_summary, approval_status, approved_by,
                                     citizen_confirmation, created_at, updated_at
                              FROM public.cipher_resolution_proposals
                              WHERE grievance_id = :gid ORDER BY created_at DESC LIMIT 30) p
                      ), '[]'::jsonb) AS proposals,
                      COALESCE((
                        SELECT jsonb_agg(to_jsonb(e) ORDER BY e.created_at DESC)
                        FROM (SELECT action_id, grievance_id, action_type, status, actor_id,
                                     actor_role, inputs_json AS inputs, result_json AS result,
                                     error_message, created_at, updated_at
                              FROM public.agent_action_executions
                              WHERE grievance_id = :gid ORDER BY created_at DESC LIMIT 25) e
                      ), '[]'::jsonb) AS executions,
                      COALESCE((
                        SELECT jsonb_agg(to_jsonb(a) ORDER BY a.created_at DESC)
                        FROM (SELECT actor_ref, details_json, created_at
                              FROM public.audit_events
                              WHERE grievance_id = :gid AND event_type = 'admin_assigned'
                              ORDER BY created_at DESC LIMIT 20) a
                      ), '[]'::jsonb) AS assign_audits,
                      COALESCE((
                        SELECT jsonb_agg(to_jsonb(d) ORDER BY d.department_code)
                        FROM (SELECT department_code, department_name, supported_domains_json,
                                     jurisdiction_scope, is_active, approval_status, approved_by,
                                     provenance, version, updated_at
                              FROM public.cipher_departments
                              WHERE is_active = true ORDER BY department_code) d
                      ), '[]'::jsonb) AS departments,
                      COALESCE((
                        SELECT jsonb_agg(to_jsonb(o) ORDER BY o.display_name)
                        FROM (SELECT officer_id, identity_ref, display_name, department_code,
                                     allowed_domains_json, jurisdiction_scope, sensitive_clearance,
                                     capacity_limit, is_active, approval_status, approved_by, updated_at
                              FROM public.cipher_officers
                              WHERE is_active = true AND approval_status = 'APPROVED'
                              ORDER BY display_name) o
                      ), '[]'::jsonb) AS officers
                    """
                ),
                {"gid": grievance_id},
            )
        ).mappings().first()

        assign_history: list[dict[str, Any]] = []
        for au in (_safe_json(bundle["assign_audits"]) or [] if bundle else []):
            dj = _safe_json(au.get("details_json")) or {}
            if not isinstance(dj, dict):
                dj = {}
            assign_history.append(
                {
                    "actor_ref": str(au.get("actor_ref") or ""),
                    "from_officer": dj.get("from_officer"),
                    "to_officer": dj.get("to_officer"),
                    "from_department": dj.get("from_department"),
                    "to_department": dj.get("to_department"),
                    "reason": dj.get("reason"),
                    "created_at": au.get("created_at"),
                }
            )
        depts = []
        for d in (_safe_json(bundle["departments"]) or [] if bundle else []):
            doms = _safe_json(d.get("supported_domains_json")) or []
            depts.append(
                {
                    "department_code": d["department_code"],
                    "department_name": d["department_name"],
                    "supported_domains": [str(x).upper() for x in doms] if isinstance(doms, list) else [],
                    "supported_subcategories_count": 0,
                    "jurisdiction_scope": d["jurisdiction_scope"],
                    "is_active": bool(d["is_active"]),
                    "approval_status": d["approval_status"],
                    "approved_by": d.get("approved_by"),
                    "provenance": d["provenance"],
                    "version": d["version"],
                    "updated_at": d.get("updated_at"),
                }
            )
        officers = []
        for o in (_safe_json(bundle["officers"]) or [] if bundle else []):
            doms = _safe_json(o.get("allowed_domains_json")) or []
            officers.append(
                {
                    "officer_id": o["officer_id"],
                    "identity_ref": o["identity_ref"],
                    "display_name": o["display_name"],
                    "department_code": o.get("department_code"),
                    "allowed_domains": [str(x).upper() for x in doms] if isinstance(doms, list) else [],
                    "jurisdiction_scope": o["jurisdiction_scope"],
                    "sensitive_clearance": bool(o["sensitive_clearance"]),
                    "capacity_limit": int(o.get("capacity_limit") or 25),
                    "active_caseload": 0,
                    "utilization_pct": 0.0,
                    "is_active": bool(o["is_active"]),
                    "approval_status": o["approval_status"],
                    "approved_by": o.get("approved_by"),
                    "updated_at": o.get("updated_at"),
                }
            )
        return {
            "grievance_id": grievance_id,
            "work_orders": _safe_json(bundle["work_orders"]) or [] if bundle else [],
            "proposals": _safe_json(bundle["proposals"]) or [] if bundle else [],
            "executions": _safe_json(bundle["executions"]) or [] if bundle else [],
            "assignment_history": assign_history,
            "departments": depts,
            "officers": officers,
        }

    async def get_case_action_plan(
        self,
        session: AsyncSession,
        scope: AdminScope,
        grievance_id: str,
    ) -> dict[str, Any]:
        """Generate a policy-aware recommended action plan & evidence checklist for a grievance."""
        row = (
            await session.execute(
                text(
                    "SELECT g.grievance_id, g.domain_id, g.status, g.sensitivity_flag, "
                    "g.human_review_required, g.evidence_ids_json, g.provenance_json "
                    "FROM public.grievances g WHERE g.grievance_id = :gid"
                ),
                {"gid": grievance_id},
            )
        ).mappings().first()
        if not row:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Grievance not found.")
        dom = str(row["domain_id"]).strip().upper() if row.get("domain_id") else "GENERAL"
        is_sens = bool(row.get("sensitivity_flag")) or dom in RESTRICTED_DOMAINS
        if not scope.can_access_grievance_row(dom if dom != "GENERAL" else None, bool(row.get("sensitivity_flag"))):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Grievance not found.")

        checklist_map: dict[str, list[str]] = {
            "CYBERCRIME": [
                "Verify incident timestamp and affected account/platform URL",
                "Collect screenshot or header evidence with SHA-256 hash",
                "Confirm whether unauthorized access is ongoing",
            ],
            "ONLINE_FRAUD": [
                "Verify transaction reference / UTR number and loss amount",
                "Confirm payment channel (UPI / Card / NetBanking / Wallet)",
                "Collect bank/wallet alert screenshot & advise NCRP manual reporting",
            ],
            "WOMEN_SAFETY": [
                "Enforce identity masking & restricted access (BNS Sec. 72)",
                "Complete mandatory safeguarding officer review before any external action",
                "Preserve digital evidence chain without exposing victim identifiers",
            ],
            "CHILD_SAFETY": [
                "Apply strict CHILD_SAFETY safeguarding hold (POCSO Sec. 19(6) / JJ Act Sec. 31)",
                "Complete mandatory human review by cleared specialist officer",
                "Verify CWC coordination protocol; do NOT auto-notify external services",
            ],
        }
        steps: list[dict[str, Any]] = []
        if is_sens or bool(row.get("human_review_required")):
            steps.append({
                "step": 1,
                "action": "MANDATORY_HUMAN_REVIEW",
                "label": "Complete mandatory human review & verify policy restrictions",
                "requires_human_approval": True,
            })
        prov = _safe_json(row.get("provenance_json")) or {}
        if not (isinstance(prov, dict) and (prov.get("assigned_officer") or prov.get("assigned_department"))):
            steps.append({
                "step": len(steps) + 1,
                "action": "ASSIGN_RESPONSIBLE_OWNER",
                "label": f"Assign responsible department & officer for {dom}",
                "requires_human_approval": True,
            })
        steps.append({
            "step": len(steps) + 1,
            "action": "CREATE_WORK_ORDER",
            "label": "Create investigation work order with statutory deadline",
            "requires_human_approval": is_sens,
        })
        steps.append({
            "step": len(steps) + 1,
            "action": "COMMUNICATE_ACKNOWLEDGEMENT",
            "label": "Send acknowledgement / info request via Communicate drawer",
            "requires_human_approval": True,
        })

        return {
            "grievance_id": grievance_id,
            "domain_id": dom,
            "is_sensitive_restricted": is_sens,
            "evidence_checklist": checklist_map.get(dom, ["Verify original complaint narrative and supporting attachments"]),
            "recommended_steps": steps,
            "communication_templates": ["acknowledgement", "additional_info", "document_request", "status_update"],
            "note": "No externally visible or sensitive action executes automatically without authorized human approval.",
        }

    async def create_auto_work_order(
        self,
        session: AsyncSession,
        scope: AdminScope,
        grievance_id: str,
        *,
        human_approved: bool = False,
    ) -> dict[str, Any]:
        """Auto-create a routine work order; gate sensitive/restricted cases behind human approval."""
        g_row = (
            await session.execute(
                text(
                    "SELECT grievance_id, conversation_id, domain_id, category, status, "
                    "sensitivity_flag, provenance_json, created_at "
                    "FROM public.grievances WHERE grievance_id = :gid"
                ),
                {"gid": grievance_id},
            )
        ).mappings().first()
        if not g_row:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Grievance not found.")
        dom = str(g_row["domain_id"]).strip().upper() if g_row.get("domain_id") else None
        is_sens = bool(g_row.get("sensitivity_flag")) or (dom in RESTRICTED_DOMAINS)
        if not scope.can_access_grievance_row(dom, bool(g_row.get("sensitivity_flag"))):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Grievance not found.")

        if is_sens and not human_approved:
            now_utc = datetime.now(timezone.utc)
            act_id = f"act-{uuid.uuid4().hex[:16]}"
            idem = f"autowo-hold:{grievance_id}:{now_utc.strftime('%Y%m%d')}"
            await session.execute(
                text(
                    """
                    INSERT INTO public.agent_action_executions (
                        action_id, idempotency_key, grievance_id, trace_id, action_type,
                        status, actor_id, actor_role, inputs_json, result_json, created_at, updated_at
                    ) VALUES (
                        :aid, :idem, :gid, :tid, 'CREATE_WORK_ORDER',
                        'REQUIRES_HUMAN_APPROVAL', :actor, :role,
                        CAST(:inp AS jsonb), CAST(:res AS jsonb), :now, :now
                    )
                    ON CONFLICT (idempotency_key) DO NOTHING
                    """
                ),
                {
                    "aid": act_id,
                    "idem": idem,
                    "gid": grievance_id,
                    "tid": f"autowo-{grievance_id}",
                    "actor": scope.actor_ref,
                    "role": scope.role,
                    "inp": json.dumps({"domain_id": dom, "sensitive": True}),
                    "res": json.dumps({"reason": "Sensitive/restricted cases require explicit human approval before creating auto work orders."}),
                    "now": now_utc,
                },
            )
            await session.commit()
            return {
                "status": "REQUIRES_HUMAN_APPROVAL",
                "action_id": act_id,
                "grievance_id": grievance_id,
                "message": "Restricted/sensitive grievance requires explicit human approval to create a work order.",
            }

        plan = await self.get_case_action_plan(session, scope, grievance_id)
        dept_code = f"DEPT_{dom}" if dom in {"CYBERCRIME", "ONLINE_FRAUD", "WOMEN_SAFETY", "CHILD_SAFETY"} else None
        desc = "Checklist:\n- " + "\n- ".join(plan["evidence_checklist"])
        req = WorkOrderCreateRequest(
            grievance_id=grievance_id,
            department_code=dept_code,
            title=f"Initial verification — {g_row.get('category') or dom or 'Grievance'}",
            description=desc,
            priority="P1" if is_sens else "P2",
        )
        return await self.create_work_order(session, scope, req)

    async def check_work_order_reminders(
        self,
        session: AsyncSession,
        scope: AdminScope,
    ) -> dict[str, Any]:
        """Queue idempotent reminder records for open work orders due within 12h or overdue."""
        now_utc = datetime.now(timezone.utc)
        rows = (
            await session.execute(
                text(
                    "SELECT w.work_order_id, w.grievance_id, w.title, w.due_at, w.assigned_officer_id, "
                    "g.conversation_id, g.domain_id, g.sensitivity_flag "
                    "FROM public.cipher_work_orders w "
                    "JOIN public.grievances g ON g.grievance_id = w.grievance_id "
                    "WHERE w.status IN ('OPEN', 'IN_PROGRESS') "
                    "AND w.due_at IS NOT NULL "
                    "AND w.due_at <= (:now + interval '12 hours')"
                ),
                {"now": now_utc},
            )
        ).mappings().all()
        queued = 0
        for r in rows:
            dom = str(r["domain_id"]).upper() if r.get("domain_id") else None
            is_sens = bool(r.get("sensitivity_flag")) or (dom in RESTRICTED_DOMAINS)
            if not scope.can_access_grievance_row(dom, bool(r.get("sensitivity_flag"))):
                continue
            idem = f"worem:{r['work_order_id']}:{now_utc.strftime('%Y-%m-%d')}"
            await enqueue_simulated_notification(
                session,
                grievance_id=str(r["grievance_id"]),
                conversation_id=str(r["conversation_id"]),
                event_type="WORK_ORDER_DUE_REMINDER",
                recipient_ref=str(r.get("assigned_officer_id") or "DOMAIN_QUEUE"),
                message=f"Reminder: Work order {r['work_order_id']} ({r['title']}) is approaching or past deadline.",
                identity_hiding=is_sens,
                sensitive=is_sens,
                idempotency_key=idem,
            )
            queued += 1
        await session.commit()
        return {"checked": len(rows), "reminders_queued": queued}
