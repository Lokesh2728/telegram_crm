"""Service for live Playground evaluation and snapshot history persistence."""

from datetime import datetime, timezone
from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import TelegramAppException
from app.managers.meta_ads_manager import MetaAdsManager, get_meta_ads_manager
from app.models.meta_playground_snapshot import MetaPlaygroundSnapshot
from app.repositories.channel_repository import TelegramChannelRepository
from app.repositories.meta_campaign_repository import MetaCampaignRepository
from app.repositories.meta_hierarchy_repository import MetaHierarchyRepository
from app.repositories.playground_repository import PlaygroundRepository
from app.schemas.pagination import build_pagination_meta
from app.schemas.playground import (
    CreatePlaygroundSnapshotRequest,
    PlaygroundEvaluateRequest,
    PlaygroundEvaluationResult,
    PlaygroundSnapshotItem,
    PlaygroundSnapshotListResponse,
)
from app.services.join_request_service import JoinRequestService
from app.services.meta_ads_service import _build_events_breakdown_and_cpr
from app.utils.date_utils import parse_ist_date_range


def _compute_unit_economics(
    *,
    spend: float,
    impressions: int,
    clicks: int,
    total_join_requests: int,
    pending_requests: int,
    approved_members: int,
) -> dict[str, float]:
    """Compute zero-safe CPC, CPM, Cost/Pending, CPJ, CPS, and Click-to-Join rate."""
    return {
        "cpc": round(spend / clicks, 2) if clicks > 0 else 0.0,
        "cpm": round((spend / impressions) * 1000, 2) if impressions > 0 else 0.0,
        "cost_per_pending_request": round(spend / pending_requests, 2) if pending_requests > 0 else 0.0,
        "cost_per_join": round(spend / total_join_requests, 2) if total_join_requests > 0 else 0.0,
        "cost_per_approved_member": round(spend / approved_members, 2) if approved_members > 0 else 0.0,
        "click_to_join_rate_pct": round((total_join_requests / clicks) * 100, 2) if clicks > 0 else 0.0,
    }


def _map_snapshot_to_item(snap: MetaPlaygroundSnapshot) -> PlaygroundSnapshotItem:
    return PlaygroundSnapshotItem(
        id=snap.id,
        title=snap.title,
        notes=snap.notes,
        campaign_id=snap.campaign_id,
        campaign_name=snap.campaign_name,
        channel_id=snap.channel_id,
        channel_title=snap.channel_title,
        date_start=snap.date_start,
        date_end=snap.date_end,
        is_live_data=snap.is_live_data,
        currency=snap.currency,
        total_spend=snap.total_spend,
        total_impressions=snap.total_impressions,
        total_reach=snap.total_reach,
        total_clicks=snap.total_clicks,
        ctr_pct=snap.ctr_pct,
        cpc=snap.cpc,
        cpm=snap.cpm,
        primary_results=snap.primary_results,
        primary_result_label=snap.primary_result_label,
        cost_per_result=snap.cost_per_result,
        total_join_requests=snap.total_join_requests,
        total_pending_requests=snap.total_pending_requests,
        total_approved_members=snap.total_approved_members,
        total_declined_requests=snap.total_declined_requests,
        cost_per_pending_request=snap.cost_per_pending_request,
        cost_per_join=snap.cost_per_join,
        cost_per_approved_member=snap.cost_per_approved_member,
        click_to_join_rate_pct=snap.click_to_join_rate_pct,
        created_at=snap.created_at,
    )


