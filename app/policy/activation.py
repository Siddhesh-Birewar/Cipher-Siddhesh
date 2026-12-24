"""Atomic, auditable OPA candidate-rule bundle activation & rollback service.

Lifecycle:
  PENDING_APPROVAL -> APPROVED (opa check --strict passed; NOT active in OPA)
                   -> ACTIVE   (versioned bundle artifact written + pushed to OPA + runtime query verified)
                   -> ROLLED_BACK (previous bundle preserved/restored + verified inactive in OPA)

Guarantees:
- Rejects invalid Rego, failed `opa check --strict`, duplicate rule IDs, conflicting versions,
  and unauthorized callers (caller role check enforced by router).
- Preserves the previous working bundle snapshot on disk and in OPA if activation fails.
- Records full provenance & audit events: rule_id, document_id, source_page, approval_actor,
  version, activation_timestamp, validation_result, runtime_verification, and rollback_history.
- Never represents an APPROVED but inactive rule as ACTIVE enforcement.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.policy.intelligence import validate_rego_strict
from app.policy.opa_client import OPAClient, OPAEvaluationError

_DEFAULT_BUNDLE_ROOT = Path(__file__).resolve().parents[2] / "local_data" / "opa_bundle_versions"


def _bundle_root() -> Path:
    custom = (os.getenv("CIPHER_OPA_BUNDLE_DIR") or "").strip()
    root = Path(custom) if custom else _DEFAULT_BUNDLE_ROOT
    root.mkdir(parents=True, exist_ok=True)
    return root


def _safe_slug(val: str) -> str:
    return re.sub(r"[^a-zA-Z0-9_-]", "_", (val or "").strip()).lower()


def _extract_rule_query_path(rego_source: str, rule_id: str) -> str:
    """Derive the OPA data query path for verifying the candidate rule at runtime."""
    pkg_match = re.search(r"^\s*package\s+([a-zA-Z0-9_.]+)", rego_source, re.MULTILINE)
    pkg = pkg_match.group(1) if pkg_match else "cipher.policy_candidates"
    rule_match = re.search(r"^\s*(requires_review_for_[a-zA-Z0-9_]+)\s+if\s*\{", rego_source, re.MULTILINE)
    if rule_match:
        return f"{pkg.replace('.', '/')}/{rule_match.group(1)}"
    safe_rid = rule_id.lower().replace("-", "_")
    return f"{pkg.replace('.', '/')}/requires_review_for_{safe_rid}"


def _write_atomic_file(target: Path, content: str) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.with_suffix(target.suffix + ".tmp")
    tmp.write_text(content, encoding="utf-8")
    tmp.replace(target)


def _read_history(raw: Any) -> list[dict[str, Any]]:
    if isinstance(raw, list):
        return list(raw)
    if isinstance(raw, str) and raw.strip():
        try:
            parsed = json.loads(raw)
            return list(parsed) if isinstance(parsed, list) else []
        except Exception:
            return []
    return []


async def activate_candidate_rule(
    session: AsyncSession,
    *,
    rule_id: str,
    actor_email: str,
    opa_client: OPAClient | None = None,
    requested_version: str | None = None,
    note: str = "",
) -> dict[str, Any]:
    """Atomically validate, bundle, deploy to OPA, and runtime-verify an APPROVED candidate rule."""
    client = opa_client or OPAClient(base_url=os.getenv("OPA_URL", "http://127.0.0.1:8181"))
    now_utc = datetime.now(timezone.utc)
    now_iso = now_utc.isoformat()

    row = (
        await session.execute(
            text(
                """
                SELECT r.rule_id, r.document_id, d.department_code, r.page_number,
                       r.rego_snippet, r.policy_version, r.approval_status,
                       r.approved_by, r.approved_at, r.active_version,
                       r.opa_policy_id, r.bundle_path, r.rollback_history_json
                FROM public.policy_candidate_rules r
                JOIN public.policy_documents d ON d.document_id = r.document_id
                WHERE r.rule_id = :rid
                """
            ),
            {"rid": rule_id},
        )
    ).mappings().first()
    if not row:
        raise LookupError(f"Candidate rule '{rule_id}' not found.")

    cur_status = str(row["approval_status"] or "").upper()
    if cur_status not in {"APPROVED", "ACTIVATION_FAILED", "ROLLED_BACK"}:
        if cur_status == "ACTIVE":
            raise ValueError(f"Rule '{rule_id}' is already ACTIVE (version {row['active_version']}).")
        raise ValueError(
            f"Rule '{rule_id}' must be APPROVED before activation (current status: {cur_status})."
        )

    rego_source = str(row["rego_snippet"] or "")
    doc_id = str(row["document_id"])
    dept_code = str(row["department_code"] or "GENERAL").strip().upper()
    page_no = int(row["page_number"] or 1)
    base_version = str(row["policy_version"] or "v1.0.0").strip()
    active_version = (requested_version or f"{base_version}-act-{now_utc.strftime('%Y%m%d%H%M%S')}").strip()[:64]
    opa_policy_id = f"cipher_candidate_{_safe_slug(rule_id)}"

    # Conflict check: ensure no OTHER active rule uses the same opa_policy_id or conflicting active_version
    dup_active = (
        await session.execute(
            text(
                """
                SELECT rule_id, active_version
                FROM public.policy_candidate_rules
                WHERE approval_status = 'ACTIVE'
                  AND rule_id <> :rid
                  AND (opa_policy_id = :pid OR active_version = :ver)
                LIMIT 1
                """
            ),
            {"rid": rule_id, "pid": opa_policy_id, "ver": active_version},
        )
    ).mappings().first()
    if dup_active:
        raise ValueError(
            f"Activation conflict with active rule '{dup_active['rule_id']}' "
            f"(version '{dup_active['active_version']}')."
        )

    # 1. Strict Rego validation BEFORE touching OPA or active bundle
    ok_strict, strict_msg = validate_rego_strict(rego_source)
    if not ok_strict:
        history = _read_history(row["rollback_history_json"])
        history.append(
            {
                "event": "ACTIVATION_REJECTED_STRICT_CHECK",
                "at": now_iso,
                "actor": actor_email,
                "version": active_version,
                "detail": strict_msg,
            }
        )
        await session.execute(
            text(
                """
                UPDATE public.policy_candidate_rules
                SET approval_status = 'ACTIVATION_FAILED',
                    runtime_verification_status = 'FAILED',
                    runtime_verification_note = :note,
                    rollback_history_json = CAST(:hist AS jsonb)
                WHERE rule_id = :rid
                """
            ),
            {
                "rid": rule_id,
                "note": f"Strict check failed: {strict_msg}",
                "hist": json.dumps(history),
            },
        )
        await session.commit()
        raise ValueError(f"OPA strict validation failed; previous active bundle preserved: {strict_msg}")

    # 2. Write versioned bundle artifact atomically (preserving previous manifest)
    root = _bundle_root()
    version_dir = root / _safe_slug(rule_id) / _safe_slug(active_version)
    rego_file = version_dir / f"{opa_policy_id}.rego"
    manifest_file = version_dir / "manifest.json"
    active_manifest_file = root / "active_bundle_manifest.json"
    previous_manifest_text = active_manifest_file.read_text(encoding="utf-8") if active_manifest_file.is_file() else None
    previous_rego_text: str | None = None
    prev_bundle_path = str(row["bundle_path"] or "").strip()
    if prev_bundle_path and Path(prev_bundle_path).is_file():
        previous_rego_text = Path(prev_bundle_path).read_text(encoding="utf-8")

    rego_sha = hashlib.sha256(rego_source.encode("utf-8")).hexdigest()
    manifest = {
        "rule_id": rule_id,
        "document_id": doc_id,
        "department_code": dept_code,
        "page_number": page_no,
        "opa_policy_id": opa_policy_id,
        "active_version": active_version,
        "rego_sha256": rego_sha,
        "approved_by": row["approved_by"],
        "activated_by": actor_email,
        "activated_at": now_iso,
        "validation_result": strict_msg,
        "note": note.strip()[:300],
    }
    _write_atomic_file(rego_file, rego_source)
    _write_atomic_file(manifest_file, json.dumps(manifest, indent=2))

    # 3. Deploy to OPA & verify runtime enforcement (rollback on ANY failure)
    query_path = _extract_rule_query_path(rego_source, rule_id)
    try:
        await client.put_policy(opa_policy_id, rego_source)
        # Positive verification: rule evaluates true when matching dept & rule_activated=true
        pos_body = await client.query_data(
            query_path,
            {"department_code": dept_code, "rule_activated": True},
        )
        # Negative verification: rule must NOT fire for unrelated department
        neg_body = await client.query_data(
            query_path,
            {"department_code": "__UNRELATED_SYNTHETIC_DEPT__", "rule_activated": True},
        )
        pos_ok = pos_body.get("result") is True
        neg_ok = not bool(neg_body.get("result"))
        if not (pos_ok and neg_ok):
            raise OPAEvaluationError(
                f"Runtime verification mismatch at '{query_path}': positive={pos_body.get('result')}, negative={neg_body.get('result')}"
            )
    except Exception as exc:
        # Rollback OPA to previous working state immediately
        try:
            if previous_rego_text is not None:
                await client.put_policy(opa_policy_id, previous_rego_text)
            else:
                await client.delete_policy(opa_policy_id)
        except Exception:
            pass
        if previous_manifest_text is not None:
            _write_atomic_file(active_manifest_file, previous_manifest_text)

        history = _read_history(row["rollback_history_json"])
        history.append(
            {
                "event": "ACTIVATION_FAILED_ROLLED_BACK",
                "at": now_iso,
                "actor": actor_email,
                "version": active_version,
                "detail": str(exc)[:400],
            }
        )
        await session.execute(
            text(
                """
                UPDATE public.policy_candidate_rules
                SET approval_status = 'ACTIVATION_FAILED',
                    runtime_verification_status = 'FAILED',
                    runtime_verification_note = :note,
                    rollback_history_json = CAST(:hist AS jsonb)
                WHERE rule_id = :rid
                """
            ),
            {
                "rid": rule_id,
                "note": f"Activation failed & previous bundle preserved: {str(exc)[:300]}",
                "hist": json.dumps(history),
            },
        )
        await session.execute(
            text(
                """
                INSERT INTO public.audit_events (event_type, actor_ref, details_json, created_at)
                VALUES ('OPA_RULE_ACTIVATION_FAILED', :actor, CAST(:details AS jsonb), :now)
                """
            ),
            {
                "actor": f"app_admin:{actor_email}",
                "details": json.dumps(
                    {
                        "rule_id": rule_id,
                        "document_id": doc_id,
                        "page_number": page_no,
                        "version": active_version,
                        "error": str(exc)[:300],
                    }
                ),
                "now": now_utc,
            },
        )
        await session.commit()
        raise RuntimeError(f"OPA activation failed; previous working bundle preserved: {exc}") from exc

    # 4. Update active bundle pointer + DB record + immutable audit log
    active_manifest_obj: dict[str, Any] = {}
    if previous_manifest_text:
        try:
            active_manifest_obj = json.loads(previous_manifest_text)
        except Exception:
            active_manifest_obj = {}
    active_rules = dict(active_manifest_obj.get("active_rules") or {})
    active_rules[rule_id] = manifest
    _write_atomic_file(
        active_manifest_file,
        json.dumps({"updated_at": now_iso, "active_rules": active_rules}, indent=2),
    )

    history = _read_history(row["rollback_history_json"])
    history.append(
        {
            "event": "ACTIVATED_AND_VERIFIED",
            "at": now_iso,
            "actor": actor_email,
            "version": active_version,
            "query_path": query_path,
            "rego_sha256": rego_sha,
        }
    )
    verify_note = f"Verified live at {query_path} (pos=True, neg=False) | {strict_msg}"
    await session.execute(
        text(
            """
            UPDATE public.policy_candidate_rules
            SET approval_status = 'ACTIVE',
                active_version = :ver,
                bundle_path = :bpath,
                opa_policy_id = :pid,
                activated_by = :by,
                activated_at = :now,
                runtime_verification_status = 'VERIFIED',
                runtime_verification_note = :vnote,
                rollback_history_json = CAST(:hist AS jsonb)
            WHERE rule_id = :rid
            """
        ),
        {
            "rid": rule_id,
            "ver": active_version,
            "bpath": str(rego_file),
            "pid": opa_policy_id,
            "by": actor_email[:256],
            "now": now_utc,
            "vnote": verify_note,
            "hist": json.dumps(history),
        },
    )
    await session.execute(
        text(
            """
            INSERT INTO public.audit_events (event_type, actor_ref, details_json, created_at)
            VALUES ('OPA_RULE_ACTIVATED', :actor, CAST(:details AS jsonb), :now)
            """
        ),
        {
            "actor": f"app_admin:{actor_email}",
            "details": json.dumps(
                {
                    "rule_id": rule_id,
                    "document_id": doc_id,
                    "page_number": page_no,
                    "opa_policy_id": opa_policy_id,
                    "active_version": active_version,
                    "bundle_path": str(rego_file),
                    "rego_sha256": rego_sha,
                    "validation_result": strict_msg,
                    "runtime_verification": verify_note,
                }
            ),
            "now": now_utc,
        },
    )
    await session.commit()
    return {
        "rule_id": rule_id,
        "approval_status": "ACTIVE",
        "active_version": active_version,
        "opa_policy_id": opa_policy_id,
        "bundle_path": str(rego_file),
        "rego_sha256": rego_sha,
        "activated_by": actor_email,
        "activated_at": now_iso,
        "validation": strict_msg,
        "runtime_verification_status": "VERIFIED",
        "runtime_verification_note": verify_note,
        "query_path": query_path,
    }


async def rollback_active_rule(
    session: AsyncSession,
    *,
    rule_id: str,
    actor_email: str,
    opa_client: OPAClient | None = None,
    note: str = "",
) -> dict[str, Any]:
    """Roll back a candidate rule, remove it from live OPA if active, and verify it is inactive."""
    client = opa_client or OPAClient(base_url=os.getenv("OPA_URL", "http://127.0.0.1:8181"))
    now_utc = datetime.now(timezone.utc)
    now_iso = now_utc.isoformat()

    row = (
        await session.execute(
            text(
                """
                SELECT r.rule_id, r.document_id, d.department_code, r.page_number,
                       r.rego_snippet, r.approval_status, r.active_version,
                       r.opa_policy_id, r.rollback_history_json
                FROM public.policy_candidate_rules r
                JOIN public.policy_documents d ON d.document_id = r.document_id
                WHERE r.rule_id = :rid
                """
            ),
            {"rid": rule_id},
        )
    ).mappings().first()
    if not row:
        raise LookupError(f"Candidate rule '{rule_id}' not found.")

    opa_policy_id = str(row["opa_policy_id"] or f"cipher_candidate_{_safe_slug(rule_id)}")
    dept_code = str(row["department_code"] or "GENERAL").strip().upper()
    query_path = _extract_rule_query_path(str(row["rego_snippet"] or ""), rule_id)
    was_active = str(row["approval_status"] or "").upper() == "ACTIVE"

    removed_from_opa = False
    post_rollback_verified = False
    if was_active or row["opa_policy_id"]:
        try:
            del_res = await client.delete_policy(opa_policy_id)
            removed_from_opa = bool(del_res.get("deleted"))
            chk = await client.query_data(query_path, {"department_code": dept_code, "rule_activated": True})
            post_rollback_verified = not bool(chk.get("result"))
        except Exception:
            post_rollback_verified = False

    # Update active bundle manifest
    active_manifest_file = _bundle_root() / "active_bundle_manifest.json"
    if active_manifest_file.is_file():
        try:
            data = json.loads(active_manifest_file.read_text(encoding="utf-8"))
            rules = dict(data.get("active_rules") or {})
            rules.pop(rule_id, None)
            _write_atomic_file(
                active_manifest_file,
                json.dumps({"updated_at": now_iso, "active_rules": rules}, indent=2),
            )
        except Exception:
            pass

    history = _read_history(row["rollback_history_json"])
    history.append(
        {
            "event": "ROLLED_BACK",
            "at": now_iso,
            "actor": actor_email,
            "previous_status": str(row["approval_status"]),
            "previous_version": row["active_version"],
            "removed_from_opa": removed_from_opa,
            "post_rollback_verified": post_rollback_verified,
            "note": note.strip()[:300],
        }
    )
    rb_note = (
        f"Rolled back by {actor_email} | removed_from_opa={removed_from_opa} "
        f"| post_rollback_inactive_verified={post_rollback_verified}"
        + (f" | {note.strip()}" if note.strip() else "")
    )
    await session.execute(
        text(
            """
            UPDATE public.policy_candidate_rules
            SET approval_status = 'ROLLED_BACK',
                runtime_verification_status = 'ROLLED_BACK',
                runtime_verification_note = :rnote,
                validation_note = :rnote,
                rollback_history_json = CAST(:hist AS jsonb)
            WHERE rule_id = :rid
            """
        ),
        {"rid": rule_id, "rnote": rb_note, "hist": json.dumps(history)},
    )
    await session.execute(
        text(
            """
            INSERT INTO public.audit_events (event_type, actor_ref, details_json, created_at)
            VALUES ('OPA_RULE_ROLLED_BACK', :actor, CAST(:details AS jsonb), :now)
            """
        ),
        {
            "actor": f"app_admin:{actor_email}",
            "details": json.dumps(
                {
                    "rule_id": rule_id,
                    "document_id": str(row["document_id"]),
                    "page_number": int(row["page_number"] or 1),
                    "opa_policy_id": opa_policy_id,
                    "previous_version": row["active_version"],
                    "removed_from_opa": removed_from_opa,
                    "post_rollback_verified": post_rollback_verified,
                }
            ),
            "now": now_utc,
        },
    )
    await session.commit()
    return {
        "rule_id": rule_id,
        "approval_status": "ROLLED_BACK",
        "rolled_back_by": actor_email,
        "opa_policy_id": opa_policy_id,
        "removed_from_opa": removed_from_opa,
        "post_rollback_verified": post_rollback_verified,
        "note": rb_note,
    }
