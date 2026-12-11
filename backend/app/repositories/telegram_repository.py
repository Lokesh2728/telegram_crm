"""Repository for TelegramAccount database operations."""

from datetime import datetime, timezone
from typing import Any, Optional
from sqlalchemy import select, update, delete
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.telegram_account import TelegramAccount
from app.core.logging import get_logger

logger = get_logger(__name__)


class TelegramRepository:
    """Handles CRUD operations for TelegramAccount entities."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_by_id(self, account_id: int) -> Optional[TelegramAccount]:
        """Fetch account by primary key ID."""
        stmt = select(TelegramAccount).where(TelegramAccount.id == account_id)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_phone(self, phone_number: str) -> Optional[TelegramAccount]:
        """Fetch account by normalized phone number."""
        stmt = select(TelegramAccount).where(TelegramAccount.phone_number == phone_number)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_telegram_user_id(self, telegram_user_id: int) -> Optional[TelegramAccount]:
        """Fetch account by Telegram MTProto user ID."""
        stmt = select(TelegramAccount).where(TelegramAccount.telegram_user_id == telegram_user_id)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_primary_active_account(self) -> Optional[TelegramAccount]:
        """Fetch the most recently active authenticated Telegram account."""
        stmt = (
            select(TelegramAccount)
            .where(TelegramAccount.is_active == True)
            .order_by(
                TelegramAccount.last_connected_at.is_(None),
                TelegramAccount.last_connected_at.desc(),
                TelegramAccount.updated_at.desc(),
            )
            .limit(1)
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_all(self, skip: int = 0, limit: int = 100) -> list[TelegramAccount]:
        """Fetch all accounts with pagination."""
        stmt = select(TelegramAccount).offset(skip).limit(limit)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def create_or_update(
        self,
        phone_number: str,
        telegram_user_id: Optional[int] = None,
        username: Optional[str] = None,
        first_name: Optional[str] = None,
        last_name: Optional[str] = None,
        session_name: Optional[str] = None,
        auth_status: Optional[str] = None,
        is_active: bool = True,
        mark_connected: bool = False,
    ) -> TelegramAccount:
        """Create new account or update existing account fields."""
        account = await self.get_by_phone(phone_number)
        now = datetime.now(timezone.utc)

        if account is None:
            account = TelegramAccount(
                phone_number=phone_number,
                telegram_user_id=telegram_user_id,
                username=username,
                first_name=first_name,
                last_name=last_name,
                session_name=session_name,
                auth_status=auth_status or "unauthenticated",
                is_active=is_active,
                last_connected_at=now if mark_connected else None,
            )
            self.session.add(account)
            await self.session.flush()
            logger.info("Created new TelegramAccount record for phone %s", phone_number[:4] + "****")
        else:
            if telegram_user_id is not None:
                account.telegram_user_id = telegram_user_id
            if username is not None:
                account.username = username
            if first_name is not None:
                account.first_name = first_name
            if last_name is not None:
                account.last_name = last_name
            if session_name is not None:
                account.session_name = session_name
            if auth_status is not None:
                account.auth_status = auth_status
            account.is_active = is_active
            if mark_connected:
                account.last_connected_at = now
            await self.session.flush()
            logger.info("Updated TelegramAccount record for phone %s", phone_number[:4] + "****")

        return account

    async def update_auth_status(
        self,
        phone_number: str,
        auth_status: str,
        mark_connected: bool = False,
    ) -> Optional[TelegramAccount]:
        """Update authentication status and optionally last connected timestamp."""
        account = await self.get_by_phone(phone_number)
        if not account:
            return None
        account.auth_status = auth_status
        if mark_connected:
            account.last_connected_at = datetime.now(timezone.utc)
        await self.session.flush()
        return account

    async def delete_by_phone(self, phone_number: str) -> bool:
        """Delete an account record by phone number."""
        stmt = delete(TelegramAccount).where(TelegramAccount.phone_number == phone_number)
        result = await self.session.execute(stmt)
        return (result.rowcount or 0) > 0

    async def delete_by_id(self, account_id: int) -> bool:
        """Delete an account record by primary key ID."""
        stmt = delete(TelegramAccount).where(TelegramAccount.id == account_id)
        result = await self.session.execute(stmt)
        return (result.rowcount or 0) > 0

    async def set_active_account(self, account_id: int) -> Optional[TelegramAccount]:
        """Set specified account as the single primary active account."""
        # Unset active on all accounts
        await self.session.execute(update(TelegramAccount).values(is_active=False))
        # Set target account as active
        account = await self.get_by_id(account_id)
        if account:
            account.is_active = True
            await self.session.flush()
        return account

