"""Service for Telegram Channel discovery, synchronization, and permissions inspection (Phase 2)."""

from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import (
    TelegramAccountNotFoundError,
    TelegramAppException,
)
from app.core.logging import get_logger
from app.managers.telegram_client_manager import TelegramClientManager, get_telegram_client_manager
from app.models.telegram_channel import TelegramChannel
from app.repositories.channel_repository import TelegramChannelRepository
from app.repositories.telegram_repository import TelegramRepository
from app.schemas.channel import (
    ChannelInviteLinksResponse,
    ChannelListResponse,
    ChannelPermissions,
    ChannelResponse,
    ChannelSyncData,
    CreateInviteLinkRequest,
    GlobalInviteLinksOverview,
    InviteLinkItem,
)
from app.utils.phone import mask_phone_number, normalize_phone_number

logger = get_logger(__name__)


def _map_channel_to_response(channel: TelegramChannel) -> ChannelResponse:
    """Helper to convert ORM model to Pydantic schema."""
    return ChannelResponse(
        id=channel.id,
        telegram_channel_id=channel.telegram_channel_id,
        title=channel.title,
        username=channel.username,
        channel_type=channel.channel_type,
        role=channel.role,
        is_creator=channel.is_creator,
        member_count=channel.member_count,
        is_active=channel.is_active,
        permissions=ChannelPermissions(
            can_invite_users=channel.can_invite_users,
            can_change_info=channel.can_change_info,
            can_post_messages=channel.can_post_messages,
            can_edit_messages=channel.can_edit_messages,
            can_delete_messages=channel.can_delete_messages,
            can_restrict_members=channel.can_restrict_members,
            can_promote_members=channel.can_promote_members,
            can_manage_topics=channel.can_manage_topics,
        ),
        created_at=channel.created_at,
        updated_at=channel.updated_at,
        last_synced_at=channel.last_synced_at,
    )


