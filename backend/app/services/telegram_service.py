"""Telegram Service orchestrating client management and database persistence."""

from typing import Any, Optional
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.exceptions import (
    TelegramAccountNotFoundError,
    TelegramAlreadyAuthenticatedError,
    TelegramAppException,
    TelegramRateLimitExceededError,
)
from app.core.logging import get_logger
from app.managers.telegram_client_manager import TelegramClientManager, get_telegram_client_manager
from app.repositories.telegram_repository import TelegramRepository
from app.schemas.telegram import (
    TelegramAccountData,
    TelegramAccountListItem,
    TelegramDisconnectData,
    TelegramLoginData,
    TelegramStatusData,
)
from app.utils.phone import (
    mask_phone_number,
    normalize_phone_number,
    phone_to_session_identifier,
)
from app.utils.security import InMemoryRateLimiter

logger = get_logger(__name__)

# Global in-memory rate limiter for login requests
_login_rate_limiter = InMemoryRateLimiter(
    max_requests=get_settings().RATE_LIMIT_LOGIN_PER_MINUTE,
    window_seconds=60,
)


class TelegramService:
    """Service handling high-level Telegram authentication and session lifecycle."""

    def __init__(
        self,
        db_session: AsyncSession,
        client_manager: Optional[TelegramClientManager] = None,
        rate_limiter: Optional[InMemoryRateLimiter] = None,
    ) -> None:
        self.repository = TelegramRepository(db_session)
        self.client_manager = client_manager or get_telegram_client_manager()
        self.rate_limiter = rate_limiter or _login_rate_limiter

    async def start_login(self, phone_number: str) -> TelegramLoginData:
        """Start the MTProto login process by requesting an OTP code."""
        normalized_phone = normalize_phone_number(phone_number)

        # Rate limiting check
        self.rate_limiter.check_and_record(normalized_phone)

        # Send login code via Telethon (or restore existing authorized session)
        session_identifier = phone_to_session_identifier(normalized_phone)
        try:
            code_result = await self.client_manager.send_login_code(normalized_phone)
        except TelegramAlreadyAuthenticatedError:
            # Client session file is already authorized; sync info directly into database
            client = await self.client_manager.get_or_create_client(normalized_phone)
            me = await client.get_me() if client.is_connected() else None
            await self.repository.create_or_update(
                phone_number=normalized_phone,
                telegram_user_id=getattr(me, "id", None) if me else None,
                username=getattr(me, "username", None) if me else None,
                first_name=getattr(me, "first_name", None) if me else None,
                last_name=getattr(me, "last_name", None) if me else None,
                session_name=session_identifier,
                auth_status="authenticated",
                is_active=True,
                mark_connected=True,
            )
            return TelegramLoginData(
                verification_required=False,
                delivery_type="session_restored",
                phone_number=mask_phone_number(normalized_phone),
                timeout_seconds=0,
            )

        # Upsert account state in database as pending_otp
        await self.repository.create_or_update(
            phone_number=normalized_phone,
            session_name=session_identifier,
            auth_status="pending_otp",
            is_active=True,
        )

        return TelegramLoginData(
            verification_required=code_result.get("verification_required", True),
            delivery_type=code_result.get("delivery_type", "app"),
            phone_number=mask_phone_number(normalized_phone),
            timeout_seconds=code_result.get("timeout_seconds", 120),
        )

    async def verify_otp(self, phone_number: str, otp_code: str) -> TelegramAccountData:
        """Verify the OTP code received from Telegram."""
        normalized_phone = normalize_phone_number(phone_number)
        session_identifier = phone_to_session_identifier(normalized_phone)

        is_auth, user, status_flag = await self.client_manager.verify_otp(
            phone=normalized_phone,
            otp_code=otp_code,
        )

        if status_flag == "2FA_REQUIRED":
            # Update database status to pending_2fa
            await self.repository.update_auth_status(
                phone_number=normalized_phone,
                auth_status="pending_2fa",
            )
            return TelegramAccountData(
                telegram_user_id=None,
                first_name=None,
                username=None,
                phone_number=mask_phone_number(normalized_phone),
                auth_status="pending_2fa",
                is_connected=True,
                session_available=self.client_manager.session_file_exists(session_identifier),
                two_factor_required=True,
            )

        # Successful authorization
        user_id = getattr(user, "id", None)
        first_name = getattr(user, "first_name", None)
        last_name = getattr(user, "last_name", None)
        username = getattr(user, "username", None)

        await self.repository.create_or_update(
            phone_number=normalized_phone,
            telegram_user_id=user_id,
            username=username,
            first_name=first_name,
            last_name=last_name,
            session_name=session_identifier,
            auth_status="authenticated",
            is_active=True,
            mark_connected=True,
        )

        return TelegramAccountData(
            telegram_user_id=user_id,
            first_name=first_name,
            username=username,
            phone_number=mask_phone_number(normalized_phone),
            auth_status="authenticated",
            is_connected=True,
            session_available=True,
            two_factor_required=False,
        )

    async def verify_2fa(self, phone_number: str, password: str) -> TelegramAccountData:
        """Verify the two-factor authentication password."""
        normalized_phone = normalize_phone_number(phone_number)
        session_identifier = phone_to_session_identifier(normalized_phone)

        user = await self.client_manager.verify_2fa(
            phone=normalized_phone,
            password=password,
        )

        user_id = getattr(user, "id", None)
        first_name = getattr(user, "first_name", None)
        last_name = getattr(user, "last_name", None)
        username = getattr(user, "username", None)

        await self.repository.create_or_update(
            phone_number=normalized_phone,
            telegram_user_id=user_id,
            username=username,
            first_name=first_name,
            last_name=last_name,
            session_name=session_identifier,
            auth_status="authenticated",
            is_active=True,
            mark_connected=True,
        )

        return TelegramAccountData(
            telegram_user_id=user_id,
            first_name=first_name,
            username=username,
            phone_number=mask_phone_number(normalized_phone),
            auth_status="authenticated",
            is_connected=True,
            session_available=True,
            two_factor_required=False,
        )

    async def get_connection_status(self, phone_number: Optional[str] = None) -> TelegramStatusData:
        """Retrieve real-time connection and authentication status."""
        account = None
        target_phone = phone_number

        if target_phone:
            target_phone = normalize_phone_number(target_phone)
            account = await self.repository.get_by_phone(target_phone)
        else:
            account = await self.repository.get_primary_active_account()
            if account:
                target_phone = account.phone_number

        session_name = account.session_name if account else (
            phone_to_session_identifier(target_phone) if target_phone else None
        )

        client_status = await self.client_manager.get_client_status(
            phone=target_phone,
            session_name=session_name,
        )

        # Merge database record if client status lacks details
        user_id = client_status.get("telegram_user_id") or (account.telegram_user_id if account else None)
        first_name = client_status.get("first_name") or (account.first_name if account else None)
        username = client_status.get("username") or (account.username if account else None)
        raw_phone = client_status.get("phone_number") or target_phone

        if client_status.get("is_authenticated"):
            auth_status = "authenticated"
            if account:
                await self.repository.update_auth_status(account.phone_number, "authenticated", mark_connected=True)
        else:
            auth_status = account.auth_status if account else "unauthenticated"
            if auth_status == "authenticated":
                auth_status = "unauthenticated"
                if account:
                    await self.repository.update_auth_status(account.phone_number, "unauthenticated")

        return TelegramStatusData(
            is_connected=client_status.get("is_connected", False),
            is_authenticated=client_status.get("is_authenticated", False),
            session_available=client_status.get("session_exists", False),
            telegram_user_id=user_id,
            first_name=first_name,
            username=username,
            phone_number=mask_phone_number(raw_phone) if raw_phone else None,
            auth_status=auth_status,
            last_connected_at=account.last_connected_at if account else None,
        )

    async def disconnect(
        self,
        phone_number: Optional[str] = None,
        delete_session: bool = False,
    ) -> TelegramDisconnectData:
        """Disconnect Telegram MTProto client and optionally delete stored session."""
        account = None
        target_phone = phone_number

        if target_phone:
            target_phone = normalize_phone_number(target_phone)
            account = await self.repository.get_by_phone(target_phone)
        else:
            account = await self.repository.get_primary_active_account()
            if account:
                target_phone = account.phone_number

        if not target_phone and not account:
            raise TelegramAccountNotFoundError("No active or connected Telegram account found to disconnect.")

        # Disconnect client through manager
        await self.client_manager.disconnect_client(
            phone=target_phone,
            delete_session=delete_session,
        )

        if delete_session:
            # If session deleted, mark account as logged out and inactive
            if account:
                await self.repository.create_or_update(
                    phone_number=target_phone,
                    auth_status="logged_out",
                    is_active=False,
                )
        else:
            # Ordinary disconnect keeps session file intact
            if account:
                await self.repository.update_auth_status(
                    phone_number=target_phone,
                    auth_status="disconnected",
                )

        return TelegramDisconnectData(
            disconnected=True,
            session_deleted=delete_session,
            phone_number=mask_phone_number(target_phone),
        )

    async def list_accounts(self) -> list[TelegramAccountListItem]:
        """List all registered Telegram accounts."""
        accounts = await self.repository.get_all(limit=100)
        return [
            TelegramAccountListItem(
                id=acc.id,
                telegram_user_id=acc.telegram_user_id,
                phone_number=acc.phone_number,
                username=acc.username,
                first_name=acc.first_name,
                last_name=acc.last_name,
                auth_status=acc.auth_status,
                is_active=acc.is_active,
                last_connected_at=acc.last_connected_at,
                created_at=acc.created_at,
            )
            for acc in accounts
        ]

    async def activate_account(self, account_id: int) -> TelegramStatusData:
        """Switch active account to the specified account ID and initialize connection."""
        account = await self.repository.set_active_account(account_id)
        if not account:
            raise TelegramAccountNotFoundError(f"Telegram account with ID {account_id} not found.")

        # Re-initialize or verify client connection for this account
        if account.session_name:
            try:
                client = await self.client_manager.get_or_create_client(
                    phone=account.phone_number,
                    session_name=account.session_name,
                )
                if await client.is_user_authorized():
                    await self.repository.update_auth_status(
                        phone_number=account.phone_number,
                        auth_status="authenticated",
                        mark_connected=True,
                    )
            except Exception as e:
                logger.warning("Error auto-authorizing switched account ID %s: %s", account_id, e)

        return await self.get_connection_status(phone_number=account.phone_number)

    async def delete_account(self, account_id: int) -> bool:
        """Permanently delete account record and its associated MTProto session file."""
        account = await self.repository.get_by_id(account_id)
        if not account:
            raise TelegramAccountNotFoundError(f"Telegram account with ID {account_id} not found.")

        try:
            await self.client_manager.disconnect_client(
                phone=account.phone_number,
                delete_session=True,
            )
        except Exception as e:
            logger.warning("Warning during client disconnect on delete account %s: %s", account_id, e)

        return await self.repository.delete_by_id(account_id)
