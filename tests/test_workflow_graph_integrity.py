"""Strict graph connectivity, security, and contract integrity tests for all 7 n8n exports."""

from __future__ import annotations

import json
import re
from pathlib import Path
from unittest.mock import patch

import pytest

from app.evidence import cli as evidence_cli

PROD_DIR = Path("docs/integrations/n8n/workflows/production")

EXPECTED_WORKFLOW_IDS = {
    "00_cipher_core_grievance_processor.json": "aqNyJOxIWRKWgdrs",
    "01_cipher_application_api.json": "c4f13sbrRlon2X95",
    "02_cipher_telegram_intake.json": "Ir69KVHCOONTKtEQ",
    "03_cipher_gmail_intake.json": "SVFIJJkQJ2IaS8uV",
    "04_cipher_evidence_processing.json": "LNndPkbd3utUplFJ",
    "05_cipher_whatsapp_intake.json": "GNdoUYCiW0crgHOb",
    "06_cipher_failure_management.json": "iaE1y8Rfa2KsGQxx",
}

_SECRET_RE = re.compile(r"(sk_[A-Za-z0-9_]{12,}|EAA[A-Za-z0-9]{20,}|eyJhbGci[A-Za-z0-9_.-]{20,}|GOCSPX-[A-Za-z0-9_-]+)")
_NODE_REF_RE = re.compile(r"\$\(\s*'([^']+)'\s*\)")


@pytest.mark.parametrize("fname,expected_id", list(EXPECTED_WORKFLOW_IDS.items()))
def test_workflow_graph_has_zero_broken_or_dangling_nodes(fname: str, expected_id: str) -> None:
    raw = (PROD_DIR / fname).read_text(encoding="utf-8")
    assert not _SECRET_RE.search(raw), f"Secret leak detected in {fname}"

    wf = json.loads(raw)
    assert wf["id"] == expected_id
    assert wf["active"] is False

    node_names = {n["name"] for n in wf["nodes"]}
    assert len(node_names) == len(wf["nodes"]), f"Duplicate node names in {fname}"

    connected: set[str] = set()
    for src, conn_map in (wf.get("connections") or {}).items():
        assert src in node_names, f"{fname}: broken source node '{src}'"
        connected.add(src)
        for branch in conn_map.get("main", []):
            for edge in branch:
                dst = edge["node"]
                assert dst in node_names, f"{fname}: broken target node '{dst}'"
                connected.add(dst)

    dangling = sorted(node_names - connected)
    assert not dangling, f"{fname}: dangling/disconnected nodes {dangling}"

    for node in wf["nodes"]:
        # Verify credential references never store ids/secrets
        for cred_val in (node.get("credentials") or {}).values():
            assert set(cred_val.keys()) == {"name"}
        # Verify every $('Node Name') expression points to a real node in the workflow
        serialized = json.dumps(node.get("parameters") or {})
        for ref_name in _NODE_REF_RE.findall(serialized):
            assert ref_name in node_names, f"{fname}: node '{node['name']}' references nonexistent '{ref_name}'"


def test_workflow_specific_architectural_invariants() -> None:
    w00 = (PROD_DIR / "00_cipher_core_grievance_processor.json").read_text(encoding="utf-8")
    assert "FAILED_RETRYABLE" in w00 and "NEEDS_MANUAL_REVIEW" in w00 and "UNSUPPORTED" in w00
    assert "cipher_acquire_session_lock" in w00 and "cipher_release_session_lock" in w00
    assert "cipher_register_grievance_atomic" in w00 and "delivery_outbox" in w00
    assert "CIPHER Sarvam LLM" in w00 and "CIPHER Sarvam Translation" in w00

    w01 = (PROD_DIR / "01_cipher_application_api.json").read_text(encoding="utf-8")
    assert "grievance.register" not in w01  # No direct registration bypass
    assert "Verify Citizen Session & Ownership" in w01

    w02 = (PROD_DIR / "02_cipher_telegram_intake.json").read_text(encoding="utf-8")
    assert "mode:freeform" in w02 and "mode:guided" in w02
    assert "/guided/i" not in w02
    assert "answerCallbackQuery" in w02 and "cipher-evidence-originals" in w02

    w03 = (PROD_DIR / "03_cipher_gmail_intake.json").read_text(encoding="utf-8")
    assert "$json.raw_text" in w03 and "$json.text" not in w03
    assert "Record Isolated System-Test Audit" in w03
    assert "cipher-evidence-originals" in w03

    w04 = (PROD_DIR / "04_cipher_evidence_processing.json").read_text(encoding="utf-8")
    assert "--mode extract-by-id --evidence-id" in w04
    assert "$json.storage_path" not in w04
    assert "Schedule Trigger (Online Sarvam Queue)" in w04
    assert "/doc-ai/v1/job/parse" in w04
    assert "gemma4" in w04

    w05 = (PROD_DIR / "05_cipher_whatsapp_intake.json").read_text(encoding="utf-8")
    assert "$env.WHATSAPP_PHONE_NUMBER_ID" in w05
    assert "1493579687178185" not in w05
    assert "ON CONFLICT (channel, external_account_id, external_message_id)" in w05

    w06 = (PROD_DIR / "06_cipher_failure_management.json").read_text(encoding="utf-8")
    assert "cipher_claim_due_outbox" in w06
    assert "AUTHORIZATION_FAILURE" in w06 and "SCHEMA_VALIDATION_FAILURE" in w06


def test_evidence_cli_extract_by_id_rejects_bad_id_and_online_mode() -> None:
    assert evidence_cli.main(["--mode", "extract-by-id", "--evidence-id", "bad id!"]) == 1

    with patch("app.evidence.cli._run_extract_by_id", side_effect=PermissionError("not local")):
        rc = evidence_cli.main(["--mode", "extract-by-id", "--evidence-id", "ev_online_1"])
        assert rc == 1
