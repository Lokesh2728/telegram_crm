"""Service for Meta Ads multi-account hierarchy synchronization, CPR rules, and ROI attribution (Phase 6)."""

from datetime import datetime
import time
from typing import Any, Literal, Optional
from sqlalchemy import case, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import TelegramAppException
from app.core.logging import get_logger
from app.managers.meta_ads_manager import MetaAdsManager, get_meta_ads_manager
from app.managers.telegram_client_manager import get_telegram_client_manager
from app.models.meta_ad import MetaAd
from app.models.meta_ad_account import MetaAdAccount
from app.models.meta_ad_campaign import MetaAdCampaign
from app.models.meta_ad_set import MetaAdSet
from app.models.meta_sync_log import MetaSyncLog
from app.models.telegram_channel import TelegramChannel
from app.models.telegram_join_request import TelegramJoinRequest
from app.repositories.channel_repository import TelegramChannelRepository
from app.repositories.meta_campaign_repository import MetaCampaignRepository
from app.repositories.meta_hierarchy_repository import MetaHierarchyRepository
from app.repositories.telegram_repository import TelegramRepository
from app.schemas.meta_ads import (
    CreateMetaCampaignRequest,
    LinkCampaignRequest,
    MetaActionMetricItem,
    MetaAdAccountItem,
    MetaAdAccountListResponse,
    MetaAdItem,
    MetaAdListResponse,
    MetaAdSetItem,
    MetaAdSetListResponse,
    MetaAttributionListResponse,
    MetaAttributionReport,
    MetaAttributionSummary,
    MetaCampaignItem,
    MetaCampaignListResponse,
    MetaCampaignSyncResponse,
    MetaFullSyncResponse,
    MetaSyncLogItem,
    MetaSyncStatusResponse,
    UpdateCampaignCprRuleRequest,
)
from app.schemas.pagination import build_pagination_meta
from app.utils.date_utils import parse_ist_date_range

logger = get_logger(__name__)

_EVENT_LABEL_OVERRIDES = {
    "offsite_conversion.fb_pixel_custom": "FB Pixel Custom",
    "subscribe_total": "Subscribe (Total)",
    "subscribe_website": "Subscribe (Website)",
    "start_trial_total": "Start Trial (Total)",
    "start_trial_website": "Start Trial (Website)",
    "landing_page_view": "Landing Page View",
    "omni_landing_page_view": "Omni Landing Page View",
    "link_click": "Link Click",
    "post_engagement": "Post Engagement",
    "page_engagement": "Page Engagement",
    "video_view": "Video View",
    "telegram.join_requests": "Telegram Join Requests",
    "telegram.approved_members": "Telegram Approved Members",
}

_AUTO_RESULT_PRIORITY = [
    "subscribe_total",
    "start_trial_total",
    "offsite_conversion.fb_pixel_custom",
    "subscribe_website",
    "start_trial_website",
    "landing_page_view",
    "link_click",
]


def _humanize_event_label(action_type: str) -> str:
    if action_type in _EVENT_LABEL_OVERRIDES:
        return _EVENT_LABEL_OVERRIDES[action_type]
    cleaned = action_type.replace("offsite_conversion.", "").replace("offsite_", "")
    return cleaned.replace("_", " ").replace(".", " ").title()


def resolve_effective_channel_mapping(
    *,
    ad: Optional[MetaAd] = None,
    adset: Optional[MetaAdSet] = None,
    campaign: Optional[MetaAdCampaign] = None,
) -> tuple[Optional[int], Optional[str], Optional[str], Literal["ad", "adset", "campaign", "unmapped"]]:
    """Resolve effective Telegram channel mapping using priority: Ad -> Ad Set -> Campaign."""
    if ad is not None and ad.associated_channel_id is not None:
        return (
            ad.associated_channel_id,
            ad.channel.title if ad.channel else None,
            ad.associated_invite_link,
            "ad",
        )
    if adset is not None and adset.associated_channel_id is not None:
        return (
            adset.associated_channel_id,
            adset.channel.title if adset.channel else None,
            adset.associated_invite_link,
            "adset",
        )
    if campaign is not None and campaign.associated_channel_id is not None:
        return (
            campaign.associated_channel_id,
            campaign.channel.title if campaign.channel else None,
            campaign.associated_invite_link,
            "campaign",
        )
    return None, None, None, "unmapped"


def _map_campaign_to_item(
    camp: MetaAdCampaign,
    stats: Optional[dict[str, int]] = None,
) -> MetaCampaignItem:
    """Helper to convert ORM model to Pydantic schema."""
    st = stats or {}
    return MetaCampaignItem(
        id=camp.id,
        ad_account_pk=camp.ad_account_pk,
        ad_account_id=camp.ad_account_id,
        campaign_id=camp.campaign_id,
        name=camp.name,
        status=camp.status,
        effective_status=camp.effective_status,
        objective=camp.objective,
        associated_channel_id=camp.associated_channel_id,
        associated_channel_title=camp.channel.title if camp.channel else None,
        associated_invite_link=camp.associated_invite_link,
        adsets_count=st.get("adsets", 0),
        ads_count=st.get("ads", 0),
        child_mapped_count=st.get("mapped_children", 0),
        spend=camp.spend,
        currency=camp.currency,
        impressions=camp.impressions,
        reach=camp.reach or 0,
        frequency=camp.frequency or 0.0,
        clicks=camp.clicks,
        inline_link_clicks=camp.inline_link_clicks or 0,
        outbound_clicks=camp.outbound_clicks or 0,
        ctr=camp.ctr or 0.0,
        cpc=camp.cpc,
        cpm=camp.cpm,
        result_mode=camp.result_mode or "auto",
        result_event_name=camp.result_event_name,
        result_formula_events=list(camp.result_formula_events or []),
        manual_results_count=camp.manual_results_count,
        manual_result_label=camp.manual_result_label,
        last_synced_at=camp.last_synced_at,
    )


def _map_account_to_item(
    acc: MetaAdAccount,
    *,
    campaigns_count: int = 0,
    adsets_count: int = 0,
    ads_count: int = 0,
) -> MetaAdAccountItem:
    return MetaAdAccountItem(
        id=acc.id,
        account_id=acc.account_id,
        raw_account_id=acc.raw_account_id,
        name=acc.name,
        account_status=acc.account_status,
        currency=acc.currency,
        timezone_name=acc.timezone_name,
        amount_spent=acc.amount_spent,
        balance=acc.balance,
        is_active=acc.is_active,
        sync_status=acc.sync_status,
        last_sync_error=acc.last_sync_error,
        last_synced_at=acc.last_synced_at,
        campaigns_count=campaigns_count,
        adsets_count=adsets_count,
        ads_count=ads_count,
    )


def _map_adset_to_item(adset: MetaAdSet, ads_count: int = 0) -> MetaAdSetItem:
    eff_ch_id, eff_ch_title, eff_link, source = resolve_effective_channel_mapping(
        adset=adset,
        campaign=adset.campaign,
    )
    return MetaAdSetItem(
        id=adset.id,
        adset_id=adset.adset_id,
        ad_account_id=adset.ad_account_id,
        campaign_id=adset.campaign_id,
        campaign_name=adset.campaign.name if adset.campaign else None,
        name=adset.name,
        status=adset.status,
        effective_status=adset.effective_status,
        optimization_goal=adset.optimization_goal,
        daily_budget=adset.daily_budget,
        lifetime_budget=adset.lifetime_budget,
        associated_channel_id=adset.associated_channel_id,
        associated_channel_title=adset.channel.title if adset.channel else None,
        associated_invite_link=adset.associated_invite_link,
        effective_channel_id=eff_ch_id,
        effective_channel_title=eff_ch_title,
        effective_invite_link=eff_link,
        mapping_source=source,
        spend=adset.spend,
        currency=adset.currency,
        impressions=adset.impressions,
        reach=adset.reach,
        clicks=adset.clicks,
        ctr=adset.ctr,
        cpc=adset.cpc,
        cpm=adset.cpm,
        ads_count=ads_count,
        last_synced_at=adset.last_synced_at,
    )


def _map_ad_to_item(ad: MetaAd) -> MetaAdItem:
    eff_ch_id, eff_ch_title, eff_link, source = resolve_effective_channel_mapping(
        ad=ad,
        adset=ad.adset,
        campaign=ad.campaign,
    )
    return MetaAdItem(
        id=ad.id,
        ad_id=ad.ad_id,
        ad_account_id=ad.ad_account_id,
        campaign_id=ad.campaign_id,
        campaign_name=ad.campaign.name if ad.campaign else None,
        adset_id=ad.adset_id,
        adset_name=ad.adset.name if ad.adset else None,
        name=ad.name,
        status=ad.status,
        effective_status=ad.effective_status,
        creative_id=ad.creative_id,
        associated_channel_id=ad.associated_channel_id,
        associated_channel_title=ad.channel.title if ad.channel else None,
        associated_invite_link=ad.associated_invite_link,
        effective_channel_id=eff_ch_id,
        effective_channel_title=eff_ch_title,
        effective_invite_link=eff_link,
        mapping_source=source,
        spend=ad.spend,
        currency=ad.currency,
        impressions=ad.impressions,
        reach=ad.reach,
        clicks=ad.clicks,
        ctr=ad.ctr,
        cpc=ad.cpc,
        cpm=ad.cpm,
        last_synced_at=ad.last_synced_at,
    )


def _map_sync_log(log: MetaSyncLog) -> MetaSyncLogItem:
    return MetaSyncLogItem(
        id=log.id,
        status=log.status,
        trigger_source=log.trigger_source,
        ad_account_id=log.ad_account_id,
        accounts_discovered=log.accounts_discovered,
        accounts_synced=log.accounts_synced,
        campaigns_synced=log.campaigns_synced,
        adsets_synced=log.adsets_synced,
        ads_synced=log.ads_synced,
        errors_count=log.errors_count,
        error_summary=log.error_summary,
        started_at=log.started_at,
        completed_at=log.completed_at,
        duration_seconds=log.duration_seconds,
    )