class ChannelService:
    """Orchestrates channel discovery, permissions checking, and persistence."""

    def __init__(
        self,
        db_session: AsyncSession,
        client_manager: Optional[TelegramClientManager] = None,
    ) -> None:
        self.account_repo = TelegramRepository(db_session)
        self.channel_repo = TelegramChannelRepository(db_session)
        self.client_manager = client_manager or get_telegram_client_manager()

    async def _resolve_account(self, phone_number: Optional[str] = None):
        """Helper to resolve and validate active authenticated account."""
        if phone_number:
            normalized_phone = normalize_phone_number(phone_number)
            account = await self.account_repo.get_by_phone(normalized_phone)
        else:
            account = await self.account_repo.get_primary_active_account()

        if not account:
            raise TelegramAccountNotFoundError("No Telegram account found. Please log in first.")

        if account.auth_status != "authenticated":
            raise TelegramAppException(
                f"Account {mask_phone_number(account.phone_number)} is not authenticated (status: {account.auth_status}). Please complete login.",
                status_code=400,
                error_code="NOT_AUTHENTICATED",
            )

        return account

    async def sync_channels(
        self,
        phone_number: Optional[str] = None,
        admin_only: bool = True,
    ) -> ChannelSyncData:
        """Scan MTProto dialogs for channels/groups, inspect admin rights, and upsert in database.
        
        Args:
            phone_number: Optional phone number. If None, uses active authenticated account.
            admin_only: If True (default), only discovers and syncs channels where you are creator/admin.
        """
        account = await self._resolve_account(phone_number)
        logger.info(
            "Starting channel discovery sync for account %s (admin_only=%s)",
            mask_phone_number(account.phone_number),
            admin_only,
        )

        # Query MTProto dialogs
        discovered = await self.client_manager.discover_dialogs(
            account.phone_number,
            admin_only=admin_only,
        )
        logger.info("Discovered %d channels/groups from Telegram MTProto", len(discovered))

        synced_channels: list[ChannelResponse] = []
        seen_telegram_ids: list[int] = []

        for item in discovered:
            t_id = item["telegram_channel_id"]
            seen_telegram_ids.append(t_id)

            channel = await self.channel_repo.upsert_channel(
                account_id=account.id,
                telegram_channel_id=t_id,
                access_hash=item.get("access_hash"),
                title=item["title"],
                username=item.get("username"),
                channel_type=item["channel_type"],
                role=item["role"],
                is_creator=item["is_creator"],
                can_invite_users=item["can_invite_users"],
                can_change_info=item["can_change_info"],
                can_post_messages=item["can_post_messages"],
                can_edit_messages=item["can_edit_messages"],
                can_delete_messages=item["can_delete_messages"],
                can_restrict_members=item["can_restrict_members"],
                can_promote_members=item["can_promote_members"],
                can_manage_topics=item["can_manage_topics"],
                member_count=item.get("member_count"),
            )
            synced_channels.append(_map_channel_to_response(channel))

        # Mark channels no longer in user's dialogs as inactive
        if seen_telegram_ids:
            await self.channel_repo.mark_inactive_except(account.id, seen_telegram_ids)

        return ChannelSyncData(
            account_phone=mask_phone_number(account.phone_number),
            total_discovered=len(discovered),
            synced_channels=synced_channels,
        )

    async def list_channels(
        self,
        phone_number: Optional[str] = None,
        role: Optional[str] = None,
        channel_type: Optional[str] = None,
        can_invite_only: bool = False,
        admin_only: bool = True,
        skip: int = 0,
        limit: int = 50,
    ) -> ChannelListResponse:
        """List tracked channels with optional filtering and pagination.
        
        Args:
            phone_number: Optional account phone number.
            role: Explicit role filter (creator, administrator, member).
            channel_type: Explicit type filter (broadcast, supergroup, group).
            can_invite_only: If True, only channels with invite / join request management permissions.
            admin_only: If True (default) and no specific role passed, only returns creator/admin channels.
        """
        account_id = None
        if phone_number:
            normalized_phone = normalize_phone_number(phone_number)
            acc = await self.account_repo.get_by_phone(normalized_phone)
            if acc:
                account_id = acc.id
        else:
            acc = await self.account_repo.get_primary_active_account()
            if acc:
                account_id = acc.id

        items, total = await self.channel_repo.list_channels(
            account_id=account_id,
            role=role,
            channel_type=channel_type,
            can_invite_only=can_invite_only,
            admin_only=admin_only,
            is_active_only=True,
            skip=skip,
            limit=limit,
        )

        return ChannelListResponse(
            total=total,
            skip=skip,
            limit=limit,
            items=[_map_channel_to_response(ch) for ch in items],
        )

    async def get_channel(self, channel_id: int) -> ChannelResponse:
        """Get detail view of a single channel by database ID."""
        channel = await self.channel_repo.get_by_id(channel_id)
        if not channel:
            raise TelegramAppException(
                f"Channel with ID {channel_id} not found.",
                status_code=404,
                error_code="CHANNEL_NOT_FOUND",
            )
        return _map_channel_to_response(channel)

    async def get_channel_invite_links(self, channel_id: int) -> ChannelInviteLinksResponse:
        """Fetch active and revoked invite links for a channel directly from Telegram MTProto."""
        channel = await self.channel_repo.get_by_id(channel_id)
        if not channel:
            raise TelegramAppException(
                f"Channel with ID {channel_id} not found.",
                status_code=404,
                error_code="CHANNEL_NOT_FOUND",
            )

        if not channel.can_invite_users:
            return ChannelInviteLinksResponse(
                channel_id=channel.id,
                channel_title=channel.title,
                telegram_channel_id=channel.telegram_channel_id,
                total_joined_through_links=0,
                total_pending_requests=0,
                active_links=[],
                revoked_links=[],
            )

        account = await self.account_repo.get_by_id(channel.account_id)
        if not account:
            account = await self.account_repo.get_primary_active_account()

        if not account:
            raise TelegramAppException(
                "No authenticated account found for this channel.",
                status_code=400,
                error_code="NOT_AUTHENTICATED",
            )

        phone = normalize_phone_number(account.phone_number)

        # 1. Fetch active links
        raw_active = await self.client_manager.fetch_channel_invite_links(
            phone=phone,
            telegram_channel_id=channel.telegram_channel_id,
            access_hash=channel.access_hash,
            revoked=False,
            limit=50,
        )

        # 2. Fetch revoked links
        raw_revoked = await self.client_manager.fetch_channel_invite_links(
            phone=phone,
            telegram_channel_id=channel.telegram_channel_id,
            access_hash=channel.access_hash,
            revoked=True,
            limit=50,
        )

        active_items = [InviteLinkItem(**l) for l in raw_active]
        revoked_items = [InviteLinkItem(**l) for l in raw_revoked]

        total_joined = sum(l.usage for l in active_items) + sum(l.usage for l in revoked_items)
        total_pending = sum(l.requested for l in active_items)

        return ChannelInviteLinksResponse(
            channel_id=channel.id,
            channel_title=channel.title,
            telegram_channel_id=channel.telegram_channel_id,
            total_joined_through_links=total_joined,
            total_pending_requests=total_pending,
            active_links=active_items,
            revoked_links=revoked_items,
        )

    async def create_channel_invite_link(
        self, channel_id: int, request: CreateInviteLinkRequest
    ) -> InviteLinkItem:
        """Create a new trackable invite link with join request approval."""
        channel = await self.channel_repo.get_by_id(channel_id)
        if not channel:
            raise TelegramAppException(
                f"Channel with ID {channel_id} not found.",
                status_code=404,
                error_code="CHANNEL_NOT_FOUND",
            )

        if not channel.can_invite_users:
            raise TelegramAppException(
                f"Your account does not have permission to create invite links on '{channel.title}'.",
                status_code=403,
                error_code="PERMISSION_DENIED",
            )

        account = await self.account_repo.get_by_id(channel.account_id)
        if not account:
            account = await self.account_repo.get_primary_active_account()

        if not account:
            raise TelegramAppException(
                "No authenticated account found for this channel.",
                status_code=400,
                error_code="NOT_AUTHENTICATED",
            )

        phone = normalize_phone_number(account.phone_number)

        raw = await self.client_manager.create_chat_invite_link(
            phone=phone,
            telegram_channel_id=channel.telegram_channel_id,
            access_hash=channel.access_hash,
            title=request.title,
            request_needed=request.request_needed,
            expire_date=request.expire_date,
            usage_limit=request.usage_limit,
        )

        return InviteLinkItem(**raw)

    async def get_global_invite_links_overview(self) -> GlobalInviteLinksOverview:
        """Aggregate invite link metrics and campaign links across all managed channels."""
        channels, _ = await self.channel_repo.list_channels(admin_only=True, limit=100)

        total_joined = 0
        total_pending = 0
        all_active_links: list[InviteLinkItem] = []
        channels_breakdown: list[ChannelInviteLinksResponse] = []

        for ch in channels:
            if not ch.can_invite_users:
                continue
            try:
                ch_links = await self.get_channel_invite_links(ch.id)
                channels_breakdown.append(ch_links)
                total_joined += ch_links.total_joined_through_links
                total_pending += ch_links.total_pending_requests
                all_active_links.extend(ch_links.active_links)
            except Exception as e:
                logger.info("Could not fetch invite links for channel %s: %s", ch.title, e)

        # Sort all active links by usage descending
        all_active_links.sort(key=lambda x: x.usage, reverse=True)

        return GlobalInviteLinksOverview(
            total_joined_through_links=total_joined,
            total_pending_requests=total_pending,
            total_active_links=len(all_active_links),
            top_campaign_links=all_active_links[:15],
            channels=channels_breakdown,
        )

    async def get_raw_report(self, channel_id: int, days_ago: int = 1) -> dict:
        """Fetch live full channel raw report (A1-A15 + Part B day report) via Telethon."""
        channel = await self.channel_repo.get_by_id(channel_id)
        if not channel:
            raise TelegramAppException(
                f"Channel with ID {channel_id} not found.",
                status_code=404,
                error_code="CHANNEL_NOT_FOUND",
            )

        account = await self.account_repo.get_by_id(channel.account_id)
        if not account:
            account = await self.account_repo.get_primary_active_account()
        if not account:
            raise TelegramAppException(
                "No authenticated account found for this channel.",
                status_code=400,
                error_code="NOT_AUTHENTICATED",
            )

        phone = normalize_phone_number(account.phone_number)
        return await self.client_manager.get_channel_raw_report(
            phone=phone,
            telegram_channel_id=channel.telegram_channel_id,
            access_hash=channel.access_hash,
            days_ago=days_ago,
        )

