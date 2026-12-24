"""Server-side administrator authorization & domain scoping (Supabase Auth JWT).

Strictly derives role, allowed domains, sensitive clearance, jurisdiction, and
mutation rights from server-controlled Supabase `app_metadata` claims.
Never trusts client-supplied role, domain, department, or clearance headers.
"""

from __future__ import annotations

from dataclasses import dataclass

from fastapi import Depends, Header, HTTPException, Request, status

from app.citizen.auth import fetch_supabase_user

ALL_CIPHER_DOMAINS: tuple[str, ...] = (
    "CYBERCRIME",
    "ONLINE_FRAUD",
    "WOMEN_SAFETY",
    "CHILD_SAFETY",
)
RESTRICTED_DOMAINS: frozenset[str] = frozenset({"WOMEN_SAFETY", "CHILD_SAFETY"})
STANDARD_DOMAINS: frozenset[str] = frozenset({"CYBERCRIME", "ONLINE_FRAUD"})

ADMIN_DASHBOARD_ROLES: frozenset[str] = frozenset(
    {
        "admin",
        "district_admin",
        "cybercrime_admin",
        "online_fraud_admin",
        "women_safety_admin",
        "child_safety_admin",
        "supervisor",
        "intake_officer",
        "restricted_specialist",
        "auditor",
    }
)
ADMIN_MUTATION_ROLES: frozenset[str] = frozenset(
    {
        "admin",
        "district_admin",
        "cybercrime_admin",
        "online_fraud_admin",
        "women_safety_admin",
        "child_safety_admin",
        "supervisor",
        "restricted_specialist",
    }
)
DISTRICT_ADMIN_ROLES: frozenset[str] = frozenset({"admin", "district_admin"})
DOMAIN_ADMIN_PROFILES: dict[str, tuple[str, str, str, bool]] = {
    # role -> (domain, workspace_slug, profile_label, default_sensitive_clearance)
    "cybercrime_admin": ("CYBERCRIME", "cybercrime", "Cybercrime Administrator", False),
    "online_fraud_admin": ("ONLINE_FRAUD", "online-fraud", "Online Fraud Administrator", False),
    "women_safety_admin": ("WOMEN_SAFETY", "women-safety", "Women Safety Administrator", True),
    "child_safety_admin": ("CHILD_SAFETY", "child-safety", "Child Safety Administrator", True),
}


@dataclass(frozen=True, slots=True)
class AdminScope:
    """Authoritative server-verified administrator identity and access scope."""

    subject: str
    email: str
    display_name: str
    role: str
    allowed_domains: tuple[str, ...]
    sensitive_clearance: bool
    can_view_restricted_content: bool
    can_view_cross_domain_aggregates: bool
    can_mutate: bool
    is_read_only: bool
    department_code: str | None
    jurisdiction_scope: str | None
    workspace_slug: str = "district"
    profile_label: str = "Administrator"
    auth_source: str = "supabase_jwt"

    @property
    def actor_ref(self) -> str:
        return f"{self.role}:{self.subject}"

    def can_access_domain(self, domain_id: str | None) -> bool:
        if not domain_id:
            # Unclassified records (domain_id NULL) are visible only to cross-domain admins / auditors / triage supervisors
            return self.role in DISTRICT_ADMIN_ROLES or self.role == "auditor" or (
                self.role in {"supervisor", "intake_officer"}
                and set(STANDARD_DOMAINS).issubset(self.allowed_domains)
            )
        norm = domain_id.strip().upper()
        if norm in RESTRICTED_DOMAINS:
            return norm in self.allowed_domains and self.sensitive_clearance
        return norm in self.allowed_domains

    def can_access_grievance_row(
        self,
        domain_id: str | None,
        sensitivity_flag: bool,
        secondary_domains: list[str] | None = None,
    ) -> bool:
        if sensitivity_flag and not self.sensitive_clearance:
            return False

        all_domains: list[str] = []
        for raw_dom in (domain_id, *(secondary_domains or [])):
            if raw_dom and str(raw_dom).strip():
                norm = str(raw_dom).strip().upper()
                if norm not in all_domains:
                    all_domains.append(norm)

        if not all_domains:
            return self.can_access_domain(None)

        # Strictest-Clearance-Wins: if ANY associated domain (primary or secondary) is restricted,
        # enforce restricted-domain access + explicit sensitive_clearance=True.
        if any(d in RESTRICTED_DOMAINS for d in all_domains) and not self.sensitive_clearance:
            return False

        for d in all_domains:
            if d in RESTRICTED_DOMAINS:
                if not (d in self.allowed_domains and self.sensitive_clearance):
                    return False

        if domain_id and str(domain_id).strip():
            return self.can_access_domain(str(domain_id).strip().upper())
        return all(self.can_access_domain(d) for d in all_domains)


