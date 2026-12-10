"""Integration tests for Meta Ads Integration & Campaign Attribution (Phase 6)."""

from datetime import datetime, timezone
from unittest.mock import AsyncMock
import pytest

from app.managers.meta_ads_manager import get_meta_ads_manager
from app.repositories.channel_repository import TelegramChannelRepository
from app.repositories.join_request_repository import TelegramJoinRequestRepository
from app.repositories.meta_campaign_repository import MetaCampaignRepository
from app.repositories.telegram_repository import TelegramRepository


@pytest.fixture
def mock_meta_campaigns():
    """Mock campaigns returned by Meta Graph API."""
    return [
        {
            "ad_account_id": "act_1649184795618582",
            "campaign_id": "120255315117860581",
            "name": "XAUUSD Gold Signals Campaign",
            "status": "ACTIVE",
            "objective": "OUTCOME_TRAFFIC",
            "spend": 100.0,
            "currency": "USD",
            "impressions": 10000,
            "clicks": 500,
            "cpc": 0.20,
            "cpm": 10.0,
        }
    ]


@pytest.mark.asyncio
async def test_sync_meta_campaigns_success(
    async_client,
    mock_meta_campaigns,
    monkeypatch,
):
    """Test POST /api/v1/meta/campaigns/sync."""
    manager = get_meta_ads_manager()
    monkeypatch.setattr(
        manager,
        "get_campaigns_with_insights",
        AsyncMock(return_value=mock_meta_campaigns),
    )

    response = await async_client.post(
        "/api/v1/meta/campaigns/sync",
        json={
            "ad_account_id": "act_1649184795618582",
            "access_token": "mock_token_12345",
        },
    )
    assert response.status_code == 200
    data = response.json()
    assert data["success"] is True
    assert data["data"]["synced_count"] == 1
    assert data["data"]["campaigns"][0]["campaign_id"] == "120255315117860581"
    assert data["data"]["campaigns"][0]["spend"] == 100.0


@pytest.mark.asyncio
async def test_link_campaign_and_get_attribution(
    async_client,
    mock_meta_campaigns,
    db_session,
    monkeypatch,
):
    """Test linking a campaign to a channel and calculating CPJ attribution."""
    manager = get_meta_ads_manager()
    monkeypatch.setattr(
        manager,
        "get_campaigns_with_insights",
        AsyncMock(return_value=mock_meta_campaigns),
    )

    # 1. Sync campaign
    await async_client.post(
        "/api/v1/meta/campaigns/sync",
        json={"ad_account_id": "act_1649184795618582", "access_token": "mock_token"},
    )

    # 2. Set up Telegram Account & Channel
    acc_repo = TelegramRepository(db_session)
    account = await acc_repo.create_or_update(
        phone_number="+12025550601",
        telegram_user_id=111222333,
        auth_status="authenticated",
        mark_connected=True,
    )
    chan_repo = TelegramChannelRepository(db_session)
    channel = await chan_repo.upsert_channel(
        account_id=account.id,
        telegram_channel_id=100666777,
        title="Attribution Gold VIP",
        channel_type="broadcast",
        role="creator",
        is_creator=True,
        can_invite_users=True,
    )

    campaign_link = "https://t.me/+GoldAttributionLink"

    # 3. Link Campaign
    link_resp = await async_client.post(
        "/api/v1/meta/campaigns/120255315117860581/link",
        json={
            "channel_id": channel.id,
            "invite_link": campaign_link,
        },
    )
    assert link_resp.status_code == 200
    assert link_resp.json()["data"]["associated_channel_id"] == channel.id
    assert link_resp.json()["data"]["associated_invite_link"] == campaign_link

    # 4. Insert Join Requests for this link (5 total: 3 approved, 2 pending)
    req_repo = TelegramJoinRequestRepository(db_session)
    now = datetime.now(timezone.utc)
    for i in range(1, 4):
        await req_repo.upsert_request(
            channel_id=channel.id,
            telegram_user_id=600000 + i,
            first_name=f"ApprovedUser{i}",
            requested_at=now,
            invite_link=campaign_link,
            status="approved",
        )
    for i in range(4, 6):
        await req_repo.upsert_request(
            channel_id=channel.id,
            telegram_user_id=600000 + i,
            first_name=f"PendingUser{i}",
            requested_at=now,
            invite_link=campaign_link,
            status="pending",
        )

    # 5. Fetch Attribution Report
    attr_resp = await async_client.get(
        "/api/v1/meta/campaigns/120255315117860581/attribution"
    )
    assert attr_resp.status_code == 200
    report = attr_resp.json()["data"]

    assert report["campaign_id"] == "120255315117860581"
    assert report["total_spend"] == 100.0
    assert report["total_clicks"] == 500
    assert report["total_join_requests"] == 5
    assert report["total_approved_members"] == 3
    assert report["total_pending_requests"] == 2
    assert report["cost_per_join"] == 20.0  # 100 / 5 = $20 per join request
    assert report["cost_per_approved_member"] == 33.33  # 100 / 3 = $33.33 per member
    assert report["click_to_join_rate_pct"] == 1.0  # (5 / 500) * 100 = 1.0%


