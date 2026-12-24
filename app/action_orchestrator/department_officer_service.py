"""Verified Department & Officer Registry, Workload Recommendations & Assignment History."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

import httpx
from fastapi import HTTPException, status
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.admin_dashboard.authz import (
    ALL_CIPHER_DOMAINS,
    DISTRICT_ADMIN_ROLES,
    DOMAIN_ADMIN_PROFILES,
    RESTRICTED_DOMAINS,
    AdminScope,
)
from app.governance.security import record_audit_event

CANONICAL_DEPARTMENTS: dict[str, dict[str, Any]] = {
    "CYBERCRIME": {
        "department_code": "DEPT_CYBERCRIME",
        "department_name": "Cybercrime Investigation Cell",
        "clearance_level": "STANDARD",
        "domain_code": "CYBERCRIME",
    },
    "ONLINE_FRAUD": {
        "department_code": "DEPT_ONLINE_FRAUD",
        "department_name": "Online Financial Fraud Cell",
        "clearance_level": "STANDARD",
        "domain_code": "ONLINE_FRAUD",
    },
    "WOMEN_SAFETY": {
        "department_code": "DEPT_WOMEN_SAFETY",
        "department_name": "Women Safety & Safeguarding Unit",
        "clearance_level": "RESTRICTED",
        "domain_code": "WOMEN_SAFETY",
    },
    "CHILD_SAFETY": {
        "department_code": "DEPT_CHILD_SAFETY",
        "department_name": "Child Protection & Safeguarding Unit",
        "clearance_level": "RESTRICTED",
        "domain_code": "CHILD_SAFETY",
    },
}

DEFAULT_OFFICER_CAPACITY = 25


def _safe_json_list(raw: Any) -> list[str]:
    if isinstance(raw, list):
        return [str(x).strip() for x in raw if str(x).strip()]
    if not raw:
        return []
    try:
        parsed = json.loads(raw) if isinstance(raw, str) else raw
        if isinstance(parsed, list):
            return [str(x).strip() for x in parsed if str(x).strip()]
    except Exception:
        pass
    return []


def _extract_provenance_officer(raw: Any) -> tuple[str | None, str | None]:
    if not raw:
        return None, None
    try:
        obj = raw if isinstance(raw, dict) else json.loads(raw)
        if isinstance(obj, dict):
            off = str(obj.get("assigned_officer") or "").strip() or None
            dept = str(obj.get("assigned_department") or "").strip().upper() or None
            return off, dept
    except Exception:
        pass
    return None, None


class DepartmentOfficerManagementService:
    """Manages verified departments, officers, workload recommendations, and assignment history."""

    @staticmethod
    def _require_district_admin(scope: AdminScope) -> None:
        if scope.role not in DISTRICT_ADMIN_ROLES:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only District Administrators may manage departments and officers.",
            )

    async def sync_verified_registry(
        self,
        session: AsyncSession,
        settings: Any,
        scope: AdminScope,
    ) -> dict[str, Any]:
        """Populate cipher_departments, departments_registry, and cipher_officers from verified sources only."""
        self._require_district_admin(scope)
        now_utc = datetime.now(timezone.utc)

        # 1. Read verified subcategories per domain from cipher_category_master
        sub_rows = (
            await session.execute(
                text(
                    "SELECT category_code, subcategory_code "
                    "FROM public.cipher_category_master "
                    "WHERE is_active = true AND approval_status = 'APPROVED'"
                )
            )
        ).mappings().all()
        subs_by_dom: dict[str, list[str]] = {}
        for r in sub_rows:
            dom = str(r["category_code"] or "").strip().upper()
            sub = str(r["subcategory_code"] or "").strip().upper()
            if dom and sub:
                subs_by_dom.setdefault(dom, []).append(sub)

        synced_depts = 0
        category_rows_updated = 0
        for dom_code, meta in CANONICAL_DEPARTMENTS.items():
            dc = meta["department_code"]
            dn = meta["department_name"]
            clearance = meta["clearance_level"]
            subs = sorted(set(subs_by_dom.get(dom_code, [])))
            await session.execute(
                text(
                    """
                    INSERT INTO public.cipher_departments (
                        department_code, department_name, supported_domains_json,
                        supported_subcategories_json, jurisdiction_scope, is_active,
                        approval_status, approved_by, provenance, version, created_at, updated_at
                    ) VALUES (
                        :dc, :dn, :doms, :subs, 'DISTRICT', true,
                        'APPROVED', :by, 'CIPHER_CATEGORY_MASTER_VERIFIED', '1.0', :now, :now
                    )
                    ON CONFLICT (department_code) DO UPDATE SET
                        department_name = EXCLUDED.department_name,
                        supported_domains_json = EXCLUDED.supported_domains_json,
                        supported_subcategories_json = EXCLUDED.supported_subcategories_json,
                        approval_status = 'APPROVED',
                        approved_by = EXCLUDED.approved_by,
                        is_active = true,
                        updated_at = :now
                    """
                ),
                {
                    "dc": dc,
                    "dn": dn,
                    "doms": json.dumps([dom_code]),
                    "subs": json.dumps(subs),
                    "by": scope.actor_ref,
                    "now": now_utc,
                },
            )
            await session.execute(
                text(
                    """
                    INSERT INTO public.departments_registry (
                        department_id, display_name, clearance_level, config_json,
                        sop_doc_ids, is_active, created_at, updated_at
                    ) VALUES (
                        :did, :dn, :cl, CAST(:cfg AS jsonb), '[]'::jsonb, true, :now, :now
                    )
                    ON CONFLICT (department_id) DO UPDATE SET
                        display_name = EXCLUDED.display_name,
                        clearance_level = EXCLUDED.clearance_level,
                        config_json = EXCLUDED.config_json,
                        is_active = true,
                        updated_at = :now
                    """
                ),
                {
                    "did": dc,
                    "dn": dn,
                    "cl": clearance,
                    "cfg": json.dumps(
                        {
                            "domain_code": dom_code,
                            "supported_subcategories_count": len(subs),
                            "source": "cipher_category_master",
                        }
                    ),
                    "now": now_utc,
                },
            )
            upd = await session.execute(
                text(
                    """
                    UPDATE public.cipher_category_master
                    SET department_code = :dc, updated_at = :now
                    WHERE category_code = :dom
                      AND (department_code IS NULL OR department_code = 'UNCONFIGURED')
                    """
                ),
                {"dc": dc, "dom": dom_code, "now": now_utc},
            )
            category_rows_updated += int(upd.rowcount or 0)
            synced_depts += 1

        # 2. Sync ONLY real existing Supabase Auth admin accounts into cipher_officers (never create fake users)
        synced_officers = 0
        auth_sync_note: str | None = None
        base_url = str(getattr(settings, "supabase_url", "") or "").rstrip("/")
        secret_key = (
            settings.get_supabase_secret_key()
            if hasattr(settings, "get_supabase_secret_key")
            else None
        )
        if base_url and secret_key:
            headers = {"apikey": secret_key, "Authorization": f"Bearer {secret_key}"}
            try:
                async with httpx.AsyncClient(timeout=10.0) as client:
                    resp = await client.get(f"{base_url}/auth/v1/admin/users?per_page=100", headers=headers)
                if resp.status_code == 200:
                    for u in resp.json().get("users", []):
                        am = u.get("app_metadata") or {}
                        role = str(am.get("cipher_role") or "").strip().lower()
                        if not role or role == "auditor":
                            continue
                        uid = str(u.get("id") or "").strip()
                        email = str(u.get("email") or "").strip().lower()
                        if not email and not uid:
                            continue
                        raw_domains = am.get("cipher_domains") or []
                        allowed = [str(d).strip().upper() for d in raw_domains if str(d).strip()]
                        if not allowed and role in DOMAIN_ADMIN_PROFILES:
                            allowed = [DOMAIN_ADMIN_PROFILES[role][0]]
                        elif not allowed and role in DISTRICT_ADMIN_ROLES:
                            allowed = list(ALL_CIPHER_DOMAINS)
                        display = str(
                            am.get("display_name")
                            or (u.get("user_metadata") or {}).get("full_name")
                            or email
                            or uid
                        ).strip()
                        # Map primary domain to verified department code
                        dept_code: str | None = None
                        if role in DOMAIN_ADMIN_PROFILES:
                            dom_for_role = DOMAIN_ADMIN_PROFILES[role][0]
                            dept_code = CANONICAL_DEPARTMENTS[dom_for_role]["department_code"]
                        elif len(allowed) == 1 and allowed[0] in CANONICAL_DEPARTMENTS:
                            dept_code = CANONICAL_DEPARTMENTS[allowed[0]]["department_code"]
                        sens_clear = bool(
                            am.get("sensitive_clearance")
                            or role in DISTRICT_ADMIN_ROLES
                            or role in {"women_safety_admin", "child_safety_admin", "restricted_specialist"}
                        )
                        officer_id = f"off-{uid[:16]}" if uid else f"off-{email.replace('@', '_')[:40]}"
                        await session.execute(
                            text(
                                """
                                INSERT INTO public.cipher_officers (
                                    officer_id, identity_ref, display_name, department_code,
                                    allowed_domains_json, jurisdiction_scope, sensitive_clearance,
                                    capacity_limit, is_active, approval_status, approved_by,
                                    created_at, updated_at
                                ) VALUES (
                                    :oid, :iref, :dn, :dc, :doms, 'DISTRICT', :sc,
                                    :cap, true, 'APPROVED', :by, :now, :now
                                )
                                ON CONFLICT (officer_id) DO UPDATE SET
                                    identity_ref = EXCLUDED.identity_ref,
                                    display_name = EXCLUDED.display_name,
                                    department_code = COALESCE(EXCLUDED.department_code, public.cipher_officers.department_code),
                                    allowed_domains_json = EXCLUDED.allowed_domains_json,
                                    sensitive_clearance = EXCLUDED.sensitive_clearance,
                                    approval_status = 'APPROVED',
                                    approved_by = EXCLUDED.approved_by,
                                    updated_at = :now
                                """
                            ),
                            {
                                "oid": officer_id,
                                "iref": email or uid,
                                "dn": display,
                                "dc": dept_code,
                                "doms": json.dumps(allowed),
                                "sc": sens_clear,
                                "cap": DEFAULT_OFFICER_CAPACITY,
                                "by": scope.actor_ref,
                                "now": now_utc,
                            },
                        )
                        synced_officers += 1
                else:
                    auth_sync_note = f"Supabase Auth admin users API returned HTTP {resp.status_code}."
            except Exception:
                auth_sync_note = "Supabase Auth admin directory temporarily unreachable."
        else:
            auth_sync_note = "SUPABASE_URL or SUPABASE_SECRET_KEY not configured; officers not synced."

        await record_audit_event(
            session,
            event_type="department_officer_registry_synced",
            actor_ref=scope.actor_ref,
            details={
                "departments_synced": synced_depts,
                "category_rows_mapped": category_rows_updated,
                "officers_synced": synced_officers,
                "note": auth_sync_note,
            },
        )
        await session.commit()
        return {
            "departments_synced": synced_depts,
            "category_rows_mapped": category_rows_updated,
            "officers_synced": synced_officers,
            "note": auth_sync_note,
            "synced_at": now_utc.isoformat(),
        }

    async def list_departments(self, session: AsyncSession, scope: AdminScope) -> list[dict[str, Any]]:
        rows = (
            await session.execute(
                text(
                    "SELECT department_code, department_name, supported_domains_json, "
                    "supported_subcategories_json, jurisdiction_scope, is_active, "
                    "approval_status, approved_by, provenance, version, updated_at "
                    "FROM public.cipher_departments ORDER BY department_code"
                )
            )
        ).mappings().all()
        out: list[dict[str, Any]] = []
        for r in rows:
            doms = _safe_json_list(r.get("supported_domains_json"))
            if scope.role not in DISTRICT_ADMIN_ROLES and doms:
                if not any(d.upper() in scope.allowed_domains for d in doms):
                    continue
            out.append(
                {
                    "department_code": str(r["department_code"]),
                    "department_name": str(r["department_name"]),
                    "supported_domains": [d.upper() for d in doms],
                    "supported_subcategories_count": len(_safe_json_list(r.get("supported_subcategories_json"))),
                    "jurisdiction_scope": str(r["jurisdiction_scope"]),
                    "is_active": bool(r["is_active"]),
                    "approval_status": str(r["approval_status"]),
                    "approved_by": str(r["approved_by"]) if r.get("approved_by") else None,
                    "provenance": str(r["provenance"]),
                    "version": str(r["version"]),
                    "updated_at": r["updated_at"].isoformat() if r.get("updated_at") else None,
                }
            )
        return out

    async def _compute_active_caseloads(self, session: AsyncSession) -> dict[str, int]:
        rows = (
            await session.execute(
                text(
                    "SELECT provenance_json FROM public.grievances "
                    "WHERE LOWER(status) NOT IN ('resolved', 'closed')"
                )
            )
        ).scalars().all()
        counts: dict[str, int] = {}
        for pj in rows:
            off, _ = _extract_provenance_officer(pj)
            if off:
                key = off.lower()
                counts[key] = counts.get(key, 0) + 1
        return counts

    async def list_officers(
        self,
        session: AsyncSession,
        scope: AdminScope,
        *,
        domain: str | None = None,
        active_only: bool = False,
    ) -> list[dict[str, Any]]:
        norm_dom = (domain or "").strip().upper() or None
        caseloads = await self._compute_active_caseloads(session)
        where_clauses = ["is_active = true"] if active_only else []
        sql = (
            "SELECT officer_id, identity_ref, display_name, department_code, "
            "allowed_domains_json, jurisdiction_scope, sensitive_clearance, "
            "capacity_limit, is_active, approval_status, approved_by, updated_at "
            "FROM public.cipher_officers "
        )
        if where_clauses:
            sql += "WHERE " + " AND ".join(where_clauses) + " "
        sql += "ORDER BY display_name"
        rows = (await session.execute(text(sql))).mappings().all()
        out: list[dict[str, Any]] = []
        for r in rows:
            doms = [d.upper() for d in _safe_json_list(r.get("allowed_domains_json"))]
            if norm_dom and norm_dom not in doms:
                continue
            if scope.role not in DISTRICT_ADMIN_ROLES and doms:
                if not any(d in scope.allowed_domains for d in doms):
                    continue
            oid = str(r["officer_id"])
            iref = str(r["identity_ref"])
            active_load = caseloads.get(oid.lower(), 0) + (
                caseloads.get(iref.lower(), 0) if iref.lower() != oid.lower() else 0
            )
            cap = int(r["capacity_limit"]) if r.get("capacity_limit") is not None else DEFAULT_OFFICER_CAPACITY
            out.append(
                {
                    "officer_id": oid,
                    "identity_ref": iref,
                    "display_name": str(r["display_name"]),
                    "department_code": str(r["department_code"]) if r.get("department_code") else None,
                    "allowed_domains": doms,
                    "jurisdiction_scope": str(r["jurisdiction_scope"]),
                    "sensitive_clearance": bool(r["sensitive_clearance"]),
                    "capacity_limit": cap,
                    "active_caseload": active_load,
                    "utilization_pct": round((active_load / cap) * 100.0, 1) if cap > 0 else 0.0,
                    "is_active": bool(r["is_active"]),
                    "approval_status": str(r["approval_status"]),
                    "approved_by": str(r["approved_by"]) if r.get("approved_by") else None,
                    "updated_at": r["updated_at"].isoformat() if r.get("updated_at") else None,
                }
            )
        return out

    async def update_officer(
        self,
        session: AsyncSession,
        scope: AdminScope,
        officer_id: str,
        *,
        is_active: bool | None = None,
        capacity_limit: int | None = None,
        department_code: str | None = None,
    ) -> dict[str, Any]:
        self._require_district_admin(scope)
        existing = (
            await session.execute(
                text("SELECT officer_id, is_active, capacity_limit, department_code FROM public.cipher_officers WHERE officer_id = :oid"),
                {"oid": officer_id},
            )
        ).mappings().first()
        if not existing:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Officer not found.")

        new_active = bool(existing["is_active"]) if is_active is None else bool(is_active)
        new_cap = existing["capacity_limit"] if capacity_limit is None else max(1, int(capacity_limit))
        new_dept = existing["department_code"] if department_code is None else (department_code.strip().upper() or None)
        now_utc = datetime.now(timezone.utc)

        await session.execute(
            text(
                "UPDATE public.cipher_officers "
                "SET is_active = :act, capacity_limit = :cap, department_code = :dc, updated_at = :now "
                "WHERE officer_id = :oid"
            ),
            {"act": new_active, "cap": new_cap, "dc": new_dept, "now": now_utc, "oid": officer_id},
        )
        await record_audit_event(
            session,
            event_type="officer_status_updated",
            actor_ref=scope.actor_ref,
            details={
                "officer_id": officer_id,
                "is_active": new_active,
                "capacity_limit": new_cap,
                "department_code": new_dept,
            },
        )
        await session.commit()
        return {
            "officer_id": officer_id,
            "is_active": new_active,
            "capacity_limit": new_cap,
            "department_code": new_dept,
            "updated_at": now_utc.isoformat(),
        }

    async def recommend_assignment(
        self,
        session: AsyncSession,
        scope: AdminScope,
        grievance_id: str,
    ) -> dict[str, Any]:
        """Return workload-aware ranked assignment recommendations for a grievance."""
        g_row = (
            await session.execute(
                text(
                    "SELECT grievance_id, domain_id, sensitivity_flag, priority_score, status "
                    "FROM public.grievances WHERE grievance_id = :gid"
                ),
                {"gid": grievance_id},
            )
        ).mappings().first()
        if not g_row:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Grievance not found.")
        dom = str(g_row["domain_id"]).strip().upper() if g_row.get("domain_id") else None
        is_sens = bool(g_row.get("sensitivity_flag")) or (dom in RESTRICTED_DOMAINS)
        if not scope.can_access_grievance_row(dom, bool(g_row.get("sensitivity_flag"))):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Grievance not found.")

        officers = await self.list_officers(session, scope, domain=None, active_only=True)
        candidates: list[dict[str, Any]] = []
        for off in officers:
            if off["approval_status"] != "APPROVED":
                continue
            if is_sens and not off["sensitive_clearance"]:
                continue
            dom_match = bool(dom and dom in off["allowed_domains"])
            # Require domain match unless officer has full multi-domain access (district admin)
            if dom and not dom_match and len(off["allowed_domains"]) < len(ALL_CIPHER_DOMAINS):
                continue
            cap = max(1, int(off["capacity_limit"] or DEFAULT_OFFICER_CAPACITY))
            load = int(off["active_caseload"])
            ratio = load / cap
            reasons: list[str] = []
            if dom_match:
                reasons.append(f"Matches {dom} domain")
            if is_sens:
                reasons.append("Cleared for sensitive cases")
            reasons.append(f"Current load {load}/{cap} active cases")
            candidates.append(
                {
                    "officer_id": off["officer_id"],
                    "identity_ref": off["identity_ref"],
                    "display_name": off["display_name"],
                    "department_code": off["department_code"],
                    "active_caseload": load,
                    "capacity_limit": cap,
                    "utilization_pct": round(ratio * 100.0, 1),
                    "is_domain_match": dom_match,
                    "sensitive_clearance": off["sensitive_clearance"],
                    "score": round((0.0 if dom_match else 0.5) + ratio, 4),
                    "reason": " · ".join(reasons),
                }
            )
        candidates.sort(key=lambda c: (0 if c["is_domain_match"] else 1, c["score"], c["display_name"].lower()))
        return {
            "grievance_id": grievance_id,
            "domain_id": dom,
            "sensitive_required": is_sens,
            "priority_score": float(g_row["priority_score"]) if g_row.get("priority_score") is not None else None,
            "recommendations": candidates[:5],
        }

    async def get_assignment_history(
        self,
        session: AsyncSession,
        scope: AdminScope,
        grievance_id: str,
    ) -> list[dict[str, Any]]:
        g_row = (
            await session.execute(
                text("SELECT domain_id, sensitivity_flag FROM public.grievances WHERE grievance_id = :gid"),
                {"gid": grievance_id},
            )
        ).mappings().first()
        if not g_row:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Grievance not found.")
        dom = str(g_row["domain_id"]).strip().upper() if g_row.get("domain_id") else None
        if not scope.can_access_grievance_row(dom, bool(g_row.get("sensitivity_flag"))):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Grievance not found.")

        rows = (
            await session.execute(
                text(
                    "SELECT event_type, actor_ref, details_json, created_at "
                    "FROM public.audit_events "
                    "WHERE grievance_id = :gid AND event_type = 'admin_assigned' "
                    "ORDER BY created_at DESC LIMIT 30"
                ),
                {"gid": grievance_id},
            )
        ).mappings().all()
        out: list[dict[str, Any]] = []
        for r in rows:
            dj = r.get("details_json")
            details = dj if isinstance(dj, dict) else {}
            if isinstance(dj, str):
                try:
                    parsed = json.loads(dj)
                    details = parsed if isinstance(parsed, dict) else {}
                except Exception:
                    details = {}
            out.append(
                {
                    "actor_ref": str(r["actor_ref"]),
                    "from_officer": details.get("from_officer"),
                    "to_officer": details.get("to_officer"),
                    "from_department": details.get("from_department"),
                    "to_department": details.get("to_department"),
                    "reason": details.get("reason"),
                    "created_at": r["created_at"].isoformat() if r.get("created_at") else None,
                }
            )
        return out

    async def update_department_routing(
        self,
        session: AsyncSession,
        scope: AdminScope,
        department_code: str,
        *,
        auto_assign_enabled: bool | None = None,
        max_officer_load: int | None = None,
    ) -> dict[str, Any]:
        """Persist configurable routing rules in departments_registry.config_json."""
        self._require_district_admin(scope)
        dc = department_code.strip().upper()
        row = (
            await session.execute(
                text("SELECT department_id, config_json FROM public.departments_registry WHERE department_id = :dc"),
                {"dc": dc},
            )
        ).mappings().first()
        if not row:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Department not found.")
        cfg = row["config_json"] if isinstance(row.get("config_json"), dict) else {}
        if isinstance(row.get("config_json"), str):
            try:
                parsed = json.loads(row["config_json"])
                cfg = parsed if isinstance(parsed, dict) else {}
            except Exception:
                cfg = {}
        if auto_assign_enabled is not None:
            cfg["auto_assign_enabled"] = bool(auto_assign_enabled)
        if max_officer_load is not None:
            cfg["max_officer_load"] = max(1, min(500, int(max_officer_load)))
        now_utc = datetime.now(timezone.utc)
        await session.execute(
            text(
                "UPDATE public.departments_registry "
                "SET config_json = CAST(:cfg AS jsonb), updated_at = :now "
                "WHERE department_id = :dc"
            ),
            {"cfg": json.dumps(cfg), "now": now_utc, "dc": dc},
        )
        await record_audit_event(
            session,
            event_type="department_routing_updated",
            actor_ref=scope.actor_ref,
            details={"department_code": dc, "auto_assign_enabled": cfg.get("auto_assign_enabled"), "max_officer_load": cfg.get("max_officer_load")},
        )
        await session.commit()
        return {"department_code": dc, "config": cfg, "updated_at": now_utc.isoformat()}

    async def auto_route_grievance(
        self,
        session: AsyncSession,
        scope: AdminScope,
        grievance_id: str,
        *,
        require_enabled_flag: bool = False,
    ) -> dict[str, Any]:
        """Automatically route an unassigned grievance to its verified dept & lowest-load cleared officer."""
        self._require_district_admin(scope)
        g_row = (
            await session.execute(
                text(
                    "SELECT grievance_id, conversation_id, domain_id, sensitivity_flag, status, provenance_json "
                    "FROM public.grievances WHERE grievance_id = :gid"
                ),
                {"gid": grievance_id},
            )
        ).mappings().first()
        if not g_row:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Grievance not found.")
        dom = str(g_row["domain_id"]).strip().upper() if g_row.get("domain_id") else None
        if not dom or dom not in CANONICAL_DEPARTMENTS:
            return {"grievance_id": grievance_id, "routed": False, "reason": "Domain unmapped or unassigned."}
        prov_raw = g_row.get("provenance_json")
        prov = prov_raw if isinstance(prov_raw, dict) else {}
        if isinstance(prov_raw, str):
            try:
                parsed = json.loads(prov_raw)
                prov = parsed if isinstance(parsed, dict) else {}
            except Exception:
                prov = {}
        if prov.get("assigned_officer"):
            return {"grievance_id": grievance_id, "routed": False, "reason": "Already assigned to an officer."}

        dept_code = CANONICAL_DEPARTMENTS[dom]["department_code"]
        if require_enabled_flag:
            d_reg = (
                await session.execute(
                    text("SELECT config_json FROM public.departments_registry WHERE department_id = :dc"),
                    {"dc": dept_code},
                )
            ).mappings().first()
            cfg = d_reg["config_json"] if (d_reg and isinstance(d_reg.get("config_json"), dict)) else {}
            if not cfg.get("auto_assign_enabled", False):
                return {"grievance_id": grievance_id, "routed": False, "reason": f"Auto-assign disabled for {dept_code}."}

        rec = await self.recommend_assignment(session, scope, grievance_id)
        if not rec["recommendations"]:
            return {"grievance_id": grievance_id, "routed": False, "reason": "No eligible active cleared officer available."}
        top = rec["recommendations"][0]
        if top["active_caseload"] >= top["capacity_limit"]:
            return {"grievance_id": grievance_id, "routed": False, "reason": "All eligible officers at capacity limit."}

        now_utc = datetime.now(timezone.utc)
        prov["assigned_officer"] = top["identity_ref"]
        prov["assigned_officer_label"] = top["display_name"]
        prov["assigned_department"] = dept_code
        prov["assigned_by"] = scope.actor_ref
        prov["assigned_at"] = now_utc.isoformat()
        await session.execute(
            text("UPDATE public.grievances SET provenance_json = :pj WHERE grievance_id = :gid"),
            {"pj": json.dumps(prov), "gid": grievance_id},
        )
        await record_audit_event(
            session,
            event_type="admin_assigned",
            conversation_id=str(g_row["conversation_id"]),
            grievance_id=grievance_id,
            actor_ref=scope.actor_ref,
            details={
                "from_officer": None,
                "to_officer": top["identity_ref"],
                "from_department": None,
                "to_department": dept_code,
                "reason": f"Auto-routed ({top['reason']})",
            },
        )
        await session.commit()
        return {
            "grievance_id": grievance_id,
            "routed": True,
            "department_code": dept_code,
            "assigned_officer": top["identity_ref"],
            "assigned_officer_label": top["display_name"],
            "reason": top["reason"],
        }

    async def auto_route_unassigned(
        self,
        session: AsyncSession,
        scope: AdminScope,
        *,
        limit: int = 20,
    ) -> dict[str, Any]:
        self._require_district_admin(scope)
        rows = (
            await session.execute(
                text(
                    "SELECT grievance_id FROM public.grievances "
                    "WHERE LOWER(status) NOT IN ('resolved', 'closed') "
                    "AND domain_id IS NOT NULL "
                    "ORDER BY COALESCE(priority_score, 0) DESC, created_at ASC "
                    "LIMIT :lim"
                ),
                {"lim": max(1, min(100, limit))},
            )
        ).scalars().all()
        routed = 0
        skipped = 0
        details: list[dict[str, Any]] = []
        for gid in rows:
            res = await self.auto_route_grievance(session, scope, str(gid), require_enabled_flag=True)
            if res["routed"]:
                routed += 1
            else:
                skipped += 1
            details.append(res)
        return {"checked": len(rows), "routed": routed, "skipped": skipped, "items": details[:20]}

    async def get_ops_health_signals(
        self,
        session: AsyncSession,
        scope: AdminScope,
    ) -> dict[str, Any]:
        """Detect overloaded officers, unassigned active cases, and stalled assignments (>48h)."""
        now_utc = datetime.now(timezone.utc)
        officers = await self.list_officers(session, scope)
        overloaded = [
            o for o in officers
            if (not o["is_active"] and o["active_caseload"] > 0)
            or o["active_caseload"] >= o["capacity_limit"]
        ]
        g_rows = (
            await session.execute(
                text(
                    "SELECT grievance_id, domain_id, status, sensitivity_flag, created_at, provenance_json "
                    "FROM public.grievances "
                    "WHERE LOWER(status) NOT IN ('resolved', 'closed')"
                )
            )
        ).mappings().all()
        unassigned = 0
        stalled: list[dict[str, Any]] = []
        for r in g_rows:
            dom = str(r["domain_id"]).upper() if r.get("domain_id") else None
            if not scope.can_access_grievance_row(dom, bool(r.get("sensitivity_flag"))):
                continue
            off, _ = _extract_provenance_officer(r.get("provenance_json"))
            if not off:
                unassigned += 1
                continue
            pj = r.get("provenance_json")
            prov = pj if isinstance(pj, dict) else {}
            if isinstance(pj, str):
                try:
                    parsed = json.loads(pj)
                    prov = parsed if isinstance(parsed, dict) else {}
                except Exception:
                    prov = {}
            assigned_at_raw = prov.get("assigned_at")
            if assigned_at_raw:
                try:
                    assigned_at = datetime.fromisoformat(str(assigned_at_raw).replace("Z", "+00:00"))
                    hours_since = (now_utc - assigned_at).total_seconds() / 3600.0
                    if hours_since > 48.0 and str(r["status"]).lower() in {"registered", "pending", "triaged"}:
                        stalled.append({"grievance_id": str(r["grievance_id"]), "assigned_officer": off, "stalled_hours": round(hours_since, 1)})
                except Exception:
                    pass
        return {
            "overloaded_or_unavailable_officers": [
                {"officer_id": o["officer_id"], "display_name": o["display_name"], "active_caseload": o["active_caseload"], "capacity_limit": o["capacity_limit"], "is_active": o["is_active"]}
                for o in overloaded
            ],
            "unassigned_active_grievances": unassigned,
            "stalled_assignments_count": len(stalled),
            "stalled_assignments": stalled[:15],
            "reassignment_needed": len(overloaded) > 0 or len(stalled) > 0,
            "checked_at": now_utc.isoformat(),
        }
