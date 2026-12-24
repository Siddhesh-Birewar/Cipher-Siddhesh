"""Transaction-scoped PostgreSQL NOBYPASSRLS runtime-role and actor-claim helper.

Aligns FastAPI and n8n database sessions with the RLS policies defined in
`alembic/versions/0027_evidence_rls_hardening.py`:
- `cipher_runtime`: least-privilege role for FastAPI application requests.
- `n8n_service`: least-privilege role for n8n extraction/intake workers.

SECURITY NOTES:
- PostgreSQL roles with `BYPASSRLS` (`postgres`, `service_role`) ALWAYS bypass
  Row Level Security, even when `FORCE ROW LEVEL SECURITY` is enabled.
  Production pools must connect via dedicated `NOBYPASSRLS` login roles and
  invoke `verify_non_bypass_role()` during startup/staging verification.
- On SQLite (used by isolated unit tests), activation/reset are explicit no-ops
  returning `False`; SQLite tests do NOT verify PostgreSQL RLS enforcement.
"""

from __future__ import annotations

import logging
import re
from collections.abc import AsyncIterator, Collection
from contextlib import asynccontextmanager
from dataclasses import dataclass
from typing import Any, Literal

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

logger = logging.getLogger("cipher.db.runtime_context")

DbRuntimeRole = Literal["cipher_runtime", "n8n_service"]

ALLOWED_DB_ROLES: frozenset[str] = frozenset({"cipher_runtime", "n8n_service"})
ALLOWED_ACTOR_ROLES: frozenset[str] = frozenset(
    {
        "citizen",
        "admin",
        "district_admin",
        "cybercrime_admin",
        "online_fraud_admin",
        "women_safety_admin",
        "child_safety_admin",
        "supervisor",
        "intake_officer",
        "investigator",
        "restricted_specialist",
        "auditor",
        "n8n_service",
    }
)
ALLOWED_DOMAINS: frozenset[str] = frozenset(
    {
        "CYBERCRIME",
        "ONLINE_FRAUD",
        "WOMEN_SAFETY",
        "CHILD_SAFETY",
    }
)

# Printable non-empty identifier allowing prefixes like `portal:<uuid>`, `admin:<sub>`,
# `n8n:worker-1`, or `telegram:<id>`, while rejecting whitespace, quotes, semicolons,
# backslashes, SQL comment sequences, and control/NUL characters.
_SAFE_ACTOR_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:@/-]{0,127}$")

# Static allowlisted role-switch statements (zero string interpolation).
_SET_LOCAL_ROLE_SQL = {
    "cipher_runtime": text("SET LOCAL ROLE cipher_runtime"),
    "n8n_service": text("SET LOCAL ROLE n8n_service"),
}

_SET_CLAIMS_SQL = text(
    "SELECT "
    "set_config('app.actor_role', :actor_role, true), "
    "set_config('app.actor_id', :actor_id, true), "
    "set_config('app.allowed_domains', :allowed_domains, true), "
    "set_config('app.sensitive_clearance', :sensitive_clearance, true)"
)

_RESET_CLAIMS_SQL = text(
    "SELECT "
    "set_config('app.actor_role', '', true), "
    "set_config('app.actor_id', '', true), "
    "set_config('app.allowed_domains', '', true), "
    "set_config('app.sensitive_clearance', 'false', true)"
)

_RESET_ROLE_SQL = text("RESET ROLE")

_VERIFY_NON_BYPASS_SQL = text(
    "SELECT current_user AS current_user, session_user AS session_user, "
    "r.rolsuper AS rolsuper, r.rolbypassrls AS rolbypassrls "
    "FROM pg_roles r WHERE r.rolname = current_user"
)


