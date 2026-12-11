"""Identity Matcher: connects confirmed Telegram join events to WebsiteVisitor records."""

from typing import Optional
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.campaign_invite_link_mapping import CampaignInviteLinkMapping
from app.models.telegram_join_request import TelegramJoinRequest
from app.models.telegram_member_event import TelegramMemberEvent
from app.models.website_visitor import WebsiteVisitor
from app.services.meta_capi.event_builder import sha256_normalize


class MetaCapiIdentityMatcher:
    """Resolves reliable website visitor identity for a TelegramMemberEvent without fabricating matches."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def match(
        self, member_event: TelegramMemberEvent
    ) -> tuple[Optional[WebsiteVisitor], Optional[str]]:
        """Return (WebsiteVisitor, campaign_id) or (None, campaign_id) if unmatched."""
        # 1. Resolve join request for invite_link & phone_number
        jr = (
            await self.session.execute(
                select(TelegramJoinRequest).where(
                    TelegramJoinRequest.channel_id == member_event.channel_id,
                    TelegramJoinRequest.telegram_user_id == member_event.telegram_user_id,
                )
            )
        ).scalar_one_or_none()

        campaign_id: Optional[str] = None
        if jr and jr.invite_link:
            mapping = (
                await self.session.execute(
                    select(CampaignInviteLinkMapping)
                    .where(
                        CampaignInviteLinkMapping.channel_id == member_event.channel_id,
                        CampaignInviteLinkMapping.invite_link == jr.invite_link,
                        CampaignInviteLinkMapping.status == "active",
                    )
                    .order_by(CampaignInviteLinkMapping.created_at.desc())
                    .limit(1)
                )
            ).scalar_one_or_none()
            if mapping:
                campaign_id = mapping.campaign_id

        # 2. Match WebsiteVisitor directly by telegram_user_id
        visitor = (
            await self.session.execute(
                select(WebsiteVisitor)
                .where(WebsiteVisitor.telegram_user_id == member_event.telegram_user_id)
                .order_by(WebsiteVisitor.created_at.desc())
                .limit(1)
            )
        ).scalar_one_or_none()
        if visitor:
            return visitor, campaign_id

        # 3. Match WebsiteVisitor by normalized phone_hash if join request has phone_number
        if jr and jr.phone_number:
            p_hash = sha256_normalize(jr.phone_number)
            if p_hash:
                visitor = (
                    await self.session.execute(
                        select(WebsiteVisitor)
                        .where(WebsiteVisitor.phone_hash == p_hash)
                        .order_by(WebsiteVisitor.created_at.desc())
                        .limit(1)
                    )
                ).scalar_one_or_none()
                if visitor:
                    return visitor, campaign_id

        # Never fabricate identity from campaign_id or invite_link alone
        return None, campaign_id

    async def match_join_request(
        self, join_request: TelegramJoinRequest
    ) -> tuple[Optional[WebsiteVisitor], Optional[str]]:
        """Return (WebsiteVisitor, campaign_id) for a TelegramJoinRequest."""
        campaign_id: Optional[str] = None
        if join_request.invite_link:
            mapping = (
                await self.session.execute(
                    select(CampaignInviteLinkMapping)
                    .where(
                        CampaignInviteLinkMapping.channel_id == join_request.channel_id,
                        CampaignInviteLinkMapping.invite_link == join_request.invite_link,
                        CampaignInviteLinkMapping.status == "active",
                    )
                    .order_by(CampaignInviteLinkMapping.created_at.desc())
                    .limit(1)
                )
            ).scalar_one_or_none()
            if mapping:
                campaign_id = mapping.campaign_id

        visitor = (
            await self.session.execute(
                select(WebsiteVisitor)
                .where(WebsiteVisitor.telegram_user_id == join_request.telegram_user_id)
                .order_by(WebsiteVisitor.created_at.desc())
                .limit(1)
            )
        ).scalar_one_or_none()
        if visitor:
            return visitor, campaign_id

        if join_request.phone_number:
            p_hash = sha256_normalize(join_request.phone_number)
            if p_hash:
                visitor = (
                    await self.session.execute(
                        select(WebsiteVisitor)
                        .where(WebsiteVisitor.phone_hash == p_hash)
                        .order_by(WebsiteVisitor.created_at.desc())
                        .limit(1)
                    )
                ).scalar_one_or_none()
                if visitor:
                    return visitor, campaign_id

        return None, campaign_id