class PlaygroundService:
    """Evaluates ad campaign vs channel performance dynamically without mutating campaign mappings."""

    def __init__(
        self,
        db_session: AsyncSession,
        meta_manager: Optional[MetaAdsManager] = None,
    ) -> None:
        self.session = db_session
        self.channel_repo = TelegramChannelRepository(db_session)
        self.campaign_repo = MetaCampaignRepository(db_session)
        self.hierarchy_repo = MetaHierarchyRepository(db_session)
        self.playground_repo = PlaygroundRepository(db_session)
        self.meta_manager = meta_manager or get_meta_ads_manager()

    async def evaluate(self, req: PlaygroundEvaluateRequest) -> PlaygroundEvaluationResult:
        """Evaluate live or All-Time attribution between any Campaign/AdSet/Ad and any Telegram Channel."""
        channel = await self.channel_repo.get_by_id(req.channel_id)
        if not channel:
            raise TelegramAppException(
                f"Channel with ID {req.channel_id} not found.",
                status_code=404,
                error_code="CHANNEL_NOT_FOUND",
            )

        level = req.level or "campaign"
        target_id = (req.entity_id or req.campaign_id or "").strip()
        if not target_id:
            raise TelegramAppException(
                "Please select a Campaign, Ad Set, or Ad to evaluate.",
                status_code=400,
                error_code="ENTITY_ID_REQUIRED",
            )

        has_dates = bool(req.start_date and req.end_date)
        db_ad = await self.hierarchy_repo.get_ad_by_ad_id(target_id) if level == "ad" else None
        db_adset = await self.hierarchy_repo.get_adset_by_adset_id(target_id) if level == "adset" else None
        parent_camp_id = (
            db_ad.campaign_id if db_ad else (db_adset.campaign_id if db_adset else target_id)
        )
        db_campaign = await self.campaign_repo.get_by_campaign_id(parent_camp_id)
        db_entity = db_ad if level == "ad" else (db_adset if level == "adset" else db_campaign)

        # 1. Resolve Meta entity metrics (live date-bounded or DB All-Time)
        if has_dates:
            live_rows = await self.meta_manager.get_level_with_insights(
                level=level,
                start_date=req.start_date,
                end_date=req.end_date,
                force_refresh=req.refresh,
            )
            id_key = "ad_id" if level == "ad" else ("adset_id" if level == "adset" else "campaign_id")
            live_match = next((r for r in live_rows if r.get(id_key) == target_id), None)
            if not live_match and not db_entity:
                raise TelegramAppException(
                    f"Meta {level} with ID '{target_id}' not found.",
                    status_code=404,
                    error_code="CAMPAIGN_NOT_FOUND",
                )

            if live_match:
                entity_name = live_match["name"]
                eff_campaign_id = live_match.get("campaign_id") or parent_camp_id
                if db_campaign is None and eff_campaign_id:
                    db_campaign = await self.campaign_repo.get_by_campaign_id(eff_campaign_id)
                campaign_name = db_campaign.name if db_campaign else entity_name
                currency = live_match["currency"]
                spend = float(live_match["spend"] or 0.0)
                impressions = int(live_match["impressions"] or 0)
                reach = int(live_match.get("reach", 0) or 0)
                clicks = int(live_match["clicks"] or 0)
                ctr = float(live_match.get("ctr", 0.0) or 0.0)
                raw_actions = live_match.get("actions")
                raw_conversions = live_match.get("conversions")
                raw_cost_per_action = live_match.get("cost_per_action_type")
                eff_start = live_match.get("date_start") or req.start_date
                eff_end = live_match.get("date_stop") or req.end_date
            else:
                assert db_entity is not None
                entity_name = db_entity.name
                eff_campaign_id = parent_camp_id
                campaign_name = db_campaign.name if db_campaign else entity_name
                currency = db_entity.currency or "INR"
                spend = 0.0
                impressions = 0
                reach = 0
                clicks = 0
                ctr = 0.0
                raw_actions = []
                raw_conversions = []
                raw_cost_per_action = []
                eff_start = req.start_date
                eff_end = req.end_date
        else:
            if not db_entity:
                raise TelegramAppException(
                    f"Meta {level} with ID '{target_id}' not found.",
                    status_code=404,
                    error_code="CAMPAIGN_NOT_FOUND",
                )
            entity_name = db_entity.name
            eff_campaign_id = parent_camp_id
            campaign_name = db_campaign.name if db_campaign else entity_name
            currency = db_entity.currency or "INR"
            spend = float(db_entity.spend or 0.0)
            impressions = int(db_entity.impressions or 0)
            reach = int(db_entity.reach or 0)
            clicks = int(db_entity.clicks or 0)
            ctr = float(db_entity.ctr or 0.0)
            raw_actions = db_entity.raw_actions
            raw_conversions = db_entity.raw_conversions
            raw_cost_per_action = db_entity.raw_cost_per_action_type
            eff_start = None
            eff_end = None

        # 2. Resolve channel-wide Telegram funnel counts bounded by optional IST date range
        jr_service = JoinRequestService(self.session)
        if req.refresh:
            await jr_service.ensure_fresh_sync(channel_id=channel.id, force=True)

        summary = await jr_service.get_summary(
            channel_id=channel.id,
            start_date=req.start_date if has_dates else None,
            end_date=req.end_date if has_dates else None,
            live=has_dates,
        )

        # 3. Compute preset attribution ratios & CPR breakdown
        economics = _compute_unit_economics(
            spend=spend,
            impressions=impressions,
            clicks=clicks,
            total_join_requests=summary.total_count,
            pending_requests=summary.pending_count,
            approved_members=summary.approved_count,
        )

        breakdown, primary_results, primary_label, cpr = _build_events_breakdown_and_cpr(
            spend=spend,
            raw_actions=raw_actions,
            raw_conversions=raw_conversions,
            raw_cost_per_action_type=raw_cost_per_action,
            total_requests=summary.total_count,
            approved_count=summary.approved_count,
            result_mode=(db_campaign.result_mode if db_campaign else "auto") or "auto",
            result_event_name=db_campaign.result_event_name if db_campaign else None,
            result_formula_events=list(db_campaign.result_formula_events or []) if db_campaign else [],
            manual_results_count=db_campaign.manual_results_count if db_campaign else None,
            manual_result_label=db_campaign.manual_result_label if db_campaign else None,
        )

        return PlaygroundEvaluationResult(
            entity_type=level,
            entity_id=target_id,
            entity_name=entity_name,
            campaign_id=eff_campaign_id,
            campaign_name=campaign_name,
            channel_id=channel.id,
            channel_title=channel.title,
            date_start=eff_start,
            date_end=eff_end,
            is_live_data=has_dates,
            currency=currency,
            total_spend=spend,
            total_impressions=impressions,
            total_reach=reach,
            total_clicks=clicks,
            ctr_pct=round(ctr, 2),
            cpc=economics["cpc"],
            cpm=economics["cpm"],
            primary_results=primary_results,
            primary_result_label=primary_label,
            cost_per_result=cpr,
            total_join_requests=summary.total_count,
            total_pending_requests=summary.pending_count,
            total_approved_members=summary.approved_count,
            total_declined_requests=summary.declined_count,
            cost_per_pending_request=economics["cost_per_pending_request"],
            cost_per_join=economics["cost_per_join"],
            cost_per_approved_member=economics["cost_per_approved_member"],
            click_to_join_rate_pct=economics["click_to_join_rate_pct"],
            evaluated_at=datetime.now(timezone.utc),
            events_breakdown=breakdown,
        )

    async def save_snapshot(self, payload: CreatePlaygroundSnapshotRequest) -> PlaygroundSnapshotItem:
        """Persist a calculated evaluation snapshot into database history."""
        scope = (
            f"{payload.date_start} → {payload.date_end}"
            if payload.date_start and payload.date_end
            else "All-Time"
        )
        eff_title = (payload.title or "").strip() or f"{payload.campaign_name} × {payload.channel_title} ({scope})"
        eff_notes = payload.notes.strip() if payload.notes and payload.notes.strip() else None

        channel = await self.channel_repo.get_by_id(payload.channel_id)
        safe_channel_id = channel.id if channel else None

        economics = _compute_unit_economics(
            spend=payload.total_spend,
            impressions=payload.total_impressions,
            clicks=payload.total_clicks,
            total_join_requests=payload.total_join_requests,
            pending_requests=payload.total_pending_requests,
            approved_members=payload.total_approved_members,
        )

        snap = MetaPlaygroundSnapshot(
            title=eff_title[:255],
            notes=eff_notes,
            campaign_id=payload.campaign_id,
            campaign_name=payload.campaign_name[:255],
            channel_id=safe_channel_id,
            channel_title=payload.channel_title[:255],
            date_start=payload.date_start,
            date_end=payload.date_end,
            is_live_data=payload.is_live_data,
            currency=payload.currency or "INR",
            total_spend=round(payload.total_spend, 2),
            total_impressions=payload.total_impressions,
            total_reach=payload.total_reach,
            total_clicks=payload.total_clicks,
            ctr_pct=round(payload.ctr_pct, 2),
            cpc=economics["cpc"],
            cpm=economics["cpm"],
            primary_results=payload.primary_results,
            primary_result_label=(payload.primary_result_label or "Results")[:128],
            cost_per_result=round(payload.cost_per_result, 2),
            total_join_requests=payload.total_join_requests,
            total_pending_requests=payload.total_pending_requests,
            total_approved_members=payload.total_approved_members,
            total_declined_requests=payload.total_declined_requests,
            cost_per_pending_request=economics["cost_per_pending_request"],
            cost_per_join=economics["cost_per_join"],
            cost_per_approved_member=economics["cost_per_approved_member"],
            click_to_join_rate_pct=economics["click_to_join_rate_pct"],
        )
        saved = await self.playground_repo.create_snapshot(snap)
        return _map_snapshot_to_item(saved)

    async def list_snapshots(
        self,
        search: Optional[str] = None,
        campaign_id: Optional[str] = None,
        channel_id: Optional[int] = None,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        skip: int = 0,
        limit: int = 20,
        page: Optional[int] = None,
    ) -> PlaygroundSnapshotListResponse:
        """Return paginated saved playground snapshots filtered optionally by search/date/IDs."""
        start_utc, end_utc = parse_ist_date_range(start_date, end_date)
        rows, total = await self.playground_repo.list_snapshots(
            search=search,
            campaign_id=campaign_id,
            channel_id=channel_id,
            start_utc=start_utc,
            end_utc=end_utc,
            skip=skip,
            limit=limit,
        )
        effective_page = page if page is not None else ((skip // max(1, limit)) + 1)
        meta = build_pagination_meta(total=total, page=effective_page, page_size=limit)
        return PlaygroundSnapshotListResponse(
            **meta.model_dump(),
            items=[_map_snapshot_to_item(r) for r in rows],
        )

    async def delete_snapshot(self, snapshot_id: int) -> bool:
        """Delete a saved snapshot or raise 404 if missing."""
        deleted = await self.playground_repo.delete_snapshot(snapshot_id)
        if not deleted:
            raise TelegramAppException(
                f"Playground snapshot with ID {snapshot_id} not found.",
                status_code=404,
                error_code="SNAPSHOT_NOT_FOUND",
            )
        return True
