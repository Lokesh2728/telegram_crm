"""Integration tests for Telegram Join Requests (Phase 3 & 4)."""

from datetime import datetime, timezone
from unittest.mock import AsyncMock
import pytest

from app.core.exceptions import TelegramFloodWaitError
from app.models.telegram_account import TelegramAccount
from app.models.telegram_channel import TelegramChannel
from app.repositories.channel_repository import TelegramChannelRepository
from app.repositories.join_request_repository import TelegramJoinRequestRepository
from app.repositories.telegram_repository import TelegramRepository


@pytest.fixture
def mock_pending_join_requests():
    """Sample pending join requests returned by MTProto."""
    now = datetime.now(timezone.utc)
    return {
        "total_count": 2,
        "requests": [
            {
                "telegram_user_id": 555111222,
                "first_name": "Alice",
                "last_name": "CryptoTrader",
                "username": "alice_trader",
                "phone_number": "+12025550911",
                "bio": "Crypto enthusiast & web3 investor",
                "is_bot": False,
                "is_premium": True,
                "invite_link": "https://t.me/+AbCdEfGhIjK",
                "requested_at": now,
                "approved_by": None,
            },
            {
                "telegram_user_id": 555333444,
                "first_name": "Bob",
                "last_name": None,
                "username": "bob99",
                "phone_number": None,
                "bio": "Looking for trading signals",
                "is_bot": False,
                "is_premium": False,
                "invite_link": "https://t.me/+AbCdEfGhIjK",
                "requested_at": now,
                "approved_by": None,
            },
        ],
    }


@pytest.mark.asyncio
async def test_sync_join_requests_success(
    async_client,
    mock_client_manager,
    mock_pending_join_requests,
    db_session,
):
    """Test synchronizing pending join requests from MTProto."""
    phone = "+12025550301"
    account_repo = TelegramRepository(db_session)
    account = await account_repo.create_or_update(
        phone_number=phone,
        telegram_user_id=77771111,
        auth_status="authenticated",
        mark_connected=True,
    )

    channel_repo = TelegramChannelRepository(db_session)
    channel = await channel_repo.upsert_channel(
        account_id=account.id,
        telegram_channel_id=100777888,
        title="Exclusive VIP Signals",
        channel_type="broadcast",
        role="creator",
        is_creator=True,
        can_invite_users=True,  # Permission enabled
        access_hash=998877665544,
    )

    mock_client_manager.fetch_pending_join_requests = AsyncMock(
        return_value=mock_pending_join_requests
    )

    response = await async_client.post(
        f"/api/v1/channels/{channel.id}/join-requests/sync?phone_number={phone}"
    )
    assert response.status_code == 200
    data = response.json()
    assert data["success"] is True
    assert data["data"]["total_found"] == 2
    assert data["data"]["synced_count"] == 2

    # Check requester details
    req1 = data["data"]["requests"][0]
    assert req1["telegram_user_id"] == 555111222
    assert req1["first_name"] == "Alice"
    assert req1["is_premium"] is True
    assert req1["bio"] == "Crypto enthusiast & web3 investor"
    assert req1["status"] == "pending"

    # Check database persistence
    req_repo = TelegramJoinRequestRepository(db_session)
    items, total = await req_repo.list_requests(channel.id)
    assert total == 2


@pytest.mark.asyncio
async def test_sync_join_requests_permission_denied(
    async_client,
    mock_client_manager,
    db_session,
):
    """Test sync fails with 403 when account lacks can_invite_users permission."""
    phone = "+12025550302"
    account_repo = TelegramRepository(db_session)
    account = await account_repo.create_or_update(
        phone_number=phone,
        telegram_user_id=77772222,
        auth_status="authenticated",
        mark_connected=True,
    )

    channel_repo = TelegramChannelRepository(db_session)
    channel = await channel_repo.upsert_channel(
        account_id=account.id,
        telegram_channel_id=100777999,
        title="Admin Without Invite Rights",
        channel_type="supergroup",
        role="administrator",
        is_creator=False,
        can_invite_users=False,  # NO INVITE PERMISSION
    )

    response = await async_client.post(
        f"/api/v1/channels/{channel.id}/join-requests/sync?phone_number={phone}"
    )
    assert response.status_code == 403
    data = response.json()
    assert data["success"] is False
    assert data["error_code"] == "PERMISSION_DENIED"


