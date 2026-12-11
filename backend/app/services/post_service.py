"""Service for managing, syncing, and inspecting Channel Posts & Analytics (Phase 5)."""

from datetime import datetime, timezone
from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import TelegramAppException
from app.core.logging import get_logger
from app.managers.telegram_client_manager import TelegramClientManager, get_telegram_client_manager
from app.models.telegram_post import TelegramPost
from app.repositories.channel_repository import TelegramChannelRepository
from app.repositories.post_repository import TelegramPostRepository
from app.repositories.telegram_repository import TelegramRepository
from app.schemas.pagination import build_pagination_meta
from app.schemas.post import (
    ChannelPostStatsData,
    PostItem,
    PostListResponse,
    PostSyncData,
)
from app.utils.date_utils import parse_ist_date_range
from app.utils.phone import normalize_phone_number

logger = get_logger(__name__)


def _map_post_to_item(post: TelegramPost) -> PostItem:
    """Helper to convert ORM model to Pydantic schema."""
    from datetime import timezone
    posted_at = post.posted_at
    if posted_at and posted_at.tzinfo is None:
        posted_at = posted_at.replace(tzinfo=timezone.utc)
    created_at = post.created_at
    if created_at and created_at.tzinfo is None:
        created_at = created_at.replace(tzinfo=timezone.utc)

    return PostItem(
        id=post.id,
        channel_id=post.channel_id,
        telegram_message_id=post.telegram_message_id,
        message_text=post.message_text,
        media_type=post.media_type,
        media_mime_type=post.media_mime_type,
        media_file_size=post.media_file_size,
        views_count=post.views_count,
        forwards_count=post.forwards_count,
        replies_count=post.replies_count,
        reactions_count=post.reactions_count,
        reactions_breakdown=post.reactions_breakdown,
        post_author=post.post_author,
        is_pinned=post.is_pinned,
        edit_date=post.edit_date,
        posted_at=posted_at,
        created_at=created_at,
    )


