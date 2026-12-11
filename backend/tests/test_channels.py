"""Integration and unit tests for Telegram Channels & Groups (Phase 2)."""

from unittest.mock import AsyncMock
import pytest
from app.models.telegram_account import TelegramAccount
from app.models.telegram_channel import TelegramChannel
from app.repositories.channel_repository import TelegramChannelRepository
from app.repositories.telegram_repository import TelegramRepository


@pytest.fixture
def mock_discovered_dialogs():
    """Sample discovered dialogs from MTProto."""
    return [
        {
            "telegram_channel_id": 100111222,
            "access_hash": 123456789012,
            "title": "Crypto Announcements VIP",
            "username": "crypto_vip",
            "channel_type": "broadcast",
            "role": "creator",
            "is_creator": True,
            "can_invite_users": True,
            "can_change_info": True,
            "can_post_messages": True,
            "can_edit_messages": True,
            "can_delete_messages": True,
            "can_restrict_members": True,
            "can_promote_members": True,
            "can_manage_topics": False,
            "member_count": 5200,
        },
        {
            "telegram_channel_id": 100333444,
            "access_hash": 987654321098,
            "title": "Community Discussion Group",
            "username": "community_chat",
            "channel_type": "supergroup",
            "role": "administrator",
            "is_creator": False,
            "can_invite_users": True,
            "can_change_info": False,
            "can_post_messages": False,
            "can_edit_messages": False,
            "can_delete_messages": True,
            "can_restrict_members": True,
            "can_promote_members": False,
            "can_manage_topics": True,
            "member_count": 1400,
        },
        {
            "telegram_channel_id": 100555666,
            "access_hash": None,
            "title": "Friends Chat",
            "username": None,
            "channel_type": "group",
            "role": "member",
            "is_creator": False,
            "can_invite_users": False,
            "can_change_info": False,
            "can_post_messages": False,
            "can_edit_messages": False,
            "can_delete_messages": False,
            "can_restrict_members": False,
            "can_promote_members": False,
            "can_manage_topics": False,
            "member_count": 15,
        },
    ]


@pytest.mark.asyncio
async def test_sync_channels_success(
    async_client,
    mock_client_manager,
    mock_discovered_dialogs,
    db_session,
):
    """Test channel discovery synchronization."""
    phone = "+12025550201"
    account_repo = TelegramRepository(db_session)
    await account_repo.create_or_update(
        phone_number=phone,
        telegram_user_id=88881111,
        auth_status="authenticated",
        mark_connected=True,
    )

    mock_client_manager.discover_dialogs = AsyncMock(return_value=mock_discovered_dialogs)

    response = await async_client.post(f"/api/v1/channels/sync?phone_number={phone}")
    assert response.status_code == 200
    data = response.json()
    assert data["success"] is True
    assert data["data"]["total_discovered"] == 3
    assert len(data["data"]["synced_channels"]) == 3

    # Check first channel attributes
    first = data["data"]["synced_channels"][0]
    assert first["title"] == "Crypto Announcements VIP"
    assert first["role"] == "creator"
    assert first["is_creator"] is True
    assert first["permissions"]["can_invite_users"] is True
    assert first["permissions"]["can_post_messages"] is True

    # Check second channel attributes
    second = data["data"]["synced_channels"][1]
    assert second["title"] == "Community Discussion Group"
    assert second["role"] == "administrator"
    assert second["permissions"]["can_invite_users"] is True
    assert second["permissions"]["can_delete_messages"] is True

    # Check persistence in database
    channel_repo = TelegramChannelRepository(db_session)
    account = await account_repo.get_by_phone(phone)
    items_admin, total_admin = await channel_repo.list_channels(account.id, admin_only=True)
    assert total_admin == 2  # Only creator and administrator by default
    items_all, total_all = await channel_repo.list_channels(account.id, admin_only=False)
    assert total_all == 3


@pytest.mark.asyncio
async def test_sync_channels_unauthenticated(async_client, db_session):
    """Test sync fails when account is not authenticated."""
    phone = "+12025550202"
    account_repo = TelegramRepository(db_session)
    await account_repo.create_or_update(
        phone_number=phone,
        auth_status="unauthenticated",
    )

    response = await async_client.post(f"/api/v1/channels/sync?phone_number={phone}")
    assert response.status_code == 400
    data = response.json()
    assert data["success"] is False
    assert data["error_code"] == "NOT_AUTHENTICATED"


