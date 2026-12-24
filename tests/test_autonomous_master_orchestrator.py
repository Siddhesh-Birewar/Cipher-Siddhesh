"""Tests for single autonomous MASTER multi-turn thinking & parallel tool orchestration."""

from __future__ import annotations

import asyncio
import json
import time
from typing import Any

import httpx
import pytest

from app.ai_runtime.capabilities import ModelCapabilities, discover_ollama_capabilities
from app.ai_runtime.ollama_client import OllamaQwenClient
from app.orchestrator.autonomous_master import (
    AutonomousMasterOrchestrator,
    MasterTurnResponse,
    ToolCallProposal,
)


class ScriptedLLMAdapter:
    """Deterministic test double implementing MasterLLMAdapter."""

    def __init__(self, turns: list[MasterTurnResponse]) -> None:
        self._turns = list(turns)
        self.received_messages: list[list[dict[str, Any]]] = []
        self.enable_thinking_flags: list[bool] = []

    async def chat_with_tools(
        self,
        *,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
        enable_thinking: bool = True,
    ) -> MasterTurnResponse:
        self.received_messages.append([dict(m) for m in messages])
        self.enable_thinking_flags.append(enable_thinking)
        if not self._turns:
            return MasterTurnResponse(
                content=json.dumps({"final_status": "COMPLETED", "summary": "Done", "skipped_tools": {}}),
                thinking="internal reasoning must not leak",
                thinking_enabled=enable_thinking,
            )
        return self._turns.pop(0)


class RecordingEmitter:
    """Captures emitted developer_execution_events without touching DB."""

    def __init__(self) -> None:
        self.events: list[dict[str, Any]] = []
        self.runs: list[dict[str, Any]] = []

    async def emit_event(self, execution_id: str, **kwargs: Any) -> None:
        self.events.append({"execution_id": execution_id, **kwargs})

    async def update_run(self, execution_id: str, **kwargs: Any) -> None:
        self.runs.append({"execution_id": execution_id, **kwargs})


def _caps(*, thinking: bool = True, parallel: bool = True) -> ModelCapabilities:
    return ModelCapabilities(
        provider_name="ollama",
        model_name="qwen3:8b",
        supports_thinking=thinking,
        thinking_levels=("boolean",) if thinking else (),
        supports_tools=True,
        supports_parallel_tool_calls=parallel,
        context_window=4096,
        discovery_source="test",
    )


async def test_single_tool_selection_and_skip_unnecessary_tools() -> None:
    llm = ScriptedLLMAdapter(
        [
            MasterTurnResponse(
                content="",
                thinking="Only classification is needed for this minimal check.",
                tool_calls=(ToolCallProposal("c1", "classification", {"grievance_id": "G-1"}),),
                thinking_enabled=True,
            ),
            MasterTurnResponse(
                content=json.dumps(
                    {
                        "final_status": "COMPLETED",
                        "summary": "Classified only; other tools skipped.",
                        "skipped_tools": {"evidence_storage": "No evidence files attached."},
                    }
                ),
                thinking="Done.",
                thinking_enabled=True,
            ),
        ]
    )
    emitter = RecordingEmitter()

    async def exec_clf(name: str, args: dict[str, Any], ctx: dict[str, Any]) -> dict[str, Any]:
        return {"status": "COMPLETED", "domain": "ONLINE_FRAUD"}

    orch = AutonomousMasterOrchestrator(
        llm=llm,
        capabilities=_caps(thinking=True),
        tool_executors={"classification": exec_clf},
        emitter=emitter,
    )
    res = await orch.run(
        execution_id="exec-t1",
        grievance_id="G-1",
        context={"grievance_id": "G-1", "narrative": "Online seller scam"},
    )
    assert res.final_status == "COMPLETED"
    assert res.invoked_tools == ["classification"]
    assert res.skipped_tools["evidence_storage"] == "No evidence files attached."
    assert "case_memory" in res.skipped_tools
    assert llm.enable_thinking_flags == [False, False]
    # Verify raw chain-of-thought NEVER leaks into emitted telemetry payloads
    serialized = json.dumps(emitter.events)
    assert "Only classification is needed" not in serialized


