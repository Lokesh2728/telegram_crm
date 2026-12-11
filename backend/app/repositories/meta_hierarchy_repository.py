"""Repository for Meta Ad Accounts, Ad Sets, Ads, and Sync Status Logs."""

from datetime import datetime, timezone
from typing import Any, Optional
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.meta_ad import MetaAd
from app.models.meta_ad_account import MetaAdAccount
from app.models.meta_ad_campaign import MetaAdCampaign
from app.models.meta_ad_set import MetaAdSet
from app.models.meta_sync_log import MetaSyncLog


def _apply_insight_fields(
    target: Any,
    *,
    spend: float,
    currency: str,
    impressions: int,
    clicks: int,
    cpc: float,
    cpm: float,
    reach: int,
    frequency: float,
    inline_link_clicks: int,
    outbound_clicks: int,
    ctr: float,
    raw_actions: Optional[list[dict[str, Any]]],
    raw_conversions: Optional[list[dict[str, Any]]],
    raw_cost_per_action_type: Optional[list[dict[str, Any]]],
    now: datetime,
) -> None:
    """Populate common insight metrics on AdSet / Ad records without overwriting mapping columns."""
    target.spend = spend
    target.currency = currency
    target.impressions = impressions
    target.clicks = clicks
    target.cpc = cpc
    target.cpm = cpm
    target.reach = reach
    target.frequency = frequency
    target.inline_link_clicks = inline_link_clicks
    target.outbound_clicks = outbound_clicks
    target.ctr = ctr
    if raw_actions is not None:
        target.raw_actions = raw_actions
    if raw_conversions is not None:
        target.raw_conversions = raw_conversions
    if raw_cost_per_action_type is not None:
        target.raw_cost_per_action_type = raw_cost_per_action_type
    target.last_synced_at = now