@pytest.mark.asyncio
async def test_sync_join_requests_channel_not_found(async_client):
    """Test sync with invalid channel ID returns 404."""
    response = await async_client.post("/api/v1/channels/999999/join-requests/sync")
    assert response.status_code == 404
    data = response.json()
    assert data["success"] is False
    assert data["error_code"] == "CHANNEL_NOT_FOUND"


@pytest.mark.asyncio
async def test_list_join_requests_and_search(
    async_client,
    mock_client_manager,
    mock_pending_join_requests,
    db_session,
):
    """Test GET /api/v1/channels/{channel_id}/join-requests with search."""
    phone = "+12025550303"
    account_repo = TelegramRepository(db_session)
    account = await account_repo.create_or_update(
        phone_number=phone,
        telegram_user_id=77773333,
        auth_status="authenticated",
        mark_connected=True,
    )

    channel_repo = TelegramChannelRepository(db_session)
    channel = await channel_repo.upsert_channel(
        account_id=account.id,
        telegram_channel_id=100777000,
        title="VIP Group",
        channel_type="supergroup",
        role="creator",
        is_creator=True,
        can_invite_users=True,
    )

    mock_client_manager.fetch_pending_join_requests = AsyncMock(
        return_value=mock_pending_join_requests
    )
    await async_client.post(f"/api/v1/channels/{channel.id}/join-requests/sync?phone_number={phone}")

    # 1. List all pending requests
    resp = await async_client.get(f"/api/v1/channels/{channel.id}/join-requests")
    assert resp.status_code == 200
    data = resp.json()
    assert data["data"]["total"] == 2

    # 2. Search for "Alice"
    search_resp = await async_client.get(f"/api/v1/channels/{channel.id}/join-requests?search=Alice")
    assert search_resp.status_code == 200
    search_data = search_resp.json()
    assert search_data["data"]["total"] == 1
    assert search_data["data"]["items"][0]["first_name"] == "Alice"


@pytest.mark.asyncio
async def test_get_join_request_summary(
    async_client,
    mock_client_manager,
    mock_pending_join_requests,
    db_session,
):
    """Test GET /api/v1/channels/{channel_id}/join-requests/summary."""
    phone = "+12025550304"
    account_repo = TelegramRepository(db_session)
    account = await account_repo.create_or_update(
        phone_number=phone,
        telegram_user_id=77774444,
        auth_status="authenticated",
        mark_connected=True,
    )

    channel_repo = TelegramChannelRepository(db_session)
    channel = await channel_repo.upsert_channel(
        account_id=account.id,
        telegram_channel_id=100777111,
        title="Metrics Channel",
        channel_type="broadcast",
        role="creator",
        is_creator=True,
        can_invite_users=True,
    )

    mock_client_manager.fetch_pending_join_requests = AsyncMock(
        return_value=mock_pending_join_requests
    )
    await async_client.post(f"/api/v1/channels/{channel.id}/join-requests/sync?phone_number={phone}")

    summary_resp = await async_client.get(f"/api/v1/channels/{channel.id}/join-requests/summary")
    assert summary_resp.status_code == 200
    summary_data = summary_resp.json()
    assert summary_data["success"] is True
    assert summary_data["data"]["channel_id"] == channel.id
    assert summary_data["data"]["channel_title"] == "Metrics Channel"
    assert summary_data["data"]["pending_count"] == 2
    assert summary_data["data"]["approved_count"] == 0
    assert summary_data["data"]["total_count"] == 2


# ============================================================================
# Phase 4: Join Request Action Engine Tests (Approve / Decline / Batch)
# ============================================================================

