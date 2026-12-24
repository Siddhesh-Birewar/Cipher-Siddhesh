"""Incremental Gmail History API synchronization service with concurrency lock and 404 recovery."""

import asyncio
from datetime import datetime, timedelta, timezone

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings
from app.db.models import GmailAccountRecord
from app.gmail.client import GmailAPIClient
from app.gmail.exceptions import GmailHistoryExpiredError, GmailOAuthError
from app.gmail.ingestion_service import GmailIngestionService
from app.gmail.oauth import GmailOAuthService
from app.gmail.schemas import GmailSyncResponse
from app.governance.security import record_audit_event

_SYNC_LOCK_TTL_SECONDS = 120
_PG_ADVISORY_LOCK_KEY = 84729103


class GmailSyncService:
    """Coordinates initial checkpointing, incremental History API sync, and 404 recovery."""

    def __init__(
        self,
        settings: Settings,
        client: GmailAPIClient,
        oauth_service: GmailOAuthService,
        ingestion_service: GmailIngestionService,
    ) -> None:
        self._settings = settings
        self._client = client
        self._oauth_service = oauth_service
        self._ingestion_service = ingestion_service
        self._in_process_lock = asyncio.Lock()

    async def _acquire_db_lock(self, session: AsyncSession, account: GmailAccountRecord) -> bool:
        now = datetime.now(timezone.utc)
        if account.sync_locked_until and account.sync_locked_until > now:
            return False

        bind = session.get_bind()
        if bind is not None and bind.dialect.name == "postgresql":
            res = await session.execute(
                text("SELECT pg_try_advisory_lock(:key)"),
                {"key": _PG_ADVISORY_LOCK_KEY},
            )
            acquired = bool(res.scalar())
            if not acquired:
                return False

        account.sync_locked_until = now + timedelta(seconds=_SYNC_LOCK_TTL_SECONDS)
        await session.flush()
        return True

    async def _release_db_lock(self, session: AsyncSession, account: GmailAccountRecord) -> None:
        account.sync_locked_until = None
        bind = session.get_bind()
        if bind is not None and bind.dialect.name == "postgresql":
            try:
                await session.execute(
                    text("SELECT pg_advisory_unlock(:key)"),
                    {"key": _PG_ADVISORY_LOCK_KEY},
                )
            except Exception:
                pass
        await session.flush()

    async def sync_mailbox(self, session: AsyncSession) -> GmailSyncResponse:
        mailbox = self._settings.gmail_intake_address.strip().lower()
        if self._in_process_lock.locked():
            return GmailSyncResponse(mailbox_address=mailbox, sync_mode="skipped_locked")

        async with self._in_process_lock:
            stmt = select(GmailAccountRecord).where(GmailAccountRecord.email_address == mailbox)
            account = (await session.execute(stmt)).scalar_one_or_none()
            if account is None or not account.encrypted_refresh_token:
                raise RuntimeError(
                    f"Gmail mailbox '{mailbox}' is not connected. Complete OAuth at /api/v1/gmail/oauth/start."
                )

            if not await self._acquire_db_lock(session, account):
                return GmailSyncResponse(
                    mailbox_address=mailbox,
                    sync_mode="skipped_locked",
                    previous_history_id=account.last_history_id,
                    new_history_id=account.last_history_id,
                )

            try:
                access_token = await self._oauth_service.get_access_token_for_account(account)
                previous_history_id = account.last_history_id

                if not previous_history_id:
                    return await self._run_initial_or_reset_sync(
                        session,
                        account=account,
                        access_token=access_token,
                        sync_mode="initial_checkpoint",
                        previous_history_id=None,
                    )

                try:
                    return await self._run_incremental_history_sync(
                        session,
                        account=account,
                        access_token=access_token,
                        start_history_id=previous_history_id,
                    )
                except GmailHistoryExpiredError:
                    await record_audit_event(
                        session,
                        event_type="gmail_history_expired_recovery",
                        actor_ref=mailbox,
                        details={"expired_history_id": previous_history_id},
                    )
                    return await self._run_initial_or_reset_sync(
                        session,
                        account=account,
                        access_token=access_token,
                        sync_mode="history_reset_resync",
                        previous_history_id=previous_history_id,
                    )
            except GmailOAuthError as exc:
                account.last_sync_status = "AUTH_EXPIRED"
                account.last_error = str(exc)[:1000]
                account.last_sync_at = datetime.now(timezone.utc)
                await record_audit_event(
                    session,
                    event_type="gmail_oauth_refresh_failed",
                    actor_ref=mailbox,
                    details={"status": "AUTH_EXPIRED"},
                )
                await session.flush()
                raise
            except Exception as exc:
                account.last_sync_status = "ERROR"
                account.last_error = str(exc)
                account.last_sync_at = datetime.now(timezone.utc)
                await session.flush()
                raise
            finally:
                await self._release_db_lock(session, account)

    async def _run_initial_or_reset_sync(
        self,
        session: AsyncSession,
        *,
        account: GmailAccountRecord,
        access_token: str,
        sync_mode: str,
        previous_history_id: str | None,
    ) -> GmailSyncResponse:
        profile = await self._client.get_profile(access_token)
        new_history_id = str(profile.get("historyId") or "") or previous_history_id

        listed = await self._client.list_inbox_messages(
            access_token,
            max_results=self._settings.gmail_max_results_per_sync,
        )
        message_refs = listed.get("messages") or []
        message_ids = [str(m["id"]) for m in message_refs if m.get("id")]

        result = await self._ingest_message_ids(
            session,
            account=account,
            access_token=access_token,
            message_ids=message_ids,
        )

        account.last_history_id = new_history_id
        account.last_sync_at = datetime.now(timezone.utc)
        account.last_sync_status = "OK" if result["failed"] == 0 else "PARTIAL_ERROR"
        account.last_error = "; ".join(result["errors"])[:1000] if result["errors"] else None
        await session.flush()

        return GmailSyncResponse(
            mailbox_address=account.email_address,
            sync_mode=sync_mode,  # type: ignore[arg-type]
            previous_history_id=previous_history_id,
            new_history_id=new_history_id,
            discovered_count=len(message_ids),
            ingested_count=result["ingested"],
            duplicate_count=result["duplicates"],
            skipped_count=result["skipped"],
            failed_count=result["failed"],
            errors=result["errors"],
        )

    async def _run_incremental_history_sync(
        self,
        session: AsyncSession,
        *,
        account: GmailAccountRecord,
        access_token: str,
        start_history_id: str,
    ) -> GmailSyncResponse:
        discovered_ids: list[str] = []
        seen_ids: set[str] = set()
        page_token: str | None = None
        latest_history_id: str = start_history_id

        while True:
            page = await self._client.list_history(
                access_token,
                start_history_id=start_history_id,
                page_token=page_token,
            )
            if page.get("historyId") is not None:
                latest_history_id = str(page["historyId"])

            for hist_item in page.get("history") or []:
                for added in hist_item.get("messagesAdded") or []:
                    msg_meta = added.get("message") or {}
                    msg_id = str(msg_meta.get("id") or "")
                    labels = set(msg_meta.get("labelIds") or [])
                    if not msg_id or msg_id in seen_ids:
                        continue
                    if "SPAM" in labels or "TRASH" in labels:
                        continue
                    if labels and "INBOX" not in labels:
                        continue
                    seen_ids.add(msg_id)
                    discovered_ids.append(msg_id)

            page_token = page.get("nextPageToken")
            if not page_token:
                break

        result = await self._ingest_message_ids(
            session,
            account=account,
            access_token=access_token,
            message_ids=discovered_ids,
        )

        account.last_history_id = latest_history_id
        account.last_sync_at = datetime.now(timezone.utc)
        account.last_sync_status = "OK" if result["failed"] == 0 else "PARTIAL_ERROR"
        account.last_error = "; ".join(result["errors"])[:1000] if result["errors"] else None
        await session.flush()

        return GmailSyncResponse(
            mailbox_address=account.email_address,
            sync_mode="incremental_history",
            previous_history_id=start_history_id,
            new_history_id=latest_history_id,
            discovered_count=len(discovered_ids),
            ingested_count=result["ingested"],
            duplicate_count=result["duplicates"],
            skipped_count=result["skipped"],
            failed_count=result["failed"],
            errors=result["errors"],
        )

    async def _ingest_message_ids(
        self,
        session: AsyncSession,
        *,
        account: GmailAccountRecord,
        access_token: str,
        message_ids: list[str],
    ) -> dict:
        ingested = 0
        duplicates = 0
        skipped = 0
        failed = 0
        errors: list[str] = []

        for msg_id in message_ids:
            try:
                raw_msg = await self._client.get_message(access_token, msg_id)
                labels = set(raw_msg.get("labelIds") or [])
                if "SPAM" in labels or "TRASH" in labels or (labels and "INBOX" not in labels):
                    skipped += 1
                    continue

                record, was_dup = await self._ingestion_service.ingest_raw_message(
                    session,
                    mailbox_account=account.email_address,
                    raw_message=raw_msg,
                    access_token=access_token,
                )
                if was_dup:
                    duplicates += 1
                elif record.processing_status == "AI_FAILED":
                    failed += 1
                    if record.error_details:
                        errors.append(f"{msg_id}: {record.error_details}")
                else:
                    ingested += 1
            except Exception as exc:
                failed += 1
                errors.append(f"{msg_id}: {exc}")

        return {
            "ingested": ingested,
            "duplicates": duplicates,
            "skipped": skipped,
            "failed": failed,
            "errors": errors,
        }