def _build_events_breakdown_and_cpr(
    spend: float,
    raw_actions: Any,
    raw_conversions: Any,
    raw_cost_per_action_type: Any,
    total_requests: int,
    approved_count: int,
    result_mode: str = "auto",
    result_event_name: Optional[str] = None,
    result_formula_events: Optional[list[str]] = None,
    manual_results_count: Optional[int] = None,
    manual_result_label: Optional[str] = None,
) -> tuple[list[MetaActionMetricItem], int, str, float]:
    """Normalize Meta actions/conversions/cost_per_action_type + Telegram metrics and resolve primary CPR."""
    cpa_map: dict[str, float] = {}
    if isinstance(raw_cost_per_action_type, list):
        for entry in raw_cost_per_action_type:
            at = entry.get("action_type")
            if at:
                try:
                    cpa_map[str(at)] = float(entry.get("value", 0.0) or 0.0)
                except (TypeError, ValueError):
                    continue

    seen: dict[str, MetaActionMetricItem] = {}

    def _add_entries(items: Any, source: str) -> None:
        if not isinstance(items, list):
            return
        for entry in items:
            at = str(entry.get("action_type") or "").strip()
            if not at:
                continue
            try:
                val = int(float(entry.get("value", 0) or 0))
            except (TypeError, ValueError):
                val = 0
            cpa = cpa_map.get(at)
            if cpa is None:
                cpa = round(spend / val, 2) if (val > 0 and spend > 0) else 0.0
            else:
                cpa = round(cpa, 2)

            if at not in seen:
                seen[at] = MetaActionMetricItem(
                    action_type=at,
                    label=_humanize_event_label(at),
                    value=val,
                    cost_per_action=cpa,
                    source=source,  # type: ignore[arg-type]
                )

    _add_entries(raw_conversions, "conversions")
    _add_entries(raw_actions, "actions")

    for at, cpa_val in cpa_map.items():
        if at not in seen:
            inferred_val = int(round(spend / cpa_val)) if (cpa_val > 0 and spend > 0) else 0
            seen[at] = MetaActionMetricItem(
                action_type=at,
                label=_humanize_event_label(at),
                value=inferred_val,
                cost_per_action=round(cpa_val, 2),
                source="cost_per_action_type",
            )

    seen["telegram.join_requests"] = MetaActionMetricItem(
        action_type="telegram.join_requests",
        label="Telegram Join Requests",
        value=total_requests,
        cost_per_action=round(spend / total_requests, 2) if total_requests > 0 else 0.0,
        source="telegram",
    )
    seen["telegram.approved_members"] = MetaActionMetricItem(
        action_type="telegram.approved_members",
        label="Telegram Approved Members",
        value=approved_count,
        cost_per_action=round(spend / approved_count, 2) if approved_count > 0 else 0.0,
        source="telegram",
    )

    breakdown = list(seen.values())
    mode = (result_mode or "auto").lower()
    formula_keys = result_formula_events or []

    if mode == "manual" and manual_results_count is not None:
        primary_results = max(0, int(manual_results_count))
        primary_label = (manual_result_label or "Manual Results").strip()
        cpr = round(spend / primary_results, 2) if primary_results > 0 else 0.0
        return breakdown, primary_results, primary_label, cpr

    if mode == "formula" and formula_keys:
        total_formula = sum(seen[k].value for k in formula_keys if k in seen)
        default_lbl = " + ".join(seen[k].label if k in seen else _humanize_event_label(k) for k in formula_keys[:2])
        if len(formula_keys) > 2:
            default_lbl += f" +{len(formula_keys) - 2}"
        primary_label = (manual_result_label or default_lbl or "Custom Formula").strip()
        cpr = round(spend / total_formula, 2) if total_formula > 0 else 0.0
        return breakdown, total_formula, primary_label, cpr

    if mode == "telegram_metric":
        key = "telegram.approved_members" if result_event_name in ("telegram.approved_members", "approved_members") else "telegram.join_requests"
        metric = seen[key]
        label = (manual_result_label or metric.label).strip()
        return breakdown, metric.value, label, metric.cost_per_action

    if mode == "meta_event" and result_event_name:
        if result_event_name in seen:
            metric = seen[result_event_name]
            label = (manual_result_label or metric.label).strip()
            return breakdown, metric.value, label, metric.cost_per_action
        return breakdown, 0, (manual_result_label or _humanize_event_label(result_event_name)).strip(), 0.0

    for priority_key in _AUTO_RESULT_PRIORITY:
        if priority_key in seen and seen[priority_key].value > 0:
            metric = seen[priority_key]
            return breakdown, metric.value, metric.label, metric.cost_per_action

    for item in breakdown:
        if item.action_type.startswith("offsite_") and item.value > 0:
            return breakdown, item.value, item.label, item.cost_per_action

    if total_requests > 0:
        metric = seen["telegram.join_requests"]
        return breakdown, metric.value, metric.label, metric.cost_per_action

    return breakdown, 0, "No Results", 0.0


