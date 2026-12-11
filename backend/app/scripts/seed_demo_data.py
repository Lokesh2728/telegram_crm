"""Seed rich demo data across Telegram Account, Channel, Meta Campaigns, Posts, CRM Contacts, and Join Requests."""

import asyncio
from datetime import datetime, timezone, timedelta
from sqlalchemy import select
from app.core.database import async_session_factory
from app.models.telegram_account import TelegramAccount
from app.models.telegram_channel import TelegramChannel
from app.models.meta_ad_campaign import MetaAdCampaign
from app.models.crm_contact import CrmContact
from app.models.telegram_post import TelegramPost
from app.models.telegram_join_request import TelegramJoinRequest

async def seed():
    async with async_session_factory() as session:
        now = datetime.now(timezone.utc)

        # 1. Ensure TelegramAccount exists
        acc_stmt = select(TelegramAccount).where(TelegramAccount.id == 1)
        acc = (await session.execute(acc_stmt)).scalar_one_or_none()
        if not acc:
            acc = TelegramAccount(
                id=1,
                telegram_user_id=1127090143,
                phone_number="+918770286252",
                username="Loki2714",
                first_name="Lokesh",
                last_name="Patel",
                session_name="session_918770286252",
                auth_status="authenticated",
                is_active=True,
                last_connected_at=now,
            )
            session.add(acc)
            await session.flush()
            print("Created TelegramAccount record for Lokesh Patel (+918770286252)")
        else:
            acc.auth_status = "authenticated"
            acc.is_active = True
            await session.flush()

        # 2. Ensure Channel 21 ('Data collection') exists
        ch_stmt = select(TelegramChannel).where(TelegramChannel.id == 21)
        ch = (await session.execute(ch_stmt)).scalar_one_or_none()
        if not ch:
            ch = TelegramChannel(
                id=21,
                account_id=1,
                telegram_channel_id=4315663788,
                title="Data collection",
                channel_type="broadcast",
                role="creator",
                is_creator=True,
                can_invite_users=True,
                can_change_info=True,
                can_post_messages=True,
                can_edit_messages=True,
                can_delete_messages=True,
                can_restrict_members=True,
                can_promote_members=True,
                can_manage_topics=True,
                member_count=1240,
                is_active=True,
                last_synced_at=now,
            )
            session.add(ch)
            await session.flush()
            print("Created TelegramChannel record 'Data collection' (ID: 21)")
        else:
            ch.is_active = True
            await session.flush()

        ch_id = 21

        # 3. Seed Meta Campaigns
        demo_campaigns = [
            MetaAdCampaign(
                ad_account_id="act_71829401928",
                campaign_id="120205819284101",
                name="Alpha Funnel - Telegram Member Acquisition",
                status="ACTIVE",
                objective="OUTCOME_TRAFFIC",
                spend=450.00,
                currency="USD",
                impressions=38500,
                clicks=1280,
                cpc=0.35,
                cpm=11.68,
                associated_channel_id=ch_id,
                associated_invite_link="https://t.me/+AlphaFunnel21",
                last_synced_at=now,
            ),
            MetaAdCampaign(
                ad_account_id="act_71829401928",
                campaign_id="120205819284102",
                name="High-Intent Retargeting - Crypto VIPs",
                status="ACTIVE",
                objective="CONVERSIONS",
                spend=280.50,
                currency="USD",
                impressions=19400,
                clicks=740,
                cpc=0.38,
                cpm=14.45,
                associated_channel_id=ch_id,
                associated_invite_link="https://t.me/+CryptoVipRetarget",
                last_synced_at=now,
            ),
            MetaAdCampaign(
                ad_account_id="act_71829401928",
                campaign_id="120205819284103",
                name="Lookalike 1% - Community Growth",
                status="PAUSED",
                objective="OUTCOME_AWARENESS",
                spend=195.00,
                currency="USD",
                impressions=42000,
                clicks=520,
                cpc=0.37,
                cpm=4.64,
                associated_channel_id=None,
                associated_invite_link=None,
                last_synced_at=now,
            ),
        ]

        for camp in demo_campaigns:
            existing = await session.execute(
                select(MetaAdCampaign).where(MetaAdCampaign.campaign_id == camp.campaign_id)
            )
            if not existing.scalar_one_or_none():
                session.add(camp)

        # 4. Seed Channel Posts
        demo_posts = [
            TelegramPost(
                channel_id=ch_id,
                telegram_message_id=101,
                message_text="🔥 Bitcoin Market Outlook: Key resistance tested at $98,500. Whales accumulating on support dips. Watch volume closely today.",
                media_type="photo",
                views_count=1850,
                forwards_count=84,
                replies_count=26,
                reactions_count=98,
                reactions_breakdown={"🔥": 48, "👍": 32, "🚀": 18},
                is_pinned=True,
                posted_at=now - timedelta(days=2),
            ),
            TelegramPost(
                channel_id=ch_id,
                telegram_message_id=102,
                message_text="📊 Weekly Community Poll: What is your primary allocation strategy for Q4? Let us know below.",
                media_type="poll",
                views_count=2340,
                forwards_count=42,
                replies_count=58,
                reactions_count=114,
                reactions_breakdown={"👍": 62, "⚡": 35, "❤️": 17},
                is_pinned=False,
                posted_at=now - timedelta(days=1),
            ),
            TelegramPost(
                channel_id=ch_id,
                telegram_message_id=103,
                message_text="💡 Executive Briefing: Institutional flows continue to hit multi-week highs. Analysis document attached below.",
                media_type="document",
                views_count=3120,
                forwards_count=120,
                replies_count=35,
                reactions_count=156,
                reactions_breakdown={"🚀": 85, "🔥": 45, "👏": 26},
                is_pinned=False,
                posted_at=now - timedelta(hours=8),
            ),
        ]

        for p in demo_posts:
            exist_post = await session.execute(
                select(TelegramPost).where(
                    TelegramPost.channel_id == p.channel_id,
                    TelegramPost.telegram_message_id == p.telegram_message_id
                )
            )
            if not exist_post.scalar_one_or_none():
                session.add(p)

        # 5. Seed CRM Contacts
        demo_contacts = [
            CrmContact(
                telegram_user_id=1092841,
                first_name="Alexander",
                last_name="Wright",
                username="alex_crypto_vip",
                phone_number="+14155552671",
                bio="Portfolio manager & active macro analyst",
                is_premium=True,
                lifecycle_stage="vip",
                tags=["whale", "tier_1", "vip"],
                notes="High-volume account, requested private OTC alerts.",
                first_source_link="https://t.me/+AlphaFunnel21",
                associated_channel_id=ch_id,
                last_contacted_at=now - timedelta(hours=4),
            ),
            CrmContact(
                telegram_user_id=1092842,
                first_name="Sophia",
                last_name="Chen",
                username="sophia_chen",
                phone_number="+447911123456",
                bio="DeFi builder and day trader",
                is_premium=True,
                lifecycle_stage="member",
                tags=["active_trader", "meta_leads"],
                notes="Joined via Facebook Traffic campaign ad.",
                first_source_link="https://t.me/+CryptoVipRetarget",
                associated_channel_id=ch_id,
                last_contacted_at=now - timedelta(days=1),
            ),
            CrmContact(
                telegram_user_id=1092843,
                first_name="Marcus",
                last_name="Vance",
                username="marcus_v",
                phone_number="+12125550198",
                bio="Fintech engineer exploring quantitative strategies",
                is_premium=False,
                lifecycle_stage="lead",
                tags=["prospective", "high_intent"],
                notes="Inquired about subscription options.",
                first_source_link="https://t.me/+AlphaFunnel21",
                associated_channel_id=ch_id,
                last_contacted_at=None,
            ),
            CrmContact(
                telegram_user_id=1092844,
                first_name="Elena",
                last_name="Rostova",
                username="elena_r",
                phone_number="+33612345678",
                bio="Independent researcher",
                is_premium=True,
                lifecycle_stage="join_requested",
                tags=["pending_verification"],
                notes="Waiting in queue from custom invite link.",
                first_source_link="https://t.me/+CryptoVipRetarget",
                associated_channel_id=ch_id,
                last_contacted_at=None,
            ),
            CrmContact(
                telegram_user_id=1092845,
                first_name="David",
                last_name="Miller",
                username="david_m_trader",
                phone_number="+16045550123",
                bio="Former member",
                is_premium=False,
                lifecycle_stage="churned",
                tags=["churned", "win_back_target"],
                notes="Left channel after 3 months. Send win-back discount offer.",
                first_source_link="https://t.me/+AlphaFunnel21",
                associated_channel_id=ch_id,
                last_contacted_at=now - timedelta(days=14),
            ),
        ]

        for c in demo_contacts:
            exist_crm = await session.execute(
                select(CrmContact).where(CrmContact.telegram_user_id == c.telegram_user_id)
            )
            if not exist_crm.scalar_one_or_none():
                session.add(c)

        # 6. Seed Additional Join Requests
        demo_requests = [
            TelegramJoinRequest(
                channel_id=ch_id,
                telegram_user_id=2081941,
                first_name="Liam",
                last_name="O'Connor",
                username="liam_crypto",
                phone_number="+353871234567",
                bio="Crypto enthusiast & algorithmic trader",
                is_bot=False,
                is_premium=True,
                invite_link="https://t.me/+AlphaFunnel21",
                status="pending",
                requested_at=now - timedelta(hours=2),
            ),
            TelegramJoinRequest(
                channel_id=ch_id,
                telegram_user_id=2081942,
                first_name="Amina",
                last_name="Al-Mansoor",
                username="amina_am",
                phone_number="+971501234567",
                bio="Global tech investor",
                is_bot=False,
                is_premium=True,
                invite_link="https://t.me/+CryptoVipRetarget",
                status="pending",
                requested_at=now - timedelta(hours=1),
            ),
        ]

        for req in demo_requests:
            exist_req = await session.execute(
                select(TelegramJoinRequest).where(
                    TelegramJoinRequest.channel_id == req.channel_id,
                    TelegramJoinRequest.telegram_user_id == req.telegram_user_id
                )
            )
            if not exist_req.scalar_one_or_none():
                session.add(req)

        await session.commit()
        print("Demo data seeded successfully across all entities!", flush=True)

if __name__ == "__main__":
    asyncio.run(seed())
