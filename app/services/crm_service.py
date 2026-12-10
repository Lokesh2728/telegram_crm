"""Service for managing CRM Contacts, Lifecycle stages, and Direct Outreach (Phase 7)."""

from typing import Optional
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import TelegramAppException
from app.core.logging import get_logger
from app.managers.telegram_client_manager import TelegramClientManager, get_telegram_client_manager
from app.models.crm_contact import CrmContact
from app.models.crm_outreach_message import CrmOutreachMessage
from app.models.telegram_join_request import TelegramJoinRequest
from app.repositories.channel_repository import TelegramChannelRepository
from app.repositories.crm_repository import CrmRepository
from app.repositories.telegram_repository import TelegramRepository
from app.schemas.crm import (
    CrmContactItem,
    CrmContactListResponse,
    CrmContactUpdateRequest,
    CrmImportFromRequestsResponse,
    CrmOutreachHistoryResponse,
    CrmOutreachMessageItem,
)
from app.schemas.pagination import build_pagination_meta
from app.utils.date_utils import parse_ist_date_range
from app.utils.phone import normalize_phone_number

logger = get_logger(__name__)


def _map_contact_to_item(contact: CrmContact) -> CrmContactItem:
    """Helper to convert ORM model to Pydantic schema."""
    from datetime import timezone
    created = contact.created_at
    if created and created.tzinfo is None:
        created = created.replace(tzinfo=timezone.utc)
    last_contact = contact.last_contacted_at
    if last_contact and last_contact.tzinfo is None:
        last_contact = last_contact.replace(tzinfo=timezone.utc)

    return CrmContactItem(
        id=contact.id,
        telegram_user_id=contact.telegram_user_id,
        first_name=contact.first_name,
        last_name=contact.last_name,
        username=contact.username,
        phone_number=contact.phone_number,
        bio=contact.bio,
        is_premium=contact.is_premium,
        lifecycle_stage=contact.lifecycle_stage,
        tags=contact.tags or [],
        notes=contact.notes,
        first_source_link=contact.first_source_link,
        associated_channel_id=contact.associated_channel_id,
        last_contacted_at=last_contact,
        created_at=created,
    )


def _map_outreach_to_item(msg: CrmOutreachMessage) -> CrmOutreachMessageItem:
    """Helper to convert ORM model to Pydantic schema."""
    from datetime import timezone
    sent = msg.sent_at
    if sent and sent.tzinfo is None:
        sent = sent.replace(tzinfo=timezone.utc)

    return CrmOutreachMessageItem(
        id=msg.id,
        contact_id=msg.contact_id,
        telegram_user_id=msg.telegram_user_id,
        message_text=msg.message_text,
        status=msg.status,
        error_message=msg.error_message,
        sent_at=sent,
    )