@pytest.mark.asyncio
async def test_approve_single_join_request_success(
    async_client,
    mock_client_manager,
    mock_pending_join_requests,
    db_session,
):
    """Test approving a single join request via POST /{channel_id}/join-requests/{user_id}/approve."""
    phone = "+12025550401"
    account_repo = TelegramRepository(db_session)
    account = await account_repo.create_or_update(
        phone_number=phone,
        telegram_user_id=88881111,
        auth_status="authenticated",
        mark_connected=True,
    )

    channel_repo = TelegramChannelRepository(db_session)
    channel = await channel_repo.upsert_channel(
        account_id=account.id,
        telegram_channel_id=100888111,
        title="Approval VIP Channel",
        channel_type="broadcast",
        role="creator",
        is_creator=True,
        can_invite_users=True,
    )

    mock_client_manager.fetch_pending_join_requests = AsyncMock(
        return_value=mock_pending_join_requests
    )
    mock_client_manager.hide_chat_join_request = AsyncMock(return_value=True)

    # Sync join requests first
    await async_client.post(f"/api/v1/channels/{channel.id}/join-requests/sync?phone_number={phone}")

    # Approve Alice (555111222)
    response = await async_client.post(
        f"/api/v1/channels/{channel.id}/join-requests/555111222/approve?phone_number={phone}"
    )
    assert response.status_code == 200
    data = response.json()
    assert data["success"] is True
    assert data["data"]["telegram_user_id"] == 555111222
    assert data["data"]["action"] == "approved"
    assert data["data"]["status"] == "approved"

    # Verify MTProto manager was called with approved=True
    mock_client_manager.hide_chat_join_request.assert_awaited_once_with(
        phone=phone,
        telegram_channel_id=100888111,
        telegram_user_id=555111222,
        approved=True,
        access_hash=None,
    )

    # Verify status in database
    req_repo = TelegramJoinRequestRepository(db_session)
    req = await req_repo.get_by_channel_and_user(channel.id, 555111222)
    assert req is not None
    assert req.status == "approved"
    assert req.approved_by == 88881111


@pytest.mark.asyncio
async def test_decline_single_join_request_success(
    async_client,
    mock_client_manager,
    mock_pending_join_requests,
    db_session,
):
    """Test declining a single join request via POST /{channel_id}/join-requests/{user_id}/decline."""
    phone = "+12025550402"
    account_repo = TelegramRepository(db_session)
    account = await account_repo.create_or_update(
        phone_number=phone,
        telegram_user_id=88882222,
        auth_status="authenticated",
        mark_connected=True,
    )

    channel_repo = TelegramChannelRepository(db_session)
    channel = await channel_repo.upsert_channel(
        account_id=account.id,
        telegram_channel_id=100888222,
        title="Decline VIP Channel",
        channel_type="broadcast",
        role="creator",
        is_creator=True,
        can_invite_users=True,
    )

    mock_client_manager.fetch_pending_join_requests = AsyncMock(
        return_value=mock_pending_join_requests
    )
    mock_client_manager.hide_chat_join_request = AsyncMock(return_value=True)

    # Sync join requests first
    await async_client.post(f"/api/v1/channels/{channel.id}/join-requests/sync?phone_number={phone}")

    # Decline Bob (555333444)
    response = await async_client.post(
        f"/api/v1/channels/{channel.id}/join-requests/555333444/decline?phone_number={phone}"
    )
    assert response.status_code == 200
    data = response.json()
    assert data["success"] is True
    assert data["data"]["telegram_user_id"] == 555333444
    assert data["data"]["action"] == "declined"
    assert data["data"]["status"] == "declined"

    # Verify MTProto manager was called with approved=False
    mock_client_manager.hide_chat_join_request.assert_awaited_once_with(
        phone=phone,
        telegram_channel_id=100888222,
        telegram_user_id=555333444,
        approved=False,
        access_hash=None,
    )

    # Verify status in database
    req_repo = TelegramJoinRequestRepository(db_session)
    req = await req_repo.get_by_channel_and_user(channel.id, 555333444)
    assert req is not None
    assert req.status == "declined"


