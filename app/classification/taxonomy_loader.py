"""Authoritative taxonomy and dashboard-requirements loader with explicit missing-file tracking."""

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass(slots=True)
class TaxonomyBundle:
    """Holds loaded taxonomy/dashboard configs and any missing authoritative files."""

    taxonomy: dict[str, Any] | None = None
    dashboard_requirements: dict[str, Any] | None = None
    missing_files: list[str] = field(default_factory=list)
    taxonomy_version: str = "CIPHER-V1-UNCONFIGURED"
    taxonomy_status: str = "unavailable"
    validation_errors: list[str] = field(default_factory=list)

    def get_valid_subgroups(self, group_id: str) -> set[str]:
        if not self.taxonomy:
            return set()
        groups = self.taxonomy.get("groups", {})
        if isinstance(groups, dict) and group_id in groups:
            subgroups = groups.get(group_id, {}).get("subgroups", {})
            return set(subgroups.keys()) if isinstance(subgroups, dict) else set()
        target_domains = self.taxonomy.get("target_domains", {})
        if isinstance(target_domains, dict):
            for domain_data in target_domains.values():
                if not isinstance(domain_data, dict):
                    continue
                d_groups = domain_data.get("groups", {})
                if isinstance(d_groups, dict) and group_id in d_groups:
                    subgroups = d_groups.get(group_id, {}).get("subgroups", {})
                    return set(subgroups.keys()) if isinstance(subgroups, dict) else set()
        return set()


def load_taxonomy_bundle(taxonomy_dir: str, reports_dir: str) -> TaxonomyBundle:
    """Inspect authoritative taxonomy files without inventing missing contents."""
    t_dir = Path(taxonomy_dir)
    r_dir = Path(reports_dir)

    required_paths = [
        t_dir / "FINAL_TAXONOMY.json",
        t_dir / "source_label_mapping.csv",
        t_dir / "DASHBOARD_DATA_REQUIREMENTS.json",
        r_dir / "FINAL_CATEGORY_COUNTS.csv",
    ]
    missing = [str(p).replace("\\", "/") for p in required_paths if not p.exists()]

    taxonomy_data: dict[str, Any] | None = None
    dashboard_data: dict[str, Any] | None = None
    version = "CIPHER-V1-UNCONFIGURED"
    errors: list[str] = []

    final_tax_path = t_dir / "FINAL_TAXONOMY.json"
    if final_tax_path.exists():
        try:
            parsed = json.loads(final_tax_path.read_text(encoding="utf-8"))
            if not isinstance(parsed, dict):
                errors.append("FINAL_TAXONOMY.json root must be a JSON object")
            else:
                taxonomy_data = parsed
                version = str(
                    taxonomy_data.get("version")
                    or taxonomy_data.get("taxonomy_version")
                    or "CIPHER-V1"
                )
        except (OSError, json.JSONDecodeError) as exc:
            errors.append(f"FINAL_TAXONOMY.json invalid: {type(exc).__name__}")

    dash_req_path = t_dir / "DASHBOARD_DATA_REQUIREMENTS.json"
    if dash_req_path.exists():
        try:
            parsed_dash = json.loads(dash_req_path.read_text(encoding="utf-8"))
            if not isinstance(parsed_dash, dict):
                errors.append("DASHBOARD_DATA_REQUIREMENTS.json root must be a JSON object")
            else:
                dashboard_data = parsed_dash
        except (OSError, json.JSONDecodeError) as exc:
            errors.append(f"DASHBOARD_DATA_REQUIREMENTS.json invalid: {type(exc).__name__}")

    if errors:
        status = "invalid"
    elif not missing:
        status = "configured"
    elif len(missing) < len(required_paths):
        status = "partial"
    else:
        status = "unavailable"

    return TaxonomyBundle(
        taxonomy=taxonomy_data,
        dashboard_requirements=dashboard_data,
        missing_files=missing,
        taxonomy_version=version,
        taxonomy_status=status,
        validation_errors=errors,
    )
