"""Departmental Policy Intelligence (advisory RAG), batch ingestion, OCR fallback,
cross-document conflict detection, and candidate OPA rule lifecycle.

Guarantees:
- Deterministic extraction using PyMuPDF (HTML stripping for official HTML reference docs).
- Preserves source filename, path, SHA-256, issuing authority, publication/effective dates,
  version, page numbers, section headings, and OCR provenance.
- Never uses an LLM to invent or reconstruct missing source text.
- Retrieved RAG chunks are strictly ADVISORY (`advisory_only=True`, `binding_authorization=False`)
  and can NEVER authorize actions or override deterministic OPA decisions.
- Critical provisions become `PENDING_APPROVAL` candidate OPA rules and NEVER activate
  automatically. Future-effective provisions (e.g. RBI Third Amendment effective 2027-01-01)
  are explicitly guarded and NEVER applied before their effective date.
- CFCFRMS safeguards: AI classification alone can NEVER authorize account freezes, bank holds,
  seizures, fund restoration, or police orders.
"""

from __future__ import annotations

import hashlib
import html
import json
import re
import shutil
import subprocess
import tempfile
import uuid
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

_CRITICAL_RULE_RE = re.compile(
    r"\b(?:must\s+not|shall\s+not|prohibited|forbidden|mandatory|required\s+approval|"
    r"requires?\s+(?:written\s+)?approval|within\s+\d+\s+(?:hours?|days?|working\s+days?)|"
    r"strictly\s+confidential|sensitive\s+case|identity\s+must\s+be\s+hidden|"
    r"escalat\w+\s+immediately|cannot\s+be\s+(?:auto-?)?(?:closed|rejected|assigned)|"
    r"zero\s+liability|limited\s+liability|24\s+hours?|takedown|lien|freeze|hold\s+amount|"
    r"shall\s+ensure|shall\s+be\s+responsible|competent\s+authority|tribunal)\b",
    re.IGNORECASE,
)

_CFCFRMS_RESTRICTED_RE = re.compile(
    r"\b(?:freeze|bank\s+hold|lien|seiz\w*|restor\w*|interim\s+custody|police\s+order|debited|refund|reversal)\b",
    re.IGNORECASE,
)

_SECTION_HEADING_RE = re.compile(
    r"^(?:(?:section|chapter|part|clause|para|article|rule)\s+[0-9A-Za-z.\-]+[:.\s-].{2,100}|"
    r"[0-9]+(?:\.[0-9]+){0,2}\s+[A-Z][A-Za-z0-9 ,\-()/:]{3,100})$",
    re.IGNORECASE,
)

_TOKEN_RE = re.compile(r"[a-z0-9]{3,}", re.IGNORECASE)

