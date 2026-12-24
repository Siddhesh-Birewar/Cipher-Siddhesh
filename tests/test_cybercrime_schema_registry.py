"""Comprehensive tests for CIPHER's 14-subcategory Cybercrime Schema Registry,
dynamic batch completion engine, provenance, financial records, and 126-combination
(14 subcategories x 3 channels x 3 languages) parity matrix.
"""

from __future__ import annotations

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from app.intake.cybercrime.completion_engine import (
    _filter_unsafe_follow_up,
    build_dynamic_completion_prompt,
)
from app.intake.cybercrime.evaluator import (
    compute_financial_summary,
    evaluate_cybercrime_completion,
    merge_field_with_provenance,
    select_batch_fields,
)
from app.intake.cybercrime.registry import (
    CYBERCRIME_SCHEMA_REGISTRY,
    EXACT_CYBERCRIME_CODES,
    get_cybercrime_blueprint,
)
from app.intake.cybercrime.router import router as cybercrime_router
from app.intake.cybercrime.router import strip_email_quotes
from app.intake.cybercrime.schema_types import (
    CYBERCRIME_SCHEMA_VERSION,
    FieldProvenanceEntry,
    TransactionRecord,
)

EXPECTED_14_DB_CODES = (
    "ACCOUNT_HACKING_AND_UNAUTHORIZED_ACCOUNT_ACCESS",
    "CRYPTOCURRENCY_RELATED_CYBERCRIME",
    "CYBERBULLYING",
    "CYBERSTALKING",
    "DATA_BREACHES_AND_UNAUTHORIZED_DISCLOSURE",
    "EMAIL_ACCOUNT_COMPROMISE",
    "IDENTITY_THEFT",
    "ONLINE_BLACKMAIL",
    "ONLINE_THREATS_AND_DIGITAL_HARASSMENT",
    "OTHER_SUPPORTED_NON_FINANCIAL_DIGITAL_OFFENCES",
    "PHISHING_AND_MALICIOUS_LINK_ATTACKS",
    "RANSOMWARE_AND_DIGITAL_EXTORTION",
    "SOCIAL_MEDIA_IMPERSONATION",
    "WEBSITE_HACKING_AND_UNAUTHORIZED_ACCESS",
)

CHANNELS = ("web_portal", "telegram", "gmail")
LANGUAGES = ("English", "Hindi", "Marathi")


def test_registry_matches_exact_14_db_subcategories_with_independent_fields():
    assert EXACT_CYBERCRIME_CODES == EXPECTED_14_DB_CODES
    assert len(CYBERCRIME_SCHEMA_REGISTRY) == 14

    seen_specific_sets = set()
    for code, bp in CYBERCRIME_SCHEMA_REGISTRY.items():
        assert bp.subcategory_code == code
        assert bp.primary_domain == "CYBERCRIME"
        assert bp.schema_version == CYBERCRIME_SCHEMA_VERSION
        assert len(bp.recommended_evidence) >= 2
        assert "cybercrime.gov.in" in bp.ncrp_submission_note

        # No fixed question sentences stored inside schema definitions
        for f in bp.fields:
            assert "?" not in f.semantic_description, f"Question text found in {f.field_id}"
            assert f.field_id.startswith("cc.")

        specific_keys = frozenset(f.canonical_key for f in bp.fields if not f.field_id.startswith("cc.common."))
        assert len(specific_keys) >= 5, f"{code} lacks independent subcategory fields"
        seen_specific_sets.add(specific_keys)

    # Every one of the 14 subcategories has a genuinely unique field schema
    assert len(seen_specific_sets) == 14


