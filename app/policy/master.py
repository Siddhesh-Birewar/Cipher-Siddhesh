"""Authoritative CIPHER Category Master and Policy Master service."""

from __future__ import annotations

import csv
import json
import re
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

_SOURCE_MATRIX_PATH = (
    Path(__file__).resolve().parents[2]
    / "docs"
    / "reference_policies"
    / "india"
    / "subcategory_source_matrix.csv"
)
_SOURCE_PROVENANCE_CACHE: dict[tuple[str, str], dict[str, Any]] | None = None


def load_source_provenance(category_code: str, subcategory_code: str | None) -> dict[str, Any]:
    """Load sanitized official source IDs and coverage outcome for a category/subcategory."""
    global _SOURCE_PROVENANCE_CACHE
    if _SOURCE_PROVENANCE_CACHE is None:
        cache: dict[tuple[str, str], dict[str, Any]] = {}
        if _SOURCE_MATRIX_PATH.exists():
            with _SOURCE_MATRIX_PATH.open("r", encoding="utf-8", newline="") as f:
                for row in csv.DictReader(f):
                    key = (row["category_code"].strip().upper(), row["subcategory_code"].strip().upper())
                    cache[key] = {
                        "evidence_coverage": row.get("evidence_coverage", "UNCONFIGURED"),
                        "source_ids": [s.strip() for s in (row.get("source_ids") or "").split(";") if s.strip()],
                    }
        _SOURCE_PROVENANCE_CACHE = cache

    cat = (category_code or "").strip().upper()
    sub = _slug_code(subcategory_code) if subcategory_code else ""
    if sub and (cat, sub) in _SOURCE_PROVENANCE_CACHE:
        return _SOURCE_PROVENANCE_CACHE[(cat, sub)]
    # Primary-level union of unique source IDs across that category
    refs: list[str] = []
    for (c, _), info in _SOURCE_PROVENANCE_CACHE.items():
        if c == cat:
            for sid in info["source_ids"]:
                if sid not in refs:
                    refs.append(sid)
    return {"evidence_coverage": "PRIMARY_AGGREGATE" if refs else "NO_AUTHORITATIVE_SOURCE_FOUND", "source_ids": refs}

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.classification.four_category import SUBCATEGORIES_BY_PRIMARY

ACTIVE_CATEGORY_MASTER_VERSION = "v1.0.0"
ACTIVE_POLICY_VERSION = "v1.0.0"

POLICY_STATES = frozenset({
    "PENDING_APPROVAL",
    "APPROVED",
    "ACTIVE",
    "INACTIVE",
    "EXPIRED",
    "REJECTED",
    "ROLLED_BACK",
    "UNCONFIGURED",
    "DISABLED",
    "REFERENCE_ONLY",
})
EXECUTABLE_POLICY_STATES = frozenset({"APPROVED", "ACTIVE"})
NON_EXECUTABLE_POLICY_STATES = frozenset({"PENDING_APPROVAL", "INACTIVE", "EXPIRED", "REJECTED", "ROLLED_BACK", "REFERENCE_ONLY"})


def _slug_code(label: str) -> str:
    return re.sub(r"[^A-Z0-9]+", "_", label.strip().upper()).strip("_")[:96]


@dataclass(slots=True)
class PolicyMasterEntry:
    policy_id: str
    policy_version: str
    category_code: str
    subcategory_code: str | None
    sensitive_required: bool
    identity_hiding_required: bool
    human_review_required: bool
    min_confidence: float
    auto_assign_eligible: bool
    auto_resolve_eligible: bool
    auto_close_prohibited: bool
    allowed_actions: list[str]
    prohibited_actions: list[str]
    required_obligations: list[str]
    approval_status: str


@dataclass(slots=True)
class EffectivePolicyResolution:
    """Resolved policy with explicit coverage status and primary-to-subcategory inheritance."""

    coverage_status: str  # APPROVED | PENDING_APPROVAL | UNCONFIGURED | DISABLED | REFERENCE_ONLY
    primary_policy: PolicyMasterEntry | None
    subcategory_policy: PolicyMasterEntry | None
    effective_policy: PolicyMasterEntry | None
    inherited_from_primary: bool
    source_ids: list[str] = field(default_factory=list)
    evidence_coverage: str | None = None


