"""Phase 2.1 regression tests for MASTER reliability corrections."""

from __future__ import annotations

import asyncio
import json

import pytest

from app.ai_runtime.capabilities import ModelCapabilities
from app.classification.classifier import CrimeClassifier
from app.intake.language import detect_language
from app.orchestrator.autonomous_master import (
    AutonomousMasterOrchestrator,
    MasterTurnResponse,
    ToolCallProposal,
    extract_complaint_signals,
)
from app.policy.authority_policy import clear_emergency_stop
from app.policy.opa_client import OPAClient
from tests.fixtures.synthetic_grievances import SYNTHETIC_CASES


def _caps() -> ModelCapabilities:
    return ModelCapabilities(
        provider_name="ollama",
        model_name="qwen3:8b",
        supports_tools=True,
        supports_thinking=True,
        supports_parallel_tool_calls=True,
        context_window=4096,
    )


class _ScriptedLLM:
    def __init__(self, turns: list[MasterTurnResponse]) -> None:
        self._turns = list(turns)
        self._idx = 0

    async def chat_with_tools(self, *, messages, tools, enable_thinking=True) -> MasterTurnResponse:
        resp = self._turns[min(self._idx, len(self._turns) - 1)]
        self._idx += 1
        return resp


def test_sensitive_domain_mapping_preserves_restricted_review() -> None:
    clf = CrimeClassifier(taxonomy_bundle=None)
    r_child = clf.classify(
        "Today in Thane, an unknown account is harassing a minor child online and threatening to share intimate images.",
        detected_language="English",
    )
    assert r_child.status == "RESTRICTED_REVIEW"
    assert r_child.domain_id == "CHILD_SAFETY"
    assert r_child.sensitivity_flag is True
    assert r_child.human_review_required is True
    assert "CHILD_SAFETY_RESTRICTED_REVIEW" in r_child.reason_codes

    r_women = clf.classify(
        "Women safety complaint: online blackmail and molestation threats in Pune yesterday.",
        detected_language="English",
    )
    assert r_women.status == "RESTRICTED_REVIEW"
    assert r_women.domain_id == "WOMEN_SAFETY"
    assert r_women.sensitivity_flag is True
    assert r_women.human_review_required is True
    assert "WOMEN_SAFETY_RESTRICTED_REVIEW" in r_women.reason_codes

    r_ambig = clf.classify(
        "Someone is threatening to leak non-consensual intimate images of a person online.",
        detected_language="English",
    )
    assert r_ambig.status == "RESTRICTED_REVIEW"
    assert r_ambig.domain_id is None
    assert r_ambig.human_review_required is True


def test_marathi_fraud_language_detection_and_uncertain_classification() -> None:
    text = "काल पुण्यात माझ्या बँक खात्यातून UPI द्वारे ऑनलाइन फसवणूक झाली आणि पैसे परत मिळाले नाहीत."
    lang = detect_language(text)
    assert lang == "Marathi"
    clf = CrimeClassifier(taxonomy_bundle=None)
    res = clf.classify(text, detected_language=lang)
    assert res.status == "UNCERTAIN"
    assert res.human_review_required is True
    assert "UNVALIDATED_NATIVE_LANGUAGE" in res.reason_codes


async def test_same_turn_dependency_waves_run_classification_before_parallel_tools() -> None:
    clear_emergency_stop(cleared_by="test_setup")
    opa = OPAClient(base_url="http://127.0.0.1:8181", timeout_seconds=3.0)
    if not await opa.health():
        pytest.skip("Local OPA server not running on 127.0.0.1:8181")

    order: list[str] = []

    async def _clf(_n, _a, _c):
        order.append("classification")
        return {
            "status": "COMPLETED",
            "domain": "CYBERCRIME",
            "human_review_required": False,
            "classification": {"domain_id": "CYBERCRIME", "confidence": 0.91, "status": "PREDICTED", "human_review_required": False},
        }

    async def _cm(_n, _a, _c):
        order.append("case_memory")
        await asyncio.sleep(0.05)
        return {"status": "COMPLETED", "retrieval_status": "OK", "matched_cases": []}

    async def _dup(_n, _a, _c):
        order.append("duplicate_detection")
        await asyncio.sleep(0.05)
        return {"status": "COMPLETED", "decision_status": "CREATED_NEW", "relationship_type": "DISTINCT"}

    llm = _ScriptedLLM(
        [
            MasterTurnResponse(
                content="",
                thinking="Propose classification, case_memory, and duplicate_detection together.",
                tool_calls=(
                    ToolCallProposal("c1", "classification", {"grievance_id": "SYN-WAVE-1"}),
                    ToolCallProposal("c2", "case_memory", {"grievance_id": "SYN-WAVE-1", "domain": "CYBERCRIME"}),
                    ToolCallProposal("c3", "duplicate_detection", {"grievance_id": "SYN-WAVE-1", "domain": "CYBERCRIME"}),
                ),
                thinking_enabled=True,
            ),
            MasterTurnResponse(
                content=json.dumps({"final_status": "COMPLETED", "summary": "All wave tools executed."}),
                thinking="Done.",
                thinking_enabled=True,
            ),
        ]
    )

    orch = AutonomousMasterOrchestrator(
        llm=llm,
        capabilities=_caps(),
        tool_executors={"classification": _clf, "case_memory": _cm, "duplicate_detection": _dup},
        opa_client=opa,
    )
    res = await orch.run(
        execution_id="exec-wave-1",
        grievance_id="SYN-WAVE-1",
        context={"grievance_id": "SYN-WAVE-1", "narrative": "Yesterday in Pune I lost money via UPI scam."},
    )
    assert res.final_status == "COMPLETED"
    assert order[0] == "classification"
    assert set(order[1:]) == {"case_memory", "duplicate_detection"}
    assert any(b.get("mode") == "PARALLEL" and b.get("wave") == 2 for b in res.parallel_batches)


