"""Phase 4.1 Multilingual Case Memory Embedding Pipeline tests."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from app.case_memory.crosswalk import map_and_prepare_row, redact_for_embedding
from app.case_memory.evaluation import EVAL_QUERIES
from app.case_memory.retrieval import CaseMemoryRetrievalService
from app.orchestrator.master_graph import MasterOrchestrator

PARQUET_PATH = Path(r"D:\CIPHER - Agentic AI\Data\Data\real_world\v1\case_memory\case_memory_corpus.parquet")
EXPORT_DIR = Path(r"D:\CIPHER - Agentic AI\Data\Data\real_world\v1\case_memory\phase4_exports")
EXPECTED_PARQUET_SHA256 = "f28e3f682f7b34709c5cfecb7835ec7d19a2aafc99f040c404ef978bf6feb4d0"


def test_source_parquet_immutable_checksum() -> None:
    if not PARQUET_PATH.exists():
        pytest.skip("Source parquet not present in this environment")
    h = hashlib.sha256()
    with PARQUET_PATH.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    assert h.hexdigest() == EXPECTED_PARQUET_SHA256


def test_pii_and_secret_redaction() -> None:
    raw = (
        "My UPI fraudster@okicici took Rs 12500. Call +91 9876543210, "
        "email victim.test@example.com, link https://phish.example.com/login, "
        "Aadhaar 1234 5678 9012, PAN ABCDE1234F, OTP is 482910, UPI PIN: 9988."
    )
    sanitized, redactions = redact_for_embedding(raw)
    assert "fraudster@okicici" not in sanitized
    assert "9876543210" not in sanitized
    assert "victim.test@example.com" not in sanitized
    assert "https://phish.example.com/login" not in sanitized
    assert "1234 5678 9012" not in sanitized
    assert "ABCDE1234F" not in sanitized
    assert "482910" not in sanitized
    assert "9988" not in sanitized
    assert "[UPI_ID]" in sanitized
    assert "[PHONE]" in sanitized
    assert "[EMAIL]" in sanitized
    assert "[URL]" in sanitized
    assert "[GOVERNMENT_ID]" in sanitized
    assert "[PAN_ID]" in sanitized
    assert "[REDACTED_SECRET]" in sanitized
    assert redactions


def test_crosswalk_domain_and_split_isolation() -> None:
    fraud_train = map_and_prepare_row(
        {
            "record_id": "rec-1",
            "source_dataset": "cipher_phase01_cybercrime",
            "source_type": "complaint",
            "complaint_text": "Unauthorized UPI deduction from my bank account.",
            "language": "en",
            "domain_id": "CYBERCRIME",
            "group_id": "ONLINE_FINANCIAL_FRAUD",
            "subgroup_id": "UPI_FRAUD",
            "workspace_id": "CYBERCRIME",
            "split": "train",
            "domain_attributes": json.dumps({"original_split": "train"}),
        }
    )
    assert fraud_train.cipher_domain == "ONLINE_FRAUD"
    assert fraud_train.collection_name == "cipher_online_fraud_memory"
    assert fraud_train.is_holdout is False

    # Split leakage guard: train split with original_split=test MUST go to holdout
    leak_test = map_and_prepare_row(
        {
            "record_id": "rec-2",
            "source_dataset": "cipher_phase01_cybercrime",
            "source_type": "complaint",
            "complaint_text": "Social media account hacked.",
            "language": "en",
            "domain_id": "CYBERCRIME",
            "group_id": "CYBERSECURITY_ACCOUNT_ATTACKS",
            "subgroup_id": "UNAUTHORIZED_ACCESS",
            "workspace_id": "CYBERCRIME",
            "split": "train",
            "domain_attributes": json.dumps({"original_split": "test"}),
        }
    )
    assert leak_test.collection_name == "cipher_case_memory_holdout"
    assert leak_test.is_holdout is True

    val_row = map_and_prepare_row(
        {
            "record_id": "rec-3",
            "source_dataset": "cipher_phase01_cybercrime",
            "source_type": "complaint",
            "complaint_text": "Fake Instagram profile impersonating me.",
            "language": "en",
            "domain_id": "CYBERCRIME",
            "group_id": "IDENTITY_THEFT_IMPERSONATION",
            "subgroup_id": "FAKE_PROFILE",
            "workspace_id": "CYBERCRIME",
            "split": "val",
            "domain_attributes": json.dumps({"original_split": "train"}),
        }
    )
    assert val_row.collection_name == "cipher_case_memory_validation"
    assert val_row.is_holdout is True


def test_safecity_and_hinglish_mapping() -> None:
    ws = map_and_prepare_row(
        {
            "record_id": "sc-1",
            "source_dataset": "safecity_multilabel",
            "source_type": "incident_report",
            "complaint_text": "Man staring and passing lewd comments near bus stand.",
            "language": "en",
            "workspace_id": "WOMEN_SAFETY",
            "domain_attributes": json.dumps({"label_commenting": 1, "label_ogling": 1, "label_groping": 0}),
        }
    )
    assert ws.cipher_domain == "WOMEN_SAFETY"
    assert ws.access_scope == "RESTRICTED_WOMEN_SAFETY"
    assert ws.collection_name == "cipher_women_safety_restricted_memory"
    assert ws.cipher_subcategory == "label_commenting,label_ogling"

    hinglish_neg = map_and_prepare_row(
        {
            "record_id": "hg-0",
            "source_dataset": "indian_cyber_scam_hinglish",
            "source_type": "transcript",
            "complaint_text": "Haanji kal delivery aayegi kya?",
            "language": "hi-en",
            "domain_attributes": json.dumps({"label": 0, "scam_category": "none"}),
        }
    )
    assert hinglish_neg.collection_name == "cipher_hinglish_benign_negative_eval"
    assert hinglish_neg.is_negative_eval is True


@pytest.mark.asyncio
async def test_retrieval_access_and_domain_guards() -> None:
    service = CaseMemoryRetrievalService()

    child_res = await service.retrieve_similar_cases(
        None,  # type: ignore[arg-type]
        query_text="Child receiving inappropriate messages online.",
        cipher_domain="CHILD_SAFETY",
        actor_role="admin",
    )
    assert child_res.status == "NO_CORPUS_AVAILABLE"
    assert child_res.matches == []

    ws_denied = await service.retrieve_similar_cases(
        None,  # type: ignore[arg-type]
        query_text="Man stalking me at bus stop.",
        cipher_domain="WOMEN_SAFETY",
        actor_role="citizen",
    )
    assert ws_denied.status == "ACCESS_DENIED"
    assert ws_denied.matches == []

    malformed_role = await service.retrieve_similar_cases(
        None,  # type: ignore[arg-type]
        query_text="UPI fraud",
        cipher_domain="ONLINE_FRAUD",
        actor_role="hacker_bypass",
    )
    assert malformed_role.status == "ACCESS_DENIED"
    assert malformed_role.matches == []

    unknown_res = await service.retrieve_similar_cases(
        None,  # type: ignore[arg-type]
        query_text="Broken streetlight on main road.",
        cipher_domain="MUNICIPAL_CIVIC",
        actor_role="citizen",
    )
    assert unknown_res.status == "NO_RELEVANT_RESULTS"
    assert unknown_res.matches == []


@pytest.mark.asyncio
async def test_orchestrator_read_only_hook() -> None:
    orchestrator = MasterOrchestrator(classifier=None)
    out = await orchestrator.retrieve_case_memory_read_only(
        None,
        query_text="Child safety concern",
        cipher_domain="CHILD_SAFETY",
        actor_role="citizen",
    )
    assert out["status"] == "NO_CORPUS_AVAILABLE"
    assert out["matches"] == []


def test_women_safety_and_high_sensitivity_in_cybercrime_isolated() -> None:
    ws_cyber = map_and_prepare_row(
        {
            "record_id": "cc-ws-1",
            "source_dataset": "cipher_phase01_cybercrime",
            "source_type": "complaint",
            "complaint_text": "Online harassment and stalking on social media.",
            "language": "en",
            "domain_id": "CYBERCRIME",
            "group_id": "ONLINE_HARASSMENT_SOCIAL_MEDIA",
            "subgroup_id": "CYBER_HARASSMENT_COMBINED",
            "workspace_id": "CYBERCRIME",
            "context_tags": json.dumps(["WOMEN_SAFETY"]),
            "sensitivity_flags": json.dumps(["HARASSMENT_SENSITIVE"]),
            "split": "train",
            "domain_attributes": json.dumps({"original_split": "train"}),
        }
    )
    assert ws_cyber.access_scope == "RESTRICTED_WOMEN_SAFETY"
    assert "WOMEN_SAFETY" in ws_cyber.secondary_domains

    high_sens = map_and_prepare_row(
        {
            "record_id": "cc-hs-1",
            "source_dataset": "cipher_phase01_cybercrime",
            "source_type": "complaint",
            "complaint_text": "Sensitive extortion threat.",
            "language": "en",
            "domain_id": "CYBERCRIME",
            "group_id": "OTHER_CYBERCRIME",
            "subgroup_id": "OTHER_CYBER_OFFENCES",
            "workspace_id": "CYBERCRIME",
            "sensitivity_flags": json.dumps(["HIGH_SENSITIVITY", "HUMAN_REVIEW_REQUIRED"]),
            "split": "train",
            "domain_attributes": json.dumps({"original_split": "train"}),
        }
    )
    assert high_sens.access_scope == "RESTRICTED_HIGH_SENSITIVITY"


def test_eval_queries_cover_all_10_languages() -> None:
    langs = {q[1] for q in EVAL_QUERIES}
    expected = {"en-IN", "hi-IN", "mr-IN", "gu-IN", "ml-IN", "ta-IN", "te-IN", "bn-IN", "pa-IN", "kn-IN"}
    assert langs == expected
    assert len(EVAL_QUERIES) == 150
    by_ld = {}
    for _, lang, dom, _, _ in EVAL_QUERIES:
        by_ld[(lang, dom)] = by_ld.get((lang, dom), 0) + 1
    assert len(by_ld) == 30
    assert all(cnt == 5 for cnt in by_ld.values())


@pytest.mark.asyncio
async def test_observability_log_sanitized(caplog: pytest.LogCaptureFixture) -> None:
    import logging

    service = CaseMemoryRetrievalService()
    secret_query = "SECRET_PII_JOHN_DOE_9876543210_OTP_9999"
    with caplog.at_level(logging.INFO, logger="cipher.case_memory.retrieval"):
        await service.retrieve_similar_cases(
            None,  # type: ignore[arg-type]
            query_text=secret_query,
            cipher_domain="WOMEN_SAFETY",
            actor_role="citizen",
        )
    assert "case_memory_retrieval" in caplog.text
    assert secret_query not in caplog.text


def test_staged_manifest_counts() -> None:
    manifest_path = EXPORT_DIR / "manifest.json"
    if not manifest_path.exists():
        pytest.skip("phase4_exports/manifest.json not generated yet")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert manifest["total_source_rows"] == 99214
    assert manifest["unique_canonical_documents"] == 99086
    assert manifest["child_safety_count"] == 0
    assert manifest["collection_unique_document_counts"]["cipher_cybercrime_memory"] == 21620
    assert manifest["collection_unique_document_counts"]["cipher_online_fraud_memory"] == 38586
    assert manifest["collection_unique_document_counts"]["cipher_women_safety_restricted_memory"] == 8844
    assert manifest["collection_unique_document_counts"]["cipher_hinglish_scam_positive_aux"] == 633
    assert manifest["collection_unique_document_counts"]["cipher_hinglish_benign_negative_eval"] == 110
