"""Repository for CrmContact and CrmOutreachMessage database operations (Phase 7)."""

from datetime import datetime, timezone
from typing import Any, Optional
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.crm_contact import CrmContact
from app.models.crm_outreach_message import CrmOutreachMessage
from app.core.logging import get_logger

logger = get_logger(__name__)


class CrmRepository:
    """Handles CRUD queries for CRM contacts and outreach history."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_by_telegram_user_id(self, telegram_user_id: int) -> Optional[CrmContact]:
        """Fetch contact by Telegram User ID."""
        stmt = select(CrmContact).where(CrmContact.telegram_user_id == telegram_user_id)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def upsert_contact(
        self,
        telegram_user_id: int,
        first_name: str,
        last_name: Optional[str] = None,
        username: Optional[str] = None,
        phone_number: Optional[str] = None,
        bio: Optional[str] = None,
        is_premium: bool = False,
        lifecycle_stage: str = "lead",
        tags: Optional[list[str]] = None,
        notes: Optional[str] = None,
        first_source_link: Optional[str] = None,
        associated_channel_id: Optional[int] = None,
    ) -> CrmContact:
        """Create or update a CRM contact record."""
        contact = await self.get_by_telegram_user_id(telegram_user_id)

        if contact is None:
            contact = CrmContact(
                telegram_user_id=telegram_user_id,
                first_name=first_name,
                last_name=last_name,
                username=username,
                phone_number=phone_number,
                bio=bio,
                is_premium=is_premium,
                lifecycle_stage=lifecycle_stage,
                tags=tags or [],
                notes=notes,
                first_source_link=first_source_link,
                associated_channel_id=associated_channel_id,
            )
            self.session.add(contact)
            await self.session.flush()
            await self.session.refresh(contact)
        else:
            contact.first_name = first_name
            if last_name is not None:
                contact.last_name = last_name
            if username is not None:
                contact.username = username
            if phone_number is not None:
                contact.phone_number = phone_number
            if bio is not None:
                contact.bio = bio
            contact.is_premium = is_premium
            # Progress lifecycle stage if appropriate (never demote a VIP)
            if lifecycle_stage:
                if contact.lifecycle_stage in ("lead", "join_requested") and lifecycle_stage in ("member", "vip"):
                    contact.lifecycle_stage = lifecycle_stage
                elif lifecycle_stage in ("churned", "banned", "vip"):
                    contact.lifecycle_stage = lifecycle_stage
                elif not contact.lifecycle_stage:
                    contact.lifecycle_stage = lifecycle_stage
            if tags is not None:
                # Merge existing and new tags
                existing_tags = set(contact.tags or [])
                existing_tags.update(tags)
                contact.tags = list(existing_tags)
            if notes is not None:
                contact.notes = notes
            if associated_channel_id is not None and not contact.associated_channel_id:
                contact.associated_channel_id = associated_channel_id
            if first_source_link is not None and not contact.first_source_link:
                contact.first_source_link = first_source_link

            await self.session.flush()
            await self.session.refresh(contact)

        return contact

    async def list_contacts(
        self,
        lifecycle_stage: Optional[str] = None,
        search: Optional[str] = None,
        channel_id: Optional[int] = None,
        start_utc: Optional[datetime] = None,
        end_utc: Optional[datetime] = None,
        skip: int = 0,
        limit: int = 50,
    ) -> tuple[list[CrmContact], int]:
        """List contacts with lifecycle, date filtering, search, and pagination."""
        base_query = select(CrmContact)

        if lifecycle_stage:
            base_query = base_query.where(CrmContact.lifecycle_stage == lifecycle_stage.lower())

        if channel_id is not None:
            base_query = base_query.where(CrmContact.associated_channel_id == channel_id)

        if start_utc is not None:
            base_query = base_query.where(CrmContact.created_at >= start_utc)
        if end_utc is not None:
            base_query = base_query.where(CrmContact.created_at <= end_utc)

        if search:
            search_pattern = f"%{search.strip()}%"
            base_query = base_query.where(
                or_(
                    CrmContact.first_name.ilike(search_pattern),
                    CrmContact.last_name.ilike(search_pattern),
                    CrmContact.username.ilike(search_pattern),
                )
            )

        count_stmt = select(func.count()).select_from(base_query.subquery())
        total_count = (await self.session.execute(count_stmt)).scalar() or 0

        items_stmt = (
            base_query.order_by(CrmContact.created_at.desc())
            .offset(skip)
            .limit(limit)
        )
        result = await self.session.execute(items_stmt)
        items = list(result.scalars().all())

        return items, total_count

    async def update_contact_details(
        self,
        telegram_user_id: int,
        lifecycle_stage: Optional[str] = None,
        tags: Optional[list[str]] = None,
        notes: Optional[str] = None,
    ) -> Optional[CrmContact]:
        """Update lifecycle stage, tags, and notes for a contact."""
        contact = await self.get_by_telegram_user_id(telegram_user_id)
        if contact:
            if lifecycle_stage is not None:
                contact.lifecycle_stage = lifecycle_stage
            if tags is not None:
                contact.tags = tags
            if notes is not None:
                contact.notes = notes
            await self.session.flush()
            await self.session.refresh(contact)
        return contact

    async def record_outreach(
        self,
        contact_id: int,
        telegram_user_id: int,
        message_text: str,
        sent_by_account_id: Optional[int] = None,
        status: str = "sent",
        error_message: Optional[str] = None,
    ) -> CrmOutreachMessage:
        """Record an outreach message sent to a contact."""
        msg = CrmOutreachMessage(
            contact_id=contact_id,
            telegram_user_id=telegram_user_id,
            sent_by_account_id=sent_by_account_id,
            message_text=message_text,
            status=status,
            error_message=error_message,
        )
        self.session.add(msg)

        # Update contact last_contacted_at if successful
        if status == "sent":
            contact = await self.session.get(CrmContact, contact_id)
            if contact:
                contact.last_contacted_at = datetime.now(timezone.utc)

        await self.session.flush()
        await self.session.refresh(msg)
        return msg

    async def list_outreach_messages(
        self, telegram_user_id: int
    ) -> list[CrmOutreachMessage]:
        """Get history of outreach messages for a specific user."""
        stmt = (
            select(CrmOutreachMessage)
            .where(CrmOutreachMessage.telegram_user_id == telegram_user_id)
            .order_by(CrmOutreachMessage.sent_at.desc())
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