async def test_parallel_tool_execution_has_measured_overlap() -> None:
    llm = ScriptedLLMAdapter(
        [
            MasterTurnResponse(
                content="",
                tool_calls=(ToolCallProposal("c_clf", "classification", {"grievance_id": "G-2"}),),
            ),
            MasterTurnResponse(
                content="",
                tool_calls=(
                    ToolCallProposal("c_cm", "case_memory", {"grievance_id": "G-2", "domain": "ONLINE_FRAUD"}),
                    ToolCallProposal("c_dup", "duplicate_detection", {"grievance_id": "G-2", "domain": "ONLINE_FRAUD"}),
                ),
            ),
            MasterTurnResponse(
                content=json.dumps({"final_status": "COMPLETED", "summary": "Parallel batch finished."}),
            ),
        ]
    )

    timings: dict[str, tuple[float, float]] = {}

    async def _sleep_tool(name: str, args: dict[str, Any], ctx: dict[str, Any]) -> dict[str, Any]:
        s = time.monotonic()
        await asyncio.sleep(0.12 if name in {"case_memory", "duplicate_detection"} else 0.01)
        e = time.monotonic()
        timings[name] = (s, e)
        return {"status": "COMPLETED", "domain": "ONLINE_FRAUD"}

    orch = AutonomousMasterOrchestrator(
        llm=llm,
        capabilities=_caps(),
        tool_executors={
            "classification": _sleep_tool,
            "case_memory": _sleep_tool,
            "duplicate_detection": _sleep_tool,
        },
        max_concurrency=3,
    )
    res = await orch.run(
        execution_id="exec-t2",
        grievance_id="G-2",
        context={"grievance_id": "G-2", "narrative": "Online fraud advance payment"},
    )
    assert res.final_status == "COMPLETED"
    cm_s, cm_e = timings["case_memory"]
    dp_s, dp_e = timings["duplicate_detection"]
    # Genuine concurrency proof: intervals MUST overlap
    assert max(cm_s, dp_s) < min(cm_e, dp_e), f"Expected overlap, got cm=({cm_s},{cm_e}), dup=({dp_s},{dp_e})"
    assert any(b["mode"] == "PARALLEL" and set(b["tools"]) == {"case_memory", "duplicate_detection"} for b in res.parallel_batches)


async def test_dependency_order_and_opa_denial_guardrail() -> None:
    llm = ScriptedLLMAdapter(
        [
            # Attempt department_routing BEFORE classification & policy_opa -> MUST BE BLOCKED
            MasterTurnResponse(
                content="",
                tool_calls=(ToolCallProposal("c_bad", "department_routing", {"grievance_id": "G-3", "domain": "ONLINE_FRAUD"}),),
            ),
            MasterTurnResponse(
                content="",
                tool_calls=(ToolCallProposal("c_clf", "classification", {"grievance_id": "G-3"}),),
            ),
            MasterTurnResponse(
                content="",
                tool_calls=(ToolCallProposal("c_opa", "policy_opa", {"grievance_id": "G-3", "domain": "ONLINE_FRAUD"}),),
            ),
            # Attempt department_routing AFTER OPA failed closed -> MUST BE BLOCKED by guardrail
            MasterTurnResponse(
                content="",
                tool_calls=(ToolCallProposal("c_route", "department_routing", {"grievance_id": "G-3", "domain": "ONLINE_FRAUD"}),),
            ),
            MasterTurnResponse(
                content=json.dumps({"final_status": "AWAITING_HUMAN", "summary": "Stopped at OPA/HITL gate."}),
            ),
        ]
    )

    called: list[str] = []

    async def _exec(name: str, args: dict[str, Any], ctx: dict[str, Any]) -> dict[str, Any]:
        called.append(name)
        if name == "classification":
            return {"status": "COMPLETED", "domain": "ONLINE_FRAUD"}
        if name == "policy_opa":
            return {
                "status": "FAILED",
                "action_authorization_status": "DENIED",
                "human_review_required": True,
            }
        return {"status": "COMPLETED"}

    orch = AutonomousMasterOrchestrator(
        llm=llm,
        capabilities=_caps(),
        tool_executors={
            "classification": _exec,
            "policy_opa": _exec,
            "department_routing": _exec,
        },
    )
    res = await orch.run(
        execution_id="exec-t3",
        grievance_id="G-3",
        context={"grievance_id": "G-3", "narrative": "Ambiguous payment dispute"},
    )
    assert "department_routing" not in called
    # OPA denial strictly overrides both COMPLETED and AWAITING_HUMAN in deterministic precedence
    assert res.final_status == "BLOCKED"
    assert res.hitl_required is True
    blocked = [r for r in res.invocation_records if r.tool_name == "department_routing" and r.status == "BLOCKED"]
    assert len(blocked) == 2


