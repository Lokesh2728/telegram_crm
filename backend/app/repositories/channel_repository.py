"""Repository for TelegramChannel database operations (Phase 2)."""

from datetime import datetime, timezone
from typing import Any, Optional
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.telegram_channel import TelegramChannel
from app.core.logging import get_logger

logger = get_logger(__name__)


class TelegramChannelRepository:
    """Handles CRUD queries for TelegramChannel entities."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_by_id(self, channel_id: int) -> Optional[TelegramChannel]:
        """Fetch channel by internal primary key or telegram peer ID."""
        stmt = select(TelegramChannel).where(
            (TelegramChannel.id == channel_id) | (TelegramChannel.telegram_channel_id == channel_id)
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_telegram_id(
        self,
        account_id: int,
        telegram_channel_id: int,
    ) -> Optional[TelegramChannel]:
        """Fetch channel by account and Telegram MTProto peer ID."""
        stmt = select(TelegramChannel).where(
            TelegramChannel.account_id == account_id,
            TelegramChannel.telegram_channel_id == telegram_channel_id,
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def upsert_channel(
        self,
        account_id: int,
        telegram_channel_id: int,
        title: str,
        channel_type: str,
        role: str,
        is_creator: bool,
        can_invite_users: bool,
        can_change_info: bool = False,
        can_post_messages: bool = False,
        can_edit_messages: bool = False,
        can_delete_messages: bool = False,
        can_restrict_members: bool = False,
        can_promote_members: bool = False,
        can_manage_topics: bool = False,
        access_hash: Optional[int] = None,
        username: Optional[str] = None,
        member_count: Optional[int] = None,
    ) -> TelegramChannel:
        """Create or update a discovered channel record."""
        channel = await self.get_by_telegram_id(account_id, telegram_channel_id)
        now = datetime.now(timezone.utc)

        if channel is None:
            channel = TelegramChannel(
                account_id=account_id,
                telegram_channel_id=telegram_channel_id,
                access_hash=access_hash,
                title=title,
                username=username,
                channel_type=channel_type,
                role=role,
                is_creator=is_creator,
                can_invite_users=can_invite_users,
                can_change_info=can_change_info,
                can_post_messages=can_post_messages,
                can_edit_messages=can_edit_messages,
                can_delete_messages=can_delete_messages,
                can_restrict_members=can_restrict_members,
                can_promote_members=can_promote_members,
                can_manage_topics=can_manage_topics,
                member_count=member_count,
                is_active=True,
                last_synced_at=now,
            )
            self.session.add(channel)
            await self.session.flush()
            await self.session.refresh(channel)
        else:
            channel.title = title
            if access_hash is not None:
                channel.access_hash = access_hash
            if username is not None:
                channel.username = username
            channel.channel_type = channel_type
            channel.role = role
            channel.is_creator = is_creator
            channel.can_invite_users = can_invite_users
            channel.can_change_info = can_change_info
            channel.can_post_messages = can_post_messages
            channel.can_edit_messages = can_edit_messages
            channel.can_delete_messages = can_delete_messages
            channel.can_restrict_members = can_restrict_members
            channel.can_promote_members = can_promote_members
            channel.can_manage_topics = can_manage_topics
            if member_count is not None:
                channel.member_count = member_count
            channel.is_active = True
            channel.last_synced_at = now
            await self.session.flush()
            await self.session.refresh(channel)

        return channel

    async def list_channels(
        self,
        account_id: Optional[int] = None,
        role: Optional[str] = None,
        channel_type: Optional[str] = None,
        can_invite_only: bool = False,
        admin_only: bool = True,
        is_active_only: bool = True,
        skip: int = 0,
        limit: int = 50,
    ) -> tuple[list[TelegramChannel], int]:
        """Fetch channels with filtering and pagination.
        
        Returns:
            tuple: (items: list[TelegramChannel], total_count: int)
        """
        base_query = select(TelegramChannel)
        if account_id is not None:
            base_query = base_query.where(TelegramChannel.account_id == account_id)

        if is_active_only:
            base_query = base_query.where(TelegramChannel.is_active == True)
        if role:
            base_query = base_query.where(TelegramChannel.role == role.lower())
        elif admin_only:
            base_query = base_query.where(TelegramChannel.role.in_(["creator", "administrator"]))
        if channel_type:
            base_query = base_query.where(TelegramChannel.channel_type == channel_type.lower())
        if can_invite_only:
            base_query = base_query.where(TelegramChannel.can_invite_users == True)

        # Count query
        count_stmt = select(func.count()).select_from(base_query.subquery())
        total_count = (await self.session.execute(count_stmt)).scalar() or 0

        # Items query
        items_stmt = (
            base_query.order_by(TelegramChannel.title.asc())
            .offset(skip)
            .limit(limit)
        )
        result = await self.session.execute(items_stmt)
        items = list(result.scalars().all())

        return items, total_count

    async def mark_inactive_except(
        self,
        account_id: int,
        active_telegram_ids: list[int],
    ) -> int:
        """Mark channels that were not seen during sync as inactive."""
        if not active_telegram_ids:
            return 0
        stmt = (
            update(TelegramChannel)
            .where(
                TelegramChannel.account_id == account_id,
                TelegramChannel.telegram_channel_id.not_in(active_telegram_ids),
                TelegramChannel.is_active == True,
            )
            .values(is_active=False)
            .execution_options(synchronize_session=False)
        )
        result = await self.session.execute(stmt)
        return result.rowcount or 0