# Explicit, source-grounded catalog for known Indian policy & SOP documents.
# Dates are left None when not explicitly established in verified metadata — NEVER fabricated.
_KNOWN_DOCUMENT_CATALOG: dict[str, dict[str, Any]] = {
    "cfcfrms_sop.pdf": {
        "title": "CFCFRMS Standard Operating Procedure",
        "policy_domain": "ONLINE_FRAUD_UPI",
        "department_code": "ONLINE_FRAUD",
        "issuing_authority": "I4C / Ministry of Home Affairs (MHA)",
        "publication_date": None,
        "effective_date": None,
        "version": "v1.0.0-source",
        "jurisdiction": "India (National)",
        "cfcfrsm_safeguard": True,
    },
    "commercial_banks_responsible_business_conduct-third_ammendment.pdf": {
        "title": "RBI Commercial Banks Responsible Business Conduct — Third Amendment Directions",
        "policy_domain": "BANKING_CONDUCT_UNAUTH_TXN",
        "department_code": "ONLINE_FRAUD",
        "issuing_authority": "Reserve Bank of India (RBI)",
        "publication_date": "2026-01-01",
        "effective_date": "2027-01-01",
        "version": "third-amendment-eff-2027-01-01",
        "jurisdiction": "India (National)",
        "note": "Future-effective amendment: MUST NOT be applied before 1 January 2027.",
    },
    "rbi_limited_liability_policy.pdf": {
        "title": "RBI Limited Liability of Customers in Unauthorised Electronic Banking Transactions",
        "policy_domain": "BANKING_CONDUCT_UNAUTH_TXN",
        "department_code": "ONLINE_FRAUD",
        "issuing_authority": "Reserve Bank of India (RBI)",
        "publication_date": "2017-07-06",
        "effective_date": "2017-07-06",
        "version": "rbi-2017-07-06",
        "jurisdiction": "India (National)",
    },
    "rbi_customerprotection_unauthelectronicbanking_2017.html": {
        "title": "RBI Customer Protection — Limiting Liability in Unauthorised Electronic Banking Transactions (2017)",
        "policy_domain": "BANKING_CONDUCT_UNAUTH_TXN",
        "department_code": "ONLINE_FRAUD",
        "issuing_authority": "Reserve Bank of India (RBI)",
        "publication_date": "2017-07-06",
        "effective_date": "2017-07-06",
        "version": "rbi-2017-html",
        "jurisdiction": "India (National)",
    },
    "sanchar saathi ceir mobile user manual.pdf": {
        "title": "Sanchar Saathi CEIR Mobile User Manual",
        "policy_domain": "MOBILE_THEFT_CEIR",
        "department_code": "CYBERCRIME",
        "issuing_authority": "Department of Telecommunications (DoT)",
        "publication_date": None,
        "effective_date": None,
        "version": "v1.0.0-source",
        "jurisdiction": "India (National)",
    },
    "sop_missing_child.pdf": {
        "title": "SOP for Tracing Missing Children",
        "policy_domain": "MISSING_CHILDREN_PROTECTION",
        "department_code": "CHILD_SAFETY",
        "issuing_authority": "Ministry of Women and Child Development (MWCD) / NCPCR",
        "publication_date": None,
        "effective_date": None,
        "version": "v1.0.0-source",
        "jurisdiction": "India (National)",
    },
    "sop_ch_vatsalya.pdf": {
        "title": "Mission Vatsalya / Child Helpline (1098) SOP",
        "policy_domain": "CHILD_HELPLINE_WELFARE",
        "department_code": "CHILD_SAFETY",
        "issuing_authority": "Ministry of Women and Child Development (MWCD)",
        "publication_date": None,
        "effective_date": None,
        "version": "v1.0.0-source",
        "jurisdiction": "India (National)",
    },
    "sop-for-enforcement-of-the-child-and-adolescent-labour-prohibition-and-regulation-act-1986.pdf": {
        "title": "SOP for Enforcement of Child and Adolescent Labour (Prohibition and Regulation) Act, 1986",
        "policy_domain": "CHILD_LABOUR",
        "department_code": "CHILD_SAFETY",
        "issuing_authority": "Ministry of Labour and Employment (MoLE)",
        "publication_date": None,
        "effective_date": None,
        "version": "v1.0.0-source",
        "jurisdiction": "India (National)",
    },
    "sop of audio video recording of scene of crime_pdf.pdf": {
        "title": "SOP for Audio-Visual Recording of Scene of Crime",
        "policy_domain": "EVIDENCE_CRIME_SCENE",
        "department_code": "CYBERCRIME",
        "issuing_authority": "BPR&D / Law Enforcement",
        "publication_date": None,
        "effective_date": None,
        "version": "v1.0.0-source",
        "jurisdiction": "India (National)",
    },
    "faq_elderline.pdf": {
        "title": "Elderline (14567) Frequently Asked Questions",
        "policy_domain": "SENIOR_CITIZEN_PROTECTION",
        "department_code": "SENIOR_CITIZEN",
        "issuing_authority": "Ministry of Social Justice and Empowerment (MoSJE)",
        "publication_date": None,
        "effective_date": None,
        "version": "v1.0.0-source",
        "jurisdiction": "India (National)",
    },
    "the-maintenance-and-welfare-of-parents-and-senior-citizens-act-2007.pdf": {
        "title": "The Maintenance and Welfare of Parents and Senior Citizens Act, 2007",
        "policy_domain": "SENIOR_CITIZEN_PROTECTION",
        "department_code": "SENIOR_CITIZEN",
        "issuing_authority": "Parliament of India / MoSJE",
        "publication_date": "2007-12-29",
        "effective_date": None,
        "version": "act-2007",
        "jurisdiction": "India (National)",
    },
    "standingorderyear19jul2019.pdf": {
        "title": "Maharashtra Police Standing Order 03/2019",
        "policy_domain": "COMMUNITY_POLICING",
        "department_code": "SENIOR_CITIZEN",
        "issuing_authority": "Maharashtra State Police",
        "publication_date": "2019-07-19",
        "effective_date": "2019-07-19",
        "version": "so-03-2019",
        "jurisdiction": "Maharashtra (State-Specific)",
    },
    "meity ncii 24-hour takedown sop.pdf": {
        "title": "MeitY NCII 24-Hour Takedown Standard Operating Procedure",
        "policy_domain": "NCII_CYBER_SAFETY",
        "department_code": "WOMEN_SAFETY",
        "issuing_authority": "Ministry of Electronics and Information Technology (MeitY)",
        "publication_date": None,
        "effective_date": None,
        "version": "v1.0.0-source",
        "jurisdiction": "India (National)",
    },
    "meity_dpdp_act_2023.pdf": {
        "title": "Digital Personal Data Protection Act, 2023",
        "policy_domain": "DATA_PRIVACY_DPDP",
        "department_code": "CYBERCRIME",
        "issuing_authority": "Parliament of India / MeitY",
        "publication_date": "2023-08-11",
        "effective_date": None,
        "version": "act-2023",
        "jurisdiction": "India (National)",
    },
    "meity_dpdp_rules_2025_gazette.pdf": {
        "title": "Digital Personal Data Protection Rules, 2025 (Gazette)",
        "policy_domain": "DATA_PRIVACY_DPDP",
        "department_code": "CYBERCRIME",
        "issuing_authority": "Ministry of Electronics and Information Technology (MeitY)",
        "publication_date": "2025",
        "effective_date": None,
        "version": "rules-2025",
        "jurisdiction": "India (National)",
    },
    "meity_it_intermediary_rules_amendment_2026.pdf": {
        "title": "MeitY IT Intermediary Rules Amendment, 2026",
        "policy_domain": "IT_INTERMEDIARY_RULES",
        "department_code": "WOMEN_SAFETY",
        "issuing_authority": "Ministry of Electronics and Information Technology (MeitY)",
        "publication_date": "2026",
        "effective_date": None,
        "version": "amendment-2026",
        "jurisdiction": "India (National)",
    },
    "rbi_integratedombudsmanscheme_2026.pdf": {
        "title": "RBI Integrated Ombudsman Scheme, 2026",
        "policy_domain": "BANKING_OMBUDSMAN",
        "department_code": "ONLINE_FRAUD",
        "issuing_authority": "Reserve Bank of India (RBI)",
        "publication_date": "2026",
        "effective_date": None,
        "version": "ios-2026",
        "jurisdiction": "India (National)",
    },
    "rbi_integratedombudsmanscheme_2026_faqs.pdf": {
        "title": "RBI Integrated Ombudsman Scheme, 2026 — FAQs",
        "policy_domain": "BANKING_OMBUDSMAN",
        "department_code": "ONLINE_FRAUD",
        "issuing_authority": "Reserve Bank of India (RBI)",
        "publication_date": "2026",
        "effective_date": None,
        "version": "ios-2026-faqs",
        "jurisdiction": "India (National)",
    },
    "certin_directions_70b.html": {
        "title": "CERT-In Directions under Section 70B(6) of IT Act",
        "policy_domain": "CYBER_INCIDENT_CERTIN",
        "department_code": "CYBERCRIME",
        "issuing_authority": "CERT-In / MeitY",
        "publication_date": "2022-04-28",
        "effective_date": "2022-06-27",
        "version": "certin-70b-2022",
        "jurisdiction": "India (National)",
    },
}


