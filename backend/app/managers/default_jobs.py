"""Default Background Job Handlers and Initial Database Seeding (Phase 8)."""

from app.core.database import async_session_factory
from app.core.logging import get_logger
from app.managers.scheduler_manager import SchedulerManager
from app.repositories.channel_repository import TelegramChannelRepository
from app.repositories.scheduled_job_repository import ScheduledJobRepository
from app.services.channel_service import ChannelService
from app.services.crm_service import CrmService
from app.services.join_request_service import JoinRequestService
from app.services.meta_ads_service import MetaAdsService
from app.services.post_service import PostService

logger = get_logger("app.managers.default_jobs")


async def handler_sync_join_requests() -> None:
    """Scan and fetch pending join requests across all active managed channels."""
    logger.info("[Job: sync_join_requests] Executing automated scan...")
    async with async_session_factory() as session:
        channel_repo = TelegramChannelRepository(session)
        channels, _ = await channel_repo.list_channels(admin_only=True, limit=100)
        join_service = JoinRequestService(session)

        for ch in channels:
            if not ch.can_invite_users:
                continue
            try:
                data = await join_service.sync_join_requests(channel_id=ch.id)
                await session.commit()
                logger.info(
                    "[Job: sync_join_requests] Channel '%s': synced %d requests.",
                    ch.title,
                    data.synced_count,
                )
            except Exception as e:
                await session.rollback()
                logger.warning(
                    "[Job: sync_join_requests] Error on channel '%s': %s", ch.title, e
                )


async def handler_sync_channel_posts() -> None:
    """Fetch latest posts, views, and reaction counts for all managed channels."""
    logger.info("[Job: sync_channel_posts] Executing automated post metric sync...")
    async with async_session_factory() as session:
        channel_repo = TelegramChannelRepository(session)
        channels, _ = await channel_repo.list_channels(admin_only=True, limit=100)
        post_service = PostService(session)

        for ch in channels:
            try:
                data = await post_service.sync_channel_posts(channel_id=ch.id, limit=30)
                await session.commit()
                logger.info(
                    "[Job: sync_channel_posts] Channel '%s': synced %d posts.",
                    ch.title,
                    data.synced_count,
                )
            except Exception as e:
                await session.rollback()
                logger.warning(
                    "[Job: sync_channel_posts] Error on channel '%s': %s", ch.title, e
                )


async def handler_sync_meta_ads() -> None:
    """Discover all accessible Meta Ad Accounts and sync Campaigns, Ad Sets, Ads, and metrics."""
    logger.info("[Job: sync_meta_ads] Executing automated Meta hierarchy sync...")
    async with async_session_factory() as session:
        meta_service = MetaAdsService(session)
        try:
            data = await meta_service.sync_all_hierarchy(trigger_source="scheduler")
            await session.commit()
            logger.info(
                "[Job: sync_meta_ads] Synced %d/%d accounts, %d campaigns, %d ad sets, %d ads (status=%s).",
                data.accounts_synced,
                data.accounts_discovered,
                data.campaigns_synced,
                data.adsets_synced,
                data.ads_synced,
                data.status,
            )
        except Exception as e:
            await session.rollback()
            logger.warning("[Job: sync_meta_ads] Meta sync error: %s", e)


async def handler_import_crm_contacts() -> None:
    """Convert join requesters into CRM leads database."""
    logger.info("[Job: import_crm_contacts] Executing CRM lead ingestion...")
    async with async_session_factory() as session:
        channel_repo = TelegramChannelRepository(session)
        channels, _ = await channel_repo.list_channels(admin_only=True, limit=100)

    for ch in channels:
        async with async_session_factory() as ch_session:
            crm_service = CrmService(ch_session)
            try:
                data = await crm_service.import_leads_from_requests(channel_id=ch.id)
                await ch_session.commit()
                if data.total_imported > 0:
                    logger.info(
                        "[Job: import_crm_contacts] Channel '%s': imported %d leads.",
                        ch.title,
                        data.total_imported,
                    )
            except Exception as e:
                await ch_session.rollback()
                logger.warning(
                    "[Job: import_crm_contacts] Error on channel '%s': %s", ch.title, e
                )


DEFAULT_JOBS = [
    {
        "job_name": "sync_join_requests",
        "job_type": "interval",
        "interval_seconds": 180,  # 3 minutes
        "is_enabled": True,
        "handler": handler_sync_join_requests,
    },
    {
        "job_name": "sync_channel_posts",
        "job_type": "interval",
        "interval_seconds": 300,  # 5 minutes
        "is_enabled": True,
        "handler": handler_sync_channel_posts,
    },
    {
        "job_name": "sync_meta_ads",
        "job_type": "interval",
        "interval_seconds": 600,  # 10 minutes
        "is_enabled": True,
        "handler": handler_sync_meta_ads,
    },
    {
        "job_name": "import_crm_contacts",
        "job_type": "interval",
        "interval_seconds": 300,  # 5 minutes
        "is_enabled": True,
        "handler": handler_import_crm_contacts,
    },
]


async def register_default_jobs_and_seed(scheduler: SchedulerManager) -> None:
    """Register built-in handlers and seed default job rows in database if not present."""
    async with async_session_factory() as session:
        repo = ScheduledJobRepository(session)

        for item in DEFAULT_JOBS:
            # Register in-memory handler
            scheduler.register_handler(item["job_name"], item["handler"])

            # Check if exists in DB
            existing = await repo.get_by_name(item["job_name"])
            if not existing:
                await repo.upsert_job(
                    job_name=item["job_name"],
                    interval_seconds=item["interval_seconds"],
                    is_enabled=item["is_enabled"],
                    job_type=item["job_type"],
                )
                logger.info("Seeded default scheduled job: %s", item["job_name"])

        await session.commit()

