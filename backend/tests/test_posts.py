"""Integration tests for Telegram Channel Posts & Analytics (Phase 5)."""

from datetime import datetime, timezone
from unittest.mock import AsyncMock
import pytest

from app.core.exceptions import TelegramFloodWaitError
from app.repositories.channel_repository import TelegramChannelRepository
from app.repositories.post_repository import TelegramPostRepository
from app.repositories.telegram_repository import TelegramRepository


@pytest.fixture
def mock_channel_posts():
    """Sample channel posts returned by MTProto."""
    now = datetime.now(timezone.utc)
    return [
        {
            "telegram_message_id": 101,
            "message_text": "Welcome to our VIP Gold Trading Channel! Daily signals posted here.",
            "media_type": "photo",
            "media_mime_type": "image/jpeg",
            "media_file_size": 204800,
            "views_count": 1250,
            "forwards_count": 45,
            "replies_count": 12,
            "reactions_count": 88,
            "reactions_breakdown": {"🔥": 60, "👍": 28},
            "post_author": "Chief Trader",
            "is_pinned": True,
            "edit_date": None,
            "posted_at": now,
        },
        {
            "telegram_message_id": 102,
            "message_text": "XAUUSD Buy Setup Target 2750. Stoploss 2710.",
            "media_type": None,
            "media_mime_type": None,
            "media_file_size": None,
            "views_count": 950,
            "forwards_count": 30,
            "replies_count": 5,
            "reactions_count": 42,
            "reactions_breakdown": {"👍": 42},
            "post_author": "Chief Trader",
            "is_pinned": False,
            "edit_date": None,
            "posted_at": now,
        },
    ]


@pytest.mark.asyncio
async def test_sync_channel_posts_success(
    async_client,
    mock_client_manager,
    mock_channel_posts,
    db_session,
):
    """Test POST /api/v1/channels/{channel_id}/posts/sync."""
    phone = "+12025550501"
    account_repo = TelegramRepository(db_session)
    account = await account_repo.create_or_update(
        phone_number=phone,
        telegram_user_id=99991111,
        auth_status="authenticated",
        mark_connected=True,
    )

    channel_repo = TelegramChannelRepository(db_session)
    channel = await channel_repo.upsert_channel(
        account_id=account.id,
        telegram_channel_id=100999111,
        title="Signals Channel",
        channel_type="broadcast",
        role="creator",
        is_creator=True,
        can_invite_users=True,
    )

    mock_client_manager.fetch_channel_posts = AsyncMock(return_value=mock_channel_posts)

    response = await async_client.post(f"/api/v1/channels/{channel.id}/posts/sync?phone_number={phone}")
    assert response.status_code == 200
    data = response.json()
    assert data["success"] is True
    assert data["data"]["synced_count"] == 2
    assert len(data["data"]["posts"]) == 2

    p1 = data["data"]["posts"][0]
    assert p1["telegram_message_id"] == 101
    assert p1["views_count"] == 1250
    assert p1["media_type"] == "photo"
    assert p1["is_pinned"] is True


@pytest.mark.asyncio
async def test_list_channel_posts_with_filter(
    async_client,
    mock_client_manager,
    mock_channel_posts,
    db_session,
):
    """Test GET /api/v1/channels/{channel_id}/posts with media and search filters."""
    phone = "+12025550502"
    account_repo = TelegramRepository(db_session)
    account = await account_repo.create_or_update(
        phone_number=phone,
        telegram_user_id=99992222,
        auth_status="authenticated",
        mark_connected=True,
    )

    channel_repo = TelegramChannelRepository(db_session)
    channel = await channel_repo.upsert_channel(
        account_id=account.id,
        telegram_channel_id=100999222,
        title="Filtered Posts Channel",
        channel_type="broadcast",
        role="creator",
        is_creator=True,
        can_invite_users=True,
    )

    mock_client_manager.fetch_channel_posts = AsyncMock(return_value=mock_channel_posts)
    await async_client.post(f"/api/v1/channels/{channel.id}/posts/sync?phone_number={phone}")

    # Filter by media_type=photo
    resp_photo = await async_client.get(f"/api/v1/channels/{channel.id}/posts?media_type=photo")
    assert resp_photo.status_code == 200
    data_photo = resp_photo.json()
    assert data_photo["data"]["total"] == 1
    assert data_photo["data"]["items"][0]["media_type"] == "photo"

    # Search by text
    resp_search = await async_client.get(f"/api/v1/channels/{channel.id}/posts?search=XAUUSD")
    assert resp_search.status_code == 200
    data_search = resp_search.json()
    assert data_search["data"]["total"] == 1
    assert "XAUUSD" in data_search["data"]["items"][0]["message_text"]


@pytest.mark.asyncio
async def test_get_channel_post_stats(
    async_client,
    mock_client_manager,
    mock_channel_posts,
    db_session,
):
    """Test GET /api/v1/channels/{channel_id}/posts/stats."""
    phone = "+12025550503"
    account_repo = TelegramRepository(db_session)
    account = await account_repo.create_or_update(
        phone_number=phone,
        telegram_user_id=99993333,
        auth_status="authenticated",
        mark_connected=True,
    )

    channel_repo = TelegramChannelRepository(db_session)
    channel = await channel_repo.upsert_channel(
        account_id=account.id,
        telegram_channel_id=100999333,
        title="Analytics Channel",
        channel_type="broadcast",
        role="creator",
        is_creator=True,
        can_invite_users=True,
    )

    mock_client_manager.fetch_channel_posts = AsyncMock(return_value=mock_channel_posts)
    await async_client.post(f"/api/v1/channels/{channel.id}/posts/sync?phone_number={phone}")

    stats_resp = await async_client.get(f"/api/v1/channels/{channel.id}/posts/stats")
    assert stats_resp.status_code == 200
    stats_data = stats_resp.json()
    assert stats_data["success"] is True
    assert stats_data["data"]["total_posts"] == 2
    assert stats_data["data"]["total_views"] == 2200  # 1250 + 950
    assert stats_data["data"]["total_forwards"] == 75  # 45 + 30
    assert stats_data["data"]["total_reactions"] == 130  # 88 + 42
    assert stats_data["data"]["avg_views_per_post"] == 1100.0

