"""Google OAuth 2.0 flow and mailbox verification for Gmail intake."""

from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings
from app.db.models import GmailAccountRecord
from app.gmail.client import GmailAPIClient
from app.gmail.exceptions import GmailMailboxMismatchError, GmailOAuthError
from app.gmail.schemas import GmailOAuthCallbackResponse, GmailOAuthStartResponse
from app.gmail.security import OAuthStateStore, decrypt_refresh_token, encrypt_refresh_token
from app.governance.security import record_audit_event


class GmailOAuthService:
    """Manages OAuth 2.0 authorization, mailbox verification, and token refresh."""

    def __init__(
        self,
        settings: Settings,
        client: GmailAPIClient,
        state_store: OAuthStateStore,
    ) -> None:
        self._settings = settings
        self._client = client
        self._state_store = state_store

    def start_oauth(self) -> GmailOAuthStartResponse:
        state = self._state_store.issue()
        auth_url = self._client.build_authorization_url(state=state)
        return GmailOAuthStartResponse(
            authorization_url=auth_url,
            state=state,
            mailbox_address=self._settings.gmail_intake_address,
            redirect_uri=self._settings.gmail_redirect_uri,
            scopes=self._client.scopes(),
        )

    async def handle_callback(
        self,
        session: AsyncSession,
        *,
        code: str,
        state: str | None,
    ) -> GmailOAuthCallbackResponse:
        self._state_store.consume(state)
        bundle = await self._client.exchange_code(code)

        profile = await self._client.get_profile(bundle.access_token)
        authenticated_email = str(profile.get("emailAddress") or "").strip().lower()
        expected_email = self._settings.gmail_intake_address.strip().lower()

        if authenticated_email != expected_email:
            await record_audit_event(
                session,
                event_type="gmail_oauth_mailbox_mismatch",
                actor_ref="gmail_oauth",
                details={
                    "expected": expected_email,
                    "authenticated": authenticated_email,
                },
            )
            raise GmailMailboxMismatchError(
                f"Authenticated Gmail account '{authenticated_email}' does not match "
                f"configured intake mailbox '{expected_email}'."
            )

        stmt = select(GmailAccountRecord).where(GmailAccountRecord.email_address == expected_email)
        account = (await session.execute(stmt)).scalar_one_or_none()
        now = datetime.now(timezone.utc)

        if account is None:
            account = GmailAccountRecord(
                email_address=expected_email,
                last_sync_status="CONNECTED",
            )
            session.add(account)

        if bundle.refresh_token:
            account.encrypted_refresh_token = encrypt_refresh_token(bundle.refresh_token, self._settings)
        elif not account.encrypted_refresh_token:
            raise GmailOAuthError(
                "Google did not return a refresh_token. Revoke prior app consent or retry with prompt=consent."
            )

        account.oauth_scope = " ".join(bundle.scopes)
        if not account.last_history_id and profile.get("historyId") is not None:
            account.last_history_id = str(profile["historyId"])
        account.last_sync_status = "CONNECTED"
        account.last_error = None
        account.connected_at = now
        await session.flush()

        await record_audit_event(
            session,
            event_type="gmail_oauth_connected",
            actor_ref=expected_email,
            details={"scope": account.oauth_scope, "history_id": account.last_history_id},
        )

        return GmailOAuthCallbackResponse(
            status="connected",
            mailbox_address=account.email_address,
            oauth_scope=account.oauth_scope or "",
            last_history_id=account.last_history_id,
            connected_at=now,
        )

    async def get_access_token_for_account(self, account: GmailAccountRecord) -> str:
        if not account.encrypted_refresh_token:
            raise GmailOAuthError("Gmail mailbox is not connected. Complete OAuth first.")
        refresh_token = decrypt_refresh_token(account.encrypted_refresh_token, self._settings)
        return await self._client.refresh_access_token(refresh_token)