@pytest.mark.parametrize("code", EXPECTED_14_DB_CODES)
def test_subcategory_ten_scenario_fixtures(code: str):
    bp = get_cybercrime_blueprint(code)
    mandatory_keys = [f.canonical_key for f in bp.fields if f.importance == "mandatory"]
    optional_keys = [f.canonical_key for f in bp.fields if f.importance == "optional"]

    # 1. Minimal incident -> missing required fields detected
    _, r_min, ncrp_min = evaluate_cybercrime_completion(
        subcategory_code=code,
        fields={"complaint_narrative": "Synthetic cyber incident description for testing."},
    )
    assert r_min.internal_registration_ready is False
    assert len(r_min.missing_mandatory) >= 1
    assert ncrp_min.submission_status == "NOT_SUBMITTED_MANUAL_CITIZEN_ACTION_REQUIRED"
    assert r_min.is_externally_submitted_to_ncrp is False

    # 2. Missing batch groups multiple related missing fields together
    batch = select_batch_fields(bp, r_min, asked_fields=set(), max_batch_size=5)
    assert len(batch) >= 2

    # 3. Complete mandatory fields (without optional suspect info) -> ready!
    complete_fields = {k: f"synthetic_value_{k}" for k in mandatory_keys}
    complete_fields["complaint_narrative"] = "Complete synthetic cyber incident narrative with details."
    for ok in optional_keys:
        assert ok not in complete_fields
    sample_txs = (
        [TransactionRecord(transaction_date="2026-12-19", amount=5000.0, transaction_id_or_utr="TX-CRYPTO-DEMO-01")]
        if bp.is_financial
        else []
    )
    _, r_comp, _ = evaluate_cybercrime_completion(
        subcategory_code=code,
        fields=complete_fields,
        transactions=sample_txs,
        evidence_refs=["ev-synth-1"],
    )
    assert r_comp.internal_registration_ready is True
    assert r_comp.evidence_availability == "ATTACHED"

    # 4. Conditional dependency activation check
    cond_fields = [f for f in bp.fields if f.importance == "conditionally_mandatory" and f.condition and f.condition.trigger_keywords_in_narrative]
    if cond_fields:
        kw = cond_fields[0].condition.trigger_keywords_in_narrative[0]
        _, r_cond, _ = evaluate_cybercrime_completion(
            subcategory_code=code,
            fields={**complete_fields, "complaint_narrative": f"Incident involving {kw} reported for testing."},
            transactions=sample_txs,
        )
        assert cond_fields[0].canonical_key in r_cond.activated_conditional_fields

    # 5. Unknown/approximate answer satisfies mandatory honesty without fabrication
    unknown_fields = {k: "UNKNOWN" for k in mandatory_keys}
    unknown_fields["complaint_narrative"] = "Incident with some genuinely unavailable details."
    if bp.is_financial:
        unknown_fields["transactions"] = "UNKNOWN"
    _, r_unk, _ = evaluate_cybercrime_completion(subcategory_code=code, fields=unknown_fields)
    assert len(r_unk.unknown_declared_fields) >= 1
    assert r_unk.internal_registration_ready is True

    # 6. Provenance & conflict detection
    prov: dict[str, FieldProvenanceEntry] = {}
    merge_field_with_provenance(prov, field_key="incident_date", new_value="2026-12-18", source="CITIZEN_PROVIDED")
    conflict = merge_field_with_provenance(
        prov,
        field_key="incident_date",
        new_value="2026-12-17",
        source="EVIDENCE_EXTRACTED",
        evidence_ref="ev-receipt.pdf",
    )
    assert conflict is not None
    assert prov["incident_date"].state == "CONFLICT"

    # 7. Already-asked fields are never re-selected in next batch
    asked_all = set(r_min.missing_mandatory + r_min.missing_conditional_mandatory)
    batch_after = select_batch_fields(bp, r_min, asked_fields=asked_all)
    assert not any(f.canonical_key in asked_all for f in batch_after)

    # 8. Dynamic prompt uses exact 14 codes and contains no hardcoded secret requests
    prompt = build_dynamic_completion_prompt(
        language="English",
        blueprint=bp,
        candidate_missing_fields=[f.canonical_key for f in batch],
    )
    for c in EXPECTED_14_DB_CODES:
        assert c in prompt
    assert "NEVER ask for OTP, PIN, CVV, password" in prompt


