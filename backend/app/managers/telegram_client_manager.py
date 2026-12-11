"""Centralized Telegram client and MTProto session manager using Telethon."""

import asyncio
import os
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Optional

from telethon import TelegramClient
from telethon.errors import (
    ApiIdInvalidError,
    AuthKeyUnregisteredError,
    FloodWaitError,
    PasswordHashInvalidError,
    PhoneCodeExpiredError,
    PhoneCodeInvalidError,
    PhoneNumberInvalidError,
    PhoneNumberUnoccupiedError,
    SessionPasswordNeededError,
    UserDeactivatedError,
)
from telethon.tl.types import Channel, Chat, User
from telethon.tl.types.auth import SentCodeTypeApp, SentCodeTypeCall, SentCodeTypeSms

from app.core.config import Settings, get_settings
from app.core.exceptions import (
    TelegramAlreadyAuthenticatedError,
    TelegramAppException,
    TelegramClientUnavailableError,
    TelegramConfigurationError,
    TelegramFloodWaitError,
    TelegramInvalidPasswordError,
    TelegramInvalidPhoneError,
    TelegramOTPExpiredError,
    TelegramOTPInvalidError,
    TelegramSessionExpiredError,
    TelegramTwoFactorRequiredError,
)
from app.core.logging import get_logger
from app.utils.phone import normalize_phone_number, phone_to_session_identifier

logger = get_logger(__name__)


@dataclass
class PendingLoginState:
    """Tracks in-flight authentication state between send-code and OTP/2FA verification."""

    phone_number: str
    phone_code_hash: str
    session_name: str
    created_at: float
    timeout: int = 120
    delivery_type: str = "app"
    two_factor_pending: bool = False

    def is_expired(self, max_age_seconds: int = 600) -> bool:
        """Check if OTP pending state has timed out (default 10 minutes)."""
        return (time.time() - self.created_at) > max_age_seconds