def default_redirect_path(scope: AdminScope) -> str:
    """Return the authorized default workspace URL for an authenticated administrator."""
    return f"/dashboard/admin?workspace={scope.workspace_slug}"


def _normalize_domain_list(raw: object) -> tuple[str, ...] | None:
    if raw is None:
        return None
    if isinstance(raw, str):
        items = [x.strip().upper() for x in raw.split(",") if x.strip()]
    elif isinstance(raw, (list, tuple, set)):
        items = [str(x).strip().upper() for x in raw if str(x).strip()]
    else:
        return None
    valid = tuple(d for d in ALL_CIPHER_DOMAINS if d in items)
    return valid


def resolve_admin_scope_from_user(user: dict) -> AdminScope:
    """Build an AdminScope strictly from a verified Supabase Auth user object."""
    sub = str(user.get("id") or "").strip()
    email = str(user.get("email") or "").strip().lower()
    if not sub or not email:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Verified administrator identity claims missing.",
        )

    if not (user.get("email_confirmed_at") or user.get("confirmed_at")):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Administrator email must be verified.",
        )

    app_metadata = user.get("app_metadata")
    if not isinstance(app_metadata, dict):
        app_metadata = {}

    user_metadata = user.get("user_metadata")
    if not isinstance(user_metadata, dict):
        user_metadata = {}

    role = str(app_metadata.get("cipher_role") or app_metadata.get("role") or "").strip().lower()
    if role not in ADMIN_DASHBOARD_ROLES:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Authenticated user does not hold an authorized CIPHER administrator role.",
        )

    raw_domains = _normalize_domain_list(
        app_metadata.get("cipher_domains") or app_metadata.get("allowed_domains")
    )
    explicit_clearance = app_metadata.get("cipher_sensitive_clearance")
    if explicit_clearance is None:
        explicit_clearance = app_metadata.get("sensitive_clearance")

    if role in DISTRICT_ADMIN_ROLES:
        allowed_domains = raw_domains if raw_domains is not None else ALL_CIPHER_DOMAINS
        # Admin holds cross-domain aggregate visibility; restricted content requires clearance flag
        # (defaults to True only if explicitly granted; unset defaults to False for safety).
        sensitive_clearance = bool(explicit_clearance) if explicit_clearance is not None else False
        can_view_agg = True
        workspace_slug = "district"
        profile_label = "District Administrator"
    elif role in DOMAIN_ADMIN_PROFILES:
        dom, slug, label, default_clear = DOMAIN_ADMIN_PROFILES[role]
        allowed_domains = (dom,)
        sensitive_clearance = (
            bool(explicit_clearance) if explicit_clearance is not None else default_clear
        )
        can_view_agg = False
        workspace_slug = slug
        profile_label = label
    elif role == "restricted_specialist":
        allowed_domains = (
            raw_domains if raw_domains is not None else tuple(sorted(RESTRICTED_DOMAINS))
        )
        sensitive_clearance = bool(explicit_clearance) if explicit_clearance is not None else True
        can_view_agg = False
        workspace_slug = "women-safety" if allowed_domains == ("WOMEN_SAFETY",) else (
            "child-safety" if allowed_domains == ("CHILD_SAFETY",) else "restricted"
        )
        profile_label = "Restricted Specialist"
    elif role == "auditor":
        allowed_domains = raw_domains if raw_domains is not None else tuple(sorted(STANDARD_DOMAINS))
        sensitive_clearance = bool(explicit_clearance) if explicit_clearance is not None else False
        can_view_agg = True
        workspace_slug = "auditor"
        profile_label = "Read-Only Auditor"
    else:
        # supervisor / intake_officer
        allowed_domains = raw_domains if raw_domains is not None else tuple(sorted(STANDARD_DOMAINS))
        sensitive_clearance = bool(explicit_clearance) if explicit_clearance is not None else False
        # Strip restricted domains if clearance is absent
        if not sensitive_clearance:
            allowed_domains = tuple(d for d in allowed_domains if d not in RESTRICTED_DOMAINS)
        can_view_agg = False
        workspace_slug = (
            "cybercrime"
            if allowed_domains == ("CYBERCRIME",)
            else ("online-fraud" if allowed_domains == ("ONLINE_FRAUD",) else "district")
        )
        profile_label = "Supervisor" if role == "supervisor" else "Intake Officer"

    if not allowed_domains and role not in DISTRICT_ADMIN_ROLES:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Administrator account has no authorized CIPHER domains.",
        )

    is_read_only = role == "auditor"
    can_mutate = role in ADMIN_MUTATION_ROLES and not is_read_only

    display_name = (
        str(
            app_metadata.get("display_name")
            or user_metadata.get("full_name")
            or user_metadata.get("name")
            or email.split("@", 1)[0]
        ).strip()
    )

    department_code = str(app_metadata.get("department_code") or "").strip() or None
    jurisdiction_scope = str(app_metadata.get("jurisdiction_scope") or "").strip() or None

    return AdminScope(
        subject=sub,
        email=email,
        display_name=display_name,
        role=role,
        allowed_domains=allowed_domains,
        sensitive_clearance=sensitive_clearance,
        can_view_restricted_content=sensitive_clearance,
        can_view_cross_domain_aggregates=can_view_agg,
        can_mutate=can_mutate,
        is_read_only=is_read_only,
        department_code=department_code,
        jurisdiction_scope=jurisdiction_scope,
        workspace_slug=workspace_slug,
        profile_label=profile_label,
    )


