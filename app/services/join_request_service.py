"""Service for managing, syncing, and inspecting Telegram Channel Join Requests (Phase 3)."""

import asyncio
import time
from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import TelegramAppException
from app.core.logging import get_logger
from app.managers.telegram_client_manager import TelegramClientManager, get_telegram_client_manager
from app.models.telegram_join_request import TelegramJoinRequest
from app.repositories.channel_repository import TelegramChannelRepository
from app.repositories.crm_repository import CrmRepository
from app.repositories.join_request_repository import TelegramJoinRequestRepository
from app.repositories.telegram_repository import TelegramRepository
from app.schemas.join_request import (
    AllJoinRequestsActionResponse,
    BatchJoinRequestActionResponse,
    BatchJoinRequestItemResult,
    JoinRequestActionResponse,
    JoinRequestItem,
    JoinRequestListResponse,
    JoinRequestSummaryData,
    JoinRequestSyncData,
)
from app.schemas.pagination import build_pagination_meta
from app.utils.date_utils import parse_ist_date_range
from app.utils.phone import normalize_phone_number

logger = get_logger(__name__)

# In-memory cooldown tracker so automatic page-load syncs do not hammer Telegram MTProto
_AUTO_SYNC_LAST_RUN: dict[tuple[int, str], float] = {}
_AUTO_SYNC_LOCKS: dict[int, asyncio.Lock] = {}
AUTO_SYNC_COOLDOWN_SECONDS = 20.0


def _get_channel_sync_lock(channel_id: int) -> asyncio.Lock:
    if channel_id not in _AUTO_SYNC_LOCKS:
        _AUTO_SYNC_LOCKS[channel_id] = asyncio.Lock()
    return _AUTO_SYNC_LOCKS[channel_id]


def _map_join_request_to_item(
    req: TelegramJoinRequest,
    latest_event: Optional[Any] = None,
) -> JoinRequestItem:
    """Helper to convert ORM model to Pydantic schema."""
    from datetime import timezone
    req_at = req.requested_at
    if req_at and req_at.tzinfo is None:
        req_at = req_at.replace(tzinfo=timezone.utc)
    proc_at = getattr(req, "processed_at", None)
    if proc_at and proc_at.tzinfo is None:
        proc_at = proc_at.replace(tzinfo=timezone.utc)
    created = req.created_at
    if created and created.tzinfo is None:
        created = created.replace(tzinfo=timezone.utc)

    ev_at = None
    if latest_event and latest_event.event_timestamp:
        ev_at = latest_event.event_timestamp
        if ev_at.tzinfo is None:
            ev_at = ev_at.replace(tzinfo=timezone.utc)

    return JoinRequestItem(
        id=req.id,
        channel_id=req.channel_id,
        telegram_user_id=req.telegram_user_id,
        first_name=req.first_name,
        last_name=req.last_name,
        username=req.username,
        phone_number=req.phone_number,
        bio=req.bio,
        is_bot=req.is_bot,
        is_premium=req.is_premium,
        invite_link=req.invite_link,
        status=req.status,
        requested_at=req_at,
        processed_at=proc_at,
        approved_by=getattr(req, "approved_by", None),
        latest_member_event=latest_event.event_type if latest_event else None,
        latest_member_event_at=ev_at,
        member_event_admin_id=latest_event.admin_id if latest_event else None,
        created_at=created,
    )


