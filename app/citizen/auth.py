"""Citizen session token signing, Supabase Auth verification, and FastAPI auth dependency."""

import asyncio
import base64
import hashlib
import hmac
import json
import logging
import time
from typing import Any

import httpx
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec, padding, rsa
from cryptography.hazmat.primitives.asymmetric.utils import encode_dss_signature
from fastapi import Depends, Header, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings
from app.db.models import CitizenPortalProfileRecord, CitizenProfileRecord

logger = logging.getLogger(__name__)
_DEFAULT_TOKEN_TTL_SECONDS = 8 * 3600
_TOKEN_CACHE: dict[str, tuple[float, dict[str, Any]]] = {}
_JWKS_CACHE: dict[str, tuple[float, dict[str, dict[str, Any]]]] = {}
_HTTP_CLIENT: httpx.AsyncClient | None = None
_AUTH_LOCKS: dict[str, asyncio.Lock] = {}
_JWKS_LOCK = asyncio.Lock()


def _get_supabase_http_client() -> httpx.AsyncClient:
    """Reuse a persistent HTTP keep-alive pool for Supabase Auth requests."""
    global _HTTP_CLIENT
    if _HTTP_CLIENT is None or _HTTP_CLIENT.is_closed:
        _HTTP_CLIENT = httpx.AsyncClient(
            timeout=10.0,
            limits=httpx.Limits(max_keepalive_connections=10, max_connections=25),
        )
    return _HTTP_CLIENT


def _b64url_decode(segment: str) -> bytes:
    padded = segment + "=" * (-len(segment) % 4)
    return base64.urlsafe_b64decode(padded.encode("ascii"))


async def _get_jwks_map(supabase_url: str) -> dict[str, dict[str, Any]]:
    base = supabase_url.rstrip("/")
    now = time.time()
    cached = _JWKS_CACHE.get(base)
    if cached and cached[0] > now:
        return cached[1]
    async with _JWKS_LOCK:
        cached = _JWKS_CACHE.get(base)
        if cached and cached[0] > time.time():
            return cached[1]
        client = _get_supabase_http_client()
        try:
            resp = await client.get(f"{base}/auth/v1/.well-known/jwks.json")
            if resp.status_code == 200:
                keys = resp.json().get("keys") or []
                by_kid = {
                    str(k["kid"]): k for k in keys if isinstance(k, dict) and k.get("kid")
                }
                _JWKS_CACHE[base] = (time.time() + 3600.0, by_kid)
                return by_kid
        except httpx.HTTPError as exc:
            logger.debug("Supabase JWKS fetch skipped (%s)", type(exc).__name__)
    return cached[1] if cached else {}


def _verify_jwt_with_jwk(
    *,
    header_b64: str,
    payload_b64: str,
    sig_bytes: bytes,
    alg: str,
    jwk: dict[str, Any],
) -> bool:
    signing_input = f"{header_b64}.{payload_b64}".encode("ascii")
    kty = str(jwk.get("kty") or "").upper()
    try:
        if alg == "ES256" and kty == "EC":
            x_val = int.from_bytes(_b64url_decode(jwk["x"]), "big")
            y_val = int.from_bytes(_b64url_decode(jwk["y"]), "big")
            pub_ec = ec.EllipticCurvePublicNumbers(x_val, y_val, ec.SECP256R1()).public_key()
            if len(sig_bytes) != 64:
                return False
            r_val = int.from_bytes(sig_bytes[:32], "big")
            s_val = int.from_bytes(sig_bytes[32:], "big")
            der_sig = encode_dss_signature(r_val, s_val)
            pub_ec.verify(der_sig, signing_input, ec.ECDSA(hashes.SHA256()))
            return True
        if alg == "RS256" and kty == "RSA":
            n_val = int.from_bytes(_b64url_decode(jwk["n"]), "big")
            e_val = int.from_bytes(_b64url_decode(jwk["e"]), "big")
            pub_rsa = rsa.RSAPublicNumbers(e_val, n_val).public_key()
            pub_rsa.verify(sig_bytes, signing_input, padding.PKCS1v15(), hashes.SHA256())
            return True
    except (InvalidSignature, KeyError, ValueError, TypeError):
        return False
    return False


