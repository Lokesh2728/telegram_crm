"""Repository for MetaAdCampaign database operations (Phase 6)."""

from datetime import datetime, timezone
from typing import Any, Optional
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.meta_ad_campaign import MetaAdCampaign
from app.core.logging import get_logger

logger = get_logger(__name__)


class MetaCampaignRepository:
    """Handles CRUD queries for MetaAdCampaign entities."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_by_id(self, campaign_pk: int) -> Optional[MetaAdCampaign]:
        """Fetch campaign by primary key."""
        stmt = select(MetaAdCampaign).where(MetaAdCampaign.id == campaign_pk)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_campaign_id(self, campaign_id: str) -> Optional[MetaAdCampaign]:
        """Fetch campaign by Meta Graph API campaign ID."""
        stmt = select(MetaAdCampaign).where(MetaAdCampaign.campaign_id == campaign_id)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def upsert_campaign(
        self,
        ad_account_id: str,
        campaign_id: str,
        name: str,
        status: str = "ACTIVE",
        effective_status: Optional[str] = None,
        ad_account_pk: Optional[int] = None,
        objective: Optional[str] = None,
        spend: float = 0.0,
        currency: str = "USD",
        impressions: int = 0,
        clicks: int = 0,
        cpc: float = 0.0,
        cpm: float = 0.0,
        reach: int = 0,
        frequency: float = 0.0,
        inline_link_clicks: int = 0,
        outbound_clicks: int = 0,
        ctr: float = 0.0,
        raw_actions: Optional[list[dict[str, Any]]] = None,
        raw_conversions: Optional[list[dict[str, Any]]] = None,
        raw_cost_per_action_type: Optional[list[dict[str, Any]]] = None,
        associated_channel_id: Optional[int] = None,
        associated_invite_link: Optional[str] = None,
    ) -> MetaAdCampaign:
        """Create or update a Meta ad campaign record cleanly by unique campaign_id."""
        camp = await self.get_by_campaign_id(campaign_id)
        now = datetime.now(timezone.utc)

        if camp is None:
            camp = MetaAdCampaign(
                ad_account_pk=ad_account_pk,
                ad_account_id=ad_account_id,
                campaign_id=campaign_id,
                name=name,
                status=status,
                effective_status=effective_status,
                objective=objective,
                spend=spend,
                currency=currency,
                impressions=impressions,
                clicks=clicks,
                cpc=cpc,
                cpm=cpm,
                reach=reach,
                frequency=frequency,
                inline_link_clicks=inline_link_clicks,
                outbound_clicks=outbound_clicks,
                ctr=ctr,
                raw_actions=raw_actions,
                raw_conversions=raw_conversions,
                raw_cost_per_action_type=raw_cost_per_action_type,
                associated_channel_id=associated_channel_id,
                associated_invite_link=associated_invite_link,
                last_synced_at=now,
            )
            self.session.add(camp)
            await self.session.flush()
            await self.session.refresh(camp)
        else:
            if ad_account_pk is not None:
                camp.ad_account_pk = ad_account_pk
            if ad_account_id:
                camp.ad_account_id = ad_account_id
            camp.name = name
            camp.status = status
            if effective_status is not None:
                camp.effective_status = effective_status
            if objective is not None:
                camp.objective = objective
            camp.spend = spend
            camp.currency = currency
            camp.impressions = impressions
            camp.clicks = clicks
            camp.cpc = cpc
            camp.cpm = cpm
            camp.reach = reach
            camp.frequency = frequency
            camp.inline_link_clicks = inline_link_clicks
            camp.outbound_clicks = outbound_clicks
            camp.ctr = ctr
            if raw_actions is not None:
                camp.raw_actions = raw_actions
            if raw_conversions is not None:
                camp.raw_conversions = raw_conversions
            if raw_cost_per_action_type is not None:
                camp.raw_cost_per_action_type = raw_cost_per_action_type
            if associated_channel_id is not None:
                camp.associated_channel_id = associated_channel_id
            if associated_invite_link is not None:
                camp.associated_invite_link = associated_invite_link
            camp.last_synced_at = now
            await self.session.flush()
            await self.session.refresh(camp)

        return camp

    async def update_cpr_rule(
        self,
        campaign_id: str,
        result_mode: str,
        result_event_name: Optional[str] = None,
        result_formula_events: Optional[list[str]] = None,
        manual_results_count: Optional[int] = None,
        manual_result_label: Optional[str] = None,
    ) -> Optional[MetaAdCampaign]:
        """Update custom/manual Result & CPR configuration for a campaign."""
        camp = await self.get_by_campaign_id(campaign_id)
        if camp:
            camp.result_mode = result_mode
            camp.result_event_name = result_event_name
            camp.result_formula_events = result_formula_events or []
            camp.manual_results_count = manual_results_count
            camp.manual_result_label = manual_result_label
            await self.session.flush()
            await self.session.refresh(camp)
        return camp

    async def list_campaigns(
        self,
        ad_account_id: Optional[str] = None,
        status: Optional[str] = None,
        channel_id: Optional[int] = None,
        search: Optional[str] = None,
        skip: int = 0,
        limit: int = 50,
    ) -> tuple[list[MetaAdCampaign], int]:
        """Fetch list of campaigns with pagination and optional filters."""
        base_query = select(MetaAdCampaign)

        if ad_account_id:
            base_query = base_query.where(MetaAdCampaign.ad_account_id == ad_account_id)
        if status:
            base_query = base_query.where(MetaAdCampaign.status == status.upper())
        if channel_id:
            base_query = base_query.where(MetaAdCampaign.associated_channel_id == channel_id)
        if search and search.strip():
            term = f"%{search.strip()}%"
            base_query = base_query.where(
                or_(
                    MetaAdCampaign.name.ilike(term),
                    MetaAdCampaign.campaign_id.ilike(term),
                    MetaAdCampaign.associated_invite_link.ilike(term),
                )
            )

        count_stmt = select(func.count()).select_from(base_query.subquery())
        total_count = (await self.session.execute(count_stmt)).scalar() or 0

        items_stmt = (
            base_query.order_by(MetaAdCampaign.spend.desc())
            .offset(skip)
            .limit(limit)
        )
        result = await self.session.execute(items_stmt)
        items = list(result.scalars().all())

        return items, total_count

    async def link_channel_and_link(
        self,
        campaign_id: str,
        channel_id: Optional[int],
        invite_link: Optional[str] = None,
    ) -> Optional[MetaAdCampaign]:
        """Link a Meta campaign to a target Telegram channel and invite link."""
        camp = await self.get_by_campaign_id(campaign_id)
        if camp:
            camp.associated_channel_id = channel_id
            camp.associated_invite_link = invite_link
            await self.session.flush()
            await self.session.refresh(camp)
        return camp

    async def delete_campaign(self, campaign_id: str) -> bool:
        """Delete campaign by campaign_id."""
        camp = await self.get_by_campaign_id(campaign_id)
        if camp:
            await self.session.delete(camp)
            await self.session.flush()
            return True
        return False

