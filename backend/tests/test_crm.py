"""Integration tests for CRM Contacts, Lifecycle & Outreach (Phase 7)."""

from datetime import datetime, timezone
from unittest.mock import AsyncMock
import pytest

from app.repositories.channel_repository import TelegramChannelRepository
from app.repositories.join_request_repository import TelegramJoinRequestRepository
from app.repositories.telegram_repository import TelegramRepository


@pytest.mark.asyncio
async def test_import_contacts_from_requests(
    async_client,
    db_session,
):
    """Test POST /api/v1/crm/contacts/import-from-requests."""
    # 1. Setup Channel
    acc_repo = TelegramRepository(db_session)
    account = await acc_repo.create_or_update(
        phone_number="+12025550701",
        telegram_user_id=777888999,
        auth_status="authenticated",
        mark_connected=True,
    )
    chan_repo = TelegramChannelRepository(db_session)
    channel = await chan_repo.upsert_channel(
        account_id=account.id,
        telegram_channel_id=100777999,
        title="CRM Source Channel",
        channel_type="broadcast",
        role="creator",
        is_creator=True,
        can_invite_users=True,
    )

    # 2. Add Join Requests (one approved, one pending)
    req_repo = TelegramJoinRequestRepository(db_session)
    now = datetime.now(timezone.utc)
    await req_repo.upsert_request(
        channel_id=channel.id,
        telegram_user_id=700101,
        first_name="VIPTrader",
        username="viptrader",
        requested_at=now,
        status="approved",
        invite_link="https://t.me/+CrmSourceLink",
    )
    await req_repo.upsert_request(
        channel_id=channel.id,
        telegram_user_id=700102,
        first_name="NewLead",
        username="newlead",
        requested_at=now,
        status="pending",
        invite_link="https://t.me/+CrmSourceLink",
    )

    # 3. Import into CRM
    import_resp = await async_client.post(
        f"/api/v1/crm/contacts/import-from-requests?channel_id={channel.id}"
    )
    assert import_resp.status_code == 200
    assert import_resp.json()["data"]["total_imported"] == 2

    # 4. List CRM Contacts
    list_resp = await async_client.get("/api/v1/crm/contacts")
    assert list_resp.status_code == 200
    contacts = list_resp.json()["data"]["items"]
    assert len(contacts) == 2

    c1 = next(c for c in contacts if c["telegram_user_id"] == 700101)
    assert c1["first_name"] == "VIPTrader"
    assert c1["lifecycle_stage"] == "member"

    c2 = next(c for c in contacts if c["telegram_user_id"] == 700102)
    assert c2["first_name"] == "NewLead"
    assert c2["lifecycle_stage"] == "join_requested"


@pytest.mark.asyncio
async def test_update_contact_stage_and_tags(
    async_client,
    db_session,
):
    """Test PATCH /api/v1/crm/contacts/{telegram_user_id}."""
    # Setup channel & import
    acc_repo = TelegramRepository(db_session)
    account = await acc_repo.create_or_update(
        phone_number="+12025550702",
        telegram_user_id=777888002,
        auth_status="authenticated",
        mark_connected=True,
    )
    chan_repo = TelegramChannelRepository(db_session)
    channel = await chan_repo.upsert_channel(
        account_id=account.id,
        telegram_channel_id=100777002,
        title="Promote Channel",
        channel_type="broadcast",
        role="creator",
        is_creator=True,
        can_invite_users=True,
    )
    req_repo = TelegramJoinRequestRepository(db_session)
    now = datetime.now(timezone.utc)
    await req_repo.upsert_request(
        channel_id=channel.id,
        telegram_user_id=700201,
        first_name="HighRoller",
        requested_at=now,
        status="approved",
    )
    await async_client.post(f"/api/v1/crm/contacts/import-from-requests?channel_id={channel.id}")

    # Promote to VIP and add notes
    update_resp = await async_client.patch(
        "/api/v1/crm/contacts/700201",
        json={
            "lifecycle_stage": "vip",
            "tags": ["whale", "gold_club"],
            "notes": "Paid annual subscription via USDT",
        },
    )
    assert update_resp.status_code == 200
    updated = update_resp.json()["data"]
    assert updated["lifecycle_stage"] == "vip"
    assert "whale" in updated["tags"]
    assert updated["notes"] == "Paid annual subscription via USDT"


@pytest.mark.asyncio
async def test_send_direct_message_and_get_history(
    async_client,
    mock_client_manager,
    db_session,
):
    """Test sending an outreach DM and retrieving communication history."""
    phone = "+12025550703"
    acc_repo = TelegramRepository(db_session)
    await acc_repo.create_or_update(
        phone_number=phone,
        telegram_user_id=777888003,
        auth_status="authenticated",
        mark_connected=True,
    )

    mock_client_manager.send_direct_message = AsyncMock(
        return_value={"message_id": 999, "date": datetime.now(timezone.utc), "status": "sent"}
    )

    # Send DM to user 700301
    send_resp = await async_client.post(
        "/api/v1/crm/contacts/700301/send-message",
        json={
            "message_text": "Hey there! Welcome to our exclusive signals group. How can we help you?",
            "phone_number": phone,
        },
    )
    assert send_resp.status_code == 200
    send_data = send_resp.json()["data"]
    assert send_data["telegram_user_id"] == 700301
    assert send_data["status"] == "sent"

    mock_client_manager.send_direct_message.assert_awaited_once_with(
        phone=phone,
        telegram_user_id=700301,
        message="Hey there! Welcome to our exclusive signals group. How can we help you?",
    )

    # Get history
    hist_resp = await async_client.get("/api/v1/crm/contacts/700301/messages")
    assert hist_resp.status_code == 200
    hist_data = hist_resp.json()["data"]
    assert hist_data["total_messages"] == 1
    assert "signals group" in hist_data["messages"][0]["message_text"]

