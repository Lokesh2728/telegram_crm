"""Unit tests for TelegramClientManager behavior and session management."""

import asyncio
from unittest.mock import AsyncMock, MagicMock, patch
import pytest

from app.core.config import Settings
from app.core.exceptions import (
    TelegramAlreadyAuthenticatedError,
    TelegramConfigurationError,
    TelegramInvalidPhoneError,
    TelegramOTPExpiredError,
)
from app.managers.telegram_client_manager import PendingLoginState, TelegramClientManager


@pytest.mark.asyncio
async def test_client_manager_credentials_validation():
    """Test that missing credentials raise TelegramConfigurationError."""
    empty_settings = Settings(
        TELEGRAM_API_ID=0,
        TELEGRAM_API_HASH="",
        SESSION_STORAGE_DIR="tests/test_sessions",
    )
    manager = TelegramClientManager(settings=empty_settings)
    with pytest.raises(TelegramConfigurationError):
        await manager.get_or_create_client("+12025550143")


@pytest.mark.asyncio
async def test_client_manager_phone_lock():
    """Test that concurrent requests for the same phone share the same lock."""
    settings = Settings(
        TELEGRAM_API_ID=123,
        TELEGRAM_API_HASH="abc",
        SESSION_STORAGE_DIR="tests/test_sessions",
    )
    manager = TelegramClientManager(settings=settings)
    lock1 = manager._get_phone_lock("+12025550143")
    lock2 = manager._get_phone_lock("+12025550143")
    lock3 = manager._get_phone_lock("+12025550999")

    assert lock1 is lock2
    assert lock1 is not lock3


@pytest.mark.asyncio
async def test_client_manager_client_reuse():
    """Test that an existing client for the same phone number is reused."""
    settings = Settings(
        TELEGRAM_API_ID=123,
        TELEGRAM_API_HASH="abc",
        SESSION_STORAGE_DIR="tests/test_sessions",
    )
    manager = TelegramClientManager(settings=settings)
    mock_client = AsyncMock()
    mock_client.is_connected = MagicMock(return_value=True)

    manager._clients["+12025550143"] = mock_client

    client = await manager.get_or_create_client("+12025550143")
    assert client is mock_client


@pytest.mark.asyncio
async def test_pending_login_expiration():
    """Test expiration logic of PendingLoginState."""
    state = PendingLoginState(
        phone_number="+12025550143",
        phone_code_hash="hash",
        session_name="session_12025550143",
        created_at=100.0,
    )
    assert state.is_expired(max_age_seconds=10) is True


@pytest.mark.asyncio
async def test_shutdown_all():
    """Test shutdown_all disconnects all active clients."""
    settings = Settings(
        TELEGRAM_API_ID=123,
        TELEGRAM_API_HASH="abc",
        SESSION_STORAGE_DIR="tests/test_sessions",
    )
    manager = TelegramClientManager(settings=settings)
    mock_c1 = AsyncMock()
    mock_c1.is_connected = MagicMock(return_value=True)
    mock_c2 = AsyncMock()
    mock_c2.is_connected = MagicMock(return_value=True)

    manager._clients["+12025550001"] = mock_c1
    manager._clients["+12025550002"] = mock_c2

    await manager.shutdown_all()

    mock_c1.disconnect.assert_awaited_once()
    mock_c2.disconnect.assert_awaited_once()
    assert len(manager._clients) == 0

