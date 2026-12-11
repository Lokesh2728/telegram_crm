"""Telegram Authentication and Session Management API Endpoints (Phase 1)."""

from typing import List, Optional
from fastapi import APIRouter, Depends, Path, Query, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db_session

from app.dependencies.telegram import get_telegram_service
from app.schemas.common import ApiResponse
from app.schemas.telegram import (
    TelegramAccountData,
    TelegramAccountListItem,
    TelegramDisconnectData,
    TelegramDisconnectRequest,
    TelegramLoginData,
    TelegramLoginRequest,
    TelegramStatusData,
    TelegramVerify2FARequest,
    TelegramVerifyOTPRequest,
)
from app.services.telegram_service import TelegramService

router = APIRouter(prefix="/telegram", tags=["Telegram Authentication"])


@router.post(
    "/login",
    response_model=ApiResponse[TelegramLoginData],
    status_code=status.HTTP_200_OK,
    summary="Start Telegram MTProto Login",
    description=(
        "Initiates MTProto user login with a phone number. Requests an OTP verification "
        "code from Telegram and returns code delivery status. Credentials (API Hash, auth keys) "
        "are kept secure and never exposed."
    ),
)
async def start_login(
    payload: TelegramLoginRequest,
    service: TelegramService = Depends(get_telegram_service),
) -> ApiResponse[TelegramLoginData]:
    """Start login flow by requesting an OTP code from Telegram."""
    data = await service.start_login(phone_number=payload.phone_number)
    return ApiResponse[TelegramLoginData](
        success=True,
        message="Login code requested successfully. Please verify the OTP sent by Telegram.",
        data=data,
    )


@router.post(
    "/verify-otp",
    response_model=ApiResponse[TelegramAccountData],
    status_code=status.HTTP_200_OK,
    summary="Verify OTP Code",
    description=(
        "Verifies the received OTP code with Telegram MTProto. If Two-Factor Authentication (2FA) "
        "is enabled on the Telegram account, returns a response indicating 2FA password verification is pending. "
        "If authentication succeeds, persists the Telethon session securely."
    ),
)
async def verify_otp(
    payload: TelegramVerifyOTPRequest,
    service: TelegramService = Depends(get_telegram_service),
) -> ApiResponse[TelegramAccountData]:
    """Verify OTP verification code."""
    data = await service.verify_otp(
        phone_number=payload.phone_number,
        otp_code=payload.otp_code,
    )
    if data.two_factor_required:
        return ApiResponse[TelegramAccountData](
            success=True,
            message="Two-factor authentication (2FA) is enabled on this account. Password verification required.",
            data=data,
        )

    return ApiResponse[TelegramAccountData](
        success=True,
        message="Telegram account authenticated successfully.",
        data=data,
    )


@router.post(
    "/verify-2fa",
    response_model=ApiResponse[TelegramAccountData],
    status_code=status.HTTP_200_OK,
    summary="Verify Two-Factor Authentication (2FA) Password",
    description=(
        "Completes Telegram authentication for accounts protected by a 2FA Cloud Password. "
        "On successful verification, persists the session securely and returns account details."
    ),
)
async def verify_2fa(
    payload: TelegramVerify2FARequest,
    service: TelegramService = Depends(get_telegram_service),
) -> ApiResponse[TelegramAccountData]:
    """Verify 2FA cloud password and complete login."""
    data = await service.verify_2fa(
        phone_number=payload.phone_number,
        password=payload.password,
    )
    return ApiResponse[TelegramAccountData](
        success=True,
        message="Two-factor authentication verified and session persisted successfully.",
        data=data,
    )


@router.get(
    "/status",
    response_model=ApiResponse[TelegramStatusData],
    status_code=status.HTTP_200_OK,
    summary="Get Connection & Session Status",
    description=(
        "Returns the active MTProto connection status, authenticated account information, "
        "and session file availability. Phone numbers are masked for privacy."
    ),
)
async def get_status(
    phone_number: Optional[str] = Query(
        None,
        description="Optional phone number to check specific account status. Defaults to active account.",
    ),
    service: TelegramService = Depends(get_telegram_service),
) -> ApiResponse[TelegramStatusData]:
    """Fetch current Telegram connection and session status."""
    data = await service.get_connection_status(phone_number=phone_number)
    return ApiResponse[TelegramStatusData](
        success=True,
        message="Telegram connection status retrieved successfully.",
        data=data,
    )