@pytest.mark.asyncio
async def test_approve_join_request_permission_denied(
    async_client,
    mock_client_manager,
    db_session,
):
    """Test approving fails when account lacks can_invite_users permission."""
    phone = "+12025550403"
    account_repo = TelegramRepository(db_session)
    account = await account_repo.create_or_update(
        phone_number=phone,
        telegram_user_id=88883333,
        auth_status="authenticated",
        mark_connected=True,
    )

    channel_repo = TelegramChannelRepository(db_session)
    channel = await channel_repo.upsert_channel(
        account_id=account.id,
        telegram_channel_id=100888333,
        title="Restricted Channel",
        channel_type="broadcast",
        role="administrator",
        is_creator=False,
        can_invite_users=False,  # Forbidden
    )

    response = await async_client.post(
        f"/api/v1/channels/{channel.id}/join-requests/555111222/approve?phone_number={phone}"
    )
    assert response.status_code == 403
    data = response.json()
    assert data["success"] is False
    assert data["error_code"] == "PERMISSION_DENIED"


@pytest.mark.asyncio
async def test_batch_process_join_requests(
    async_client,
    mock_client_manager,
    mock_pending_join_requests,
    db_session,
):
    """Test batch approval of multiple join requests."""
    phone = "+12025550404"
    account_repo = TelegramRepository(db_session)
    account = await account_repo.create_or_update(
        phone_number=phone,
        telegram_user_id=88884444,
        auth_status="authenticated",
        mark_connected=True,
    )

    channel_repo = TelegramChannelRepository(db_session)
    channel = await channel_repo.upsert_channel(
        account_id=account.id,
        telegram_channel_id=100888444,
        title="Batch Approval Channel",
        channel_type="broadcast",
        role="creator",
        is_creator=True,
        can_invite_users=True,
    )

    mock_client_manager.fetch_pending_join_requests = AsyncMock(
        return_value=mock_pending_join_requests
    )
    mock_client_manager.hide_chat_join_request = AsyncMock(return_value=True)

    # Sync
    await async_client.post(f"/api/v1/channels/{channel.id}/join-requests/sync?phone_number={phone}")

    # Batch approve both Alice and Bob
    response = await async_client.post(
        f"/api/v1/channels/{channel.id}/join-requests/batch",
        json={
            "user_ids": [555111222, 555333444],
            "action": "approve",
            "phone_number": phone,
        },
    )
    assert response.status_code == 200
    data = response.json()
    assert data["success"] is True
    assert data["data"]["action"] == "approved"
    assert data["data"]["total_requested"] == 2
    assert data["data"]["successful_count"] == 2
    assert data["data"]["failed_count"] == 0
    assert len(data["data"]["results"]) == 2

    # Check both database records updated
    req_repo = TelegramJoinRequestRepository(db_session)
    req1 = await req_repo.get_by_channel_and_user(channel.id, 555111222)
    req2 = await req_repo.get_by_channel_and_user(channel.id, 555333444)
    assert req1.status == "approved"
    assert req2.status == "approved"


