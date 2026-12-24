"""Async Telegram Bot API client with safe error handling and zero token logging."""

import logging
from typing import Any

import httpx

logger = logging.getLogger(__name__)


class TelegramAPIError(RuntimeError):
    """Raised when the Telegram Bot API returns an error or network failure occurs."""


class TelegramClient:
    """Thin async wrapper around the Telegram Bot HTTP API."""

    def __init__(
        self,
        bot_token: str,
        api_base_url: str = "https://api.telegram.org",
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        if not bot_token or not bot_token.strip():
            raise ValueError("Telegram bot token must not be empty.")
        self._token = bot_token.strip()
        self._base_url = api_base_url.rstrip("/")
        self._external_client = http_client is not None
        self._client = http_client or httpx.AsyncClient(timeout=httpx.Timeout(35.0, connect=10.0))

    async def close(self) -> None:
        if not self._external_client:
            await self._client.aclose()

    def _api_url(self, method: str) -> str:
        return f"{self._base_url}/bot{self._token}/{method}"

    def _file_url(self, file_path: str) -> str:
        clean_path = file_path.lstrip("/")
        return f"{self._base_url}/file/bot{self._token}/{clean_path}"

    async def _post(self, method: str, payload: dict[str, Any] | None = None) -> Any:
        try:
            response = await self._client.post(self._api_url(method), json=payload or {})
        except httpx.HTTPError as exc:
            logger.error("Telegram HTTP request failed for method=%s (%s)", method, type(exc).__name__)
            raise TelegramAPIError(f"Telegram network error during {method}") from exc

        if response.status_code >= 400:
            logger.error("Telegram API HTTP %s for method=%s", response.status_code, method)
            raise TelegramAPIError(f"Telegram API returned HTTP {response.status_code} for {method}")

        try:
            data = response.json()
        except ValueError as exc:
            raise TelegramAPIError(f"Invalid JSON from Telegram API for {method}") from exc

        if not data.get("ok"):
            desc = data.get("description", "Unknown Telegram API error")
            logger.error("Telegram API error for method=%s: %s", method, desc)
            raise TelegramAPIError(f"Telegram API error for {method}: {desc}")

        return data.get("result")

    async def get_me(self) -> dict[str, Any]:
        """Verify bot credentials and return bot profile (id, username, first_name)."""
        result = await self._post("getMe")
        if not isinstance(result, dict):
            raise TelegramAPIError("Unexpected getMe response format")
        return result

    async def get_updates(
        self,
        *,
        offset: int | None = None,
        timeout: int = 20,
        limit: int = 50,
    ) -> list[dict[str, Any]]:
        """Fetch incoming updates via Telegram Long Polling."""
        payload: dict[str, Any] = {
            "timeout": timeout,
            "limit": limit,
            "allowed_updates": ["message", "edited_message", "callback_query"],
        }
        if offset is not None:
            payload["offset"] = offset
        result = await self._post("getUpdates", payload)
        return result if isinstance(result, list) else []

    async def delete_webhook(self, drop_pending_updates: bool = False) -> bool:
        """Remove any configured webhook before starting Long Polling."""
        result = await self._post(
            "deleteWebhook",
            {"drop_pending_updates": drop_pending_updates},
        )
        return bool(result)

    async def set_webhook(self, url: str, secret_token: str) -> bool:
        """Configure HTTPS webhook with secret token verification."""
        result = await self._post(
            "setWebhook",
            {
                "url": url,
                "secret_token": secret_token,
                "allowed_updates": ["message", "edited_message", "callback_query"],
            },
        )
        return bool(result)

    async def send_message(
        self,
        chat_id: int,
        text: str,
        reply_to_message_id: int | None = None,
        inline_keyboard: list[list[dict[str, str]]] | None = None,
    ) -> dict[str, Any]:
        """Send a text message (optionally with an inline keyboard) to a Telegram chat."""
        payload: dict[str, Any] = {
            "chat_id": chat_id,
            "text": text[:4096],
        }
        if reply_to_message_id is not None:
            payload["reply_to_message_id"] = reply_to_message_id
        if inline_keyboard:
            payload["reply_markup"] = {"inline_keyboard": inline_keyboard}
        result = await self._post("sendMessage", payload)
        return result if isinstance(result, dict) else {}

    async def answer_callback_query(
        self,
        callback_query_id: str,
        text: str | None = None,
    ) -> bool:
        """Acknowledge a Telegram inline-keyboard callback query."""
        payload: dict[str, Any] = {"callback_query_id": callback_query_id}
        if text:
            payload["text"] = text[:200]
        result = await self._post("answerCallbackQuery", payload)
        return bool(result)

    async def get_file(self, file_id: str) -> dict[str, Any]:
        """Retrieve file metadata and file_path for downloading."""
        result = await self._post("getFile", {"file_id": file_id})
        if not isinstance(result, dict) or not result.get("file_path"):
            raise TelegramAPIError("Telegram getFile did not return a valid file_path")
        return result

    async def download_file(self, file_path: str) -> bytes:
        """Download file bytes from Telegram file storage."""
        try:
            response = await self._client.get(self._file_url(file_path))
        except httpx.HTTPError as exc:
            logger.error("Telegram file download failed (%s)", type(exc).__name__)
            raise TelegramAPIError("Failed to download media from Telegram") from exc

        if response.status_code >= 400:
            raise TelegramAPIError(f"Telegram file download returned HTTP {response.status_code}")
        return response.content