class MetaHierarchyRepository:
    """CRUD and idempotent upserts across Accounts -> Campaigns -> Ad Sets -> Ads & Sync Logs."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    # ── Ad Accounts ───────────────────────────────────────────────────────────

    async def get_account_by_account_id(self, account_id: str) -> Optional[MetaAdAccount]:
        stmt = select(MetaAdAccount).where(MetaAdAccount.account_id == account_id)
        res = await self.session.execute(stmt)
        return res.scalar_one_or_none()

    async def upsert_ad_account(
        self,
        *,
        account_id: str,
        name: str,
        raw_account_id: Optional[str] = None,
        account_status: Optional[int] = None,
        currency: str = "USD",
        timezone_name: Optional[str] = None,
        timezone_offset_hours_utc: Optional[float] = None,
        amount_spent: float = 0.0,
        balance: float = 0.0,
        sync_status: Optional[str] = None,
        last_sync_error: Optional[str] = None,
        mark_synced: bool = False,
    ) -> MetaAdAccount:
        acc = await self.get_account_by_account_id(account_id)
        now = datetime.now(timezone.utc)

        if acc is None:
            acc = MetaAdAccount(
                account_id=account_id,
                raw_account_id=raw_account_id,
                name=name,
                account_status=account_status,
                currency=currency,
                timezone_name=timezone_name,
                timezone_offset_hours_utc=timezone_offset_hours_utc,
                amount_spent=amount_spent,
                balance=balance,
                is_active=True,
                sync_status=sync_status or "idle",
                last_sync_error=last_sync_error,
                last_synced_at=now if mark_synced else None,
            )
            self.session.add(acc)
        else:
            acc.name = name
            if raw_account_id is not None:
                acc.raw_account_id = raw_account_id
            if account_status is not None:
                acc.account_status = account_status
            acc.currency = currency
            if timezone_name is not None:
                acc.timezone_name = timezone_name
            if timezone_offset_hours_utc is not None:
                acc.timezone_offset_hours_utc = timezone_offset_hours_utc
            acc.amount_spent = amount_spent
            acc.balance = balance
            if sync_status is not None:
                acc.sync_status = sync_status
            acc.last_sync_error = last_sync_error
            if mark_synced:
                acc.last_synced_at = now

        await self.session.flush()
        await self.session.refresh(acc)
        return acc

    async def set_account_sync_state(
        self,
        account_id: str,
        *,
        sync_status: str,
        last_sync_error: Optional[str] = None,
        mark_synced: bool = False,
    ) -> Optional[MetaAdAccount]:
        acc = await self.get_account_by_account_id(account_id)
        if not acc:
            return None
        acc.sync_status = sync_status
        acc.last_sync_error = last_sync_error
        if mark_synced:
            acc.last_synced_at = datetime.now(timezone.utc)
        await self.session.flush()
        await self.session.refresh(acc)
        return acc

    async def list_accounts(
        self,
        search: Optional[str] = None,
        skip: int = 0,
        limit: int = 50,
    ) -> tuple[list[dict[str, Any]], int]:
        base = select(MetaAdAccount)
        if search and search.strip():
            term = f"%{search.strip()}%"
            base = base.where(
                or_(
                    MetaAdAccount.name.ilike(term),
                    MetaAdAccount.account_id.ilike(term),
                )
            )

        total = int((await self.session.execute(select(func.count()).select_from(base.subquery()))).scalar() or 0)
        rows = list(
            (await self.session.execute(base.order_by(MetaAdAccount.name.asc()).offset(skip).limit(limit)))
            .scalars()
            .all()
        )

        # Aggregate hierarchy counts per ad_account_id in single queries
        camp_counts = dict(
            (
                await self.session.execute(
                    select(MetaAdCampaign.ad_account_id, func.count(MetaAdCampaign.id)).group_by(
                        MetaAdCampaign.ad_account_id
                    )
                )
            ).all()
        )
        adset_counts = dict(
            (
                await self.session.execute(
                    select(MetaAdSet.ad_account_id, func.count(MetaAdSet.id)).group_by(MetaAdSet.ad_account_id)
                )
            ).all()
        )
        ad_counts = dict(
            (
                await self.session.execute(
                    select(MetaAd.ad_account_id, func.count(MetaAd.id)).group_by(MetaAd.ad_account_id)
                )
            ).all()
        )

        items = [
            {
                "account": a,
                "campaigns_count": int(camp_counts.get(a.account_id, 0) or 0),
                "adsets_count": int(adset_counts.get(a.account_id, 0) or 0),
                "ads_count": int(ad_counts.get(a.account_id, 0) or 0),
            }
            for a in rows
        ]
        return items, total

    # ── Ad Sets ───────────────────────────────────────────────────────────────

    async def get_adset_by_adset_id(self, adset_id: str) -> Optional[MetaAdSet]:
        stmt = select(MetaAdSet).where(MetaAdSet.adset_id == adset_id)
        res = await self.session.execute(stmt)
        return res.scalar_one_or_none()

    async def upsert_adset(
        self,
        *,
        adset_id: str,
        ad_account_id: str,
        ad_account_pk: Optional[int],
        campaign_id: str,
        campaign_pk: int,
        name: str,
        status: str = "ACTIVE",
        effective_status: Optional[str] = None,
        optimization_goal: Optional[str] = None,
        daily_budget: Optional[float] = None,
        lifetime_budget: Optional[float] = None,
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
    ) -> MetaAdSet:
        """Create or update an Ad Set by unique adset_id without altering existing channel mappings."""
        adset = await self.get_adset_by_adset_id(adset_id)
        now = datetime.now(timezone.utc)

        if adset is None:
            adset = MetaAdSet(
                adset_id=adset_id,
                ad_account_id=ad_account_id,
                ad_account_pk=ad_account_pk,
                campaign_id=campaign_id,
                campaign_pk=campaign_pk,
                name=name,
                status=status,
                effective_status=effective_status,
                optimization_goal=optimization_goal,
                daily_budget=daily_budget,
                lifetime_budget=lifetime_budget,
            )
            self.session.add(adset)
        else:
            if ad_account_pk is not None:
                adset.ad_account_pk = ad_account_pk
            adset.ad_account_id = ad_account_id
            adset.campaign_id = campaign_id
            adset.campaign_pk = campaign_pk
            adset.name = name
            adset.status = status
            if effective_status is not None:
                adset.effective_status = effective_status
            if optimization_goal is not None:
                adset.optimization_goal = optimization_goal
            if daily_budget is not None:
                adset.daily_budget = daily_budget
            if lifetime_budget is not None:
                adset.lifetime_budget = lifetime_budget

        _apply_insight_fields(
            adset,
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
            now=now,
        )
        await self.session.flush()
        await self.session.refresh(adset)
        return adset

    async def list_adsets(
        self,
        ad_account_id: Optional[str] = None,
        campaign_id: Optional[str] = None,
        channel_id: Optional[int] = None,
        status: Optional[str] = None,
        search: Optional[str] = None,
        skip: int = 0,
        limit: int = 50,
    ) -> tuple[list[MetaAdSet], int]:
        stmt = select(MetaAdSet)
        if ad_account_id:
            stmt = stmt.where(MetaAdSet.ad_account_id == ad_account_id)
        if campaign_id:
            stmt = stmt.where(MetaAdSet.campaign_id == campaign_id)
        if channel_id is not None:
            stmt = stmt.where(MetaAdSet.associated_channel_id == channel_id)
        if status:
            stmt = stmt.where(MetaAdSet.status == status.upper())
        if search and search.strip():
            term = f"%{search.strip()}%"
            stmt = stmt.where(
                or_(
                    MetaAdSet.name.ilike(term),
                    MetaAdSet.adset_id.ilike(term),
                    MetaAdSet.campaign_id.ilike(term),
                    MetaAdSet.associated_invite_link.ilike(term),
                )
            )

        total = int((await self.session.execute(select(func.count()).select_from(stmt.subquery()))).scalar() or 0)
        rows = list(
            (await self.session.execute(stmt.order_by(MetaAdSet.spend.desc()).offset(skip).limit(limit)))
            .scalars()
            .all()
        )
        return rows, total

    async def link_adset(
        self,
        adset_id: str,
        channel_id: Optional[int],
        invite_link: Optional[str] = None,
    ) -> Optional[MetaAdSet]:
        adset = await self.get_adset_by_adset_id(adset_id)
        if not adset:
            return None
        adset.associated_channel_id = channel_id
        adset.associated_invite_link = invite_link
        await self.session.flush()
        await self.session.refresh(adset)
        return adset

    # ── Ads ───────────────────────────────────────────────────────────────────

    async def get_ad_by_ad_id(self, ad_id: str) -> Optional[MetaAd]:
        stmt = select(MetaAd).where(MetaAd.ad_id == ad_id)
        res = await self.session.execute(stmt)
        return res.scalar_one_or_none()

    async def upsert_ad(
        self,
        *,
        ad_id: str,
        ad_account_id: str,
        ad_account_pk: Optional[int],
        campaign_id: str,
        campaign_pk: int,
        adset_id: str,
        adset_pk: int,
        name: str,
        status: str = "ACTIVE",
        effective_status: Optional[str] = None,
        creative_id: Optional[str] = None,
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
    ) -> MetaAd:
        """Create or update an individual Ad by unique ad_id without altering existing channel mappings."""
        ad = await self.get_ad_by_ad_id(ad_id)
        now = datetime.now(timezone.utc)

        if ad is None:
            ad = MetaAd(
                ad_id=ad_id,
                ad_account_id=ad_account_id,
                ad_account_pk=ad_account_pk,
                campaign_id=campaign_id,
                campaign_pk=campaign_pk,
                adset_id=adset_id,
                adset_pk=adset_pk,
                name=name,
                status=status,
                effective_status=effective_status,
                creative_id=creative_id,
            )
            self.session.add(ad)
        else:
            if ad_account_pk is not None:
                ad.ad_account_pk = ad_account_pk
            ad.ad_account_id = ad_account_id
            ad.campaign_id = campaign_id
            ad.campaign_pk = campaign_pk
            ad.adset_id = adset_id
            ad.adset_pk = adset_pk
            ad.name = name
            ad.status = status
            if effective_status is not None:
                ad.effective_status = effective_status
            if creative_id is not None:
                ad.creative_id = creative_id

        _apply_insight_fields(
            ad,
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
            now=now,
        )
        await self.session.flush()
        await self.session.refresh(ad)
        return ad

    async def list_ads(
        self,
        ad_account_id: Optional[str] = None,
        campaign_id: Optional[str] = None,
        adset_id: Optional[str] = None,
        channel_id: Optional[int] = None,
        status: Optional[str] = None,
        search: Optional[str] = None,
        skip: int = 0,
        limit: int = 50,
    ) -> tuple[list[MetaAd], int]:
        stmt = select(MetaAd)
        if ad_account_id:
            stmt = stmt.where(MetaAd.ad_account_id == ad_account_id)
        if campaign_id:
            stmt = stmt.where(MetaAd.campaign_id == campaign_id)
        if adset_id:
            stmt = stmt.where(MetaAd.adset_id == adset_id)
        if channel_id is not None:
            stmt = stmt.where(MetaAd.associated_channel_id == channel_id)
        if status:
            stmt = stmt.where(MetaAd.status == status.upper())
        if search and search.strip():
            term = f"%{search.strip()}%"
            stmt = stmt.where(
                or_(
                    MetaAd.name.ilike(term),
                    MetaAd.ad_id.ilike(term),
                    MetaAd.adset_id.ilike(term),
                    MetaAd.campaign_id.ilike(term),
                    MetaAd.associated_invite_link.ilike(term),
                )
            )

        total = int((await self.session.execute(select(func.count()).select_from(stmt.subquery()))).scalar() or 0)
        rows = list(
            (await self.session.execute(stmt.order_by(MetaAd.spend.desc()).offset(skip).limit(limit)))
            .scalars()
            .all()
        )
        return rows, total

    async def link_ad(
        self,
        ad_id: str,
        channel_id: Optional[int],
        invite_link: Optional[str] = None,
    ) -> Optional[MetaAd]:
        ad = await self.get_ad_by_ad_id(ad_id)
        if not ad:
            return None
        ad.associated_channel_id = channel_id
        ad.associated_invite_link = invite_link
        await self.session.flush()
        await self.session.refresh(ad)
        return ad

    # ── Hierarchy Mapping Summary & Counts ────────────────────────────────────

    async def get_campaign_hierarchy_stats(self) -> dict[str, dict[str, int]]:
        """Return per-campaign totals and explicit child-mapping counts in lightweight queries."""
        adset_rows = (
            await self.session.execute(
                select(
                    MetaAdSet.campaign_id,
                    func.count(MetaAdSet.id),
                ).group_by(MetaAdSet.campaign_id)
            )
        ).all()
        ad_rows = (
            await self.session.execute(
                select(
                    MetaAd.campaign_id,
                    func.count(MetaAd.id),
                ).group_by(MetaAd.campaign_id)
            )
        ).all()
        mapped_adset_rows = (
            await self.session.execute(
                select(
                    MetaAdSet.campaign_id,
                    func.count(MetaAdSet.id),
                )
                .where(MetaAdSet.associated_channel_id.is_not(None))
                .group_by(MetaAdSet.campaign_id)
            )
        ).all()
        mapped_ad_rows = (
            await self.session.execute(
                select(
                    MetaAd.campaign_id,
                    func.count(MetaAd.id),
                )
                .where(MetaAd.associated_channel_id.is_not(None))
                .group_by(MetaAd.campaign_id)
            )
        ).all()

        stats: dict[str, dict[str, int]] = {}
        for cid, cnt in adset_rows:
            stats.setdefault(cid, {"adsets": 0, "ads": 0, "mapped_children": 0})["adsets"] = int(cnt or 0)
        for cid, cnt in ad_rows:
            stats.setdefault(cid, {"adsets": 0, "ads": 0, "mapped_children": 0})["ads"] = int(cnt or 0)
        for cid, cnt in mapped_adset_rows:
            stats.setdefault(cid, {"adsets": 0, "ads": 0, "mapped_children": 0})["mapped_children"] += int(cnt or 0)
        for cid, cnt in mapped_ad_rows:
            stats.setdefault(cid, {"adsets": 0, "ads": 0, "mapped_children": 0})["mapped_children"] += int(cnt or 0)
        return stats

    async def get_mapped_adset_channel_map(self) -> dict[str, list[tuple[Optional[int], Optional[str], Optional[str]]]]:
        """Return explicit mappings grouped by campaign_id from child Ad Sets and Ads."""
        # Used when summarizing child overrides cleanly
        out: dict[str, list[tuple[Optional[int], Optional[str], Optional[str]]]] = {}
        adsets = (
            await self.session.execute(
                select(MetaAdSet).where(MetaAdSet.associated_channel_id.is_not(None))
            )
        ).scalars().all()
        for s in adsets:
            out.setdefault(s.campaign_id, []).append(
                (s.associated_channel_id, s.channel.title if s.channel else None, s.associated_invite_link)
            )
        ads = (
            await self.session.execute(
                select(MetaAd).where(MetaAd.associated_channel_id.is_not(None))
            )
        ).scalars().all()
        for a in ads:
            out.setdefault(a.campaign_id, []).append(
                (a.associated_channel_id, a.channel.title if a.channel else None, a.associated_invite_link)
            )
        return out

    # ── Sync Status Logs ──────────────────────────────────────────────────────

    async def create_sync_log(
        self,
        *,
        trigger_source: str = "manual",
        ad_account_id: Optional[str] = None,
    ) -> MetaSyncLog:
        log = MetaSyncLog(
            status="running",
            trigger_source=trigger_source,
            ad_account_id=ad_account_id,
            started_at=datetime.now(timezone.utc),
        )
        self.session.add(log)
        await self.session.flush()
        await self.session.refresh(log)
        return log

    async def finish_sync_log(
        self,
        sync_log_id: int,
        *,
        status: str,
        accounts_discovered: int,
        accounts_synced: int,
        campaigns_synced: int,
        adsets_synced: int,
        ads_synced: int,
        errors_count: int,
        error_summary: Optional[str],
        duration_seconds: float,
    ) -> Optional[MetaSyncLog]:
        res = await self.session.execute(select(MetaSyncLog).where(MetaSyncLog.id == sync_log_id))
        log = res.scalar_one_or_none()
        if not log:
            return None
        log.status = status
        log.accounts_discovered = accounts_discovered
        log.accounts_synced = accounts_synced
        log.campaigns_synced = campaigns_synced
        log.adsets_synced = adsets_synced
        log.ads_synced = ads_synced
        log.errors_count = errors_count
        log.error_summary = error_summary
        log.duration_seconds = duration_seconds
        log.completed_at = datetime.now(timezone.utc)
        await self.session.flush()
        await self.session.refresh(log)
        return log

    async def list_sync_logs(self, limit: int = 10) -> list[MetaSyncLog]:
        stmt = select(MetaSyncLog).order_by(MetaSyncLog.id.desc()).limit(limit)
        res = await self.session.execute(stmt)
        return list(res.scalars().all())