def test_financial_transaction_aggregation_and_duplicate_utr_detection():
    txs = [
        TransactionRecord(transaction_date="2026-12-18", amount=1500.0, transaction_id_or_utr="UTR-DEMO-001"),
        TransactionRecord(transaction_date="2026-12-18", amount=2500.5, transaction_id_or_utr="UTR-DEMO-002"),
        TransactionRecord(transaction_date="2026-12-18", amount=1500.0, transaction_id_or_utr="UTR-DEMO-001"),
    ]
    total, count, warnings = compute_financial_summary(txs)
    assert count == 3
    assert total == 5500.5
    assert any("UTR-DEMO-001" in w for w in warnings)


def test_email_quote_stripping_and_secret_filter():
    raw_email = (
        "Here are my missing details: 18 Dec 2026, Gmail.\n\n"
        "On Fri, 18 Dec 2026 at 10:00, CIPHER wrote:\n"
        "> Please share the incident date and platform."
    )
    assert strip_email_quotes(raw_email) == "Here are my missing details: 18 Dec 2026, Gmail."
    assert "[removed secret request]" in _filter_unsafe_follow_up("Please share your OTP to verify.")


@pytest.mark.parametrize("code", EXPECTED_14_DB_CODES)
@pytest.mark.parametrize("channel", CHANNELS)
@pytest.mark.parametrize("language", LANGUAGES)
def test_126_combination_subcategory_channel_language_matrix(code: str, channel: str, language: str):
    """Verify identical schema, dependency, and readiness contract across all 14x3x3 = 126 combos."""
    bp, readiness, ncrp = evaluate_cybercrime_completion(
        subcategory_code=code,
        fields={
            "complaint_narrative": f"[{channel}:{language}] Synthetic incident involving unauthorized access.",
            "incident_date": "2026-12-19",
        },
    )
    assert bp.subcategory_code == code
    assert readiness.schema_version == CYBERCRIME_SCHEMA_VERSION
    assert ncrp.submission_status == "NOT_SUBMITTED_MANUAL_CITIZEN_ACTION_REQUIRED"
    prompt = build_dynamic_completion_prompt(
        language=language,
        blueprint=bp,
        candidate_missing_fields=readiness.missing_mandatory[:4],
    )
    assert language in prompt
    assert code in prompt


@pytest.mark.asyncio
async def test_cybercrime_router_schemas_and_evaluate_endpoints():
    app = FastAPI()
    app.include_router(cybercrime_router)
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://127.0.0.1:8012") as client:
        r_all = await client.get("/api/v1/intake/cybercrime/schemas")
        assert r_all.status_code == 200
        assert r_all.json()["count"] == 14

        r_one = await client.get("/api/v1/intake/cybercrime/schemas/RANSOMWARE_AND_DIGITAL_EXTORTION")
        assert r_one.status_code == 200
        assert r_one.json()["subcategory_code"] == "RANSOMWARE_AND_DIGITAL_EXTORTION"

        r_404 = await client.get("/api/v1/intake/cybercrime/schemas/NONEXISTENT_CODE")
        assert r_404.status_code == 404

        r_eval = await client.post(
            "/api/v1/intake/cybercrime/evaluate",
            json={
                "subcategory_code": "PHISHING_AND_MALICIOUS_LINK_ATTACKS",
                "fields": {
                    "complaint_narrative": "Received a suspicious email link and entered test credentials.",
                    "incident_date": "2026-12-19",
                },
            },
        )
        assert r_eval.status_code == 200
        body = r_eval.json()
        assert body["readiness"]["internal_registration_ready"] is False
        assert "delivery_channel" in body["readiness"]["missing_mandatory"]
        assert body["ncrp_package"]["submission_status"] == "NOT_SUBMITTED_MANUAL_CITIZEN_ACTION_REQUIRED"