def infer_document_metadata(
    filename: str,
    *,
    fallback_title: str | None = None,
    fallback_department: str | None = None,
    fallback_version: str | None = None,
) -> dict[str, Any]:
    """Deterministically resolve issuing authority, domain, dates, and jurisdiction."""
    key = (filename or "").strip().lower()
    if key in _KNOWN_DOCUMENT_CATALOG:
        return dict(_KNOWN_DOCUMENT_CATALOG[key])

    dept = (fallback_department or "GENERAL").strip().upper()
    domain_map = {
        "ONLINE_FRAUD": "ONLINE_FRAUD_UPI",
        "CYBERCRIME": "CYBERCRIME_GENERAL",
        "WOMEN_SAFETY": "NCII_CYBER_SAFETY",
        "CHILD_SAFETY": "CHILD_PROTECTION_GENERAL",
        "SENIOR_CITIZEN": "SENIOR_CITIZEN_PROTECTION",
    }
    return {
        "title": (fallback_title or Path(filename).stem).strip(),
        "policy_domain": domain_map.get(dept, dept),
        "department_code": dept,
        "issuing_authority": "Unspecified Departmental Source",
        "publication_date": None,
        "effective_date": None,
        "version": (fallback_version or "v1.0.0").strip(),
        "jurisdiction": "Unspecified",
    }


def _compute_effective_status(effective_date: str | None, today: date | None = None) -> str:
    if not effective_date:
        return "DATE_UNSPECIFIED"
    ref = today or date.today()
    try:
        eff = date.fromisoformat(effective_date.strip()[:10])
        return "FUTURE_EFFECTIVE" if eff > ref else "CURRENT"
    except ValueError:
        return "DATE_UNSPECIFIED"


def classify_policy_provision(paragraph: str) -> str:
    """Classify extracted paragraph as CRITICAL_PROVISION or PROCEDURAL_GUIDANCE."""
    if _CRITICAL_RULE_RE.search(paragraph or ""):
        return "CRITICAL_PROVISION"
    return "PROCEDURAL_GUIDANCE"


def build_candidate_rego_snippet(
    *,
    rule_id: str,
    department_code: str,
    provision: str,
    effective_date: str | None = None,
    is_cfcfrms: bool = False,
) -> str:
    """Generate a traceable, unactivated Rego v1 candidate stub for human review."""
    dept = re.sub(r"[^A-Z0-9_]", "_", department_code.strip().upper()) or "GENERAL"
    safe_comment = " ".join((provision or "").split())[:220]
    safe_rid = rule_id.lower().replace("-", "_")
    eff_status = _compute_effective_status(effective_date)
    extra_lines: list[str] = []
    if eff_status == "FUTURE_EFFECTIVE" and effective_date:
        extra_lines.append(f'    input.evaluation_date >= "{effective_date[:10]}"')
    if is_cfcfrms and _CFCFRMS_RESTRICTED_RE.search(provision or ""):
        extra_lines.append("    input.institutional_approval_granted == true")
        extra_lines.append("    input.ai_classification_only != true")
    extra_block = ("\n".join(extra_lines) + "\n") if extra_lines else ""
    return (
        "package cipher.policy_candidates\n"
        f"# Rule ID: {rule_id}\n"
        f"# Department: {dept}\n"
        f"# Effective Date: {effective_date or 'UNSPECIFIED'} ({eff_status})\n"
        f"# Source Provision: {safe_comment}\n"
        "# STATUS: PENDING_APPROVAL — MUST BE REVIEWED BEFORE ACTIVATION\n\n"
        f"requires_review_for_{safe_rid} if {{\n"
        f'    input.department_code == "{dept}"\n'
        "    input.rule_activated == true\n"
        f"{extra_block}"
        "}\n"
    )


def validate_rego_strict(rego_source: str) -> tuple[bool, str]:
    """Validate candidate Rego syntax with `opa check --strict`."""
    opa_bin = Path(__file__).resolve().parent / ".bin" / "opa.exe"
    if not opa_bin.is_file():
        return False, "OPA binary not available for strict validation."
    with tempfile.NamedTemporaryFile(mode="w", suffix=".rego", encoding="utf-8", delete=False) as tf:
        tf.write(rego_source)
        tmp_path = Path(tf.name)
    try:
        proc = subprocess.run(
            [str(opa_bin), "check", "--strict", str(tmp_path)],
            capture_output=True,
            text=True,
            timeout=10,
        )
        if proc.returncode == 0:
            return True, "opa check --strict passed"
        err = (proc.stderr or proc.stdout or "validation failed").strip()[:400]
        return False, err
    finally:
        tmp_path.unlink(missing_ok=True)


def _strip_html_to_text(raw_html: str) -> str:
    cleaned = re.sub(r"(?is)<(script|style).*?>.*?</\1>", " ", raw_html)
    cleaned = re.sub(r"(?i)<br\s*/?>|</p>|</div>|</li>|</h[1-6]>", "\n\n", cleaned)
    cleaned = re.sub(r"(?s)<[^>]+>", " ", cleaned)
    cleaned = html.unescape(cleaned)
    cleaned = re.sub(r"[ \t]+", " ", cleaned)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    return cleaned.strip()


