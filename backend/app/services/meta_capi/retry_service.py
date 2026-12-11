"""Retry service for failed Meta CAPI events."""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.meta_capi_event import MetaCapiEvent
from app.services.meta_capi.event_dispatcher import MetaCapiDispatcher


class MetaCapiRetryService:
    """Retries eligible failed Meta CAPI events with bounded attempts."""

    MAX_ATTEMPTS = 5

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def retry_failed_events(self, limit: int = 20) -> int:
        stmt = (
            select(MetaCapiEvent)
            .where(
                MetaCapiEvent.status == "failed",
                MetaCapiEvent.attempts < self.MAX_ATTEMPTS,
            )
            .order_by(MetaCapiEvent.updated_at.asc())
            .limit(limit)
        )
        events = (await self.session.execute(stmt)).scalars().all()
        retried = 0
        for ev in events:
            await MetaCapiDispatcher.deliver_event_async(ev.id)
            retried += 1
        return retried