async def _try_verify_supabase_jwt_locally(
    access_token: str,
    settings: Settings,
) -> dict[str, Any] | None:
    """Attempt fast local JWKS signature verification for ES256/RS256 Supabase JWTs."""
    if access_token.count(".") != 2 or not settings.supabase_url:
        return None
    try:
        header_b64, payload_b64, sig_b64 = access_token.split(".", 2)
        header = json.loads(_b64url_decode(header_b64).decode("utf-8"))
        claims = json.loads(_b64url_decode(payload_b64).decode("utf-8"))
        sig_bytes = _b64url_decode(sig_b64)
    except Exception:
        return None

    alg = str(header.get("alg") or "").upper()
    kid = str(header.get("kid") or "")
    if alg not in {"ES256", "RS256"} or not kid:
        return None

    now = time.time()
    exp = claims.get("exp")
    if isinstance(exp, (int, float)) and exp <= now:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Supabase access token has expired.",
        )
    nbf = claims.get("nbf")
    if isinstance(nbf, (int, float)) and nbf > now + 30:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Supabase access token is not yet valid.",
        )

    jwks_map = await _get_jwks_map(settings.supabase_url)
    jwk = jwks_map.get(kid)
    if not jwk:
        return None
    if not _verify_jwt_with_jwk(
        header_b64=header_b64,
        payload_b64=payload_b64,
        sig_bytes=sig_bytes,
        alg=alg,
        jwk=jwk,
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid Supabase access token signature.",
        )

    sub = str(claims.get("sub") or "").strip()
    email = str(claims.get("email") or "").strip().lower()
    user_meta = claims.get("user_metadata") if isinstance(claims.get("user_metadata"), dict) else {}
    app_meta = claims.get("app_metadata") if isinstance(claims.get("app_metadata"), dict) else {}
    email_verified = bool(claims.get("email_verified") or user_meta.get("email_verified"))
    if not sub or not email or not email_verified:
        return None

    return {
        "id": sub,
        "email": email,
        "email_confirmed_at": claims.get("email_confirmed_at") or "jwt_verified",
        "confirmed_at": claims.get("confirmed_at") or "jwt_verified",
        "app_metadata": app_meta,
        "user_metadata": user_meta,
        "aud": claims.get("aud"),
        "role": claims.get("role"),
    }


def _signing_key(settings: Settings) -> bytes:
    secret = settings.get_evidence_signing_secret()
    return hashlib.sha256(secret.encode("utf-8")).digest()


def issue_citizen_session_token(
    *,
    citizen_id: str,
    email: str,
    settings: Settings,
    ttl_seconds: int = _DEFAULT_TOKEN_TTL_SECONDS,
) -> str:
    payload = {
        "sub": citizen_id,
        "email": email,
        "exp": int(time.time()) + ttl_seconds,
    }
    body = base64.urlsafe_b64encode(json.dumps(payload, separators=(",", ":")).encode("utf-8")).decode("ascii")
    sig = hmac.new(_signing_key(settings), body.encode("ascii"), hashlib.sha256).hexdigest()
    return f"{body}.{sig}"


def verify_citizen_session_token(token: str, settings: Settings) -> dict[str, Any]:
    try:
        body, sig = token.split(".", 1)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid session token format.") from exc

    expected_sig = hmac.new(_signing_key(settings), body.encode("ascii"), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(sig, expected_sig):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid session signature.")

    try:
        padded = body + "=" * (-len(body) % 4)
        payload = json.loads(base64.urlsafe_b64decode(padded.encode("ascii")).decode("utf-8"))
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Malformed session payload.") from exc

    if int(payload.get("exp", 0)) < int(time.time()):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Citizen session has expired.")
    return payload


async def fetch_supabase_user(access_token: str, settings: Settings) -> dict[str, Any]:
    """Verify a Supabase Auth JWT via cache, local JWKS when supported, or pooled /auth/v1/user."""
    if not settings.supabase_url or not settings.supabase_publishable_key:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Supabase Auth is not configured on the backend.",
        )
    now = time.time()
    cache_key = hashlib.sha256(access_token.encode("utf-8")).hexdigest()
    cached = _TOKEN_CACHE.get(cache_key)
    if cached and cached[0] > now:
        return cached[1]

    lock = _AUTH_LOCKS.setdefault(cache_key, asyncio.Lock())
    async with lock:
        now = time.time()
        cached = _TOKEN_CACHE.get(cache_key)
        if cached and cached[0] > now:
            return cached[1]

        local_user = await _try_verify_supabase_jwt_locally(access_token, settings)
        if local_user is not None:
            ttl = 180.0
            try:
                claims = json.loads(_b64url_decode(access_token.split(".", 2)[1]).decode("utf-8"))
                if isinstance(claims.get("exp"), (int, float)):
                    ttl = max(5.0, min(300.0, float(claims["exp"]) - now))
            except Exception:
                pass
            if len(_TOKEN_CACHE) >= 256:
                _TOKEN_CACHE.clear()
            _TOKEN_CACHE[cache_key] = (now + ttl, local_user)
            return local_user

        url = f"{settings.supabase_url.rstrip('/')}/auth/v1/user"
        headers = {
            "Authorization": f"Bearer {access_token}",
            "apikey": settings.supabase_publishable_key,
        }
        client = _get_supabase_http_client()
        resp: httpx.Response | None = None
        last_exc: Exception | None = None
        for _ in range(2):
            try:
                resp = await client.get(url, headers=headers)
                break
            except httpx.HTTPError as exc:
                last_exc = exc
        if resp is None:
            logger.warning("Supabase Auth /auth/v1/user unreachable: %s", type(last_exc).__name__)
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Authentication service temporarily unavailable.",
            ) from last_exc
        if resp.status_code != 200:
            _TOKEN_CACHE.pop(cache_key, None)
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Supabase access token is invalid or expired.",
            )
        data = resp.json()
        ttl = 180.0
        if access_token.count(".") == 2:
            try:
                claims = json.loads(_b64url_decode(access_token.split(".", 2)[1]).decode("utf-8"))
                if isinstance(claims.get("exp"), (int, float)):
                    ttl = max(5.0, min(300.0, float(claims["exp"]) - time.time()))
            except Exception:
                pass
        if len(_TOKEN_CACHE) >= 256:
            _TOKEN_CACHE.clear()
        _TOKEN_CACHE[cache_key] = (time.time() + ttl, data)
        if len(_AUTH_LOCKS) > 512:
            _AUTH_LOCKS.clear()
        return data


