"""Event Dispatcher: idempotently creates MetaCapiEvent records and dispatches async delivery."""

import asyncio
from datetime import datetime, timezone
from typing import Optional
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.database import async_session_factory
from app.core.logging import get_logger
from app.models.meta_capi_event import MetaCapiEvent
from app.models.telegram_join_request import TelegramJoinRequest
from app.models.telegram_member_event import TelegramMemberEvent
from app.services.meta_capi.client import MetaCapiClient
from app.services.meta_capi.event_builder import MetaCapiEventBuilder
from app.services.meta_capi.identity_matcher import MetaCapiIdentityMatcher

logger = get_logger("app.services.meta_capi.dispatcher")


class MetaCapiDispatcher:
    """Dispatches confirmed TelegramJoined events to Meta CAPI without blocking webhooks."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.settings = get_settings()

    async def dispatch_join_event(self, member_event: TelegramMemberEvent) -> Optional[MetaCapiEvent]:
        """Create MetaCapiEvent for a confirmed joined/rejoined event and enqueue async send."""
        if member_event.event_type not in ("joined", "rejoined"):
            return None

        existing = (
            await self.session.execute(
                select(MetaCapiEvent).where(MetaCapiEvent.telegram_event_id == member_event.id)
            )
        ).scalar_one_or_none()
        if existing:
            return existing

        matcher = MetaCapiIdentityMatcher(self.session)
        visitor, campaign_id = await matcher.match(member_event)

        if not visitor:
            capi_ev = MetaCapiEvent(
                telegram_event_id=member_event.id,
                event_name="TelegramJoined",
                event_id=f"tg-join-{member_event.id}",
                dataset_id=self.settings.META_CAPI_DATASET_ID,
                status="unmatched",
                error_message="No reliable website visitor identity found.",
            )
            try:
                async with self.session.begin_nested():
                    self.session.add(capi_ev)
                    await self.session.flush()
            except IntegrityError:
                return None
            return capi_ev

        payload = MetaCapiEventBuilder.build_telegram_joined_payload(
            member_event=member_event,
            visitor=visitor,
            campaign_id=campaign_id,
        )
        capi_ev = MetaCapiEvent(
            telegram_event_id=member_event.id,
            event_name="TelegramJoined",
            event_id=payload["event_id"],
            dataset_id=self.settings.META_CAPI_DATASET_ID,
            payload=payload,
            status="pending",
        )
        try:
            async with self.session.begin_nested():
                self.session.add(capi_ev)
                await self.session.flush()
        except IntegrityError:
            return None

        if self.settings.META_CAPI_ENABLED and self.settings.META_CAPI_DATASET_ID:
            asyncio.create_task(self.deliver_event_async(capi_ev.id))

        return capi_ev

    async def dispatch_join_request(self, join_request: TelegramJoinRequest) -> Optional[MetaCapiEvent]:
        """Create MetaCapiEvent for a TelegramJoinRequest and enqueue async send."""
        existing = (
            await self.session.execute(
                select(MetaCapiEvent).where(MetaCapiEvent.join_request_id == join_request.id)
            )
        ).scalar_one_or_none()
        if existing:
            return existing

        matcher = MetaCapiIdentityMatcher(self.session)
        visitor, campaign_id = await matcher.match_join_request(join_request)

        if not visitor:
            capi_ev = MetaCapiEvent(
                join_request_id=join_request.id,
                event_name="TelegramJoinRequest",
                event_id=f"tg-req-{join_request.id}",
                dataset_id=self.settings.META_CAPI_DATASET_ID,
                status="unmatched",
                error_message="No reliable website visitor identity found.",
            )
            try:
                async with self.session.begin_nested():
                    self.session.add(capi_ev)
                    await self.session.flush()
            except IntegrityError:
                return None
            return capi_ev

        payload = MetaCapiEventBuilder.build_telegram_join_request_payload(
            join_request=join_request,
            visitor=visitor,
            campaign_id=campaign_id,
        )
        capi_ev = MetaCapiEvent(
            join_request_id=join_request.id,
            event_name="TelegramJoinRequest",
            event_id=payload["event_id"],
            dataset_id=self.settings.META_CAPI_DATASET_ID,
            payload=payload,
            status="pending",
        )
        try:
            async with self.session.begin_nested():
                self.session.add(capi_ev)
                await self.session.flush()
        except IntegrityError:
            return None

        if self.settings.META_CAPI_ENABLED and self.settings.META_CAPI_DATASET_ID:
            asyncio.create_task(self.deliver_event_async(capi_ev.id))

        return capi_ev

    @staticmethod
    async def deliver_event_async(capi_event_id: int) -> None:
        """Background delivery task using its own DB session."""
        async with async_session_factory() as session:
            ev = (
                await session.execute(
                    select(MetaCapiEvent).where(MetaCapiEvent.id == capi_event_id)
                )
            ).scalar_one_or_none()
            if not ev or ev.status in ("sent", "unmatched") or not ev.payload:
                return

            ev.status = "processing"
            ev.attempts += 1
            await session.commit()

            client = MetaCapiClient()
            res = await client.send_event([ev.payload], dataset_id=ev.dataset_id)
            if res.get("ok"):
                ev.status = "sent"
                ev.meta_response = res.get("response")
                ev.sent_at = datetime.now(timezone.utc)
                ev.error_message = None
            else:
                ev.status = "failed"
                ev.meta_response = res.get("response")
                ev.error_message = res.get("error")
            await session.commit()