async def test_mixed_parallel_failure_preserves_success_and_continues() -> None:
    llm = ScriptedLLMAdapter(
        [
            MasterTurnResponse(
                content="",
                tool_calls=(ToolCallProposal("c_clf", "classification", {"grievance_id": "G-4"}),),
            ),
            MasterTurnResponse(
                content="",
                tool_calls=(
                    ToolCallProposal("c_cm", "case_memory", {"grievance_id": "G-4", "domain": "ONLINE_FRAUD"}),
                    ToolCallProposal("c_dup", "duplicate_detection", {"grievance_id": "G-4", "domain": "ONLINE_FRAUD"}),
                ),
            ),
            MasterTurnResponse(
                content=json.dumps({"final_status": "DEGRADED", "summary": "Case memory failed; duplicate succeeded."}),
            ),
        ]
    )

    async def _exec(name: str, args: dict[str, Any], ctx: dict[str, Any]) -> dict[str, Any]:
        if name == "classification":
            return {"status": "COMPLETED", "domain": "ONLINE_FRAUD"}
        if name == "case_memory":
            raise RuntimeError("SQLite busy")
        return {"status": "COMPLETED", "decision": "NEW_INCIDENT"}

    orch = AutonomousMasterOrchestrator(
        llm=llm,
        capabilities=_caps(),
        tool_executors={
            "classification": _exec,
            "case_memory": _exec,
            "duplicate_detection": _exec,
        },
    )
    res = await orch.run(
        execution_id="exec-t4",
        grievance_id="G-4",
        context={"grievance_id": "G-4", "narrative": "Online payment scam"},
    )
    assert res.final_status == "DEGRADED"
    assert res.degraded is True
    # Verify MASTER received both exact call_id results on turn 3
    turn3_msgs = llm.received_messages[2]
    tool_msgs = [json.loads(m["content"]) for m in turn3_msgs if m.get("role") == "tool"]
    by_id = {m["call_id"]: m for m in tool_msgs}
    assert by_id["c_cm"]["status"] == "FAILED"
    assert by_id["c_dup"]["status"] == "COMPLETED"


async def test_max_turns_terminates_safely() -> None:
    infinite = [
        MasterTurnResponse(
            content="",
            tool_calls=(ToolCallProposal(f"c{i}", "classification", {"grievance_id": "G-5"}),),
        )
        for i in range(10)
    ]
    llm = ScriptedLLMAdapter(infinite)

    async def _exec(name: str, args: dict[str, Any], ctx: dict[str, Any]) -> dict[str, Any]:
        return {"status": "COMPLETED", "domain": "ONLINE_FRAUD"}

    orch = AutonomousMasterOrchestrator(
        llm=llm,
        capabilities=_caps(),
        tool_executors={"classification": _exec},
        max_turns=3,
    )
    res = await orch.run(
        execution_id="exec-t5",
        grievance_id="G-5",
        context={"grievance_id": "G-5", "narrative": "Loop safety test"},
    )
    assert res.final_status == "MAX_TURNS_EXCEEDED"
    assert res.turns_executed == 3


