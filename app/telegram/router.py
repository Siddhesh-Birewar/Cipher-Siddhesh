"""FastAPI router for Telegram webhook and status endpoints."""

import hmac
from typing import Any

from fastapi import APIRouter, Header, HTTPException, Request, status

router = APIRouter(prefix="/telegram", tags=["telegram"])


@router.get("/status")
async def telegram_status(request: Request) -> dict[str, Any]:
    """Return current Telegram integration status without exposing secrets."""
    settings = request.app.state.settings
    bot_info = getattr(request.app.state, "telegram_bot_info", None)
    return {
        "mode": settings.telegram_mode,
        "configured": settings.get_bot_token() is not None,
        "connected": bot_info is not None,
        "bot_id": bot_info.get("id") if isinstance(bot_info, dict) else None,
        "bot_username": bot_info.get("username") if isinstance(bot_info, dict) else None,
    }


@router.post("/webhook")
async def telegram_webhook(
    request: Request,
    x_telegram_bot_api_secret_token: str | None = Header(default=None),
) -> dict[str, Any]:
    """Receive Telegram updates via HTTPS webhook when TELEGRAM_MODE=webhook."""
    settings = request.app.state.settings
    if settings.telegram_mode != "webhook":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Webhook endpoint is disabled while TELEGRAM_MODE is set to polling.",
        )

    expected_secret = settings.get_webhook_secret()
    if not expected_secret:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="TELEGRAM_WEBHOOK_SECRET is not configured.",
        )

    if not x_telegram_bot_api_secret_token or not hmac.compare_digest(
        x_telegram_bot_api_secret_token, expected_secret
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Invalid Telegram webhook secret token.",
        )

    adapter = getattr(request.app.state, "telegram_adapter", None)
    if adapter is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Telegram adapter is not initialized.",
        )

    try:
        payload = await request.json()
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid JSON payload.",
        ) from exc

    if not isinstance(payload, dict):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Expected JSON object for Telegram update.",
        )

    result = await adapter.process_update(payload)
    return {"ok": True, "result": result}