@pytest.mark.asyncio
async def test_live_date_range_meta_insights_and_cpr_rules(
    async_client,
    monkeypatch,
):
    """Verify date-filtered live Meta Insights parsing & manual/formula/event CPR rules."""
    sample_live_campaigns = [
        {
            "ad_account_id": "act_1649184795618582",
            "campaign_id": "120255315117860581",
            "name": "XAUUSD | 24.10",
            "status": "ACTIVE",
            "objective": "OUTCOME_LEADS",
            "spend": 120.78,
            "currency": "INR",
            "impressions": 522,
            "reach": 486,
            "frequency": 1.074074,
            "clicks": 10,
            "inline_link_clicks": 7,
            "outbound_clicks": 7,
            "ctr": 1.915709,
            "cpc": 12.078,
            "cpm": 231.37931,
            "actions": [
                {"action_type": "link_click", "value": "7"},
                {"action_type": "offsite_conversion.fb_pixel_custom", "value": "6"},
                {"action_type": "landing_page_view", "value": "5"},
                {"action_type": "post_engagement", "value": "79"},
                {"action_type": "video_view", "value": "72"},
            ],
            "conversions": [
                {"action_type": "subscribe_website", "value": "3"},
                {"action_type": "subscribe_total", "value": "3"},
                {"action_type": "start_trial_total", "value": "3"},
            ],
            "cost_per_action_type": [
                {"action_type": "offsite_start_trial_add_20_s_calls", "value": "40.26"},
                {"action_type": "landing_page_view", "value": "24.156"},
                {"action_type": "link_click", "value": "17.254286"},
            ],
            "date_start": "2026-12-01",
            "date_stop": "2026-12-01",
        }
    ]

    manager = get_meta_ads_manager()
    mock_fetch = AsyncMock(return_value=sample_live_campaigns)
    monkeypatch.setattr(manager, "get_campaigns_with_insights", mock_fetch)

    # 1. Query attribution with date range -> calls live Meta manager directly (even with empty DB)
    resp = await async_client.get(
        "/api/v1/meta/attribution/report?start_date=2026-12-01&end_date=2026-12-01"
    )
    assert resp.status_code == 200
    assert mock_fetch.await_count >= 1
    assert mock_fetch.call_args.kwargs["start_date"] == "2026-12-01"
    assert mock_fetch.call_args.kwargs["end_date"] == "2026-12-01"

    item = resp.json()["data"]["items"][0]
    summary = resp.json()["data"]["summary"]
    assert summary["total_campaigns"] == 1
    assert summary["total_spend"] == 120.78
    assert summary["overall_cpr"] == 40.26
    assert item["is_live_data"] is True
    assert item["currency"] == "INR"
    assert item["total_spend"] == 120.78
    assert item["total_reach"] == 486
    assert item["primary_results"] == 3  # auto picks subscribe_total = 3
    assert item["cost_per_result"] == 40.26

    # Check offsite_start_trial_add_20_s_calls inferred from cost_per_action_type
    breakdown_map = {e["action_type"]: e for e in item["events_breakdown"]}
    assert breakdown_map["offsite_start_trial_add_20_s_calls"]["cost_per_action"] == 40.26
    assert breakdown_map["offsite_start_trial_add_20_s_calls"]["value"] == 3

    # 2. Switch CPR rule to meta_event: offsite_conversion.fb_pixel_custom (6)
    rule_resp = await async_client.patch(
        "/api/v1/meta/campaigns/120255315117860581/cpr-rule",
        json={
            "result_mode": "meta_event",
            "result_event_name": "offsite_conversion.fb_pixel_custom",
        },
    )
    assert rule_resp.status_code == 200

    resp2 = await async_client.get(
        "/api/v1/meta/attribution/report?start_date=2026-12-01&end_date=2026-12-01"
    )
    item2 = resp2.json()["data"]["items"][0]
    assert item2["primary_results"] == 6
    assert item2["cost_per_result"] == 20.13

    # 3. Switch CPR rule to formula (subscribe_total [3] + landing_page_view [5] = 8)
    await async_client.patch(
        "/api/v1/meta/campaigns/120255315117860581/cpr-rule",
        json={
            "result_mode": "formula",
            "result_formula_events": ["subscribe_total", "landing_page_view"],
            "manual_result_label": "Sub + LPV",
        },
    )
    resp3 = await async_client.get(
        "/api/v1/meta/attribution/report?start_date=2026-12-01&end_date=2026-12-01"
    )
    item3 = resp3.json()["data"]["items"][0]
    assert item3["primary_results"] == 8
    assert item3["primary_result_label"] == "Sub + LPV"
    assert item3["cost_per_result"] == 15.1  # 120.78 / 8 = 15.0975 -> 15.1

    # 4. Switch CPR rule to manual built results (4)
    await async_client.patch(
        "/api/v1/meta/campaigns/120255315117860581/cpr-rule",
        json={
            "result_mode": "manual",
            "manual_results_count": 4,
            "manual_result_label": "Booked Calls",
        },
    )
    resp4 = await async_client.get(
        "/api/v1/meta/attribution/report?start_date=2026-12-01&end_date=2026-12-01"
    )
    item4 = resp4.json()["data"]["items"][0]
    assert item4["primary_results"] == 4
    assert item4["primary_result_label"] == "Booked Calls"
    assert item4["cost_per_result"] == 30.2  # 120.78 / 4 = 30.195 -> 30.2


