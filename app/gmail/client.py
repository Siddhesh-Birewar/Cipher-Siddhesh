"""Google Gmail REST API client wrapper with async offloading and token refresh."""

import asyncio
import base64
from dataclasses import dataclass
from email.message import EmailMessage
from typing import Any

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import Flow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

from app.config import Settings
from app.gmail.exceptions import (
    GmailAPIError,
    GmailConfigError,
    GmailHistoryExpiredError,
    GmailOAuthError,
)
from app.gmail.parser import decode_base64url_bytes

_GOOGLE_AUTH_URI = "https://accounts.google.com/o/oauth2/auth"
_GOOGLE_TOKEN_URI = "https://oauth2.googleapis.com/token"


@dataclass
class OAuthTokenBundle:
    access_token: str
    refresh_token: str | None
    scopes: list[str]


class GmailAPIClient:
    """Thin async wrapper around Google OAuth 2.0 & Gmail v1 API."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def _client_config(self) -> dict[str, Any]:
        client_id = (self._settings.gmail_client_id or "").strip()
        client_secret = self._settings.get_gmail_client_secret()
        if not client_id or not client_secret:
            raise GmailConfigError("GMAIL_CLIENT_ID and GMAIL_CLIENT_SECRET must be configured.")
        return {
            "web": {
                "client_id": client_id,
                "client_secret": client_secret,
                "auth_uri": _GOOGLE_AUTH_URI,
                "token_uri": _GOOGLE_TOKEN_URI,
                "redirect_uris": [self._settings.gmail_redirect_uri],
            }
        }

    def scopes(self) -> list[str]:
        return [s.strip() for s in self._settings.gmail_scopes.split(",") if s.strip()]

    def build_authorization_url(self, state: str) -> str:
        flow = Flow.from_client_config(
            self._client_config(),
            scopes=self.scopes(),
            redirect_uri=self._settings.gmail_redirect_uri,
            autogenerate_code_verifier=False,
        )
        auth_url, _ = flow.authorization_url(
            access_type="offline",
            include_granted_scopes="true",
            prompt="consent",
            state=state,
        )
        return str(auth_url)

    async def exchange_code(self, code: str) -> OAuthTokenBundle:
        def _exchange() -> OAuthTokenBundle:
            flow = Flow.from_client_config(
                self._client_config(),
                scopes=self.scopes(),
                redirect_uri=self._settings.gmail_redirect_uri,
                autogenerate_code_verifier=False,
            )
            flow.fetch_token(code=code)
            creds = flow.credentials
            if not creds.token:
                raise GmailOAuthError("Google OAuth token exchange did not return an access token.")
            return OAuthTokenBundle(
                access_token=creds.token,
                refresh_token=creds.refresh_token,
                scopes=list(creds.scopes or self.scopes()),
            )

        try:
            return await asyncio.to_thread(_exchange)
        except GmailOAuthError:
            raise
        except Exception as exc:
            raise GmailOAuthError(f"OAuth token exchange failed: {exc}") from exc

    async def refresh_access_token(self, refresh_token: str) -> str:
        client_id = (self._settings.gmail_client_id or "").strip()
        client_secret = self._settings.get_gmail_client_secret()
        if not client_id or not client_secret:
            raise GmailConfigError("GMAIL_CLIENT_ID and GMAIL_CLIENT_SECRET must be configured.")

        def _refresh() -> str:
            creds = Credentials(
                token=None,
                refresh_token=refresh_token,
                token_uri=_GOOGLE_TOKEN_URI,
                client_id=client_id,
                client_secret=client_secret,
                scopes=self.scopes(),
            )
            creds.refresh(Request())
            if not creds.token:
                raise GmailOAuthError("Google OAuth refresh did not return an access token.")
            return creds.token

        try:
            return await asyncio.to_thread(_refresh)
        except GmailOAuthError:
            raise
        except Exception as exc:
            raise GmailOAuthError(f"Failed to refresh Gmail access token: {exc}") from exc

    def _service(self, access_token: str) -> Any:
        creds = Credentials(token=access_token)
        return build("gmail", "v1", credentials=creds, cache_discovery=False)

    async def get_profile(self, access_token: str) -> dict[str, Any]:
        def _call() -> dict[str, Any]:
            svc = self._service(access_token)
            return svc.users().getProfile(userId="me").execute()

        try:
            return await asyncio.to_thread(_call)
        except HttpError as exc:
            raise GmailAPIError(f"Gmail getProfile failed ({exc.resp.status}): {exc}") from exc

    async def list_inbox_messages(
        self,
        access_token: str,
        *,
        max_results: int = 25,
        page_token: str | None = None,
    ) -> dict[str, Any]:
        def _call() -> dict[str, Any]:
            svc = self._service(access_token)
            kwargs: dict[str, Any] = {
                "userId": "me",
                "labelIds": ["INBOX"],
                "includeSpamTrash": False,
                "maxResults": max_results,
            }
            if page_token:
                kwargs["pageToken"] = page_token
            return svc.users().messages().list(**kwargs).execute()

        try:
            return await asyncio.to_thread(_call)
        except HttpError as exc:
            raise GmailAPIError(f"Gmail messages.list failed ({exc.resp.status}): {exc}") from exc

    async def list_history(
        self,
        access_token: str,
        *,
        start_history_id: str,
        page_token: str | None = None,
    ) -> dict[str, Any]:
        def _call() -> dict[str, Any]:
            svc = self._service(access_token)
            kwargs: dict[str, Any] = {
                "userId": "me",
                "startHistoryId": start_history_id,
                "historyTypes": ["messageAdded"],
                "labelId": "INBOX",
            }
            if page_token:
                kwargs["pageToken"] = page_token
            return svc.users().history().list(**kwargs).execute()

        try:
            return await asyncio.to_thread(_call)
        except HttpError as exc:
            if exc.resp.status == 404:
                raise GmailHistoryExpiredError("Gmail startHistoryId expired or invalid (HTTP 404).") from exc
            raise GmailAPIError(f"Gmail history.list failed ({exc.resp.status}): {exc}") from exc

    async def get_message(self, access_token: str, message_id: str) -> dict[str, Any]:
        def _call() -> dict[str, Any]:
            svc = self._service(access_token)
            return svc.users().messages().get(userId="me", id=message_id, format="full").execute()

        try:
            return await asyncio.to_thread(_call)
        except HttpError as exc:
            raise GmailAPIError(f"Gmail messages.get failed ({exc.resp.status}): {exc}") from exc

    async def get_attachment(self, access_token: str, message_id: str, attachment_id: str) -> bytes:
        def _call() -> bytes:
            svc = self._service(access_token)
            res = (
                svc.users()
                .messages()
                .attachments()
                .get(userId="me", messageId=message_id, id=attachment_id)
                .execute()
            )
            data = res.get("data")
            if not data:
                return b""
            return decode_base64url_bytes(str(data))

        try:
            return await asyncio.to_thread(_call)
        except HttpError as exc:
            raise GmailAPIError(f"Gmail attachments.get failed ({exc.resp.status}): {exc}") from exc

    async def modify_labels(
        self,
        access_token: str,
        *,
        message_id: str,
        add_labels: list[str] | None = None,
        remove_labels: list[str] | None = None,
    ) -> dict[str, Any]:
        """Modify labels on a Gmail message (requires gmail.modify)."""
        def _call() -> dict[str, Any]:
            svc = self._service(access_token)
            body = {
                "addLabelIds": add_labels or [],
                "removeLabelIds": remove_labels or [],
            }
            return svc.users().messages().modify(userId="me", id=message_id, body=body).execute()

        try:
            return await asyncio.to_thread(_call)
        except HttpError as exc:
            raise GmailAPIError(f"Gmail messages.modify failed ({exc.resp.status}): {exc}") from exc

    async def send_reply(
        self,
        access_token: str,
        *,
        to_email: str,
        subject: str,
        body_text: str,
        thread_id: str,
        in_reply_to: str | None = None,
    ) -> dict[str, Any]:
        """Send a thread-preserving reply via Gmail API (requires gmail.modify)."""
        msg = EmailMessage()
        msg["To"] = to_email
        msg["Subject"] = subject if subject.lower().startswith("re:") else f"Re: {subject}"
        if in_reply_to:
            msg["In-Reply-To"] = in_reply_to
            msg["References"] = in_reply_to
        msg.set_content(body_text)
        raw = base64.urlsafe_b64encode(msg.as_bytes()).decode("ascii")

        def _call() -> dict[str, Any]:
            svc = self._service(access_token)
            return (
                svc.users()
                .messages()
                .send(userId="me", body={"raw": raw, "threadId": thread_id})
                .execute()
            )

        try:
            return await asyncio.to_thread(_call)
        except HttpError as exc:
            raise GmailAPIError(f"Gmail messages.send failed ({exc.resp.status}): {exc}") from exc
