"""Unit tests for TelegramRepository database operations."""

import pytest
from app.repositories.telegram_repository import TelegramRepository


@pytest.mark.asyncio
async def test_create_and_get_telegram_account(db_session):
    """Test creating an account and retrieving it by phone and user_id."""
    repo = TelegramRepository(db_session)
    phone = "+12025550199"

    account = await repo.create_or_update(
        phone_number=phone,
        telegram_user_id=12345678,
        username="test_user",
        first_name="Test",
        last_name="User",
        session_name="session_12025550199",
        auth_status="authenticated",
        is_active=True,
        mark_connected=True,
    )
    assert account.id is not None
    assert account.phone_number == phone
    assert account.telegram_user_id == 12345678
    assert account.last_connected_at is not None

    # Retrieve by phone
    fetched = await repo.get_by_phone(phone)
    assert fetched is not None
    assert fetched.username == "test_user"

    # Retrieve by user_id
    fetched_by_id = await repo.get_by_telegram_user_id(12345678)
    assert fetched_by_id is not None
    assert fetched_by_id.id == account.id


@pytest.mark.asyncio
async def test_update_auth_status(db_session):
    """Test updating account authentication status."""
    repo = TelegramRepository(db_session)
    phone = "+12025550198"

    await repo.create_or_update(phone_number=phone, auth_status="pending_otp")
    updated = await repo.update_auth_status(phone, "authenticated", mark_connected=True)

    assert updated is not None
    assert updated.auth_status == "authenticated"
    assert updated.last_connected_at is not None


@pytest.mark.asyncio
async def test_get_primary_active_account(db_session):
    """Test retrieving primary active account."""
    repo = TelegramRepository(db_session)
    await repo.create_or_update(
        phone_number="+12025550001",
        auth_status="authenticated",
        mark_connected=True,
    )
    await repo.create_or_update(
        phone_number="+12025550002",
        auth_status="authenticated",
        mark_connected=True,
    )

    primary = await repo.get_primary_active_account()
    assert primary is not None
    assert primary.phone_number in ("+12025550001", "+12025550002")


@pytest.mark.asyncio
async def test_delete_account(db_session):
    """Test deleting account record by phone."""
    repo = TelegramRepository(db_session)
    phone = "+12025550197"
    await repo.create_or_update(phone_number=phone, auth_status="unauthenticated")

    deleted = await repo.delete_by_phone(phone)
    assert deleted is True

    fetched = await repo.get_by_phone(phone)
    assert fetched is None

