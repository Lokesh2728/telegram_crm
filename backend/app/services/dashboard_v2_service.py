"""Dashboard V2 Analytics & Mapping Service (independent from V1)."""

from datetime import date, datetime, timezone
from typing import Any, Optional
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import TelegramAppException
from app.core.logging import get_logger
from app.managers.telegram_client_manager import TelegramClientManager, get_telegram_client_manager
from app.models.campaign_invite_link_mapping import CampaignInviteLinkMapping
from app.models.meta_ad_account import MetaAdAccount
from app.models.meta_ad_campaign import MetaAdCampaign
from app.models.telegram_channel import TelegramChannel
from app.models.telegram_channel_daily_stat import TelegramChannelDailyStat
from app.models.telegram_join_request import TelegramJoinRequest
from app.models.telegram_member_event import TelegramMemberEvent
from app.services.channel_service import ChannelService
from app.utils.date_utils import parse_ist_date_range

logger = get_logger("app.services.dashboard_v2_service")


def _extract_meta_metrics(camp: Optional[MetaAdCampaign]) -> tuple[int, int]:
    """Extract (landing_page_views, meta_subscribe_actions) from MetaAdCampaign.raw_actions/raw_conversions."""
    if not camp:
        return 0, 0
    actions = (camp.raw_actions or []) + (camp.raw_conversions or [])
    lp_views = 0
    subs_by_type: dict[str, int] = {}
    for item in actions:
        if not isinstance(item, dict):
            continue
        atype = str(item.get("action_type") or "").lower()
        try:
            val = int(float(item.get("value") or 0))
        except (TypeError, ValueError):
            val = 0
        if atype in ("landing_page_view", "omni_landing_page_view"):
            lp_views = max(lp_views, val)
        elif atype in (
            "subscribe_total",
            "subscribe",
            "offsite_conversion.fb_pixel_subscribe",
            "onsite_conversion.subscribe",
        ):
            subs_by_type[atype] = max(subs_by_type.get(atype, 0), val)

    meta_subs = (
        subs_by_type.get("subscribe_total")
        or subs_by_type.get("subscribe")
        or subs_by_type.get("offsite_conversion.fb_pixel_subscribe")
        or subs_by_type.get("onsite_conversion.subscribe")
        or 0
    )
    return lp_views, meta_subs