def resolve_admin_scope_from_local_user(user_row: dict[str, Any]) -> AdminScope:
    """Build an authoritative AdminScope from a verified local_auth_users record."""
    import json as _json

    role = str(user_row.get("role") or "").strip().lower()
    if role not in {"district_admin", "domain_admin"}:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Administrator role is required for this portal.",
        )
    raw_doms = user_row.get("allowed_domains_json") or "[]"
    try:
        parsed_doms = _json.loads(raw_doms) if isinstance(raw_doms, str) else list(raw_doms)
    except Exception:
        parsed_doms = []
    allowed = tuple(
        d for d in (str(x).strip().upper() for x in parsed_doms) if d in ALL_CIPHER_DOMAINS
    )
    if role == "district_admin" and not allowed:
        allowed = ALL_CIPHER_DOMAINS
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Administrator account has no assigned domains.",
        )
    return AdminScope(
        subject=str(user_row["user_id"]),
        email=str(user_row["email"]),
        display_name=str(user_row.get("full_name") or user_row["email"]),
        role=role,
        allowed_domains=allowed,
        sensitive_clearance=bool(user_row.get("sensitive_clearance", False)),
        can_view_restricted_content=False,
        can_view_cross_domain_aggregates=(role == "district_admin"),
        can_mutate=True,
        is_read_only=False,
        department_code=user_row.get("department_code") or None,
        jurisdiction_scope=user_row.get("jurisdiction_scope") or None,
        auth_source="local_dev_auth",
    )


async def require_admin_scope(
    request: Request,
    authorization: str | None = Header(default=None, alias="Authorization"),
) -> AdminScope:
    """Authenticate via local dev JWT (when explicitly enabled) or Supabase Auth JWT."""
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Administrator Bearer authentication required.",
        )
    token = authorization[7:].strip()
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Empty administrator Bearer token.",
        )

    settings = request.app.state.settings
    if getattr(settings, "is_local_auth_allowed", lambda: False)():
        from sqlalchemy import text as _text
        from app.local_auth.service import verify_local_access_token

        sf = request.app.state.session_factory
        async with sf() as session:
            verified = await verify_local_access_token(session, token, settings)
            row = (
                await session.execute(
                    _text(
                        "SELECT user_id, email, full_name, role, allowed_domains_json, "
                        "department_code, jurisdiction_scope, sensitive_clearance "
                        "FROM local_auth_users WHERE user_id = :uid"
                    ),
                    {"uid": str(verified["sub"])},
                )
            ).mappings().first()
        if row is None:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Administrator account not found.")
        return resolve_admin_scope_from_local_user(dict(row))

    user = await fetch_supabase_user(token, settings)
    return resolve_admin_scope_from_user(user)


async def require_admin_mutation(
    scope: AdminScope = Depends(require_admin_scope),
) -> AdminScope:
    """Require an administrator principal with explicit mutation rights (blocks auditors)."""
    if not scope.can_mutate or scope.is_read_only:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Read-only administrator role cannot perform triage mutations.",
        )
    return scope