@pytest.mark.asyncio
async def test_approve_all_join_requests(
    async_client,
    mock_client_manager,
    mock_pending_join_requests,
    db_session,
):
    """Test approving all pending join requests via POST /{channel_id}/join-requests/approve-all."""
    phone = "+12025550405"
    account_repo = TelegramRepository(db_session)
    account = await account_repo.create_or_update(
        phone_number=phone,
        telegram_user_id=88885555,
        auth_status="authenticated",
        mark_connected=True,
    )

    channel_repo = TelegramChannelRepository(db_session)
    channel = await channel_repo.upsert_channel(
        account_id=account.id,
        telegram_channel_id=100888555,
        title="Approve All Channel",
        channel_type="broadcast",
        role="creator",
        is_creator=True,
        can_invite_users=True,
    )

    mock_client_manager.fetch_pending_join_requests = AsyncMock(
        return_value=mock_pending_join_requests
    )
    mock_client_manager.hide_all_chat_join_requests = AsyncMock(return_value=True)

    # Sync
    await async_client.post(f"/api/v1/channels/{channel.id}/join-requests/sync?phone_number={phone}")

    # Approve All
    response = await async_client.post(
        f"/api/v1/channels/{channel.id}/join-requests/approve-all?phone_number={phone}"
    )
    assert response.status_code == 200
    data = response.json()
    assert data["success"] is True
    assert data["data"]["action"] == "approved"
    assert data["data"]["affected_count"] == 2

    # Verify MTProto manager was called
    mock_client_manager.hide_all_chat_join_requests.assert_awaited_once_with(
        phone=phone,
        telegram_channel_id=100888555,
        approved=True,
        link=None,
        access_hash=None,
    )

    # Verify DB records updated to approved
    req_repo = TelegramJoinRequestRepository(db_session)
    req1 = await req_repo.get_by_channel_and_user(channel.id, 555111222)
    req2 = await req_repo.get_by_channel_and_user(channel.id, 555333444)
    assert req1.status == "approved"
    assert req2.status == "approved"


@pytest.mark.asyncio
async def test_decline_all_join_requests(
    async_client,
    mock_client_manager,
    mock_pending_join_requests,
    db_session,
):
    """Test declining all pending join requests via POST /{channel_id}/join-requests/decline-all."""
    phone = "+12025550406"
    account_repo = TelegramRepository(db_session)
    account = await account_repo.create_or_update(
        phone_number=phone,
        telegram_user_id=88886666,
        auth_status="authenticated",
        mark_connected=True,
    )

    channel_repo = TelegramChannelRepository(db_session)
    channel = await channel_repo.upsert_channel(
        account_id=account.id,
        telegram_channel_id=100888666,
        title="Decline All Channel",
        channel_type="broadcast",
        role="creator",
        is_creator=True,
        can_invite_users=True,
    )

    mock_client_manager.fetch_pending_join_requests = AsyncMock(
        return_value=mock_pending_join_requests
    )
    mock_client_manager.hide_all_chat_join_requests = AsyncMock(return_value=True)

    # Sync
    await async_client.post(f"/api/v1/channels/{channel.id}/join-requests/sync?phone_number={phone}")

    # Decline All
    response = await async_client.post(
        f"/api/v1/channels/{channel.id}/join-requests/decline-all?phone_number={phone}"
    )
    assert response.status_code == 200
    data = response.json()
    assert data["success"] is True
    assert data["data"]["action"] == "declined"
    assert data["data"]["affected_count"] == 2

    # Verify DB records updated to declined
    req_repo = TelegramJoinRequestRepository(db_session)
    req1 = await req_repo.get_by_channel_and_user(channel.id, 555111222)
    req2 = await req_repo.get_by_channel_and_user(channel.id, 555333444)
    assert req1.status == "declined"
    assert req2.status == "declined"


@pytest.mark.asyncio
async def test_action_flood_wait_handling(
    async_client,
    mock_client_manager,
    mock_pending_join_requests,
    db_session,
):
    """Test handling Telegram FloodWaitError gracefully during join request action."""
    phone = "+12025550407"
    account_repo = TelegramRepository(db_session)
    account = await account_repo.create_or_update(
        phone_number=phone,
        telegram_user_id=88887777,
        auth_status="authenticated",
        mark_connected=True,
    )

    channel_repo = TelegramChannelRepository(db_session)
    channel = await channel_repo.upsert_channel(
        account_id=account.id,
        telegram_channel_id=100888777,
        title="FloodWait Channel",
        channel_type="broadcast",
        role="creator",
        is_creator=True,
        can_invite_users=True,
    )

    mock_client_manager.fetch_pending_join_requests = AsyncMock(
        return_value=mock_pending_join_requests
    )
    mock_client_manager.hide_chat_join_request = AsyncMock(
        side_effect=TelegramFloodWaitError(seconds=45)
    )

    # Sync
    await async_client.post(f"/api/v1/channels/{channel.id}/join-requests/sync?phone_number={phone}")

    # Attempt to approve Alice, expecting 429
    response = await async_client.post(
        f"/api/v1/channels/{channel.id}/join-requests/555111222/approve?phone_number={phone}"
    )
    assert response.status_code == 429
    data = response.json()
    assert data["success"] is False
    assert "rate limit" in data["message"].lower() or "45 seconds" in data["message"].lower()
    assert data["error_code"] == "FLOOD_WAIT"