async def _get_db_session(request: Request):
    session_factory = request.app.state.session_factory
    async with session_factory() as session:
        yield session


async def get_authenticated_citizen(
    request: Request,
    authorization: str | None = Header(default=None, alias="Authorization"),
    x_citizen_token: str | None = Header(default=None, alias="X-Citizen-Session"),
    session: AsyncSession = Depends(_get_db_session),
) -> CitizenProfileRecord:
    """Resolve and verify the authenticated citizen from Bearer or X-Citizen-Session header."""
    raw_token = x_citizen_token
    if not raw_token and authorization and authorization.lower().startswith("bearer "):
        raw_token = authorization[7:].strip()

    if not raw_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Citizen authentication required.",
        )

    settings = request.app.state.settings
    # 1. Local dev JWT (explicitly gated to AUTH_PROVIDER=local + APP_ENV in {development, test})
    if raw_token.count(".") == 2 and getattr(settings, "is_local_auth_allowed", lambda: False)():
        from app.local_auth.service import verify_local_access_token

        verified = await verify_local_access_token(session, raw_token, settings)
        l_user = verified["user"]
        user_id = str(l_user["user_id"]).strip()
        email = str(l_user["email"]).strip().lower()
        resolved_name = str(l_user["full_name"]).strip() or email.split("@", 1)[0]
        portal_cid = f"portal:{user_id}"
        record = (
            await session.execute(
                select(CitizenProfileRecord).where(CitizenProfileRecord.citizen_id == portal_cid)
            )
        ).scalar_one_or_none()
        if record is None:
            record = CitizenProfileRecord(
                citizen_id=portal_cid,
                auth_provider="local_dev_auth",
                auth_subject=f"local_dev_auth:{user_id}",
                email=email,
                email_verified=True,
                full_name=resolved_name,
                preferred_language="English",
            )
            session.add(record)
            try:
                await session.commit()
            except IntegrityError:
                await session.rollback()
                record = (
                    await session.execute(
                        select(CitizenProfileRecord).where(CitizenProfileRecord.citizen_id == portal_cid)
                    )
                ).scalar_one()
        return record

    # 2. Supabase Auth JWT (3-part JWT) -> isolated portal:{auth_user_id} CitizenProfileRecord
    if raw_token.count(".") == 2:
        user_data = await fetch_supabase_user(raw_token, settings)
        user_id = str(user_data.get("id") or "").strip()
        email = str(user_data.get("email") or "").strip().lower()
        if not user_id or not email or not user_data.get("email_confirmed_at"):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Verified Supabase citizen session required.",
            )
        portal_prof = (
            await session.execute(
                select(CitizenPortalProfileRecord).where(CitizenPortalProfileRecord.auth_user_id == user_id)
            )
        ).scalar_one_or_none()
        portal_cid = f"portal:{user_id}"
        record = (
            await session.execute(
                select(CitizenProfileRecord).where(CitizenProfileRecord.citizen_id == portal_cid)
            )
        ).scalar_one_or_none()
        meta = user_data.get("user_metadata") or {}
        resolved_name = (
            (portal_prof.full_name if portal_prof else None)
            or str(meta.get("full_name") or "").strip()
            or email.split("@", 1)[0]
        )
        if record is None:
            async with request.app.state.session_factory() as init_session:
                existing_init = (
                    await init_session.execute(
                        select(CitizenProfileRecord).where(CitizenProfileRecord.citizen_id == portal_cid)
                    )
                ).scalar_one_or_none()
                if existing_init is None:
                    init_session.add(
                        CitizenProfileRecord(
                            citizen_id=portal_cid,
                            auth_provider="supabase_portal",
                            auth_subject=f"supabase_portal:{user_id}",
                            email=email,
                            email_verified=True,
                            full_name=resolved_name,
                            preferred_language="English",
                        )
                    )
                    try:
                        await init_session.commit()
                    except IntegrityError:
                        await init_session.rollback()
            record = (
                await session.execute(
                    select(CitizenProfileRecord).where(CitizenProfileRecord.citizen_id == portal_cid)
                )
            ).scalar_one()
        else:
            if record.email != email:
                record.email = email
            if not record.email_verified:
                record.email_verified = True
            if resolved_name and record.full_name != resolved_name:
                record.full_name = resolved_name
        return record

    # 2. Legacy 2-part HMAC citizen session token
    payload = verify_citizen_session_token(raw_token, settings)
    citizen_id = str(payload.get("sub") or "")
    record = (
        await session.execute(select(CitizenProfileRecord).where(CitizenProfileRecord.citizen_id == citizen_id))
    ).scalar_one_or_none()
    if record is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authenticated citizen profile not found.",
        )
    return record