@dataclass(frozen=True, slots=True)
class RuntimeActorContext:
    """Validated actor identity & scope bound to a single DB transaction."""

    role: str
    actor_id: str
    allowed_domains: tuple[str, ...] = ()
    sensitive_clearance: bool = False
    db_role: DbRuntimeRole = "cipher_runtime"

    def __post_init__(self) -> None:
        if not isinstance(self.role, str):
            raise ValueError("Actor role must be a string.")
        norm_role = self.role.strip().lower()
        if norm_role not in ALLOWED_ACTOR_ROLES:
            raise ValueError(f"Unsupported runtime actor role: {norm_role!r}")

        if not isinstance(self.db_role, str):
            raise ValueError("Database runtime role must be a string.")
        norm_db_role = self.db_role.strip().lower()
        if norm_db_role not in ALLOWED_DB_ROLES:
            raise ValueError(f"Unsupported database runtime role: {norm_db_role!r}")

        if (norm_role == "n8n_service") != (norm_db_role == "n8n_service"):
            raise ValueError(
                "Strict role separation violation: role='n8n_service' must use "
                "db_role='n8n_service', and FastAPI actor roles must use db_role='cipher_runtime'."
            )

        if not isinstance(self.actor_id, str):
            raise ValueError("actor_id must be a string.")
        norm_actor_id = self.actor_id.strip()
        if (
            not norm_actor_id
            or "--" in norm_actor_id
            or "/*" in norm_actor_id
            or "*/" in norm_actor_id
            or not _SAFE_ACTOR_ID_RE.fullmatch(norm_actor_id)
        ):
            raise ValueError("actor_id is empty or contains disallowed characters.")

        if not isinstance(self.sensitive_clearance, bool):
            raise ValueError("sensitive_clearance must be a boolean.")

        norm_domains: list[str] = []
        if isinstance(self.allowed_domains, (str, bytes)):
            raise ValueError("allowed_domains must be a sequence/tuple of domain codes, not a string.")
        for raw_dom in self.allowed_domains:
            if not isinstance(raw_dom, str):
                raise ValueError("Each allowed_domains entry must be a string.")
            dom = raw_dom.strip().upper()
            if dom not in ALLOWED_DOMAINS:
                raise ValueError(f"Unsupported domain code in allowed_domains: {dom!r}")
            if dom not in norm_domains:
                norm_domains.append(dom)

        object.__setattr__(self, "role", norm_role)
        object.__setattr__(self, "actor_id", norm_actor_id)
        object.__setattr__(self, "allowed_domains", tuple(norm_domains))
        object.__setattr__(self, "db_role", norm_db_role)


def build_n8n_service_context(worker_id: str = "worker") -> RuntimeActorContext:
    """Build a least-privilege RuntimeActorContext for n8n extraction/intake workers."""
    cleaned = (worker_id or "").strip()
    if not cleaned:
        raise ValueError("n8n worker_id must be non-empty.")
    actor_id = cleaned if cleaned.startswith("n8n:") else f"n8n:{cleaned}"
    return RuntimeActorContext(
        role="n8n_service",
        actor_id=actor_id,
        allowed_domains=(),
        sensitive_clearance=False,
        db_role="n8n_service",
    )


def _get_dialect_name(session: AsyncSession | None) -> str | None:
    if session is None:
        return None
    bind = getattr(session, "bind", None)
    if bind is None:
        get_bind = getattr(session, "get_bind", None)
        if callable(get_bind):
            try:
                bind = get_bind()
            except Exception:
                bind = None
    dialect = getattr(bind, "dialect", None)
    name = getattr(dialect, "name", None)
    return str(name).lower() if name else None


async def activate_db_runtime_context(session: AsyncSession, ctx: RuntimeActorContext) -> bool:
    """Transactionally switch to a NOBYPASSRLS DB role and bind actor claims.

    Returns `True` on PostgreSQL when context was applied, or `False` on non-PostgreSQL
    dialects (e.g. SQLite unit tests). Fails closed on invalid `ctx`.
    """
    if not isinstance(ctx, RuntimeActorContext):
        raise TypeError("ctx must be a validated RuntimeActorContext instance.")
    if ctx.db_role not in _SET_LOCAL_ROLE_SQL:
        raise ValueError(f"Unsupported database runtime role: {ctx.db_role!r}")

    if _get_dialect_name(session) != "postgresql":
        return False

    await session.execute(_SET_LOCAL_ROLE_SQL[ctx.db_role])
    await session.execute(
        _SET_CLAIMS_SQL,
        {
            "actor_role": ctx.role,
            "actor_id": ctx.actor_id,
            "allowed_domains": ",".join(ctx.allowed_domains),
            "sensitive_clearance": "true" if ctx.sensitive_clearance else "false",
        },
    )
    return True