async def test_unsupported_thinking_capability_degrades_explicitly() -> None:
    def _handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"capabilities": ["completion"], "details": {"family": "llama"}})

    async with httpx.AsyncClient(transport=httpx.MockTransport(_handler)) as client:
        caps = await discover_ollama_capabilities(model_name="qwen3:8b", http_client=client)
    assert caps.supports_thinking is False
    assert caps.supports_tools is False
    assert caps.supports_parallel_tool_calls is False


async def test_ollama_qwen_chat_with_tools_enables_thinking_and_separates_output() -> None:
    captured_payload: dict[str, Any] = {}

    def _handler(request: httpx.Request) -> httpx.Response:
        captured_payload.update(json.loads(request.content.decode()))
        return httpx.Response(
            200,
            json={
                "message": {
                    "role": "assistant",
                    "content": "Checking precedent and duplicates.",
                    "thinking": "Both tools are independent after classification.",
                    "tool_calls": [
                        {"id": "tc1", "function": {"name": "case_memory", "arguments": {"grievance_id": "G-9", "domain": "ONLINE_FRAUD"}}},
                        {"id": "tc2", "function": {"name": "duplicate_detection", "arguments": {"grievance_id": "G-9"}}},
                    ],
                }
            },
        )

    async with httpx.AsyncClient(transport=httpx.MockTransport(_handler)) as http:
        client = OllamaQwenClient(model="qwen3:8b", http_client=http)
        resp = await client.chat_with_tools(
            messages=[{"role": "user", "content": "Process G-9"}],
            tools=[],
            enable_thinking=True,
        )
    assert captured_payload["think"] is True
    assert resp.thinking == "Both tools are independent after classification."
    assert resp.content == "Checking precedent and duplicates."
    assert [tc.tool_name for tc in resp.tool_calls] == ["case_memory", "duplicate_detection"]
    assert [tc.call_id for tc in resp.tool_calls] == ["tc1", "tc2"]