def extract_document_pages_with_ocr(
    raw_bytes: bytes,
    filename: str,
) -> dict[str, Any]:
    """Extract per-page text deterministically with PyMuPDF + honest OCR fallback.

    Returns dict with keys:
      status: 'EXTRACTED' | 'FAILED' | 'UNSUPPORTED' | 'EMPTY' | 'ENCRYPTED'
      pages: list[dict] -> {page_number, text, ocr_used, extraction_method}
      ocr_pages_count: int
      ocr_required_pages_count: int
      warnings: list[str]
      metadata: dict[str, Any]
    """
    if not raw_bytes:
        return {
            "status": "EMPTY",
            "pages": [],
            "ocr_pages_count": 0,
            "ocr_required_pages_count": 0,
            "warnings": ["File is empty (0 bytes)."],
            "metadata": {},
        }

    fname_low = (filename or "").strip().lower()
    if fname_low.endswith((".txt", ".md")):
        txt = raw_bytes.decode("utf-8", errors="replace").strip()
        return {
            "status": "EXTRACTED" if txt else "EMPTY",
            "pages": [{"page_number": 1, "text": txt, "ocr_used": False, "extraction_method": "plain_text"}] if txt else [],
            "ocr_pages_count": 0,
            "ocr_required_pages_count": 0,
            "warnings": [] if txt else ["Text file contained no readable content."],
            "metadata": {"format": "text"},
        }

    if fname_low.endswith((".html", ".htm")):
        txt = _strip_html_to_text(raw_bytes.decode("utf-8", errors="replace"))
        return {
            "status": "EXTRACTED" if txt else "EMPTY",
            "pages": [{"page_number": 1, "text": txt, "ocr_used": False, "extraction_method": "html_strip"}] if txt else [],
            "ocr_pages_count": 0,
            "ocr_required_pages_count": 0,
            "warnings": [] if txt else ["HTML file contained no readable text."],
            "metadata": {"format": "html"},
        }

    if not (fname_low.endswith(".pdf") or raw_bytes.lstrip().startswith(b"%PDF-")):
        return {
            "status": "UNSUPPORTED",
            "pages": [],
            "ocr_pages_count": 0,
            "ocr_required_pages_count": 0,
            "warnings": [f"Unsupported file format: {filename}"],
            "metadata": {},
        }

    import pymupdf as fitz

    tesseract_available = shutil.which("tesseract") is not None
    warnings: list[str] = []
    pages: list[dict[str, Any]] = []
    ocr_pages = 0
    ocr_required = 0
    try:
        doc = fitz.open(stream=raw_bytes, filetype="pdf")
    except Exception as exc:
        return {
            "status": "FAILED",
            "pages": [],
            "ocr_pages_count": 0,
            "ocr_required_pages_count": 0,
            "warnings": [f"Corrupt or unreadable PDF: {type(exc).__name__}: {str(exc)[:200]}"],
            "metadata": {},
        }

    try:
        if getattr(doc, "is_encrypted", False):
            return {
                "status": "ENCRYPTED",
                "pages": [],
                "ocr_pages_count": 0,
                "ocr_required_pages_count": 0,
                "warnings": ["PDF is encrypted/password-protected and cannot be extracted without authorized decryption."],
                "metadata": {"encrypted": True, "page_count": len(doc)},
            }

        pdf_meta = dict(doc.metadata or {})
        total_pages = len(doc)
        for i, page in enumerate(doc):
            pno = i + 1
            try:
                page_text = (page.get_text("text") or "").strip()
            except Exception as exc:
                warnings.append(f"Page {pno}: extraction error ({type(exc).__name__})")
                page_text = ""

            if len(page_text) >= 40:
                pages.append(
                    {
                        "page_number": pno,
                        "text": page_text,
                        "ocr_used": False,
                        "extraction_method": "pymupdf",
                    }
                )
            else:
                ocr_required += 1
                if tesseract_available:
                    try:
                        import io
                        import pytesseract
                        from PIL import Image

                        pix = page.get_pixmap(dpi=180)
                        img = Image.open(io.BytesIO(pix.tobytes("png")))
                        ocr_txt = (pytesseract.image_to_string(img) or "").strip()
                        if ocr_txt:
                            ocr_pages += 1
                            pages.append(
                                {
                                    "page_number": pno,
                                    "text": ocr_txt,
                                    "ocr_used": True,
                                    "extraction_method": "ocr_tesseract",
                                }
                            )
                            continue
                    except Exception as ocr_exc:
                        warnings.append(f"Page {pno}: OCR failed ({type(ocr_exc).__name__})")
                if page_text:
                    pages.append(
                        {
                            "page_number": pno,
                            "text": page_text,
                            "ocr_used": False,
                            "extraction_method": "pymupdf_sparse",
                        }
                    )

        if ocr_required > 0 and not tesseract_available:
            warnings.append(
                f"{ocr_required} page(s) have insufficient extractable text (<40 chars); tesseract OCR binary is unavailable."
            )
        if not pages:
            return {
                "status": "EMPTY",
                "pages": [],
                "ocr_pages_count": ocr_pages,
                "ocr_required_pages_count": ocr_required,
                "warnings": warnings or ["PDF contained no extractable text."],
                "metadata": {"format": "pdf", "page_count": total_pages, "pdf_title": pdf_meta.get("title")},
            }
        return {
            "status": "EXTRACTED",
            "pages": pages,
            "ocr_pages_count": ocr_pages,
            "ocr_required_pages_count": ocr_required,
            "warnings": warnings,
            "metadata": {
                "format": "pdf",
                "page_count": total_pages,
                "pdf_title": pdf_meta.get("title"),
                "pdf_author": pdf_meta.get("author"),
                "tesseract_available": tesseract_available,
            },
        }
    finally:
        doc.close()


def split_pages_into_chunks(
    pages: list[tuple[int, str] | dict[str, Any]],
    max_chars: int = 900,
) -> list[dict[str, Any]]:
    """Split pages into traceable chunks preserving section headings, page numbers, and OCR provenance."""
    chunks: list[dict[str, Any]] = []
    idx = 0
    for entry in pages:
        if isinstance(entry, dict):
            page_no = int(entry.get("page_number", 1))
            raw_text = str(entry.get("text") or "")
            ocr_used = bool(entry.get("ocr_used", False))
            method = str(entry.get("extraction_method") or "pymupdf")
        else:
            page_no, raw_text = int(entry[0]), str(entry[1] or "")
            ocr_used = False
            method = "pymupdf"

        current_heading: str | None = None
        paragraphs = [p.strip() for p in re.split(r"\n\s*\n+", raw_text) if len(p.strip()) >= 25]
        for para in paragraphs:
            first_line = para.splitlines()[0].strip() if para.splitlines() else ""
            if _SECTION_HEADING_RE.match(first_line):
                current_heading = first_line[:250]
            text_piece = para[:max_chars]
            chunks.append(
                {
                    "page_number": page_no,
                    "chunk_index": idx,
                    "chunk_kind": classify_policy_provision(text_piece),
                    "section_heading": current_heading,
                    "ocr_used": ocr_used,
                    "extraction_method": method,
                    "content": text_piece,
                }
            )
            idx += 1
    return chunks


