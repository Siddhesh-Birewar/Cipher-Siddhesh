"""FastAPI router for isolated local development authentication (`/api/v1/local-auth/*`)."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Header, HTTPException, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import text

from app.local_auth.service import (
    assert_local_auth_enabled,
    create_user,
    issue_session_pair,
    revoke_session,
    rotate_refresh_token,
    verify_local_access_token,
    verify_password,
)

router = APIRouter(prefix="/api/v1/local-auth", tags=["local-dev-auth"])


class LocalCitizenRegisterRequest(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=160)
    email: str = Field(..., min_length=3, max_length=254)
    password: str = Field(..., min_length=8, max_length=128)


class LocalLoginRequest(BaseModel):
    email: str = Field(..., min_length=3, max_length=254)
    password: str = Field(..., min_length=1, max_length=128)


class LocalRefreshRequest(BaseModel):
    refresh_token: str = Field(..., min_length=10, max_length=512)


class LocalLogoutRequest(BaseModel):
    refresh_token: str | None = Field(default=None, max_length=512)


@router.get("/config")
async def get_local_auth_config(request: Request) -> dict[str, Any]:
    """Expose non-secret auth provider selection so the frontend never guesses."""
    settings = request.app.state.settings
    return {
        "auth_provider": settings.auth_provider,
        "local_auth_enabled": settings.is_local_auth_allowed(),
        "app_env": settings.app_env,
    }


@router.post("/citizen/register", status_code=status.HTTP_201_CREATED)
async def register_local_citizen(payload: LocalCitizenRegisterRequest, request: Request) -> dict[str, Any]:
    """Public citizen registration. Strictly forces role='citizen' (never grants privileged roles)."""
    settings = request.app.state.settings
    assert_local_auth_enabled(settings)
    sf = request.app.state.session_factory
    async with sf() as session:
        user = await create_user(
            session,
            email=payload.email,
            full_name=payload.full_name,
            password=payload.password,
            role="citizen",
        )
        pair = await issue_session_pair(session, user=user, settings=settings)
        await session.commit()
    return {
        "access_token": pair["access_token"],
        "refresh_token": pair["refresh_token"],
        "token_type": pair["token_type"],
        "expires_at": pair["expires_at"],
        "expires_in": pair["expires_in"],
        "user": pair["user"],
    }


@router.post("/login")
async def local_login(payload: LocalLoginRequest, request: Request) -> dict[str, Any]:
    settings = request.app.state.settings
    assert_local_auth_enabled(settings)
    clean_email = (payload.email or "").strip().lower()
    sf = request.app.state.session_factory
    async with sf() as session:
        row = (
            await session.execute(
                text(
                    "SELECT user_id, email, full_name, role, password_hash, is_active "
                    "FROM local_auth_users WHERE email = :email"
                ),
                {"email": clean_email},
            )
        ).mappings().first()
        if row is None or not row["is_active"] or not verify_password(str(row["password_hash"]), payload.password):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid email address or password.",
            )
        pair = await issue_session_pair(session, user=dict(row), settings=settings)
        await session.commit()
    return {
        "access_token": pair["access_token"],
        "refresh_token": pair["refresh_token"],
        "token_type": pair["token_type"],
        "expires_at": pair["expires_at"],
        "expires_in": pair["expires_in"],
        "user": pair["user"],
    }


@router.post("/refresh")
async def local_refresh(payload: LocalRefreshRequest, request: Request) -> dict[str, Any]:
    settings = request.app.state.settings
    assert_local_auth_enabled(settings)
    sf = request.app.state.session_factory
    async with sf() as session:
        pair = await rotate_refresh_token(session, raw_refresh=payload.refresh_token, settings=settings)
        await session.commit()
    return {
        "access_token": pair["access_token"],
        "refresh_token": pair["refresh_token"],
        "token_type": pair["token_type"],
        "expires_at": pair["expires_at"],
        "expires_in": pair["expires_in"],
        "user": pair["user"],
    }


@router.post("/logout")
async def local_logout(
    request: Request,
    payload: LocalLogoutRequest | None = None,
    authorization: str | None = Header(default=None, alias="Authorization"),
) -> dict[str, Any]:
    settings = request.app.state.settings
    assert_local_auth_enabled(settings)
    access_token = None
    if authorization and authorization.lower().startswith("bearer "):
        access_token = authorization[7:].strip()
    sf = request.app.state.session_factory
    async with sf() as session:
        await revoke_session(
            session,
            access_token=access_token,
            refresh_token=payload.refresh_token if payload else None,
            settings=settings,
        )
        await session.commit()
    return {"logged_out": True}


@router.get("/me")
async def local_me(
    request: Request,
    authorization: str | None = Header(default=None, alias="Authorization"),
) -> dict[str, Any]:
    settings = request.app.state.settings
    assert_local_auth_enabled(settings)
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Bearer token required.")
    raw_token = authorization[7:].strip()
    sf = request.app.state.session_factory
    async with sf() as session:
        verified = await verify_local_access_token(session, raw_token, settings)
    user = verified["user"]
    return {
        "user": {
            "id": str(user["user_id"]),
            "user_id": str(user["user_id"]),
            "email": str(user["email"]),
            "full_name": str(user["full_name"]),
            "role": str(user["role"]),
            "email_verified": bool(user["email_verified"]),
        }
    }