class DashboardV2Service:
    """Computes Meta Ads x Telegram Dashboard V2 metrics, mappings, and daily tables."""

    def __init__(
        self,
        db_session: AsyncSession,
        client_manager: Optional[TelegramClientManager] = None,
    ) -> None:
        self.session = db_session
        self.client_manager = client_manager or get_telegram_client_manager()

    async def get_filters(
        self,
        ad_account_id: Optional[str] = None,
        channel_id: Optional[int] = None,
    ) -> dict[str, Any]:
        """Load dependent filter options: channels, ad_accounts, campaigns, invite_links."""
        ch_rows = (
            await self.session.execute(
                select(TelegramChannel).where(TelegramChannel.is_active == True).order_by(TelegramChannel.title.asc())
            )
        ).scalars().all()

        acc_rows = (
            await self.session.execute(select(MetaAdAccount).order_by(MetaAdAccount.name.asc()))
        ).scalars().all()

        camp_stmt = select(MetaAdCampaign).order_by(MetaAdCampaign.name.asc())
        if ad_account_id:
            camp_stmt = camp_stmt.where(MetaAdCampaign.ad_account_id == ad_account_id)
        camp_rows = (await self.session.execute(camp_stmt)).scalars().all()

        invite_links: list[dict[str, Any]] = []
        if channel_id is not None:
            try:
                ch_svc = ChannelService(self.session, self.client_manager)
                links_res = await ch_svc.get_channel_invite_links(channel_id)
                for l in links_res.active_links:
                    invite_links.append({
                        "link": l.link,
                        "title": l.title or ("Primary Link" if l.permanent else l.link),
                        "usage": l.usage,
                        "requested": l.requested,
                        "revoked": l.revoked,
                    })
            except Exception as exc:
                logger.warning("Could not load invite links for channel %s: %s", channel_id, exc)

        return {
            "channels": [
                {"id": c.id, "title": c.title, "telegram_channel_id": c.telegram_channel_id, "member_count": c.member_count or 0}
                for c in ch_rows
            ],
            "ad_accounts": [
                {"ad_account_id": a.account_id, "name": a.name or a.account_id, "currency": a.currency}
                for a in acc_rows
            ],
            "campaigns": [
                {"campaign_id": cp.campaign_id, "name": cp.name, "ad_account_id": cp.ad_account_id, "status": cp.status}
                for cp in camp_rows
            ],
            "invite_links": invite_links,
        }

    async def list_mappings(
        self,
        channel_id: Optional[int] = None,
        ad_account_id: Optional[str] = None,
        campaign_id: Optional[str] = None,
        include_unmapped: bool = False,
    ) -> list[CampaignInviteLinkMapping]:
        stmt = select(CampaignInviteLinkMapping).order_by(CampaignInviteLinkMapping.created_at.desc())
        if not include_unmapped:
            stmt = stmt.where(CampaignInviteLinkMapping.status == "active")
        if channel_id is not None:
            stmt = stmt.where(CampaignInviteLinkMapping.channel_id == channel_id)
        if ad_account_id:
            stmt = stmt.where(CampaignInviteLinkMapping.ad_account_id == ad_account_id)
        if campaign_id:
            stmt = stmt.where(CampaignInviteLinkMapping.campaign_id == campaign_id)
        return list((await self.session.execute(stmt)).scalars().all())

    async def save_mapping(
        self,
        *,
        ad_account_id: str,
        campaign_id: str,
        channel_id: int,
        invite_link: str,
        invite_link_title: Optional[str] = None,
    ) -> CampaignInviteLinkMapping:
        """Create a new active mapping card every time Save is clicked."""
        now_utc = datetime.now(timezone.utc)
        new_map = CampaignInviteLinkMapping(
            ad_account_id=ad_account_id,
            campaign_id=campaign_id,
            channel_id=channel_id,
            invite_link=invite_link,
            invite_link_title=invite_link_title,
            status="active",
            valid_from=now_utc,
        )
        self.session.add(new_map)
        await self.session.commit()
        await self.session.refresh(new_map)
        return new_map

    async def unmap_mapping(self, mapping_id: int) -> CampaignInviteLinkMapping:
        m = (
            await self.session.execute(
                select(CampaignInviteLinkMapping).where(CampaignInviteLinkMapping.id == mapping_id)
            )
        ).scalar_one_or_none()
        if not m:
            raise TelegramAppException("Mapping not found.", status_code=404, error_code="MAPPING_NOT_FOUND")
        m.status = "unmapped"
        m.valid_to = datetime.now(timezone.utc)
        await self.session.commit()
        await self.session.refresh(m)
        return m

    async def get_overview(
        self,
        channel_id: Optional[int] = None,
        ad_account_id: Optional[str] = None,
        campaign_id: Optional[str] = None,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
    ) -> dict[str, Any]:
        """Compute Telegram KPIs, Meta KPIs, and per-mapping performance cards."""
        start_utc, end_utc = parse_ist_date_range(start_date, end_date)

        # 1. Channels scope
        ch_stmt = select(TelegramChannel).where(TelegramChannel.is_active == True)
        if channel_id is not None:
            ch_stmt = ch_stmt.where(TelegramChannel.id == channel_id)
        channels = (await self.session.execute(ch_stmt)).scalars().all()
        ch_map = {c.id: c for c in channels}
        ch_ids = list(ch_map.keys())

        # 2. Active mappings in scope
        mappings = await self.list_mappings(
            channel_id=channel_id,
            ad_account_id=ad_account_id,
            campaign_id=campaign_id,
            include_unmapped=False,
        )
        mapped_links = {m.invite_link for m in mappings if m.invite_link}

        # 3. Telegram KPIs
        active_subs = sum(c.member_count or 0 for c in channels)

        req_base = select(TelegramJoinRequest)
        if ch_ids:
            req_base = req_base.where(TelegramJoinRequest.channel_id.in_(ch_ids))
        if start_utc is not None:
            req_base = req_base.where(TelegramJoinRequest.requested_at >= start_utc)
        if end_utc is not None:
            req_base = req_base.where(TelegramJoinRequest.requested_at <= end_utc)
        requests = (await self.session.execute(req_base)).scalars().all()

        total_join_requests = len(requests)
        approved_requests = sum(1 for r in requests if r.status == "approved")
        pending_requests = sum(1 for r in requests if r.status == "pending")
        ad_attributed_requests = sum(1 for r in requests if r.invite_link and r.invite_link in mapped_links)
        direct_requests = total_join_requests - ad_attributed_requests

        ev_base = select(TelegramMemberEvent)
        if ch_ids:
            ev_base = ev_base.where(TelegramMemberEvent.channel_id.in_(ch_ids))
        if start_utc is not None:
            ev_base = ev_base.where(TelegramMemberEvent.event_timestamp >= start_utc)
        if end_utc is not None:
            ev_base = ev_base.where(TelegramMemberEvent.event_timestamp <= end_utc)
        events = (await self.session.execute(ev_base)).scalars().all()

        actual_joins = sum(1 for e in events if e.event_type in ("joined", "rejoined"))
        members_left = sum(1 for e in events if e.event_type == "left")
        members_removed_banned = sum(1 for e in events if e.event_type in ("removed", "banned"))

        # 4. Meta KPIs
        camp_stmt = select(MetaAdCampaign)
        if ad_account_id:
            camp_stmt = camp_stmt.where(MetaAdCampaign.ad_account_id == ad_account_id)
        if campaign_id:
            camp_stmt = camp_stmt.where(MetaAdCampaign.campaign_id == campaign_id)
        campaigns = (await self.session.execute(camp_stmt)).scalars().all()
        camp_map = {c.campaign_id: c for c in campaigns}

        acc_rows = (await self.session.execute(select(MetaAdAccount))).scalars().all()
        acc_map = {a.account_id: a.name or a.account_id for a in acc_rows}

        # Sum daily_budget from MetaAdSet per campaign_id
        from app.models.meta_ad_set import MetaAdSet
        budget_rows = (
            await self.session.execute(
                select(MetaAdSet.campaign_id, func.coalesce(func.sum(MetaAdSet.daily_budget), 0.0))
                .group_by(MetaAdSet.campaign_id)
            )
        ).all()
        budget_by_camp = {cid: float(b or 0.0) for cid, b in budget_rows}

        # When date-filtered, fetch date-scoped Meta Insights via MetaAdsService
        dated_meta: dict[str, dict[str, Any]] = {}
        if start_date and end_date:
            try:
                from app.services.meta_ads_service import MetaAdsService
                meta_svc = MetaAdsService(self.session)
                rep = await meta_svc.list_attribution_reports(
                    ad_account_id=ad_account_id,
                    start_date=start_date,
                    end_date=end_date,
                    limit=200,
                )
                for item in getattr(rep, "items", []) or []:
                    cid = getattr(item, "campaign_id", None)
                    if cid:
                        dated_meta[cid] = {
                            "spend": float(getattr(item, "total_spend", 0.0) or 0.0),
                            "meta_subs": int(getattr(item, "primary_results", 0) or 0),
                            "lp_views": int(getattr(item, "total_clicks", 0) or 0),
                        }
            except Exception as exc:
                logger.warning("Date-filtered Meta insights fallback to campaign totals: %s", exc)

        total_spend = 0.0
        total_budget = 0.0
        total_lp_views = 0
        total_meta_subs = 0
        for c in campaigns:
            total_budget += budget_by_camp.get(c.campaign_id, 0.0)
            if c.campaign_id in dated_meta:
                total_spend += dated_meta[c.campaign_id]["spend"]
                total_lp_views += dated_meta[c.campaign_id]["lp_views"]
                total_meta_subs += dated_meta[c.campaign_id]["meta_subs"]
            else:
                total_spend += float(c.spend or 0.0)
                lp_v, m_s = _extract_meta_metrics(c)
                total_lp_views += lp_v
                total_meta_subs += m_s
        total_spend = round(total_spend, 2)
        total_budget = round(total_budget, 2)
        meta_cpr = round(total_spend / total_meta_subs, 2) if total_meta_subs > 0 else 0.0

        # 5. Mapping Performance Cards
        mapping_cards = []
        for m in mappings:
            camp = camp_map.get(m.campaign_id)
            ch = ch_map.get(m.channel_id)
            if m.campaign_id in dated_meta:
                m_spend = round(dated_meta[m.campaign_id]["spend"], 2)
                m_lp = dated_meta[m.campaign_id]["lp_views"]
                m_subs = dated_meta[m.campaign_id]["meta_subs"]
            else:
                m_spend = round(float(camp.spend or 0.0), 2) if camp else 0.0
                m_lp, m_subs = _extract_meta_metrics(camp)
            m_meta_cpr = round(m_spend / m_subs, 2) if m_subs > 0 else 0.0

            m_reqs = [r for r in requests if r.channel_id == m.channel_id and r.invite_link == m.invite_link]
            m_req_count = len(m_reqs)
            m_appr_count = sum(1 for r in m_reqs if r.status == "approved")
            m_pend_count = sum(1 for r in m_reqs if r.status == "pending")
            m_tg_cpr = round(m_spend / m_req_count, 2) if m_req_count > 0 else 0.0

            mapping_cards.append({
                "mapping_id": m.id,
                "campaign_id": m.campaign_id,
                "campaign_name": camp.name if camp else m.campaign_id,
                "ad_account_id": m.ad_account_id,
                "ad_account_name": acc_map.get(m.ad_account_id, m.ad_account_id),
                "channel_id": m.channel_id,
                "channel_title": ch.title if ch else f"Channel #{m.channel_id}",
                "invite_link": m.invite_link,
                "invite_link_title": m.invite_link_title or m.invite_link,
                "created_at": m.created_at.isoformat() if m.created_at else None,
                "meta_spend": m_spend,
                "meta_subscribes": m_subs,
                "meta_cpr": m_meta_cpr,
                "landing_page_views": m_lp,
                "telegram_join_requests": m_req_count,
                "approved_requests": m_appr_count,
                "actual_joins": m_appr_count,
                "pending_requests": m_pend_count,
                "members_left": members_left if channel_id == m.channel_id else 0,
                "members_removed_banned": members_removed_banned if channel_id == m.channel_id else 0,
                "telegram_cpr": m_tg_cpr,
            })

        return {
            "telegram_kpis": {
                "current_active_subscribers": active_subs,
                "total_join_requests": total_join_requests,
                "approved_requests": approved_requests,
                "pending_requests": pending_requests,
                "actual_successful_joins": actual_joins,
                "members_who_left": members_left,
                "members_removed_banned": members_removed_banned,
                "ad_attributed_joins": ad_attributed_requests,
                "direct_unattributed_joins": direct_requests,
            },
            "meta_kpis": {
                "total_amount_spent": total_spend,
                "daily_budget": total_budget,
                "landing_page_views": total_lp_views,
                "meta_subscribe_actions": total_meta_subs,
                "meta_cpr": meta_cpr,
            },
            "mapping_cards": mapping_cards,
        }

    async def get_daily_performance(
        self,
        channel_id: Optional[int] = None,
        ad_account_id: Optional[str] = None,
        campaign_id: Optional[str] = None,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        search: Optional[str] = None,
        page: int = 1,
        page_size: int = 20,
    ) -> dict[str, Any]:
        """Return paginated date-wise performance rows."""
        stmt = select(TelegramChannelDailyStat).order_by(TelegramChannelDailyStat.date_utc.desc())
        if channel_id is not None:
            stmt = stmt.where(TelegramChannelDailyStat.channel_id == channel_id)
        if start_date:
            stmt = stmt.where(TelegramChannelDailyStat.date_utc >= date.fromisoformat(start_date))
        if end_date:
            stmt = stmt.where(TelegramChannelDailyStat.date_utc <= date.fromisoformat(end_date))

        stats = (await self.session.execute(stmt)).scalars().all()
        mappings = await self.list_mappings(
            channel_id=channel_id,
            ad_account_id=ad_account_id,
            campaign_id=campaign_id,
        )
        camp_stmt = select(MetaAdCampaign)
        if campaign_id:
            camp_stmt = camp_stmt.where(MetaAdCampaign.campaign_id == campaign_id)
        camps = {c.campaign_id: c for c in (await self.session.execute(camp_stmt)).scalars().all()}

        rows = []
        for st in stats:
            ch_maps = [m for m in mappings if m.channel_id == st.channel_id]
            camp_name = camps[ch_maps[0].campaign_id].name if ch_maps and ch_maps[0].campaign_id in camps else "All / Unmapped"
            camp_obj = camps.get(ch_maps[0].campaign_id) if ch_maps else None
            if search and search.lower() not in camp_name.lower() and search not in st.date_utc.isoformat():
                continue
            spend = round(float(camp_obj.spend or 0.0), 2) if camp_obj else 0.0
            budget = round(float(getattr(camp_obj, "daily_budget", 0.0) or 0.0), 2) if camp_obj else 0.0
            lp, m_subs = _extract_meta_metrics(camp_obj)
            m_cpr = round(spend / m_subs, 2) if m_subs > 0 else 0.0
            t_cpr = round(spend / st.joined_count, 2) if st.joined_count > 0 else 0.0

            rows.append({
                "date": st.date_utc.isoformat(),
                "campaign": camp_name,
                "daily_budget": budget,
                "amount_spent": spend,
                "meta_subscribes": m_subs,
                "meta_cpr": m_cpr,
                "landing_page_views": lp,
                "telegram_join_requests": st.joined_count,
                "approved_requests": st.joined_count,
                "actual_joins": st.joined_count,
                "ad_attributed_joins": st.joined_count if ch_maps else 0,
                "direct_joins": 0 if ch_maps else st.joined_count,
                "left_members": st.left_count,
                "removed_members": 0,
                "telegram_cpr": t_cpr,
            })

        total = len(rows)
        offset = (page - 1) * page_size
        return {
            "total": total,
            "page": page,
            "page_size": page_size,
            "items": rows[offset : offset + page_size],
        }