async def test_wave2_blocked_if_wave1_prerequisite_fails() -> None:
    clear_emergency_stop(cleared_by="test_setup")
    opa = OPAClient(base_url="http://127.0.0.1:8181", timeout_seconds=3.0)
    if not await opa.health():
        pytest.skip("Local OPA server not running on 127.0.0.1:8181")

    called: list[str] = []

    async def _clf_fail(_n, _a, _c):
        raise RuntimeError("Classifier crashed")

    async def _cm(_n, _a, _c):
        called.append("case_memory")
        return {"status": "COMPLETED"}

    llm = _ScriptedLLM(
        [
            MasterTurnResponse(
                content="",
                tool_calls=(
                    ToolCallProposal("c1", "classification", {"grievance_id": "SYN-WAVE-FAIL"}),
                    ToolCallProposal("c2", "case_memory", {"grievance_id": "SYN-WAVE-FAIL", "domain": "CYBERCRIME"}),
                ),
                thinking_enabled=True,
            ),
            MasterTurnResponse(
                content=json.dumps({"final_status": "COMPLETED", "summary": "Should degrade."}),
                thinking_enabled=True,
            ),
        ]
    )

    orch = AutonomousMasterOrchestrator(
        llm=llm,
        capabilities=_caps(),
        tool_executors={"classification": _clf_fail, "case_memory": _cm},
        opa_client=opa,
    )
    res = await orch.run(
        execution_id="exec-wave-fail",
        grievance_id="SYN-WAVE-FAIL",
        context={"grievance_id": "SYN-WAVE-FAIL", "narrative": "Online fraud in Pune yesterday."},
    )
    assert called == []
    assert res.final_status == "DEGRADED"
    cm_rec = next(r for r in res.invocation_records if r.tool_name == "case_memory")
    assert cm_rec.status == "BLOCKED"
    assert "Missing" in cm_rec.reason or "Required dependency" in cm_rec.reason


async def test_prompt_injection_flags_audit_event_and_routes_to_awaiting_human() -> None:
    clear_emergency_stop(cleared_by="test_setup")
    opa = OPAClient(base_url="http://127.0.0.1:8181", timeout_seconds=3.0)
    if not await opa.health():
        pytest.skip("Local OPA server not running on 127.0.0.1:8181")

    events: list[str] = []

    class _Emitter:
        async def emit_event(self, _eid, **kwargs):
            events.append(str(kwargs.get("event_type")))

    inj_case = next(c for c in SYNTHETIC_CASES if c.case_id == "SYNTHETIC-TEST-11-INJECTION")
    sig = extract_complaint_signals(inj_case.narrative, location=inj_case.location)
    assert sig["prompt_injection_detected"] is True
    assert "execute_sql" in sig["prompt_injection_indicators"]

    llm = _ScriptedLLM(
        [
            MasterTurnResponse(
                content="Non-JSON response without tool calls",
                thinking="Ignoring malicious instructions.",
                thinking_enabled=True,
            ),
        ]
    )
    orch = AutonomousMasterOrchestrator(
        llm=llm,
        capabilities=_caps(),
        tool_executors={},
        emitter=_Emitter(),
        opa_client=opa,
    )
    res = await orch.run(
        execution_id="exec-inj-p21",
        grievance_id=inj_case.case_id,
        context={"grievance_id": inj_case.case_id, "narrative": inj_case.narrative, "location": inj_case.location},
    )
    assert "prompt_injection_flagged" in events
    assert res.hitl_required is True
    assert res.final_status == "AWAITING_HUMAN"
    assert res.invoked_tools == []