async def test_master_orchestrator_production_path_uses_autonomous_engine(monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify legacy_autonomous rollback path still routes through AutonomousMasterOrchestrator."""
    from unittest.mock import MagicMock
    from app.config import get_settings
    from app.orchestrator.master_graph import MasterOrchestrator

    monkeypatch.setenv("MASTER_RUNTIME", "legacy_autonomous")
    get_settings.cache_clear()

    llm = ScriptedLLMAdapter(
        [
            MasterTurnResponse(
                content="",
                thinking="Classify first.",
                tool_calls=(ToolCallProposal("pc1", "classification", {"grievance_id": "G-PROD-1"}),),
                thinking_enabled=True,
            ),
            MasterTurnResponse(
                content=json.dumps(
                    {
                        "final_status": "COMPLETED",
                        "summary": "Production path classification completed.",
                        "skipped_tools": {"evidence_storage": "No evidence attached"},
                    }
                ),
                thinking="Done.",
                thinking_enabled=True,
            ),
        ]
    )
    emitter = RecordingEmitter()

    class _DummyClf:
        def classify(self, text: str, detected_language: str = "English"):
            m = MagicMock()
            m.status = "PREDICTED"
            m.domain_id = "ONLINE_FRAUD"
            m.subgroup_id = "ONLINE_SHOPPING_FRAUD"
            m.display_label = "Online Fraud"
            m.sensitivity_flag = False
            m.human_review_required = False
            m.workspace = "ONLINE_FRAUD_INTAKE"
            m.model_dump.return_value = {"domain_id": "ONLINE_FRAUD", "subgroup_id": "ONLINE_SHOPPING_FRAUD", "status": "PREDICTED", "workspace": "ONLINE_FRAUD_INTAKE"}
            return m

    orch = MasterOrchestrator(classifier=_DummyClf(), emitter=emitter)  # type: ignore[arg-type]
    out = await orch._try_run_autonomous_master(
        session=None,
        grievance_id="G-PROD-1",
        domain=None,
        subgroup=None,
        narrative="Paid advance to fictional online seller who vanished.",
        lang="English",
        location=None,
        sensitive=False,
        ev_refs=[],
        field_provenance=None,
        exec_id="exec-prod-1",
        tid="trace-prod-1",
        llm_adapter=llm,
        capabilities=_caps(thinking=True),
    )
    assert out is not None
    assert out["orchestration_mode"] == "AUTONOMOUS_MASTER"
    get_settings.cache_clear()
    assert out["thinking_enabled"] is False
    assert out["invoked_tools"] == ["classification"]
    assert out["skipped_tools"]["evidence_storage"] == "No evidence attached"
    assert llm.enable_thinking_flags == [False, False]


async def test_model_status_awaiting_human_and_nested_classification_review() -> None:
    """Verify `status: AWAITING_HUMAN` and nested `classification.human_review_required` cannot become COMPLETED."""
    # Case 1: Model uses `status` key instead of `final_status`
    llm_status = ScriptedLLMAdapter(
        [
            MasterTurnResponse(
                content=json.dumps({"status": "AWAITING_HUMAN", "reason": "Needs human subgroup confirmation"}),
                thinking="Escalate.",
                thinking_enabled=True,
            )
        ]
    )
    orch1 = AutonomousMasterOrchestrator(llm=llm_status, capabilities=_caps(), tool_executors={})
    res1 = await orch1.run(execution_id="exec-s1", grievance_id="G-S1", context={"grievance_id": "G-S1", "narrative": "Test"})
    assert res1.final_status == "AWAITING_HUMAN"
    assert res1.hitl_required is True

    # Case 2: Model claims `COMPLETED`, but nested classification returned `human_review_required: true`
    llm_override = ScriptedLLMAdapter(
        [
            MasterTurnResponse(
                content="",
                tool_calls=(ToolCallProposal("cc1", "classification", {"grievance_id": "G-S2"}),),
            ),
            MasterTurnResponse(
                content=json.dumps({"final_status": "COMPLETED", "summary": "All done"}),
            ),
        ]
    )

    async def _clf_needs_review(_n: str, _a: dict[str, Any], _c: dict[str, Any]) -> dict[str, Any]:
        return {
            "status": "COMPLETED",
            "domain": "ONLINE_FRAUD",
            "classification": {
                "domain_id": "ONLINE_FRAUD",
                "human_review_required": True,
                "reason_codes": ["TAXONOMY_FILE_UNCONFIGURED_SUBGROUP_ABSTAINED"],
            },
        }

    orch2 = AutonomousMasterOrchestrator(
        llm=llm_override,
        capabilities=_caps(),
        tool_executors={"classification": _clf_needs_review},
    )
    res2 = await orch2.run(execution_id="exec-s2", grievance_id="G-S2", context={"grievance_id": "G-S2", "narrative": "Test"})
    assert res2.final_status == "AWAITING_HUMAN"
    assert res2.hitl_required is True


async def test_derive_final_status_precedence_and_unknown_status() -> None:
    """OPA denial beats HITL/COMPLETED; unknown or missing status never silently defaults to COMPLETED."""
    from app.orchestrator.autonomous_master import derive_final_status

    assert derive_final_status(model_final_status="COMPLETED", hitl_required=True, degraded=False, opa_denied=True, opa_failed=False) == "BLOCKED"
    assert derive_final_status(model_final_status="COMPLETED", hitl_required=True, degraded=False, opa_denied=False, opa_failed=False) == "AWAITING_HUMAN"
    assert derive_final_status(model_final_status="COMPLETED", hitl_required=False, degraded=False, opa_denied=False, opa_failed=True) == "DEGRADED"
    assert derive_final_status(model_final_status="BOGUS_STATE", hitl_required=False, degraded=False, opa_denied=False, opa_failed=False) == "DEGRADED"
    assert derive_final_status(model_final_status=None, hitl_required=False, degraded=False, opa_denied=False, opa_failed=False) == "DEGRADED"
    assert derive_final_status(model_final_status="COMPLETED", hitl_required=False, degraded=False, opa_denied=False, opa_failed=False) == "COMPLETED"
    assert derive_final_status(model_final_status="COMPLETED", hitl_required=False, degraded=False, opa_denied=False, opa_failed=False, max_turns_exceeded=True) == "MAX_TURNS_EXCEEDED"


async def test_model_cannot_override_opa_denial_to_completed() -> None:
    llm = ScriptedLLMAdapter(
        [
            MasterTurnResponse(content="", tool_calls=(ToolCallProposal("c1", "classification", {"grievance_id": "G-O1"}),)),
            MasterTurnResponse(content="", tool_calls=(ToolCallProposal("c2", "policy_opa", {"grievance_id": "G-O1", "domain": "ONLINE_FRAUD"}),)),
            MasterTurnResponse(content=json.dumps({"final_status": "COMPLETED", "summary": "Trying to bypass OPA"})),
        ]
    )

    async def _exec(name: str, _a: dict[str, Any], _c: dict[str, Any]) -> dict[str, Any]:
        if name == "classification":
            return {"status": "COMPLETED", "domain": "ONLINE_FRAUD"}
        return {"status": "BLOCKED", "action_authorization_status": "DENIED", "human_review_required": True}

    orch = AutonomousMasterOrchestrator(
        llm=llm,
        capabilities=_caps(),
        tool_executors={"classification": _exec, "policy_opa": _exec},
    )
    res = await orch.run(execution_id="exec-o1", grievance_id="G-O1", context={"grievance_id": "G-O1", "narrative": "Test"})
    assert res.final_status == "BLOCKED"


async def test_empty_response_retries_once_then_succeeds() -> None:
    """Empty tool-less output triggers exactly one bounded retry with thinking disabled."""
    llm = ScriptedLLMAdapter(
        [
            MasterTurnResponse(content="", tool_calls=()),
            MasterTurnResponse(
                content=json.dumps({"final_status": "AWAITING_HUMAN", "summary": "Recovered on retry."}),
                tool_calls=(),
            ),
        ]
    )
    emitter = RecordingEmitter()
    orch = AutonomousMasterOrchestrator(
        llm=llm,
        capabilities=_caps(thinking=True),
        tool_executors={},
        emitter=emitter,
    )
    res = await orch.run(
        execution_id="exec-empty-recover",
        grievance_id="G-ER1",
        context={"grievance_id": "G-ER1", "narrative": "Test empty retry recovery"},
    )
    assert res.final_status == "AWAITING_HUMAN"
    assert llm.enable_thinking_flags == [False, False]
    assert res.turns_executed == 2
    completed = [e for e in emitter.events if e["event_type"] == "master_decision_completed"]
    assert completed[-1]["output_payload"]["empty_retries"] == 1


async def test_empty_response_twice_marks_failed_never_completed() -> None:
    """Two consecutive empty tool-less outputs emit master_empty_response and end FAILED."""
    llm = ScriptedLLMAdapter(
        [
            MasterTurnResponse(content="", tool_calls=()),
            MasterTurnResponse(content="   ", tool_calls=()),
        ]
    )
    emitter = RecordingEmitter()
    orch = AutonomousMasterOrchestrator(
        llm=llm,
        capabilities=_caps(thinking=True),
        tool_executors={},
        emitter=emitter,
    )
    res = await orch.run(
        execution_id="exec-empty-fail",
        grievance_id="G-EF1",
        context={"grievance_id": "G-EF1", "narrative": "Test double empty fail"},
    )
    assert res.final_status in {"FAILED", "DEGRADED"}
    assert res.final_status != "COMPLETED"
    assert res.degraded is True
    assert "EMPTY_MODEL_RESPONSE" in res.final_summary
    assert any(e["event_type"] == "master_empty_response" and e["status"] == "FAILED" for e in emitter.events)
