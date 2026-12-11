"""Integration tests for Telegram Authentication endpoints."""

import pytest
from telethon.errors import (
    FloodWaitError,
    PasswordHashInvalidError,
    PhoneCodeExpiredError,
    PhoneCodeInvalidError,
    SessionPasswordNeededError,
)

from app.models.telegram_account import TelegramAccount
from app.repositories.telegram_repository import TelegramRepository


@pytest.mark.asyncio
async def test_login_success(async_client, mock_client_manager):
    """Test successful login code request."""
    response = await async_client.post(
        "/api/v1/telegram/login",
        json={"phone_number": "+12025550143"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["success"] is True
    assert "OTP" in data["message"]
    assert data["data"]["verification_required"] is True
    assert data["data"]["phone_number"].startswith("+12")
    assert data["data"]["phone_number"].endswith("0143")
    assert "*" in data["data"]["phone_number"]


@pytest.mark.asyncio
async def test_login_invalid_phone_format(async_client):
    """Test login rejects invalid phone formats."""
    response = await async_client.post(
        "/api/v1/telegram/login",
        json={"phone_number": "not-a-number"},
    )
    assert response.status_code in (400, 422)
    data = response.json()
    assert data["success"] is False
    assert "INVALID_PHONE_NUMBER" in data.get("error_code", "") or "VALIDATION_ERROR" in data.get("error_code", "")


@pytest.mark.asyncio
async def test_login_flood_wait_handling(async_client, mock_client_manager):
    """Test Telegram FloodWaitError translates to 429 status code."""
    # Mock send_code_request to raise FloodWaitError
    mock_client_manager._mock_client.send_code_request.side_effect = FloodWaitError(
        request=None,
        capture=60,
    )
    response = await async_client.post(
        "/api/v1/telegram/login",
        json={"phone_number": "+12025550999"},
    )
    assert response.status_code == 429
    data = response.json()
    assert data["success"] is False
    assert data["error_code"] == "FLOOD_WAIT"
    assert data["detail"]["retry_after_seconds"] == 60


@pytest.mark.asyncio
async def test_verify_otp_success(async_client, mock_client_manager, db_session):
    """Test successful OTP verification flow without 2FA."""
    phone = "+12025550143"
    # First, initiate login to establish pending state
    login_resp = await async_client.post(
        "/api/v1/telegram/login",
        json={"phone_number": phone},
    )
    assert login_resp.status_code == 200

    # Next, verify OTP
    verify_resp = await async_client.post(
        "/api/v1/telegram/verify-otp",
        json={"phone_number": phone, "otp_code": "12345"},
    )
    assert verify_resp.status_code == 200
    data = verify_resp.json()
    assert data["success"] is True
    assert data["data"]["auth_status"] == "authenticated"
    assert data["data"]["is_connected"] is True
    assert data["data"]["telegram_user_id"] == 987654321
    assert data["data"]["two_factor_required"] is False

    # Check persistence in database
    repo = TelegramRepository(db_session)
    account = await repo.get_by_phone(phone)
    assert account is not None
    assert account.auth_status == "authenticated"
    assert account.telegram_user_id == 987654321


@pytest.mark.asyncio
async def test_verify_otp_2fa_required(async_client, mock_client_manager, db_session):
    """Test OTP verification when 2FA password is required."""
    phone = "+12025550144"
    # Initiate login
    await async_client.post(
        "/api/v1/telegram/login",
        json={"phone_number": phone},
    )

    # Mock client to raise SessionPasswordNeededError
    mock_client_manager._mock_client.sign_in.side_effect = SessionPasswordNeededError(request=None)

    verify_resp = await async_client.post(
        "/api/v1/telegram/verify-otp",
        json={"phone_number": phone, "otp_code": "12345"},
    )
    assert verify_resp.status_code == 200
    data = verify_resp.json()
    assert data["success"] is True
    assert data["data"]["two_factor_required"] is True
    assert data["data"]["auth_status"] == "pending_2fa"

    # Database should record pending_2fa status
    repo = TelegramRepository(db_session)
    account = await repo.get_by_phone(phone)
    assert account is not None
    assert account.auth_status == "pending_2fa"


@pytest.mark.asyncio
async def test_verify_otp_invalid_code(async_client, mock_client_manager):
    """Test OTP verification error with incorrect code."""
    phone = "+12025550145"
    await async_client.post(
        "/api/v1/telegram/login",
        json={"phone_number": phone},
    )

    # Mock invalid code error
    mock_client_manager._mock_client.sign_in.side_effect = PhoneCodeInvalidError(request=None)

    verify_resp = await async_client.post(
        "/api/v1/telegram/verify-otp",
        json={"phone_number": phone, "otp_code": "00000"},
    )
    assert verify_resp.status_code == 400
    data = verify_resp.json()
    assert data["success"] is False
    assert data["error_code"] == "INVALID_OTP"


@pytest.mark.asyncio
async def test_verify_otp_expired_code(async_client, mock_client_manager):
    """Test OTP verification error with expired code."""
    phone = "+12025550146"
    await async_client.post(
        "/api/v1/telegram/login",
        json={"phone_number": phone},
    )

    mock_client_manager._mock_client.sign_in.side_effect = PhoneCodeExpiredError(request=None)

    verify_resp = await async_client.post(
        "/api/v1/telegram/verify-otp",
        json={"phone_number": phone, "otp_code": "12345"},
    )
    assert verify_resp.status_code == 400
    data = verify_resp.json()
    assert data["success"] is False
    assert data["error_code"] == "EXPIRED_OTP"


@pytest.mark.asyncio
async def test_verify_2fa_success(async_client, mock_client_manager, mock_telethon_user, db_session):
    """Test successful 2FA password verification."""
    phone = "+12025550147"
    # Setup initial record in pending_2fa
    repo = TelegramRepository(db_session)
    await repo.create_or_update(phone_number=phone, auth_status="pending_2fa")

    mock_client_manager._mock_client.sign_in.side_effect = None
    mock_client_manager._mock_client.sign_in.return_value = mock_telethon_user

    resp = await async_client.post(
        "/api/v1/telegram/verify-2fa",
        json={"phone_number": phone, "password": "supersecretpassword"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["success"] is True
    assert data["data"]["auth_status"] == "authenticated"
    assert data["data"]["telegram_user_id"] == 987654321

    # Database updated
    account = await repo.get_by_phone(phone)
    assert account.auth_status == "authenticated"


@pytest.mark.asyncio
async def test_verify_2fa_invalid_password(async_client, mock_client_manager):
    """Test 2FA password verification error when password is wrong."""
    phone = "+12025550148"
    mock_client_manager._mock_client.sign_in.side_effect = PasswordHashInvalidError(request=None)

    resp = await async_client.post(
        "/api/v1/telegram/verify-2fa",
        json={"phone_number": phone, "password": "wrongpassword"},
    )
    assert resp.status_code == 400
    data = resp.json()
    assert data["success"] is False
    assert data["error_code"] == "INVALID_2FA_PASSWORD"


@pytest.mark.asyncio
async def test_status_endpoint(async_client, mock_client_manager, db_session):
    """Test GET /api/v1/telegram/status endpoint."""
    phone = "+12025550149"
    repo = TelegramRepository(db_session)
    await repo.create_or_update(
        phone_number=phone,
        telegram_user_id=987654321,
        username="test_telegram_user",
        first_name="Test",
        auth_status="authenticated",
        mark_connected=True,
    )

    mock_client_manager._clients[phone] = mock_client_manager._mock_client
    mock_client_manager._mock_client.is_connected.return_value = True
    mock_client_manager._mock_client.is_user_authorized.return_value = True

    resp = await async_client.get(f"/api/v1/telegram/status?phone_number={phone}")
    assert resp.status_code == 200
    data = resp.json()
    assert data["success"] is True
    assert data["data"]["is_connected"] is True
    assert data["data"]["telegram_user_id"] == 987654321
    assert data["data"]["username"] == "test_telegram_user"


@pytest.mark.asyncio
async def test_disconnect_safe(async_client, mock_client_manager, db_session):
    """Test safe disconnect preserves session state."""
    phone = "+12025550150"
    repo = TelegramRepository(db_session)
    await repo.create_or_update(phone_number=phone, auth_status="authenticated")

    resp = await async_client.post(
        "/api/v1/telegram/disconnect",
        json={"phone_number": phone, "delete_session": False},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["success"] is True
    assert data["data"]["disconnected"] is True
    assert data["data"]["session_deleted"] is False

    # Check status changed to disconnected
    account = await repo.get_by_phone(phone)
    assert account.auth_status == "disconnected"


@pytest.mark.asyncio
async def test_disconnect_delete_session(async_client, mock_client_manager, db_session):
    """Test disconnect with delete_session=True removes session and marks logged out."""
    phone = "+12025550151"
    repo = TelegramRepository(db_session)
    await repo.create_or_update(phone_number=phone, auth_status="authenticated")

    resp = await async_client.post(
        "/api/v1/telegram/disconnect",
        json={"phone_number": phone, "delete_session": True},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["success"] is True
    assert data["data"]["disconnected"] is True
    assert data["data"]["session_deleted"] is True

    account = await repo.get_by_phone(phone)
    assert account.auth_status == "logged_out"
    assert account.is_active is False