async def reset_db_runtime_context(session: AsyncSession) -> bool:
    """Clear transaction-local actor claims and reset PostgreSQL session role.

    Returns `True` on PostgreSQL when reset executed, or `False` on non-PostgreSQL dialects.
    """
    if _get_dialect_name(session) != "postgresql":
        return False

    await session.execute(_RESET_CLAIMS_SQL)
    await session.execute(_RESET_ROLE_SQL)
    return True


@asynccontextmanager
async def scoped_runtime_session(
    session_factory: async_sessionmaker[AsyncSession],
    ctx: RuntimeActorContext,
) -> AsyncIterator[AsyncSession]:
    """Open an AsyncSession bound to a transaction-scoped RuntimeActorContext.

    Guarantees rollback of uncommitted work and role/claim cleanup before returning
    a connection to the pool so actor context cannot leak across requests.
    """
    if not isinstance(ctx, RuntimeActorContext):
        raise TypeError("ctx must be a validated RuntimeActorContext instance.")

    async with session_factory() as session:
        activated = False
        rolled_back = False
        try:
            activated = await activate_db_runtime_context(session, ctx)
            yield session
        except BaseException:
            rolled_back = True
            await session.rollback()
            raise
        finally:
            if not rolled_back and session.in_transaction():
                await session.rollback()
            if activated:
                try:
                    await reset_db_runtime_context(session)
                except Exception as exc:  # pragma: no cover - defensive pool cleanup logging
                    logger.warning("Failed to reset DB runtime context during cleanup: %s", exc)
                    try:
                        await session.rollback()
                    except Exception:
                        pass


async def verify_non_bypass_role(
    session: AsyncSession,
    *,
    allowed_roles: Collection[str] | None = None,
) -> dict[str, Any]:
    """Verify the active PostgreSQL identity is neither SUPERUSER nor BYPASSRLS.

    On non-PostgreSQL dialects (SQLite), returns `verified=False` honestly without
    claiming RLS enforcement. On PostgreSQL, raises `RuntimeError` (fail closed)
    if `rolsuper` or `rolbypassrls` is True or if `current_user` is not allowlisted.
    """
    dialect = _get_dialect_name(session)
    if dialect != "postgresql":
        return {
            "verified": False,
            "dialect": dialect or "unknown",
            "reason": "non_postgresql_dialect",
        }

    row = (await session.execute(_VERIFY_NON_BYPASS_SQL)).mappings().first()
    if row is None:
        raise RuntimeError("Could not inspect current_user in pg_roles.")

    current_user = str(row["current_user"])
    session_user = str(row["session_user"])
    rolsuper = bool(row["rolsuper"])
    rolbypassrls = bool(row["rolbypassrls"])

    if rolsuper or rolbypassrls:
        raise RuntimeError(
            f"Database role {current_user!r} has elevated privileges "
            f"(rolsuper={rolsuper}, rolbypassrls={rolbypassrls}); RLS cannot be enforced."
        )

    if allowed_roles is not None:
        allowed_norm = {str(r).strip() for r in allowed_roles if str(r).strip()}
        if current_user not in allowed_norm:
            raise RuntimeError(
                f"Database role {current_user!r} is not in allowed runtime roles."
            )

    return {
        "verified": True,
        "dialect": "postgresql",
        "current_user": current_user,
        "session_user": session_user,
        "rolsuper": False,
        "rolbypassrls": False,
    }