class TelegramClientManager:
    """Manages Telethon MTProto clients, lifecycle, and session persistence."""

    def __init__(self, settings: Optional[Settings] = None) -> None:
        self.settings = settings or get_settings()
        self._clients: dict[str, TelegramClient] = {}
        self._locks: dict[str, asyncio.Lock] = {}
        self._pending_logins: dict[str, PendingLoginState] = {}
        self._global_lock = asyncio.Lock()

    def _get_phone_lock(self, phone: str) -> asyncio.Lock:
        """Get or create an asyncio.Lock for a specific phone number."""
        if phone not in self._locks:
            self._locks[phone] = asyncio.Lock()
        return self._locks[phone]

    def _validate_credentials(self) -> None:
        """Ensure Telegram API ID and Hash are configured."""
        if not self.settings.TELEGRAM_API_ID or not self.settings.TELEGRAM_API_HASH:
            raise TelegramConfigurationError(
                "TELEGRAM_API_ID and TELEGRAM_API_HASH must be configured in environment variables."
            )

    async def _resolve_channel_input_peer(
        self,
        client: TelegramClient,
        telegram_channel_id: int,
        access_hash: Optional[int] = None,
    ) -> Any:
        """Resolve an InputPeerChannel from channel ID and optional access_hash."""
        from telethon.tl.types import InputPeerChannel

        clean_channel_id = int(telegram_channel_id)
        if str(clean_channel_id).startswith("-100"):
            clean_channel_id = int(str(clean_channel_id)[4:])
        elif clean_channel_id < 0:
            clean_channel_id = abs(clean_channel_id)

        if access_hash:
            return InputPeerChannel(clean_channel_id, int(access_hash))

        raw_peer = await client.get_input_entity(clean_channel_id)
        return utils.get_input_peer(raw_peer)

    def get_session_file_path(self, session_name: str) -> Path:
        """Get the absolute filesystem path for a session identifier."""
        session_dir = self.settings.get_session_dir_path()
        return session_dir / session_name

    def session_file_exists(self, session_name: str) -> bool:
        """Check if a Telethon SQLite session file exists on disk."""
        session_dir = self.settings.get_session_dir_path()
        # Telethon appends .session to the file name
        session_file = session_dir / f"{session_name}.session"
        return session_file.exists() and session_file.stat().st_size > 0

    async def get_or_create_client(
        self,
        phone: str,
        session_name: Optional[str] = None,
    ) -> TelegramClient:
        """Retrieve existing connected client or instantiate and connect a new one."""
        self._validate_credentials()
        normalized_phone = normalize_phone_number(phone)

        # Fast path if client already exists and is connected
        if normalized_phone in self._clients:
            client = self._clients[normalized_phone]
            if client.is_connected():
                return client

        # Synchronize connection attempts so concurrent requests don't lock the SQLite session file
        async with self._get_phone_lock(normalized_phone):
            if normalized_phone in self._clients:
                client = self._clients[normalized_phone]
                if client.is_connected():
                    return client
                try:
                    await client.connect()
                    return client
                except Exception as e:
                    logger.warning("Failed to reconnect existing client for %s: %s", normalized_phone, e)

            # Derive session name if not provided
            name = session_name or phone_to_session_identifier(normalized_phone)
            session_file_path = str(self.get_session_file_path(name))

            client = TelegramClient(
                session=session_file_path,
                api_id=self.settings.TELEGRAM_API_ID,
                api_hash=self.settings.TELEGRAM_API_HASH,
                device_model=f"{self.settings.APP_NAME} Server",
                system_version="Production Backend",
                app_version="1.0.0",
            )

            try:
                await client.connect()
                # Optimize SQLite session for concurrency on Windows
                if hasattr(client.session, "_conn") and client.session._conn:
                    try:
                        cursor = client.session._conn.cursor()
                        cursor.execute("PRAGMA journal_mode=WAL;")
                        cursor.execute("PRAGMA busy_timeout=15000;")
                        cursor.close()
                    except Exception:
                        pass
            except FloodWaitError as e:
                raise TelegramFloodWaitError(seconds=e.seconds)
            except ApiIdInvalidError:
                raise TelegramConfigurationError("Invalid TELEGRAM_API_ID or TELEGRAM_API_HASH provided.")
            except Exception as e:
                logger.error("Failed to connect Telegram MTProto client: %s", e)
                raise TelegramClientUnavailableError(f"Cannot reach Telegram servers: {str(e)}")

            self._clients[normalized_phone] = client
            return client

    async def send_login_code(self, phone: str) -> dict[str, Any]:
        """Initiate MTProto login flow by requesting an OTP code from Telegram."""
        normalized_phone = normalize_phone_number(phone)
        lock = self._get_phone_lock(normalized_phone)

        async with lock:
            client = await self.get_or_create_client(normalized_phone)

            # Check if client is already authorized
            try:
                if await client.is_user_authorized():
                    me = await client.get_me()
                    raise TelegramAlreadyAuthenticatedError(
                        f"Account is already logged in as {getattr(me, 'first_name', 'User')}."
                    )
            except (AuthKeyUnregisteredError, UserDeactivatedError):
                # Stale session, proceed with fresh login
                logger.info("Stale session detected during code request for %s, proceeding with login", normalized_phone)

            try:
                sent_code = await client.send_code_request(normalized_phone)
            except PhoneNumberInvalidError:
                raise TelegramInvalidPhoneError(f"Phone number '{normalized_phone}' is not valid for Telegram.")
            except FloodWaitError as e:
                raise TelegramFloodWaitError(seconds=e.seconds)
            except ApiIdInvalidError:
                raise TelegramConfigurationError("Invalid Telegram API credentials.")
            except Exception as e:
                logger.error("Telegram send_code_request error for %s: %s", normalized_phone, e)
                raise TelegramClientUnavailableError(f"Failed to request Telegram login code: {str(e)}")

            delivery_type = "app"
            if isinstance(sent_code.type, SentCodeTypeSms):
                delivery_type = "sms"
            elif isinstance(sent_code.type, SentCodeTypeCall):
                delivery_type = "call"
            elif isinstance(sent_code.type, SentCodeTypeApp):
                delivery_type = "app"

            session_name = phone_to_session_identifier(normalized_phone)
            self._pending_logins[normalized_phone] = PendingLoginState(
                phone_number=normalized_phone,
                phone_code_hash=sent_code.phone_code_hash,
                session_name=session_name,
                created_at=time.time(),
                timeout=getattr(sent_code, "timeout", 120) or 120,
                delivery_type=delivery_type,
            )

            logger.info("Sent login code to %s via %s", normalized_phone[:4] + "****", delivery_type)
            return {
                "verification_required": True,
                "delivery_type": delivery_type,
                "timeout_seconds": getattr(sent_code, "timeout", 120) or 120,
            }

    async def verify_otp(
        self,
        phone: str,
        otp_code: str,
    ) -> tuple[bool, Optional[User], Optional[str]]:
        """Verify the OTP code received from Telegram.
        
        Returns:
            tuple: (is_authenticated: bool, user: Optional[User], status_message: Optional[str])
        """
        normalized_phone = normalize_phone_number(phone)
        lock = self._get_phone_lock(normalized_phone)

        async with lock:
            pending = self._pending_logins.get(normalized_phone)
            if not pending:
                raise TelegramAppException(
                    "No pending login request found for this phone number. Please call /login first.",
                    status_code=400,
                    error_code="NO_PENDING_LOGIN",
                )

            if pending.is_expired():
                del self._pending_logins[normalized_phone]
                raise TelegramOTPExpiredError("Verification code request has expired. Please request a new code.")

            client = await self.get_or_create_client(normalized_phone, session_name=pending.session_name)

            try:
                user = await client.sign_in(
                    phone=normalized_phone,
                    code=otp_code.strip(),
                    phone_code_hash=pending.phone_code_hash,
                )
                # Successful login without 2FA
                del self._pending_logins[normalized_phone]
                logger.info("OTP verification successful for %s", normalized_phone[:4] + "****")
                return True, user, "AUTHENTICATED"

            except SessionPasswordNeededError:
                # 2FA password is required
                pending.two_factor_pending = True
                logger.info("2FA required for %s", normalized_phone[:4] + "****")
                return False, None, "2FA_REQUIRED"

            except PhoneCodeInvalidError:
                raise TelegramOTPInvalidError("The verification code entered is incorrect.")
            except PhoneCodeExpiredError:
                if normalized_phone in self._pending_logins:
                    del self._pending_logins[normalized_phone]
                raise TelegramOTPExpiredError("The verification code has expired. Please request a new code.")
            except FloodWaitError as e:
                raise TelegramFloodWaitError(seconds=e.seconds)
            except (PhoneNumberUnoccupiedError, Exception) as e:
                logger.error("Unexpected error during OTP sign-in for %s: %s", normalized_phone, e)
                raise TelegramAppException(f"Sign-in failed: {str(e)}", status_code=400)

    async def verify_2fa(
        self,
        phone: str,
        password: str,
    ) -> User:
        """Verify the two-factor authentication password.
        
        Returns:
            User: Authenticated Telethon User entity.
        """
        normalized_phone = normalize_phone_number(phone)
        lock = self._get_phone_lock(normalized_phone)

        async with lock:
            client = await self.get_or_create_client(normalized_phone)

            try:
                user = await client.sign_in(password=password)
                # Clear pending state on success
                if normalized_phone in self._pending_logins:
                    del self._pending_logins[normalized_phone]
                logger.info("2FA password verification successful for %s", normalized_phone[:4] + "****")
                return user
            except PasswordHashInvalidError:
                raise TelegramInvalidPasswordError("Incorrect two-factor authentication password.")
            except FloodWaitError as e:
                raise TelegramFloodWaitError(seconds=e.seconds)
            except Exception as e:
                logger.error("Unexpected error during 2FA verification for %s: %s", normalized_phone, e)
                raise TelegramAppException(f"2FA verification failed: {str(e)}", status_code=400)

    async def get_client_status(
        self,
        phone: Optional[str] = None,
        session_name: Optional[str] = None,
    ) -> dict[str, Any]:
        """Check connection and authentication status for a phone number or active session."""
        normalized_phone = normalize_phone_number(phone) if phone else None
        
        # If no phone and no session specified, no account is active
        if not normalized_phone and not session_name:
            return {
                "is_connected": False,
                "is_authenticated": False,
                "session_exists": False,
                "telegram_user_id": None,
                "first_name": None,
                "username": None,
                "phone_number": None,
            }

        s_name = session_name or (phone_to_session_identifier(normalized_phone) if normalized_phone else "")
        session_exists = self.session_file_exists(s_name)

        if not session_exists and normalized_phone not in self._clients:
            return {
                "is_connected": False,
                "is_authenticated": False,
                "session_exists": False,
                "telegram_user_id": None,
                "first_name": None,
                "username": None,
                "phone_number": normalized_phone,
            }

        try:
            target_phone = normalized_phone or "unknown"
            client = await self.get_or_create_client(target_phone, session_name=s_name)
            is_connected = client.is_connected()
            is_auth = await client.is_user_authorized() if is_connected else False

            user_id = None
            first_name = None
            username = None

            if is_auth:
                me = await client.get_me()
                if me:
                    user_id = me.id
                    first_name = getattr(me, "first_name", None)
                    username = getattr(me, "username", None)
                    if not normalized_phone and getattr(me, "phone", None):
                        normalized_phone = normalize_phone_number(me.phone)

            return {
                "is_connected": is_connected,
                "is_authenticated": is_auth,
                "session_exists": session_exists,
                "telegram_user_id": user_id,
                "first_name": first_name,
                "username": username,
                "phone_number": normalized_phone,
            }
        except (AuthKeyUnregisteredError, UserDeactivatedError):
            logger.warning("Session for %s was revoked or deactivated", normalized_phone)
            return {
                "is_connected": True,
                "is_authenticated": False,
                "session_exists": session_exists,
                "telegram_user_id": None,
                "first_name": None,
                "username": None,
                "phone_number": normalized_phone,
                "error": "Session revoked or expired",
            }
        except Exception as e:
            logger.error("Error retrieving client status for %s: %s", normalized_phone, e)
            return {
                "is_connected": False,
                "is_authenticated": False,
                "session_exists": session_exists,
                "telegram_user_id": None,
                "first_name": None,
                "username": None,
                "phone_number": normalized_phone,
                "error": str(e),
            }

    async def discover_dialogs(
        self,
        phone: str,
        admin_only: bool = True,
    ) -> list[dict[str, Any]]:
        """Scan and discover accessible channels and groups for an authenticated account.
        
        Args:
            phone: Normalized phone number.
            admin_only: If True (default), filters and returns only channels/groups
                       where the user is creator or administrator.
        """
        normalized_phone = normalize_phone_number(phone)
        client = await self.get_or_create_client(normalized_phone)

        if not await client.is_user_authorized():
            raise TelegramSessionExpiredError("Telegram session is not authorized. Please log in first.")

        discovered: list[dict[str, Any]] = []

        try:
            async for dialog in client.iter_dialogs():
                entity = dialog.entity

                # Only process channels and groups
                if not isinstance(entity, (Channel, Chat)):
                    continue

                # Inspect administrator permissions
                is_creator = bool(getattr(entity, "creator", False))
                admin_rights = getattr(entity, "admin_rights", None)

                # Skip chats where the user is only a regular member by default
                if admin_only and not is_creator and admin_rights is None:
                    continue

                # Determine channel type
                if isinstance(entity, Channel):
                    if getattr(entity, "broadcast", False):
                        channel_type = "broadcast"
                    elif getattr(entity, "megagroup", False):
                        channel_type = "supergroup"
                    else:
                        channel_type = "broadcast"
                elif isinstance(entity, Chat):
                    channel_type = "group"
                else:
                    continue

                if is_creator:
                    role = "creator"
                    can_invite_users = True
                    can_change_info = True
                    can_post_messages = True
                    can_edit_messages = True
                    can_delete_messages = True
                    can_restrict_members = True
                    can_promote_members = True
                    can_manage_topics = True
                elif admin_rights is not None:
                    role = "administrator"
                    can_invite_users = bool(getattr(admin_rights, "invite_users", False))
                    can_change_info = bool(getattr(admin_rights, "change_info", False))
                    can_post_messages = bool(getattr(admin_rights, "post_messages", False))
                    can_edit_messages = bool(getattr(admin_rights, "edit_messages", False))
                    can_delete_messages = bool(getattr(admin_rights, "delete_messages", False))
                    can_restrict_members = bool(getattr(admin_rights, "ban_users", False))
                    can_promote_members = bool(getattr(admin_rights, "add_admins", False))
                    can_manage_topics = bool(getattr(admin_rights, "manage_topics", False))
                else:
                    role = "member"
                    can_invite_users = False
                    can_change_info = False
                    can_post_messages = False
                    can_edit_messages = False
                    can_delete_messages = False
                    can_restrict_members = False
                    can_promote_members = False
                    can_manage_topics = False

                member_count = getattr(entity, "participants_count", None)

                discovered.append({
                    "telegram_channel_id": entity.id,
                    "access_hash": getattr(entity, "access_hash", None),
                    "title": dialog.name or getattr(entity, "title", "Untitled"),
                    "username": getattr(entity, "username", None),
                    "channel_type": channel_type,
                    "role": role,
                    "is_creator": is_creator,
                    "can_invite_users": can_invite_users,
                    "can_change_info": can_change_info,
                    "can_post_messages": can_post_messages,
                    "can_edit_messages": can_edit_messages,
                    "can_delete_messages": can_delete_messages,
                    "can_restrict_members": can_restrict_members,
                    "can_promote_members": can_promote_members,
                    "can_manage_topics": can_manage_topics,
                    "member_count": member_count,
                })

            return discovered
        except FloodWaitError as e:
            raise TelegramFloodWaitError(seconds=e.seconds)
        except Exception as e:
            logger.error("Error discovering channels for %s: %s", normalized_phone, e)
            raise TelegramClientUnavailableError(f"Failed to discover Telegram channels: {str(e)}")

    async def fetch_chat_invite_importers(
        self,
        phone: str,
        telegram_channel_id: int,
        access_hash: Optional[int] = None,
        limit: int = 100,
        link: Optional[str] = None,
        requested: bool = True,
        start_utc: Optional[datetime] = None,
        end_utc: Optional[datetime] = None,
        max_pages: int = 10,
        fetch_all: bool = False,
    ) -> dict[str, Any]:
        """Fetch chat invite importers (pending when requested=True, approved/joined when requested=False)
        with cursor pagination and optional UTC date bounds.
        """
        from datetime import timedelta, timezone as dt_timezone

        normalized_phone = normalize_phone_number(phone)
        client = await self.get_or_create_client(normalized_phone)

        if not await client.is_user_authorized():
            raise TelegramSessionExpiredError("Telegram session is not authorized. Please log in first.")

        from telethon.tl.functions.messages import GetChatInviteImportersRequest
        from telethon.tl.types import InputChannel, InputUser, InputUserEmpty

        try:
            clean_channel_id = telegram_channel_id
            if str(clean_channel_id).startswith("-100"):
                clean_channel_id = int(str(clean_channel_id)[4:])
            elif clean_channel_id < 0:
                clean_channel_id = abs(clean_channel_id)

            if access_hash:
                input_peer = InputChannel(clean_channel_id, access_hash)
            else:
                input_peer = await client.get_input_entity(clean_channel_id)

            requests_data: list[dict[str, Any]] = []
            seen_users: set[int] = set()
            total_count = 0
            page_size = min(100, max(1, limit))
            # Page 1 must start with offset_date=None and InputUserEmpty(); filter upper/lower bounds in loop
            offset_date: Optional[datetime] = None
            offset_user: Any = InputUserEmpty()

            for _ in range(max_pages):
                result = await client(
                    GetChatInviteImportersRequest(
                        peer=input_peer,
                        offset_date=offset_date,
                        offset_user=offset_user,
                        limit=page_size,
                        requested=requested,
                        link=link,
                    )
                )

                if total_count == 0:
                    total_count = getattr(result, "count", 0) or 0

                importers = list(getattr(result, "importers", []) or [])
                if not importers:
                    break

                users_map = {u.id: u for u in getattr(result, "users", [])}
                reached_older_than_start = False

                for importer in importers:
                    imp_dt = importer.date
                    if imp_dt and imp_dt.tzinfo is None:
                        imp_dt = imp_dt.replace(tzinfo=dt_timezone.utc)

                    if start_utc is not None and imp_dt and imp_dt < start_utc:
                        reached_older_than_start = True
                        continue
                    if end_utc is not None and imp_dt and imp_dt > end_utc:
                        continue
                    if importer.user_id in seen_users:
                        continue

                    seen_users.add(importer.user_id)
                    user = users_map.get(importer.user_id)
                    first_name = getattr(user, "first_name", "Unknown") if user else "Unknown"
                    last_name = getattr(user, "last_name", None) if user else None
                    username = getattr(user, "username", None) if user else None
                    phone_num = getattr(user, "phone", None) if user else None
                    is_bot = bool(getattr(user, "bot", False)) if user else False
                    is_premium = bool(getattr(user, "premium", False)) if user else False

                    requests_data.append({
                        "telegram_user_id": importer.user_id,
                        "first_name": first_name or "Unknown",
                        "last_name": last_name,
                        "username": username,
                        "phone_number": phone_num,
                        "bio": getattr(importer, "about", None),
                        "is_bot": is_bot,
                        "is_premium": is_premium,
                        "invite_link": getattr(importer, "link", None) or link,
                        "requested_at": importer.date,
                        "approved_by": getattr(importer, "approved_by", None),
                    })

                if reached_older_than_start or len(importers) < page_size:
                    break
                # Without date filtering or fetch_all, stop after single page limit
                if not fetch_all and start_utc is None and end_utc is None and len(requests_data) >= limit:
                    break

                last_imp = importers[-1]
                last_user = users_map.get(last_imp.user_id)
                offset_date = last_imp.date
                if last_user and getattr(last_user, "access_hash", None) is not None:
                    offset_user = InputUser(last_user.id, last_user.access_hash)
                else:
                    offset_user = await client.get_input_entity(last_imp.user_id)

            return {
                "total_count": total_count or len(requests_data),
                "requests": requests_data,
            }

        except FloodWaitError as e:
            raise TelegramFloodWaitError(seconds=e.seconds)
        except Exception as e:
            logger.error("Error fetching importers (requested=%s) for channel %s: %s", requested, telegram_channel_id, e)
            raise TelegramClientUnavailableError(f"Failed to fetch invite importers: {str(e)}")

    async def fetch_link_funnel_metrics(
        self,
        phone: str,
        telegram_channel_id: int,
        access_hash: Optional[int] = None,
        invite_link: Optional[str] = None,
        start_utc: Optional[datetime] = None,
        end_utc: Optional[datetime] = None,
    ) -> tuple[int, int, int]:
        """Fetch live (total_requests, approved_count, pending_count) from Telegram MTProto
        for a specific invite link (or channel) bounded by optional UTC dates.
        """
        pend_res: dict[str, Any] = {"total_count": 0, "requests": []}
        app_res: dict[str, Any] = {"total_count": 0, "requests": []}
        max_pages = 10 if (start_utc or end_utc) else 1

        try:
            pend_res = await self.fetch_chat_invite_importers(
                phone=phone,
                telegram_channel_id=telegram_channel_id,
                access_hash=access_hash,
                limit=100,
                link=invite_link,
                requested=True,
                start_utc=start_utc,
                end_utc=end_utc,
                max_pages=max_pages,
            )
        except Exception as exc:
            logger.warning("Pending importers fetch skipped for channel %s (link=%s): %s", telegram_channel_id, invite_link, exc)

        try:
            app_res = await self.fetch_chat_invite_importers(
                phone=phone,
                telegram_channel_id=telegram_channel_id,
                access_hash=access_hash,
                limit=100,
                link=invite_link,
                requested=False,
                start_utc=start_utc,
                end_utc=end_utc,
                max_pages=max_pages,
            )
        except Exception as exc:
            # If link=None failed (e.g. primary invite hash expired), try aggregating active exported links
            if not invite_link:
                try:
                    inv_links = await self.fetch_channel_invite_links(
                        phone=phone,
                        telegram_channel_id=telegram_channel_id,
                        access_hash=access_hash,
                        revoked=False,
                        limit=25,
                    )
                    agg_requests: list[dict[str, Any]] = []
                    agg_total = 0
                    seen_uid: set[int] = set()
                    for il in inv_links:
                        l_url = il.get("link")
                        if not l_url or ((il.get("usage", 0) or 0) == 0 and (il.get("requested", 0) or 0) == 0):
                            continue
                        try:
                            sub_app = await self.fetch_chat_invite_importers(
                                phone=phone,
                                telegram_channel_id=telegram_channel_id,
                                access_hash=access_hash,
                                limit=100,
                                link=l_url,
                                requested=False,
                                start_utc=start_utc,
                                end_utc=end_utc,
                                max_pages=max_pages,
                            )
                            agg_total += sub_app["total_count"]
                            for r in sub_app["requests"]:
                                if r["telegram_user_id"] not in seen_uid:
                                    seen_uid.add(r["telegram_user_id"])
                                    agg_requests.append(r)
                        except Exception:
                            continue
                    app_res = {"total_count": agg_total, "requests": agg_requests}
                except Exception:
                    logger.warning("Approved importers fetch skipped for channel %s: %s", telegram_channel_id, exc)
            else:
                logger.warning("Approved importers fetch skipped for channel %s (link=%s): %s", telegram_channel_id, invite_link, exc)

        if start_utc is not None or end_utc is not None:
            pending_count = len(pend_res["requests"])
            approved_count = len(app_res["requests"])
        else:
            pending_count = pend_res["total_count"]
            approved_count = app_res["total_count"]

        return pending_count + approved_count, approved_count, pending_count

    async def fetch_pending_join_requests(
        self,
        phone: str,
        telegram_channel_id: int,
        access_hash: Optional[int] = None,
        limit: int = 100,
        link: Optional[str] = None,
        max_pages: int = 20,
        fetch_all: bool = True,
    ) -> dict[str, Any]:
        """Fetch pending join requests for a channel from Telegram MTProto (paginated)."""
        return await self.fetch_chat_invite_importers(
            phone=phone,
            telegram_channel_id=telegram_channel_id,
            access_hash=access_hash,
            limit=limit,
            link=link,
            requested=True,
            max_pages=max_pages,
            fetch_all=fetch_all,
        )

    async def check_channel_participants(
        self,
        phone: str,
        telegram_channel_id: int,
        user_ids: list[int],
        access_hash: Optional[int] = None,
        max_checks: int = 60,
    ) -> set[int]:
        """Verify which user_ids are currently active participants of a channel via GetParticipantRequest."""
        if not user_ids:
            return set()

        normalized_phone = normalize_phone_number(phone)
        client = await self.get_or_create_client(normalized_phone)
        if not await client.is_user_authorized():
            return set()

        from telethon.errors import UserNotParticipantError
        from telethon.tl.functions.channels import GetParticipantRequest
        from telethon.tl.types import InputChannel

        clean_channel_id = telegram_channel_id
        if str(clean_channel_id).startswith("-100"):
            clean_channel_id = int(str(clean_channel_id)[4:])
        elif clean_channel_id < 0:
            clean_channel_id = abs(clean_channel_id)

        try:
            input_peer = (
                InputChannel(clean_channel_id, access_hash)
                if access_hash
                else await client.get_input_entity(clean_channel_id)
            )
        except Exception as exc:
            logger.warning("Could not resolve channel peer for participant check (%s): %s", telegram_channel_id, exc)
            return set()

        members_found: set[int] = set()
        for uid in user_ids[:max_checks]:
            try:
                await client(GetParticipantRequest(channel=input_peer, participant=uid))
                members_found.add(uid)
            except UserNotParticipantError:
                continue
            except FloodWaitError as fw:
                logger.warning("FloodWait (%ss) during participant check; returning partial matches", fw.seconds)
                break
            except Exception:
                continue

        return members_found

    async def fetch_approved_join_importers(
        self,
        phone: str,
        telegram_channel_id: int,
        access_hash: Optional[int] = None,
        limit: int = 100,
        link: Optional[str] = None,
    ) -> dict[str, Any]:
        """Fetch approved join request members and invite link joiners from Telegram MTProto."""
        return await self.fetch_chat_invite_importers(
            phone=phone,
            telegram_channel_id=telegram_channel_id,
            access_hash=access_hash,
            limit=limit,
            link=link,
            requested=False,
        )

    async def fetch_channel_invite_links(
        self,
        phone: str,
        telegram_channel_id: int,
        access_hash: Optional[int] = None,
        revoked: bool = False,
        limit: int = 50,
    ) -> list[dict[str, Any]]:
        """Fetch exported chat invite links for a channel from Telegram MTProto."""
        normalized_phone = normalize_phone_number(phone)
        client = await self.get_or_create_client(normalized_phone)

        if not await client.is_user_authorized():
            raise TelegramSessionExpiredError("Telegram session is not authorized. Please log in first.")

        from telethon.tl.functions.messages import GetExportedChatInvitesRequest
        from telethon.tl.types import InputChannel

        try:
            clean_channel_id = telegram_channel_id
            if str(clean_channel_id).startswith("-100"):
                clean_channel_id = int(str(clean_channel_id)[4:])
            elif clean_channel_id < 0:
                clean_channel_id = abs(clean_channel_id)

            if access_hash:
                input_peer = InputChannel(clean_channel_id, access_hash)
            else:
                input_peer = await client.get_input_entity(clean_channel_id)

            me = await client.get_me()

            result = await client(
                GetExportedChatInvitesRequest(
                    peer=input_peer,
                    admin_id=me,
                    revoked=revoked,
                    limit=limit,
                )
            )

            links_data: list[dict[str, Any]] = []
            for inv in getattr(result, "invites", []):
                links_data.append({
                    "link": getattr(inv, "link", ""),
                    "title": getattr(inv, "title", None),
                    "usage": getattr(inv, "usage", 0) or 0,
                    "requested": getattr(inv, "requested", 0) or 0,
                    "request_needed": bool(getattr(inv, "request_needed", False)),
                    "revoked": bool(getattr(inv, "revoked", False)),
                    "permanent": bool(getattr(inv, "permanent", False)),
                    "created_at": getattr(inv, "date", None),
                    "expire_date": getattr(inv, "expire_date", None),
                })

            return links_data
        except FloodWaitError as e:
            raise TelegramFloodWaitError(seconds=e.seconds)
        except Exception as e:
            logger.error("Error fetching invite links for channel %s: %s", telegram_channel_id, e)
            return []

    async def create_chat_invite_link(
        self,
        phone: str,
        telegram_channel_id: int,
        access_hash: Optional[int] = None,
        title: Optional[str] = None,
        request_needed: bool = True,
        expire_date: Optional[Any] = None,
        usage_limit: Optional[int] = None,
    ) -> dict[str, Any]:
        """Create a new tracked invite link for a channel via Telegram MTProto."""
        normalized_phone = normalize_phone_number(phone)
        client = await self.get_or_create_client(normalized_phone)

        if not await client.is_user_authorized():
            raise TelegramSessionExpiredError("Telegram session is not authorized. Please log in first.")

        from telethon.tl.functions.messages import ExportChatInviteRequest
        from telethon.tl.types import InputChannel

        try:
            clean_channel_id = telegram_channel_id
            if str(clean_channel_id).startswith("-100"):
                clean_channel_id = int(str(clean_channel_id)[4:])
            elif clean_channel_id < 0:
                clean_channel_id = abs(clean_channel_id)

            if access_hash:
                input_peer = InputChannel(clean_channel_id, access_hash)
            else:
                input_peer = await client.get_input_entity(clean_channel_id)

            inv = await client(
                ExportChatInviteRequest(
                    peer=input_peer,
                    title=title,
                    request_needed=request_needed,
                    expire_date=expire_date,
                    usage_limit=usage_limit,
                )
            )

            return {
                "link": getattr(inv, "link", ""),
                "title": getattr(inv, "title", title),
                "usage": getattr(inv, "usage", 0) or 0,
                "requested": getattr(inv, "requested", 0) or 0,
                "request_needed": bool(getattr(inv, "request_needed", request_needed)),
                "revoked": False,
                "permanent": bool(getattr(inv, "permanent", False)),
                "created_at": getattr(inv, "date", None),
                "expire_date": getattr(inv, "expire_date", None),
            }
        except FloodWaitError as e:
            raise TelegramFloodWaitError(seconds=e.seconds)
        except Exception as e:
            logger.error("Error creating invite link for channel %s: %s", telegram_channel_id, e)
            raise TelegramClientUnavailableError(f"Failed to create invite link: {str(e)}")

    async def hide_chat_join_request(
        self,
        phone: str,
        telegram_channel_id: int,
        telegram_user_id: int,
        approved: bool,
        access_hash: Optional[int] = None,
    ) -> bool:
        """Approve or decline an individual pending join request via MTProto.
        
        Args:
            phone: Normalized phone number.
            telegram_channel_id: Telegram channel/supergroup ID.
            telegram_user_id: Telegram User ID of the requester.
            approved: True to approve and let user into the chat, False to decline.
            access_hash: Optional access hash for the channel.
        """
        normalized_phone = normalize_phone_number(phone)
        client = await self.get_or_create_client(normalized_phone)

        if not await client.is_user_authorized():
            raise TelegramSessionExpiredError("Telegram session is not authorized. Please log in first.")

        from telethon import utils
        from telethon.tl.functions.messages import (
            GetChatInviteImportersRequest,
            HideChatJoinRequestRequest,
        )
        from telethon.tl.types import InputPeerChannel, InputUserEmpty
        from telethon.errors.rpcerrorlist import (
            HideRequesterMissingError,
            UserAlreadyParticipantError,
        )

        try:
            # Strip -100 prefix if present
            clean_channel_id = telegram_channel_id
            if str(clean_channel_id).startswith("-100"):
                clean_channel_id = int(str(clean_channel_id)[4:])
            elif clean_channel_id < 0:
                clean_channel_id = abs(clean_channel_id)

            if access_hash:
                input_peer = InputPeerChannel(clean_channel_id, access_hash)
            else:
                raw_peer = await client.get_input_entity(clean_channel_id)
                input_peer = utils.get_input_peer(raw_peer)

            # Resolve user input entity
            try:
                raw_user = await client.get_input_entity(telegram_user_id)
                input_user = utils.get_input_user(raw_user)
            except Exception:
                # Refresh cache by querying pending importers so Telethon stores user entities
                await client(
                    GetChatInviteImportersRequest(
                        peer=input_peer,
                        offset_date=None,
                        offset_user=InputUserEmpty(),
                        limit=100,
                        requested=True,
                    )
                )
                raw_user = await client.get_input_entity(telegram_user_id)
                input_user = utils.get_input_user(raw_user)

            await client(
                HideChatJoinRequestRequest(
                    peer=input_peer,
                    user_id=input_user,
                    approved=approved,
                )
            )
            logger.info(
                "%s join request for user %s on channel %s",
                "Approved" if approved else "Declined",
                telegram_user_id,
                telegram_channel_id,
            )
            return True

        except (HideRequesterMissingError, UserAlreadyParticipantError) as e:
            logger.warning(
                "Join request for user %s on channel %s was already resolved: %s",
                telegram_user_id,
                telegram_channel_id,
                e,
            )
            return True
        except FloodWaitError as e:
            raise TelegramFloodWaitError(seconds=e.seconds)
        except Exception as e:
            logger.error(
                "Error resolving join request for user %s on channel %s: %s",
                telegram_user_id,
                telegram_channel_id,
                e,
            )
            raise TelegramClientUnavailableError(f"Failed to process join request: {str(e)}")

    async def hide_all_chat_join_requests(
        self,
        phone: str,
        telegram_channel_id: int,
        approved: bool,
        link: Optional[str] = None,
        access_hash: Optional[int] = None,
    ) -> bool:
        """Approve or decline ALL pending join requests for a channel (or matching link) via MTProto.
        
        Args:
            phone: Normalized phone number.
            telegram_channel_id: Telegram channel/supergroup ID.
            approved: True to approve all, False to decline all.
            link: Optional specific invite link to filter by.
            access_hash: Optional access hash for the channel.
        """
        normalized_phone = normalize_phone_number(phone)
        client = await self.get_or_create_client(normalized_phone)

        if not await client.is_user_authorized():
            raise TelegramSessionExpiredError("Telegram session is not authorized. Please log in first.")

        from telethon import utils
        from telethon.tl.functions.messages import HideAllChatJoinRequestsRequest
        from telethon.tl.types import InputPeerChannel

        try:
            # Strip -100 prefix if present
            clean_channel_id = telegram_channel_id
            if str(clean_channel_id).startswith("-100"):
                clean_channel_id = int(str(clean_channel_id)[4:])
            elif clean_channel_id < 0:
                clean_channel_id = abs(clean_channel_id)

            if access_hash:
                input_peer = InputPeerChannel(clean_channel_id, access_hash)
            else:
                raw_peer = await client.get_input_entity(clean_channel_id)
                input_peer = utils.get_input_peer(raw_peer)

            await client(
                HideAllChatJoinRequestsRequest(
                    peer=input_peer,
                    approved=approved,
                    link=link,
                )
            )
            logger.info(
                "%s all pending join requests for channel %s (link=%s)",
                "Approved" if approved else "Declined",
                telegram_channel_id,
                link,
            )
            return True

        except FloodWaitError as e:
            raise TelegramFloodWaitError(seconds=e.seconds)
        except Exception as e:
            logger.error(
                "Error processing hide-all join requests for channel %s: %s",
                telegram_channel_id,
                e,
            )
            raise TelegramClientUnavailableError(f"Failed to process all join requests: {str(e)}")

    async def fetch_channel_posts(
        self,
        phone: str,
        telegram_channel_id: int,
        limit: int = 50,
        access_hash: Optional[int] = None,
        offset_id: int = 0,
        start_utc: Optional[datetime] = None,
        end_utc: Optional[datetime] = None,
    ) -> list[dict[str, Any]]:
        """Fetch messages/posts from a channel via MTProto, optionally bounded by UTC date range."""
        from datetime import timedelta, timezone as dt_timezone

        normalized_phone = normalize_phone_number(phone)
        client = await self.get_or_create_client(normalized_phone)

        if not await client.is_user_authorized():
            raise TelegramSessionExpiredError("Telegram session is not authorized. Please log in first.")

        from telethon import utils
        from telethon.tl.types import InputPeerChannel

        try:
            clean_channel_id = telegram_channel_id
            if str(clean_channel_id).startswith("-100"):
                clean_channel_id = int(str(clean_channel_id)[4:])
            elif clean_channel_id < 0:
                clean_channel_id = abs(clean_channel_id)

            if access_hash:
                input_peer = InputPeerChannel(clean_channel_id, access_hash)
            else:
                raw_peer = await client.get_input_entity(clean_channel_id)
                input_peer = utils.get_input_peer(raw_peer)

            posts_data: list[dict[str, Any]] = []
            iter_kwargs: dict[str, Any] = {"limit": limit, "offset_id": offset_id}
            if end_utc is not None:
                iter_kwargs["offset_date"] = end_utc + timedelta(seconds=1)

            async for msg in client.iter_messages(input_peer, **iter_kwargs):
                msg_dt = msg.date
                if msg_dt:
                    if msg_dt.tzinfo is None:
                        msg_dt = msg_dt.replace(tzinfo=dt_timezone.utc)
                    if end_utc is not None and msg_dt > end_utc:
                        continue
                    if start_utc is not None and msg_dt < start_utc:
                        break
                message_text = msg.message or msg.raw_text or None
                media_type: Optional[str] = None
                media_mime_type: Optional[str] = None
                media_file_size: Optional[int] = None

                if getattr(msg, "photo", None):
                    media_type = "photo"
                elif getattr(msg, "video", None):
                    media_type = "video"
                    media_mime_type = getattr(msg.file, "mime_type", None)
                    media_file_size = getattr(msg.file, "size", None)
                elif getattr(msg, "audio", None):
                    media_type = "audio"
                    media_mime_type = getattr(msg.file, "mime_type", None)
                    media_file_size = getattr(msg.file, "size", None)
                elif getattr(msg, "voice", None):
                    media_type = "voice"
                    media_mime_type = getattr(msg.file, "mime_type", None)
                    media_file_size = getattr(msg.file, "size", None)
                elif getattr(msg, "document", None):
                    media_type = "document"
                    media_mime_type = getattr(msg.file, "mime_type", None)
                    media_file_size = getattr(msg.file, "size", None)
                elif getattr(msg, "poll", None):
                    media_type = "poll"
                elif getattr(msg, "web_preview", None):
                    media_type = "web_page"

                # Reactions
                reactions_count = 0
                reactions_breakdown: Optional[dict[str, int]] = None
                if getattr(msg, "reactions", None) and getattr(msg.reactions, "results", None):
                    breakdown: dict[str, int] = {}
                    for r in msg.reactions.results:
                        emoji = getattr(r.reaction, "emoticon", "reaction")
                        breakdown[emoji] = r.count
                        reactions_count += r.count
                    reactions_breakdown = breakdown

                replies_count = getattr(msg.replies, "replies", 0) if getattr(msg, "replies", None) else 0

                posts_data.append({
                    "telegram_message_id": msg.id,
                    "message_text": message_text,
                    "media_type": media_type,
                    "media_mime_type": media_mime_type,
                    "media_file_size": media_file_size,
                    "views_count": getattr(msg, "views", 0) or 0,
                    "forwards_count": getattr(msg, "forwards", 0) or 0,
                    "replies_count": replies_count,
                    "reactions_count": reactions_count,
                    "reactions_breakdown": reactions_breakdown,
                    "post_author": getattr(msg, "post_author", None),
                    "is_pinned": bool(getattr(msg, "pinned", False)),
                    "edit_date": getattr(msg, "edit_date", None),
                    "posted_at": msg.date,
                })

            return posts_data

        except FloodWaitError as e:
            raise TelegramFloodWaitError(seconds=e.seconds)
        except Exception as e:
            logger.error("Error fetching posts for channel %s: %s", telegram_channel_id, e)
            raise TelegramClientUnavailableError(f"Failed to fetch posts: {str(e)}")

    async def send_direct_message(
        self,
        phone: str,
        telegram_user_id: int,
        message: str,
    ) -> dict[str, Any]:
        """Send a direct outreach message to a user via MTProto.
        
        Args:
            phone: Normalized phone number.
            telegram_user_id: Recipient user ID.
            message: Message text to deliver.
        """
        normalized_phone = normalize_phone_number(phone)
        client = await self.get_or_create_client(normalized_phone)

        if not await client.is_user_authorized():
            raise TelegramSessionExpiredError("Telegram session is not authorized. Please log in first.")

        from telethon import utils
        from telethon.errors.rpcerrorlist import UserPrivacyRestrictedError

        try:
            user_peer = await client.get_input_entity(telegram_user_id)
            input_user = utils.get_input_user(user_peer)

            sent_msg = await client.send_message(input_user, message)
            logger.info("Sent direct outreach message to user %s", telegram_user_id)
            return {
                "message_id": getattr(sent_msg, "id", None),
                "date": getattr(sent_msg, "date", None),
                "status": "sent",
            }
        except FloodWaitError as e:
            raise TelegramFloodWaitError(seconds=e.seconds)
        except UserPrivacyRestrictedError:
            raise TelegramAppException(
                f"Cannot send direct message to user {telegram_user_id}: User's privacy settings restrict DMs.",
                status_code=403,
                error_code="USER_PRIVACY_RESTRICTED",
            )
        except Exception as e:
            logger.error("Failed to send direct message to user %s: %s", telegram_user_id, e)
            raise TelegramClientUnavailableError(f"Failed to send direct message: {str(e)}")

    async def disconnect_client(
        self,
        phone: str,
        delete_session: bool = False,
    ) -> bool:
        """Disconnect client safely. Only delete session file if delete_session=True."""
        normalized_phone = normalize_phone_number(phone)
        lock = self._get_phone_lock(normalized_phone)

        async with lock:
            client = self._clients.pop(normalized_phone, None)
            if client and client.is_connected():
                try:
                    await client.disconnect()
                    logger.info("Disconnected Telethon client for %s", normalized_phone[:4] + "****")
                except Exception as e:
                    logger.warning("Error disconnecting Telethon client: %s", e)

            # Clear pending state
            self._pending_logins.pop(normalized_phone, None)

            if delete_session:
                session_name = phone_to_session_identifier(normalized_phone)
                session_dir = self.settings.get_session_dir_path()
                file_path = session_dir / f"{session_name}.session"
                journal_path = session_dir / f"{session_name}.session-journal"
                try:
                    if file_path.exists():
                        file_path.unlink()
                        logger.info("Deleted session file %s", file_path.name)
                    if journal_path.exists():
                        journal_path.unlink()
                except OSError as e:
                    logger.error("Failed to delete session file for %s: %s", normalized_phone, e)

            return True

    async def get_channel_leave_events(
        self,
        phone: str,
        telegram_channel_id: int,
        access_hash: Optional[int] = None,
        limit: int = 500,
    ) -> list[dict[str, Any]]:
        """Fetch users who left or were removed from the channel via Telegram Admin Event Log."""
        from telethon.tl.functions.channels import GetAdminLogRequest
        from telethon.tl.types import (
            ChannelAdminLogEventsFilter,
            ChannelAdminLogEventActionParticipantLeave,
            ChannelAdminLogEventActionParticipantToggleBan,
        )

        normalized_phone = normalize_phone_number(phone)
        client = await self.get_or_create_client(normalized_phone)
        input_peer = await self._resolve_channel_input_peer(client, telegram_channel_id, access_hash)

        try:
            res = await client(
                GetAdminLogRequest(
                    channel=input_peer,
                    q="",
                    max_id=0,
                    min_id=0,
                    limit=limit,
                    events_filter=ChannelAdminLogEventsFilter(leave=True, ban=True, kick=True, unban=True),
                )
            )
            # Map users provided by Telegram in AdminLogResults
            users_map = {u.id: u for u in getattr(res, "users", [])}

            events = []
            for ev in getattr(res, "events", []):
                act = getattr(ev, "action", None)
                date_str = ev.date.isoformat() if hasattr(ev.date, "isoformat") else str(ev.date)

                if isinstance(act, ChannelAdminLogEventActionParticipantToggleBan):
                    # Admin kicked or banned member
                    admin_id = getattr(ev, "user_id", 0)
                    new_p = getattr(act, "new_participant", None)
                    prev_p = getattr(act, "prev_participant", None)
                    target_p = new_p or prev_p

                    target_user_id = 0
                    if target_p:
                        peer = getattr(target_p, "peer", None)
                        target_user_id = getattr(peer, "user_id", getattr(target_p, "user_id", 0))

                    target_user = users_map.get(target_user_id)
                    admin_user = users_map.get(admin_id)

                    banned_rights = getattr(new_p, "banned_rights", None)
                    is_kicked = getattr(banned_rights, "view_messages", False) if banned_rights else True

                    events.append({
                        "user_id": target_user_id,
                        "first_name": getattr(target_user, "first_name", None),
                        "last_name": getattr(target_user, "last_name", None),
                        "username": getattr(target_user, "username", None),
                        "phone_number": getattr(target_user, "phone", None),
                        "is_premium": bool(getattr(target_user, "premium", False)),
                        "admin_id": admin_id,
                        "admin_name": getattr(admin_user, "first_name", None),
                        "admin_username": getattr(admin_user, "username", None),
                        "date": date_str,
                        "action": "banned" if is_kicked else "kicked",
                        "removal_type": "admin_removal",
                    })
                elif isinstance(act, ChannelAdminLogEventActionParticipantLeave):
                    # Voluntary departure initiated by user
                    uid = getattr(ev, "user_id", 0)
                    target_user = users_map.get(uid)

                    events.append({
                        "user_id": uid,
                        "first_name": getattr(target_user, "first_name", None),
                        "last_name": getattr(target_user, "last_name", None),
                        "username": getattr(target_user, "username", None),
                        "phone_number": getattr(target_user, "phone", None),
                        "is_premium": bool(getattr(target_user, "premium", False)),
                        "admin_id": None,
                        "admin_name": None,
                        "admin_username": None,
                        "date": date_str,
                        "action": "left",
                        "removal_type": "voluntary_leave",
                    })
            return events
        except Exception as e:
            logger.warning("Could not fetch admin log leaves for channel %s: %s", telegram_channel_id, e)
            return []

    async def get_full_channel_metrics(
        self,
        phone: str,
        telegram_channel_id: int,
        access_hash: Optional[int] = None,
    ) -> dict[str, Any]:
        """Fetch real-time participants count and admin metrics from Telegram."""
        from telethon.tl.functions.channels import GetFullChannelRequest

        normalized_phone = normalize_phone_number(phone)
        client = await self.get_or_create_client(normalized_phone)
        input_peer = await self._resolve_channel_input_peer(client, telegram_channel_id, access_hash)

        try:
            full = await client(GetFullChannelRequest(channel=input_peer))
            full_chat = getattr(full, "full_chat", None)
            if not full_chat:
                return {}
            return {
                "member_count": getattr(full_chat, "participants_count", None),
                "admins_count": getattr(full_chat, "admins_count", None),
                "kicked_count": getattr(full_chat, "kicked_count", None),
                "banned_count": getattr(full_chat, "banned_count", None),
            }
        except Exception as e:
            logger.warning("Could not fetch full channel metrics for %s: %s", telegram_channel_id, e)
            return {}

    async def get_broadcast_stats_and_members(
        self,
        phone: str,
        telegram_channel_id: int,
        access_hash: Optional[int] = None,
    ) -> dict[str, Any]:
        """Fetch Broadcast Stats (handling StatsMigrateError & StatsGraphAsync) and latest 200 members."""
        import json as _json
        from datetime import datetime, timezone
        from telethon import errors as _tg_errors, types as _tg_types
        from telethon.tl.functions.stats import GetBroadcastStatsRequest, LoadAsyncGraphRequest

        normalized_phone = normalize_phone_number(phone)
        client = await self.get_or_create_client(normalized_phone)
        input_peer = await self._resolve_channel_input_peer(client, telegram_channel_id, access_hash)

        result: dict[str, Any] = {
            "overview": {},
            "daily_stats": [],
            "recent_members": [],
        }

        # 1. Broadcast Stats (with DC migration + async graph loading, matching test3.py)
        sender = None
        try:
            req = GetBroadcastStatsRequest(channel=input_peer, dark=False)
            try:
                stats = await client(req)
            except _tg_errors.StatsMigrateError as e:
                sender = await client._borrow_exported_sender(e.dc)
                stats = await sender.send(req)

            views_avg = getattr(getattr(stats, "views_per_post", None), "current", None)
            shares_avg = getattr(getattr(stats, "shares_per_post", None), "current", None)
            notif_part = getattr(getattr(stats, "enabled_notifications", None), "part", None)
            notif_total = getattr(getattr(stats, "enabled_notifications", None), "total", None)
            notif_pct = round((notif_part / notif_total) * 100, 2) if notif_part is not None and notif_total else None

            result["overview"] = {
                "views_per_post": views_avg,
                "shares_per_post": shares_avg,
                "notifications_enabled_pct": notif_pct,
            }

            async def _load_graph(graph_obj: Any) -> dict[str, Any]:
                if isinstance(graph_obj, _tg_types.StatsGraphAsync):
                    async_req = LoadAsyncGraphRequest(token=graph_obj.token)
                    graph_obj = await (sender.send(async_req) if sender else client(async_req))
                if isinstance(graph_obj, _tg_types.StatsGraph):
                    raw = getattr(getattr(graph_obj, "json", None), "data", None)
                    return _json.loads(raw) if raw else {}
                return {}

            daily_map: dict[str, dict[str, Any]] = {}

            # Growth graph -> total_followers per day
            growth = await _load_graph(getattr(stats, "growth_graph", None))
            cols = growth.get("columns") or []
            if len(cols) >= 2 and cols[0][0] == "x":
                dates = cols[0][1:]
                vals = cols[1][1:]
                for ts_ms, val in zip(dates, vals):
                    d_str = datetime.fromtimestamp(ts_ms / 1000, tz=timezone.utc).strftime("%Y-%m-%d")
                    daily_map.setdefault(d_str, {"date_utc": d_str, "joined": 0, "left": 0, "total_followers": None})
                    daily_map[d_str]["total_followers"] = int(val) if val is not None else None

            # Followers graph -> joined & left per day
            followers_g = await _load_graph(getattr(stats, "followers_graph", None))
            f_cols = followers_g.get("columns") or []
            f_names = followers_g.get("names") or {}
            if len(f_cols) >= 2 and f_cols[0][0] == "x":
                dates = f_cols[0][1:]
                for col in f_cols[1:]:
                    key = col[0]
                    label = (f_names.get(key) or "").lower()
                    for ts_ms, val in zip(dates, col[1:]):
                        d_str = datetime.fromtimestamp(ts_ms / 1000, tz=timezone.utc).strftime("%Y-%m-%d")
                        daily_map.setdefault(d_str, {"date_utc": d_str, "joined": 0, "left": 0, "total_followers": None})
                        if "join" in label:
                            daily_map[d_str]["joined"] = int(val or 0)
                        elif "left" in label:
                            daily_map[d_str]["left"] = int(val or 0)

            result["daily_stats"] = sorted(daily_map.values(), key=lambda x: x["date_utc"], reverse=True)
        except Exception as e:
            logger.warning("Broadcast stats unavailable for %s: %s", telegram_channel_id, e)
        finally:
            if sender:
                try:
                    await sender.disconnect()
                except Exception:
                    pass

        # 2. Latest 200 members with join timestamps (matching test3.py)
        try:
            async for p in client.iter_participants(
                input_peer, limit=200, filter=_tg_types.ChannelParticipantsRecent()
            ):
                part = getattr(p, "participant", None)
                j_date = getattr(part, "date", None)
                inv_by = getattr(part, "inviter_id", None)
                if p.id and j_date:
                    result["recent_members"].append({
                        "user_id": int(p.id),
                        "joined_at": j_date,
                        "invited_by_id": int(inv_by) if inv_by else None,
                    })
        except Exception as e:
            logger.warning("Recent participants unavailable for %s: %s", telegram_channel_id, e)

        return result

    async def get_channel_raw_report(
        self,
        phone: str,
        telegram_channel_id: int,
        access_hash: Optional[int] = None,
        days_ago: int = 1,
    ) -> dict[str, Any]:
        """Generate full channel raw report (matching test3.py sections A1-A15 & Part B)."""
        import json as _json
        from datetime import datetime, timedelta, timezone
        from telethon import errors as _tg_errors, types as _tg_types
        from telethon.tl.functions.channels import GetFullChannelRequest
        from telethon.tl.functions.messages import (
            GetAdminsWithInvitesRequest,
            GetChatInviteImportersRequest,
            GetExportedChatInvitesRequest,
        )
        from telethon.tl.functions.stats import GetBroadcastStatsRequest, LoadAsyncGraphRequest

        IST = timezone(timedelta(hours=5, minutes=30))
        normalized_phone = normalize_phone_number(phone)
        client = await self.get_or_create_client(normalized_phone)
        input_peer = await self._resolve_channel_input_peer(client, telegram_channel_id, access_hash)
        ent = await client.get_entity(input_peer)

        def _dt_ist(dt: Any) -> Optional[str]:
            return dt.astimezone(IST).strftime("%Y-%m-%d %H:%M:%S") if dt else None

        def _full_name(u: Any) -> str:
            return f"{getattr(u, 'first_name', '') or ''} {getattr(u, 'last_name', '') or ''}".strip()

        names_cache: dict[int, str] = {}

        async def _name_of(uid: Any) -> str:
            if not uid:
                return "-"
            uid_int = int(uid)
            if uid_int not in names_cache:
                try:
                    u = await client.get_entity(uid_int)
                    names_cache[uid_int] = f"@{u.username}" if getattr(u, "username", None) else (_full_name(u) or str(uid_int))
                except Exception:
                    names_cache[uid_int] = str(uid_int)
            return names_cache[uid_int]

        def _uname_from(users: dict[int, Any], uid: int) -> str:
            u = users.get(uid)
            if not u:
                return str(uid)
            return f"@{u.username}" if getattr(u, "username", None) else (_full_name(u) or str(uid))

        report: dict[str, Any] = {
            "channel_info": {},
            "admins": [],
            "kicked_banned": [],
            "invite_links": [],
            "pending_requests": [],
            "joined_per_link": [],
            "admin_log_summary": [],
            "admin_log_events": [],
            "recent_members": [],
            "stats_overview": {},
            "daily_joined_left": [],
            "daily_growth": [],
            "new_followers_by_source": [],
            "follower_languages": [],
            "views_by_source": [],
            "day_report": {
                "date_ist": (datetime.now(IST) - timedelta(days=days_ago)).strftime("%Y-%m-%d"),
                "summary": [],
                "events": [],
                "requests_made": [],
            },
            "errors": {},
        }

        # A1. CHANNEL INFO
        try:
            fc = (await client(GetFullChannelRequest(ent))).full_chat
            report["channel_info"] = {
                "title": getattr(ent, "title", None),
                "id": getattr(ent, "id", None),
                "username": getattr(ent, "username", None),
                "members": getattr(fc, "participants_count", None),
                "admins": getattr(fc, "admins_count", None),
                "kicked": getattr(fc, "kicked_count", None),
                "banned": getattr(fc, "banned_count", None),
                "pending_requests": getattr(fc, "requests_pending", None),
                "can_view_stats": getattr(fc, "can_view_stats", None),
                "report_time_ist": _dt_ist(datetime.now(IST)),
            }
        except Exception as e:
            report["errors"]["channel_info"] = f"{type(e).__name__}: {e}"

        # A2. ADMINS & A3. BANNED / KICKED (fixed q="" on ChannelParticipantsKicked!)
        try:
            async for p in client.iter_participants(ent, filter=_tg_types.ChannelParticipantsAdmins()):
                part = getattr(p, "participant", None)
                role = "creator" if isinstance(part, _tg_types.ChannelParticipantCreator) else "admin"
                report["admins"].append({
                    "id": p.id,
                    "username": p.username,
                    "name": _full_name(p),
                    "role": role,
                })
        except Exception as e:
            report["errors"]["admins"] = f"{type(e).__name__}: {e}"

        try:
            async for p in client.iter_participants(ent, filter=_tg_types.ChannelParticipantsKicked(q="")):
                report["kicked_banned"].append({
                    "id": p.id,
                    "username": p.username,
                    "name": _full_name(p),
                })
        except Exception as e:
            report["errors"]["kicked_banned"] = f"{type(e).__name__}: {e}"

        # A4. INVITE LINKS & A6. JOINED PER LINK
        links_objs: list[Any] = []
        try:
            admins_inv = await client(GetAdminsWithInvitesRequest(peer=ent))
            for a in admins_inv.admins:
                res = await client(
                    GetExportedChatInvitesRequest(
                        peer=ent,
                        admin_id=await client.get_input_entity(a.admin_id),
                        limit=100,
                    )
                )
                links_objs.extend(res.invites)
            for inv in links_objs:
                report["invite_links"].append({
                    "title": getattr(inv, "title", None),
                    "link": inv.link,
                    "admin": await _name_of(inv.admin_id),
                    "joined": getattr(inv, "usage", 0),
                    "pending": getattr(inv, "requested", 0),
                    "needs_approval": getattr(inv, "request_needed", False),
                    "revoked": getattr(inv, "revoked", False),
                    "created_ist": _dt_ist(getattr(inv, "date", None)),
                })
        except Exception as e:
            report["errors"]["invite_links"] = f"{type(e).__name__}: {e}"

        async def _importers_for(link: Optional[str] = None, requested: Optional[bool] = None):
            rows_imp, users_imp = [], {}
            offset_date, offset_user = None, _tg_types.InputUserEmpty()
            while True:
                res_imp = await client(
                    GetChatInviteImportersRequest(
                        peer=ent,
                        link=link,
                        requested=requested,
                        offset_date=offset_date,
                        offset_user=offset_user,
                        limit=100,
                    )
                )
                users_imp.update({u.id: u for u in res_imp.users})
                if not res_imp.importers:
                    break
                rows_imp.extend(res_imp.importers)
                last = res_imp.importers[-1]
                offset_date = last.date
                offset_user = await client.get_input_entity(last.user_id)
                if len(res_imp.importers) < 100:
                    break
            return rows_imp, users_imp

        # A5. PENDING REQUESTS
        pending_rws: list[Any] = []
        pending_users: dict[int, Any] = {}
        try:
            pending_rws, pending_users = await _importers_for(requested=True)
            pending_rws.sort(key=lambda r: r.date, reverse=True)
            report["pending_requests"] = [
                {
                    "requested_ist": _dt_ist(r.date),
                    "user": _uname_from(pending_users, r.user_id),
                    "user_id": r.user_id,
                    "about": getattr(r, "about", None),
                }
                for r in pending_rws
            ]
        except Exception as e:
            report["errors"]["pending_requests"] = f"{type(e).__name__}: {e}"

        # A6. JOINED PER LINK
        if links_objs:
            try:
                jpl_rows = []
                for inv in links_objs:
                    rws, users = await _importers_for(link=inv.link)
                    for r in rws:
                        ap = await _name_of(r.approved_by) if getattr(r, "approved_by", None) else "-"
                        jpl_rows.append({
                            "time_ist": _dt_ist(r.date),
                            "link": getattr(inv, "title", None) or inv.link,
                            "user": _uname_from(users, r.user_id),
                            "user_id": r.user_id,
                            "via_request": getattr(r, "requested", False),
                            "approved_by": ap,
                        })
                jpl_rows.sort(key=lambda r: r["time_ist"] or "", reverse=True)
                report["joined_per_link"] = jpl_rows
            except Exception as e:
                report["errors"]["joined_per_link"] = f"{type(e).__name__}: {e}"

        # A7 & A8. ADMIN LOG + PART B DAY REPORT
        EVENT_LABEL = {
            "ParticipantJoin": "Joined",
            "ParticipantLeave": "Left",
            "ParticipantJoinByInvite": "Joined via link",
            "ParticipantJoinByRequest": "Approved request",
            "ParticipantInvite": "Added by admin",
            "ParticipantToggleBan": "Ban/restrict change",
            "ParticipantToggleAdmin": "Admin change",
        }

        def _event_label(a: Any) -> str:
            kind = type(a).__name__.replace("ChannelAdminLogEventAction", "")
            if kind == "ParticipantToggleBan":
                np_ = getattr(a, "new_participant", None)
                rights = getattr(np_, "banned_rights", None)
                if isinstance(np_, _tg_types.ChannelParticipantBanned) and rights and rights.view_messages:
                    return "Banned"
                return "Unbanned/restriction changed"
            return EVENT_LABEL.get(kind, kind)

        def _target_id(a: Any) -> Optional[int]:
            p = getattr(a, "new_participant", None) or getattr(a, "participant", None)
            if p is None:
                return None
            uid = getattr(p, "user_id", None)
            if uid:
                return uid
            return getattr(getattr(p, "peer", None), "user_id", None)

        day_start = (datetime.now(IST) - timedelta(days=days_ago)).replace(
            hour=0, minute=0, second=0, microsecond=0
        )
        day_end = day_start + timedelta(days=1)

        try:
            summary_map: dict[str, dict[str, int]] = {}
            day_counts: dict[str, int] = {}
            day_events = []
            async for ev in client.iter_admin_log(
                ent,
                limit=500,
                join=True,
                leave=True,
                invite=True,
                restrict=True,
                unrestrict=True,
                ban=True,
                unban=True,
            ):
                act = ev.original.action
                label = _event_label(act)
                tid = _target_id(act)
                if tid:
                    user_str, by_str = await _name_of(tid), await _name_of(ev.user_id)
                else:
                    user_str, by_str = await _name_of(ev.user_id), "-"
                appr_str = await _name_of(act.approved_by) if getattr(act, "approved_by", None) else "-"
                inv = getattr(act, "invite", None)
                link_str = (inv.title or inv.link) if inv is not None and getattr(inv, "link", None) else "-"
                ev_item = {
                    "time_ist": _dt_ist(ev.date),
                    "event": label,
                    "user": user_str,
                    "by": by_str,
                    "approved_by": appr_str,
                    "link": link_str,
                }
                report["admin_log_events"].append(ev_item)
                d_key = ev.date.astimezone(IST).strftime("%Y-%m-%d")
                summary_map.setdefault(d_key, {})
                summary_map[d_key][label] = summary_map[d_key].get(label, 0) + 1
                if day_start <= ev.date < day_end:
                    day_counts[label] = day_counts.get(label, 0) + 1
                    day_events.append(ev_item)

            report["admin_log_summary"] = [
                {"date": d, "counts": summary_map[d]}
                for d in sorted(summary_map.keys(), reverse=True)
            ]
            report["day_report"]["summary"] = sorted(
                [{"event": k, "count": v} for k, v in day_counts.items()],
                key=lambda x: -x["count"],
            )
            report["day_report"]["events"] = list(reversed(day_events))
        except Exception as e:
            report["errors"]["admin_log"] = f"{type(e).__name__}: {e}"

        report["day_report"]["requests_made"] = [
            {
                "time_ist": r.date.astimezone(IST).strftime("%H:%M:%S"),
                "user": _uname_from(pending_users, r.user_id),
                "user_id": r.user_id,
                "about": getattr(r, "about", None),
            }
            for r in sorted([x for x in pending_rws if day_start <= x.date < day_end], key=lambda x: x.date)
        ]

        # A9. LATEST 200 MEMBERS
        try:
            async for p in client.iter_participants(ent, limit=200, filter=_tg_types.ChannelParticipantsRecent()):
                part = getattr(p, "participant", None)
                report["recent_members"].append({
                    "joined_ist": _dt_ist(getattr(part, "date", None)),
                    "id": p.id,
                    "username": p.username,
                    "name": _full_name(p),
                    "invited_by_id": getattr(part, "inviter_id", None),
                })
        except Exception as e:
            report["errors"]["recent_members"] = f"{type(e).__name__}: {e}"

        # A10-A15. BROADCAST STATS
        sender = None
        try:
            req_st = GetBroadcastStatsRequest(channel=ent, dark=False)
            try:
                res_st = await client(req_st)
            except _tg_errors.StatsMigrateError as e:
                sender = await client._borrow_exported_sender(e.dc)
                res_st = await sender.send(req_st)

            async def _lg(g_obj: Any) -> dict[str, Any]:
                if isinstance(g_obj, _tg_types.StatsGraphAsync):
                    ar = LoadAsyncGraphRequest(token=g_obj.token)
                    g_obj = await (sender.send(ar) if sender else client(ar))
                if isinstance(g_obj, _tg_types.StatsGraph):
                    return _json.loads(g_obj.json.data)
                return {}

            def _daily_rows(data: dict[str, Any]) -> list[dict[str, Any]]:
                if not data or not data.get("columns"):
                    return []
                cols = {c[0]: c[1:] for c in data["columns"]}
                keys = [k for k in cols if k != "x"]
                names = data.get("names") or {}
                out_rows = []
                for i, x in enumerate(cols.get("x", [])):
                    d_str = datetime.fromtimestamp(x / 1000, timezone.utc).strftime("%Y-%m-%d")
                    item: dict[str, Any] = {"date_utc": d_str}
                    for k in keys:
                        item[names.get(k, k)] = cols[k][i]
                    out_rows.append(item)
                out_rows.reverse()
                return out_rows

            def _total_rows(data: dict[str, Any]) -> list[dict[str, Any]]:
                if not data or not data.get("columns"):
                    return []
                cols = {c[0]: c[1:] for c in data["columns"]}
                keys = [k for k in cols if k != "x"]
                names = data.get("names") or {}
                out_rows = [{"name": names.get(k, k), "total": sum(v or 0 for v in cols[k])} for k in keys]
                out_rows.sort(key=lambda r: -r["total"])
                return out_rows

            en_p = getattr(res_st.enabled_notifications, "part", 0) or 0
            en_t = getattr(res_st.enabled_notifications, "total", 1) or 1
            report["stats_overview"] = {
                "followers_current": getattr(res_st.followers, "current", None),
                "followers_previous": getattr(res_st.followers, "previous", None),
                "views_per_post_current": getattr(res_st.views_per_post, "current", None),
                "views_per_post_previous": getattr(res_st.views_per_post, "previous", None),
                "shares_per_post_current": getattr(res_st.shares_per_post, "current", None),
                "shares_per_post_previous": getattr(res_st.shares_per_post, "previous", None),
                "notifications_enabled_pct": round(100 * en_p / max(en_t, 1), 2),
                "period_min_utc": res_st.period.min_date.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
                "period_max_utc": res_st.period.max_date.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
            }
            report["daily_joined_left"] = _daily_rows(await _lg(res_st.followers_graph))
            report["daily_growth"] = _daily_rows(await _lg(res_st.growth_graph))
            report["new_followers_by_source"] = _total_rows(await _lg(res_st.new_followers_by_source_graph))
            report["follower_languages"] = _total_rows(await _lg(res_st.languages_graph))
            report["views_by_source"] = _total_rows(await _lg(res_st.views_by_source_graph))
        except Exception as e:
            report["errors"]["stats"] = f"{type(e).__name__}: {e}"
        finally:
            if sender:
                try:
                    await sender.disconnect()
                except Exception:
                    pass

        return report

    async def shutdown_all(self) -> None:
        """Gracefully disconnect all active Telethon MTProto clients."""
        async with self._global_lock:
            for phone, client in list(self._clients.items()):
                try:
                    if client.is_connected():
                        await client.disconnect()
                        logger.info("Disconnected client for %s during shutdown", phone[:4] + "****")
                except Exception as e:
                    logger.warning("Error disconnecting client during shutdown: %s", e)
            self._clients.clear()
            self._pending_logins.clear()


# Global singleton instance
_telegram_client_manager: Optional[TelegramClientManager] = None


def get_telegram_client_manager() -> TelegramClientManager:
    """Return the global TelegramClientManager singleton."""
    global _telegram_client_manager
    if _telegram_client_manager is None:
        _telegram_client_manager = TelegramClientManager()
    return _telegram_client_manager
