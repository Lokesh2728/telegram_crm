"""Repository for TelegramJoinRequest database operations (Phase 3)."""

from datetime import datetime, timezone
from typing import Any, Optional
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.telegram_join_request import TelegramJoinRequest
from app.core.logging import get_logger

logger = get_logger(__name__)


class TelegramJoinRequestRepository:
    """Handles CRUD queries for TelegramJoinRequest entities."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_by_id(self, request_id: int) -> Optional[TelegramJoinRequest]:
        """Fetch join request by primary key ID."""
        stmt = select(TelegramJoinRequest).where(TelegramJoinRequest.id == request_id)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_channel_and_user(
        self,
        channel_id: int,
        telegram_user_id: int,
    ) -> Optional[TelegramJoinRequest]:
        """Fetch request by channel and requester's Telegram User ID."""
        stmt = select(TelegramJoinRequest).where(
            TelegramJoinRequest.channel_id == channel_id,
            TelegramJoinRequest.telegram_user_id == telegram_user_id,
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def upsert_request(
        self,
        channel_id: int,
        telegram_user_id: int,
        first_name: str,
        requested_at: datetime,
        last_name: Optional[str] = None,
        username: Optional[str] = None,
        phone_number: Optional[str] = None,
        bio: Optional[str] = None,
        is_bot: bool = False,
        is_premium: bool = False,
        invite_link: Optional[str] = None,
        status: str = "pending",
        approved_by: Optional[int] = None,
    ) -> TelegramJoinRequest:
        """Create or update a join request record."""
        req = await self.get_by_channel_and_user(channel_id, telegram_user_id)

        if req is None:
            req = TelegramJoinRequest(
                channel_id=channel_id,
                telegram_user_id=telegram_user_id,
                first_name=first_name,
                last_name=last_name,
                username=username,
                phone_number=phone_number,
                bio=bio,
                is_bot=is_bot,
                is_premium=is_premium,
                invite_link=invite_link,
                status=status,
                approved_by=approved_by,
                requested_at=requested_at,
            )
            self.session.add(req)
            await self.session.flush()
            await self.session.refresh(req)
        else:
            req.first_name = first_name
            if last_name is not None:
                req.last_name = last_name
            if username is not None:
                req.username = username
            if phone_number is not None:
                req.phone_number = phone_number
            if bio is not None:
                req.bio = bio
            req.is_bot = is_bot
            req.is_premium = is_premium
            if invite_link is not None:
                req.invite_link = invite_link
            # Guard against reverting approved or declined status back to pending
            if req.status != "approved" or status == "approved":
                req.status = status
            if approved_by is not None:
                req.approved_by = approved_by
            req.requested_at = requested_at
            await self.session.flush()
            await self.session.refresh(req)

        return req

    async def list_requests(
        self,
        channel_id: int,
        status: Optional[str] = None,
        search: Optional[str] = None,
        start_utc: Optional[datetime] = None,
        end_utc: Optional[datetime] = None,
        skip: int = 0,
        limit: int = 50,
    ) -> tuple[list[TelegramJoinRequest], int]:
        """Fetch join requests with search, date filtering, and pagination."""
        base_query = select(TelegramJoinRequest).where(TelegramJoinRequest.channel_id == channel_id)

        if status:
            base_query = base_query.where(TelegramJoinRequest.status == status.lower())

        if start_utc is not None:
            base_query = base_query.where(TelegramJoinRequest.requested_at >= start_utc)
        if end_utc is not None:
            base_query = base_query.where(TelegramJoinRequest.requested_at <= end_utc)

        if search:
            search_pattern = f"%{search.strip()}%"
            base_query = base_query.where(
                or_(
                    TelegramJoinRequest.first_name.ilike(search_pattern),
                    TelegramJoinRequest.last_name.ilike(search_pattern),
                    TelegramJoinRequest.username.ilike(search_pattern),
                )
            )

        # Count
        count_stmt = select(func.count()).select_from(base_query.subquery())
        total_count = (await self.session.execute(count_stmt)).scalar() or 0

        # Items
        items_stmt = (
            base_query.order_by(TelegramJoinRequest.requested_at.desc())
            .offset(skip)
            .limit(limit)
        )
        result = await self.session.execute(items_stmt)
        items = list(result.scalars().all())

        return items, total_count

    async def get_counts(
        self,
        channel_id: int,
        start_utc: Optional[datetime] = None,
        end_utc: Optional[datetime] = None,
    ) -> dict[str, int]:
        """Count requests by status for a channel (optionally bounded by date range)."""
        stmt = (
            select(TelegramJoinRequest.status, func.count(TelegramJoinRequest.id))
            .where(TelegramJoinRequest.channel_id == channel_id)
        )
        if start_utc is not None:
            stmt = stmt.where(TelegramJoinRequest.requested_at >= start_utc)
        if end_utc is not None:
            stmt = stmt.where(TelegramJoinRequest.requested_at <= end_utc)

        stmt = stmt.group_by(TelegramJoinRequest.status)
        result = await self.session.execute(stmt)
        counts_by_status = dict(result.all())

        pending = counts_by_status.get("pending", 0)
        approved = counts_by_status.get("approved", 0)
        declined = counts_by_status.get("declined", 0)
        total = sum(counts_by_status.values())

        return {
            "total_pending": pending,
            "total_approved": approved,
            "total_declined": declined,
            "total": total,
        }

    async def update_status(
        self,
        channel_id: int,
        telegram_user_id: int,
        status: str,
        approved_by: Optional[int] = None,
    ) -> Optional[TelegramJoinRequest]:
        """Update the status of an existing join request."""
        req = await self.get_by_channel_and_user(channel_id, telegram_user_id)
        if req:
            req.status = status
            if approved_by is not None:
                req.approved_by = approved_by
            await self.session.flush()
            await self.session.refresh(req)
        return req

    async def update_batch_status(
        self,
        channel_id: int,
        telegram_user_ids: list[int],
        status: str,
        approved_by: Optional[int] = None,
    ) -> int:
        """Batch update statuses for multiple users in a channel."""
        if not telegram_user_ids:
            return 0

        from sqlalchemy import update

        values: dict[str, Any] = {"status": status}
        if approved_by is not None:
            values["approved_by"] = approved_by

        stmt = (
            update(TelegramJoinRequest)
            .where(
                TelegramJoinRequest.channel_id == channel_id,
                TelegramJoinRequest.telegram_user_id.in_(telegram_user_ids),
            )
            .values(**values)
        )
        result = await self.session.execute(stmt)
        return result.rowcount

    async def update_all_pending_status(
        self,
        channel_id: int,
        status: str,
        link: Optional[str] = None,
        approved_by: Optional[int] = None,
    ) -> int:
        """Update status of all currently pending join requests in a channel."""
        from sqlalchemy import update

        values: dict[str, Any] = {"status": status}
        if approved_by is not None:
            values["approved_by"] = approved_by

        stmt = update(TelegramJoinRequest).where(
            TelegramJoinRequest.channel_id == channel_id,
            TelegramJoinRequest.status == "pending",
        )
        if link:
            stmt = stmt.where(TelegramJoinRequest.invite_link == link)

        stmt = stmt.values(**values)
        result = await self.session.execute(stmt)
        return result.rowcount

    async def get_pending_user_ids(
        self,
        channel_id: int,
        link: Optional[str] = None,
    ) -> list[int]:
        """Return all telegram_user_id values currently stored with status='pending' for this channel."""
        stmt = select(TelegramJoinRequest.telegram_user_id).where(
            TelegramJoinRequest.channel_id == channel_id,
            TelegramJoinRequest.status == "pending",
        )
        if link:
            stmt = stmt.where(TelegramJoinRequest.invite_link == link)
        result = await self.session.execute(stmt)
        return [int(uid) for uid in result.scalars().all()]

    async def reconcile_missing_pending(
        self,
        channel_id: int,
        live_pending_user_ids: set[int],
        approved_user_ids: set[int],
        link: Optional[str] = None,
    ) -> tuple[list[TelegramJoinRequest], list[TelegramJoinRequest]]:
        """Update stale DB 'pending' rows that are no longer in Telegram's pending queue.

        Returns (newly_approved, newly_declined).
        """
        stmt = select(TelegramJoinRequest).where(
            TelegramJoinRequest.channel_id == channel_id,
            TelegramJoinRequest.status == "pending",
        )
        if link:
            stmt = stmt.where(TelegramJoinRequest.invite_link == link)

        result = await self.session.execute(stmt)
        rows = list(result.scalars().all())

        newly_approved: list[TelegramJoinRequest] = []
        newly_declined: list[TelegramJoinRequest] = []

        for req in rows:
            if req.telegram_user_id in live_pending_user_ids:
                continue
            if req.telegram_user_id in approved_user_ids:
                req.status = "approved"
                newly_approved.append(req)
            else:
                req.status = "declined"
                newly_declined.append(req)

        if newly_approved or newly_declined:
            await self.session.flush()

        return newly_approved, newly_declined


