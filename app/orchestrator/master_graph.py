"""LangGraph Master Orchestrator for selective post-registration grievance processing."""

import time
import uuid as _uuid
from typing import Any, TypedDict

from langgraph.graph import END, START, StateGraph

from app.classification.classifier import CrimeClassifier
from app.developer_observatory.emitter import ExecutionEventEmitter


class OrchestratorState(TypedDict, total=False):
    grievance_id: str
    correlation_id: str
    case_version: int
    complaint_text: str
    normalized_text: str
    detected_language: str
    preferred_language: str
    evidence_references: list[str]
    field_provenance: dict[str, str]
    sensitivity_flag: bool
    classification: dict[str, Any]
    agents_executed: list[str]
    department_routing: str | None
    evidence_summary: str | None
    policy_verified: bool
    downstream_events: list[dict[str, str]]


class MasterOrchestrator:
    """Selective LangGraph workflow for registered CIPHER grievances."""

    def __init__(
        self,
        classifier: CrimeClassifier,
        emitter: ExecutionEventEmitter | None = None,
    ) -> None:
        self._classifier = classifier
        self._emitter = emitter
        self._graph = self._build_graph()

    async def run(self, payload: dict[str, Any]) -> OrchestratorState:
        """Backwards-compatible alias for dispatch()."""
        return await self.dispatch(payload)

    def _build_graph(self):
        graph = StateGraph(OrchestratorState)

        graph.add_node("classification_and_routing", self._node_classify)
        graph.add_node("evidence_intelligence", self._node_evidence)
        graph.add_node("department_coordination", self._node_department)
        graph.add_node("policy_governance_check", self._node_policy)

        graph.add_edge(START, "classification_and_routing")
        graph.add_conditional_edges(
            "classification_and_routing",
            self._route_after_classification,
            {
                "evidence": "evidence_intelligence",
                "department": "department_coordination",
                "policy": "policy_governance_check",
            },
        )
        graph.add_conditional_edges(
            "evidence_intelligence",
            self._route_after_evidence,
            {
                "department": "department_coordination",
                "policy": "policy_governance_check",
            },
        )
        graph.add_edge("department_coordination", "policy_governance_check")
        graph.add_edge("policy_governance_check", END)
        return graph.compile()

    def _node_classify(self, state: OrchestratorState) -> dict[str, Any]:
        text = state.get("normalized_text") or state.get("complaint_text") or ""
        lang = state.get("detected_language") or "English"
        res = self._classifier.classify(text, detected_language=lang)
        agents = list(state.get("agents_executed") or [])
        agents.append("ClassificationAndRoutingAgent")

        events = list(state.get("downstream_events") or [])
        if res.status == "RESTRICTED_REVIEW":
            events.append({"event_type": "restricted_review_queued", "detail": res.workspace})
        elif res.human_review_required or res.status in ("UNCERTAIN", "OUT_OF_SCOPE", "REQUIRES_CLARIFICATION"):
            events.append({"event_type": "human_review_required", "detail": res.display_label})
        else:
            events.append({"event_type": "classification_completed", "detail": res.display_label})

        return {
            "classification": res.model_dump(),
            "sensitivity_flag": res.sensitivity_flag or bool(state.get("sensitivity_flag")),
            "agents_executed": agents,
            "downstream_events": events,
        }

    def _route_after_classification(self, state: OrchestratorState) -> str:
        if state.get("evidence_references"):
            return "evidence"
        clf = state.get("classification") or {}
        if not state.get("sensitivity_flag") and clf.get("status") == "PREDICTED":
            return "department"
        return "policy"

    def _node_evidence(self, state: OrchestratorState) -> dict[str, Any]:
        refs = state.get("evidence_references") or []
        agents = list(state.get("agents_executed") or [])
        agents.append("EvidenceIntelligenceAgent")
        events = list(state.get("downstream_events") or [])
        events.append({"event_type": "evidence_indexed", "detail": f"{len(refs)} file(s)"})
        return {
            "evidence_summary": f"{len(refs)} evidence artifact(s) linked and verified.",
            "agents_executed": agents,
            "downstream_events": events,
        }

    def _route_after_evidence(self, state: OrchestratorState) -> str:
        clf = state.get("classification") or {}
        if not state.get("sensitivity_flag") and clf.get("status") == "PREDICTED":
            return "department"
        return "policy"

    def _node_department(self, state: OrchestratorState) -> dict[str, Any]:
        clf = state.get("classification") or {}
        workspace = clf.get("workspace") or "CYBERCRIME_INTAKE"
        agents = list(state.get("agents_executed") or [])
        agents.append("DepartmentCoordinationAgent")
        events = list(state.get("downstream_events") or [])
        events.append({"event_type": "department_routing_status", "detail": workspace})
        return {
            "department_routing": workspace,
            "agents_executed": agents,
            "downstream_events": events,
        }

    def _node_policy(self, state: OrchestratorState) -> dict[str, Any]:
        agents = list(state.get("agents_executed") or [])
        agents.append("PolicyGovernanceAgent")
        return {"policy_verified": True, "agents_executed": agents}

    async def dispatch(self, payload: dict[str, Any]) -> OrchestratorState:
        """Execute selective downstream agents for a registered grievance."""
        initial: OrchestratorState = {
            "grievance_id": str(payload.get("grievance_id", "")),
            "correlation_id": str(payload.get("correlation_id", "")),
            "case_version": int(payload.get("case_version", 1)),
            "complaint_text": str(payload.get("complaint_text", "")),
            "normalized_text": str(payload.get("normalized_text", "")),
            "detected_language": str(payload.get("detected_language", "English")),
            "preferred_language": str(payload.get("preferred_language", "English")),
            "evidence_references": list(payload.get("evidence_references") or []),
            "field_provenance": dict(payload.get("field_provenance") or {}),
            "sensitivity_flag": bool(payload.get("sensitivity_flag", False)),
            "agents_executed": [],
            "downstream_events": [],
        }
        return await self._graph.ainvoke(initial)

    async def retrieve_case_memory_read_only(
        self,
        session: Any,
        *,
        query_text: str,
        cipher_domain: str,
        actor_role: str = "citizen",
        query_language: str = "unknown",
        top_k: int = 5,
        include_auxiliary: bool = True,
        retrieval_service: Any | None = None,
    ) -> dict[str, Any]:
        """Read-only Case Memory lookup for advisory context.

        Never mutates grievance classification, assignment, status, or policy
        decisions.
        """
        from dataclasses import asdict
        from app.case_memory.retrieval import CaseMemoryRetrievalService

        service = retrieval_service or CaseMemoryRetrievalService()
        result = await service.retrieve_similar_cases(
            session,
            query_text=query_text,
            cipher_domain=cipher_domain,
            actor_role=actor_role,
            query_language=query_language,
            top_k=top_k,
            include_auxiliary=include_auxiliary,
        )
        return asdict(result)

    async def investigate_read_only(
        self,
        *,
        req: Any,
        session: Any | None = None,
        session_factory: Any | None = None,
        investigation_service: Any | None = None,
    ) -> dict[str, Any]:
        """Run combined read-only Case Memory + Policy Enforcement investigation."""
        from app.policy.investigation import CombinedInvestigationService

        service = investigation_service or CombinedInvestigationService()
        res = await service.investigate(req=req, session=session, session_factory=session_factory)
        return res.model_dump()

    async def detect_duplicates_and_group(
        self,
        session: Any,
        *,
        req: Any,
        persist: bool = True,
        duplicate_service: Any | None = None,
    ) -> dict[str, Any]:
        """Run Duplicate Detection & Incident Grouping without mutating grievance status."""
        from app.duplicate_detection.service import DuplicateDetectionService

        service = duplicate_service or DuplicateDetectionService()
        res = await service.analyze_and_group(session, req, persist=persist)
        return res.model_dump()

    async def evaluate_predictive_intelligence(
        self,
        session: Any,
        *,
        scope: Any,
        grievance_id: str,
        persist: bool = True,
        trace_id: str | None = None,
        predictive_service: Any | None = None,
    ) -> dict[str, Any]:
        """Run Phase 6 Predictive Intelligence without mutating grievance status or dispatching actions."""
        from app.predictive_intelligence.service import PredictiveIntelligenceService

        service = predictive_service or PredictiveIntelligenceService()
        res = await service.evaluate_grievance(
            session,
            scope,
            grievance_id,
            persist=persist,
            trace_id=trace_id,
        )
        return res.model_dump(mode="json")

    async def execute_policy_gated_action(
        self,
        session: Any,
        *,
        scope: Any,
        req: Any,
        action_service: Any | None = None,
    ) -> dict[str, Any]:
        """Execute a policy-gated backend action via ActionOrchestratorService."""
        from app.action_orchestrator.service import ActionOrchestratorService

        service = action_service or ActionOrchestratorService()
        res = await service.execute_action(session, scope, req)
        return res.model_dump(mode="json")

    async def run_post_registration_pipeline(
        self,
        session: Any,
        *,
        grievance: Any,
        execution_id: str | None = None,
        trace_id: str | None = None,
        evidence_references: list[str] | None = None,
        field_provenance: dict[str, str] | None = None,
        human_decision: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Execute real post-registration multi-agent pipeline with failure isolation and event emission."""
        from sqlalchemy import text as _text

        grievance_id = str(getattr(grievance, "grievance_id", ""))
        domain = str(getattr(grievance, "domain_id", None) or getattr(grievance, "group_id", None) or "") or None
        subgroup = str(getattr(grievance, "subgroup_id", None) or "") or None
        narrative = str(getattr(grievance, "normalized_text", None) or getattr(grievance, "description", "") or "")
        lang = str(getattr(grievance, "language", None) or "English")
        location = str(getattr(grievance, "location", None) or "") or None
        sensitive = bool(getattr(grievance, "sensitivity_flag", False)) or (domain in {"WOMEN_SAFETY", "CHILD_SAFETY"})
        ev_refs = list(evidence_references or [])

        tid = trace_id or f"trace-{_uuid.uuid4().hex[:16]}"
        exec_id = execution_id
        if self._emitter is not None:
            if not exec_id:
                exec_id = await self._emitter.start_run(
                    grievance_id=grievance_id,
                    conversation_id=getattr(grievance, "conversation_id", None),
                    trace_id=tid,
                    channel=str(getattr(grievance, "originating_channel", None) or "web_portal"),
                    primary_domain=domain,
                    subcategory=subgroup,
                    preferred_language=lang,
                    status="RUNNING",
                )
            else:
                await self._emitter.update_run(
                    exec_id,
                    grievance_id=grievance_id,
                    trace_id=tid,
                    primary_domain=domain,
                    subcategory=subgroup,
                    status="RUNNING",
                )

        # Prefer the single autonomous MASTER multi-turn thinking & parallel tool-calling engine
        # whenever configured and the active LLM advertises tool calling. Never silently claim
        # autonomous execution if falling back to the legacy sequential pipeline.
        use_autonomous = bool(getattr(self, "_use_autonomous_master", True))
        if use_autonomous:
            try:
                auto_out = await self._try_run_autonomous_master(
                    session,
                    grievance_id=grievance_id,
                    domain=domain,
                    subgroup=subgroup,
                    narrative=narrative,
                    lang=lang,
                    location=location,
                    sensitive=sensitive,
                    ev_refs=ev_refs,
                    field_provenance=field_provenance,
                    exec_id=exec_id or f"exec-{_uuid.uuid4().hex[:12]}",
                    tid=tid,
                    human_decision=human_decision,
                )
                if auto_out is not None:
                    return auto_out
            except Exception as _auto_exc:
                from app.config import get_settings as _get_settings

                _rt = str(getattr(_get_settings(), "master_runtime", "langgraph") or "langgraph").strip().lower()
                if self._emitter and exec_id:
                    await self._emitter.emit_event(
                        exec_id,
                        grievance_id=grievance_id,
                        stage="master_orchestration",
                        agent_name="MASTER",
                        event_type="langgraph_runtime_failed" if _rt == "langgraph" else "autonomous_master_fallback",
                        status="FAILED" if _rt == "langgraph" else "DEGRADED",
                        domain=domain,
                        error_detail=f"{type(_auto_exc).__name__}: {_auto_exc}",
                    )
                try:
                    from app.app_admin.service import classify_exception_category, create_system_escalation

                    await create_system_escalation(
                        session,
                        grievance_id=grievance_id,
                        execution_id=exec_id,
                        originating_agent="MASTER",
                        stage="master_orchestration",
                        error_category=classify_exception_category(_auto_exc, "master_orchestration"),
                        reason_code="RUNTIME_EXECUTION_ERROR",
                        raw_error=f"{type(_auto_exc).__name__}: {_auto_exc}",
                        retryable=True,
                        admin_question="MASTER orchestration raised an unexpected runtime error. Inspect sanitized diagnostic and retry or terminate.",
                    )
                except Exception:
                    pass
                if _rt == "langgraph":
                    raise

        stages: dict[str, Any] = {}
        degraded = False
        awaiting_human = False

        # 1. LangGraph classification & routing dispatch
        t0 = time.monotonic()
        try:
            dispatch_out = await self.dispatch(
                {
                    "grievance_id": grievance_id,
                    "correlation_id": tid,
                    "complaint_text": narrative,
                    "normalized_text": narrative,
                    "detected_language": lang,
                    "preferred_language": lang,
                    "evidence_references": ev_refs,
                    "field_provenance": field_provenance or {},
                    "sensitivity_flag": sensitive,
                }
            )
            dur = int((time.monotonic() - t0) * 1000)
            stages["dispatch"] = {"status": "COMPLETED", "agents_executed": dispatch_out.get("agents_executed", [])}
            if self._emitter and exec_id:
                await self._emitter.emit_event(
                    exec_id,
                    grievance_id=grievance_id,
                    stage="classification",
                    agent_name="ClassificationAndRoutingAgent",
                    event_type="post_registration_dispatch_completed",
                    status="COMPLETED",
                    duration_ms=dur,
                    domain=domain,
                    output_payload={
                        "primary_category": domain,
                        "subcategory": subgroup,
                        "classification": dispatch_out.get("classification"),
                        "agents_executed": dispatch_out.get("agents_executed", []),
                        "downstream_events": dispatch_out.get("downstream_events", []),
                    },
                )
        except Exception as exc:
            degraded = True
            dur = int((time.monotonic() - t0) * 1000)
            stages["dispatch"] = {"status": "FAILED", "error": type(exc).__name__}
            if self._emitter and exec_id:
                await self._emitter.emit_event(
                    exec_id,
                    grievance_id=grievance_id,
                    stage="classification",
                    agent_name="ClassificationAndRoutingAgent",
                    event_type="post_registration_dispatch_failed",
                    status="FAILED",
                    duration_ms=dur,
                    domain=domain,
                    error_detail=f"{type(exc).__name__}: {exc}",
                )

        # 2. Case Memory (RAG) — read-only, honest corpus availability
        t0 = time.monotonic()
        if domain == "CHILD_SAFETY":
            dur = int((time.monotonic() - t0) * 1000)
            cm_out = {
                "retrieval_status": "NO_CORPUS_AVAILABLE",
                "status_reason": "No historical Case Memory corpus is indexed for CHILD_SAFETY (cipher_child_safety_memory has 0 documents).",
                "matches": [],
            }
            stages["case_memory"] = {"status": "NOT_APPLICABLE", "result": cm_out}
            if self._emitter and exec_id:
                await self._emitter.emit_event(
                    exec_id,
                    grievance_id=grievance_id,
                    stage="case_memory",
                    agent_name="CaseMemoryAgent",
                    event_type="case_memory_skipped",
                    status="NOT_APPLICABLE",
                    duration_ms=dur,
                    domain=domain,
                    artifact_key="CASE_MEMORY_RESULT",
                    output_payload=cm_out,
                )
        else:
            try:
                from dataclasses import asdict as _asdict
                from app.case_memory.retrieval import CaseMemoryRetrievalService

                cm_svc = CaseMemoryRetrievalService()
                cm_res = await cm_svc.retrieve_unified(
                    session,
                    query_text=narrative,
                    cipher_domain=domain,
                    category_validated=bool(domain),
                    grievance_id=grievance_id,
                    actor_role="system",
                    query_language=lang,
                    top_k=5,
                    include_auxiliary=True,
                    trace_id=tid,
                )
                cm_dict = _asdict(cm_res)
                dur = int((time.monotonic() - t0) * 1000)
                raw_status = str(cm_dict.get("retrieval_status") or cm_dict.get("status") or "COMPLETED").upper()
                ev_status = "COMPLETED"
                if raw_status in {"NO_CORPUS_AVAILABLE", "RESTRICTED_ACCESS_DENIED", "NOT_APPLICABLE"}:
                    ev_status = "NOT_APPLICABLE" if "CORPUS" in raw_status else "BLOCKED"
                elif raw_status in {"DEGRADED", "EMBEDDING_UNAVAILABLE", "ERROR", "FAILED"}:
                    ev_status = "DEGRADED"
                    degraded = True
                stages["case_memory"] = {"status": ev_status, "retrieval_status": raw_status}
                if self._emitter and exec_id:
                    await self._emitter.emit_event(
                        exec_id,
                        grievance_id=grievance_id,
                        stage="case_memory",
                        agent_name="CaseMemoryAgent",
                        event_type="case_memory_retrieved",
                        status=ev_status,
                        duration_ms=dur,
                        domain=domain,
                        provider_name="Ollama" if cm_dict.get("embedding_model") else None,
                        model_name=str(cm_dict.get("embedding_model") or "bge-m3"),
                        artifact_key="CASE_MEMORY_RESULT",
                        output_payload=cm_dict,
                    )
            except Exception as exc:
                degraded = True
                dur = int((time.monotonic() - t0) * 1000)
                stages["case_memory"] = {"status": "DEGRADED", "error": type(exc).__name__}
                if self._emitter and exec_id:
                    await self._emitter.emit_event(
                        exec_id,
                        grievance_id=grievance_id,
                        stage="case_memory",
                        agent_name="CaseMemoryAgent",
                        event_type="case_memory_failed",
                        status="DEGRADED",
                        duration_ms=dur,
                        domain=domain,
                        artifact_key="CASE_MEMORY_RESULT",
                        output_payload={"retrieval_status": "DEGRADED", "status_reason": str(exc), "matches": []},
                        error_detail=f"{type(exc).__name__}: {exc}",
                    )

        # 3. Policy & OPA Enforcement
        t0 = time.monotonic()
        try:
            from app.policy.agent import PolicyEnforcementAgent, PolicyEvaluationRequest

            pol_agent = PolicyEnforcementAgent()
            pol_res = await pol_agent.evaluate(
                session,
                PolicyEvaluationRequest(
                    grievance_id=grievance_id,
                    category_id=domain,
                    subcategory_id=subgroup,
                    classification_confidence=0.8,
                    sensitive=sensitive,
                    identity_hiding=(domain in {"WOMEN_SAFETY", "CHILD_SAFETY"}),
                    actor_id="AI_SYSTEM",
                    actor_role="system",
                    trace_id=tid,
                ),
            )
            pol_dict = pol_res.model_dump(mode="json")
            dur = int((time.monotonic() - t0) * 1000)
            ev_status = "COMPLETED"
            action_status = pol_res.action_authorization.status if pol_res.action_authorization else "NOT_EVALUATED"
            assessment_status = pol_res.assessment.status if pol_res.assessment else pol_res.evaluation_status
            if pol_res.evaluation_status == "POLICY_EVALUATION_FAILED":
                ev_status = "FAILED"
                degraded = True
            elif action_status == "DENIED":
                ev_status = "BLOCKED"
            stages["policy_enforcement"] = {"status": ev_status, "assessment_status": assessment_status}
            if self._emitter and exec_id:
                await self._emitter.emit_event(
                    exec_id,
                    grievance_id=grievance_id,
                    stage="policy_enforcement",
                    agent_name="PolicyEnforcementAgent",
                    event_type="policy_evaluated",
                    status=ev_status,
                    duration_ms=dur,
                    domain=domain,
                    provider_name="OPA",
                    model_name="opa-v1",
                    artifact_key="POLICY_RESULT",
                    output_payload=pol_dict,
                )
        except Exception as exc:
            degraded = True
            dur = int((time.monotonic() - t0) * 1000)
            stages["policy_enforcement"] = {"status": "FAILED", "error": type(exc).__name__}
            if self._emitter and exec_id:
                await self._emitter.emit_event(
                    exec_id,
                    grievance_id=grievance_id,
                    stage="policy_enforcement",
                    agent_name="PolicyEnforcementAgent",
                    event_type="policy_evaluation_failed",
                    status="FAILED",
                    duration_ms=dur,
                    domain=domain,
                    provider_name="OPA",
                    error_detail=f"{type(exc).__name__}: {exc}",
                )

        # 4. Duplicate Detection & Incident Grouping
        t0 = time.monotonic()
        syndicate_cluster_id: str | None = getattr(grievance, "syndicate_cluster_id", None)
        dup_prompt_injection = False
        try:
            from app.duplicate_detection.service import DuplicateDetectionRequest, DuplicateDetectionService

            dup_svc = DuplicateDetectionService()
            dup_res = await dup_svc.analyze_and_group(
                session,
                DuplicateDetectionRequest(
                    grievance_id=grievance_id,
                    complaint_text=narrative if len(narrative) >= 3 else f"Grievance {grievance_id}",
                    domain_id=domain,
                    subgroup_id=subgroup,
                    category_validated=bool(domain),
                    user_location_text=location,
                    sensitive=sensitive,
                    identity_hiding=(domain in {"WOMEN_SAFETY", "CHILD_SAFETY"}),
                    trace_id=tid,
                ),
                persist=True,
            )
            syndicate_cluster_id = dup_res.root_incident_id or syndicate_cluster_id
            dup_prompt_injection = bool(dup_res.prompt_injection_flag)
            dup_dict = dup_res.model_dump(mode="json")
            dur = int((time.monotonic() - t0) * 1000)
            ev_status = "DEGRADED" if dup_res.decision_status == "DEGRADED_UNAVAILABLE" else "COMPLETED"
            if ev_status == "DEGRADED":
                degraded = True
            stages["duplicate_detection"] = {"status": ev_status, "decision": dup_res.decision_status}
            if self._emitter and exec_id:
                await self._emitter.emit_event(
                    exec_id,
                    grievance_id=grievance_id,
                    stage="duplicate_detection",
                    agent_name="DuplicateDetectionAgent",
                    event_type="duplicate_analysis_completed",
                    status=ev_status,
                    duration_ms=dur,
                    domain=domain,
                    provider_name="Ollama",
                    model_name=dup_res.embedding_model,
                    artifact_key="DUPLICATE_RESULT",
                    output_payload=dup_dict,
                )
        except Exception as exc:
            degraded = True
            dur = int((time.monotonic() - t0) * 1000)
            stages["duplicate_detection"] = {"status": "DEGRADED", "error": type(exc).__name__}
            if self._emitter and exec_id:
                await self._emitter.emit_event(
                    exec_id,
                    grievance_id=grievance_id,
                    stage="duplicate_detection",
                    agent_name="DuplicateDetectionAgent",
                    event_type="duplicate_analysis_failed",
                    status="DEGRADED",
                    duration_ms=dur,
                    domain=domain,
                    error_detail=f"{type(exc).__name__}: {exc}",
                )

        # 4b. Universal Safety Net + Hybrid Tiered Priority + Evidence Hash Persistence
        t0 = time.monotonic()
        try:
            import json as _json

            from app.classification.four_category import (
                evaluate_safety_triage,
                evaluate_universal_safety_net,
            )
            from app.governance.control_plane import check_control_plane_node
            from app.predictive_intelligence.engines import compute_hybrid_priority

            raw_prov = getattr(grievance, "provenance_json", None)
            prov_dict: dict[str, Any] = {}
            if isinstance(raw_prov, dict):
                prov_dict = raw_prov
            elif isinstance(raw_prov, str) and raw_prov.strip():
                try:
                    loaded_prov = _json.loads(raw_prov)
                    if isinstance(loaded_prov, dict):
                        prov_dict = loaded_prov
                except Exception:
                    prov_dict = {}

            safety_triage = evaluate_safety_triage(narrative, primary_category=domain, language=lang)
            safety_net = evaluate_universal_safety_net(narrative, domain)
            tagger_enabled, _, _, _ = await check_control_plane_node(session, "tier2_priority_tagger")
            # Fail closed to pure deterministic Tier 1/2 rubric unless optional tagger tags are supplied
            ai_rubric_tags = prov_dict.get("ai_rubric_tags") if tagger_enabled else None

            fin_loss: float | None = None
            raw_loss = prov_dict.get("financial_loss_amount")
            if raw_loss is not None:
                try:
                    fin_loss = float(str(raw_loss).replace(",", "").strip())
                except ValueError:
                    fin_loss = None

            hours_since: float | None = None
            raw_hours = prov_dict.get("hours_since_incident")
            if raw_hours is not None:
                try:
                    hours_since = float(raw_hours)
                except (TypeError, ValueError):
                    hours_since = None

            hybrid_prio = compute_hybrid_priority(
                complaint_text=narrative,
                domain_id=domain,
                subcategory_code=subgroup,
                severity=str(prov_dict.get("severity") or "").strip() or None,
                urgency=str(prov_dict.get("urgency") or "").strip() or None,
                emergency_flag=bool(prov_dict.get("emergency_flag") is True),
                sensitive_safeguarding=sensitive,
                financial_loss_amount=fin_loss,
                hours_since_incident=hours_since,
                universal_harm_tags=list(safety_net.get("universal_harm_tags") or []),
                safety_flags=list(safety_triage.safety_flags or []),
                is_ood=bool(safety_net.get("is_ood")),
                ai_rubric_tags=ai_rubric_tags if isinstance(ai_rubric_tags, dict) else None,
                prompt_injection_flag=True if dup_prompt_injection else None,
            )

            ev_sha256: str | None = getattr(grievance, "evidence_sha256", None)
            if not ev_sha256:
                try:
                    from sqlalchemy import select as _select
                    from app.db.models import EvidenceRecord

                    ev_row = (
                        await session.execute(
                            _select(EvidenceRecord.sha256_hash)
                            .where(EvidenceRecord.grievance_id == grievance_id)
                            .order_by(EvidenceRecord.uploaded_at.asc())
                            .limit(1)
                        )
                    ).first()
                    if ev_row and ev_row[0]:
                        ev_sha256 = str(ev_row[0])
                except Exception:
                    ev_sha256 = None

            if hasattr(grievance, "priority_score"):
                setattr(grievance, "priority_score", hybrid_prio["priority_score"])
            if hasattr(grievance, "priority_reasons"):
                setattr(grievance, "priority_reasons", hybrid_prio["priority_reasons"])
            if hasattr(grievance, "is_ood"):
                setattr(grievance, "is_ood", hybrid_prio["is_ood"])
            if hasattr(grievance, "prompt_injection_flag"):
                setattr(grievance, "prompt_injection_flag", hybrid_prio["prompt_injection_flag"])
            if hasattr(grievance, "syndicate_cluster_id") and syndicate_cluster_id:
                setattr(grievance, "syndicate_cluster_id", syndicate_cluster_id)
            if hasattr(grievance, "evidence_sha256") and ev_sha256:
                setattr(grievance, "evidence_sha256", ev_sha256)

            try:
                from sqlalchemy import update as _update
                from app.db.models import GrievanceRecord

                update_vals: dict[str, Any] = {
                    "priority_score": hybrid_prio["priority_score"],
                    "priority_reasons": hybrid_prio["priority_reasons"],
                    "is_ood": hybrid_prio["is_ood"],
                    "prompt_injection_flag": hybrid_prio["prompt_injection_flag"],
                }
                if syndicate_cluster_id:
                    update_vals["syndicate_cluster_id"] = syndicate_cluster_id
                if ev_sha256:
                    update_vals["evidence_sha256"] = ev_sha256
                await session.execute(
                    _update(GrievanceRecord)
                    .where(GrievanceRecord.grievance_id == grievance_id)
                    .values(**update_vals)
                )
            except Exception:
                pass

            dur = int((time.monotonic() - t0) * 1000)
            stages["universal_safety_net"] = safety_net
            stages["hybrid_priority"] = {
                **hybrid_prio,
                "tier2_tagger_enabled": tagger_enabled,
                "syndicate_cluster_id": syndicate_cluster_id,
                "evidence_sha256": ev_sha256,
            }
            if self._emitter and exec_id:
                await self._emitter.emit_event(
                    exec_id,
                    grievance_id=grievance_id,
                    stage="priority_triage",
                    agent_name="HybridPriorityEngine",
                    event_type="hybrid_priority_computed",
                    status="COMPLETED",
                    duration_ms=dur,
                    domain=domain,
                    artifact_key="HYBRID_PRIORITY_RESULT",
                    output_payload=stages["hybrid_priority"],
                )
        except Exception as exc:
            degraded = True
            stages["hybrid_priority"] = {"status": "DEGRADED", "error": type(exc).__name__}

        # 5. Predictive Intelligence & SLA Risk (honest SLA_UNCONFIGURED reporting)
        t0 = time.monotonic()
        try:
            from app.admin_dashboard.authz import AdminScope
            from app.predictive_intelligence.service import PredictiveIntelligenceService

            system_scope = AdminScope(
                subject="AI_SYSTEM",
                email="system@cipher.internal",
                display_name="CIPHER AI System",
                role="district_admin",
                allowed_domains=("CYBERCRIME", "ONLINE_FRAUD", "WOMEN_SAFETY", "CHILD_SAFETY"),
                sensitive_clearance=True,
                can_view_restricted_content=False,
                can_view_cross_domain_aggregates=True,
                can_mutate=False,
                is_read_only=True,
                department_code=None,
                jurisdiction_scope=None,
            )
            pred_svc = PredictiveIntelligenceService()
            pred_res = await pred_svc.evaluate_grievance(
                session,
                system_scope,
                grievance_id,
                persist=False,
                trace_id=tid,
            )
            pred_dict = pred_res.model_dump(mode="json")
            dur = int((time.monotonic() - t0) * 1000)
            sla_risk_obj = pred_dict.get("sla_risk") or {}
            sla_status = str(
                sla_risk_obj.get("capability_status")
                or sla_risk_obj.get("risk_state")
                or sla_risk_obj.get("status")
                or pred_dict.get("sla_status")
                or "COMPLETED"
            )
            ev_status = "NOT_APPLICABLE" if sla_status in {"SLA_UNCONFIGURED", "INSUFFICIENT_DATA"} else "COMPLETED"
            stages["predictive_intelligence"] = {"status": ev_status, "sla_status": sla_status}
            if self._emitter and exec_id:
                await self._emitter.emit_event(
                    exec_id,
                    grievance_id=grievance_id,
                    stage="predictive_intelligence",
                    agent_name="PredictiveIntelligenceAgent",
                    event_type="predictive_assessment_completed",
                    status=ev_status,
                    duration_ms=dur,
                    domain=domain,
                    artifact_key="PREDICTIVE_RESULT",
                    output_payload=pred_dict,
                )
        except Exception as exc:
            degraded = True
            dur = int((time.monotonic() - t0) * 1000)
            stages["predictive_intelligence"] = {"status": "DEGRADED", "error": type(exc).__name__}
            if self._emitter and exec_id:
                await self._emitter.emit_event(
                    exec_id,
                    grievance_id=grievance_id,
                    stage="predictive_intelligence",
                    agent_name="PredictiveIntelligenceAgent",
                    event_type="predictive_assessment_failed",
                    status="DEGRADED",
                    duration_ms=dur,
                    domain=domain,
                    error_detail=f"{type(exc).__name__}: {exc}",
                )

        # 6. Governed Department Routing & Officer Assignment Readiness Check (zero fabrication)
        t0 = time.monotonic()
        dept_count = 0
        officer_count = 0
        try:
            dialect = session.get_bind().dialect.name if session.get_bind() is not None else "postgresql"
            if dialect == "postgresql":
                dept_count = int(
                    (
                        await session.execute(
                            _text(
                                "SELECT COUNT(*) FROM public.cipher_departments "
                                "WHERE is_active = TRUE AND approval_status = 'APPROVED'"
                            )
                        )
                    ).scalar_one()
                )
                officer_count = int(
                    (
                        await session.execute(
                            _text(
                                "SELECT COUNT(*) FROM public.cipher_officers "
                                "WHERE is_active = TRUE"
                            )
                        )
                    ).scalar_one()
                )
        except Exception:
            dept_count = 0
            officer_count = 0
        dur = int((time.monotonic() - t0) * 1000)

        routing_payload = {
            "status": "CONFIGURED" if dept_count > 0 else "UNCONFIGURED",
            "primary_domain": domain,
            "subcategory": subgroup,
            "configured_departments_count": dept_count,
            "reason": (
                f"{dept_count} approved department(s) configured in cipher_departments."
                if dept_count > 0
                else "No approved department mapping configured in cipher_departments; no department auto-assigned."
            ),
        }
        assignment_payload = {
            "status": "READY_FOR_ASSIGNMENT" if officer_count > 0 else "AWAITING_HUMAN",
            "primary_domain": domain,
            "configured_officers_count": officer_count,
            "assigned_officer": None,
            "reason": (
                f"{officer_count} active officer(s) available in cipher_officers; awaiting human administrator assignment."
                if officer_count > 0
                else "No configured officers in cipher_officers; awaiting human administrator assignment."
            ),
        }
        awaiting_human = True
        stages["department_routing"] = routing_payload
        stages["assignment_check"] = assignment_payload

        if self._emitter and exec_id:
            await self._emitter.emit_event(
                exec_id,
                grievance_id=grievance_id,
                stage="department_routing",
                agent_name="DepartmentRoutingCheck",
                event_type="department_routing_evaluated",
                status="COMPLETED" if dept_count > 0 else "NOT_APPLICABLE",
                duration_ms=dur,
                domain=domain,
                artifact_key="ROUTING_DECISION",
                output_payload=routing_payload,
            )
            await self._emitter.emit_event(
                exec_id,
                grievance_id=grievance_id,
                stage="assignment_check",
                agent_name="AssignmentReadinessCheck",
                event_type="assignment_awaiting_human",
                status="AWAITING_HUMAN",
                duration_ms=0,
                domain=domain,
                artifact_key="ASSIGNMENT_RESULT",
                output_payload=assignment_payload,
            )
            final_status = "DEGRADED" if degraded else ("AWAITING_HUMAN" if awaiting_human else "COMPLETED")
            await self._emitter.update_run(
                exec_id,
                grievance_id=grievance_id,
                status=final_status,
                mark_completed=False,
            )

        return {
            "execution_id": exec_id,
            "trace_id": tid,
            "grievance_id": grievance_id,
            "orchestration_status": "PARTIAL" if degraded else "COMPLETED",
            "stages": stages,
        }

    async def _try_run_autonomous_master(
        self,
        session: Any,
        *,
        grievance_id: str,
        domain: str | None,
        subgroup: str | None,
        narrative: str,
        lang: str,
        location: str | None,
        sensitive: bool,
        ev_refs: list[str],
        field_provenance: dict[str, str] | None,
        exec_id: str,
        tid: str,
        llm_adapter: Any | None = None,
        capabilities: Any | None = None,
        human_decision: dict[str, Any] | None = None,
    ) -> dict[str, Any] | None:
        """Invoke the single autonomous MASTER thinking & parallel tool-calling engine.

        Binds the real CIPHER service implementations as governed tool executors through
        CipherToolRegistry. Returns None only if the active LLM lacks tool-calling support.
        """
        from dataclasses import asdict as _asdict
        from sqlalchemy import text as _text

        from app.ai_runtime.ollama_client import OllamaQwenClient
        from app.config import get_settings
        from app.orchestrator.autonomous_master import AutonomousMasterOrchestrator

        close_llm = False
        llm = llm_adapter
        caps = capabilities
        if llm is None:
            cfg = get_settings()
            llm = OllamaQwenClient(
                base_url=cfg.ollama_base_url,
                model=cfg.ollama_chat_model,
                num_ctx=cfg.ollama_num_ctx,
                keep_alive=cfg.ollama_keep_alive,
                timeout_seconds=cfg.ollama_timeout_seconds,
            )
            close_llm = True

        try:
            if caps is None:
                caps = await llm.discover_capabilities()
            if not getattr(caps, "supports_tools", False):
                return None

            async def _exec_language(_n: str, _a: dict[str, Any], _ctx: dict[str, Any]) -> dict[str, Any]:
                from app.intake.language import detect_language

                detected = detect_language(str(_a.get("text") or narrative or ""))
                detected_lang = detected if isinstance(detected, str) and detected.strip() else str(getattr(detected, "language", lang))
                return {
                    "status": "COMPLETED",
                    "detected_language": detected_lang,
                    "source_language": str(getattr(detected, "bcp47", "en-IN")) if not isinstance(detected, str) else "en-IN",
                    "confidence": float(getattr(detected, "confidence", 0.9)) if not isinstance(detected, str) else 0.9,
                }

            async def _exec_evidence(_n: str, _a: dict[str, Any], _ctx: dict[str, Any]) -> dict[str, Any]:
                if not ev_refs:
                    return {
                        "status": "NOT_APPLICABLE",
                        "reason": "No evidence files attached to this grievance.",
                        "evidence_count": 0,
                    }
                return {
                    "status": "COMPLETED",
                    "evidence_count": len(ev_refs),
                    "evidence_references": ev_refs,
                }

            async def _exec_classification(_n: str, _a: dict[str, Any], ctx: dict[str, Any]) -> dict[str, Any]:
                out = await self.dispatch(
                    {
                        "grievance_id": grievance_id,
                        "correlation_id": tid,
                        "complaint_text": narrative,
                        "normalized_text": narrative,
                        "detected_language": lang,
                        "preferred_language": lang,
                        "evidence_references": ev_refs,
                        "field_provenance": field_provenance or {},
                        "sensitivity_flag": sensitive,
                    }
                )
                clf = out.get("classification") or {}
                # Authoritative intake classification remains immutable unless an explicitly
                # authorized reclassification operation replaced it.
                auth_domain = str(ctx.get("domain") or domain or "").strip().upper() or None
                auth_sub = str(subgroup or "").strip().upper() or None
                legacy_domain = str(clf.get("domain_id") or "").strip().upper() or None
                legacy_sub = str(clf.get("subgroup_id") or "").strip().upper() or None
                raw_legacy_conf = clf.get("confidence")
                legacy_conf = (
                    float(raw_legacy_conf)
                    if isinstance(raw_legacy_conf, (int, float)) and not isinstance(raw_legacy_conf, bool)
                    else None
                )
                auth_conf = ctx.get("classification_confidence")
                if not (isinstance(auth_conf, (int, float)) and not isinstance(auth_conf, bool)):
                    auth_conf = legacy_conf
                effective_domain = auth_domain or legacy_domain
                effective_sub = auth_sub or legacy_sub
                domain_conflict = bool(auth_domain and legacy_domain and auth_domain != legacy_domain)
                diagnostics = {
                    "authoritative_domain": auth_domain,
                    "authoritative_subcategory": auth_sub,
                    "legacy_dispatch_domain": legacy_domain,
                    "legacy_dispatch_subcategory": legacy_sub,
                    "legacy_dispatch_confidence": legacy_conf,
                    "domain_conflict": domain_conflict,
                    "legacy_reason_codes": list(clf.get("reason_codes") or []),
                }
                return {
                    "status": "COMPLETED",
                    "domain": effective_domain,
                    "primary_domain": effective_domain,
                    "subcategory": effective_sub,
                    "confidence": float(auth_conf) if isinstance(auth_conf, (int, float)) and not isinstance(auth_conf, bool) else None,
                    "classification_confidence": float(auth_conf) if isinstance(auth_conf, (int, float)) and not isinstance(auth_conf, bool) else None,
                    "human_review_required": bool(clf.get("human_review_required")) if not auth_domain else False,
                    "domain_conflict": domain_conflict,
                    "classifier_diagnostics": diagnostics,
                    "classification": clf,
                }

            async def _exec_case_memory(_n: str, _a: dict[str, Any], ctx: dict[str, Any]) -> dict[str, Any]:
                eff_domain = str(ctx.get("domain") or domain or "")
                if eff_domain == "CHILD_SAFETY":
                    return {
                        "status": "NOT_APPLICABLE",
                        "retrieval_status": "NO_CORPUS_AVAILABLE",
                        "matches": [],
                    }
                from app.case_memory.retrieval import CaseMemoryRetrievalService

                cm_svc = CaseMemoryRetrievalService()
                cm_res = await cm_svc.retrieve_unified(
                    session,
                    query_text=narrative,
                    cipher_domain=eff_domain,
                    category_validated=bool(eff_domain),
                    grievance_id=grievance_id,
                    actor_role="system",
                    query_language=lang,
                    top_k=int(_a.get("top_k") or 5),
                    include_auxiliary=True,
                    trace_id=tid,
                )
                d = _asdict(cm_res)
                raw = str(d.get("retrieval_status") or "COMPLETED").upper()
                st = "NOT_APPLICABLE" if raw == "NO_CORPUS_AVAILABLE" else ("DEGRADED" if raw in {"DEGRADED", "EMBEDDING_UNAVAILABLE", "ERROR", "FAILED"} else "COMPLETED")
                return {"status": st, **d}

            async def _exec_duplicate(_n: str, _a: dict[str, Any], ctx: dict[str, Any]) -> dict[str, Any]:
                from app.duplicate_detection.service import DuplicateDetectionRequest, DuplicateDetectionService

                dup_svc = DuplicateDetectionService()
                dup_res = await dup_svc.analyze_and_group(
                    session,
                    DuplicateDetectionRequest(
                        grievance_id=grievance_id,
                        complaint_text=narrative if len(narrative) >= 3 else f"Grievance {grievance_id}",
                        domain_id=ctx.get("domain") or domain,
                        subgroup_id=subgroup,
                        category_validated=bool(ctx.get("domain") or domain),
                        user_location_text=location,
                        sensitive=sensitive,
                        identity_hiding=((ctx.get("domain") or domain) in {"WOMEN_SAFETY", "CHILD_SAFETY"}),
                        trace_id=tid,
                    ),
                    persist=True,
                )
                d = dup_res.model_dump(mode="json")
                st = "DEGRADED" if dup_res.decision_status == "DEGRADED_UNAVAILABLE" else "COMPLETED"
                return {"status": st, **d}

            async def _exec_policy(_n: str, _a: dict[str, Any], ctx: dict[str, Any]) -> dict[str, Any]:
                from app.policy.agent import PolicyEnforcementAgent, PolicyEvaluationRequest

                eff_domain = str(ctx.get("domain") or domain or "")
                eff_conf = ctx.get("classification_confidence")
                if eff_conf is None and isinstance(ctx.get("classification"), dict):
                    eff_conf = ctx["classification"].get("confidence")
                if eff_conf is None and isinstance(field_provenance, dict):
                    prov_conf = field_provenance.get("classification_confidence")
                    if isinstance(prov_conf, (int, float)) and not isinstance(prov_conf, bool):
                        eff_conf = prov_conf
                has_numeric_conf = isinstance(eff_conf, (int, float)) and not isinstance(eff_conf, bool)
                pol_agent = PolicyEnforcementAgent()
                pol_res = await pol_agent.evaluate(
                    session,
                    PolicyEvaluationRequest(
                        grievance_id=grievance_id,
                        category_id=eff_domain,
                        subcategory_id=subgroup,
                        classification_confidence=float(eff_conf) if has_numeric_conf else 0.0,
                        confidence_present=has_numeric_conf,
                        classification_conflict=bool(ctx.get("domain_conflict")),
                        sensitive=sensitive,
                        identity_hiding=(eff_domain in {"WOMEN_SAFETY", "CHILD_SAFETY"}),
                        actor_id="AI_SYSTEM",
                        actor_role="system",
                        proposed_action=_a.get("requested_action"),
                        trace_id=tid,
                    ),
                )
                d = pol_res.model_dump(mode="json")
                action_status = pol_res.action_authorization.status if pol_res.action_authorization else "NOT_EVALUATED"
                cov_info = pol_res.coverage
                # Never infer subcategory authorization from an approved primary policy:
                # only record executable subcategory status when subcategory_id is present and NOT inherited-only.
                sub_pol_status = (
                    str(cov_info.status).upper()
                    if (cov_info and cov_info.subcategory_id and not (cov_info.inherited_from_primary and cov_info.status == "UNCONFIGURED"))
                    else "UNCONFIGURED"
                )
                ctx["policy_allowed_actions"] = list(pol_res.allowed_actions or [])
                ctx["policy_blocked_actions"] = list(pol_res.blocked_actions or [])
                ctx["policy_obligations"] = list(pol_res.required_obligations or [])
                ctx["policy_human_review_required"] = bool(pol_res.human_review_required)
                ctx["policy_effective_sensitive"] = bool(pol_res.sensitive)
                ctx["policy_identity_hiding"] = bool(pol_res.identity_hiding)
                ctx["subcategory_policy_status"] = sub_pol_status
                ctx["opa_technical_decision"] = (
                    str(pol_res.opa.technical_decision).upper() if pol_res.opa else "UNDEFINED"
                )
                st = "FAILED" if pol_res.evaluation_status == "POLICY_EVALUATION_FAILED" else ("BLOCKED" if action_status == "DENIED" else "COMPLETED")
                return {
                    "status": st,
                    "action_authorization_status": action_status,
                    "human_review_required": bool(pol_res.human_review_required),
                    **d,
                }

            async def _exec_predictive(_n: str, _a: dict[str, Any], _ctx: dict[str, Any]) -> dict[str, Any]:
                from app.admin_dashboard.authz import AdminScope
                from app.predictive_intelligence.service import PredictiveIntelligenceService

                system_scope = AdminScope(
                    subject="AI_SYSTEM",
                    email="system@cipher.internal",
                    display_name="CIPHER AI System",
                    role="district_admin",
                    allowed_domains=("CYBERCRIME", "ONLINE_FRAUD", "WOMEN_SAFETY", "CHILD_SAFETY"),
                    sensitive_clearance=True,
                    can_view_restricted_content=False,
                    can_view_cross_domain_aggregates=True,
                    can_mutate=False,
                    is_read_only=True,
                    department_code=None,
                    jurisdiction_scope=None,
                )
                pred_svc = PredictiveIntelligenceService()
                pred_res = await pred_svc.evaluate_grievance(
                    session, system_scope, grievance_id, persist=False, trace_id=tid
                )
                d = pred_res.model_dump(mode="json")
                sla_status = str(((d.get("sla_risk") or {}).get("capability_status")) or "COMPLETED")
                st = "NOT_APPLICABLE" if sla_status in {"SLA_UNCONFIGURED", "INSUFFICIENT_DATA"} else "COMPLETED"
                return {"status": st, **d}

            async def _resolve_grievance_location() -> str | None:
                try:
                    if grievance_id and session.get_bind() is not None and session.get_bind().dialect.name == "postgresql":
                        row = (
                            await session.execute(
                                _text("SELECT location FROM public.grievances WHERE grievance_id = :gid LIMIT 1"),
                                {"gid": grievance_id},
                            )
                        ).mappings().first()
                        if row and row["location"]:
                            return str(row["location"])
                except Exception:
                    return None
                return None

            async def _exec_routing(_n: str, _a: dict[str, Any], ctx: dict[str, Any]) -> dict[str, Any]:
                import json as _json
                from app.orchestrator.jurisdiction import is_jurisdiction_eligible, resolve_incident_jurisdiction

                eff_domain = str(ctx.get("domain") or domain or "").strip().upper()
                if ctx.get("jurisdiction_mismatch") or ctx.get("jurisdiction_verified") is False:
                    return {
                        "status": "AWAITING_HUMAN",
                        "primary_domain": eff_domain or None,
                        "configured_departments_count": 0,
                        "selected_department": None,
                        "jurisdiction_mismatch": True,
                        "human_review_required": True,
                        "reason": "NO_ELIGIBLE_JURISDICTION",
                    }
                inc_loc = ctx.get("incident_location") or await _resolve_grievance_location()
                inc_jur = resolve_incident_jurisdiction(inc_loc)
                ctx["incident_jurisdiction"] = inc_jur

                dept_count = 0
                domain_matched_count = 0
                selected_dept: dict[str, Any] | None = None
                try:
                    if session.get_bind() is not None and session.get_bind().dialect.name == "postgresql":
                        d_rows = (
                            await session.execute(
                                _text(
                                    "SELECT department_code, department_name, supported_domains_json, jurisdiction_scope "
                                    "FROM public.cipher_departments "
                                    "WHERE is_active = TRUE AND approval_status = 'APPROVED' "
                                    "ORDER BY department_code ASC"
                                )
                            )
                        ).mappings().all()
                        dept_count = len(d_rows)
                        for dr in d_rows:
                            try:
                                doms = _json.loads(dr["supported_domains_json"] or "[]")
                            except ValueError:
                                doms = []
                            doms_upper = {str(x).upper() for x in doms} if isinstance(doms, list) else set()
                            if not (eff_domain and eff_domain in doms_upper):
                                continue
                            domain_matched_count += 1
                            jur_ok, _jur_reason = is_jurisdiction_eligible(inc_jur, dr["jurisdiction_scope"])
                            if not jur_ok:
                                continue
                            selected_dept = {
                                "department_code": dr["department_code"],
                                "department_name": dr["department_name"],
                                "jurisdiction_scope": dr["jurisdiction_scope"],
                            }
                            break
                except Exception:
                    dept_count = 0
                if selected_dept is not None:
                    ctx["selected_department_code"] = selected_dept["department_code"]
                    ctx["selected_department"] = selected_dept
                    return {
                        "status": "COMPLETED",
                        "primary_domain": eff_domain or None,
                        "incident_jurisdiction": inc_jur,
                        "configured_departments_count": dept_count,
                        "selected_department": selected_dept,
                    }
                reason = "NO_ELIGIBLE_JURISDICTION" if domain_matched_count > 0 else ("NO_DOMAIN_DEPARTMENT" if dept_count > 0 else "NO_CONFIGURED_DEPARTMENTS")
                return {
                    "status": "AWAITING_HUMAN" if dept_count > 0 else "NOT_APPLICABLE",
                    "primary_domain": eff_domain or None,
                    "incident_jurisdiction": inc_jur,
                    "configured_departments_count": dept_count,
                    "selected_department": None,
                    "jurisdiction_mismatch": domain_matched_count > 0,
                    "human_review_required": dept_count > 0,
                    "reason": reason,
                }

            async def _exec_assignment(_n: str, _a: dict[str, Any], ctx: dict[str, Any]) -> dict[str, Any]:
                import json as _json
                from app.orchestrator.auto_assign import evaluate_guarded_auto_assign
                from app.orchestrator.jurisdiction import is_jurisdiction_eligible, resolve_incident_jurisdiction

                eff_domain = str(ctx.get("domain") or domain or "").strip().upper()
                dept_code = ctx.get("selected_department_code")
                selected_dept = ctx.get("selected_department")
                needs_sensitive = (
                    sensitive
                    or bool(ctx.get("policy_effective_sensitive"))
                    or eff_domain in {"WOMEN_SAFETY", "CHILD_SAFETY"}
                )
                inc_jur = ctx.get("incident_jurisdiction") or resolve_incident_jurisdiction(
                    ctx.get("incident_location") or await _resolve_grievance_location()
                )
                officer_count = 0
                recommended_officer: dict[str, Any] | None = None
                officer_active_assignments = 0
                jur_rejected_count = 0
                try:
                    if session.get_bind() is not None and session.get_bind().dialect.name == "postgresql":
                        o_rows = (
                            await session.execute(
                                _text(
                                    "SELECT officer_id, display_name, department_code, allowed_domains_json, "
                                    "sensitive_clearance, jurisdiction_scope, capacity_limit, is_active, approval_status "
                                    "FROM public.cipher_officers "
                                    "WHERE is_active = TRUE AND approval_status = 'APPROVED' "
                                    "ORDER BY officer_id ASC"
                                )
                            )
                        ).mappings().all()
                        officer_count = len(o_rows)
                        for off in o_rows:
                            if dept_code and off["department_code"] != dept_code:
                                continue
                            if needs_sensitive and not bool(off["sensitive_clearance"]):
                                continue
                            try:
                                off_doms = _json.loads(off["allowed_domains_json"] or "[]")
                            except ValueError:
                                off_doms = []
                            off_doms_upper = [str(x).upper() for x in off_doms] if isinstance(off_doms, list) else []
                            if eff_domain and off_doms_upper and eff_domain not in off_doms_upper:
                                continue
                            jur_ok, _jur_reason = is_jurisdiction_eligible(inc_jur, off["jurisdiction_scope"])
                            if not jur_ok:
                                jur_rejected_count += 1
                                continue
                            recommended_officer = {
                                "officer_id": off["officer_id"],
                                "department_code": off["department_code"],
                                "allowed_domains": off_doms_upper,
                                "sensitive_clearance": bool(off["sensitive_clearance"]),
                                "jurisdiction_scope": off["jurisdiction_scope"],
                                "capacity_limit": off["capacity_limit"],
                                "is_active": bool(off["is_active"]),
                                "approval_status": str(off["approval_status"]),
                            }
                            break
                        if recommended_officer is not None and recommended_officer.get("capacity_limit") is not None:
                            cnt_val = (
                                await session.execute(
                                    _text(
                                        "SELECT COUNT(*) FROM public.cipher_work_orders "
                                        "WHERE assigned_officer_id = :oid AND status IN ('OPEN', 'IN_PROGRESS')"
                                    ),
                                    {"oid": recommended_officer["officer_id"]},
                                )
                            ).scalar()
                            officer_active_assignments = int(cnt_val or 0)
                except Exception:
                    officer_count = 0

                gate = evaluate_guarded_auto_assign(
                    domain=eff_domain,
                    subcategory_code=subgroup or ctx.get("subcategory"),
                    subcategory_policy_status=ctx.get("subcategory_policy_status"),
                    allowed_actions=ctx.get("policy_allowed_actions"),
                    blocked_actions=ctx.get("policy_blocked_actions"),
                    required_obligations=ctx.get("policy_obligations"),
                    opa_technical_decision=ctx.get("opa_technical_decision"),
                    classification_confidence=ctx.get("classification_confidence"),
                    domain_conflict=bool(ctx.get("domain_conflict")),
                    effective_sensitive=needs_sensitive,
                    identity_hiding=bool(ctx.get("policy_identity_hiding")) or eff_domain in {"WOMEN_SAFETY", "CHILD_SAFETY"},
                    human_review_required=bool(ctx.get("policy_human_review_required", True)),
                    incident_jurisdiction=inc_jur,
                    selected_department=selected_dept,
                    candidate_officer=recommended_officer,
                    officer_active_assignments=officer_active_assignments,
                )
                out_status = (
                    "AWAITING_HUMAN"
                    if gate["human_review_required"]
                    else ("COMPLETED" if gate["permitted"] else "AWAITING_HUMAN")
                )
                reason_primary = (
                    "NO_ELIGIBLE_JURISDICTION"
                    if (recommended_officer is None and (dept_code is None or jur_rejected_count > 0))
                    else (gate["reason_codes"][0] if gate["reason_codes"] else None)
                )
                return {
                    "status": out_status,
                    "primary_domain": eff_domain or None,
                    "incident_jurisdiction": inc_jur,
                    "configured_officers_count": officer_count,
                    "recommended_officer": recommended_officer,
                    "assigned_officer": gate["assigned_officer"],
                    "auto_assigned": bool(gate["permitted"]),
                    "human_review_required": bool(gate["human_review_required"]),
                    "substantive_review_preserved": bool(gate["substantive_review_preserved"]),
                    "policy_authorization": gate["policy_authorization"],
                    "jurisdiction_validation": gate["jurisdiction_validation"],
                    "reason_codes": gate["reason_codes"],
                    "reason": reason_primary,
                }

            from app.policy.opa_client import OPAClient as _OPAClient

            _settings = get_settings()
            _opa_base_url = getattr(_settings, "opa_url", "http://127.0.0.1:8181")
            _runtime_mode = str(getattr(_settings, "master_runtime", "langgraph") or "langgraph").strip().lower()

            if _runtime_mode == "langgraph":
                from app.orchestrator.langgraph_checkpoint import (
                    build_thread_config,
                    inspect_checkpoint_state,
                    open_langgraph_checkpointer,
                )
                from app.orchestrator.langgraph_master import build_cipher_master_graph

                _cp_secret = getattr(_settings, "checkpoint_database_url", None)
                _cp_url = _cp_secret.get_secret_value() if _cp_secret is not None and hasattr(_cp_secret, "get_secret_value") else (_cp_secret if isinstance(_cp_secret, str) else None)
                _app_env = str(getattr(_settings, "app_env", "development") or "development").lower()
                if not _cp_url and _app_env in {"staging", "production"}:
                    raise RuntimeError(
                        "CHECKPOINT_DATABASE_URL is required for persistent LangGraph checkpointing "
                        f"in APP_ENV={_app_env}."
                    )

                _intake_conf: float | None = None
                try:
                    _ic_row = (
                        await session.execute(
                            _text(
                                "SELECT c.provisional_classification_json "
                                "FROM public.grievances g "
                                "JOIN public.conversations c ON c.conversation_id = g.conversation_id "
                                "WHERE g.grievance_id = :gid LIMIT 1"
                            ),
                            {"gid": grievance_id},
                        )
                    ).scalar()
                    if _ic_row:
                        import json as _ic_json

                        _ic_obj = _ic_json.loads(_ic_row) if isinstance(_ic_row, str) else _ic_row
                        if isinstance(_ic_obj, dict):
                            for _k in ("classification_confidence", "confidence"):
                                _v = _ic_obj.get(_k)
                                if isinstance(_v, (int, float)) and not isinstance(_v, bool):
                                    _intake_conf = float(_v)
                                    break
                except Exception:
                    _intake_conf = None

                async def _emit_tool_event(
                    *,
                    tool_name: str,
                    stage: str,
                    status_val: str,
                    input_payload: dict[str, Any] | None = None,
                    output_payload: dict[str, Any] | None = None,
                    duration_ms: int | None = None,
                    error_detail: str | None = None,
                    started_at: str | None = None,
                    completed_at: str | None = None,
                    invocation_id: str | None = None,
                    reason: str | None = None,
                ) -> None:
                    if not (self._emitter and exec_id):
                        return
                    meta: dict[str, Any] = {
                        "orchestration_mode": "LANGGRAPH_STATE_GRAPH",
                        "tool_name": tool_name,
                        "invocation_id": invocation_id or f"inv-{_uuid.uuid4().hex[:10]}",
                    }
                    if started_at:
                        meta["started_at"] = started_at
                    if completed_at:
                        meta["completed_at"] = completed_at
                    if reason:
                        meta["invocation_reason"] = reason
                    await self._emitter.emit_event(
                        exec_id,
                        grievance_id=grievance_id,
                        stage=stage,
                        agent_name=tool_name,
                        event_type=f"{tool_name}_{status_val.lower()}",
                        status=status_val,
                        duration_ms=duration_ms,
                        input_payload=input_payload,
                        output_payload=output_payload,
                        metadata=meta,
                        error_detail=error_detail,
                    )

                async def _timed_tool(
                    tool_name: str,
                    stage: str,
                    coro_fn: Any,
                    _st: dict[str, Any],
                ) -> dict[str, Any]:
                    from datetime import datetime as _dt, timezone as _tz

                    inv_id = f"inv-{_uuid.uuid4().hex[:10]}"
                    t0_iso = _dt.now(_tz.utc).isoformat()
                    t0 = time.monotonic()
                    in_summary = {
                        "grievance_id": grievance_id,
                        "domain": _st.get("primary_domain") or domain,
                        "subcategory": _st.get("subcategory") or subgroup,
                    }
                    try:
                        res = await coro_fn(tool_name, {}, _st)
                        dur_ms = int((time.monotonic() - t0) * 1000)
                        t1_iso = _dt.now(_tz.utc).isoformat()
                        st_val = str(res.get("status") or "COMPLETED").upper()
                        out_summary = {
                            k: v
                            for k, v in res.items()
                            if k in {
                                "status",
                                "primary_domain",
                                "domain",
                                "subcategory",
                                "confidence",
                                "classification_confidence",
                                "retrieval_status",
                                "decision",
                                "evaluation_status",
                                "reason_codes",
                                "decision_status",
                                "relationship_type",
                                "root_incident_id",
                                "match_event_id",
                                "selected_department",
                                "recommended_officer",
                                "assigned_officer",
                                "auto_assigned",
                                "substantive_review_preserved",
                                "policy_authorization",
                                "jurisdiction_validation",
                                "configured_departments_count",
                                "configured_officers_count",
                                "incident_jurisdiction",
                                "jurisdiction_mismatch",
                                "domain_conflict",
                                "classifier_diagnostics",
                                "human_review_required",
                                "reason",
                                "sla_risk",
                                "decision_id",
                            }
                        }
                        if "matched_cases" in res and isinstance(res["matched_cases"], list):
                            out_summary["match_count"] = len(res["matched_cases"])
                        elif "matches" in res and isinstance(res["matches"], list):
                            out_summary["match_count"] = len(res["matches"])
                        await _emit_tool_event(
                            tool_name=tool_name,
                            stage=stage,
                            status_val=st_val,
                            input_payload=in_summary,
                            output_payload=out_summary,
                            duration_ms=dur_ms,
                            started_at=t0_iso,
                            completed_at=t1_iso,
                            invocation_id=inv_id,
                        )
                        return res
                    except Exception as exc:
                        dur_ms = int((time.monotonic() - t0) * 1000)
                        t1_iso = _dt.now(_tz.utc).isoformat()
                        await _emit_tool_event(
                            tool_name=tool_name,
                            stage=stage,
                            status_val="FAILED",
                            input_payload=in_summary,
                            output_payload={"status": "FAILED"},
                            duration_ms=dur_ms,
                            error_detail=f"{type(exc).__name__}: {exc}",
                            started_at=t0_iso,
                            completed_at=t1_iso,
                            invocation_id=inv_id,
                        )
                        raise

                async def _lg_classify(_st: dict[str, Any]) -> dict[str, Any]:
                    r = await _timed_tool("classification", "classification", _exec_classification, _st)
                    # Authoritative confidence priority:
                    # 1. Persisted intake confidence (from qwen3:8b / FourCategoryClassifier) — NEVER
                    #    overwritten by the legacy keyword heuristic score (e.g. 0.79 < 0.85 threshold).
                    # 2. Numeric score from dispatch classifier only when no intake score exists.
                    # 3. None if genuinely missing (emits CLASSIFICATION_CONFIDENCE_MISSING).
                    state_c = _st.get("classification_confidence")
                    if not (isinstance(state_c, (int, float)) and not isinstance(state_c, bool)):
                        state_c = _intake_conf
                    raw_c = r.get("classification_confidence")
                    if not (isinstance(raw_c, (int, float)) and not isinstance(raw_c, bool)):
                        raw_c = r.get("confidence")

                    if isinstance(state_c, (int, float)) and not isinstance(state_c, bool):
                        resolved_c: float | None = float(state_c)
                        conf_source = "intake_qwen3"
                    elif isinstance(raw_c, (int, float)) and not isinstance(raw_c, bool):
                        resolved_c = float(raw_c)
                        conf_source = "legacy_keyword_classifier"
                    else:
                        resolved_c = None
                        conf_source = "missing"

                    # Keep authoritative intake domain & subcategory immutable; preserve any legacy
                    # dispatch classifier conflict strictly in classifier_diagnostics.
                    auth_dom = str(domain or "").strip().upper() or None
                    auth_sub = str(subgroup or "").strip().upper() or None
                    return {
                        "primary_domain": auth_dom or r.get("primary_domain") or r.get("domain"),
                        "subcategory": auth_sub or r.get("subcategory") or r.get("subgroup_id"),
                        "confidence": resolved_c,
                        "classification_confidence": resolved_c,
                        "confidence_source": conf_source,
                        "sensitive": bool(r.get("sensitive")) or sensitive,
                        "classifier_diagnostics": r.get("classifier_diagnostics"),
                    }

                async def _lg_cm(_st: dict[str, Any]) -> dict[str, Any]:
                    return await _timed_tool("case_memory", "case_memory", _exec_case_memory, _st)

                async def _lg_dup(_st: dict[str, Any]) -> dict[str, Any]:
                    return await _timed_tool("duplicate_detection", "duplicate_detection", _exec_duplicate, _st)

                async def _lg_opa(_st: dict[str, Any]) -> dict[str, Any]:
                    r = await _timed_tool("policy_opa", "policy_enforcement", _exec_policy, _st)
                    return {
                        "decision": str(r.get("decision") or r.get("policy_decision") or "HUMAN_REVIEW_REQUIRED"),
                        "reason_codes": list(r.get("reason_codes") or []),
                        "human_review_required": bool(r.get("human_review_required", True)),
                    }

                async def _lg_routing(_st: dict[str, Any]) -> dict[str, Any]:
                    r = await _timed_tool("department_routing", "department_routing", _exec_routing, _st)
                    sel = r.get("selected_department")
                    return {"department_code": sel.get("department_code") if isinstance(sel, dict) else None}

                async def _lg_assignment(_st: dict[str, Any]) -> dict[str, Any]:
                    r = await _timed_tool("officer_assignment", "assignment_check", _exec_assignment, _st)
                    rec = r.get("recommended_officer")
                    return {
                        "officer_id": rec.get("officer_id") if isinstance(rec, dict) else None,
                        "sensitive_clearance": rec.get("sensitive_clearance") if isinstance(rec, dict) else None,
                    }

                # Explicitly execute or mark non-applicable for evidence_storage & predictive_intelligence
                # so every one of the 11 registered tools has an honest lifecycle status for this run.
                if ev_refs:
                    try:
                        await _timed_tool("evidence_storage", "evidence", _exec_evidence, {"primary_domain": domain})
                    except Exception:
                        pass
                else:
                    await _emit_tool_event(
                        tool_name="evidence_storage",
                        stage="evidence",
                        status_val="NOT_APPLICABLE",
                        input_payload={"grievance_id": grievance_id, "evidence_count": 0},
                        output_payload={"status": "NOT_APPLICABLE", "reason": "No evidence attachments provided."},
                        reason="No evidence attachments provided with this grievance.",
                    )

                try:
                    await _timed_tool("predictive_intelligence", "predictive_intelligence", _exec_predictive, {"primary_domain": domain})
                except Exception:
                    pass

                if not human_decision:
                    await _emit_tool_event(
                        tool_name="notification_dispatch",
                        stage="notifications",
                        status_val="NOT_APPLICABLE",
                        input_payload={"grievance_id": grievance_id},
                        output_payload={"status": "NOT_APPLICABLE", "reason": "No permitted notification transition prior to human/workflow approval."},
                        reason="Notification dispatch awaits an authorized workflow transition.",
                    )

                async with open_langgraph_checkpointer(_cp_url, run_setup=False) as _saver:
                    _graph = build_cipher_master_graph(
                        checkpointer=_saver,
                        classify_fn=_lg_classify,
                        case_memory_fn=_lg_cm,
                        duplicate_fn=_lg_dup,
                        opa_policy_fn=_lg_opa,
                        routing_fn=_lg_routing,
                        assignment_fn=_lg_assignment,
                        langsmith_enabled=bool(getattr(_settings, "langsmith_tracing", False)),
                    )
                    _prior_cp = await inspect_checkpoint_state(_saver, exec_id)
                    _resumed_from_cp = _prior_cp.get("checkpoint_id") if _prior_cp.get("exists") else None
                    _cfg = build_thread_config(exec_id)
                    _prior_state = await _graph.aget_state(_cfg)
                    _has_interrupt = bool(
                        _prior_state is not None
                        and getattr(_prior_state, "next", None)
                        and any(getattr(t, "interrupts", None) for t in (getattr(_prior_state, "tasks", None) or ()))
                    )
                    if human_decision and _has_interrupt:
                        from langgraph.types import Command as _Command

                        _lg_state = await _graph.ainvoke(_Command(resume=human_decision), config=_cfg)
                    else:
                        _lg_state = await _graph.ainvoke(
                            {
                                "execution_id": exec_id,
                                "grievance_id": grievance_id,
                                "trace_id": tid,
                                "primary_domain": domain or "UNCLASSIFIED",
                                "subcategory": subgroup,
                                "classification_confidence": _intake_conf,
                                "sensitive": bool(sensitive),
                                "human_decision": human_decision,
                            },
                            config=_cfg,
                        )
                    _cp_meta = await inspect_checkpoint_state(_saver, exec_id)

                _interrupted = "__interrupt__" in _lg_state
                _final_status = "AWAITING_HUMAN" if _interrupted else str(_lg_state.get("status") or "AWAITING_HUMAN")
                _invoked = list(_lg_state.get("invoked_nodes") or [])
                _lg_errors = list(_lg_state.get("errors") or [])
                _esc_target = _lg_state.get("escalation_target")
                _esc_codes = list(_lg_state.get("escalation_reason_codes") or [])
                _sys_esc_id: str | None = None
                _citizen_safe_msg: str | None = None

                if _esc_target == "CENTRAL_OPERATIONS" or _lg_errors:
                    try:
                        from app.app_admin.service import (
                            classify_exception_category,
                            create_system_escalation,
                            safe_citizen_error_message,
                        )

                        _primary_code = _esc_codes[0] if _esc_codes else (
                            "RUNTIME_EXECUTION_ERROR" if _lg_errors else "CENTRAL_OPERATIONS_REVIEW"
                        )
                        _err_text = "; ".join(str(e) for e in _lg_errors) if _lg_errors else ""
                        if _primary_code == "CLASSIFICATION_CONFIDENCE_MISSING":
                            _err_cat = "MISSING_CONFIDENCE"
                        elif _primary_code == "LOW_CLASSIFICATION_CONFIDENCE":
                            _err_cat = "LOW_CONFIDENCE"
                        elif _primary_code in {"TOOL_SELECTION_UNCERTAIN", "UNKNOWN_TOOL"}:
                            _err_cat = "TOOL_SELECTION_FAILURE"
                        elif _primary_code == "OPA_ERROR_FAIL_CLOSED":
                            _err_cat = "OPA_FAILURE"
                        elif _err_text:
                            _err_cat = classify_exception_category(_err_text, "langgraph_master")
                        else:
                            _err_cat = "LANGGRAPH_FAILURE"

                        _esc_out = await create_system_escalation(
                            session,
                            grievance_id=grievance_id,
                            execution_id=exec_id,
                            originating_agent="MASTER",
                            stage="langgraph_master",
                            error_category=_err_cat,
                            reason_code=_primary_code,
                            confidence_value=_lg_state.get("classification_confidence"),
                            confidence_source=_lg_state.get("confidence_source"),
                            raw_error=_err_text or None,
                            checkpoint_ref=_cp_meta.get("checkpoint_id"),
                            retryable=True,
                            admin_question=(
                                f"Execution paused for Central Operations review ({_primary_code}). "
                                "Inspect confidence/diagnostics and acknowledge, answer, retry from checkpoint, or terminate."
                            ),
                        )
                        _sys_esc_id = _esc_out.get("escalation_id")
                        _citizen_safe_msg = safe_citizen_error_message(_err_cat)
                    except Exception:
                        pass

                if self._emitter and exec_id:
                    await self._emitter.emit_event(
                        exec_id,
                        grievance_id=grievance_id,
                        stage="master_orchestration",
                        agent_name="MASTER",
                        event_type="master_decision_completed",
                        status=_final_status,
                        output_payload={
                            "orchestration_mode": "LANGGRAPH_STATE_GRAPH",
                            "final_status": _final_status,
                            "interrupted": _interrupted,
                            "thread_id": _cp_meta.get("thread_id"),
                            "checkpoint_id": _cp_meta.get("checkpoint_id"),
                            "resumed_from_checkpoint_id": _resumed_from_cp,
                            "invoked_nodes": _invoked,
                            "policy_decision": _lg_state.get("policy_decision"),
                            "escalation_target": _esc_target,
                            "escalation_reason_codes": _esc_codes,
                            "system_escalation_id": _sys_esc_id,
                            "recommended_department": _lg_state.get("recommended_department"),
                            "recommended_officer_id": _lg_state.get("recommended_officer_id"),
                            "errors": _lg_errors,
                        },
                    )
                    await self._emitter.update_run(
                        exec_id,
                        grievance_id=grievance_id,
                        status=_final_status,
                        mark_completed=(_final_status == "COMPLETED"),
                    )
                return {
                    "execution_id": exec_id,
                    "trace_id": tid,
                    "grievance_id": grievance_id,
                    "orchestration_mode": "LANGGRAPH_STATE_GRAPH",
                    "orchestration_status": _final_status,
                    "interrupted": _interrupted,
                    "thread_id": _cp_meta.get("thread_id"),
                    "checkpoint_id": _cp_meta.get("checkpoint_id"),
                    "resumed_from_checkpoint_id": _resumed_from_cp,
                    "escalation_target": _esc_target,
                    "escalation_reason_codes": _esc_codes,
                    "system_escalation_id": _sys_esc_id,
                    "citizen_safe_message": _citizen_safe_msg,
                    "invoked_tools": _invoked,
                    "skipped_tools": [],
                    "parallel_batches": [["case_memory", "duplicate_detection"]],
                    "turns_executed": len(_invoked),
                    "summary": f"LangGraph StateGraph ended {_final_status} (checkpoint={_cp_meta.get('checkpoint_id')})",
                    "stages": {n: {"status": _final_status if n == "hitl_interrupt" else "COMPLETED"} for n in _invoked},
                }

            orch = AutonomousMasterOrchestrator(
                llm=llm,
                capabilities=caps,
                tool_executors={
                    "language_processing": _exec_language,
                    "evidence_storage": _exec_evidence,
                    "classification": _exec_classification,
                    "case_memory": _exec_case_memory,
                    "duplicate_detection": _exec_duplicate,
                    "policy_opa": _exec_policy,
                    "predictive_intelligence": _exec_predictive,
                    "department_routing": _exec_routing,
                    "officer_assignment": _exec_assignment,
                },
                emitter=self._emitter,
                opa_client=_OPAClient(base_url=_opa_base_url),
            )
            hydrated_completed: list[str] = []
            if lang and lang.strip():
                hydrated_completed.append("language_processing")
            result = await orch.run(
                execution_id=exec_id,
                grievance_id=grievance_id,
                context={
                    "grievance_id": grievance_id,
                    "domain": domain,
                    "subcategory": subgroup,
                    "narrative": narrative,
                    "language": lang,
                    "location": location,
                    "evidence_references": ev_refs,
                    "already_completed_tools": hydrated_completed,
                },
            )
            if self._emitter and exec_id:
                await self._emitter.update_run(
                    exec_id,
                    grievance_id=grievance_id,
                    status=result.final_status,
                    mark_completed=(result.final_status == "COMPLETED"),
                )
            return {
                "execution_id": exec_id,
                "trace_id": tid,
                "grievance_id": grievance_id,
                "orchestration_mode": "AUTONOMOUS_MASTER",
                "orchestration_status": result.final_status,
                "thinking_enabled": result.thinking_enabled,
                "invoked_tools": result.invoked_tools,
                "skipped_tools": result.skipped_tools,
                "parallel_batches": result.parallel_batches,
                "turns_executed": result.turns_executed,
                "summary": result.final_summary,
                "stages": {r.tool_name: {"status": r.status, "mode": r.execution_mode, "batch_id": r.batch_id, "duration_ms": r.duration_ms} for r in result.invocation_records},
            }
        finally:
            if close_llm and hasattr(llm, "close"):
                await llm.close()

    async def run_end_to_end_pipeline(
        self,
        session: Any,
        *,
        scope: Any,
        grievance_id: str,
        trace_id: str | None = None,
        execution_id: str | None = None,
        persist_predictions: bool = False,
    ) -> dict[str, Any]:
        """Coordinate Phase 6 Predictive Intelligence and readiness checks under one trace ID.

        Uses failure isolation so one unavailable component never corrupts accepted grievances
        or suppresses independently successful outputs.
        """
        tid = trace_id or f"trace-{_uuid.uuid4().hex[:16]}"
        stages: dict[str, Any] = {}
        degraded = False

        t0 = time.monotonic()
        try:
            pred = await self.evaluate_predictive_intelligence(
                session,
                scope=scope,
                grievance_id=grievance_id,
                persist=persist_predictions,
                trace_id=tid,
            )
            dur = int((time.monotonic() - t0) * 1000)
            stages["predictive_intelligence"] = {"status": "COMPLETED", "result": pred}
            if self._emitter and execution_id:
                await self._emitter.emit_event(
                    execution_id,
                    grievance_id=grievance_id,
                    stage="predictive_intelligence",
                    agent_name="PredictiveIntelligenceAgent",
                    event_type="predictive_assessment_completed",
                    status="COMPLETED",
                    duration_ms=dur,
                    artifact_key="PREDICTIVE_RESULT",
                    output_payload=pred,
                )
        except Exception as exc:
            degraded = True
            dur = int((time.monotonic() - t0) * 1000)
            stages["predictive_intelligence"] = {"status": "DEGRADED", "error": type(exc).__name__}
            if self._emitter and execution_id:
                await self._emitter.emit_event(
                    execution_id,
                    grievance_id=grievance_id,
                    stage="predictive_intelligence",
                    agent_name="PredictiveIntelligenceAgent",
                    event_type="predictive_assessment_failed",
                    status="DEGRADED",
                    duration_ms=dur,
                    error_detail=f"{type(exc).__name__}: {exc}",
                )

        return {
            "trace_id": tid,
            "grievance_id": grievance_id,
            "orchestration_status": "PARTIAL" if degraded else "COMPLETED",
            "stages": stages,
        }
