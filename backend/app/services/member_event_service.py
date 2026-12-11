"""Telegram Member Event Service: idempotent event logging & Bot API update processing."""

import json
from datetime import datetime, timezone
from typing import Any, Optional
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import get_logger
from app.models.telegram_channel import TelegramChannel
from app.models.telegram_member_event import TelegramMemberEvent

logger = get_logger("app.services.member_event_service")

PRIOR_HISTORY_EVENT_TYPES = ("joined", "rejoined", "left", "removed", "banned")


class MemberEventService:
    """Handles append-only membership event recording, rejoin detection, and Bot API updates."""

    def __init__(self, db_session: AsyncSession) -> None:
        self.session = db_session

    async def _resolve_channel(self, telegram_chat_id: int) -> Optional[TelegramChannel]:
        """Resolve internal TelegramChannel by Bot API chat_id (e.g. -1001234567890 or 1234567890)."""
        candidates = [telegram_chat_id]
        chat_str = str(telegram_chat_id)
        if chat_str.startswith("-100") and len(chat_str) > 4:
            candidates.append(int(chat_str[4:]))
        elif telegram_chat_id > 0:
            candidates.append(int(f"-100{telegram_chat_id}"))

        stmt = select(TelegramChannel).where(TelegramChannel.telegram_channel_id.in_(candidates))
        res = await self.session.execute(stmt)
        return res.scalars().first()

    async def _has_prior_membership_history(self, channel_id: int, telegram_user_id: int) -> bool:
        """Check if user has any prior membership event in this channel."""
        stmt = (
            select(TelegramMemberEvent.id)
            .where(
                TelegramMemberEvent.channel_id == channel_id,
                TelegramMemberEvent.telegram_user_id == telegram_user_id,
                TelegramMemberEvent.event_type.in_(PRIOR_HISTORY_EVENT_TYPES),
            )
            .limit(1)
        )
        res = await self.session.execute(stmt)
        return res.scalar() is not None

    async def record_event(
        self,
        *,
        channel_id: int,
        telegram_chat_id: int,
        telegram_user_id: int,
        event_type: str,
        event_timestamp: datetime,
        idempotency_key: str,
        admin_id: Optional[int] = None,
        source: str = "bot_api_webhook",
        raw_payload: Optional[dict[str, Any]] = None,
    ) -> Optional[TelegramMemberEvent]:
        """Record a membership event idempotently. Returns None if duplicate."""
        # Check idempotency key first
        existing = await self.session.execute(
            select(TelegramMemberEvent.id).where(
                TelegramMemberEvent.idempotency_key == idempotency_key
            )
        )
        if existing.scalar() is not None:
            return None

        resolved_type = event_type
        if event_type == "joined":
            if await self._has_prior_membership_history(channel_id, telegram_user_id):
                resolved_type = "rejoined"

        ts_utc = (
            event_timestamp.replace(tzinfo=timezone.utc)
            if event_timestamp.tzinfo is None
            else event_timestamp.astimezone(timezone.utc)
        )

        event = TelegramMemberEvent(
            channel_id=channel_id,
            telegram_chat_id=telegram_chat_id,
            telegram_user_id=telegram_user_id,
            event_type=resolved_type,
            event_timestamp=ts_utc,
            admin_id=admin_id,
            source=source,
            idempotency_key=idempotency_key,
            raw_payload=json.dumps(raw_payload) if raw_payload else None,
        )
        try:
            async with self.session.begin_nested():
                self.session.add(event)
                await self.session.flush()
            return event
        except IntegrityError:
            logger.debug("Duplicate member event skipped: %s", idempotency_key)
            return None

    async def process_bot_update(
        self, update: dict[str, Any], source: str = "bot_api_webhook"
    ) -> dict[str, Any]:
        """Process a Telegram Bot API Update (chat_member or chat_join_request)."""
        update_id = update.get("update_id")

        if "chat_member" in update:
            cm = update["chat_member"]
            chat = cm.get("chat") or {}
            chat_id = chat.get("id")
            if chat_id is None:
                return {"processed": False, "reason": "missing_chat_id"}

            channel = await self._resolve_channel(int(chat_id))
            if not channel:
                return {"processed": False, "reason": "unknown_channel", "chat_id": chat_id}

            old_member = cm.get("old_chat_member") or {}
            new_member = cm.get("new_chat_member") or {}
            old_status = old_member.get("status")
            new_status = new_member.get("status")
            user = new_member.get("user") or old_member.get("user") or {}
            user_id = user.get("id")
            if user_id is None:
                return {"processed": False, "reason": "missing_user_id"}

            actor = cm.get("from") or {}
            actor_id = actor.get("id")
            event_ts = datetime.fromtimestamp(int(cm.get("date", 0) or 0), tz=timezone.utc)

            event_type: Optional[str] = None
            admin_id: Optional[int] = None

            if old_status in ("left", "kicked", None) and new_status in ("member", "administrator", "creator"):
                event_type = "joined"
                if actor_id and int(actor_id) != int(user_id):
                    admin_id = int(actor_id)
            elif old_status in ("member", "administrator", "restricted") and new_status == "left":
                if actor_id and int(actor_id) != int(user_id):
                    event_type = "removed"
                    admin_id = int(actor_id)
                else:
                    event_type = "left"
            elif old_status in ("member", "administrator", "restricted", "left") and new_status == "kicked":
                event_type = "banned"
                if actor_id:
                    admin_id = int(actor_id)

            if not event_type:
                return {"processed": False, "reason": f"untracked_transition:{old_status}->{new_status}"}

            idem_key = (
                f"bot:{update_id}:{event_type}"
                if update_id is not None
                else f"bot:{chat_id}:{user_id}:{event_type}:{int(event_ts.timestamp())}"
            )
            ev = await self.record_event(
                channel_id=channel.id,
                telegram_chat_id=int(chat_id),
                telegram_user_id=int(user_id),
                event_type=event_type,
                event_timestamp=event_ts,
                idempotency_key=idem_key,
                admin_id=admin_id,
                source=source,
                raw_payload={"old_status": old_status, "new_status": new_status},
            )
            await self.session.commit()
            return {"processed": ev is not None, "event_type": ev.event_type if ev else event_type, "duplicate": ev is None}

        if "chat_join_request" in update:
            # Join requests are tracked by JoinRequestService; we acknowledge idempotently
            return {"processed": True, "event_type": "chat_join_request_ack"}

        return {"processed": False, "reason": "unsupported_update_type"}
