"""Idempotent downstream Telegram notification dispatcher with delivery tracking."""

import logging
import uuid
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import TelegramNotificationRecord
from app.notifications.i18n import resolve_language
from app.telegram.client import TelegramAPIError, TelegramClient

logger = logging.getLogger(__name__)

_EVENT_MESSAGES: dict[str, dict[str, str]] = {
    "classification_completed": {
        "en": "Update for {grievance_id}: Initial classification completed ({detail}).",
        "hi": "{grievance_id} के लिए अपडेट: प्रारंभिक वर्गीकरण पूर्ण हुआ ({detail})।",
        "mr": "{grievance_id} साठी अपडेट: प्राथमिक वर्गीकरण पूर्ण झाले ({detail}).",
    },
    "human_review_required": {
        "en": "Update for {grievance_id}: Routed for authorized human officer review ({detail}).",
        "hi": "{grievance_id} के लिए अपडेट: अधिकृत अधिकारी समीक्षा के लिए भेजा गया ({detail})।",
        "mr": "{grievance_id} साठी अपडेट: अधिकृत अधिकारी पुनरावलोकनासाठी पाठवले ({detail}).",
    },
    "restricted_review_queued": {
        "en": "Update for {grievance_id}: Routed to restricted specialist review.",
        "hi": "{grievance_id} के लिए अपडेट: प्रतिबंधित विशेषज्ञ समीक्षा के लिए भेजा गया।",
        "mr": "{grievance_id} साठी अपडेट: प्रतिबंधित विशेष अधिकारी पुनरावलोकनासाठी पाठवले.",
    },
    "department_routing_status": {
        "en": "Update for {grievance_id}: Assigned to intake queue ({detail}).",
        "hi": "{grievance_id} के लिए अपडेट: इनटेक कतार में असाइन किया गया ({detail})।",
        "mr": "{grievance_id} साठी अपडेट: इनटेक रांगेत नेमले गेले ({detail}).",
    },
    "evidence_indexed": {
        "en": "Update for {grievance_id}: Supporting evidence verified ({detail}).",
        "hi": "{grievance_id} के लिए अपडेट: सहायक साक्ष्य सत्यापित ({detail})।",
        "mr": "{grievance_id} साठी अपडेट: सहाय्यक पुरावे तपासले गेले ({detail}).",
    },
}


class DownstreamNotificationDispatcher:
    """Delivers verified downstream orchestrator updates to the originating Telegram chat."""

    def __init__(self, client: TelegramClient | None = None) -> None:
        self._client = client

    async def send_downstream_event(
        self,
        session: AsyncSession,
        *,
        grievance_id: str,
        telegram_chat_id: str,
        event_type: str,
        detail: str,
        language: str,
    ) -> TelegramNotificationRecord:
        idem_key = f"{grievance_id}:{event_type}"
        existing = (
            await session.execute(
                select(TelegramNotificationRecord).where(
                    TelegramNotificationRecord.idempotency_key == idem_key
                )
            )
        ).scalar_one_or_none()
        if existing is not None and existing.delivery_status == "DELIVERED":
            return existing

        meta = resolve_language(language)
        tmpl_map = _EVENT_MESSAGES.get(event_type, {})
        tmpl = tmpl_map.get(meta.code) or tmpl_map.get("en") or "Update for {grievance_id}: {detail}"
        text = tmpl.format(grievance_id=grievance_id, detail=detail)

        rec = existing or TelegramNotificationRecord(
            notification_id=f"notif-{uuid.uuid4().hex[:12]}",
            grievance_id=grievance_id,
            telegram_chat_id=telegram_chat_id,
            event_type=event_type,
            language_code=meta.code,
            message_text=text,
            idempotency_key=idem_key,
            delivery_status="PENDING",
        )
        if existing is None:
            session.add(rec)
            await session.flush()

        if self._client is None:
            rec.delivery_status = "PENDING"
            rec.error_message = "Telegram client not attached."
            await session.flush()
            return rec

        try:
            res = await self._client.send_message(chat_id=int(telegram_chat_id), text=text)
            rec.delivery_status = "DELIVERED"
            rec.telegram_message_id = str(res.get("message_id")) if res.get("message_id") else None
            rec.delivered_at = datetime.now(timezone.utc)
            rec.error_message = None
        except (TelegramAPIError, ValueError) as exc:
            logger.warning("Downstream Telegram notification failed (%s): %s", idem_key, exc)
            rec.delivery_status = "FAILED"
            rec.error_message = str(exc)

        await session.flush()
        return rec