@pytest.mark.asyncio
async def test_list_channels_with_filters(
    async_client,
    mock_client_manager,
    mock_discovered_dialogs,
    db_session,
):
    """Test GET /api/v1/channels with role and permission filtering."""
    phone = "+12025550203"
    account_repo = TelegramRepository(db_session)
    await account_repo.create_or_update(
        phone_number=phone,
        telegram_user_id=88882222,
        auth_status="authenticated",
        mark_connected=True,
    )

    mock_client_manager.discover_dialogs = AsyncMock(return_value=mock_discovered_dialogs)
    await async_client.post(f"/api/v1/channels/sync?phone_number={phone}")

    # 1. Filter by role=creator
    resp_creator = await async_client.get(f"/api/v1/channels?phone_number={phone}&role=creator")
    assert resp_creator.status_code == 200
    data_creator = resp_creator.json()
    assert data_creator["data"]["total"] == 1
    assert data_creator["data"]["items"][0]["title"] == "Crypto Announcements VIP"

    # 2. Filter by can_invite_only=true (critical for join requests)
    resp_invite = await async_client.get(f"/api/v1/channels?phone_number={phone}&can_invite_only=true")
    assert resp_invite.status_code == 200
    data_invite = resp_invite.json()
    assert data_invite["data"]["total"] == 2  # creator + admin with invite_users

    # 3. Filter by channel_type=supergroup
    resp_group = await async_client.get(f"/api/v1/channels?phone_number={phone}&channel_type=supergroup")
    assert resp_group.status_code == 200
    data_group = resp_group.json()
    assert data_group["data"]["total"] == 1
    assert data_group["data"]["items"][0]["title"] == "Community Discussion Group"


@pytest.mark.asyncio
async def test_get_channel_detail(
    async_client,
    mock_client_manager,
    mock_discovered_dialogs,
    db_session,
):
    """Test GET /api/v1/channels/{channel_id} endpoint."""
    phone = "+12025550204"
    account_repo = TelegramRepository(db_session)
    await account_repo.create_or_update(
        phone_number=phone,
        telegram_user_id=88883333,
        auth_status="authenticated",
        mark_connected=True,
    )

    mock_client_manager.discover_dialogs = AsyncMock(return_value=mock_discovered_dialogs)
    sync_resp = await async_client.post(f"/api/v1/channels/sync?phone_number={phone}")
    first_channel_id = sync_resp.json()["data"]["synced_channels"][0]["id"]

    # Fetch detail
    detail_resp = await async_client.get(f"/api/v1/channels/{first_channel_id}")
    assert detail_resp.status_code == 200
    data = detail_resp.json()
    assert data["success"] is True
    assert data["data"]["id"] == first_channel_id
    assert data["data"]["title"] == "Crypto Announcements VIP"

    # Non-existent ID returns 404
    not_found_resp = await async_client.get("/api/v1/channels/999999")
    assert not_found_resp.status_code == 404
    assert not_found_resp.json()["error_code"] == "CHANNEL_NOT_FOUND"


@pytest.mark.asyncio
async def test_sync_marks_removed_channels_inactive(
    async_client,
    mock_client_manager,
    mock_discovered_dialogs,
    db_session,
):
    """Test that channels removed from user dialogs become inactive."""
    phone = "+12025550205"
    account_repo = TelegramRepository(db_session)
    await account_repo.create_or_update(
        phone_number=phone,
        telegram_user_id=88884444,
        auth_status="authenticated",
        mark_connected=True,
    )

    # First sync discovers 3 channels
    mock_client_manager.discover_dialogs = AsyncMock(return_value=mock_discovered_dialogs)
    await async_client.post(f"/api/v1/channels/sync?phone_number={phone}")

    # Second sync returns only 1 channel (user left the other two)
    mock_client_manager.discover_dialogs = AsyncMock(return_value=[mock_discovered_dialogs[0]])
    await async_client.post(f"/api/v1/channels/sync?phone_number={phone}")

    # Active channels listing should now only return 1
    resp = await async_client.get(f"/api/v1/channels?phone_number={phone}")
    assert resp.status_code == 200
    assert resp.json()["data"]["total"] == 1
    assert resp.json()["data"]["items"][0]["title"] == "Crypto Announcements VIP"

