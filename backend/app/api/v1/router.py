"""API v1 master router aggregating all sub-routers with convenient top-level alias endpoints."""

from typing import Any, List, Literal, Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.endpoints.telegram import router as telegram_router
from app.api.v1.endpoints.channels import router as channels_router
from app.api.v1.endpoints.join_requests import router as join_requests_router
from app.api.v1.endpoints.posts import router as posts_router
from app.api.v1.endpoints.meta_ads import router as meta_ads_router
from app.api.v1.endpoints.playground import router as playground_router
from app.api.v1.endpoints.crm import router as crm_router
from app.api.v1.endpoints.scheduler import router as scheduler_router
from app.api.v1.endpoints.analytics import router as analytics_router
from app.api.v1.endpoints.dashboard_v2 import router as dashboard_v2_router
from app.api.v1.endpoints.meta_capi import router as meta_capi_router
from app.api.v1.endpoints.tracking import router as tracking_router

from app.dependencies.channel import get_channel_service
from app.dependencies.join_request import get_join_request_service
from app.dependencies.meta_ads import get_meta_ads_service
from app.dependencies.pagination import PaginationParams, get_pagination
from app.dependencies.telegram import get_telegram_service
from app.schemas.common import ApiResponse
from app.schemas.join_request import JoinRequestSummaryData
from app.schemas.meta_ads import MetaAttributionListResponse, MetaAttributionReport
from app.schemas.telegram import TelegramStatusData
from app.services.channel_service import ChannelService
from app.services.join_request_service import JoinRequestService
from app.services.meta_ads_service import MetaAdsService
from app.services.telegram_service import TelegramService

api_v1_router = APIRouter(prefix="/api/v1")

# Master Sub-Routers
api_v1_router.include_router(telegram_router)
api_v1_router.include_router(channels_router)
api_v1_router.include_router(join_requests_router)
api_v1_router.include_router(posts_router)
api_v1_router.include_router(meta_ads_router)
api_v1_router.include_router(playground_router)
api_v1_router.include_router(crm_router)
api_v1_router.include_router(scheduler_router)
api_v1_router.include_router(analytics_router)
api_v1_router.include_router(dashboard_v2_router)
api_v1_router.include_router(meta_capi_router)
api_v1_router.include_router(tracking_router)

# Compatibility Aliases:
# 1. /automation/jobs -> /jobs
api_v1_router.include_router(scheduler_router, prefix="/automation")

# 2. /telegram/auth/status -> /telegram/status
@api_v1_router.get("/health", tags=["Health"], summary="Health and System Info")
async def api_health_check() -> dict[str, str]:
    from app.core.config import get_settings
    from sqlalchemy.engine.url import make_url
    settings = get_settings()
    url_obj = make_url(settings.DATABASE_URL)
    return {
        "status": "healthy",
        "service": settings.APP_NAME,
        "database_name": str(url_obj.database or "default"),
        "database_host": str(url_obj.host or "localhost"),
    }


@api_v1_router.get(
    "/telegram/auth/status",
    response_model=ApiResponse[TelegramStatusData],
    tags=["Telegram Authentication"],
    summary="Telegram Session Status (Compatibility Alias)",
)
async def get_telegram_auth_status_alias(
    service: TelegramService = Depends(get_telegram_service),
) -> ApiResponse[TelegramStatusData]:
    data = await service.get_connection_status()
    return ApiResponse[TelegramStatusData](
        success=True,
        message="Telegram account status retrieved successfully.",
        data=data,
    )


@api_v1_router.get(
    "/join-requests/summary",
    response_model=ApiResponse[List[JoinRequestSummaryData]],
    tags=["Telegram Join Requests"],
    summary="Global Join Requests Summary Across All Channels",
)
async def get_all_join_requests_summary(
    start_date: Optional[str] = Query(None, description="YYYY-MM-DD start date (IST)"),
    end_date: Optional[str] = Query(None, description="YYYY-MM-DD end date (IST)"),
    live: bool = Query(False, description="Reconcile pending queues with Telegram MTProto (throttled)"),
    channel_service: ChannelService = Depends(get_channel_service),
    service: JoinRequestService = Depends(get_join_request_service),
) -> ApiResponse[List[JoinRequestSummaryData]]:
    """Aggregate join request counts across all active managed channels."""
    channels_resp = await channel_service.list_channels(admin_only=True, limit=100)
    summaries: list[JoinRequestSummaryData] = []
    for ch in channels_resp.items:
        try:
            summary = await service.get_summary(
                channel_id=ch.id,
                start_date=start_date,
                end_date=end_date,
                live=live,
            )
            summaries.append(summary)
        except Exception:
            continue
    return ApiResponse[List[JoinRequestSummaryData]](
        success=True,
        message="Global join request summaries retrieved successfully.",
        data=summaries,
    )


@api_v1_router.get(
    "/meta/attribution/report",
    response_model=ApiResponse[MetaAttributionListResponse],
    tags=["Meta Ads & Campaign Attribution"],
    summary="Global Meta Ads Attribution Report Across Campaigns, Ad Sets, or Ads",
)
async def get_all_meta_attribution_reports(
    channel_id: Optional[int] = Query(None, description="Filter by associated Telegram channel ID"),
    ad_account_id: Optional[str] = Query(None, description="Filter by Meta Ad Account ID"),
    level: Literal["campaign", "adset", "ad"] = Query(
        "campaign",
        description="Hierarchy attribution level: campaign, adset, or ad (resolves Ad -> Ad Set -> Campaign)",
    ),
    linked_only: bool = Query(False, description="When true, return only items effectively linked to a Telegram channel"),
    search: Optional[str] = Query(None, description="Search by name, ID, channel, or invite link"),
    sort_by: Optional[str] = Query("spend", description="Sort by: spend, clicks, results, cpr, cost_per_pending, join_requests, approved, cpj, cps, conv_rate, name"),
    sort_order: Optional[str] = Query("desc", description="Sort order: asc or desc"),
    start_date: Optional[str] = Query(None, description="YYYY-MM-DD start date (triggers live Meta Graph API query)"),
    end_date: Optional[str] = Query(None, description="YYYY-MM-DD end date (triggers live Meta Graph API query)"),
    live: bool = Query(False, description="Force live query from Meta Graph API"),
    refresh: bool = Query(False, description="Bypass short-lived cache"),
    pagination: PaginationParams = Depends(get_pagination),
    service: MetaAdsService = Depends(get_meta_ads_service),
) -> ApiResponse[MetaAttributionListResponse]:
    """Generate dynamically paginated, searchable, and sortable attribution reports across Meta hierarchy levels."""
    data = await service.list_attribution_reports(
        channel_id=channel_id,
        ad_account_id=ad_account_id,
        level=level,
        linked_only=linked_only,
        search=search,
        sort_by=sort_by,
        sort_order=sort_order,
        start_date=start_date,
        end_date=end_date,
        live=live,
        refresh=refresh,
        skip=pagination.offset,
        limit=pagination.limit,
        page=pagination.page,
    )
    return ApiResponse[MetaAttributionListResponse](
        success=True,
        message="Meta campaign attribution reports generated successfully.",
        data=data,
    )