def _build_candidate_metadata(
    *,
    provision: str,
    meta: dict[str, Any],
    section_heading: str | None,
) -> dict[str, Any]:
    dept = str(meta.get("department_code") or "GENERAL").upper()
    domain = str(meta.get("policy_domain") or dept).upper()
    eff_date = meta.get("effective_date")
    eff_status = _compute_effective_status(eff_date)
    is_cfcfrms = bool(meta.get("cfcfrsm_safeguard"))
    restricted_cfcfrms = is_cfcfrms and bool(_CFCFRMS_RESTRICTED_RE.search(provision or ""))

    req_inputs = ["department_code", "rule_activated"]
    if eff_status == "FUTURE_EFFECTIVE":
        req_inputs.append("evaluation_date")
    if restricted_cfcfrms:
        req_inputs.extend(["institutional_approval_granted", "ai_classification_only", "workflow_stage"])

    pos_tests: list[dict[str, Any]] = [
        {
            "name": "matches_department_and_activated",
            "input": {
                "department_code": dept,
                "rule_activated": True,
                **({"evaluation_date": eff_date} if eff_status == "FUTURE_EFFECTIVE" and eff_date else {}),
                **({"institutional_approval_granted": True, "ai_classification_only": False} if restricted_cfcfrms else {}),
            },
            "expected": True,
        }
    ]
    neg_tests: list[dict[str, Any]] = [
        {
            "name": "unrelated_department_no_match",
            "input": {"department_code": "__UNRELATED__", "rule_activated": True},
            "expected": False,
        }
    ]
    if eff_status == "FUTURE_EFFECTIVE":
        neg_tests.append(
            {
                "name": "before_effective_date_blocked",
                "input": {"department_code": dept, "rule_activated": True, "evaluation_date": "2026-12-23"},
                "expected": False,
            }
        )
    if restricted_cfcfrms:
        neg_tests.append(
            {
                "name": "ai_classification_alone_blocked",
                "input": {"department_code": dept, "rule_activated": True, "ai_classification_only": True, "institutional_approval_granted": False},
                "expected": False,
            }
        )

    ambiguity_parts: list[str] = []
    if eff_status == "DATE_UNSPECIFIED":
        ambiguity_parts.append("Effective date not explicitly established in verified metadata.")
    if eff_status == "FUTURE_EFFECTIVE":
        ambiguity_parts.append(f"Future-effective provision: must not apply before {eff_date}.")
    if restricted_cfcfrms:
        ambiguity_parts.append(
            "CFCFRMS safeguard: AI classification cannot authorize freeze, hold, seizure, restoration, or police orders. "
            "Preserve stages: complaint_intake -> police_verification -> bank_action -> investigation -> interim_custody -> restoration."
        )
    if meta.get("jurisdiction") and "State" in str(meta["jurisdiction"]):
        ambiguity_parts.append(f"Jurisdiction-limited source: {meta['jurisdiction']}.")

    return {
        "applicability": f"Domain={domain} | Department={dept} | Jurisdiction={meta.get('jurisdiction', 'Unspecified')}",
        "section_ref": section_heading or "Unspecified section",
        "required_inputs": req_inputs,
        "positive_tests": pos_tests,
        "negative_tests": neg_tests,
        "ambiguity_notes": " ".join(ambiguity_parts) or None,
        "clarification_required": bool(ambiguity_parts),
        "effective_status": eff_status,
        "is_cfcfrms": is_cfcfrms,
    }