class CategoryPolicyMasterService:
    """Manages CIPHER's authoritative 4-domain Category Master and Policy Master."""

    async def seed_defaults(self, session: AsyncSession) -> dict[str, int]:
        """Idempotently seed the 4 CIPHER categories, verified subcategories, and baseline policies."""
        cat_count = 0
        pol_count = 0

        primary_configs: dict[str, dict[str, Any]] = {
            "CYBERCRIME": {
                "sensitive": False,
                "identity_hiding": False,
                "human_review": True,
                "auto_assign": True,
                "auto_resolve": False,
                "allowed": ["AUTO_ASSIGN", "REQUEST_HUMAN_REVIEW", "CREATE_ESCALATION"],
                "prohibited": ["AUTO_CLOSE", "AUTO_RESOLVE", "AI_REJECT", "AI_DETERMINE_LIABILITY"],
                "obligations": ["REDACT_PROTECTED_IDENTITY"],
                "guidance": "Non-financial digital offences, account compromise, impersonation, phishing, cyberstalking.",
            },
            "ONLINE_FRAUD": {
                "sensitive": False,
                "identity_hiding": False,
                "human_review": True,
                "auto_assign": True,
                "auto_resolve": False,
                "allowed": ["AUTO_ASSIGN", "REQUEST_HUMAN_REVIEW", "CREATE_ESCALATION"],
                "prohibited": ["AUTO_CLOSE", "AUTO_RESOLVE", "AI_REJECT", "AI_DETERMINE_LIABILITY"],
                "obligations": ["REDACT_PROTECTED_IDENTITY"],
                "guidance": "Financial deception via UPI, banking, cards, e-wallets, vishing, fake jobs, or investment scams.",
            },
            "WOMEN_SAFETY": {
                "sensitive": True,
                "identity_hiding": True,
                "human_review": True,
                "auto_assign": False,
                "auto_resolve": False,
                "allowed": ["REQUEST_HUMAN_REVIEW", "CREATE_ESCALATION"],
                "prohibited": ["AUTO_CLOSE", "AUTO_RESOLVE", "AI_REJECT", "AI_DETERMINE_LIABILITY"],
                "obligations": ["REDACT_PROTECTED_IDENTITY", "RESTRICTED_SPECIALIST_ONLY", "HUMAN_REVIEW_REQUIRED"],
                "guidance": "High-protection domain for harassment, stalking, voyeurism, image-based abuse, assault, or threats against women.",
            },
            "CHILD_SAFETY": {
                "sensitive": True,
                "identity_hiding": True,
                "human_review": True,
                "auto_assign": False,
                "auto_resolve": False,
                "allowed": ["REQUEST_HUMAN_REVIEW", "CREATE_ESCALATION"],
                "prohibited": ["AUTO_CLOSE", "AUTO_RESOLVE", "AI_REJECT", "AI_DETERMINE_LIABILITY"],
                "obligations": ["REDACT_PROTECTED_IDENTITY", "CHILD_PROTECTION_SPECIALIST_ONLY", "HUMAN_REVIEW_REQUIRED"],
                "guidance": "Zero-tolerance child protection domain; strict confidentiality and mandatory specialist human review.",
            },
        }

        for domain, cfg in primary_configs.items():
            # Primary policy entry (APPROVED)
            await session.execute(
                text(
                    """
                    INSERT INTO public.cipher_policy_master (
                        policy_id, policy_version, category_code, subcategory_code,
                        sensitive_required, identity_hiding_required, human_review_required,
                        min_confidence, auto_assign_eligible, auto_resolve_eligible,
                        auto_close_prohibited, allowed_actions_json, prohibited_actions_json,
                        required_obligations_json, approval_status, created_by, approved_by
                    ) VALUES (
                        :pid, :pver, :cat, NULL,
                        :sens, :idh, :hr,
                        0.75, :aa, :ar,
                        TRUE, CAST(:allowed AS jsonb), CAST(:prohibited AS jsonb),
                        CAST(:oblig AS jsonb), 'APPROVED', 'cipher_system', 'cipher_governance_baseline'
                    )
                    ON CONFLICT (policy_id) DO NOTHING
                    """
                ),
                {
                    "pid": f"POL-PRIMARY-{domain}",
                    "pver": ACTIVE_POLICY_VERSION,
                    "cat": domain,
                    "sens": cfg["sensitive"],
                    "idh": cfg["identity_hiding"],
                    "hr": cfg["human_review"],
                    "aa": cfg["auto_assign"],
                    "ar": cfg["auto_resolve"],
                    "allowed": json.dumps(cfg["allowed"]),
                    "prohibited": json.dumps(cfg["prohibited"]),
                    "oblig": json.dumps(cfg["obligations"]),
                },
            )
            pol_count += 1

            for sub_label in SUBCATEGORIES_BY_PRIMARY[domain]:  # type: ignore[index]
                sub_code = _slug_code(sub_label)
                entry_id = f"{domain}:{sub_code}"
                await session.execute(
                    text(
                        """
                        INSERT INTO public.cipher_category_master (
                            category_entry_id, category_id, category_code,
                            subcategory_id, subcategory_code, description,
                            classification_guidance, sensitive_by_default,
                            identity_hiding_by_default, min_confidence,
                            allowed_actions_json, prohibited_actions_json,
                            department_code, sla_calendar_mode, approval_status, version
                        ) VALUES (
                            :eid, :cid, :ccode,
                            :sid, :scode, :desc,
                            :guide, :sens,
                            :idh, 0.75,
                            CAST(:allowed AS jsonb), CAST(:prohibited AS jsonb),
                            'UNCONFIGURED', 'UNCONFIGURED', 'APPROVED', :ver
                        )
                        ON CONFLICT (category_entry_id) DO NOTHING
                        """
                    ),
                    {
                        "eid": entry_id,
                        "cid": domain,
                        "ccode": domain,
                        "sid": sub_code,
                        "scode": sub_code,
                        "desc": sub_label,
                        "guide": cfg["guidance"],
                        "sens": cfg["sensitive"],
                        "idh": cfg["identity_hiding"],
                        "allowed": json.dumps(cfg["allowed"]),
                        "prohibited": json.dumps(cfg["prohibited"]),
                        "ver": ACTIVE_CATEGORY_MASTER_VERSION,
                    },
                )
                cat_count += 1

                # Subcategory-level policy seeded as PENDING_APPROVAL (never fabricating operational SLAs)
                await session.execute(
                    text(
                        """
                        INSERT INTO public.cipher_policy_master (
                            policy_id, policy_version, category_code, subcategory_code,
                            sensitive_required, identity_hiding_required, human_review_required,
                            min_confidence, auto_assign_eligible, auto_resolve_eligible,
                            auto_close_prohibited, allowed_actions_json, prohibited_actions_json,
                            required_obligations_json, approval_status, created_by
                        ) VALUES (
                            :pid, :pver, :cat, :sub,
                            :sens, :idh, TRUE,
                            0.75, FALSE, FALSE,
                            TRUE, CAST('["REQUEST_HUMAN_REVIEW"]' AS jsonb), CAST(:prohibited AS jsonb),
                            CAST(:oblig AS jsonb), 'PENDING_APPROVAL', 'cipher_system'
                        )
                        ON CONFLICT (policy_id) DO NOTHING
                        """
                    ),
                    {
                        "pid": f"POL-SUB-{domain}-{sub_code[:40]}",
                        "pver": ACTIVE_POLICY_VERSION,
                        "cat": domain,
                        "sub": sub_code,
                        "sens": cfg["sensitive"],
                        "idh": cfg["identity_hiding"],
                        "prohibited": json.dumps(cfg["prohibited"]),
                        "oblig": json.dumps(cfg["obligations"]),
                    },
                )
                pol_count += 1

        await session.commit()
        return {"categories_processed": cat_count, "policies_processed": pol_count}

    async def validate_category(
        self,
        session: AsyncSession,
        *,
        category_code: str,
        subcategory_code: str | None = None,
    ) -> tuple[bool, str | None]:
        """Verify category (and optional subcategory) exists and is active in cipher_category_master."""
        cat = (category_code or "").strip().upper()
        if not cat:
            return False, None
        if subcategory_code:
            sub = _slug_code(subcategory_code)
            row = (
                await session.execute(
                    text(
                        """
                        SELECT category_entry_id FROM public.cipher_category_master
                        WHERE category_code = :cat
                          AND (subcategory_code = :sub OR UPPER(description) = UPPER(:raw_sub))
                          AND is_active = TRUE
                          AND approval_status = 'APPROVED'
                        LIMIT 1
                        """
                    ),
                    {"cat": cat, "sub": sub, "raw_sub": subcategory_code.strip()},
                )
            ).first()
            return (row is not None), (sub if row is not None else None)

        row = (
            await session.execute(
                text(
                    """
                    SELECT 1 FROM public.cipher_category_master
                    WHERE category_code = :cat AND is_active = TRUE AND approval_status = 'APPROVED'
                    LIMIT 1
                    """
                ),
                {"cat": cat},
            )
        ).first()
        return (row is not None), None

    async def lookup_policy(
        self,
        session: AsyncSession,
        *,
        category_code: str,
        subcategory_code: str | None = None,
    ) -> PolicyMasterEntry | None:
        """Load the most specific APPROVED policy (subcategory first, else primary category)."""
        cat = (category_code or "").strip().upper()
        sub = _slug_code(subcategory_code) if subcategory_code else None

        if sub:
            row = (
                await session.execute(
                    text(
                        """
                        SELECT * FROM public.cipher_policy_master
                        WHERE category_code = :cat AND subcategory_code = :sub
                          AND approval_status = 'APPROVED'
                        ORDER BY created_at DESC LIMIT 1
                        """
                    ),
                    {"cat": cat, "sub": sub},
                )
            ).mappings().first()
            if row:
                return self._row_to_entry(row)

        row = (
            await session.execute(
                text(
                    """
                    SELECT * FROM public.cipher_policy_master
                    WHERE category_code = :cat AND subcategory_code IS NULL
                      AND approval_status = 'APPROVED'
                    ORDER BY created_at DESC LIMIT 1
                    """
                ),
                {"cat": cat},
            )
        ).mappings().first()
        return self._row_to_entry(row) if row else None

    async def resolve_effective_policy(
        self,
        session: AsyncSession,
        *,
        category_code: str,
        subcategory_code: str | None = None,
    ) -> EffectivePolicyResolution:
        """Resolve primary + subcategory policy with explicit coverage status and safe inheritance."""
        cat = (category_code or "").strip().upper()
        sub = _slug_code(subcategory_code) if subcategory_code else None

        primary_row = (
            await session.execute(
                text(
                    """
                    SELECT * FROM public.cipher_policy_master
                    WHERE category_code = :cat AND subcategory_code IS NULL
                    ORDER BY created_at DESC LIMIT 1
                    """
                ),
                {"cat": cat},
            )
        ).mappings().first()
        primary = self._row_to_entry(primary_row) if primary_row else None

        sub_entry: PolicyMasterEntry | None = None
        if sub:
            sub_row = (
                await session.execute(
                    text(
                        """
                        SELECT * FROM public.cipher_policy_master
                        WHERE category_code = :cat AND subcategory_code = :sub
                        ORDER BY created_at DESC LIMIT 1
                        """
                    ),
                    {"cat": cat, "sub": sub},
                )
            ).mappings().first()
            sub_entry = self._row_to_entry(sub_row) if sub_row else None

        if primary is None and sub_entry is None:
            return EffectivePolicyResolution(
                coverage_status="UNCONFIGURED",
                primary_policy=None,
                subcategory_policy=None,
                effective_policy=None,
                inherited_from_primary=False,
            )

        # Case 1: Primary-level lookup only (no subcategory requested)
        if not sub:
            assert primary is not None
            cov = primary.approval_status if primary.approval_status in POLICY_STATES else "UNCONFIGURED"
            return EffectivePolicyResolution(
                coverage_status=cov,
                primary_policy=primary,
                subcategory_policy=None,
                effective_policy=primary if cov == "APPROVED" else None,
                inherited_from_primary=False,
            )

        # Case 2: Subcategory requested
        if sub_entry is None:
            # No subcategory policy row: inherit primary restrictions ONLY, never automatic permissions
            if primary is None or primary.approval_status != "APPROVED":
                return EffectivePolicyResolution(
                    coverage_status="UNCONFIGURED",
                    primary_policy=primary,
                    subcategory_policy=None,
                    effective_policy=None,
                    inherited_from_primary=False,
                )
            inherited = PolicyMasterEntry(
                policy_id=primary.policy_id,
                policy_version=primary.policy_version,
                category_code=cat,
                subcategory_code=sub,
                sensitive_required=primary.sensitive_required,
                identity_hiding_required=primary.identity_hiding_required,
                human_review_required=True,
                min_confidence=primary.min_confidence,
                auto_assign_eligible=False,
                auto_resolve_eligible=False,
                auto_close_prohibited=True,
                allowed_actions=["REQUEST_HUMAN_REVIEW"],
                prohibited_actions=list(dict.fromkeys(primary.prohibited_actions + ["AUTO_ASSIGN", "AUTO_RESOLVE", "AUTO_CLOSE"])),
                required_obligations=list(dict.fromkeys(primary.required_obligations + ["HUMAN_REVIEW_REQUIRED"])),
                approval_status="UNCONFIGURED",
            )
            return EffectivePolicyResolution(
                coverage_status="UNCONFIGURED",
                primary_policy=primary,
                subcategory_policy=None,
                effective_policy=inherited,
                inherited_from_primary=True,
            )

        cov = sub_entry.approval_status if sub_entry.approval_status in POLICY_STATES else "UNCONFIGURED"
        if cov == "DISABLED":
            return EffectivePolicyResolution(
                coverage_status="DISABLED",
                primary_policy=primary,
                subcategory_policy=sub_entry,
                effective_policy=None,
                inherited_from_primary=False,
            )

        # Merge primary restrictions + obligations (subcategory can only strengthen, never weaken)
        p_sens = primary.sensitive_required if primary else False
        p_idh = primary.identity_hiding_required if primary else False
        p_hr = primary.human_review_required if primary else True
        p_min_conf = primary.min_confidence if primary else 0.75
        p_prohib = primary.prohibited_actions if primary else []
        p_oblig = primary.required_obligations if primary else []

        merged_prohibited = list(dict.fromkeys(list(p_prohib) + list(sub_entry.prohibited_actions)))
        merged_obligations = list(dict.fromkeys(list(p_oblig) + list(sub_entry.required_obligations)))

        if cov in EXECUTABLE_POLICY_STATES:
            merged_allowed = [a for a in sub_entry.allowed_actions if a not in merged_prohibited]
            eff = PolicyMasterEntry(
                policy_id=sub_entry.policy_id,
                policy_version=sub_entry.policy_version,
                category_code=cat,
                subcategory_code=sub,
                sensitive_required=p_sens or sub_entry.sensitive_required,
                identity_hiding_required=p_idh or sub_entry.identity_hiding_required,
                human_review_required=p_hr or sub_entry.human_review_required,
                min_confidence=max(p_min_conf, sub_entry.min_confidence),
                auto_assign_eligible=sub_entry.auto_assign_eligible and (primary.auto_assign_eligible if primary else True),
                auto_resolve_eligible=sub_entry.auto_resolve_eligible and (primary.auto_resolve_eligible if primary else True),
                auto_close_prohibited=True if (primary and primary.auto_close_prohibited) else sub_entry.auto_close_prohibited,
                allowed_actions=merged_allowed,
                prohibited_actions=merged_prohibited,
                required_obligations=merged_obligations,
                approval_status=cov,
            )
            return EffectivePolicyResolution(
                coverage_status=cov,
                primary_policy=primary,
                subcategory_policy=sub_entry,
                effective_policy=eff,
                inherited_from_primary=primary is not None,
            )

        # PENDING_APPROVAL or REFERENCE_ONLY: inherit primary restrictions/obligations, block unapproved auto-actions
        if "HUMAN_REVIEW_REQUIRED" not in merged_obligations:
            merged_obligations.append("HUMAN_REVIEW_REQUIRED")
        eff = PolicyMasterEntry(
            policy_id=sub_entry.policy_id,
            policy_version=sub_entry.policy_version,
            category_code=cat,
            subcategory_code=sub,
            sensitive_required=p_sens or sub_entry.sensitive_required,
            identity_hiding_required=p_idh or sub_entry.identity_hiding_required,
            human_review_required=True,
            min_confidence=max(p_min_conf, sub_entry.min_confidence),
            auto_assign_eligible=False,
            auto_resolve_eligible=False,
            auto_close_prohibited=True,
            allowed_actions=["REQUEST_HUMAN_REVIEW"],
            prohibited_actions=list(dict.fromkeys(merged_prohibited + ["AUTO_ASSIGN", "AUTO_RESOLVE", "AUTO_CLOSE"])),
            required_obligations=merged_obligations,
            approval_status=cov,
        )
        return EffectivePolicyResolution(
            coverage_status=cov,
            primary_policy=primary,
            subcategory_policy=sub_entry,
            effective_policy=eff,
            inherited_from_primary=primary is not None,
        )

    async def list_categories(self, session: AsyncSession) -> list[dict[str, Any]]:
        rows = (
            await session.execute(
                text(
                    """
                    SELECT category_entry_id, category_code, subcategory_code, description,
                           sensitive_by_default, identity_hiding_by_default, department_code,
                           sla_hours, sla_calendar_mode, approval_status, version
                    FROM public.cipher_category_master
                    ORDER BY category_code, subcategory_code
                    """
                )
            )
        ).mappings().all()
        return [dict(r) for r in rows]

    async def list_policy_audit(self, session: AsyncSession) -> dict[str, Any]:
        """Return full audit inventory of primary + subcategory policies and inheritance state."""
        rows = (
            await session.execute(
                text(
                    """
                    SELECT policy_id, policy_version, category_code, subcategory_code,
                           sensitive_required, identity_hiding_required, human_review_required,
                           min_confidence, auto_assign_eligible, auto_resolve_eligible,
                           auto_close_prohibited, allowed_actions_json, prohibited_actions_json,
                           required_obligations_json, approval_status, approved_by, created_by
                    FROM public.cipher_policy_master
                    ORDER BY category_code, subcategory_code NULLS FIRST
                    """
                )
            )
        ).mappings().all()
        primaries = [dict(r) for r in rows if r["subcategory_code"] is None]
        subcategories = [dict(r) for r in rows if r["subcategory_code"] is not None]
        return {
            "primary_count": len(primaries),
            "subcategory_count": len(subcategories),
            "approved_primaries": [p["policy_id"] for p in primaries if p["approval_status"] == "APPROVED"],
            "pending_subcategories": [s["policy_id"] for s in subcategories if s["approval_status"] == "PENDING_APPROVAL"],
            "approved_subcategories": [s["policy_id"] for s in subcategories if s["approval_status"] == "APPROVED"],
            "primaries": primaries,
            "subcategories": subcategories,
        }

    async def approve_policy(
        self,
        session: AsyncSession,
        *,
        policy_id: str,
        approved_by: str,
        rationale: str | None = None,
    ) -> bool:
        """Controlled administrative approval of a pending policy with audit record."""
        res = await session.execute(
            text(
                """
                UPDATE public.cipher_policy_master
                SET approval_status = 'APPROVED', approved_by = :approver
                WHERE policy_id = :pid AND approval_status = 'PENDING_APPROVAL'
                """
            ),
            {"pid": policy_id, "approver": approved_by},
        )
        if res.rowcount:
            payload: dict[str, Any] = {"policy_id": policy_id, "approved_by": approved_by}
            if rationale:
                payload["rationale"] = rationale.strip()
            await session.execute(
                text(
                    """
                    INSERT INTO public.audit_events (
                        event_type, grievance_id, actor_ref, details_json, created_at
                    ) VALUES (
                        'POLICY_APPROVED', NULL, :actor, :payload, NOW()
                    )
                    """
                ),
                {
                    "actor": approved_by[:128],
                    "payload": json.dumps(payload),
                },
            )
            await session.commit()
            return True
        return False

    async def update_policy_review_setting(
        self,
        session: AsyncSession,
        *,
        policy_id: str,
        human_review_required: bool,
        reason: str,
        updated_by: str,
        confirmed: bool = False,
    ) -> dict[str, Any]:
        """Governed admin update to a policy's human_review_required flag with version bump & audit."""
        if not confirmed:
            raise ValueError("Explicit confirmation (confirmed=true) is required.")
        clean_reason = (reason or "").strip()
        if len(clean_reason) < 10:
            raise ValueError("A rationale of at least 10 characters is required.")

        row = (
            await session.execute(
                text(
                    """
                    SELECT policy_id, policy_version, category_code, subcategory_code,
                           sensitive_required, identity_hiding_required,
                           human_review_required, approval_status
                    FROM public.cipher_policy_master
                    WHERE policy_id = :pid
                    LIMIT 1
                    """
                ),
                {"pid": policy_id},
            )
        ).mappings().first()
        if row is None:
            raise LookupError(f"Policy '{policy_id}' not found.")

        cat = str(row["category_code"] or "").upper()
        if (not human_review_required) and (cat in {"WOMEN_SAFETY", "CHILD_SAFETY"} or bool(row["sensitive_required"]) or bool(row["identity_hiding_required"])):
            raise PermissionError("Cannot disable mandatory human review on sensitive/protected domain policies.")

        old_ver = str(row["policy_version"] or "v1.0.0")
        parts = old_ver.lstrip("v").split(".")
        if len(parts) == 3 and all(p.isdigit() for p in parts):
            new_ver = f"v{parts[0]}.{parts[1]}.{int(parts[2]) + 1}"
        else:
            new_ver = f"{old_ver}.1"

        prev_hr = bool(row["human_review_required"])
        await session.execute(
            text(
                """
                UPDATE public.cipher_policy_master
                SET human_review_required = :hr, policy_version = :ver, approved_by = :by
                WHERE policy_id = :pid
                """
            ),
            {"hr": bool(human_review_required), "ver": new_ver, "by": updated_by, "pid": policy_id},
        )
        await session.execute(
            text(
                """
                INSERT INTO public.audit_events (
                    event_type, grievance_id, actor_ref, details_json, created_at
                ) VALUES (
                    'POLICY_REVIEW_SETTING_UPDATED', NULL, :actor, :payload, NOW()
                )
                """
            ),
            {
                "actor": updated_by[:128],
                "payload": json.dumps(
                    {
                        "policy_id": policy_id,
                        "category_code": cat,
                        "subcategory_code": row["subcategory_code"],
                        "previous_human_review_required": prev_hr,
                        "new_human_review_required": bool(human_review_required),
                        "previous_version": old_ver,
                        "new_version": new_ver,
                        "reason": clean_reason,
                        "updated_by": updated_by,
                        "confirmed": True,
                    }
                ),
            },
        )
        await session.commit()
        return {
            "updated": True,
            "policy_id": policy_id,
            "category_code": cat,
            "previous_human_review_required": prev_hr,
            "new_human_review_required": bool(human_review_required),
            "previous_version": old_ver,
            "new_version": new_ver,
            "updated_by": updated_by,
        }

    def _row_to_entry(self, row: Any) -> PolicyMasterEntry:
        return PolicyMasterEntry(
            policy_id=str(row["policy_id"]),
            policy_version=str(row["policy_version"]),
            category_code=str(row["category_code"]),
            subcategory_code=row["subcategory_code"],
            sensitive_required=bool(row["sensitive_required"]),
            identity_hiding_required=bool(row["identity_hiding_required"]),
            human_review_required=bool(row["human_review_required"]),
            min_confidence=float(row["min_confidence"]),
            auto_assign_eligible=bool(row["auto_assign_eligible"]),
            auto_resolve_eligible=bool(row["auto_resolve_eligible"]),
            auto_close_prohibited=bool(row["auto_close_prohibited"]),
            allowed_actions=list(row["allowed_actions_json"] or []),
            prohibited_actions=list(row["prohibited_actions_json"] or []),
            required_obligations=list(row["required_obligations_json"] or []),
            approval_status=str(row["approval_status"]),
        )
