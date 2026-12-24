"""Combined read-only Case Memory + Policy Enforcement investigation service."""

from __future__ import annotations

import asyncio
import uuid
from dataclasses import asdict
from typing import Any, Literal

from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.case_memory.retrieval import CaseMemoryResponse, CaseMemoryRetrievalService
from app.policy.agent import PolicyDecisionResponse, PolicyEnforcementAgent, PolicyEvaluationRequest

InvestigationStatus = Literal["COMPLETED", "PARTIAL", "REVIEW_REQUIRED", "BLOCKED", "UNSUPPORTED"]


class CombinedInvestigationRequest(BaseModel):
    grievance_id: str
    complaint_text: str
    category_id: str | None = None
    subcategory_id: str | None = None
    category_validated: bool = False
    classification_confidence: float = 0.0
    sensitive: bool = False
    identity_hiding: bool = False
    proposed_action: str | None = None
    query_language: str = "unknown"
    actor_id: str = "system"
    actor_role: str = "system"
    top_k: int = 5
    include_auxiliary: bool = True
    trace_id: str | None = None


class CombinedInvestigationResponse(BaseModel):
    investigation_id: str
    grievance_id: str
    trace_id: str
    overall_status: InvestigationStatus
    case_memory: dict[str, Any]
    policy: PolicyDecisionResponse
    read_only: bool = True


class CombinedInvestigationService:
    """Coordinates read-only Case Memory retrieval and deterministic Policy Evaluation."""

    def __init__(
        self,
        *,
        case_memory: CaseMemoryRetrievalService | None = None,
        policy_agent: PolicyEnforcementAgent | None = None,
    ) -> None:
        self._cm = case_memory or CaseMemoryRetrievalService()
        self._policy = policy_agent or PolicyEnforcementAgent()

    async def investigate(
        self,
        *,
        req: CombinedInvestigationRequest,
        session: AsyncSession | None = None,
        session_factory: async_sessionmaker[AsyncSession] | None = None,
    ) -> CombinedInvestigationResponse:
        inv_id = f"inv-{uuid.uuid4().hex[:12]}"
        trace_id = req.trace_id or f"tr-{uuid.uuid4().hex[:12]}"

        pol_req = PolicyEvaluationRequest(
            grievance_id=req.grievance_id,
            category_id=req.category_id,
            subcategory_id=req.subcategory_id,
            classification_confidence=req.classification_confidence,
            sensitive=req.sensitive,
            identity_hiding=req.identity_hiding,
            proposed_action=req.proposed_action,  # type: ignore[arg-type]
            actor_id=req.actor_id,
            actor_role=req.actor_role,
            trace_id=trace_id,
        )

        if session_factory is not None:
            async def _run_cm() -> CaseMemoryResponse:
                async with session_factory() as s1:
                    return await self._cm.retrieve_unified(
                        s1,
                        query_text=req.complaint_text,
                        cipher_domain=req.category_id,
                        category_validated=req.category_validated,
                        grievance_id=req.grievance_id,
                        actor_role=req.actor_role,
                        query_language=req.query_language,
                        top_k=req.top_k,
                        include_auxiliary=req.include_auxiliary,
                        trace_id=trace_id,
                    )

            async def _run_pol() -> PolicyDecisionResponse:
                async with session_factory() as s2:
                    return await self._policy.evaluate(s2, pol_req)

            cm_res, pol_res = await asyncio.gather(_run_cm(), _run_pol())
        elif session is not None:
            cm_res = await self._cm.retrieve_unified(
                session,
                query_text=req.complaint_text,
                cipher_domain=req.category_id,
                category_validated=req.category_validated,
                grievance_id=req.grievance_id,
                actor_role=req.actor_role,
                query_language=req.query_language,
                top_k=req.top_k,
                include_auxiliary=req.include_auxiliary,
                trace_id=trace_id,
            )
            pol_res = await self._policy.evaluate(session, pol_req)
        else:
            raise ValueError("Either session or session_factory must be provided")

        if pol_res.evaluation_status == "POLICY_EVALUATION_FAILED":
            overall: InvestigationStatus = "BLOCKED"
        elif pol_res.evaluation_status in ("UNSUPPORTED_CATEGORY", "UNCONFIGURED_POLICY") or (
            pol_res.coverage is not None and pol_res.coverage.status == "UNSUPPORTED_CATEGORY"
        ):
            overall = "UNSUPPORTED"
        elif cm_res.retrieval_status == "RETRIEVAL_FAILED":
            overall = "PARTIAL"
        elif pol_res.action_authorization is not None and pol_res.action_authorization.status == "DENIED":
            overall = "BLOCKED"
        elif pol_res.human_review_required or pol_res.evaluation_status == "HUMAN_REVIEW_REQUIRED":
            overall = "REVIEW_REQUIRED"
        else:
            overall = "COMPLETED"

        return CombinedInvestigationResponse(
            investigation_id=inv_id,
            grievance_id=req.grievance_id,
            trace_id=trace_id,
            overall_status=overall,
            case_memory=asdict(cm_res),
            policy=pol_res,
            read_only=True,
        )