async def ingest_policy_document_pages(
    session: AsyncSession,
    *,
    title: str,
    department_code: str,
    source_filename: str,
    raw_bytes: bytes,
    pages: list[tuple[int, str] | dict[str, Any]],
    uploaded_by: str,
    version: str = "v1.0.0",
    issuing_authority: str | None = None,
    publication_date: str | None = None,
    effective_date: str | None = None,
    policy_domain: str | None = None,
    source_path: str | None = None,
    ocr_pages_count: int = 0,
    ocr_required_pages_count: int = 0,
    extraction_warnings: list[str] | None = None,
    extraction_metadata: dict[str, Any] | None = None,
    max_candidates_per_doc: int = 40,
) -> dict[str, Any]:
    """Idempotently persist policy doc, advisory chunks (RAG), and PENDING_APPROVAL candidate OPA rules."""
    sha = hashlib.sha256(raw_bytes).hexdigest()
    ver = version.strip()[:32]

    # Idempotency check by (content_sha256, version)
    existing = (
        await session.execute(
            text(
                "SELECT document_id, title, policy_domain, chunk_count, candidate_rule_count "
                "FROM public.policy_documents WHERE content_sha256 = :sha AND version = :ver LIMIT 1"
            ),
            {"sha": sha, "ver": ver},
        )
    ).mappings().first()
    if existing:
        return {
            "status": "SKIPPED_DUPLICATE",
            "document_id": str(existing["document_id"]),
            "title": str(existing["title"]),
            "policy_domain": existing["policy_domain"],
            "version": ver,
            "content_sha256": sha,
            "chunk_count": int(existing["chunk_count"] or 0),
            "candidate_rules_created": 0,
            "skipped_duplicate": True,
        }

    meta = infer_document_metadata(
        source_filename,
        fallback_title=title,
        fallback_department=department_code,
        fallback_version=ver,
    )
    eff_title = title.strip()[:256] or meta["title"]
    eff_dept = (department_code or meta["department_code"]).strip().upper()[:64]
    eff_domain = (policy_domain or meta["policy_domain"]).strip().upper()[:64]
    eff_auth = (issuing_authority or meta["issuing_authority"])[:256]
    eff_pub_date = publication_date if publication_date is not None else meta.get("publication_date")
    eff_eff_date = effective_date if effective_date is not None else meta.get("effective_date")

    doc_id = f"pdoc-{uuid.uuid4().hex[:12]}"
    now_utc = datetime.now(timezone.utc)
    chunks = split_pages_into_chunks(pages)
    guidance_count = 0
    candidate_rules_created = 0

    await session.execute(
        text(
            """
            INSERT INTO public.policy_documents (
                document_id, title, department_code, source_filename,
                content_sha256, version, page_count, status, uploaded_by,
                issuing_authority, publication_date, effective_date,
                policy_domain, source_path, ocr_pages_count,
                ocr_required_pages_count, extraction_warnings_json,
                extraction_metadata_json, chunk_count, candidate_rule_count,
                created_at
            ) VALUES (
                :did, :title, :dept, :fname, :sha, :ver, :pcnt, 'INDEXED', :by,
                :auth, :pub, :eff, :dom, :spath, :ocrp, :ocrr,
                CAST(:warn AS jsonb), CAST(:meta AS jsonb), 0, 0, :now
            )
            """
        ),
        {
            "did": doc_id,
            "title": eff_title,
            "dept": eff_dept,
            "fname": source_filename.strip()[:256],
            "sha": sha,
            "ver": ver,
            "pcnt": len(pages),
            "by": uploaded_by[:256],
            "auth": eff_auth,
            "pub": eff_pub_date,
            "eff": eff_eff_date,
            "dom": eff_domain,
            "spath": source_path,
            "ocrp": int(ocr_pages_count),
            "ocrr": int(ocr_required_pages_count),
            "warn": json.dumps(list(extraction_warnings or [])),
            "meta": json.dumps(dict(extraction_metadata or {})),
            "now": now_utc,
        },
    )

    for ch in chunks:
        chunk_id = f"pchk-{uuid.uuid4().hex[:12]}"
        await session.execute(
            text(
                """
                INSERT INTO public.policy_document_chunks (
                    chunk_id, document_id, page_number, chunk_index, chunk_kind,
                    section_heading, ocr_used, extraction_method, content, created_at
                ) VALUES (
                    :cid, :did, :pg, :idx, :kind, :sec, :ocr, :meth, :content, :now
                )
                """
            ),
            {
                "cid": chunk_id,
                "did": doc_id,
                "pg": ch["page_number"],
                "idx": ch["chunk_index"],
                "kind": ch["chunk_kind"],
                "sec": ch["section_heading"],
                "ocr": bool(ch["ocr_used"]),
                "meth": ch["extraction_method"],
                "content": ch["content"],
                "now": now_utc,
            },
        )
        if ch["chunk_kind"] == "CRITICAL_PROVISION" and candidate_rules_created < max_candidates_per_doc:
            rule_id = f"prul-{uuid.uuid4().hex[:10]}"
            cmeta = _build_candidate_metadata(
                provision=ch["content"],
                meta={
                    **meta,
                    "department_code": eff_dept,
                    "policy_domain": eff_domain,
                    "effective_date": eff_eff_date,
                },
                section_heading=ch["section_heading"],
            )
            rego = build_candidate_rego_snippet(
                rule_id=rule_id,
                department_code=eff_dept,
                provision=ch["content"],
                effective_date=eff_eff_date,
                is_cfcfrms=cmeta["is_cfcfrms"],
            )
            await session.execute(
                text(
                    """
                    INSERT INTO public.policy_candidate_rules (
                        rule_id, document_id, page_number, source_provision,
                        rule_summary, rego_snippet, policy_version, approval_status,
                        issuing_authority, policy_domain, effective_date, publication_date,
                        section_ref, applicability, required_inputs_json,
                        positive_tests_json, negative_tests_json, ambiguity_notes,
                        clarification_required, effective_status, conflict_flag, created_at
                    ) VALUES (
                        :rid, :did, :pg, :prov, :sum, :rego, :ver, 'PENDING_APPROVAL',
                        :auth, :dom, :eff, :pub, :sec, :app, CAST(:rin AS jsonb),
                        CAST(:pt AS jsonb), CAST(:nt AS jsonb), :amb, :clar, :estat, FALSE, :now
                    )
                    """
                ),
                {
                    "rid": rule_id,
                    "did": doc_id,
                    "pg": ch["page_number"],
                    "prov": ch["content"],
                    "sum": ch["content"][:220],
                    "rego": rego,
                    "ver": ver,
                    "auth": eff_auth,
                    "dom": eff_domain,
                    "eff": eff_eff_date,
                    "pub": eff_pub_date,
                    "sec": cmeta["section_ref"],
                    "app": cmeta["applicability"],
                    "rin": json.dumps(cmeta["required_inputs"]),
                    "pt": json.dumps(cmeta["positive_tests"]),
                    "nt": json.dumps(cmeta["negative_tests"]),
                    "amb": cmeta["ambiguity_notes"],
                    "clar": bool(cmeta["clarification_required"]),
                    "estat": cmeta["effective_status"],
                    "now": now_utc,
                },
            )
            candidate_rules_created += 1
        else:
            guidance_count += 1

    await session.execute(
        text(
            "UPDATE public.policy_documents SET chunk_count = :cc, candidate_rule_count = :rc WHERE document_id = :did"
        ),
        {"cc": len(chunks), "rc": candidate_rules_created, "did": doc_id},
    )
    await session.commit()
    return {
        "status": "INGESTED",
        "document_id": doc_id,
        "title": eff_title,
        "department_code": eff_dept,
        "policy_domain": eff_domain,
        "issuing_authority": eff_auth,
        "publication_date": eff_pub_date,
        "effective_date": eff_eff_date,
        "version": ver,
        "content_sha256": sha,
        "page_count": len(pages),
        "chunk_count": len(chunks),
        "guidance_chunks_indexed": guidance_count,
        "candidate_rules_created": candidate_rules_created,
        "candidate_rules_status": "PENDING_APPROVAL",
        "ocr_pages_count": ocr_pages_count,
        "ocr_required_pages_count": ocr_required_pages_count,
        "warnings": list(extraction_warnings or []),
        "skipped_duplicate": False,
    }