@router.post(
    "/disconnect",
    response_model=ApiResponse[TelegramDisconnectData],
    status_code=status.HTTP_200_OK,
    summary="Disconnect Telegram Session",
    description=(
        "Safely disconnects the active MTProto client. The persistent session file is retained "
        "by default for seamless reconnection unless 'delete_session' is explicitly set to true."
    ),
)
async def disconnect(
    payload: TelegramDisconnectRequest = TelegramDisconnectRequest(),
    service: TelegramService = Depends(get_telegram_service),
) -> ApiResponse[TelegramDisconnectData]:
    """Disconnect MTProto client and optionally delete session file."""
    data = await service.disconnect(
        phone_number=payload.phone_number,
        delete_session=payload.delete_session,
    )
    msg = (
        "Telegram session deleted and client logged out."
        if payload.delete_session
        else "Telegram client disconnected safely. Session preserved for future reconnection."
    )
    return ApiResponse[TelegramDisconnectData](
        success=True,
        message=msg,
        data=data,
    )


@router.get(
    "/accounts",
    response_model=ApiResponse[List[TelegramAccountListItem]],
    status_code=status.HTTP_200_OK,
    summary="List Registered Telegram Accounts",
    description="Returns all registered Telegram accounts and their authentication status.",
)
async def list_accounts(
    service: TelegramService = Depends(get_telegram_service),
) -> ApiResponse[List[TelegramAccountListItem]]:
    """List registered Telegram accounts."""
    data = await service.list_accounts()
    return ApiResponse[List[TelegramAccountListItem]](
        success=True,
        message="Telegram accounts retrieved successfully.",
        data=data,
    )


@router.post(
    "/accounts/{account_id}/activate",
    response_model=ApiResponse[TelegramStatusData],
    status_code=status.HTTP_200_OK,
    summary="Switch Active Telegram Account",
    description="Switches the primary active MTProto Telegram account and connects client session.",
)
async def activate_account(
    account_id: int = Path(..., description="Account database primary key ID"),
    service: TelegramService = Depends(get_telegram_service),
) -> ApiResponse[TelegramStatusData]:
    """Switch primary active account."""
    data = await service.activate_account(account_id=account_id)
    return ApiResponse[TelegramStatusData](
        success=True,
        message="Active Telegram account switched successfully.",
        data=data,
    )


@router.delete(
    "/accounts/{account_id}",
    response_model=ApiResponse[dict],
    status_code=status.HTTP_200_OK,
    summary="Delete Telegram Account",
    description="Permanently deletes account record and terminates its session.",
)
async def delete_account(
    account_id: int = Path(..., description="Account database primary key ID"),
    service: TelegramService = Depends(get_telegram_service),
) -> ApiResponse[dict]:
    """Permanently delete account and session file."""
    await service.delete_account(account_id=account_id)
    return ApiResponse[dict](
        success=True,
        message=f"Telegram account {account_id} deleted successfully.",
        data={"deleted": True, "account_id": account_id},
    )


@router.post(
    "/bot/webhook",
    status_code=status.HTTP_200_OK,
    summary="Telegram Bot API Webhook",
    description="Receives Bot API chat_member and chat_join_request updates idempotently.",
)
async def telegram_bot_webhook(
    request: Request,
    session: AsyncSession = Depends(get_db_session),
) -> dict:
    """Handle incoming Telegram Bot API webhook updates."""
    from fastapi import HTTPException
    from app.core.config import get_settings
    from app.services.member_event_service import MemberEventService

    settings = get_settings()
    if settings.TELEGRAM_BOT_WEBHOOK_SECRET:
        secret = request.headers.get("X-Telegram-Bot-Api-Secret-Token")
        if secret != settings.TELEGRAM_BOT_WEBHOOK_SECRET:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Invalid webhook secret")

    payload = await request.json()
    svc = MemberEventService(session)
    result = await svc.process_bot_update(payload, source="bot_api_webhook")
    return {"ok": True, **result}