class MetaAdsService:
    """Orchestrates Meta Graph API discovery/sync across Ad Accounts -> Campaigns -> Ad Sets -> Ads and ROI attribution."""

    def __init__(
        self,
        db_session: AsyncSession,
        meta_manager: Optional[MetaAdsManager] = None,
    ) -> None:
        self.session = db_session
        self.campaign_repo = MetaCampaignRepository(db_session)
        self.hierarchy_repo = MetaHierarchyRepository(db_session)
        self.channel_repo = TelegramChannelRepository(db_session)
        self.meta_manager = meta_manager or get_meta_ads_manager()

    # ── Sync Engine ───────────────────────────────────────────────────────────

    async def _persist_account_hierarchy(
        self,
        *,
        account_row: MetaAdAccount,
        campaigns_data: list[dict[str, Any]],
        adsets_data: list[dict[str, Any]],
        ads_data: list[dict[str, Any]],
    ) -> tuple[list[MetaAdCampaign], int, int]:
        """Idempotently upsert Campaigns, Ad Sets, and Ads for an account preserving existing channel mappings."""
        camp_pk_map: dict[str, int] = {}
        saved_campaigns: list[MetaAdCampaign] = []

        for c in campaigns_data:
            saved_c = await self.campaign_repo.upsert_campaign(
                ad_account_id=account_row.account_id,
                ad_account_pk=account_row.id,
                campaign_id=c["campaign_id"],
                name=c["name"],
                status=c.get("status", "UNKNOWN"),
                effective_status=c.get("effective_status"),
                objective=c.get("objective"),
                spend=c["spend"],
                currency=c["currency"],
                impressions=c["impressions"],
                clicks=c["clicks"],
                cpc=c["cpc"],
                cpm=c["cpm"],
                reach=c.get("reach", 0),
                frequency=c.get("frequency", 0.0),
                inline_link_clicks=c.get("inline_link_clicks", 0),
                outbound_clicks=c.get("outbound_clicks", 0),
                ctr=c.get("ctr", 0.0),
                raw_actions=c.get("actions"),
                raw_conversions=c.get("conversions"),
                raw_cost_per_action_type=c.get("cost_per_action_type"),
            )
            camp_pk_map[saved_c.campaign_id] = saved_c.id
            saved_campaigns.append(saved_c)

        adset_pk_map: dict[str, int] = {}
        adsets_synced = 0
        for s in adsets_data:
            camp_pk = camp_pk_map.get(s["campaign_id"])
            if camp_pk is None:
                parent_camp = await self.campaign_repo.get_by_campaign_id(s["campaign_id"])
                if parent_camp:
                    camp_pk = parent_camp.id
                    camp_pk_map[parent_camp.campaign_id] = parent_camp.id
            if camp_pk is None:
                logger.warning("Skipping orphan Ad Set %s (missing campaign %s)", s["adset_id"], s["campaign_id"])
                continue

            saved_s = await self.hierarchy_repo.upsert_adset(
                adset_id=s["adset_id"],
                ad_account_id=account_row.account_id,
                ad_account_pk=account_row.id,
                campaign_id=s["campaign_id"],
                campaign_pk=camp_pk,
                name=s["name"],
                status=s.get("status", "UNKNOWN"),
                effective_status=s.get("effective_status"),
                optimization_goal=s.get("optimization_goal"),
                daily_budget=s.get("daily_budget"),
                lifetime_budget=s.get("lifetime_budget"),
                spend=s["spend"],
                currency=s["currency"],
                impressions=s["impressions"],
                clicks=s["clicks"],
                cpc=s["cpc"],
                cpm=s["cpm"],
                reach=s.get("reach", 0),
                frequency=s.get("frequency", 0.0),
                inline_link_clicks=s.get("inline_link_clicks", 0),
                outbound_clicks=s.get("outbound_clicks", 0),
                ctr=s.get("ctr", 0.0),
                raw_actions=s.get("actions"),
                raw_conversions=s.get("conversions"),
                raw_cost_per_action_type=s.get("cost_per_action_type"),
            )
            adset_pk_map[saved_s.adset_id] = saved_s.id
            adsets_synced += 1

        ads_synced = 0
        for a in ads_data:
            camp_pk = camp_pk_map.get(a["campaign_id"])
            adset_pk = adset_pk_map.get(a["adset_id"])
            if camp_pk is None:
                parent_camp = await self.campaign_repo.get_by_campaign_id(a["campaign_id"])
                if parent_camp:
                    camp_pk = parent_camp.id
            if adset_pk is None:
                parent_set = await self.hierarchy_repo.get_adset_by_adset_id(a["adset_id"])
                if parent_set:
                    adset_pk = parent_set.id
            if camp_pk is None or adset_pk is None:
                logger.warning(
                    "Skipping orphan Ad %s (campaign=%s, adset=%s)",
                    a["ad_id"],
                    a["campaign_id"],
                    a["adset_id"],
                )
                continue

            await self.hierarchy_repo.upsert_ad(
                ad_id=a["ad_id"],
                ad_account_id=account_row.account_id,
                ad_account_pk=account_row.id,
                campaign_id=a["campaign_id"],
                campaign_pk=camp_pk,
                adset_id=a["adset_id"],
                adset_pk=adset_pk,
                name=a["name"],
                status=a.get("status", "UNKNOWN"),
                effective_status=a.get("effective_status"),
                creative_id=a.get("creative_id"),
                spend=a["spend"],
                currency=a["currency"],
                impressions=a["impressions"],
                clicks=a["clicks"],
                cpc=a["cpc"],
                cpm=a["cpm"],
                reach=a.get("reach", 0),
                frequency=a.get("frequency", 0.0),
                inline_link_clicks=a.get("inline_link_clicks", 0),
                outbound_clicks=a.get("outbound_clicks", 0),
                ctr=a.get("ctr", 0.0),
                raw_actions=a.get("actions"),
                raw_conversions=a.get("conversions"),
                raw_cost_per_action_type=a.get("cost_per_action_type"),
            )
            ads_synced += 1

        return saved_campaigns, adsets_synced, ads_synced

    async def sync_all_hierarchy(
        self,
        *,
        ad_account_id: Optional[str] = None,
        access_token: Optional[str] = None,
        date_preset: str = "maximum",
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        trigger_source: str = "manual",
    ) -> MetaFullSyncResponse:
        """Automatically discover and synchronize all accessible Ad Accounts, Campaigns, Ad Sets, and Ads."""
        t0 = time.monotonic()
        sync_log = await self.hierarchy_repo.create_sync_log(
            trigger_source=trigger_source,
            ad_account_id=ad_account_id,
        )

        accounts_discovered = 0
        accounts_synced = 0
        total_campaigns = 0
        total_adsets = 0
        total_ads = 0
        errors: list[str] = []
        account_items: list[MetaAdAccountItem] = []

        try:
            if ad_account_id:
                clean_id = ad_account_id if ad_account_id.startswith("act_") else f"act_{ad_account_id}"
                target_accounts = [{"account_id": clean_id, "name": clean_id, "currency": "USD"}]
            else:
                target_accounts = await self.meta_manager.get_accessible_ad_accounts(
                    access_token=access_token,
                    force_refresh=True,
                )

            accounts_discovered = len(target_accounts)

            for acc_meta in target_accounts:
                acc_id = acc_meta["account_id"]
                acc_row = await self.hierarchy_repo.upsert_ad_account(
                    account_id=acc_id,
                    raw_account_id=acc_meta.get("raw_account_id"),
                    name=acc_meta.get("name") or acc_id,
                    account_status=acc_meta.get("account_status"),
                    currency=acc_meta.get("currency", "USD"),
                    timezone_name=acc_meta.get("timezone_name"),
                    timezone_offset_hours_utc=acc_meta.get("timezone_offset_hours_utc"),
                    amount_spent=float(acc_meta.get("amount_spent", 0.0) or 0.0),
                    balance=float(acc_meta.get("balance", 0.0) or 0.0),
                    sync_status="syncing",
                )

                try:
                    hierarchy = await self.meta_manager.get_account_hierarchy_with_insights(
                        ad_account_id=acc_id,
                        access_token=access_token,
                        date_preset=date_preset,
                        start_date=start_date,
                        end_date=end_date,
                        account_info=acc_meta if acc_meta.get("timezone_name") else None,
                    )
                    resolved_meta = hierarchy["account"]
                    acc_row = await self.hierarchy_repo.upsert_ad_account(
                        account_id=resolved_meta["account_id"],
                        raw_account_id=resolved_meta.get("raw_account_id"),
                        name=resolved_meta.get("name") or acc_id,
                        account_status=resolved_meta.get("account_status"),
                        currency=resolved_meta.get("currency", "USD"),
                        timezone_name=resolved_meta.get("timezone_name"),
                        timezone_offset_hours_utc=resolved_meta.get("timezone_offset_hours_utc"),
                        amount_spent=float(resolved_meta.get("amount_spent", 0.0) or 0.0),
                        balance=float(resolved_meta.get("balance", 0.0) or 0.0),
                        sync_status="success",
                        last_sync_error=None,
                        mark_synced=True,
                    )

                    saved_camps, cnt_adsets, cnt_ads = await self._persist_account_hierarchy(
                        account_row=acc_row,
                        campaigns_data=hierarchy["campaigns"],
                        adsets_data=hierarchy["adsets"],
                        ads_data=hierarchy["ads"],
                    )
                    accounts_synced += 1
                    total_campaigns += len(saved_camps)
                    total_adsets += cnt_adsets
                    total_ads += cnt_ads

                    account_items.append(
                        _map_account_to_item(
                            acc_row,
                            campaigns_count=len(saved_camps),
                            adsets_count=cnt_adsets,
                            ads_count=cnt_ads,
                        )
                    )
                except Exception as acc_exc:
                    err_txt = str(acc_exc)
                    errors.append(f"{acc_id}: {err_txt}")
                    logger.error("Failed syncing Meta ad account %s: %s", acc_id, err_txt)
                    failed_acc = await self.hierarchy_repo.set_account_sync_state(
                        acc_id,
                        sync_status="failed",
                        last_sync_error=err_txt,
                    )
                    if failed_acc:
                        account_items.append(_map_account_to_item(failed_acc))

            duration = round(time.monotonic() - t0, 3)
            final_status = (
                "failed"
                if errors and accounts_synced == 0
                else "partial"
                if errors
                else "completed"
            )
            error_summary = "; ".join(errors) if errors else None
            await self.hierarchy_repo.finish_sync_log(
                sync_log.id,
                status=final_status,
                accounts_discovered=accounts_discovered,
                accounts_synced=accounts_synced,
                campaigns_synced=total_campaigns,
                adsets_synced=total_adsets,
                ads_synced=total_ads,
                errors_count=len(errors),
                error_summary=error_summary,
                duration_seconds=duration,
            )

            if final_status == "failed" and accounts_discovered == 0:
                raise TelegramAppException(
                    error_summary or "No accessible Meta ad accounts synced.",
                    status_code=400,
                    error_code="META_SYNC_FAILED",
                )

            return MetaFullSyncResponse(
                sync_log_id=sync_log.id,
                status=final_status,
                accounts_discovered=accounts_discovered,
                accounts_synced=accounts_synced,
                campaigns_synced=total_campaigns,
                adsets_synced=total_adsets,
                ads_synced=total_ads,
                errors_count=len(errors),
                error_summary=error_summary,
                duration_seconds=duration,
                accounts=account_items,
            )
        except Exception as exc:
            duration = round(time.monotonic() - t0, 3)
            await self.hierarchy_repo.finish_sync_log(
                sync_log.id,
                status="failed",
                accounts_discovered=accounts_discovered,
                accounts_synced=accounts_synced,
                campaigns_synced=total_campaigns,
                adsets_synced=total_adsets,
                ads_synced=total_ads,
                errors_count=max(1, len(errors)),
                error_summary=str(exc),
                duration_seconds=duration,
            )
            raise

    async def sync_campaigns(
        self,
        ad_account_id: Optional[str] = None,
        access_token: Optional[str] = None,
        date_preset: str = "maximum",
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
    ) -> MetaCampaignSyncResponse:
        """Fetch campaigns and insights (backward compatible) and best-effort sync ad sets & ads."""
        t0 = time.monotonic()
        sync_log = await self.hierarchy_repo.create_sync_log(
            trigger_source="api",
            ad_account_id=ad_account_id,
        )

        raw_campaigns = await self.meta_manager.get_campaigns_with_insights(
            ad_account_id=ad_account_id,
            access_token=access_token,
            date_preset=date_preset,
            start_date=start_date,
            end_date=end_date,
            force_refresh=True,
        )

        saved_items: list[MetaCampaignItem] = []
        synced_account_ids: dict[str, MetaAdAccount] = {}
        camp_pk_by_id: dict[str, int] = {}

        for c in raw_campaigns:
            acc_id = c["ad_account_id"]
            if acc_id not in synced_account_ids:
                acc_row = await self.hierarchy_repo.upsert_ad_account(
                    account_id=acc_id,
                    raw_account_id=acc_id[4:] if acc_id.startswith("act_") else acc_id,
                    name=acc_id,
                    currency=c.get("currency", "USD"),
                    sync_status="success",
                    mark_synced=True,
                )
                synced_account_ids[acc_id] = acc_row
            acc_row = synced_account_ids[acc_id]

            saved = await self.campaign_repo.upsert_campaign(
                ad_account_id=acc_id,
                ad_account_pk=acc_row.id,
                campaign_id=c["campaign_id"],
                name=c["name"],
                status=c.get("status", "ACTIVE"),
                effective_status=c.get("effective_status"),
                objective=c.get("objective"),
                spend=c["spend"],
                currency=c["currency"],
                impressions=c["impressions"],
                clicks=c["clicks"],
                cpc=c["cpc"],
                cpm=c["cpm"],
                reach=c.get("reach", 0),
                frequency=c.get("frequency", 0.0),
                inline_link_clicks=c.get("inline_link_clicks", 0),
                outbound_clicks=c.get("outbound_clicks", 0),
                ctr=c.get("ctr", 0.0),
                raw_actions=c.get("actions"),
                raw_conversions=c.get("conversions"),
                raw_cost_per_action_type=c.get("cost_per_action_type"),
            )
            camp_pk_by_id[saved.campaign_id] = saved.id
            saved_items.append(_map_campaign_to_item(saved))

        adsets_synced = 0
        ads_synced = 0
        for acc_id, acc_row in synced_account_ids.items():
            try:
                adsets_raw = await self.meta_manager.get_level_with_insights(
                    level="adset",
                    ad_account_id=acc_id,
                    access_token=access_token,
                    date_preset=date_preset,
                    start_date=start_date,
                    end_date=end_date,
                    force_refresh=True,
                )
                ads_raw = await self.meta_manager.get_level_with_insights(
                    level="ad",
                    ad_account_id=acc_id,
                    access_token=access_token,
                    date_preset=date_preset,
                    start_date=start_date,
                    end_date=end_date,
                    force_refresh=True,
                )
                _, s_cnt, a_cnt = await self._persist_account_hierarchy(
                    account_row=acc_row,
                    campaigns_data=[],
                    adsets_data=adsets_raw,
                    ads_data=ads_raw,
                )
                adsets_synced += s_cnt
                ads_synced += a_cnt
            except Exception as exc:
                logger.debug("Optional child hierarchy sync skipped for %s: %s", acc_id, exc)

        duration = round(time.monotonic() - t0, 3)
        await self.hierarchy_repo.finish_sync_log(
            sync_log.id,
            status="completed",
            accounts_discovered=len(synced_account_ids),
            accounts_synced=len(synced_account_ids),
            campaigns_synced=len(saved_items),
            adsets_synced=adsets_synced,
            ads_synced=ads_synced,
            errors_count=0,
            error_summary=None,
            duration_seconds=duration,
        )

        account_label = (
            next(iter(synced_account_ids))
            if len(synced_account_ids) == 1
            else (ad_account_id or "ALL")
        )
        return MetaCampaignSyncResponse(
            ad_account_id=account_label,
            synced_count=len(saved_items),
            accounts_synced=len(synced_account_ids),
            adsets_synced=adsets_synced,
            ads_synced=ads_synced,
            sync_log_id=sync_log.id,
            campaigns=saved_items,
        )

    # ── Sync Status & Accounts Listing ────────────────────────────────────────

    async def get_sync_status(self, limit: int = 10) -> MetaSyncStatusResponse:
        """Return latest Meta sync log, recent sync history, and stored hierarchy counts."""
        logs = await self.hierarchy_repo.list_sync_logs(limit=limit)
        _, total_accounts = await self.hierarchy_repo.list_accounts(limit=1)
        _, total_campaigns = await self.campaign_repo.list_campaigns(limit=1)
        _, total_adsets = await self.hierarchy_repo.list_adsets(limit=1)
        _, total_ads = await self.hierarchy_repo.list_ads(limit=1)

        mapped_logs = [_map_sync_log(l) for l in logs]
        return MetaSyncStatusResponse(
            latest_sync=mapped_logs[0] if mapped_logs else None,
            recent_logs=mapped_logs,
            total_accounts=total_accounts,
            total_campaigns=total_campaigns,
            total_adsets=total_adsets,
            total_ads=total_ads,
        )

    async def list_accounts(
        self,
        search: Optional[str] = None,
        skip: int = 0,
        limit: int = 20,
        page: Optional[int] = None,
    ) -> MetaAdAccountListResponse:
        rows, total = await self.hierarchy_repo.list_accounts(search=search, skip=skip, limit=limit)
        effective_page = page if page is not None else ((skip // max(1, limit)) + 1)
        meta = build_pagination_meta(total=total, page=effective_page, page_size=limit)
        return MetaAdAccountListResponse(
            **meta.model_dump(),
            items=[
                _map_account_to_item(
                    r["account"],
                    campaigns_count=r["campaigns_count"],
                    adsets_count=r["adsets_count"],
                    ads_count=r["ads_count"],
                )
                for r in rows
            ],
        )

    # ── Listing Campaigns, Ad Sets & Ads ──────────────────────────────────────

    async def list_campaigns(
        self,
        ad_account_id: Optional[str] = None,
        status: Optional[str] = None,
        channel_id: Optional[int] = None,
        search: Optional[str] = None,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        live: bool = False,
        refresh: bool = False,
        skip: int = 0,
        limit: int = 20,
        page: Optional[int] = None,
    ) -> MetaCampaignListResponse:
        """List campaigns; when start_date/end_date or live=True is specified, fetches live from Meta Graph API."""
        is_live = bool((start_date and end_date) or live)
        camp_stats = await self.hierarchy_repo.get_campaign_hierarchy_stats()

        if is_live:
            live_rows = await self.meta_manager.get_campaigns_with_insights(
                ad_account_id=ad_account_id,
                start_date=start_date,
                end_date=end_date,
                force_refresh=refresh,
            )
            db_campaigns, _ = await self.campaign_repo.list_campaigns(skip=0, limit=1000)
            db_map = {c.campaign_id: c for c in db_campaigns}

            term = search.strip().lower() if search and search.strip() else None
            items_all: list[MetaCampaignItem] = []
            for row in live_rows:
                cid = row["campaign_id"]
                db_c = db_map.get(cid)
                st = camp_stats.get(cid, {})
                if status and row.get("status", "").upper() != status.upper():
                    continue
                if channel_id and (not db_c or db_c.associated_channel_id != channel_id):
                    continue
                if term:
                    ch_title = db_c.channel.title.lower() if (db_c and db_c.channel and db_c.channel.title) else ""
                    inv_link = (db_c.associated_invite_link or "").lower() if db_c else ""
                    if (
                        term not in (row.get("name") or "").lower()
                        and term not in cid.lower()
                        and term not in ch_title
                        and term not in inv_link
                    ):
                        continue
                items_all.append(
                    MetaCampaignItem(
                        id=db_c.id if db_c else 0,
                        ad_account_pk=db_c.ad_account_pk if db_c else None,
                        ad_account_id=row["ad_account_id"],
                        campaign_id=cid,
                        name=row["name"],
                        status=row["status"],
                        effective_status=row.get("effective_status"),
                        objective=row.get("objective"),
                        associated_channel_id=db_c.associated_channel_id if db_c else None,
                        associated_channel_title=(db_c.channel.title if (db_c and db_c.channel) else None),
                        associated_invite_link=db_c.associated_invite_link if db_c else None,
                        adsets_count=st.get("adsets", 0),
                        ads_count=st.get("ads", 0),
                        child_mapped_count=st.get("mapped_children", 0),
                        spend=row["spend"],
                        currency=row["currency"],
                        impressions=row["impressions"],
                        reach=row.get("reach", 0),
                        frequency=row.get("frequency", 0.0),
                        clicks=row["clicks"],
                        inline_link_clicks=row.get("inline_link_clicks", 0),
                        outbound_clicks=row.get("outbound_clicks", 0),
                        ctr=row.get("ctr", 0.0),
                        cpc=row["cpc"],
                        cpm=row["cpm"],
                        result_mode=(db_c.result_mode if db_c else "auto"),
                        result_event_name=(db_c.result_event_name if db_c else None),
                        result_formula_events=list(db_c.result_formula_events or []) if db_c else [],
                        manual_results_count=(db_c.manual_results_count if db_c else None),
                        manual_result_label=(db_c.manual_result_label if db_c else None),
                        last_synced_at=db_c.last_synced_at if db_c else None,
                    )
                )

            items_all.sort(key=lambda x: x.spend, reverse=True)
            total = len(items_all)
            paginated = items_all[skip : skip + limit]
            effective_page = page if page is not None else ((skip // max(1, limit)) + 1)
            meta = build_pagination_meta(total=total, page=effective_page, page_size=limit)
            return MetaCampaignListResponse(**meta.model_dump(), items=paginated)

        items, total = await self.campaign_repo.list_campaigns(
            ad_account_id=ad_account_id,
            status=status,
            channel_id=channel_id,
            search=search,
            skip=skip,
            limit=limit,
        )
        effective_page = page if page is not None else ((skip // max(1, limit)) + 1)
        meta = build_pagination_meta(total=total, page=effective_page, page_size=limit)
        return MetaCampaignListResponse(
            **meta.model_dump(),
            items=[_map_campaign_to_item(c, stats=camp_stats.get(c.campaign_id)) for c in items],
        )

    async def list_adsets(
        self,
        ad_account_id: Optional[str] = None,
        campaign_id: Optional[str] = None,
        channel_id: Optional[int] = None,
        status: Optional[str] = None,
        search: Optional[str] = None,
        skip: int = 0,
        limit: int = 20,
        page: Optional[int] = None,
    ) -> MetaAdSetListResponse:
        rows, total = await self.hierarchy_repo.list_adsets(
            ad_account_id=ad_account_id,
            campaign_id=campaign_id,
            channel_id=channel_id,
            status=status,
            search=search,
            skip=skip,
            limit=limit,
        )
        ad_counts_rows = (
            await self.session.execute(
                select(MetaAd.adset_id, func.count(MetaAd.id)).group_by(MetaAd.adset_id)
            )
        ).all()
        ads_per_set = {aid: int(cnt or 0) for aid, cnt in ad_counts_rows}

        effective_page = page if page is not None else ((skip // max(1, limit)) + 1)
        meta = build_pagination_meta(total=total, page=effective_page, page_size=limit)
        return MetaAdSetListResponse(
            **meta.model_dump(),
            items=[_map_adset_to_item(r, ads_count=ads_per_set.get(r.adset_id, 0)) for r in rows],
        )

    async def list_ads(
        self,
        ad_account_id: Optional[str] = None,
        campaign_id: Optional[str] = None,
        adset_id: Optional[str] = None,
        channel_id: Optional[int] = None,
        status: Optional[str] = None,
        search: Optional[str] = None,
        skip: int = 0,
        limit: int = 20,
        page: Optional[int] = None,
    ) -> MetaAdListResponse:
        rows, total = await self.hierarchy_repo.list_ads(
            ad_account_id=ad_account_id,
            campaign_id=campaign_id,
            adset_id=adset_id,
            channel_id=channel_id,
            status=status,
            search=search,
            skip=skip,
            limit=limit,
        )
        effective_page = page if page is not None else ((skip // max(1, limit)) + 1)
        meta = build_pagination_meta(total=total, page=effective_page, page_size=limit)
        return MetaAdListResponse(
            **meta.model_dump(),
            items=[_map_ad_to_item(r) for r in rows],
        )

    # ── Create & Hierarchical Linking ─────────────────────────────────────────

    async def create_campaign(
        self,
        data: CreateMetaCampaignRequest,
    ) -> MetaCampaignItem:
        """Create or manually register a Meta ad campaign."""
        cpc = round(data.spend / max(1, data.clicks), 3) if data.clicks > 0 else 0.0
        cpm = round((data.spend / max(1, data.impressions)) * 1000, 3) if data.impressions > 0 else 0.0

        target_ch_id = None
        if data.associated_channel_id:
            channel = await self.channel_repo.get_by_id(data.associated_channel_id)
            if channel:
                target_ch_id = channel.id

        acc = await self.hierarchy_repo.upsert_ad_account(
            account_id=data.ad_account_id,
            raw_account_id=data.ad_account_id[4:] if data.ad_account_id.startswith("act_") else data.ad_account_id,
            name=data.ad_account_id,
            currency=data.currency,
        )

        camp = await self.campaign_repo.upsert_campaign(
            ad_account_id=acc.account_id,
            ad_account_pk=acc.id,
            campaign_id=data.campaign_id,
            name=data.name,
            status=data.status,
            objective=data.objective,
            spend=data.spend,
            currency=data.currency,
            impressions=data.impressions,
            clicks=data.clicks,
            cpc=cpc,
            cpm=cpm,
            associated_channel_id=target_ch_id,
            associated_invite_link=data.associated_invite_link,
        )
        return _map_campaign_to_item(camp)

    async def _ensure_campaign_in_db(self, campaign_id: str) -> Optional[MetaAdCampaign]:
        """Return DB campaign row, or bootstrap it from live Meta Graph API if not yet persisted."""
        camp = await self.campaign_repo.get_by_campaign_id(campaign_id)
        if camp:
            return camp
        try:
            live_rows = await self.meta_manager.get_campaigns_with_insights()
            match = next((r for r in live_rows if r["campaign_id"] == campaign_id), None)
            if match:
                acc = await self.hierarchy_repo.upsert_ad_account(
                    account_id=match["ad_account_id"],
                    name=match["ad_account_id"],
                    currency=match["currency"],
                )
                return await self.campaign_repo.upsert_campaign(
                    ad_account_id=match["ad_account_id"],
                    ad_account_pk=acc.id,
                    campaign_id=match["campaign_id"],
                    name=match["name"],
                    status=match["status"],
                    effective_status=match.get("effective_status"),
                    objective=match.get("objective"),
                    spend=match["spend"],
                    currency=match["currency"],
                    impressions=match["impressions"],
                    clicks=match["clicks"],
                    cpc=match["cpc"],
                    cpm=match["cpm"],
                    reach=match.get("reach", 0),
                    frequency=match.get("frequency", 0.0),
                    inline_link_clicks=match.get("inline_link_clicks", 0),
                    outbound_clicks=match.get("outbound_clicks", 0),
                    ctr=match.get("ctr", 0.0),
                    raw_actions=match.get("actions"),
                    raw_conversions=match.get("conversions"),
                    raw_cost_per_action_type=match.get("cost_per_action_type"),
                )
        except Exception:
            pass
        return None

    async def _validate_channel_target(self, channel_id: Optional[int]) -> Optional[int]:
        if channel_id is None:
            return None
        channel = await self.channel_repo.get_by_id(channel_id)
        if not channel:
            raise TelegramAppException(
                f"Channel with ID {channel_id} not found.",
                status_code=404,
                error_code="CHANNEL_NOT_FOUND",
            )
        return channel.id

    async def link_campaign(
        self,
        campaign_id: str,
        link_data: LinkCampaignRequest,
    ) -> MetaCampaignItem:
        """Link or unlink a Meta campaign to a target Telegram channel and invite link."""
        target_channel_id = await self._validate_channel_target(link_data.channel_id)
        await self._ensure_campaign_in_db(campaign_id)

        updated = await self.campaign_repo.link_channel_and_link(
            campaign_id=campaign_id,
            channel_id=target_channel_id,
            invite_link=link_data.invite_link,
        )
        if not updated:
            raise TelegramAppException(
                f"Meta campaign with ID '{campaign_id}' not found.",
                status_code=404,
                error_code="CAMPAIGN_NOT_FOUND",
            )
        stats = await self.hierarchy_repo.get_campaign_hierarchy_stats()
        return _map_campaign_to_item(updated, stats=stats.get(updated.campaign_id))

    async def link_adset(
        self,
        adset_id: str,
        link_data: LinkCampaignRequest,
    ) -> MetaAdSetItem:
        """Link or unlink a Meta Ad Set to a target Telegram channel (overrides Campaign mapping)."""
        target_channel_id = await self._validate_channel_target(link_data.channel_id)
        updated = await self.hierarchy_repo.link_adset(
            adset_id=adset_id,
            channel_id=target_channel_id,
            invite_link=link_data.invite_link,
        )
        if not updated:
            raise TelegramAppException(
                f"Meta Ad Set with ID '{adset_id}' not found.",
                status_code=404,
                error_code="ADSET_NOT_FOUND",
            )
        return _map_adset_to_item(updated)

    async def link_ad(
        self,
        ad_id: str,
        link_data: LinkCampaignRequest,
    ) -> MetaAdItem:
        """Link or unlink an individual Meta Ad to a target Telegram channel (highest priority)."""
        target_channel_id = await self._validate_channel_target(link_data.channel_id)
        updated = await self.hierarchy_repo.link_ad(
            ad_id=ad_id,
            channel_id=target_channel_id,
            invite_link=link_data.invite_link,
        )
        if not updated:
            raise TelegramAppException(
                f"Meta Ad with ID '{ad_id}' not found.",
                status_code=404,
                error_code="AD_NOT_FOUND",
            )
        return _map_ad_to_item(updated)

    async def update_cpr_rule(
        self,
        campaign_id: str,
        rule_data: UpdateCampaignCprRuleRequest,
    ) -> MetaCampaignItem:
        """Save or update custom/manual Results & CPR configuration for a campaign."""
        await self._ensure_campaign_in_db(campaign_id)

        updated = await self.campaign_repo.update_cpr_rule(
            campaign_id=campaign_id,
            result_mode=rule_data.result_mode,
            result_event_name=rule_data.result_event_name,
            result_formula_events=rule_data.result_formula_events,
            manual_results_count=rule_data.manual_results_count,
            manual_result_label=rule_data.manual_result_label,
        )
        if not updated:
            raise TelegramAppException(
                f"Meta campaign with ID '{campaign_id}' not found.",
                status_code=404,
                error_code="CAMPAIGN_NOT_FOUND",
            )
        stats = await self.hierarchy_repo.get_campaign_hierarchy_stats()
        return _map_campaign_to_item(updated, stats=stats.get(updated.campaign_id))

    async def delete_campaign(self, campaign_id: str) -> bool:
        """Delete a campaign by ID."""
        success = await self.campaign_repo.delete_campaign(campaign_id)
        if not success:
            raise TelegramAppException(
                f"Meta campaign with ID '{campaign_id}' not found.",
                status_code=404,
                error_code="CAMPAIGN_NOT_FOUND",
            )
        return True

    # ── Telegram Attribution Helpers ──────────────────────────────────────────

    async def _query_join_counts(
        self,
        start_utc: Optional[datetime],
        end_utc: Optional[datetime],
    ) -> tuple[dict[str, tuple[int, int, int]], dict[int, tuple[int, int, int]]]:
        """Batch-aggregate TelegramJoinRequest counts by invite_link and by channel_id."""
        stmt = select(
            TelegramJoinRequest.channel_id,
            TelegramJoinRequest.invite_link,
            func.count(TelegramJoinRequest.id).label("total_requests"),
            func.sum(case((TelegramJoinRequest.status == "approved", 1), else_=0)).label("approved_count"),
            func.sum(case((TelegramJoinRequest.status == "pending", 1), else_=0)).label("pending_count"),
        )
        if start_utc is not None:
            stmt = stmt.where(TelegramJoinRequest.requested_at >= start_utc)
        if end_utc is not None:
            stmt = stmt.where(TelegramJoinRequest.requested_at <= end_utc)

        stmt = stmt.group_by(TelegramJoinRequest.channel_id, TelegramJoinRequest.invite_link)
        rows = (await self.session.execute(stmt)).all()

        by_link: dict[str, tuple[int, int, int]] = {}
        by_channel: dict[int, tuple[int, int, int]] = {}

        for r in rows:
            tot = int(r.total_requests or 0)
            app = int(r.approved_count or 0)
            pend = int(r.pending_count or 0)

            if r.invite_link:
                prev = by_link.get(r.invite_link, (0, 0, 0))
                by_link[r.invite_link] = (prev[0] + tot, prev[1] + app, prev[2] + pend)

            prev_ch = by_channel.get(r.channel_id, (0, 0, 0))
            by_channel[r.channel_id] = (prev_ch[0] + tot, prev_ch[1] + app, prev_ch[2] + pend)

        return by_link, by_channel

    async def _overlay_live_telegram_counts(
        self,
        targets: list[tuple[int, Optional[TelegramChannel], Optional[str]]],
        start_utc: Optional[datetime],
        end_utc: Optional[datetime],
        by_link: dict[str, tuple[int, int, int]],
        by_channel: dict[int, tuple[int, int, int]],
    ) -> tuple[dict[str, tuple[int, int, int]], dict[int, tuple[int, int, int]]]:
        """Query Telegram MTProto directly for live date-bounded pending & approved counts on resolved targets."""
        if not targets:
            return by_link, by_channel

        tg_repo = TelegramRepository(self.session)
        active_acc = await tg_repo.get_primary_active_account()
        if not active_acc or active_acc.auth_status != "authenticated":
            return by_link, by_channel

        tg_mgr = get_telegram_client_manager()
        seen_targets: set[tuple[int, Optional[str]]] = set()

        for channel_id, channel_obj, invite_link in targets:
            target_key = (channel_id, invite_link)
            if target_key in seen_targets:
                continue
            seen_targets.add(target_key)

            channel = channel_obj or await self.channel_repo.get_by_id(channel_id)
            if not channel or not channel.can_invite_users:
                continue

            try:
                tot, app, pend = await tg_mgr.fetch_link_funnel_metrics(
                    phone=active_acc.phone_number,
                    telegram_channel_id=channel.telegram_channel_id,
                    access_hash=channel.access_hash,
                    invite_link=invite_link,
                    start_utc=start_utc,
                    end_utc=end_utc,
                )
                if invite_link:
                    by_link[invite_link] = (tot, app, pend)
                else:
                    by_channel[channel.id] = (tot, app, pend)
            except Exception as exc:
                logger.warning(
                    "Live MTProto attribution fetch skipped for channel %s (link=%s): %s",
                    channel.id,
                    invite_link,
                    exc,
                )

        return by_link, by_channel

    def _assemble_report(
        self,
        *,
        entity_type: Literal["campaign", "adset", "ad"] = "campaign",
        entity_id: Optional[str] = None,
        entity_name: Optional[str] = None,
        adset_id: Optional[str] = None,
        adset_name: Optional[str] = None,
        ad_id: Optional[str] = None,
        ad_name: Optional[str] = None,
        mapping_source: Literal["ad", "adset", "campaign", "unmapped"] = "unmapped",
        direct_channel_id: Optional[int] = None,
        direct_invite_link: Optional[str] = None,
        child_mapped_count: int = 0,
        campaign_id: str,
        campaign_name: str,
        ad_account_id: str,
        currency: str,
        objective: Optional[str],
        spend: float,
        impressions: int,
        reach: int,
        frequency: float,
        clicks: int,
        inline_link_clicks: int,
        outbound_clicks: int,
        ctr: float,
        raw_actions: Any,
        raw_conversions: Any,
        raw_cost_per_action_type: Any,
        channel_id: Optional[int],
        channel_title: Optional[str],
        invite_link: Optional[str],
        result_mode: str,
        result_event_name: Optional[str],
        result_formula_events: Optional[list[str]],
        manual_results_count: Optional[int],
        manual_result_label: Optional[str],
        by_link: dict[str, tuple[int, int, int]],
        by_channel: dict[int, tuple[int, int, int]],
        is_live_data: bool,
        date_start: Optional[str],
        date_stop: Optional[str],
    ) -> MetaAttributionReport:
        if invite_link:
            total_requests, approved_count, pending_count = by_link.get(invite_link, (0, 0, 0))
        elif channel_id:
            total_requests, approved_count, pending_count = by_channel.get(channel_id, (0, 0, 0))
        else:
            total_requests, approved_count, pending_count = (0, 0, 0)

        cpj = round(spend / total_requests, 2) if total_requests > 0 else 0.0
        cps = round(spend / approved_count, 2) if approved_count > 0 else 0.0
        cost_per_pending = round(spend / pending_count, 2) if pending_count > 0 else 0.0
        click_to_join_rate = round((total_requests / clicks) * 100, 2) if clicks > 0 else 0.0

        breakdown, primary_results, primary_label, cpr = _build_events_breakdown_and_cpr(
            spend=spend,
            raw_actions=raw_actions,
            raw_conversions=raw_conversions,
            raw_cost_per_action_type=raw_cost_per_action_type,
            total_requests=total_requests,
            approved_count=approved_count,
            result_mode=result_mode,
            result_event_name=result_event_name,
            result_formula_events=result_formula_events,
            manual_results_count=manual_results_count,
            manual_result_label=manual_result_label,
        )

        return MetaAttributionReport(
            entity_type=entity_type,
            entity_id=entity_id or campaign_id,
            entity_name=entity_name or campaign_name,
            adset_id=adset_id,
            adset_name=adset_name,
            ad_id=ad_id,
            ad_name=ad_name,
            mapping_source=mapping_source,
            direct_channel_id=direct_channel_id,
            direct_invite_link=direct_invite_link,
            child_mapped_count=child_mapped_count,
            campaign_id=campaign_id,
            campaign_name=campaign_name,
            ad_account_id=ad_account_id,
            currency=currency,
            objective=objective,
            total_spend=spend,
            total_impressions=impressions,
            total_reach=reach,
            frequency=round(frequency, 2),
            total_clicks=clicks,
            inline_link_clicks=inline_link_clicks,
            outbound_clicks=outbound_clicks,
            ctr_pct=round(ctr, 2),
            channel_id=channel_id,
            channel_title=channel_title,
            invite_link=invite_link,
            total_join_requests=total_requests,
            total_approved_members=approved_count,
            total_pending_requests=pending_count,
            cost_per_pending_request=cost_per_pending,
            cost_per_join=cpj,
            cost_per_approved_member=cps,
            click_to_join_rate_pct=click_to_join_rate,
            result_mode=result_mode or "auto",
            result_event_name=result_event_name,
            result_formula_events=list(result_formula_events or []),
            manual_results_count=manual_results_count,
            manual_result_label=manual_result_label,
            primary_results=primary_results,
            primary_result_label=primary_label,
            cost_per_result=cpr,
            is_live_data=is_live_data,
            date_start=date_start,
            date_stop=date_stop,
            events_breakdown=breakdown,
        )

    async def get_campaign_attribution(
        self,
        campaign_id: str,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        live: bool = False,
        refresh: bool = False,
    ) -> MetaAttributionReport:
        """Calculate Cost Per Join (CPJ), Cost Per Member (CPS), and Cost Per Result (CPR)."""
        campaign = await self.campaign_repo.get_by_campaign_id(campaign_id)
        is_live = bool((start_date and end_date) or live)
        start_utc, end_utc = parse_ist_date_range(start_date, end_date)
        by_link, by_channel = await self._query_join_counts(start_utc, end_utc)

        if is_live and campaign and campaign.associated_channel_id:
            by_link, by_channel = await self._overlay_live_telegram_counts(
                [(campaign.associated_channel_id, campaign.channel, campaign.associated_invite_link)],
                start_utc,
                end_utc,
                by_link,
                by_channel,
            )

        if is_live:
            live_rows = await self.meta_manager.get_campaigns_with_insights(
                start_date=start_date,
                end_date=end_date,
                force_refresh=refresh,
            )
            live_match = next((r for r in live_rows if r["campaign_id"] == campaign_id), None)
            if not live_match and not campaign:
                raise TelegramAppException(
                    f"Meta campaign with ID '{campaign_id}' not found.",
                    status_code=404,
                    error_code="CAMPAIGN_NOT_FOUND",
                )
            if live_match:
                eff_ch_id, eff_ch_title, eff_link, map_src = resolve_effective_channel_mapping(
                    campaign=campaign
                )
                return self._assemble_report(
                    entity_type="campaign",
                    entity_id=live_match["campaign_id"],
                    entity_name=live_match["name"],
                    mapping_source=map_src,
                    direct_channel_id=campaign.associated_channel_id if campaign else None,
                    direct_invite_link=campaign.associated_invite_link if campaign else None,
                    campaign_id=live_match["campaign_id"],
                    campaign_name=live_match["name"],
                    ad_account_id=live_match["ad_account_id"],
                    currency=live_match["currency"],
                    objective=live_match.get("objective"),
                    spend=live_match["spend"],
                    impressions=live_match["impressions"],
                    reach=live_match.get("reach", 0),
                    frequency=live_match.get("frequency", 0.0),
                    clicks=live_match["clicks"],
                    inline_link_clicks=live_match.get("inline_link_clicks", 0),
                    outbound_clicks=live_match.get("outbound_clicks", 0),
                    ctr=live_match.get("ctr", 0.0),
                    raw_actions=live_match.get("actions"),
                    raw_conversions=live_match.get("conversions"),
                    raw_cost_per_action_type=live_match.get("cost_per_action_type"),
                    channel_id=eff_ch_id,
                    channel_title=eff_ch_title,
                    invite_link=eff_link,
                    result_mode=(campaign.result_mode if campaign else "auto"),
                    result_event_name=(campaign.result_event_name if campaign else None),
                    result_formula_events=list(campaign.result_formula_events or []) if campaign else [],
                    manual_results_count=(campaign.manual_results_count if campaign else None),
                    manual_result_label=(campaign.manual_result_label if campaign else None),
                    by_link=by_link,
                    by_channel=by_channel,
                    is_live_data=True,
                    date_start=live_match.get("date_start"),
                    date_stop=live_match.get("date_stop"),
                )

        if not campaign:
            raise TelegramAppException(
                f"Meta campaign with ID '{campaign_id}' not found.",
                status_code=404,
                error_code="CAMPAIGN_NOT_FOUND",
            )

        eff_ch_id, eff_ch_title, eff_link, map_src = resolve_effective_channel_mapping(campaign=campaign)
        return self._assemble_report(
            entity_type="campaign",
            entity_id=campaign.campaign_id,
            entity_name=campaign.name,
            mapping_source=map_src,
            direct_channel_id=campaign.associated_channel_id,
            direct_invite_link=campaign.associated_invite_link,
            campaign_id=campaign.campaign_id,
            campaign_name=campaign.name,
            ad_account_id=campaign.ad_account_id,
            currency=campaign.currency,
            objective=campaign.objective,
            spend=campaign.spend or 0.0,
            impressions=campaign.impressions or 0,
            reach=campaign.reach or 0,
            frequency=campaign.frequency or 0.0,
            clicks=campaign.clicks or 0,
            inline_link_clicks=campaign.inline_link_clicks or 0,
            outbound_clicks=campaign.outbound_clicks or 0,
            ctr=campaign.ctr or 0.0,
            raw_actions=campaign.raw_actions,
            raw_conversions=campaign.raw_conversions,
            raw_cost_per_action_type=campaign.raw_cost_per_action_type,
            channel_id=eff_ch_id,
            channel_title=eff_ch_title,
            invite_link=eff_link,
            result_mode=campaign.result_mode or "auto",
            result_event_name=campaign.result_event_name,
            result_formula_events=list(campaign.result_formula_events or []),
            manual_results_count=campaign.manual_results_count,
            manual_result_label=campaign.manual_result_label,
            by_link=by_link,
            by_channel=by_channel,
            is_live_data=False,
            date_start=start_date,
            date_stop=end_date,
        )

    async def list_attribution_reports(
        self,
        channel_id: Optional[int] = None,
        ad_account_id: Optional[str] = None,
        level: Literal["campaign", "adset", "ad"] = "campaign",
        linked_only: bool = False,
        search: Optional[str] = None,
        sort_by: Optional[str] = "spend",
        sort_order: Optional[str] = "desc",
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        live: bool = False,
        refresh: bool = False,
        skip: int = 0,
        limit: int = 20,
        page: Optional[int] = None,
    ) -> MetaAttributionListResponse:
        """Generate paginated attribution reports at Campaign, Ad Set, or Ad level with Ad -> Ad Set -> Campaign priority."""
        is_live = bool((start_date and end_date) or live)
        start_utc, end_utc = parse_ist_date_range(start_date, end_date)
        by_link, by_channel = await self._query_join_counts(start_utc, end_utc)

        db_campaigns, _ = await self.campaign_repo.list_campaigns(
            ad_account_id=ad_account_id,
            skip=0,
            limit=2000,
        )
        camp_map = {c.campaign_id: c for c in db_campaigns}
        camp_stats = await self.hierarchy_repo.get_campaign_hierarchy_stats()

        adset_map: dict[str, MetaAdSet] = {}
        ad_map: dict[str, MetaAd] = {}
        db_adsets: list[MetaAdSet] = []
        db_ads: list[MetaAd] = []

        if level in ("adset", "ad"):
            db_adsets, _ = await self.hierarchy_repo.list_adsets(
                ad_account_id=ad_account_id,
                skip=0,
                limit=5000,
            )
            adset_map = {s.adset_id: s for s in db_adsets}
        if level == "ad":
            db_ads, _ = await self.hierarchy_repo.list_ads(
                ad_account_id=ad_account_id,
                skip=0,
                limit=10000,
            )
            ad_map = {a.ad_id: a for a in db_ads}

        # Collect resolved Telegram targets for live MTProto overlay
        if is_live:
            overlay_targets: list[tuple[int, Optional[TelegramChannel], Optional[str]]] = []
            if level == "campaign":
                for c in db_campaigns:
                    eff_ch_id, _, eff_link, _ = resolve_effective_channel_mapping(campaign=c)
                    if eff_ch_id is not None and (not channel_id or eff_ch_id == channel_id):
                        overlay_targets.append((eff_ch_id, c.channel, eff_link))
            elif level == "adset":
                for s in db_adsets:
                    eff_ch_id, _, eff_link, src = resolve_effective_channel_mapping(
                        adset=s, campaign=s.campaign or camp_map.get(s.campaign_id)
                    )
                    ch_obj = s.channel if src == "adset" else (s.campaign.channel if s.campaign else None)
                    if eff_ch_id is not None and (not channel_id or eff_ch_id == channel_id):
                        overlay_targets.append((eff_ch_id, ch_obj, eff_link))
            else:
                for a in db_ads:
                    eff_ch_id, _, eff_link, src = resolve_effective_channel_mapping(
                        ad=a,
                        adset=a.adset or adset_map.get(a.adset_id),
                        campaign=a.campaign or camp_map.get(a.campaign_id),
                    )
                    ch_obj = (
                        a.channel
                        if src == "ad"
                        else (a.adset.channel if (src == "adset" and a.adset) else (a.campaign.channel if a.campaign else None))
                    )
                    if eff_ch_id is not None and (not channel_id or eff_ch_id == channel_id):
                        overlay_targets.append((eff_ch_id, ch_obj, eff_link))

            by_link, by_channel = await self._overlay_live_telegram_counts(
                overlay_targets, start_utc, end_utc, by_link, by_channel
            )

        reports: list[MetaAttributionReport] = []

        if level == "campaign":
            source_rows: list[dict[str, Any]]
            if is_live:
                source_rows = await self.meta_manager.get_campaigns_with_insights(
                    ad_account_id=ad_account_id,
                    start_date=start_date,
                    end_date=end_date,
                    force_refresh=refresh,
                )
            else:
                source_rows = [
                    {
                        "campaign_id": c.campaign_id,
                        "name": c.name,
                        "ad_account_id": c.ad_account_id,
                        "currency": c.currency,
                        "objective": c.objective,
                        "spend": c.spend or 0.0,
                        "impressions": c.impressions or 0,
                        "reach": c.reach or 0,
                        "frequency": c.frequency or 0.0,
                        "clicks": c.clicks or 0,
                        "inline_link_clicks": c.inline_link_clicks or 0,
                        "outbound_clicks": c.outbound_clicks or 0,
                        "ctr": c.ctr or 0.0,
                        "actions": c.raw_actions,
                        "conversions": c.raw_conversions,
                        "cost_per_action_type": c.raw_cost_per_action_type,
                        "date_start": None,
                        "date_stop": None,
                    }
                    for c in db_campaigns
                ]

            for row in source_rows:
                cid = row["campaign_id"]
                db_c = camp_map.get(cid)
                eff_ch_id, eff_ch_title, eff_link, map_src = resolve_effective_channel_mapping(campaign=db_c)
                if channel_id and eff_ch_id != channel_id:
                    continue
                reports.append(
                    self._assemble_report(
                        entity_type="campaign",
                        entity_id=cid,
                        entity_name=row["name"],
                        mapping_source=map_src,
                        direct_channel_id=db_c.associated_channel_id if db_c else None,
                        direct_invite_link=db_c.associated_invite_link if db_c else None,
                        child_mapped_count=camp_stats.get(cid, {}).get("mapped_children", 0),
                        campaign_id=cid,
                        campaign_name=row["name"],
                        ad_account_id=row["ad_account_id"],
                        currency=row["currency"],
                        objective=row.get("objective"),
                        spend=row["spend"],
                        impressions=row["impressions"],
                        reach=row.get("reach", 0),
                        frequency=row.get("frequency", 0.0),
                        clicks=row["clicks"],
                        inline_link_clicks=row.get("inline_link_clicks", 0),
                        outbound_clicks=row.get("outbound_clicks", 0),
                        ctr=row.get("ctr", 0.0),
                        raw_actions=row.get("actions"),
                        raw_conversions=row.get("conversions"),
                        raw_cost_per_action_type=row.get("cost_per_action_type"),
                        channel_id=eff_ch_id,
                        channel_title=eff_ch_title,
                        invite_link=eff_link,
                        result_mode=(db_c.result_mode if db_c else "auto"),
                        result_event_name=(db_c.result_event_name if db_c else None),
                        result_formula_events=list(db_c.result_formula_events or []) if db_c else [],
                        manual_results_count=(db_c.manual_results_count if db_c else None),
                        manual_result_label=(db_c.manual_result_label if db_c else None),
                        by_link=by_link,
                        by_channel=by_channel,
                        is_live_data=is_live,
                        date_start=row.get("date_start") or (start_date if is_live else None),
                        date_stop=row.get("date_stop") or (end_date if is_live else None),
                    )
                )

        elif level == "adset":
            source_rows = (
                await self.meta_manager.get_level_with_insights(
                    level="adset",
                    ad_account_id=ad_account_id,
                    start_date=start_date,
                    end_date=end_date,
                    force_refresh=refresh,
                )
                if is_live
                else [
                    {
                        "adset_id": s.adset_id,
                        "name": s.name,
                        "campaign_id": s.campaign_id,
                        "ad_account_id": s.ad_account_id,
                        "currency": s.currency,
                        "spend": s.spend or 0.0,
                        "impressions": s.impressions or 0,
                        "reach": s.reach or 0,
                        "frequency": s.frequency or 0.0,
                        "clicks": s.clicks or 0,
                        "inline_link_clicks": s.inline_link_clicks or 0,
                        "outbound_clicks": s.outbound_clicks or 0,
                        "ctr": s.ctr or 0.0,
                        "actions": s.raw_actions,
                        "conversions": s.raw_conversions,
                        "cost_per_action_type": s.raw_cost_per_action_type,
                        "date_start": None,
                        "date_stop": None,
                    }
                    for s in db_adsets
                ]
            )
            for row in source_rows:
                sid = row["adset_id"]
                cid = row["campaign_id"]
                db_s = adset_map.get(sid)
                db_c = (db_s.campaign if db_s else None) or camp_map.get(cid)
                eff_ch_id, eff_ch_title, eff_link, map_src = resolve_effective_channel_mapping(
                    adset=db_s,
                    campaign=db_c,
                )
                if channel_id and eff_ch_id != channel_id:
                    continue
                reports.append(
                    self._assemble_report(
                        entity_type="adset",
                        entity_id=sid,
                        entity_name=row["name"],
                        adset_id=sid,
                        adset_name=row["name"],
                        mapping_source=map_src,
                        direct_channel_id=db_s.associated_channel_id if db_s else None,
                        direct_invite_link=db_s.associated_invite_link if db_s else None,
                        campaign_id=cid,
                        campaign_name=db_c.name if db_c else cid,
                        ad_account_id=row["ad_account_id"],
                        currency=row["currency"],
                        objective=db_c.objective if db_c else None,
                        spend=row["spend"],
                        impressions=row["impressions"],
                        reach=row.get("reach", 0),
                        frequency=row.get("frequency", 0.0),
                        clicks=row["clicks"],
                        inline_link_clicks=row.get("inline_link_clicks", 0),
                        outbound_clicks=row.get("outbound_clicks", 0),
                        ctr=row.get("ctr", 0.0),
                        raw_actions=row.get("actions"),
                        raw_conversions=row.get("conversions"),
                        raw_cost_per_action_type=row.get("cost_per_action_type"),
                        channel_id=eff_ch_id,
                        channel_title=eff_ch_title,
                        invite_link=eff_link,
                        result_mode=(db_c.result_mode if db_c else "auto"),
                        result_event_name=(db_c.result_event_name if db_c else None),
                        result_formula_events=list(db_c.result_formula_events or []) if db_c else [],
                        manual_results_count=None,
                        manual_result_label=None,
                        by_link=by_link,
                        by_channel=by_channel,
                        is_live_data=is_live,
                        date_start=row.get("date_start") or (start_date if is_live else None),
                        date_stop=row.get("date_stop") or (end_date if is_live else None),
                    )
                )

        else:  # level == "ad"
            source_rows = (
                await self.meta_manager.get_level_with_insights(
                    level="ad",
                    ad_account_id=ad_account_id,
                    start_date=start_date,
                    end_date=end_date,
                    force_refresh=refresh,
                )
                if is_live
                else [
                    {
                        "ad_id": a.ad_id,
                        "name": a.name,
                        "adset_id": a.adset_id,
                        "campaign_id": a.campaign_id,
                        "ad_account_id": a.ad_account_id,
                        "currency": a.currency,
                        "spend": a.spend or 0.0,
                        "impressions": a.impressions or 0,
                        "reach": a.reach or 0,
                        "frequency": a.frequency or 0.0,
                        "clicks": a.clicks or 0,
                        "inline_link_clicks": a.inline_link_clicks or 0,
                        "outbound_clicks": a.outbound_clicks or 0,
                        "ctr": a.ctr or 0.0,
                        "actions": a.raw_actions,
                        "conversions": a.raw_conversions,
                        "cost_per_action_type": a.raw_cost_per_action_type,
                        "date_start": None,
                        "date_stop": None,
                    }
                    for a in db_ads
                ]
            )
            for row in source_rows:
                aid = row["ad_id"]
                sid = row["adset_id"]
                cid = row["campaign_id"]
                db_a = ad_map.get(aid)
                db_s = (db_a.adset if db_a else None) or adset_map.get(sid)
                db_c = (db_a.campaign if db_a else None) or (db_s.campaign if db_s else None) or camp_map.get(cid)
                eff_ch_id, eff_ch_title, eff_link, map_src = resolve_effective_channel_mapping(
                    ad=db_a,
                    adset=db_s,
                    campaign=db_c,
                )
                if channel_id and eff_ch_id != channel_id:
                    continue
                reports.append(
                    self._assemble_report(
                        entity_type="ad",
                        entity_id=aid,
                        entity_name=row["name"],
                        adset_id=sid,
                        adset_name=db_s.name if db_s else sid,
                        ad_id=aid,
                        ad_name=row["name"],
                        mapping_source=map_src,
                        direct_channel_id=db_a.associated_channel_id if db_a else None,
                        direct_invite_link=db_a.associated_invite_link if db_a else None,
                        campaign_id=cid,
                        campaign_name=db_c.name if db_c else cid,
                        ad_account_id=row["ad_account_id"],
                        currency=row["currency"],
                        objective=db_c.objective if db_c else None,
                        spend=row["spend"],
                        impressions=row["impressions"],
                        reach=row.get("reach", 0),
                        frequency=row.get("frequency", 0.0),
                        clicks=row["clicks"],
                        inline_link_clicks=row.get("inline_link_clicks", 0),
                        outbound_clicks=row.get("outbound_clicks", 0),
                        ctr=row.get("ctr", 0.0),
                        raw_actions=row.get("actions"),
                        raw_conversions=row.get("conversions"),
                        raw_cost_per_action_type=row.get("cost_per_action_type"),
                        channel_id=eff_ch_id,
                        channel_title=eff_ch_title,
                        invite_link=eff_link,
                        result_mode=(db_c.result_mode if db_c else "auto"),
                        result_event_name=(db_c.result_event_name if db_c else None),
                        result_formula_events=list(db_c.result_formula_events or []) if db_c else [],
                        manual_results_count=None,
                        manual_result_label=None,
                        by_link=by_link,
                        by_channel=by_channel,
                        is_live_data=is_live,
                        date_start=row.get("date_start") or (start_date if is_live else None),
                        date_stop=row.get("date_stop") or (end_date if is_live else None),
                    )
                )

        if linked_only:
            reports = [r for r in reports if r.channel_id is not None and bool(r.channel_title)]

        if search and search.strip():
            term = search.strip().lower()
            reports = [
                r for r in reports
                if (term in (r.entity_name or "").lower())
                or (term in (r.entity_id or "").lower())
                or (term in (r.campaign_name or "").lower())
                or (term in (r.campaign_id or "").lower())
                or (r.adset_name and term in r.adset_name.lower())
                or (r.channel_title and term in r.channel_title.lower())
                or (r.invite_link and term in r.invite_link.lower())
            ]

        sort_key_map = {
            "spend": lambda r: r.total_spend,
            "total_spend": lambda r: r.total_spend,
            "clicks": lambda r: r.total_clicks,
            "total_clicks": lambda r: r.total_clicks,
            "impressions": lambda r: r.total_impressions,
            "total_impressions": lambda r: r.total_impressions,
            "reach": lambda r: r.total_reach,
            "results": lambda r: r.primary_results,
            "primary_results": lambda r: r.primary_results,
            "cpr": lambda r: r.cost_per_result,
            "cost_per_result": lambda r: r.cost_per_result,
            "join_requests": lambda r: r.total_join_requests,
            "requests": lambda r: r.total_join_requests,
            "total_join_requests": lambda r: r.total_join_requests,
            "approved": lambda r: r.total_approved_members,
            "total_approved_members": lambda r: r.total_approved_members,
            "pending": lambda r: r.total_pending_requests,
            "total_pending_requests": lambda r: r.total_pending_requests,
            "cost_per_pending": lambda r: r.cost_per_pending_request,
            "cost_per_pending_request": lambda r: r.cost_per_pending_request,
            "cpj": lambda r: r.cost_per_join,
            "cost_per_join": lambda r: r.cost_per_join,
            "cps": lambda r: r.cost_per_approved_member,
            "cost_per_approved_member": lambda r: r.cost_per_approved_member,
            "conv_rate": lambda r: r.click_to_join_rate_pct,
            "conversion_rate": lambda r: r.click_to_join_rate_pct,
            "click_to_join_rate_pct": lambda r: r.click_to_join_rate_pct,
            "name": lambda r: (r.entity_name or r.campaign_name or "").lower(),
            "campaign_name": lambda r: (r.campaign_name or "").lower(),
            "channel": lambda r: (r.channel_title or "").lower(),
        }

        chosen_key = (sort_by or "spend").lower()
        key_fn = sort_key_map.get(chosen_key, lambda r: r.total_spend)
        is_asc = (sort_order or "desc").lower() == "asc"
        reports.sort(key=key_fn, reverse=not is_asc)

        total = len(reports)
        tot_spend = round(sum(r.total_spend for r in reports), 2)
        tot_impr = sum(r.total_impressions for r in reports)
        tot_reach = sum(r.total_reach for r in reports)
        tot_clicks = sum(r.total_clicks for r in reports)
        tot_results = sum(r.primary_results for r in reports)
        tot_joins = sum(r.total_join_requests for r in reports)
        tot_approved = sum(r.total_approved_members for r in reports)
        tot_pending = sum(r.total_pending_requests for r in reports)
        eff_currency = reports[0].currency if reports else "INR"

        summary = MetaAttributionSummary(
            total_campaigns=total,
            currency=eff_currency,
            total_spend=tot_spend,
            total_impressions=tot_impr,
            total_reach=tot_reach,
            total_clicks=tot_clicks,
            overall_ctr_pct=round((tot_clicks / tot_impr) * 100, 2) if tot_impr > 0 else 0.0,
            overall_cpc=round(tot_spend / tot_clicks, 2) if tot_clicks > 0 else 0.0,
            overall_cpm=round((tot_spend / tot_impr) * 1000, 2) if tot_impr > 0 else 0.0,
            total_results=tot_results,
            overall_cpr=round(tot_spend / tot_results, 2) if tot_results > 0 else 0.0,
            total_join_requests=tot_joins,
            total_approved_members=tot_approved,
            total_pending_requests=tot_pending,
            overall_cost_per_pending=round(tot_spend / tot_pending, 2) if tot_pending > 0 else 0.0,
            overall_cpj=round(tot_spend / tot_joins, 2) if tot_joins > 0 else 0.0,
            overall_cps=round(tot_spend / tot_approved, 2) if tot_approved > 0 else 0.0,
            overall_conv_rate_pct=round((tot_joins / tot_clicks) * 100, 2) if tot_clicks > 0 else 0.0,
        )

        paginated_items = reports[skip : skip + limit]
        effective_page = page if page is not None else ((skip // max(1, limit)) + 1)
        meta = build_pagination_meta(total=total, page=effective_page, page_size=limit)

        return MetaAttributionListResponse(
            **meta.model_dump(),
            items=paginated_items,
            summary=summary,
        )