async def detect_policy_conflicts(session: AsyncSession) -> list[dict[str, Any]]:
    """Detect cross-document overlaps, future-effective differences, and unverified supersessions."""
    rows = (
        await session.execute(
            text(
                """
                SELECT document_id, title, source_filename, policy_domain,
                       issuing_authority, publication_date, effective_date, version
                FROM public.policy_documents
                WHERE status = 'INDEXED'
                ORDER BY created_at ASC
                """
            )
        )
    ).mappings().all()

    by_fname = {str(r["source_filename"]).strip().lower(): dict(r) for r in rows}
    pairs: list[tuple[str, str, str, str, str]] = [
        (
            "rbi_limited_liability_policy.pdf",
            "commercial_banks_responsible_business_conduct-third_ammendment.pdf",
            "DIFFERENT_EFFECTIVE_DATE",
            "HIGH",
            "RBI Third Amendment Directions (effective 2027-01-01) overlap with existing 2017 Limited Liability Policy. "
            "Future-effective provisions MUST NOT be applied before 1 January 2027. Possible supersession is UNVERIFIED.",
        ),
        (
            "rbi_customerprotection_unauthelectronicbanking_2017.html",
            "commercial_banks_responsible_business_conduct-third_ammendment.pdf",
            "POSSIBLE_SUPERSESSION_UNVERIFIED",
            "HIGH",
            "Existing 2017 RBI Customer Protection circular may be amended/superseded by the Third Amendment Directions "
            "starting 2027-01-01; departmental legal verification required.",
        ),
        (
            "meity_dpdp_act_2023.pdf",
            "meity_dpdp_rules_2025_gazette.pdf",
            "AMENDMENT_OVERLAP",
            "MEDIUM",
            "DPDP Rules 2025 implement provisions of the DPDP Act 2023. Preserve both sources when interpreting obligations.",
        ),
        (
            "rbi_integratedombudsmanscheme_2026.pdf",
            "rbi_integratedombudsmanscheme_2026_faqs.pdf",
            "AMENDMENT_OVERLAP",
            "LOW",
            "FAQs explain the binding RBI Integrated Ombudsman Scheme 2026 and must be treated as advisory only.",
        ),
        (
            "the-maintenance-and-welfare-of-parents-and-senior-citizens-act-2007.pdf",
            "standingorderyear19jul2019.pdf",
            "JURISDICTION_LIMITATION",
            "MEDIUM",
            "Maharashtra Police Standing Order 03/2019 is state-specific and does not override the national Senior Citizens Act, 2007.",
        ),
        (
            "meity ncii 24-hour takedown sop.pdf",
            "meity_it_intermediary_rules_amendment_2026.pdf",
            "AMENDMENT_OVERLAP",
            "MEDIUM",
            "MeitY NCII 24-hour takedown SOP interacts with IT Intermediary Rules Amendment 2026; verify aligned timelines.",
        ),
    ]

    created: list[dict[str, Any]] = []
    now_utc = datetime.now(timezone.utc)
    for fa, fb, ctype, sev, desc in pairs:
        da = by_fname.get(fa)
        db = by_fname.get(fb)
        if not da or not db:
            continue
        raw_key = f"{da['document_id']}|{db['document_id']}|{ctype}"
        cid = f"pconf-{hashlib.sha256(raw_key.encode()).hexdigest()[:12]}"
        await session.execute(
            text(
                """
                INSERT INTO public.policy_document_conflicts (
                    conflict_id, document_id_a, document_id_b, conflict_type,
                    severity, description, source_excerpt_a, source_excerpt_b,
                    resolution_status, created_at
                ) VALUES (
                    :cid, :da, :db, :ctype, :sev, :desc, :ea, :eb, 'UNRESOLVED', :now
                )
                ON CONFLICT (document_id_a, document_id_b, conflict_type) DO NOTHING
                """
            ),
            {
                "cid": cid,
                "da": da["document_id"],
                "db": db["document_id"],
                "ctype": ctype,
                "sev": sev,
                "desc": desc,
                "ea": f"{da['title']} (eff: {da['effective_date'] or 'unspecified'})",
                "eb": f"{db['title']} (eff: {db['effective_date'] or 'unspecified'})",
                "now": now_utc,
            },
        )
        # Mark candidate rules from conflicted docs with conflict_flag = TRUE
        await session.execute(
            text(
                "UPDATE public.policy_candidate_rules SET conflict_flag = TRUE "
                "WHERE document_id IN (:da, :db)"
            ),
            {"da": da["document_id"], "db": db["document_id"]},
        )
        created.append(
            {
                "conflict_id": cid,
                "conflict_type": ctype,
                "severity": sev,
                "document_a": da["title"],
                "document_b": db["title"],
                "resolution_status": "UNRESOLVED",
            }
        )
    await session.commit()
    return created


