#!/usr/bin/env python3
"""Prepare CIPHER's case_memory_corpus.parquet for vector embedding ingestion.

This script creates separate JSONL files with:
  - embedding_text: privacy-screened text to embed
  - metadata: filterable provenance and CIPHER routing fields

It does NOT create embeddings, alter the source Parquet, or claim that
synthetic/crowdsourced records are real historical resolutions.

Sensitive Women Safety records are excluded unless the explicit
--include-restricted-women-safety flag is supplied. Even then, the generated
file remains marked restricted and requires approved access controls.
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any

try:
    import pyarrow.parquet as pq
except ImportError as exc:  # pragma: no cover
    print(
        "ERROR: pyarrow is required. Activate the project's .venv and install it with:\n"
        "  python -m pip install pyarrow",
        file=sys.stderr,
    )
    raise SystemExit(2) from exc


# Conservative, transparent redaction for common direct identifiers.
# This is NOT a complete PII detector; review source data and privacy rules.
EMAIL_RE = re.compile(r"(?i)\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b")
UPI_RE = re.compile(r"(?i)\b[A-Z0-9._-]{2,}@[A-Z]{2,}\b")
URL_RE = re.compile(r"(?i)\b(?:https?://|www\.)[^\s<>\]\[(){}]+")
PHONE_RE = re.compile(r"(?<!\d)(?:\+?91[\s.-]?)?[6-9]\d{9}(?!\d)")
AADHAAR_RE = re.compile(r"(?<!\d)(?:\d[ -]?){11}\d(?!\d)")


def parse_jsonish(value: Any, default: Any) -> Any:
    if value is None:
        return default
    if isinstance(value, (dict, list)):
        return value
    text = str(value).strip()
    if not text:
        return default
    try:
        parsed = json.loads(text)
        return parsed
    except (json.JSONDecodeError, TypeError):
        return default


def as_text(value: Any) -> str:
    if value is None:
        return ""
    return str(value).strip()


def first_nonempty(mapping: dict, keys: list[str]) -> str:
    for key in keys:
        value = mapping.get(key)
        if value is not None and str(value).strip():
            return str(value).strip()
    return ""


def normalize_tokens(value: Any) -> list[str]:
    parsed = parse_jsonish(value, None)
    if isinstance(parsed, list):
        return [str(x).strip() for x in parsed if str(x).strip()]
    if isinstance(parsed, str) and parsed.strip():
        return [parsed.strip()]
    text = as_text(value)
    if not text:
        return []
    return [part.strip() for part in re.split(r"[,;|]", text) if part.strip()]


def redact_embedding_text(text: str) -> tuple[str, list[str]]:
    """Redact common direct identifiers and return redaction labels."""
    redactions: list[str] = []
    out = text

    def sub(pattern: re.Pattern, replacement: str, label: str) -> None:
        nonlocal out
        new_out, count = pattern.subn(replacement, out)
        if count:
            redactions.append(f"{label}:{count}")
            out = new_out

    # UPI handle first so it is not labelled as an ordinary email address.
    sub(UPI_RE, "[UPI_ID]", "upi_id")
    sub(EMAIL_RE, "[EMAIL]", "email")
    sub(URL_RE, "[URL]", "url")
    sub(PHONE_RE, "[PHONE]", "phone")
    sub(AADHAAR_RE, "[GOVERNMENT_ID]", "government_id")
    out = re.sub(r"\s+", " ", out).strip()
    return out, redactions


def get_domain_attributes(row: dict) -> dict:
    value = parse_jsonish(row.get("domain_attributes"), {})
    return value if isinstance(value, dict) else {}


def map_workspace(row: dict, attrs: dict) -> tuple[str, str]:
    """Return (CIPHER workspace, mapping status) without guessing from text."""
    dataset = as_text(row.get("source_dataset")).lower()
    domain = as_text(row.get("domain_id")).upper()
    workspace = as_text(row.get("workspace_id")).upper()
    group = as_text(row.get("group_id")).upper()

    if workspace == "WOMEN_SAFETY" or dataset == "safecity_multilabel":
        return "WOMEN_SAFETY", "MAPPED_FROM_EXPLICIT_WORKSPACE_OR_SOURCE"

    if dataset == "indian_cyber_scam_hinglish":
        label = attrs.get("label")
        # Do not interpret missing/unknown labels as positive fraud examples.
        if str(label).strip() in {"1", "1.0", "true", "True"}:
            return "ONLINE_FRAUD", "MAPPED_POSITIVE_HINGLISH_SCAM_LABEL"
        if str(label).strip() in {"0", "0.0", "false", "False"}:
            return "HINGLISH_BENIGN_NEGATIVE", "SEPARATE_NEGATIVE_EXAMPLE"
        return "UNMAPPED", "HINGLISH_LABEL_MISSING_OR_UNKNOWN"

    if domain == "CYBERCRIME":
        if group == "ONLINE_FINANCIAL_FRAUD":
            return "ONLINE_FRAUD", "MAPPED_FROM_FINANCIAL_FRAUD_GROUP"
        return "CYBERCRIME", "MAPPED_FROM_CYBERCRIME_DOMAIN"

    return "UNMAPPED", "NO_CONFIDENT_DOMAIN_MAPPING"


def get_original_split(attrs: dict) -> str:
    for key in ("original_split", "source_split", "dataset_split"):
        value = attrs.get(key)
        if value is not None and str(value).strip():
            return str(value).strip().lower()
    return ""


def build_record(row: dict, include_restricted: bool) -> tuple[str | None, dict | None, str]:
    attrs = get_domain_attributes(row)
    workspace, mapping_status = map_workspace(row, attrs)
    dataset = as_text(row.get("source_dataset"))
    source_type = as_text(row.get("source_type"))
    source_text = as_text(row.get("complaint_text"))

    if not source_text:
        return None, None, "EMPTY_COMPLAINT_TEXT"

    restricted = workspace == "WOMEN_SAFETY"
    if restricted and not include_restricted:
        return None, None, "WITHHELD_RESTRICTED_WOMEN_SAFETY"

    source_category = first_nonempty(attrs, [
        "normalized_category", "category", "label_name", "scam_category"
    ])
    source_subcategory = first_nonempty(attrs, [
        "normalized_subcategory", "sub_category", "subcategory", "subgroup", "scam_category"
    ])
    context_tags = normalize_tokens(row.get("context_tags"))
    sensitivity_flags = normalize_tokens(row.get("sensitivity_flags"))
    group_id = as_text(row.get("group_id"))
    subgroup_id = as_text(row.get("subgroup_id"))
    source_language = as_text(row.get("language"))
    split = as_text(row.get("split")).lower()
    original_split = get_original_split(attrs)

    # Keep all original/test or validation records out of the default vector index.
    # They are exported separately for retrieval/evaluation experiments.
    is_holdout = split in {"val", "validation", "test"} or original_split == "test"
    is_aux = split == "aux_only" or source_type in {"CROWDSOURCED_AUX", "SYNTHETIC_AUX"}

    redacted_text, redactions = redact_embedding_text(source_text)
    if not redacted_text:
        return None, None, "EMPTY_AFTER_REDACTION"

    # Embedding text contains useful semantic labels, but no record IDs or PII flags.
    parts = [f"CIPHER grievance workspace: {workspace}"]
    if source_category:
        parts.append(f"Source category: {source_category}")
    if source_subcategory:
        parts.append(f"Source subcategory: {source_subcategory}")
    parts.append(f"Complaint: {redacted_text}")
    embedding_text = "\n".join(parts)

    normalized_for_hash = re.sub(r"\s+", " ", source_text.casefold()).strip()
    text_hash = hashlib.sha256(normalized_for_hash.encode("utf-8")).hexdigest()
    attrs_label = attrs.get("label")

    metadata = {
        "record_id": as_text(row.get("record_id")),
        "source_dataset": dataset,
        "source_type": source_type,
        "source_language": source_language,
        "source_domain_id": as_text(row.get("domain_id")) or None,
        "source_group_id": group_id or None,
        "source_subgroup_id": subgroup_id or None,
        "source_category": source_category or None,
        "source_subcategory": source_subcategory or None,
        "cipher_workspace": workspace,
        "mapping_status": mapping_status,
        "context_tags": context_tags,
        "sensitivity_flags": sensitivity_flags,
        "access_scope": "RESTRICTED_WOMEN_SAFETY" if restricted else "CIPHER_INTERNAL",
        "is_sensitive_or_review_flagged": any(
            any(token in flag.upper() for token in ("SENSITIVE", "HUMAN_REVIEW", "CONFIDENTIAL", "HIGH_SENSITIVITY"))
            for flag in sensitivity_flags
        ),
        "source_split": split or None,
        "original_split": original_split or None,
        "is_holdout": is_holdout,
        "is_auxiliary": is_aux,
        "source_label": attrs_label,
        "redactions_applied": redactions,
        "normalized_text_sha256": text_hash,
        "retrieval_policy": "RESTRICTED" if restricted else "INTERNAL_ONLY",
    }
    record = {"id": metadata["record_id"], "embedding_text": embedding_text, "metadata": metadata}

    if workspace == "HINGLISH_BENIGN_NEGATIVE":
        return "hinglish_benign_negative_eval.jsonl", record, "SEPARATE_BENIGN_NEGATIVE"
    if dataset == "indian_cyber_scam_hinglish" and workspace == "ONLINE_FRAUD":
        return "hinglish_scam_positive_supplement.jsonl", record, "SEPARATE_SYNTHETIC_POSITIVE_SUPPLEMENT"
    if workspace == "WOMEN_SAFETY":
        return "women_safety_restricted.jsonl", record, "RESTRICTED_COLLECTION"
    if workspace == "UNMAPPED":
        return "unmapped_review.jsonl", record, "MANUAL_MAPPING_REVIEW"
    if is_holdout:
        return "evaluation_holdout.jsonl", record, "HOLDOUT_NOT_FOR_DEFAULT_INDEX"
    if workspace == "ONLINE_FRAUD":
        return "online_fraud_index.jsonl", record, "INDEX_ELIGIBLE"
    if workspace == "CYBERCRIME":
        # Cybercrime records tagged with WOMEN_SAFETY are retained in the
        # cybercrime collection but explicitly flagged for access review.
        if any("WOMEN_SAFETY" in tag.upper() for tag in context_tags):
            metadata["secondary_workspace_candidate"] = "WOMEN_SAFETY"
            metadata["requires_domain_access_review"] = True
        return "cybercrime_index.jsonl", record, "INDEX_ELIGIBLE"
    return "unmapped_review.jsonl", record, "MANUAL_MAPPING_REVIEW"


def write_jsonl(path: Path, records: list[dict]) -> None:
    with path.open("w", encoding="utf-8", newline="\n") as stream:
        for record in records:
            stream.write(json.dumps(record, ensure_ascii=False, separators=(",", ":")) + "\n")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, help="Path to case_memory_corpus.parquet")
    parser.add_argument("--output-dir", required=True, help="Directory for JSONL exports and manifest")
    parser.add_argument(
        "--include-restricted-women-safety", action="store_true",
        help="Export SafeCity/Women Safety records to a separate restricted JSONL. Do not use in a general index."
    )
    args = parser.parse_args()

    source = Path(args.input).expanduser().resolve()
    out_dir = Path(args.output_dir).expanduser().resolve()
    if not source.exists():
        print(f"ERROR: input file not found: {source}", file=sys.stderr)
        return 2
    out_dir.mkdir(parents=True, exist_ok=True)

    table = pq.read_table(source)
    rows = table.to_pylist()
    outputs: dict[str, list[dict]] = collections.defaultdict(list)
    counters = collections.Counter()
    workspace_counts = collections.Counter()
    duplicate_hashes = collections.defaultdict(list)

    for row in rows:
        attrs = get_domain_attributes(row)
        mapped, _ = map_workspace(row, attrs)
        workspace_counts[mapped] += 1
        filename, record, status = build_record(row, args.include_restricted_women_safety)
        counters[status] += 1
        if filename and record:
            outputs[filename].append(record)
            h = record["metadata"]["normalized_text_sha256"]
            duplicate_hashes[h].append(record["id"])

    # Write empty files too, so downstream ingestion has a stable contract.
    filenames = [
        "cybercrime_index.jsonl",
        "online_fraud_index.jsonl",
        "women_safety_restricted.jsonl",
        "hinglish_scam_positive_supplement.jsonl",
        "hinglish_benign_negative_eval.jsonl",
        "evaluation_holdout.jsonl",
        "unmapped_review.jsonl",
    ]
    for name in filenames:
        write_jsonl(out_dir / name, outputs.get(name, []))

    duplicate_groups = [
        {"sha256": h, "record_ids": ids, "count": len(ids)}
        for h, ids in duplicate_hashes.items() if len(ids) > 1
    ]
    manifest = {
        "source_file": source.name,
        "source_rows": len(rows),
        "source_columns": table.column_names,
        "output_format": "JSONL; one record per line; embedding_text is the text to embed",
        "embedding_model": None,
        "embedding_generation_performed": False,
        "privacy_note": "Basic regex redaction only. Not a complete PII scrub. Review access and privacy before embedding or retrieval.",
        "women_safety_exported": bool(args.include_restricted_women_safety),
        "women_safety_default_behavior": "Excluded unless --include-restricted-women-safety is supplied; if exported, file is restricted and must remain isolated.",
        "holdout_policy": "Rows with split val/test or domain_attributes.original_split=test are exported to evaluation_holdout.jsonl, not default index files.",
        "hinglish_policy": "Positive label=1 rows are a synthetic supplement; label=0 rows are kept in a separate benign evaluation file.",
        "workspace_counts": dict(workspace_counts),
        "export_counts": {name: len(outputs.get(name, [])) for name in filenames},
        "processing_status_counts": dict(counters),
        "exact_text_duplicate_groups_within_exports": duplicate_groups,
        "recommended_ingestion_order": [
            "cybercrime_index.jsonl",
            "online_fraud_index.jsonl",
            "hinglish_scam_positive_supplement.jsonl",
            "women_safety_restricted.jsonl (only with restricted authorization)",
        ],
        "not_provided_by_this_corpus": [
            "dedicated Child Safety historical collection",
            "verified department assignment and officer history",
            "resolution descriptions and outcomes for every record",
            "submission/resolution timestamps and SLA durations for every record",
            "native-script Hindi, Marathi, Gujarati, Malayalam, Tamil, Telugu, Bengali, Punjabi, or Kannada complaint corpus",
        ],
    }
    (out_dir / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

    print(json.dumps({
        "source_rows": len(rows),
        "output_dir": str(out_dir),
        "export_counts": manifest["export_counts"],
        "processing_status_counts": manifest["processing_status_counts"],
        "women_safety_exported": manifest["women_safety_exported"],
    }, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