class JoinRequestService:
    """Orchestrates join request retrieval from MTProto and persistence."""

    def __init__(
        self,
        db_session: AsyncSession,
        client_manager: Optional[TelegramClientManager] = None,
    ) -> None:
        self.session = db_session
        self.channel_repo = TelegramChannelRepository(db_session)
        self.request_repo = TelegramJoinRequestRepository(db_session)
        self.account_repo = TelegramRepository(db_session)
        self.client_manager = client_manager or get_telegram_client_manager()

    async def _resolve_account_info(
        self,
        channel_account_id: int,
        phone_number: Optional[str] = None,
    ) -> tuple[str, Optional[int]]:
        """Resolve normalized phone and admin Telegram User ID."""
        if phone_number:
            normalized = normalize_phone_number(phone_number)
            account = await self.account_repo.get_by_phone(normalized)
            admin_id = account.telegram_user_id if account else None
            return normalized, admin_id

        account = await self.account_repo.get_by_id(channel_account_id)
        if not account:
            account = await self.account_repo.get_primary_active_account()

        if not account:
            raise TelegramAppException(
                "No authenticated account found for this channel.",
                status_code=400,
                error_code="NOT_AUTHENTICATED",
            )

        return normalize_phone_number(account.phone_number), account.telegram_user_id

    async def sync_join_requests(
        self,
        channel_id: int,
        link: Optional[str] = None,
        phone_number: Optional[str] = None,
    ) -> JoinRequestSyncData:
        """Fetch pending join requests for a channel from MTProto and persist to database."""
        channel = await self.channel_repo.get_by_id(channel_id)
        if not channel:
            raise TelegramAppException(
                f"Channel with ID {channel_id} not found.",
                status_code=404,
                error_code="CHANNEL_NOT_FOUND",
            )

        # Check permission to invite / manage join requests
        if not channel.can_invite_users:
            raise TelegramAppException(
                f"Your account does not have permission to manage join requests on '{channel.title}' "
                "(requires 'Invite Users via Link' administrator right).",
                status_code=403,
                error_code="PERMISSION_DENIED",
            )

        normalized_phone, _ = await self._resolve_account_info(channel.account_id, phone_number)

        # Snapshot existing DB 'pending' user IDs before syncing so Telegram-side approvals/declines can be reconciled
        db_pending_ids = await self.request_repo.get_pending_user_ids(channel.id, link=link)

        # Query MTProto for all live pending join requests
        fetch_result = await self.client_manager.fetch_pending_join_requests(
            phone=normalized_phone,
            telegram_channel_id=channel.telegram_channel_id,
            access_hash=channel.access_hash,
            link=link,
        )

        synced_items: list[JoinRequestItem] = []
        live_pending_ids: set[int] = set()

        for req_data in fetch_result.get("requests", []):
            uid = int(req_data["telegram_user_id"])
            live_pending_ids.add(uid)
            saved = await self.request_repo.upsert_request(
                channel_id=channel.id,
                telegram_user_id=uid,
                first_name=req_data["first_name"],
                last_name=req_data["last_name"],
                username=req_data["username"],
                phone_number=req_data["phone_number"],
                bio=req_data["bio"],
                is_bot=req_data["is_bot"],
                is_premium=req_data["is_premium"],
                invite_link=req_data["invite_link"],
                status="pending",
                approved_by=req_data.get("approved_by"),
                requested_at=req_data["requested_at"],
            )
            try:
                from app.services.meta_capi.event_dispatcher import MetaCapiDispatcher

                await MetaCapiDispatcher(self.session).dispatch_join_request(saved)
            except Exception as capi_exc:
                logger.warning("Meta CAPI join request dispatch skipped/failed: %s", capi_exc)
            synced_items.append(_map_join_request_to_item(saved))

        # Query Telegram MTProto per invite link (since ChatInviteImporter does not carry .link)
        # so pending & approved importers are accurately attributed to their campaign link.
        crm_repo = CrmRepository(self.session)
        approved_ids: set[int] = set()
        try:
            links_to_sync: list[Optional[str]] = [link] if link else []
            if not links_to_sync:
                try:
                    inv_links = await self.client_manager.fetch_channel_invite_links(
                        phone=normalized_phone,
                        telegram_channel_id=channel.telegram_channel_id,
                        access_hash=channel.access_hash,
                        revoked=False,
                        limit=50,
                    )
                    links_to_sync = [
                        il["link"]
                        for il in inv_links
                        if il.get("link") and ((il.get("usage", 0) or 0) > 0 or (il.get("requested", 0) or 0) > 0)
                    ]
                except Exception:
                    links_to_sync = [None]
            if not links_to_sync:
                links_to_sync = [None]

            for target_link in links_to_sync:
                if target_link and not link:
                    try:
                        pend_link_res = await self.client_manager.fetch_pending_join_requests(
                            phone=normalized_phone,
                            telegram_channel_id=channel.telegram_channel_id,
                            access_hash=channel.access_hash,
                            limit=100,
                            link=target_link,
                        )
                        for p_data in pend_link_res.get("requests", []):
                            p_uid = int(p_data["telegram_user_id"])
                            live_pending_ids.add(p_uid)
                            await self.request_repo.upsert_request(
                                channel_id=channel.id,
                                telegram_user_id=p_uid,
                                first_name=p_data["first_name"],
                                last_name=p_data["last_name"],
                                username=p_data["username"],
                                phone_number=p_data["phone_number"],
                                bio=p_data["bio"],
                                is_bot=p_data["is_bot"],
                                is_premium=p_data["is_premium"],
                                invite_link=target_link,
                                status="pending",
                                approved_by=p_data.get("approved_by"),
                                requested_at=p_data["requested_at"],
                            )
                    except Exception as p_exc:
                        logger.warning("Pending per-link sync skipped (%s): %s", target_link, p_exc)

                try:
                    approved_res = await self.client_manager.fetch_approved_join_importers(
                        phone=normalized_phone,
                        telegram_channel_id=channel.telegram_channel_id,
                        access_hash=channel.access_hash,
                        limit=100,
                        link=target_link,
                    )
                    for app_data in approved_res.get("requests", []):
                        app_uid = int(app_data["telegram_user_id"])
                        approved_ids.add(app_uid)
                        await self.request_repo.upsert_request(
                            channel_id=channel.id,
                            telegram_user_id=app_uid,
                            first_name=app_data["first_name"],
                            last_name=app_data["last_name"],
                            username=app_data["username"],
                            phone_number=app_data["phone_number"],
                            bio=app_data["bio"],
                            is_bot=app_data["is_bot"],
                            is_premium=app_data["is_premium"],
                            invite_link=app_data.get("invite_link") or target_link,
                            status="approved",
                            approved_by=app_data.get("approved_by"),
                            requested_at=app_data["requested_at"],
                        )
                        tags = ["join_request", "member"]
                        eff_link = app_data.get("invite_link") or target_link
                        if eff_link:
                            tags.append("invite_link_lead")
                        await crm_repo.upsert_contact(
                            telegram_user_id=app_uid,
                            first_name=app_data["first_name"],
                            last_name=app_data["last_name"],
                            username=app_data["username"],
                            phone_number=app_data["phone_number"],
                            bio=app_data["bio"],
                            is_premium=app_data["is_premium"],
                            lifecycle_stage="member",
                            tags=tags,
                            first_source_link=eff_link,
                            associated_channel_id=channel.id,
                        )
                except Exception as a_exc:
                    logger.warning("Approved per-link sync skipped (%s): %s", target_link, a_exc)
        except Exception as e:
            logger.warning("Approved join importers sync error for channel %s: %s", channel.title, e)

        # Reconcile any stale DB 'pending' rows that were resolved directly in Telegram (accepted/declined)
        total_reported = int(fetch_result.get("total_count", 0) or 0)
        if len(fetch_result.get("requests", [])) >= total_reported:
            missing_pending_ids = [uid for uid in db_pending_ids if uid not in live_pending_ids]
            unknown_missing = [uid for uid in missing_pending_ids if uid not in approved_ids]

            if unknown_missing and hasattr(self.client_manager, "check_channel_participants"):
                try:
                    verified_members = await self.client_manager.check_channel_participants(
                        phone=normalized_phone,
                        telegram_channel_id=channel.telegram_channel_id,
                        user_ids=unknown_missing,
                        access_hash=channel.access_hash,
                    )
                    if isinstance(verified_members, set):
                        approved_ids.update(verified_members)
                except Exception as chk_exc:
                    logger.warning("Participant verification skipped for channel %s: %s", channel.id, chk_exc)

            if missing_pending_ids:
                newly_approved, newly_declined = await self.request_repo.reconcile_missing_pending(
                    channel_id=channel.id,
                    live_pending_user_ids=live_pending_ids,
                    approved_user_ids=approved_ids,
                    link=link,
                )
                for req in newly_approved:
                    tags = ["join_request", "member"]
                    if req.invite_link:
                        tags.append("invite_link_lead")
                    await crm_repo.upsert_contact(
                        telegram_user_id=req.telegram_user_id,
                        first_name=req.first_name,
                        last_name=req.last_name,
                        username=req.username,
                        phone_number=req.phone_number,
                        bio=req.bio,
                        is_premium=req.is_premium,
                        lifecycle_stage="member",
                        tags=tags,
                        first_source_link=req.invite_link,
                        associated_channel_id=channel.id,
                    )
                logger.info(
                    "Reconciled %d resolved pending requests on channel '%s' (%d approved, %d declined).",
                    len(newly_approved) + len(newly_declined),
                    channel.title,
                    len(newly_approved),
                    len(newly_declined),
                )

        _AUTO_SYNC_LAST_RUN[(channel.id, link or "*")] = time.monotonic()

        return JoinRequestSyncData(
            channel_id=channel.id,
            channel_title=channel.title,
            total_found=fetch_result["total_count"],
            synced_count=len(synced_items),
            requests=synced_items,
        )

    async def ensure_fresh_sync(self, channel_id: int, force: bool = False) -> None:
        """Run sync_join_requests at most once per AUTO_SYNC_COOLDOWN_SECONDS unless forced."""
        key = (channel_id, "*")
        async with _get_channel_sync_lock(channel_id):
            last = _AUTO_SYNC_LAST_RUN.get(key, 0.0)
            if not force and (time.monotonic() - last) < AUTO_SYNC_COOLDOWN_SECONDS:
                return
            try:
                channel = await self.channel_repo.get_by_id(channel_id)
                if channel and channel.can_invite_users:
                    await self.sync_join_requests(channel_id=channel_id)
            except Exception as exc:
                logger.warning("Live join request sync skipped/failed for channel %s: %s", channel_id, exc)
            finally:
                _AUTO_SYNC_LAST_RUN[key] = time.monotonic()

    async def list_join_requests(
        self,
        channel_id: int,
        status: Optional[str] = "pending",
        search: Optional[str] = None,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        live: bool = False,
        skip: int = 0,
        limit: int = 20,
        page: Optional[int] = None,
    ) -> JoinRequestListResponse:
        """List join requests for a channel with optional live sync, date filter, search, and pagination."""
        channel = await self.channel_repo.get_by_id(channel_id)
        if not channel:
            raise TelegramAppException(
                f"Channel with ID {channel_id} not found.",
                status_code=404,
                error_code="CHANNEL_NOT_FOUND",
            )

        if live or (start_date and end_date):
            await self.ensure_fresh_sync(channel_id=channel_id, force=False)

        start_utc, end_utc = parse_ist_date_range(start_date, end_date)
        items, total = await self.request_repo.list_requests(
            channel_id=channel_id,
            status=status,
            search=search,
            start_utc=start_utc,
            end_utc=end_utc,
            skip=skip,
            limit=limit,
        )

        effective_page = page if page is not None else ((skip // max(1, limit)) + 1)
        meta = build_pagination_meta(total=total, page=effective_page, page_size=limit)

        latest_events: dict[int, Any] = {}
        if items:
            from sqlalchemy import select
            from app.models.telegram_member_event import TelegramMemberEvent

            user_ids = [r.telegram_user_id for r in items]
            ev_stmt = (
                select(TelegramMemberEvent)
                .where(
                    TelegramMemberEvent.channel_id == channel_id,
                    TelegramMemberEvent.telegram_user_id.in_(user_ids),
                )
                .order_by(TelegramMemberEvent.event_timestamp.desc())
            )
            ev_rows = (await self.session.execute(ev_stmt)).scalars().all()
            for ev in ev_rows:
                if ev.telegram_user_id not in latest_events:
                    latest_events[ev.telegram_user_id] = ev

        return JoinRequestListResponse(
            total=meta.total,
            page=meta.page,
            page_size=meta.page_size,
            total_pages=meta.total_pages,
            has_next=meta.has_next,
            has_prev=meta.has_prev,
            skip=meta.skip,
            limit=meta.limit,
            items=[_map_join_request_to_item(req, latest_events.get(req.telegram_user_id)) for req in items],
        )

    async def get_summary(
        self,
        channel_id: int,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        live: bool = False,
    ) -> JoinRequestSummaryData:
        """Get aggregate metrics and request counts for a channel."""
        channel = await self.channel_repo.get_by_id(channel_id)
        if not channel:
            raise TelegramAppException(
                f"Channel with ID {channel_id} not found.",
                status_code=404,
                error_code="CHANNEL_NOT_FOUND",
            )

        if live or (start_date and end_date):
            await self.ensure_fresh_sync(channel_id=channel_id, force=False)

        start_utc, end_utc = parse_ist_date_range(start_date, end_date)
        counts = await self.request_repo.get_counts(channel_id, start_utc=start_utc, end_utc=end_utc)

        return JoinRequestSummaryData(
            channel_id=channel.id,
            channel_title=channel.title,
            pending_count=counts["total_pending"],
            approved_count=counts["total_approved"],
            declined_count=counts["total_declined"],
            total_count=counts["total"],
        )

    async def process_single_join_request(
        self,
        channel_id: int,
        telegram_user_id: int,
        approved: bool,
        phone_number: Optional[str] = None,
    ) -> JoinRequestActionResponse:
        """Approve or decline an individual join request."""
        channel = await self.channel_repo.get_by_id(channel_id)
        if not channel:
            raise TelegramAppException(
                f"Channel with ID {channel_id} not found.",
                status_code=404,
                error_code="CHANNEL_NOT_FOUND",
            )

        if not channel.can_invite_users:
            raise TelegramAppException(
                f"Account does not have permission to manage join requests on '{channel.title}' "
                "(requires 'Invite Users via Link' administrator right).",
                status_code=403,
                error_code="PERMISSION_DENIED",
            )

        normalized_phone, admin_telegram_id = await self._resolve_account_info(
            channel.account_id, phone_number
        )
        action_verb = "approved" if approved else "declined"

        # Execute MTProto action
        await self.client_manager.hide_chat_join_request(
            phone=normalized_phone,
            telegram_channel_id=channel.telegram_channel_id,
            telegram_user_id=telegram_user_id,
            approved=approved,
            access_hash=channel.access_hash,
        )

        # Update database record
        await self.request_repo.update_status(
            channel_id=channel.id,
            telegram_user_id=telegram_user_id,
            status=action_verb,
            approved_by=admin_telegram_id if approved else None,
        )

        # Record 'approved' membership event (distinct from actual 'joined')
        if approved:
            try:
                from datetime import datetime, timezone
                from app.services.member_event_service import MemberEventService

                now_utc = datetime.now(timezone.utc)
                ev_svc = MemberEventService(self.session)
                await ev_svc.record_event(
                    channel_id=channel.id,
                    telegram_chat_id=channel.telegram_channel_id,
                    telegram_user_id=telegram_user_id,
                    event_type="approved",
                    event_timestamp=now_utc,
                    idempotency_key=f"mtproto:{channel.telegram_channel_id}:{telegram_user_id}:approved:{int(now_utc.timestamp())}",
                    admin_id=admin_telegram_id,
                    source="telethon_mtproto",
                )
            except Exception as exc:
                logger.warning("Failed to record approved member event: %s", exc)

        # Immediately update CRM contact lifecycle stage
        try:
            crm_repo = CrmRepository(self.session)
            target_stage = "member" if approved else "lead"
            await crm_repo.update_contact_details(
                telegram_user_id=telegram_user_id,
                lifecycle_stage=target_stage,
            )
        except Exception as e:
            logger.info("CRM contact stage update note: %s", e)

        return JoinRequestActionResponse(
            channel_id=channel.id,
            telegram_user_id=telegram_user_id,
            action=action_verb,
            status=action_verb,
            success=True,
            message=f"Join request for user {telegram_user_id} successfully {action_verb}.",
        )

    async def process_batch_join_requests(
        self,
        channel_id: int,
        user_ids: list[int],
        action: str,
        phone_number: Optional[str] = None,
    ) -> BatchJoinRequestActionResponse:
        """Process batch of join requests (approve or decline)."""
        approved = (action.lower() == "approve")
        action_verb = "approved" if approved else "declined"

        channel = await self.channel_repo.get_by_id(channel_id)
        if not channel:
            raise TelegramAppException(
                f"Channel with ID {channel_id} not found.",
                status_code=404,
                error_code="CHANNEL_NOT_FOUND",
            )

        if not channel.can_invite_users:
            raise TelegramAppException(
                f"Account does not have permission to manage join requests on '{channel.title}'.",
                status_code=403,
                error_code="PERMISSION_DENIED",
            )

        normalized_phone, admin_telegram_id = await self._resolve_account_info(
            channel.account_id, phone_number
        )
        results: list[BatchJoinRequestItemResult] = []
        successful_user_ids: list[int] = []

        for user_id in user_ids:
            try:
                await self.client_manager.hide_chat_join_request(
                    phone=normalized_phone,
                    telegram_channel_id=channel.telegram_channel_id,
                    telegram_user_id=user_id,
                    approved=approved,
                    access_hash=channel.access_hash,
                )
                successful_user_ids.append(user_id)
                if approved:
                    try:
                        from datetime import datetime, timezone
                        from app.services.member_event_service import MemberEventService

                        now_utc = datetime.now(timezone.utc)
                        ev_svc = MemberEventService(self.session)
                        await ev_svc.record_event(
                            channel_id=channel.id,
                            telegram_chat_id=channel.telegram_channel_id,
                            telegram_user_id=user_id,
                            event_type="approved",
                            event_timestamp=now_utc,
                            idempotency_key=f"mtproto:{channel.telegram_channel_id}:{user_id}:approved:{int(now_utc.timestamp())}",
                            admin_id=admin_telegram_id,
                            source="telethon_mtproto",
                        )
                    except Exception as exc:
                        logger.warning("Failed to record batch approved member event: %s", exc)
                results.append(
                    BatchJoinRequestItemResult(
                        telegram_user_id=user_id,
                        success=True,
                        status=action_verb,
                        error=None,
                    )
                )
            except Exception as e:
                logger.warning("Batch %s failed for user %s: %s", action_verb, user_id, e)
                results.append(
                    BatchJoinRequestItemResult(
                        telegram_user_id=user_id,
                        success=False,
                        status="failed",
                        error=str(e),
                    )
                )

        if successful_user_ids:
            await self.request_repo.update_batch_status(
                channel_id=channel.id,
                telegram_user_ids=successful_user_ids,
                status=action_verb,
                approved_by=admin_telegram_id if approved else None,
            )
            # Immediately update CRM contact stages
            try:
                crm_repo = CrmRepository(self.session)
                target_stage = "member" if approved else "lead"
                for uid in successful_user_ids:
                    await crm_repo.update_contact_details(
                        telegram_user_id=uid,
                        lifecycle_stage=target_stage,
                    )
            except Exception as e:
                logger.info("Batch CRM contact update note: %s", e)

        return BatchJoinRequestActionResponse(
            channel_id=channel.id,
            action=action_verb,
            total_requested=len(user_ids),
            successful_count=len(successful_user_ids),
            failed_count=len(user_ids) - len(successful_user_ids),
            results=results,
        )

    async def process_all_join_requests(
        self,
        channel_id: int,
        approved: bool,
        link: Optional[str] = None,
        phone_number: Optional[str] = None,
    ) -> AllJoinRequestsActionResponse:
        """Approve or decline all pending join requests for a channel (or link) via MTProto."""
        channel = await self.channel_repo.get_by_id(channel_id)
        if not channel:
            raise TelegramAppException(
                f"Channel with ID {channel_id} not found.",
                status_code=404,
                error_code="CHANNEL_NOT_FOUND",
            )

        if not channel.can_invite_users:
            raise TelegramAppException(
                f"Account does not have permission to manage join requests on '{channel.title}'.",
                status_code=403,
                error_code="PERMISSION_DENIED",
            )

        normalized_phone, admin_telegram_id = await self._resolve_account_info(
            channel.account_id, phone_number
        )
        action_verb = "approved" if approved else "declined"

        # Execute MTProto bulk action
        await self.client_manager.hide_all_chat_join_requests(
            phone=normalized_phone,
            telegram_channel_id=channel.telegram_channel_id,
            approved=approved,
            link=link,
            access_hash=channel.access_hash,
        )

        # Update local database
        affected = await self.request_repo.update_all_pending_status(
            channel_id=channel.id,
            status=action_verb,
            link=link,
            approved_by=admin_telegram_id if approved else None,
        )

        # Trigger CRM sync for channel to update all stages
        try:
            from app.services.crm_service import CrmService
            crm_service = CrmService(self.session, self.client_manager)
            await crm_service.import_leads_from_requests(channel_id=channel.id)
        except Exception as e:
            logger.info("CRM bulk stage update note: %s", e)

        target_desc = f"with link '{link}'" if link else "in queue"
        return AllJoinRequestsActionResponse(
            channel_id=channel.id,
            action=action_verb,
            affected_count=affected,
            link_filter=link,
            message=f"Successfully {action_verb} all pending join requests {target_desc} ({affected} updated in database).",
        )