async def run_policy_batch_ingestion(
    session: AsyncSession,
    *,
    directories: list[Path] | None = None,
    uploaded_by: str = "app_admin@local",
) -> dict[str, Any]:
    """Resumable, idempotent batch ingestion across configured policy directories."""
    repo_root = Path(__file__).resolve().parents[2]
    dirs = directories or [
        repo_root / "Data" / "Data" / "real_world" / "v1" / "sops",
        repo_root / "docs" / "reference_policies" / "india" / "source_documents",
    ]

    discovered: list[Path] = []
    for d in dirs:
        if d.is_dir():
            for p in sorted(d.rglob("*")):
                if p.is_file() and p.suffix.lower() in {".pdf", ".html", ".htm", ".txt", ".md"}:
                    discovered.append(p)

    results: list[dict[str, Any]] = []
    ingested = 0
    skipped = 0
    failed = 0
    ocr_req_total = 0
    ocr_proc_total = 0
    chunks_total = 0
    candidates_total = 0

    for fp in discovered:
        try:
            raw = fp.read_bytes()
            ext = extract_document_pages_with_ocr(raw, fp.name)
            ocr_req_total += int(ext["ocr_required_pages_count"])
            ocr_proc_total += int(ext["ocr_pages_count"])
            if ext["status"] != "EXTRACTED":
                failed += 1
                results.append(
                    {
                        "filename": fp.name,
                        "source_path": str(fp),
                        "status": ext["status"],
                        "warnings": ext["warnings"],
                        "ocr_required_pages": ext["ocr_required_pages_count"],
                    }
                )
                continue

            meta = infer_document_metadata(fp.name)
            res = await ingest_policy_document_pages(
                session,
                title=meta["title"],
                department_code=meta["department_code"],
                source_filename=fp.name,
                raw_bytes=raw,
                pages=ext["pages"],
                uploaded_by=uploaded_by,
                version=meta["version"],
                issuing_authority=meta["issuing_authority"],
                publication_date=meta.get("publication_date"),
                effective_date=meta.get("effective_date"),
                policy_domain=meta["policy_domain"],
                source_path=str(fp),
                ocr_pages_count=ext["ocr_pages_count"],
                ocr_required_pages_count=ext["ocr_required_pages_count"],
                extraction_warnings=ext["warnings"],
                extraction_metadata={**ext["metadata"], "jurisdiction": meta.get("jurisdiction")},
            )
            if res.get("skipped_duplicate"):
                skipped += 1
            else:
                ingested += 1
                chunks_total += int(res.get("chunk_count") or 0)
                candidates_total += int(res.get("candidate_rules_created") or 0)
            results.append({"filename": fp.name, "source_path": str(fp), **res})
        except Exception as exc:
            failed += 1
            try:
                await session.rollback()
            except Exception:
                pass
            results.append(
                {
                    "filename": fp.name,
                    "source_path": str(fp),
                    "status": "FAILED",
                    "warnings": [f"{type(exc).__name__}: {str(exc)[:240]}"],
                }
            )

    conflicts = await detect_policy_conflicts(session)
    unresolved_cnt = int(
        (
            await session.execute(
                text("SELECT COUNT(*) FROM public.policy_document_conflicts WHERE resolution_status = 'UNRESOLVED'")
            )
        ).scalar()
        or 0
    )
    return {
        "total_discovered": len(discovered),
        "ingested": ingested,
        "skipped_duplicates": skipped,
        "failed": failed,
        "ocr_required_pages": ocr_req_total,
        "ocr_processed_pages": ocr_proc_total,
        "total_chunks_added": chunks_total,
        "total_candidate_rules_added": candidates_total,
        "unresolved_conflicts": unresolved_cnt,
        "conflicts_checked": len(conflicts),
        "results": results,
    }


async def retrieve_policy_guidance(
    session: AsyncSession,
    *,
    query: str,
    department_code: str | None = None,
    policy_domain: str | None = None,
    limit: int = 5,
) -> list[dict[str, Any]]:
    """Retrieve grounded ADVISORY departmental guidance chunks with full provenance.

    Returned items always carry `advisory_only=True` and CANNOT override OPA.
    """
    q_tokens = set(t.lower() for t in _TOKEN_RE.findall(query or ""))
    if not q_tokens:
        return []

    params: dict[str, Any] = {}
    where_parts = ["d.status = 'INDEXED'"]
    if department_code:
        where_parts.append("UPPER(d.department_code) = :dept")
        params["dept"] = department_code.strip().upper()
    if policy_domain:
        where_parts.append("UPPER(d.policy_domain) = :dom")
        params["dom"] = policy_domain.strip().upper()
    where_sql = "WHERE " + " AND ".join(where_parts)

    rows = (
        await session.execute(
            text(
                f"""
                SELECT c.chunk_id, c.document_id, c.page_number, c.chunk_kind,
                       c.section_heading, c.ocr_used, c.extraction_method, c.content,
                       d.title, d.department_code, d.policy_domain, d.issuing_authority,
                       d.source_filename, d.content_sha256, d.version,
                       d.publication_date, d.effective_date
                FROM public.policy_document_chunks c
                JOIN public.policy_documents d ON d.document_id = c.document_id
                {where_sql}
                ORDER BY c.created_at DESC
                LIMIT 2000
                """
            ),
            params,
        )
    ).mappings().all()

    scored: list[tuple[int, dict[str, Any]]] = []
    for r in rows:
        c_tokens = set(t.lower() for t in _TOKEN_RE.findall(str(r["content"] or "")))
        overlap = len(q_tokens & c_tokens)
        if overlap > 0:
            scored.append(
                (
                    overlap,
                    {
                        "chunk_id": str(r["chunk_id"]),
                        "document_id": str(r["document_id"]),
                        "title": str(r["title"]),
                        "department_code": str(r["department_code"]),
                        "policy_domain": r["policy_domain"],
                        "issuing_authority": r["issuing_authority"],
                        "source_filename": str(r["source_filename"]),
                        "content_sha256": str(r["content_sha256"]),
                        "version": str(r["version"]),
                        "publication_date": r["publication_date"],
                        "effective_date": r["effective_date"],
                        "page_number": int(r["page_number"]),
                        "section_heading": r["section_heading"],
                        "chunk_kind": str(r["chunk_kind"]),
                        "ocr_used": bool(r["ocr_used"]),
                        "extraction_method": str(r["extraction_method"]),
                        "content": str(r["content"]),
                        "score": overlap,
                        "advisory_only": True,
                        "binding_authorization": False,
                    },
                )
            )
    scored.sort(key=lambda pair: pair[0], reverse=True)
    return [item for _, item in scored[:limit]]