class CrmService:
    """Orchestrates CRM contact lifecycle management and direct messaging outreach."""

    def __init__(
        self,
        db_session: AsyncSession,
        client_manager: Optional[TelegramClientManager] = None,
    ) -> None:
        self.session = db_session
        self.crm_repo = CrmRepository(db_session)
        self.channel_repo = TelegramChannelRepository(db_session)
        self.account_repo = TelegramRepository(db_session)
        self.client_manager = client_manager or get_telegram_client_manager()

    async def import_leads_from_requests(self, channel_id: int) -> CrmImportFromRequestsResponse:
        """Convert pending and approved join requesters into CRM contacts."""
        channel = await self.channel_repo.get_by_id(channel_id)
        if not channel:
            raise TelegramAppException(
                f"Channel with ID {channel_id} not found.",
                status_code=404,
                error_code="CHANNEL_NOT_FOUND",
            )

        stmt = select(TelegramJoinRequest).where(TelegramJoinRequest.channel_id == channel_id)
        result = await self.session.execute(stmt)
        requests = list(result.scalars().all())

        imported_count = 0
        for req in requests:
            stage = "member" if req.status == "approved" else "join_requested"
            tags = ["join_request"]
            if req.invite_link:
                tags.append("invite_link_lead")

            await self.crm_repo.upsert_contact(
                telegram_user_id=req.telegram_user_id,
                first_name=req.first_name,
                last_name=req.last_name,
                username=req.username,
                phone_number=req.phone_number,
                bio=req.bio,
                is_premium=req.is_premium,
                lifecycle_stage=stage,
                tags=tags,
                first_source_link=req.invite_link,
                associated_channel_id=channel.id,
            )
            imported_count += 1

        logger.info("Imported %d CRM contacts from channel %s", imported_count, channel.title)

        return CrmImportFromRequestsResponse(
            channel_id=channel.id,
            total_imported=imported_count,
        )

    async def list_contacts(
        self,
        lifecycle_stage: Optional[str] = None,
        search: Optional[str] = None,
        channel_id: Optional[int] = None,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        skip: int = 0,
        limit: int = 20,
        page: Optional[int] = None,
    ) -> CrmContactListResponse:
        """List contacts with search, channel, and IST date-range filtering."""
        start_utc, end_utc = parse_ist_date_range(start_date, end_date)
        items, total = await self.crm_repo.list_contacts(
            lifecycle_stage=lifecycle_stage,
            search=search,
            channel_id=channel_id,
            start_utc=start_utc,
            end_utc=end_utc,
            skip=skip,
            limit=limit,
        )
        effective_page = page if page is not None else ((skip // max(1, limit)) + 1)
        meta = build_pagination_meta(total=total, page=effective_page, page_size=limit)
        return CrmContactListResponse(
            total=meta.total,
            page=meta.page,
            page_size=meta.page_size,
            total_pages=meta.total_pages,
            has_next=meta.has_next,
            has_prev=meta.has_prev,
            skip=meta.skip,
            limit=meta.limit,
            items=[_map_contact_to_item(c) for c in items],
        )

    async def get_contact(self, telegram_user_id: int) -> CrmContactItem:
        """Fetch single contact by Telegram user ID."""
        contact = await self.crm_repo.get_by_telegram_user_id(telegram_user_id)
        if not contact:
            raise TelegramAppException(
                f"CRM Contact with Telegram User ID {telegram_user_id} not found.",
                status_code=404,
                error_code="CONTACT_NOT_FOUND",
            )
        return _map_contact_to_item(contact)

    async def update_contact(
        self,
        telegram_user_id: int,
        update_data: CrmContactUpdateRequest,
    ) -> CrmContactItem:
        """Update stage, tags, or notes for a contact."""
        updated = await self.crm_repo.update_contact_details(
            telegram_user_id=telegram_user_id,
            lifecycle_stage=update_data.lifecycle_stage,
            tags=update_data.tags,
            notes=update_data.notes,
        )
        if not updated:
            raise TelegramAppException(
                f"CRM Contact with Telegram User ID {telegram_user_id} not found.",
                status_code=404,
                error_code="CONTACT_NOT_FOUND",
            )
        return _map_contact_to_item(updated)

    async def send_outreach_message(
        self,
        telegram_user_id: int,
        message_text: str,
        phone_number: Optional[str] = None,
    ) -> CrmOutreachMessageItem:
        """Send a direct outreach message to a contact via MTProto and record in history."""
        contact = await self.crm_repo.get_by_telegram_user_id(telegram_user_id)
        if not contact:
            # Auto-create contact stub
            contact = await self.crm_repo.upsert_contact(
                telegram_user_id=telegram_user_id,
                first_name=f"User {telegram_user_id}",
                lifecycle_stage="lead",
            )

        # Resolve sender phone
        account_phone = phone_number
        sender_account_id: Optional[int] = None
        if not account_phone:
            active_account = await self.account_repo.get_primary_active_account()
            if active_account:
                account_phone = active_account.phone_number
                sender_account_id = active_account.id

        if not account_phone:
            raise TelegramAppException(
                "No authenticated account found to send outreach message from.",
                status_code=400,
                error_code="NOT_AUTHENTICATED",
            )

        normalized_phone = normalize_phone_number(account_phone)

        # Send MTProto DM
        try:
            await self.client_manager.send_direct_message(
                phone=normalized_phone,
                telegram_user_id=telegram_user_id,
                message=message_text,
            )
            outreach = await self.crm_repo.record_outreach(
                contact_id=contact.id,
                telegram_user_id=telegram_user_id,
                sent_by_account_id=sender_account_id,
                message_text=message_text,
                status="sent",
            )
            return _map_outreach_to_item(outreach)
        except Exception as e:
            await self.crm_repo.record_outreach(
                contact_id=contact.id,
                telegram_user_id=telegram_user_id,
                sent_by_account_id=sender_account_id,
                message_text=message_text,
                status="failed",
                error_message=str(e),
            )
            raise

    async def get_outreach_history(
        self, telegram_user_id: int
    ) -> CrmOutreachHistoryResponse:
        """Fetch all messages sent to a contact."""
        msgs = await self.crm_repo.list_outreach_messages(telegram_user_id)
        return CrmOutreachHistoryResponse(
            telegram_user_id=telegram_user_id,
            total_messages=len(msgs),
            messages=[_map_outreach_to_item(m) for m in msgs],
        )

