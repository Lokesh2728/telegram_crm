"""Lifecycle & Churn Analytics Service."""

from typing import Any, Optional
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import TelegramAppException
from app.core.logging import get_logger
from app.managers.telegram_client_manager import TelegramClientManager, get_telegram_client_manager
from app.models.crm_contact import CrmContact
from app.models.telegram_account import TelegramAccount
from app.models.telegram_channel import TelegramChannel
from app.models.telegram_join_request import TelegramJoinRequest
from app.repositories.channel_repository import TelegramChannelRepository
from app.repositories.telegram_repository import TelegramRepository
from app.schemas.analytics import ChannelLifecycleItem, GlobalLifecycleSummary
from app.utils.date_utils import parse_ist_date_range

logger = get_logger("app.services.analytics_service")


class AnalyticsService:
    """Computes channel lifecycle, member retention, churn, and CRM funnel analytics."""

    def __init__(
        self,
        db_session: AsyncSession,
        client_manager: Optional[TelegramClientManager] = None,
    ) -> None:
        self.session = db_session
        self.channel_repo = TelegramChannelRepository(db_session)
        self.client_manager = client_manager or get_telegram_client_manager()

    async def get_lifecycle_summary(
        self,
        channel_id: Optional[int] = None,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        live: bool = False,
    ) -> GlobalLifecycleSummary:
        """Calculate complete retention, churn, and lead funnel metrics (optionally live & date-bounded)."""
        if live or (start_date and end_date):
            try:
                await self.sync_live_metrics_from_telegram()
            except Exception as exc:
                logger.warning("Live Telegram analytics sync skipped/failed: %s", exc)
            try:
                from app.services.join_request_service import JoinRequestService

                join_svc = JoinRequestService(self.session, self.client_manager)
                target_channels = (
                    [await self.channel_repo.get_by_id(channel_id)]
                    if channel_id
                    else (await self.channel_repo.list_channels(admin_only=True, limit=100))[0]
                )
                for ch in target_channels:
                    if ch and ch.can_invite_users:
                        await join_svc.ensure_fresh_sync(channel_id=ch.id, force=False)
            except Exception as exc:
                logger.warning("Live join request reconciliation in analytics skipped: %s", exc)

        start_utc, end_utc = parse_ist_date_range(start_date, end_date)

        # Query channels
        if channel_id:
            ch = await self.channel_repo.get_by_id(channel_id)
            channels = [ch] if ch else []
        else:
            channels, _ = await self.channel_repo.list_channels(admin_only=True, limit=100)

        channel_items: list[ChannelLifecycleItem] = []
        all_churn_events: list[dict[str, Any]] = []

        total_gross_joined = 0
        total_current_members = 0
        total_left = 0
        total_leads = 0
        total_clients = 0

        for ch in channels:
            # 1. Historical approved joins from telegram_join_requests
            stmt_joins = select(func.count(TelegramJoinRequest.id)).where(
                TelegramJoinRequest.channel_id == ch.id,
                TelegramJoinRequest.status == "approved",
            )
            if start_utc is not None:
                stmt_joins = stmt_joins.where(TelegramJoinRequest.requested_at >= start_utc)
            if end_utc is not None:
                stmt_joins = stmt_joins.where(TelegramJoinRequest.requested_at <= end_utc)
            joins_res = await self.session.execute(stmt_joins)
            historical_approved_joins = joins_res.scalar() or 0

            # 2. CRM contacts breakdown for this channel
            stmt_crm = select(
                CrmContact.lifecycle_stage,
                func.count(CrmContact.id),
            ).where(
                CrmContact.associated_channel_id == ch.id
            )
            if start_utc is not None:
                stmt_crm = stmt_crm.where(CrmContact.created_at >= start_utc)
            if end_utc is not None:
                stmt_crm = stmt_crm.where(CrmContact.created_at <= end_utc)
            stmt_crm = stmt_crm.group_by(CrmContact.lifecycle_stage)
            crm_res = await self.session.execute(stmt_crm)
            crm_counts = {row[0]: row[1] for row in crm_res.all()}

            active_leads = crm_counts.get("lead", 0) + crm_counts.get("join_requested", 0)
            active_clients = crm_counts.get("member", 0) + crm_counts.get("vip", 0)
            crm_churned = crm_counts.get("churned", 0)

            # 2b. Member Events & Daily Broadcast Stats for accurate Left/Joined counts
            from app.models.telegram_member_event import TelegramMemberEvent
            from app.models.telegram_channel_daily_stat import TelegramChannelDailyStat

            stmt_ev_left = select(func.count(TelegramMemberEvent.id)).where(
                TelegramMemberEvent.channel_id == ch.id,
                TelegramMemberEvent.event_type.in_(["left", "removed", "banned"]),
            )
            if start_utc is not None:
                stmt_ev_left = stmt_ev_left.where(TelegramMemberEvent.event_timestamp >= start_utc)
            if end_utc is not None:
                stmt_ev_left = stmt_ev_left.where(TelegramMemberEvent.event_timestamp <= end_utc)
            ev_left_count = (await self.session.execute(stmt_ev_left)).scalar() or 0

            stmt_ev_joined = select(func.count(TelegramMemberEvent.id)).where(
                TelegramMemberEvent.channel_id == ch.id,
                TelegramMemberEvent.event_type.in_(["joined", "rejoined"]),
            )
            if start_utc is not None:
                stmt_ev_joined = stmt_ev_joined.where(TelegramMemberEvent.event_timestamp >= start_utc)
            if end_utc is not None:
                stmt_ev_joined = stmt_ev_joined.where(TelegramMemberEvent.event_timestamp <= end_utc)
            ev_joined_count = (await self.session.execute(stmt_ev_joined)).scalar() or 0

            stmt_daily_sums = select(
                func.coalesce(func.sum(TelegramChannelDailyStat.joined_count), 0),
                func.coalesce(func.sum(TelegramChannelDailyStat.left_count), 0),
            ).where(TelegramChannelDailyStat.channel_id == ch.id)
            if start_date:
                from datetime import date as _d
                stmt_daily_sums = stmt_daily_sums.where(TelegramChannelDailyStat.date_utc >= _d.fromisoformat(start_date))
            if end_date:
                from datetime import date as _d
                stmt_daily_sums = stmt_daily_sums.where(TelegramChannelDailyStat.date_utc <= _d.fromisoformat(end_date))
            daily_joined_sum, daily_left_sum = (await self.session.execute(stmt_daily_sums)).one()
            daily_joined_sum = int(daily_joined_sum or 0)
            daily_left_sum = int(daily_left_sum or 0)

            # 3. Current active members (use end-of-period snapshot when date-filtered if available)
            current_members = ch.member_count or 0
            if start_date or end_date:
                stmt_snap = select(TelegramChannelDailyStat.total_followers).where(
                    TelegramChannelDailyStat.channel_id == ch.id,
                    TelegramChannelDailyStat.total_followers.isnot(None),
                )
                if start_date:
                    from datetime import date as _d
                    stmt_snap = stmt_snap.where(TelegramChannelDailyStat.date_utc >= _d.fromisoformat(start_date))
                if end_date:
                    from datetime import date as _d
                    stmt_snap = stmt_snap.where(TelegramChannelDailyStat.date_utc <= _d.fromisoformat(end_date))
                snap_val = (
                    await self.session.execute(
                        stmt_snap.order_by(TelegramChannelDailyStat.date_utc.desc()).limit(1)
                    )
                ).scalar()
                if snap_val is not None:
                    current_members = int(snap_val)

            # 4. Members who left: combine CRM churned, member_events, and daily broadcast stats
            left_count = max(crm_churned, ev_left_count, daily_left_sum)

            # 5. Gross joined: when date-bounded, use period joins; otherwise all-time floor
            if start_utc is not None or end_utc is not None:
                gross_joined = max(historical_approved_joins, daily_joined_sum, ev_joined_count)
            else:
                gross_joined = max(historical_approved_joins, current_members + left_count)

            # Retention & Churn percentages
            ret_denom = gross_joined if gross_joined > current_members else (current_members + left_count)
            retention_rate = round((current_members / ret_denom) * 100, 1) if ret_denom > 0 else 100.0
            retention_rate = min(100.0, max(0.0, retention_rate))
            churn_rate = round(100.0 - retention_rate, 1)

            item = ChannelLifecycleItem(
                channel_id=ch.id,
                telegram_channel_id=ch.telegram_channel_id,
                channel_title=ch.title,
                total_joined=gross_joined,
                current_members=current_members,
                total_left=left_count,
                active_leads=active_leads,
                active_clients=active_clients,
                churned_clients=crm_churned,
                retention_rate_pct=retention_rate,
                churn_rate_pct=churn_rate,
            )
            channel_items.append(item)

            total_gross_joined += gross_joined
            total_current_members += current_members
            total_left += left_count
            total_leads += active_leads
            total_clients += active_clients

        # Query recent churned / removed contacts from CRM
        stmt_churned = (
            select(CrmContact)
            .where(CrmContact.lifecycle_stage.in_(["churned", "banned"]))
        )
        if channel_id:
            stmt_churned = stmt_churned.where(CrmContact.associated_channel_id == channel_id)
        if start_utc is not None:
            stmt_churned = stmt_churned.where(CrmContact.updated_at >= start_utc)
        if end_utc is not None:
            stmt_churned = stmt_churned.where(CrmContact.updated_at <= end_utc)
        stmt_churned = stmt_churned.order_by(CrmContact.updated_at.desc()).limit(50)
        churned_res = await self.session.execute(stmt_churned)
        for c in churned_res.scalars().all():
            is_banned = c.lifecycle_stage == "banned"
            all_churn_events.append({
                "user_id": c.telegram_user_id,
                "first_name": c.first_name,
                "last_name": c.last_name,
                "username": c.username,
                "phone_number": c.phone_number,
                "is_premium": c.is_premium,
                "action": "banned" if is_banned else "left",
                "removal_type": "admin_removal" if is_banned else "voluntary_leave",
                "date": c.updated_at.isoformat() if c.updated_at else None,
                "channel_id": c.associated_channel_id,
            })

        overall_denom = (
            total_gross_joined
            if total_gross_joined > total_current_members
            else (total_current_members + total_left)
        )
        overall_retention = (
            round((total_current_members / overall_denom) * 100, 1)
            if overall_denom > 0
            else 100.0
        )
        overall_retention = min(100.0, max(0.0, overall_retention))
        overall_churn = round(100.0 - overall_retention, 1)

        # Count total joined through link and pending join requests
        stmt_links = select(func.count(TelegramJoinRequest.id)).where(
            TelegramJoinRequest.invite_link.isnot(None),
            TelegramJoinRequest.status == "approved",
        )
        if channel_id:
            stmt_links = stmt_links.where(TelegramJoinRequest.channel_id == channel_id)
        if start_utc is not None:
            stmt_links = stmt_links.where(TelegramJoinRequest.requested_at >= start_utc)
        if end_utc is not None:
            stmt_links = stmt_links.where(TelegramJoinRequest.requested_at <= end_utc)
        joined_links_count = (await self.session.execute(stmt_links)).scalar() or 0

        stmt_pend = select(func.count(TelegramJoinRequest.id)).where(
            TelegramJoinRequest.status == "pending"
        )
        if channel_id:
            stmt_pend = stmt_pend.where(TelegramJoinRequest.channel_id == channel_id)
        if start_utc is not None:
            stmt_pend = stmt_pend.where(TelegramJoinRequest.requested_at >= start_utc)
        if end_utc is not None:
            stmt_pend = stmt_pend.where(TelegramJoinRequest.requested_at <= end_utc)
        pending_links_count = (await self.session.execute(stmt_pend)).scalar() or 0

        return GlobalLifecycleSummary(
            total_channels=len(channels),
            total_joined_historical=total_gross_joined,
            total_current_active_members=total_current_members,
            total_left_channel=total_left,
            total_active_leads_pipeline=total_leads,
            total_active_clients=total_clients,
            total_joined_through_links=joined_links_count,
            total_pending_join_requests=pending_links_count,
            overall_retention_rate_pct=overall_retention,
            overall_churn_rate_pct=overall_churn,
            channels_breakdown=channel_items,
            recent_churn_events=all_churn_events,
        )

    async def sync_live_metrics_from_telegram(
        self,
        phone_number: Optional[str] = None,
    ) -> GlobalLifecycleSummary:
        """Connect to Telegram MTProto and update member counts and leave event audit trails."""
        # Resolve active phone
        tg_repo = TelegramRepository(self.session)
        if phone_number:
            acc = await tg_repo.get_by_phone(phone_number)
        else:
            acc = await tg_repo.get_primary_active_account()

        if not acc or acc.auth_status != "authenticated":
            raise TelegramAppException(
                "Active authenticated Telegram account required to sync live metrics.",
                status_code=400,
                error_code="NOT_AUTHENTICATED",
            )

        channels, _ = await self.channel_repo.list_channels(account_id=acc.id, limit=100)
        if not channels:
            channels, _ = await self.channel_repo.list_channels(admin_only=True, limit=100)

        for ch in channels:
            try:
                metrics = await self.client_manager.get_full_channel_metrics(
                    phone=acc.phone_number,
                    telegram_channel_id=ch.telegram_channel_id,
                    access_hash=ch.access_hash,
                )
                if metrics.get("member_count") is not None:
                    ch.member_count = metrics["member_count"]

                # Check admin log leaves and differentiate voluntary leave vs admin kicks/bans
                leaves = await self.client_manager.get_channel_leave_events(
                    phone=acc.phone_number,
                    telegram_channel_id=ch.telegram_channel_id,
                    access_hash=ch.access_hash,
                    limit=500,
                )
                seen_crm_uids: set[int] = set()
                for leave_event in leaves:
                    u_id = leave_event.get("user_id")
                    action_type = leave_event.get("action", "left")
                    removal_type = leave_event.get("removal_type", "voluntary_leave")
                    admin_id = leave_event.get("admin_id")

                    if u_id:
                        try:
                            from datetime import datetime, timezone
                            from app.services.member_event_service import MemberEventService

                            ev_type = (
                                "banned"
                                if action_type == "banned"
                                else (
                                    "removed"
                                    if removal_type == "admin_removal" or action_type == "kicked"
                                    else "left"
                                )
                            )
                            raw_dt = leave_event.get("date")
                            if isinstance(raw_dt, str):
                                ev_ts = datetime.fromisoformat(raw_dt.replace("Z", "+00:00"))
                            elif isinstance(raw_dt, datetime):
                                ev_ts = raw_dt
                            else:
                                ev_ts = datetime.now(timezone.utc)
                            if ev_ts.tzinfo is None:
                                ev_ts = ev_ts.replace(tzinfo=timezone.utc)

                            ev_svc = MemberEventService(self.session)
                            await ev_svc.record_event(
                                channel_id=ch.id,
                                telegram_chat_id=ch.telegram_channel_id,
                                telegram_user_id=u_id,
                                event_type=ev_type,
                                event_timestamp=ev_ts,
                                idempotency_key=f"mtproto:{ch.telegram_channel_id}:{u_id}:{ev_type}:{int(ev_ts.timestamp())}",
                                admin_id=admin_id,
                                source="telethon_mtproto",
                            )
                        except Exception as ev_exc:
                            logger.warning("Failed to record leave member event: %s", ev_exc)

                        if u_id in seen_crm_uids:
                            continue
                        seen_crm_uids.add(u_id)

                        stmt_contact = select(CrmContact).where(
                            CrmContact.telegram_user_id == u_id,
                        )
                        c_res = await self.session.execute(stmt_contact)
                        contact = c_res.scalar_one_or_none()

                        contact_tags = list(contact.tags or []) if contact else []
                        if removal_type == "admin_removal" or action_type in ("banned", "kicked"):
                            target_stage = "banned"
                            tag = f"removed_by_admin:{admin_id}" if admin_id else "removed_by_admin"
                            if tag not in contact_tags:
                                contact_tags.append(tag)
                        else:
                            target_stage = "churned"
                            if "voluntary_leave" not in contact_tags:
                                contact_tags.append("voluntary_leave")

                        if contact:
                            contact.lifecycle_stage = target_stage
                            contact.tags = contact_tags
                            if not contact.associated_channel_id:
                                contact.associated_channel_id = ch.id
                        else:
                            # Auto-create contact so departed members are permanently tracked in CRM
                            new_c = CrmContact(
                                telegram_user_id=u_id,
                                first_name=leave_event.get("first_name") or f"User {u_id}",
                                last_name=leave_event.get("last_name"),
                                username=leave_event.get("username"),
                                phone_number=leave_event.get("phone_number"),
                                is_premium=leave_event.get("is_premium", False),
                                lifecycle_stage=target_stage,
                                tags=contact_tags,
                                associated_channel_id=ch.id,
                                notes=f"Captured from Admin Log ({action_type})",
                            )
                            self.session.add(new_c)
            except Exception as e:
                logger.warning("Error syncing live metrics for channel '%s': %s", ch.title, e)

            # Sync Broadcast Stats (93-day daily joined/left/growth) & latest 200 members
            try:
                from datetime import date as _date, datetime as _dt, timezone as _tz
                from app.models.telegram_channel_daily_stat import TelegramChannelDailyStat
                from app.services.member_event_service import MemberEventService

                bs = await self.client_manager.get_broadcast_stats_and_members(
                    phone=acc.phone_number,
                    telegram_channel_id=ch.telegram_channel_id,
                    access_hash=ch.access_hash,
                )
                overview = bs.get("overview") or {}
                for row in bs.get("daily_stats") or []:
                    d_obj = _date.fromisoformat(row["date_utc"])
                    existing_stat = (
                        await self.session.execute(
                            select(TelegramChannelDailyStat).where(
                                TelegramChannelDailyStat.channel_id == ch.id,
                                TelegramChannelDailyStat.date_utc == d_obj,
                            )
                        )
                    ).scalar_one_or_none()
                    if existing_stat:
                        existing_stat.joined_count = row["joined"]
                        existing_stat.left_count = row["left"]
                        if row["total_followers"] is not None:
                            existing_stat.total_followers = row["total_followers"]
                        existing_stat.views_per_post = overview.get("views_per_post")
                        existing_stat.shares_per_post = overview.get("shares_per_post")
                        existing_stat.notifications_enabled_pct = overview.get("notifications_enabled_pct")
                    else:
                        self.session.add(
                            TelegramChannelDailyStat(
                                channel_id=ch.id,
                                date_utc=d_obj,
                                joined_count=row["joined"],
                                left_count=row["left"],
                                total_followers=row["total_followers"],
                                views_per_post=overview.get("views_per_post"),
                                shares_per_post=overview.get("shares_per_post"),
                                notifications_enabled_pct=overview.get("notifications_enabled_pct"),
                            )
                        )

                ev_svc = MemberEventService(self.session)
                for m in bs.get("recent_members") or []:
                    j_dt = m["joined_at"]
                    if isinstance(j_dt, _dt):
                        j_ts = j_dt if j_dt.tzinfo else j_dt.replace(tzinfo=_tz.utc)
                        await ev_svc.record_event(
                            channel_id=ch.id,
                            telegram_chat_id=ch.telegram_channel_id,
                            telegram_user_id=m["user_id"],
                            event_type="joined",
                            event_timestamp=j_ts,
                            idempotency_key=f"mtproto:{ch.telegram_channel_id}:{m['user_id']}:joined:{int(j_ts.timestamp())}",
                            admin_id=m.get("invited_by_id"),
                            source="telethon_mtproto",
                        )
            except Exception as bs_exc:
                logger.warning("Broadcast stats/members sync skipped for '%s': %s", ch.title, bs_exc)

        await self.session.commit()
        return await self.get_lifecycle_summary()

    async def get_member_events_summary(
        self,
        channel_id: Optional[int] = None,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
    ) -> dict[str, Any]:
        """Return channel-wise and date-wise counts of membership events."""
        from app.models.telegram_member_event import TelegramMemberEvent

        start_utc, end_utc = parse_ist_date_range(start_date, end_date)
        stmt = select(
            TelegramMemberEvent.channel_id,
            TelegramMemberEvent.event_type,
            func.count(TelegramMemberEvent.id),
        )
        if channel_id is not None:
            stmt = stmt.where(TelegramMemberEvent.channel_id == channel_id)
        if start_utc is not None:
            stmt = stmt.where(TelegramMemberEvent.event_timestamp >= start_utc)
        if end_utc is not None:
            stmt = stmt.where(TelegramMemberEvent.event_timestamp <= end_utc)
        stmt = stmt.group_by(TelegramMemberEvent.channel_id, TelegramMemberEvent.event_type)

        rows = (await self.session.execute(stmt)).all()
        counts = {
            "approved": 0,
            "joined": 0,
            "rejoined": 0,
            "left": 0,
            "removed": 0,
            "banned": 0,
        }
        by_channel: dict[int, dict[str, int]] = {}
        for ch_id, ev_type, cnt in rows:
            if ev_type in counts:
                counts[ev_type] += cnt
            if ch_id not in by_channel:
                by_channel[ch_id] = {k: 0 for k in counts}
            if ev_type in by_channel[ch_id]:
                by_channel[ch_id][ev_type] += cnt

        return {
            "totals": counts,
            "by_channel": [
                {"channel_id": ch_id, **ch_counts}
                for ch_id, ch_counts in by_channel.items()
            ],
        }

    async def get_member_events_history(
        self,
        channel_id: Optional[int] = None,
        event_type: Optional[str] = None,
        telegram_user_id: Optional[int] = None,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> dict[str, Any]:
        """Return paginated historical membership event log."""
        from app.models.telegram_member_event import TelegramMemberEvent

        start_utc, end_utc = parse_ist_date_range(start_date, end_date)
        base = select(TelegramMemberEvent)
        if channel_id is not None:
            base = base.where(TelegramMemberEvent.channel_id == channel_id)
        if event_type:
            base = base.where(TelegramMemberEvent.event_type == event_type)
        if telegram_user_id is not None:
            base = base.where(TelegramMemberEvent.telegram_user_id == telegram_user_id)
        if start_utc is not None:
            base = base.where(TelegramMemberEvent.event_timestamp >= start_utc)
        if end_utc is not None:
            base = base.where(TelegramMemberEvent.event_timestamp <= end_utc)

        total_stmt = select(func.count()).select_from(base.subquery())
        total = (await self.session.execute(total_stmt)).scalar() or 0

        items_stmt = (
            base.order_by(TelegramMemberEvent.event_timestamp.desc())
            .limit(limit)
            .offset(offset)
        )
        events = (await self.session.execute(items_stmt)).scalars().all()
        return {
            "total": total,
            "limit": limit,
            "offset": offset,
            "items": [
                {
                    "id": ev.id,
                    "channel_id": ev.channel_id,
                    "telegram_chat_id": ev.telegram_chat_id,
                    "telegram_user_id": ev.telegram_user_id,
                    "event_type": ev.event_type,
                    "event_timestamp": ev.event_timestamp.isoformat(),
                    "admin_id": ev.admin_id,
                    "source": ev.source,
                }
                for ev in events
            ],
        }

    async def get_channel_trends(
        self,
        channel_id: Optional[int] = None,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
    ) -> dict[str, Any]:
        """Return daily joined, left, and total followers trends from saved broadcast stats."""
        from datetime import date as _date
        from app.models.telegram_channel_daily_stat import TelegramChannelDailyStat

        stmt = select(
            TelegramChannelDailyStat.date_utc,
            func.sum(TelegramChannelDailyStat.joined_count).label("joined"),
            func.sum(TelegramChannelDailyStat.left_count).label("left"),
            func.sum(TelegramChannelDailyStat.total_followers).label("total_followers"),
            func.avg(TelegramChannelDailyStat.notifications_enabled_pct).label("notif_pct"),
        )
        if channel_id is not None:
            stmt = stmt.where(TelegramChannelDailyStat.channel_id == channel_id)
        if start_date:
            stmt = stmt.where(TelegramChannelDailyStat.date_utc >= _date.fromisoformat(start_date))
        if end_date:
            stmt = stmt.where(TelegramChannelDailyStat.date_utc <= _date.fromisoformat(end_date))

        stmt = stmt.group_by(TelegramChannelDailyStat.date_utc).order_by(TelegramChannelDailyStat.date_utc.desc()).limit(93)
        rows = (await self.session.execute(stmt)).all()

        total_joined = sum(int(r.joined or 0) for r in rows)
        total_left = sum(int(r.left or 0) for r in rows)
        latest_followers = int(rows[0].total_followers or 0) if rows and rows[0].total_followers is not None else None
        notif_pct = round(float(rows[0].notif_pct), 2) if rows and rows[0].notif_pct is not None else None

        return {
            "summary": {
                "total_joined": total_joined,
                "total_left": total_left,
                "net_growth": total_joined - total_left,
                "latest_followers": latest_followers,
                "notifications_enabled_pct": notif_pct,
            },
            "daily": [
                {
                    "date": r.date_utc.isoformat(),
                    "joined": int(r.joined or 0),
                    "left": int(r.left or 0),
                    "total_followers": int(r.total_followers) if r.total_followers is not None else None,
                }
                for r in rows
            ],
        }