@pytest.mark.asyncio
async def test_reconcile_telegram_side_approvals_and_declines(
    async_client,
    mock_client_manager,
    db_session,
):
    """When requests are accepted/declined directly inside Telegram app (leaving only 2 pending),
    reconciliation promotes members to 'approved' (and CRM 'member') and marks others 'declined'.
    """
    from app.repositories.crm_repository import CrmRepository

    phone = "+12025550499"
    account_repo = TelegramRepository(db_session)
    account = await account_repo.create_or_update(
        phone_number=phone,
        telegram_user_id=88889999,
        auth_status="authenticated",
        mark_connected=True,
    )

    channel_repo = TelegramChannelRepository(db_session)
    channel = await channel_repo.upsert_channel(
        account_id=account.id,
        telegram_channel_id=100888999,
        title="Telegram Direct Approval Channel",
        channel_type="broadcast",
        role="creator",
        is_creator=True,
        can_invite_users=True,
    )

    now = datetime.now(timezone.utc)
    req_repo = TelegramJoinRequestRepository(db_session)
    # Seed 5 previously synced pending rows in DB (users 1..5)
    for uid in [101, 102, 103, 104, 105]:
        await req_repo.upsert_request(
            channel_id=channel.id,
            telegram_user_id=uid,
            first_name=f"User{uid}",
            requested_at=now,
            invite_link="https://t.me/+DirectApproveLink",
            status="pending",
        )

    # Now Telegram has ONLY 2 pending users (104, 105); 101 & 102 were approved on Telegram, 103 declined
    mock_client_manager.fetch_pending_join_requests = AsyncMock(
        return_value={
            "total_count": 2,
            "requests": [
                {
                    "telegram_user_id": 104,
                    "first_name": "User104",
                    "last_name": None,
                    "username": None,
                    "phone_number": None,
                    "bio": None,
                    "is_bot": False,
                    "is_premium": False,
                    "invite_link": "https://t.me/+DirectApproveLink",
                    "requested_at": now,
                    "approved_by": None,
                },
                {
                    "telegram_user_id": 105,
                    "first_name": "User105",
                    "last_name": None,
                    "username": None,
                    "phone_number": None,
                    "bio": None,
                    "is_bot": False,
                    "is_premium": False,
                    "invite_link": "https://t.me/+DirectApproveLink",
                    "requested_at": now,
                    "approved_by": None,
                },
            ],
        }
    )
    mock_client_manager.fetch_channel_invite_links = AsyncMock(return_value=[])
    mock_client_manager.fetch_approved_join_importers = AsyncMock(
        return_value={"total_count": 0, "requests": []}
    )
    mock_client_manager.check_channel_participants = AsyncMock(return_value={101, 102})

    sync_resp = await async_client.post(
        f"/api/v1/channels/{channel.id}/join-requests/sync?phone_number={phone}"
    )
    assert sync_resp.status_code == 200
    assert sync_resp.json()["data"]["synced_count"] == 2

    counts = await req_repo.get_counts(channel.id)
    assert counts["total_pending"] == 2
    assert counts["total_approved"] == 2
    assert counts["total_declined"] == 1

    # Verify CRM contacts promoted for 101 and 102
    crm_repo = CrmRepository(db_session)
    c101 = await crm_repo.get_by_telegram_user_id(101)
    assert c101 is not None
    assert c101.lifecycle_stage == "member"



