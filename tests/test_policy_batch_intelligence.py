"""Focused tests for batch policy ingestion, OCR fallback, domain mapping, conflicts,
future-effective guards, CFCFRMS safeguards, and advisory-only RAG provenance."""

from __future__ import annotations

import asyncio
from datetime import date
from pathlib import Path
from typing import Any

from app.policy.intelligence import (
    _compute_effective_status,
    build_candidate_rego_snippet,
    extract_document_pages_with_ocr,
    infer_document_metadata,
    split_pages_into_chunks,
    validate_rego_strict,
)


def test_infer_metadata_keeps_distinct_domains_and_future_effective_date() -> None:
    cfcfrms = infer_document_metadata("CFCFRMS_SOP.pdf")
    assert cfcfrms["policy_domain"] == "ONLINE_FRAUD_UPI"
    assert cfcfrms["cfcfrsm_safeguard"] is True

    rbi_3rd = infer_document_metadata("Commercial_Banks_Responsible_Business_Conduct-third_ammendment.pdf")
    assert rbi_3rd["policy_domain"] == "BANKING_CONDUCT_UNAUTH_TXN"
    assert rbi_3rd["effective_date"] == "2027-01-01"
    assert _compute_effective_status(rbi_3rd["effective_date"], today=date(2026, 12, 23)) == "FUTURE_EFFECTIVE"
    assert _compute_effective_status(rbi_3rd["effective_date"], today=date(2027, 1, 1)) == "CURRENT"

    ceir = infer_document_metadata("Sanchar Saathi CEIR Mobile User Manual.pdf")
    assert ceir["policy_domain"] == "MOBILE_THEFT_CEIR"

    missing = infer_document_metadata("sop_missing_child.pdf")
    assert missing["policy_domain"] == "MISSING_CHILDREN_PROTECTION"

    vatsalya = infer_document_metadata("sop_ch_vatsalya.pdf")
    assert vatsalya["policy_domain"] == "CHILD_HELPLINE_WELFARE"

    labour = infer_document_metadata(
        "SOP-for-enforcement-of-the-child-and-adolescent-labour-prohibition-and-regulation-act-1986.pdf"
    )
    assert labour["policy_domain"] == "CHILD_LABOUR"

    av = infer_document_metadata("SOP of Audio Video Recording of Scene of Crime_pdf.pdf")
    assert av["policy_domain"] == "EVIDENCE_CRIME_SCENE"

    elder = infer_document_metadata("FAQ_Elderline.pdf")
    assert elder["policy_domain"] == "SENIOR_CITIZEN_PROTECTION"

    mh = infer_document_metadata("StandingOrderYear19Jul2019.pdf")
    assert mh["policy_domain"] == "COMMUNITY_POLICING"
    assert "Maharashtra" in mh["jurisdiction"]

    ncii = infer_document_metadata("MeitY NCII 24-Hour Takedown SOP.pdf")
    assert ncii["policy_domain"] == "NCII_CYBER_SAFETY"


def test_extraction_outcomes_empty_corrupt_unsupported_text_html() -> None:
    assert extract_document_pages_with_ocr(b"", "empty.pdf")["status"] == "EMPTY"
    assert extract_document_pages_with_ocr(b"not a pdf at all", "corrupt.pdf")["status"] == "FAILED"
    assert extract_document_pages_with_ocr(b"binary", "archive.zip")["status"] == "UNSUPPORTED"

    txt_res = extract_document_pages_with_ocr(
        b"Section 1 Mandatory Filing\n\nAll grievances must be acknowledged within 24 hours.",
        "sample.txt",
    )
    assert txt_res["status"] == "EXTRACTED"
    assert len(txt_res["pages"]) == 1
    assert txt_res["pages"][0]["extraction_method"] == "plain_text"

    html_res = extract_document_pages_with_ocr(
        b"<html><body><script>bad()</script><h1>Section 2 Notice</h1><p>Users shall report incidents promptly.</p></body></html>",
        "sample.html",
    )
    assert html_res["status"] == "EXTRACTED"
    assert "bad()" not in html_res["pages"][0]["text"]
    assert "Section 2 Notice" in html_res["pages"][0]["text"]


def test_section_heading_and_ocr_provenance_preserved_in_chunks() -> None:
    pages = [
        {
            "page_number": 3,
            "text": (
                "Section 4.1 Account Freeze Protocol\n\n"
                "Bank holds must not be executed automatically without prescribed police verification and bank approval.\n\n"
                "Citizens should be guided to call 1930 immediately for reporting."
            ),
            "ocr_used": True,
            "extraction_method": "ocr_tesseract",
        }
    ]
    chunks = split_pages_into_chunks(pages)
    assert len(chunks) >= 2
    assert all(c["page_number"] == 3 for c in chunks)
    assert all(c["ocr_used"] is True and c["extraction_method"] == "ocr_tesseract" for c in chunks)
    assert chunks[0]["section_heading"] == "Section 4.1 Account Freeze Protocol"
    assert any(c["chunk_kind"] == "CRITICAL_PROVISION" for c in chunks)


def test_cfcfrms_and_future_effective_rego_guards_pass_strict_check() -> None:
    # Future-effective RBI 3rd Amendment rule must guard evaluation_date >= "2027-01-01"
    rbi_rego = build_candidate_rego_snippet(
        rule_id="prul-rbi2027",
        department_code="ONLINE_FRAUD",
        provision="Customer zero liability applies within 3 working days for unauthorised electronic banking transactions.",
        effective_date="2027-01-01",
    )
    assert 'input.evaluation_date >= "2027-01-01"' in rbi_rego
    ok_rbi, msg_rbi = validate_rego_strict(rbi_rego)
    assert ok_rbi, msg_rbi

    # CFCFRMS restricted action rule must block AI-only authorization
    cfc_rego = build_candidate_rego_snippet(
        rule_id="prul-cfc01",
        department_code="ONLINE_FRAUD",
        provision="Freeze or bank hold of debited amount requires institutional approval.",
        is_cfcfrms=True,
    )
    assert "input.institutional_approval_granted == true" in cfc_rego
    assert "input.ai_classification_only != true" in cfc_rego
    ok_cfc, msg_cfc = validate_rego_strict(cfc_rego)
    assert ok_cfc, msg_cfc
