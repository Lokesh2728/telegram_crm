"""Repository for TelegramPost database operations (Phase 5)."""

from datetime import datetime
from typing import Any, Optional
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.telegram_post import TelegramPost
from app.core.logging import get_logger

logger = get_logger(__name__)


class TelegramPostRepository:
    """Handles CRUD queries and statistical aggregations for Telegram posts."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_by_id(self, post_id: int) -> Optional[TelegramPost]:
        """Fetch post by primary key ID."""
        stmt = select(TelegramPost).where(TelegramPost.id == post_id)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_channel_and_msg_id(
        self, channel_id: int, telegram_message_id: int
    ) -> Optional[TelegramPost]:
        """Fetch post by channel and Telegram MTProto message ID."""
        stmt = select(TelegramPost).where(
            TelegramPost.channel_id == channel_id,
            TelegramPost.telegram_message_id == telegram_message_id,
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def upsert_post(
        self,
        channel_id: int,
        telegram_message_id: int,
        posted_at: datetime,
        message_text: Optional[str] = None,
        media_type: Optional[str] = None,
        media_mime_type: Optional[str] = None,
        media_file_size: Optional[int] = None,
        views_count: int = 0,
        forwards_count: int = 0,
        replies_count: int = 0,
        reactions_count: int = 0,
        reactions_breakdown: Optional[dict[str, Any]] = None,
        post_author: Optional[str] = None,
        is_pinned: bool = False,
        edit_date: Optional[datetime] = None,
    ) -> TelegramPost:
        """Insert or update a post record."""
        post = await self.get_by_channel_and_msg_id(channel_id, telegram_message_id)

        if post is None:
            post = TelegramPost(
                channel_id=channel_id,
                telegram_message_id=telegram_message_id,
                message_text=message_text,
                media_type=media_type,
                media_mime_type=media_mime_type,
                media_file_size=media_file_size,
                views_count=views_count,
                forwards_count=forwards_count,
                replies_count=replies_count,
                reactions_count=reactions_count,
                reactions_breakdown=reactions_breakdown,
                post_author=post_author,
                is_pinned=is_pinned,
                edit_date=edit_date,
                posted_at=posted_at,
            )
            self.session.add(post)
            await self.session.flush()
            await self.session.refresh(post)
        else:
            post.message_text = message_text
            post.media_type = media_type
            post.media_mime_type = media_mime_type
            post.media_file_size = media_file_size
            post.views_count = views_count
            post.forwards_count = forwards_count
            post.replies_count = replies_count
            post.reactions_count = reactions_count
            post.reactions_breakdown = reactions_breakdown
            post.post_author = post_author
            post.is_pinned = is_pinned
            post.edit_date = edit_date
            post.posted_at = posted_at
            await self.session.flush()
            await self.session.refresh(post)

        return post

    async def list_posts(
        self,
        channel_id: int,
        search: Optional[str] = None,
        media_type: Optional[str] = None,
        is_pinned: Optional[bool] = None,
        skip: int = 0,
        limit: int = 50,
    ) -> tuple[list[TelegramPost], int]:
        """Fetch paginated posts with search and media filtering."""
        base_query = select(TelegramPost).where(TelegramPost.channel_id == channel_id)

        if media_type:
            base_query = base_query.where(TelegramPost.media_type == media_type.lower())

        if is_pinned is not None:
            base_query = base_query.where(TelegramPost.is_pinned == is_pinned)

        if search:
            search_pattern = f"%{search.strip()}%"
            base_query = base_query.where(TelegramPost.message_text.ilike(search_pattern))

        # Total count
        count_stmt = select(func.count()).select_from(base_query.subquery())
        total_count = (await self.session.execute(count_stmt)).scalar() or 0

        # Ordered posts (latest first)
        items_stmt = (
            base_query.order_by(TelegramPost.posted_at.desc())
            .offset(skip)
            .limit(limit)
        )
        result = await self.session.execute(items_stmt)
        items = list(result.scalars().all())

        return items, total_count

    async def get_channel_stats(self, channel_id: int) -> dict[str, Any]:
        """Calculate aggregate performance metrics for all posts in a channel."""
        stmt = select(
            func.count(TelegramPost.id).label("total_posts"),
            func.coalesce(func.sum(TelegramPost.views_count), 0).label("total_views"),
            func.coalesce(func.sum(TelegramPost.forwards_count), 0).label("total_forwards"),
            func.coalesce(func.sum(TelegramPost.reactions_count), 0).label("total_reactions"),
            func.coalesce(func.avg(TelegramPost.views_count), 0.0).label("avg_views_per_post"),
        ).where(TelegramPost.channel_id == channel_id)

        result = await self.session.execute(stmt)
        row = result.one()

        return {
            "total_posts": int(row.total_posts),
            "total_views": int(row.total_views),
            "total_forwards": int(row.total_forwards),
            "total_reactions": int(row.total_reactions),
            "avg_views_per_post": round(float(row.avg_views_per_post), 1),
        }

