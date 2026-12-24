"""Local development authentication service backed by PostgreSQL (`local_auth_*` tables).

Security guarantees:
- Permitted ONLY when `AUTH_PROVIDER=local` AND `APP_ENV in {'development', 'test'}`.
- Passwords hashed with Argon2id (`argon2.PasswordHasher`). Never stores plaintext passwords.
- Opaque refresh tokens stored solely as SHA-256 hashes with `family_id` reuse detection.
- HS256 JWTs signed with an explicit local key (ephemeral CSPRNG if env unset), scoped with
  `iss="cipher-local-auth"`, `aud="cipher-local"`, `typ="access"`, `jti`, `sub`, `role`, `exp`.
- Public citizen registration strictly enforces `role="citizen"`.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import time
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError
from fastapi import HTTPException, status
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings

LOCAL_ISSUER = "cipher-local-auth"
LOCAL_AUDIENCE = "cipher-local"
ALLOWED_ROLES: frozenset[str] = frozenset(
    {"citizen", "officer", "district_admin", "domain_admin", "cross_department_admin", "app_admin", "developer"}
)

_PH = PasswordHasher()
_EPHEMERAL_SECRET: bytes = secrets.token_bytes(32)


def assert_local_auth_enabled(settings: Settings) -> None:
    """Fail closed unless AUTH_PROVIDER=local AND APP_ENV in {development, test}."""
    env = (settings.app_env or "").strip().lower()
    if settings.auth_provider != "local":
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Local authentication provider is not enabled.",
        )
    if env not in {"development", "test"}:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Local authentication provider is prohibited outside development/test.",
        )


def _jwt_key(settings: Settings) -> bytes:
    raw = settings.local_auth_jwt_secret
    if raw is not None:
        val = raw.get_secret_value().strip()
        if val:
            return hashlib.sha256(val.encode("utf-8")).digest()
    return _EPHEMERAL_SECRET


def hash_password(password: str) -> str:
    return _PH.hash(password)


def verify_password(password_hash: str, password: str) -> bool:
    try:
        return bool(_PH.verify(password_hash, password))
    except (VerifyMismatchError, InvalidHashError):
        return False


def hash_refresh_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def _b64u_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64u_decode(data: str) -> bytes:
    pad = "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode((data + pad).encode("ascii"))


def issue_local_access_token(
    *,
    user: dict[str, Any],
    settings: Settings,
    ttl_seconds: int | None = None,
) -> tuple[str, str, int]:
    """Return `(jwt_token, jti, exp_epoch)`."""
    now = int(time.time())
    ttl = int(ttl_seconds if ttl_seconds is not None else settings.local_auth_access_ttl_seconds)
    exp = now + ttl
    jti = f"ljti-{uuid.uuid4().hex}"
    header = {"alg": "HS256", "typ": "JWT"}
    payload = {
        "iss": LOCAL_ISSUER,
        "aud": LOCAL_AUDIENCE,
        "typ": "access",
        "sub": str(user["user_id"]),
        "jti": jti,
        "email": str(user["email"]),
        "name": str(user["full_name"]),
        "role": str(user["role"]),
        "iat": now,
        "exp": exp,
    }
    h_b64 = _b64u_encode(json.dumps(header, separators=(",", ":")).encode("utf-8"))
    p_b64 = _b64u_encode(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
    signing_input = f"{h_b64}.{p_b64}".encode("ascii")
    sig = hmac.new(_jwt_key(settings), signing_input, hashlib.sha256).digest()
    return f"{h_b64}.{p_b64}.{_b64u_encode(sig)}", jti, exp


def decode_local_access_token(token: str, settings: Settings) -> dict[str, Any]:
    """Synchronously verify HS256 signature, issuer, audience, type, subject, jti, and expiry."""
    parts = token.split(".")
    if len(parts) != 3:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token format.")
    h_b64, p_b64, s_b64 = parts
    try:
        header = json.loads(_b64u_decode(h_b64).decode("utf-8"))
        payload = json.loads(_b64u_decode(p_b64).decode("utf-8"))
        sig = _b64u_decode(s_b64)
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Malformed access token.") from exc

    if header.get("alg") != "HS256":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Unsupported token algorithm.")
    expected = hmac.new(_jwt_key(settings), f"{h_b64}.{p_b64}".encode("ascii"), hashlib.sha256).digest()
    if not hmac.compare_digest(sig, expected):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token signature.")
    if payload.get("iss") != LOCAL_ISSUER or payload.get("aud") != LOCAL_AUDIENCE:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token issuer or audience.")
    if payload.get("typ") != "access":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token type.")
    if not payload.get("sub") or not payload.get("jti") or not payload.get("role"):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing required token claims.")
    if int(payload.get("exp", 0)) < int(time.time()):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Access token has expired.")
    return payload


async def verify_local_access_token(
    session: AsyncSession,
    token: str,
    settings: Settings,
) -> dict[str, Any]:
    """Verify JWT claims plus persistent JTI revocation and active user status."""
    assert_local_auth_enabled(settings)
    payload = decode_local_access_token(token, settings)
    jti = str(payload["jti"])
    sub = str(payload["sub"])
    rev = (
        await session.execute(
            text("SELECT 1 FROM local_auth_revoked_jti WHERE jti = :jti"),
            {"jti": jti},
        )
    ).scalar()
    if rev:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Access token has been revoked.")
    user = (
        await session.execute(
            text(
                "SELECT user_id, email, full_name, role, is_active, email_verified "
                "FROM local_auth_users WHERE user_id = :uid"
            ),
            {"uid": sub},
        )
    ).mappings().first()
    if user is None or not user["is_active"]:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Account is inactive or not found.")
    return {**payload, "user": dict(user)}


async def create_user(
    session: AsyncSession,
    *,
    email: str,
    full_name: str,
    password: str,
    role: str = "citizen",
    allowed_domains: list[str] | None = None,
    department_code: str | None = None,
    jurisdiction_scope: str | None = None,
    sensitive_clearance: bool = False,
) -> dict[str, Any]:
    clean_email = (email or "").strip().lower()
    if not clean_email or "@" not in clean_email:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Valid email is required.")
    clean_name = (full_name or "").strip()
    if len(clean_name) < 2:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Full name is required.")
    if len(password or "") < 8:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Password must be at least 8 characters.",
        )
    clean_role = (role or "citizen").strip().lower()
    if clean_role not in ALLOWED_ROLES:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Invalid role.")

    existing = (
        await session.execute(
            text("SELECT user_id FROM local_auth_users WHERE email = :email"),
            {"email": clean_email},
        )
    ).scalar()
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="An account with this email already exists.")

    uid = f"lusr-{uuid.uuid4().hex[:16]}"
    now = datetime.now(timezone.utc)
    pw_hash = hash_password(password)
    domains_json = json.dumps(list(allowed_domains or []))
    await session.execute(
        text(
            """
            INSERT INTO local_auth_users
                (user_id, email, full_name, role, password_hash, allowed_domains_json,
                 department_code, jurisdiction_scope, sensitive_clearance, is_active,
                 email_verified, created_at, updated_at)
            VALUES
                (:uid, :email, :name, :role, :ph, :doms,
                 :dept, :jur, :sens, TRUE, TRUE, :ts, :ts)
            """
        ),
        {
            "uid": uid,
            "email": clean_email,
            "name": clean_name,
            "role": clean_role,
            "ph": pw_hash,
            "doms": domains_json,
            "dept": department_code,
            "jur": jurisdiction_scope,
            "sens": bool(sensitive_clearance),
            "ts": now,
        },
    )
    return {
        "user_id": uid,
        "email": clean_email,
        "full_name": clean_name,
        "role": clean_role,
        "email_verified": True,
    }


async def issue_session_pair(
    session: AsyncSession,
    *,
    user: dict[str, Any],
    settings: Settings,
    family_id: str | None = None,
) -> dict[str, Any]:
    access_token, jti, exp_epoch = issue_local_access_token(user=user, settings=settings)
    raw_refresh = f"lrt_{secrets.token_urlsafe(36)}"
    rt_id = f"lrtid-{uuid.uuid4().hex[:16]}"
    fam_id = family_id or f"lfam-{uuid.uuid4().hex[:16]}"
    now = datetime.now(timezone.utc)
    rt_exp = now + timedelta(seconds=settings.local_auth_refresh_ttl_seconds)

    await session.execute(
        text(
            """
            INSERT INTO local_auth_refresh_tokens
                (token_id, user_id, token_hash, family_id, expires_at, created_at)
            VALUES (:tid, :uid, :th, :fid, :exp, :ts)
            """
        ),
        {
            "tid": rt_id,
            "uid": str(user["user_id"]),
            "th": hash_refresh_token(raw_refresh),
            "fid": fam_id,
            "exp": rt_exp,
            "ts": now,
        },
    )
    return {
        "access_token": access_token,
        "refresh_token": raw_refresh,
        "token_type": "bearer",
        "expires_at": exp_epoch,
        "expires_in": int(settings.local_auth_access_ttl_seconds),
        "jti": jti,
        "token_id": rt_id,
        "user": {
            "id": str(user["user_id"]),
            "user_id": str(user["user_id"]),
            "email": str(user["email"]),
            "full_name": str(user["full_name"]),
            "role": str(user["role"]),
            "email_confirmed_at": now.isoformat(),
        },
    }


async def rotate_refresh_token(
    session: AsyncSession,
    *,
    raw_refresh: str,
    settings: Settings,
) -> dict[str, Any]:
    """Rotate refresh token. Reusing a revoked/replaced token revokes the entire family."""
    now = datetime.now(timezone.utc)
    th = hash_refresh_token(raw_refresh or "")
    row = (
        await session.execute(
            text(
                """
                SELECT token_id, user_id, family_id, expires_at, revoked_at, replaced_by_token_id
                FROM local_auth_refresh_tokens
                WHERE token_hash = :th
                """
            ),
            {"th": th},
        )
    ).mappings().first()
    if row is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid refresh token.")

    fam_id = str(row["family_id"])
    uid = str(row["user_id"])
    if row["revoked_at"] is not None or row["replaced_by_token_id"] is not None:
        # Refresh-token reuse detected: revoke entire session family immediately.
        await session.execute(
            text(
                "UPDATE local_auth_refresh_tokens SET revoked_at = :now "
                "WHERE family_id = :fid AND revoked_at IS NULL"
            ),
            {"now": now, "fid": fam_id},
        )
        await session.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token reuse detected; session family revoked.",
        )

    exp_at = row["expires_at"]
    if isinstance(exp_at, str):
        exp_at = datetime.fromisoformat(exp_at.replace("Z", "+00:00"))
    if exp_at.tzinfo is None:
        exp_at = exp_at.replace(tzinfo=timezone.utc)
    if exp_at <= now:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Refresh token has expired.")

    user = (
        await session.execute(
            text("SELECT user_id, email, full_name, role, is_active FROM local_auth_users WHERE user_id = :uid"),
            {"uid": uid},
        )
    ).mappings().first()
    if user is None or not user["is_active"]:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Account is inactive.")

    new_pair = await issue_session_pair(session, user=dict(user), settings=settings, family_id=fam_id)
    await session.execute(
        text(
            """
            UPDATE local_auth_refresh_tokens
            SET revoked_at = :now, replaced_by_token_id = :next_id
            WHERE token_id = :old_id
            """
        ),
        {"now": now, "next_id": new_pair["token_id"], "old_id": str(row["token_id"])},
    )
    return new_pair


async def revoke_session(
    session: AsyncSession,
    *,
    access_token: str | None,
    refresh_token: str | None,
    settings: Settings,
) -> None:
    now = datetime.now(timezone.utc)
    if access_token:
        try:
            payload = decode_local_access_token(access_token, settings)
            exp_dt = datetime.fromtimestamp(int(payload["exp"]), tz=timezone.utc)
            await session.execute(
                text(
                    """
                    INSERT INTO local_auth_revoked_jti (jti, user_id, expires_at, revoked_at)
                    VALUES (:jti, :uid, :exp, :ts)
                    ON CONFLICT (jti) DO NOTHING
                    """
                ),
                {"jti": str(payload["jti"]), "uid": str(payload["sub"]), "exp": exp_dt, "ts": now},
            )
        except HTTPException:
            pass
    if refresh_token:
        th = hash_refresh_token(refresh_token)
        row = (
            await session.execute(
                text("SELECT family_id FROM local_auth_refresh_tokens WHERE token_hash = :th"),
                {"th": th},
            )
        ).mappings().first()
        if row is not None:
            await session.execute(
                text(
                    "UPDATE local_auth_refresh_tokens SET revoked_at = :now "
                    "WHERE family_id = :fid AND revoked_at IS NULL"
                ),
                {"now": now, "fid": str(row["family_id"])},
            )