class PostService:
    """Orchestrates channel post retrieval, persistence, and analytics."""

    def __init__(
        self,
        db_session: AsyncSession,
        client_manager: Optional[TelegramClientManager] = None,
    ) -> None:
        self.channel_repo = TelegramChannelRepository(db_session)
        self.post_repo = TelegramPostRepository(db_session)
        self.account_repo = TelegramRepository(db_session)
        self.client_manager = client_manager or get_telegram_client_manager()

    async def _resolve_account_phone(
        self, channel_account_id: int, phone_number: Optional[str] = None
    ) -> str:
        """Resolve normalized phone number for the managing account."""
        if phone_number:
            return normalize_phone_number(phone_number)

        account = await self.account_repo.get_by_id(channel_account_id)
        if not account:
            account = await self.account_repo.get_primary_active_account()

        if not account:
            raise TelegramAppException(
                "No authenticated account found for this channel.",
                status_code=400,
                error_code="NOT_AUTHENTICATED",
            )
        return normalize_phone_number(account.phone_number)

    async def sync_channel_posts(
        self,
        channel_id: int,
        limit: int = 50,
        phone_number: Optional[str] = None,
    ) -> PostSyncData:
        """Fetch latest posts from MTProto and upsert in local database."""
        channel = await self.channel_repo.get_by_id(channel_id)
        if not channel:
            raise TelegramAppException(
                f"Channel with ID {channel_id} not found.",
                status_code=404,
                error_code="CHANNEL_NOT_FOUND",
            )

        normalized_phone = await self._resolve_account_phone(channel.account_id, phone_number)

        raw_posts = await self.client_manager.fetch_channel_posts(
            phone=normalized_phone,
            telegram_channel_id=channel.telegram_channel_id,
            limit=limit,
            access_hash=channel.access_hash,
        )

        synced_items: list[PostItem] = []
        for p in raw_posts:
            post_obj = await self.post_repo.upsert_post(
                channel_id=channel.id,
                telegram_message_id=p["telegram_message_id"],
                message_text=p["message_text"],
                media_type=p["media_type"],
                media_mime_type=p["media_mime_type"],
                media_file_size=p["media_file_size"],
                views_count=p["views_count"],
                forwards_count=p["forwards_count"],
                replies_count=p["replies_count"],
                reactions_count=p["reactions_count"],
                reactions_breakdown=p["reactions_breakdown"],
                post_author=p["post_author"],
                is_pinned=p["is_pinned"],
                edit_date=p["edit_date"],
                posted_at=p["posted_at"],
            )
            synced_items.append(_map_post_to_item(post_obj))

        logger.info(
            "Synchronized %d posts for channel %s (%d)",
            len(synced_items),
            channel.title,
            channel.id,
        )

        return PostSyncData(
            channel_id=channel.id,
            channel_title=channel.title,
            synced_count=len(synced_items),
            posts=synced_items,
        )

    async def _fetch_live_filtered_posts(
        self,
        channel,
        search: Optional[str] = None,
        media_type: Optional[str] = None,
        is_pinned: Optional[bool] = None,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
    ) -> list[PostItem]:
        """Fetch posts directly from Telegram MTProto for a date range (no DB snapshot read)."""
        start_utc, end_utc = parse_ist_date_range(start_date, end_date)
        normalized_phone = await self._resolve_account_phone(channel.account_id)
        raw_posts = await self.client_manager.fetch_channel_posts(
            phone=normalized_phone,
            telegram_channel_id=channel.telegram_channel_id,
            limit=200,
            access_hash=channel.access_hash,
            start_utc=start_utc,
            end_utc=end_utc,
        )

        now_utc = datetime.now(timezone.utc)
        items: list[PostItem] = []
        for idx, p in enumerate(raw_posts):
            if media_type and (p.get("media_type") or "").lower() != media_type.lower():
                continue
            if is_pinned is not None and bool(p.get("is_pinned")) != is_pinned:
                continue
            if search and search.strip():
                if search.strip().lower() not in (p.get("message_text") or "").lower():
                    continue
            posted_at = p.get("posted_at") or now_utc
            if posted_at.tzinfo is None:
                posted_at = posted_at.replace(tzinfo=timezone.utc)
            items.append(
                PostItem(
                    id=p["telegram_message_id"] or (idx + 1),
                    channel_id=channel.id,
                    telegram_message_id=p["telegram_message_id"],
                    message_text=p.get("message_text"),
                    media_type=p.get("media_type"),
                    media_mime_type=p.get("media_mime_type"),
                    media_file_size=p.get("media_file_size"),
                    views_count=p.get("views_count", 0),
                    forwards_count=p.get("forwards_count", 0),
                    replies_count=p.get("replies_count", 0),
                    reactions_count=p.get("reactions_count", 0),
                    reactions_breakdown=p.get("reactions_breakdown"),
                    post_author=p.get("post_author"),
                    is_pinned=bool(p.get("is_pinned", False)),
                    edit_date=p.get("edit_date"),
                    posted_at=posted_at,
                    created_at=posted_at,
                )
            )
        return items

    async def list_channel_posts(
        self,
        channel_id: int,
        search: Optional[str] = None,
        media_type: Optional[str] = None,
        is_pinned: Optional[bool] = None,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        live: bool = False,
        skip: int = 0,
        limit: int = 20,
        page: Optional[int] = None,
    ) -> PostListResponse:
        """List posts; fetches directly from Telegram MTProto when date-filtered or live=True."""
        channel = await self.channel_repo.get_by_id(channel_id)
        if not channel:
            raise TelegramAppException(
                f"Channel with ID {channel_id} not found.",
                status_code=404,
                error_code="CHANNEL_NOT_FOUND",
            )

        is_live = bool((start_date and end_date) or live)
        if is_live:
            all_items = await self._fetch_live_filtered_posts(
                channel,
                search=search,
                media_type=media_type,
                is_pinned=is_pinned,
                start_date=start_date,
                end_date=end_date,
            )
            total = len(all_items)
            paginated = all_items[skip : skip + limit]
            effective_page = page if page is not None else ((skip // max(1, limit)) + 1)
            meta = build_pagination_meta(total=total, page=effective_page, page_size=limit)
            return PostListResponse(
                total=meta.total,
                page=meta.page,
                page_size=meta.page_size,
                total_pages=meta.total_pages,
                has_next=meta.has_next,
                has_prev=meta.has_prev,
                skip=meta.skip,
                limit=meta.limit,
                items=paginated,
            )

        items, total = await self.post_repo.list_posts(
            channel_id=channel_id,
            search=search,
            media_type=media_type,
            is_pinned=is_pinned,
            skip=skip,
            limit=limit,
        )

        effective_page = page if page is not None else ((skip // max(1, limit)) + 1)
        meta = build_pagination_meta(total=total, page=effective_page, page_size=limit)

        return PostListResponse(
            total=meta.total,
            page=meta.page,
            page_size=meta.page_size,
            total_pages=meta.total_pages,
            has_next=meta.has_next,
            has_prev=meta.has_prev,
            skip=meta.skip,
            limit=meta.limit,
            items=[_map_post_to_item(p) for p in items],
        )

    async def get_channel_stats(
        self,
        channel_id: int,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        live: bool = False,
    ) -> ChannelPostStatsData:
        """Get aggregate post views, reactions, and engagement metrics."""
        channel = await self.channel_repo.get_by_id(channel_id)
        if not channel:
            raise TelegramAppException(
                f"Channel with ID {channel_id} not found.",
                status_code=404,
                error_code="CHANNEL_NOT_FOUND",
            )

        if live or (start_date and end_date):
            live_posts = await self._fetch_live_filtered_posts(
                channel,
                start_date=start_date,
                end_date=end_date,
            )
            tot_posts = len(live_posts)
            tot_views = sum(p.views_count for p in live_posts)
            tot_forwards = sum(p.forwards_count for p in live_posts)
            tot_reactions = sum(p.reactions_count for p in live_posts)
            avg_views = round(tot_views / tot_posts, 2) if tot_posts > 0 else 0.0
            return ChannelPostStatsData(
                channel_id=channel.id,
                channel_title=channel.title,
                total_posts=tot_posts,
                total_views=tot_views,
                total_forwards=tot_forwards,
                total_reactions=tot_reactions,
                avg_views_per_post=avg_views,
            )

        stats = await self.post_repo.get_channel_stats(channel_id)

        return ChannelPostStatsData(
            channel_id=channel.id,
            channel_title=channel.title,
            total_posts=stats["total_posts"],
            total_views=stats["total_views"],
            total_forwards=stats["total_forwards"],
            total_reactions=stats["total_reactions"],
            avg_views_per_post=stats["avg_views_per_post"],
        )