@pytest.mark.asyncio
async def test_multi_account_hierarchy_sync_upserts_and_priority_mapping(
    async_client,
    db_session,
    monkeypatch,
):
    """Verify full Account -> Campaign -> Ad Set -> Ad sync, duplicate prevention, and Ad -> Ad Set -> Campaign priority."""
    manager = get_meta_ads_manager()

    accounts_batch_1 = [
        {
            "account_id": "act_1001",
            "raw_account_id": "1001",
            "name": "Primary Ad Account",
            "account_status": 1,
            "currency": "INR",
            "timezone_name": "Asia/Kolkata",
            "timezone_offset_hours_utc": 5.5,
            "amount_spent": 5000.0,
            "balance": 1000.0,
        },
        {
            "account_id": "act_1002",
            "raw_account_id": "1002",
            "name": "Secondary Ad Account",
            "account_status": 1,
            "currency": "USD",
            "timezone_name": "UTC",
            "timezone_offset_hours_utc": 0.0,
            "amount_spent": 200.0,
            "balance": 50.0,
        },
    ]

    accounts_batch_2 = accounts_batch_1 + [
        {
            "account_id": "act_1003",
            "raw_account_id": "1003",
            "name": "Newly Discovered Account",
            "account_status": 1,
            "currency": "INR",
            "timezone_name": "Asia/Kolkata",
            "timezone_offset_hours_utc": 5.5,
            "amount_spent": 100.0,
            "balance": 500.0,
        }
    ]

    sync_round = {"n": 1}

    async def fake_accessible_accounts(*args, **kwargs):
        return accounts_batch_1 if sync_round["n"] == 1 else accounts_batch_2

    async def fake_account_hierarchy(ad_account_id, **kwargs):
        if ad_account_id == "act_1001":
            ads_list = [
                {
                    "ad_account_id": "act_1001",
                    "campaign_id": "camp_1",
                    "adset_id": "adset_1",
                    "ad_id": "ad_1",
                    "name": "Ad Override",
                    "status": "ACTIVE",
                    "spend": 60.0,
                    "currency": "INR",
                    "impressions": 600,
                    "reach": 500,
                    "frequency": 1.2,
                    "clicks": 30,
                    "inline_link_clicks": 25,
                    "outbound_clicks": 25,
                    "ctr": 5.0,
                    "cpc": 2.0,
                    "cpm": 100.0,
                    "actions": [],
                    "conversions": [],
                    "cost_per_action_type": [],
                },
                {
                    "ad_account_id": "act_1001",
                    "campaign_id": "camp_1",
                    "adset_id": "adset_1",
                    "ad_id": "ad_2",
                    "name": "Ad Inherit AdSet",
                    "status": "ACTIVE",
                    "spend": 40.0,
                    "currency": "INR",
                    "impressions": 400,
                    "reach": 350,
                    "frequency": 1.1,
                    "clicks": 20,
                    "inline_link_clicks": 15,
                    "outbound_clicks": 15,
                    "ctr": 5.0,
                    "cpc": 2.0,
                    "cpm": 100.0,
                    "actions": [],
                    "conversions": [],
                    "cost_per_action_type": [],
                },
                {
                    "ad_account_id": "act_1001",
                    "campaign_id": "camp_1",
                    "adset_id": "adset_2",
                    "ad_id": "ad_3",
                    "name": "Ad Inherit Campaign",
                    "status": "ACTIVE",
                    "spend": 50.0,
                    "currency": "INR",
                    "impressions": 500,
                    "reach": 450,
                    "frequency": 1.1,
                    "clicks": 25,
                    "inline_link_clicks": 20,
                    "outbound_clicks": 20,
                    "ctr": 5.0,
                    "cpc": 2.0,
                    "cpm": 100.0,
                    "actions": [],
                    "conversions": [],
                    "cost_per_action_type": [],
                },
            ]
            if sync_round["n"] >= 2:
                ads_list.append(
                    {
                        "ad_account_id": "act_1001",
                        "campaign_id": "camp_1",
                        "adset_id": "adset_2",
                        "ad_id": "ad_4_new",
                        "name": "Newly Created Ad",
                        "status": "ACTIVE",
                        "spend": 25.0,
                        "currency": "INR",
                        "impressions": 250,
                        "reach": 200,
                        "frequency": 1.2,
                        "clicks": 10,
                        "inline_link_clicks": 8,
                        "outbound_clicks": 8,
                        "ctr": 4.0,
                        "cpc": 2.5,
                        "cpm": 100.0,
                        "actions": [],
                        "conversions": [],
                        "cost_per_action_type": [],
                    }
                )
            return {
                "account": accounts_batch_2[0],
                "campaigns": [
                    {
                        "ad_account_id": "act_1001",
                        "campaign_id": "camp_1",
                        "name": "Main Hierarchy Campaign",
                        "status": "ACTIVE",
                        "objective": "OUTCOME_LEADS",
                        "spend": 150.0,
                        "currency": "INR",
                        "impressions": 1500,
                        "reach": 1300,
                        "frequency": 1.15,
                        "clicks": 75,
                        "inline_link_clicks": 60,
                        "outbound_clicks": 60,
                        "ctr": 5.0,
                        "cpc": 2.0,
                        "cpm": 100.0,
                        "actions": [],
                        "conversions": [],
                        "cost_per_action_type": [],
                    }
                ],
                "adsets": [
                    {
                        "ad_account_id": "act_1001",
                        "campaign_id": "camp_1",
                        "adset_id": "adset_1",
                        "name": "AdSet With Override",
                        "status": "ACTIVE",
                        "spend": 100.0,
                        "currency": "INR",
                        "impressions": 1000,
                        "reach": 850,
                        "frequency": 1.18,
                        "clicks": 50,
                        "inline_link_clicks": 40,
                        "outbound_clicks": 40,
                        "ctr": 5.0,
                        "cpc": 2.0,
                        "cpm": 100.0,
                        "actions": [],
                        "conversions": [],
                        "cost_per_action_type": [],
                    },
                    {
                        "ad_account_id": "act_1001",
                        "campaign_id": "camp_1",
                        "adset_id": "adset_2",
                        "name": "AdSet Inheriting Campaign",
                        "status": "ACTIVE",
                        "spend": 50.0,
                        "currency": "INR",
                        "impressions": 500,
                        "reach": 450,
                        "frequency": 1.11,
                        "clicks": 25,
                        "inline_link_clicks": 20,
                        "outbound_clicks": 20,
                        "ctr": 5.0,
                        "cpc": 2.0,
                        "cpm": 100.0,
                        "actions": [],
                        "conversions": [],
                        "cost_per_action_type": [],
                    },
                ],
                "ads": ads_list,
            }
        elif ad_account_id == "act_1002":
            return {
                "account": accounts_batch_2[1],
                "campaigns": [
                    {
                        "ad_account_id": "act_1002",
                        "campaign_id": "camp_2",
                        "name": "USD Secondary Campaign",
                        "status": "PAUSED",
                        "objective": "OUTCOME_TRAFFIC",
                        "spend": 45.0,
                        "currency": "USD",
                        "impressions": 900,
                        "reach": 800,
                        "frequency": 1.12,
                        "clicks": 35,
                        "inline_link_clicks": 30,
                        "outbound_clicks": 30,
                        "ctr": 3.89,
                        "cpc": 1.29,
                        "cpm": 50.0,
                        "actions": [],
                        "conversions": [],
                        "cost_per_action_type": [],
                    }
                ],
                "adsets": [],
                "ads": [],
            }
        else:
            return {
                "account": accounts_batch_2[2],
                "campaigns": [
                    {
                        "ad_account_id": "act_1003",
                        "campaign_id": "camp_3_new",
                        "name": "Discovered Account Campaign",
                        "status": "ACTIVE",
                        "objective": "OUTCOME_SALES",
                        "spend": 90.0,
                        "currency": "INR",
                        "impressions": 700,
                        "reach": 600,
                        "frequency": 1.16,
                        "clicks": 28,
                        "inline_link_clicks": 24,
                        "outbound_clicks": 24,
                        "ctr": 4.0,
                        "cpc": 3.21,
                        "cpm": 128.57,
                        "actions": [],
                        "conversions": [],
                        "cost_per_action_type": [],
                    }
                ],
                "adsets": [],
                "ads": [],
            }

    monkeypatch.setattr(manager, "get_accessible_ad_accounts", fake_accessible_accounts)
    monkeypatch.setattr(manager, "get_account_hierarchy_with_insights", fake_account_hierarchy)

    # 1. Run Initial Full Sync (discovers 2 accounts, 2 campaigns, 2 adsets, 3 ads)
    sync1 = await async_client.post("/api/v1/meta/sync")
    assert sync1.status_code == 200
    d1 = sync1.json()["data"]
    assert d1["accounts_discovered"] == 2
    assert d1["accounts_synced"] == 2
    assert d1["campaigns_synced"] == 2
    assert d1["adsets_synced"] == 2
    assert d1["ads_synced"] == 3
    assert d1["status"] == "completed"

    # 2. Set up Telegram Channels & map at all 3 levels (Campaign, Ad Set, Ad)
    acc_repo = TelegramRepository(db_session)
    tg_acc = await acc_repo.create_or_update(
        phone_number="+12025550777",
        telegram_user_id=777888999,
        auth_status="authenticated",
        mark_connected=True,
    )
    chan_repo = TelegramChannelRepository(db_session)
    ch_camp = await chan_repo.upsert_channel(
        account_id=tg_acc.id, telegram_channel_id=100111001, title="Campaign Channel", channel_type="broadcast", role="creator", is_creator=True, can_invite_users=True
    )
    ch_adset = await chan_repo.upsert_channel(
        account_id=tg_acc.id, telegram_channel_id=100111002, title="AdSet Channel", channel_type="broadcast", role="creator", is_creator=True, can_invite_users=True
    )
    ch_ad = await chan_repo.upsert_channel(
        account_id=tg_acc.id, telegram_channel_id=100111003, title="Ad Channel", channel_type="broadcast", role="creator", is_creator=True, can_invite_users=True
    )

    assert (await async_client.post("/api/v1/meta/campaigns/camp_1/link", json={"channel_id": ch_camp.id})).status_code == 200
    assert (await async_client.post("/api/v1/meta/adsets/adset_1/link", json={"channel_id": ch_adset.id})).status_code == 200
    assert (await async_client.post("/api/v1/meta/ads/ad_1/link", json={"channel_id": ch_ad.id})).status_code == 200

    # 3. Verify priority resolution Ad -> Ad Set -> Campaign on Ads attribution & listing
    ads_attr = await async_client.get("/api/v1/meta/attribution/report?level=ad&linked_only=true&page_size=20")
    assert ads_attr.status_code == 200
    by_ad = {r["ad_id"]: r for r in ads_attr.json()["data"]["items"]}
    assert by_ad["ad_1"]["channel_id"] == ch_ad.id
    assert by_ad["ad_1"]["mapping_source"] == "ad"
    assert by_ad["ad_2"]["channel_id"] == ch_adset.id
    assert by_ad["ad_2"]["mapping_source"] == "adset"
    assert by_ad["ad_3"]["channel_id"] == ch_camp.id
    assert by_ad["ad_3"]["mapping_source"] == "campaign"

    # 4. Run Second Sync with a new 3rd account & 4th ad: must prevent duplicates & preserve mappings
    sync_round["n"] = 2
    sync2 = await async_client.post("/api/v1/meta/sync")
    assert sync2.status_code == 200
    d2 = sync2.json()["data"]
    assert d2["accounts_discovered"] == 3
    assert d2["accounts_synced"] == 3
    assert d2["campaigns_synced"] == 3
    assert d2["adsets_synced"] == 2
    assert d2["ads_synced"] == 4

    # Check status & pagination confirm exact unique totals (no duplicates!)
    status_resp = await async_client.get("/api/v1/meta/sync/status")
    assert status_resp.status_code == 200
    s_data = status_resp.json()["data"]
    assert s_data["total_accounts"] == 3
    assert s_data["total_campaigns"] == 3
    assert s_data["total_adsets"] == 2
    assert s_data["total_ads"] == 4
    assert s_data["latest_sync"]["status"] == "completed"

    # Verify paginated accounts endpoint & preserved ad override after re-sync
    acc_page = await async_client.get("/api/v1/meta/accounts?page=1&page_size=2")
    assert acc_page.status_code == 200
    assert acc_page.json()["data"]["total"] == 3
    assert len(acc_page.json()["data"]["items"]) == 2

    # Unlink Ad override -> verify automatic fallback to parent AdSet
    unlink_resp = await async_client.post("/api/v1/meta/ads/ad_1/link", json={"channel_id": None})
    assert unlink_resp.status_code == 200
    assert unlink_resp.json()["data"]["effective_channel_id"] == ch_adset.id
    assert unlink_resp.json()["data"]["mapping_source"] == "adset"


