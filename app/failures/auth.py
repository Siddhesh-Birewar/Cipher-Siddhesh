"""Server-side verified human operator authentication & authorization (Phase 2.9.1)."""

from __future__ import annotations

from dataclasses import dataclass

from fastapi import Depends, Header, HTTPException, Request, status

from app.citizen.auth import fetch_supabase_user

OPERATOR_READ_ROLES = frozenset({"admin", "supervisor", "intake_officer"})
OPERATOR_MUTATION_ROLES = frozenset({"admin", "supervisor"})
OPERATOR_DASHBOARD_ROLES = frozenset({"admin", "supervisor", "intake_officer", "restricted_specialist"})


@dataclass(frozen=True, slots=True)
class OperatorPrincipal:
    """Verified human operator identity derived strictly from server-side auth claims."""

    subject: str
    email: str
    role: str
    auth_source: str = "supabase_jwt"

    @property
    def actor_ref(self) -> str:
        return f"{self.role}:{self.subject}"


async def _verify_operator_bearer(
    request: Request,
    authorization: str | None = Header(default=None, alias="Authorization"),
) -> OperatorPrincipal:
    """Verify a human operator via Supabase Auth JWT; never trust custom role/operator headers."""
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Human operator Bearer authentication required.",
        )

    token = authorization[7:].strip()
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Empty operator Bearer token.",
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
                        "SELECT user_id, email, role, email_verified, is_active "
                        "FROM local_auth_users WHERE user_id = :uid"
                    ),
                    {"uid": str(verified["sub"])},
                )
            ).mappings().first()
        if row is None or not bool(row["is_active"]):
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Operator account not found or inactive.")
        if not bool(row["email_verified"]):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Operator email must be verified.")
        raw_role = str(row["role"] or "").strip().lower()
        role_map = {
            "app_admin": "admin",
            "cross_department_admin": "admin",
            "district_admin": "admin",
            "domain_admin": "supervisor",
            "officer": "intake_officer",
        }
        mapped_role = role_map.get(raw_role, raw_role)
        if mapped_role not in OPERATOR_DASHBOARD_ROLES:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Authenticated user does not hold an authorized CIPHER operator role.",
            )
        return OperatorPrincipal(
            subject=str(row["user_id"]),
            email=str(row["email"]).lower(),
            role=mapped_role,
            auth_source="local_auth",
        )

    user = await fetch_supabase_user(token, settings)

    sub = str(user.get("id") or "").strip()
    email = str(user.get("email") or "").strip().lower()
    if not sub or not email:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Verified operator identity claims missing.",
        )

    if not (user.get("email_confirmed_at") or user.get("confirmed_at")):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Operator email must be verified.",
        )

    # Role must come strictly from server-controlled app_metadata, never user_metadata or headers
    app_metadata = user.get("app_metadata")
    if not isinstance(app_metadata, dict):
        app_metadata = {}
    role = str(app_metadata.get("cipher_role") or app_metadata.get("role") or "").strip().lower()
    if role not in OPERATOR_DASHBOARD_ROLES:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Authenticated user does not hold an authorized CIPHER operator role.",
        )

    return OperatorPrincipal(subject=sub, email=email, role=role)


async def require_dashboard_operator(
    principal: OperatorPrincipal = Depends(_verify_operator_bearer),
) -> OperatorPrincipal:
    """Require an authenticated operator with dashboard intelligence read access."""
    if principal.role not in OPERATOR_DASHBOARD_ROLES:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Authorized CIPHER officer/admin role required.",
        )
    return principal


async def require_operator_read(
    principal: OperatorPrincipal = Depends(_verify_operator_bearer),
) -> OperatorPrincipal:
    """Require an authenticated operator with read permission (intake_officer, supervisor, admin)."""
    if principal.role not in OPERATOR_READ_ROLES:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Operator read role required.",
        )
    return principal


async def require_operator_mutation(
    principal: OperatorPrincipal = Depends(_verify_operator_bearer),
) -> OperatorPrincipal:
    """Require an authenticated operator with mutation permission (supervisor or admin)."""
    if principal.role not in OPERATOR_MUTATION_ROLES:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Supervisor or admin role required for operator failure mutations.",
        )
    return principal
