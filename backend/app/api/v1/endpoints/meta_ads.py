"""Meta Ads Integration & Campaign Attribution API Endpoints (Phase 6)."""

from typing import Optional
from fastapi import APIRouter, Body, Depends, Path, Query, status

from app.dependencies.meta_ads import get_meta_ads_service
from app.dependencies.pagination import PaginationParams, get_pagination
from app.schemas.common import ApiResponse
from app.schemas.meta_ads import (
    CreateMetaCampaignRequest,
    LinkCampaignRequest,
    MetaAdAccountListResponse,
    MetaAdItem,
    MetaAdListResponse,
    MetaAdSetItem,
    MetaAdSetListResponse,
    MetaAttributionReport,
    MetaCampaignItem,
    MetaCampaignListResponse,
    MetaCampaignSyncRequest,
    MetaCampaignSyncResponse,
    MetaFullSyncResponse,
    MetaSyncStatusResponse,
    UpdateCampaignCprRuleRequest,
)
from app.services.meta_ads_service import MetaAdsService

router = APIRouter(prefix="/meta", tags=["Meta Ads & Campaign Attribution"])


@router.post(
    "/sync",
    response_model=ApiResponse[MetaFullSyncResponse],
    status_code=status.HTTP_200_OK,
    summary="Discover & Sync All Meta Ad Accounts, Campaigns, Ad Sets & Ads",
    description="Automatically discovers all accessible Ad Accounts via /me/adaccounts and upserts Campaigns, Ad Sets, Ads, and insights without duplicating records.",
)
async def sync_full_meta_hierarchy(
    payload: Optional[MetaCampaignSyncRequest] = Body(None),
    service: MetaAdsService = Depends(get_meta_ads_service),
) -> ApiResponse[MetaFullSyncResponse]:
    """Full hierarchical Meta Graph API synchronization."""
    data = await service.sync_all_hierarchy(
        ad_account_id=payload.ad_account_id if payload else None,
        access_token=payload.access_token if payload else None,
        date_preset=payload.date_preset if payload else "maximum",
        start_date=payload.start_date if payload else None,
        end_date=payload.end_date if payload else None,
        trigger_source="manual",
    )
    return ApiResponse[MetaFullSyncResponse](
        success=True,
        message=(
            f"Synced {data.accounts_synced}/{data.accounts_discovered} accounts, "
            f"{data.campaigns_synced} campaigns, {data.adsets_synced} ad sets, {data.ads_synced} ads."
        ),
        data=data,
    )


@router.get(
    "/sync/status",
    response_model=ApiResponse[MetaSyncStatusResponse],
    status_code=status.HTTP_200_OK,
    summary="Get Meta Ads Synchronization Status & History",
    description="Returns latest sync execution metrics, recent sync logs, and entity counts across Accounts, Campaigns, Ad Sets, and Ads.",
)
async def get_meta_sync_status(
    limit: int = Query(10, ge=1, le=50, description="Number of recent sync log entries to return"),
    service: MetaAdsService = Depends(get_meta_ads_service),
) -> ApiResponse[MetaSyncStatusResponse]:
    data = await service.get_sync_status(limit=limit)
    return ApiResponse[MetaSyncStatusResponse](
        success=True,
        message="Meta sync status retrieved successfully.",
        data=data,
    )


@router.get(
    "/accounts",
    response_model=ApiResponse[MetaAdAccountListResponse],
    status_code=status.HTTP_200_OK,
    summary="List Discovered Meta Ad Accounts",
    description="Returns paginated accessible Meta Ad Accounts with hierarchy counts and last sync status.",
)
async def list_meta_accounts(
    search: Optional[str] = Query(None, description="Search by account name or ID"),
    pagination: PaginationParams = Depends(get_pagination),
    service: MetaAdsService = Depends(get_meta_ads_service),
) -> ApiResponse[MetaAdAccountListResponse]:
    data = await service.list_accounts(
        search=search,
        skip=pagination.offset,
        limit=pagination.limit,
        page=pagination.page,
    )
    return ApiResponse[MetaAdAccountListResponse](
        success=True,
        message="Meta ad accounts retrieved successfully.",
        data=data,
    )


@router.post(
    "/campaigns/sync",
    response_model=ApiResponse[MetaCampaignSyncResponse],
    status_code=status.HTTP_200_OK,
    summary="Fetch & Sync Meta Campaigns & Ad Spend",
    description="Connects to Meta Graph API, pulls ad spend, impressions, clicks, CPC/CPM, and synchronizes with local database.",
)
async def sync_meta_campaigns(
    payload: Optional[MetaCampaignSyncRequest] = Body(None),
    service: MetaAdsService = Depends(get_meta_ads_service),
) -> ApiResponse[MetaCampaignSyncResponse]:
    """Sync campaigns from Meta Graph API."""
    ad_account_id = payload.ad_account_id if payload else None
    access_token = payload.access_token if payload else None
    date_preset = payload.date_preset if payload else "maximum"
    start_date = payload.start_date if payload else None
    end_date = payload.end_date if payload else None

    data = await service.sync_campaigns(
        ad_account_id=ad_account_id,
        access_token=access_token,
        date_preset=date_preset,
        start_date=start_date,
        end_date=end_date,
    )
    return ApiResponse[MetaCampaignSyncResponse](
        success=True,
        message=f"Successfully synchronized {data.synced_count} Meta ad campaigns.",
        data=data,
    )


@router.post(
    "/campaigns",
    response_model=ApiResponse[MetaCampaignItem],
    status_code=status.HTTP_201_CREATED,
    summary="Create / Register Meta Ad Campaign",
    description="Manually create or register a Meta campaign and map it to a Telegram channel and invite link.",
)
async def create_meta_campaign(
    payload: CreateMetaCampaignRequest = Body(...),
    service: MetaAdsService = Depends(get_meta_ads_service),
) -> ApiResponse[MetaCampaignItem]:
    """Create or register a Meta campaign."""
    data = await service.create_campaign(payload)
    return ApiResponse[MetaCampaignItem](
        success=True,
        message=f"Campaign '{data.name}' registered successfully.",
        data=data,
    )


@router.delete(
    "/campaigns/{campaign_id}",
    response_model=ApiResponse[dict[str, str]],
    status_code=status.HTTP_200_OK,
    summary="Delete Meta Ad Campaign",
    description="Removes a tracked Meta campaign from the database.",
)
async def delete_meta_campaign(
    campaign_id: str = Path(..., description="Meta Campaign ID"),
    service: MetaAdsService = Depends(get_meta_ads_service),
) -> ApiResponse[dict[str, str]]:
    """Delete a Meta campaign."""
    await service.delete_campaign(campaign_id=campaign_id)
    return ApiResponse[dict[str, str]](
        success=True,
        message=f"Campaign '{campaign_id}' deleted successfully.",
        data={"campaign_id": campaign_id},
    )


@router.get(
    "/campaigns",
    response_model=ApiResponse[MetaCampaignListResponse],
    status_code=status.HTTP_200_OK,
    summary="List Meta Ad Campaigns",
    description="Returns dynamically paginated Meta campaigns (default: 20 per page) with spend, impressions, and clicks.",
)
async def list_meta_campaigns(
    ad_account_id: Optional[str] = Query(None, description="Filter by Meta Ad Account ID"),
    status_filter: Optional[str] = Query(None, alias="status", description="Filter by status (ACTIVE, PAUSED)"),
    channel_id: Optional[int] = Query(None, description="Filter by associated Telegram channel ID"),
    search: Optional[str] = Query(None, description="Search by campaign name, ID, or invite link"),
    start_date: Optional[str] = Query(None, description="YYYY-MM-DD start date (triggers live Meta Graph API query)"),
    end_date: Optional[str] = Query(None, description="YYYY-MM-DD end date (triggers live Meta Graph API query)"),
    live: bool = Query(False, description="Force live query from Meta Graph API"),
    refresh: bool = Query(False, description="Bypass short-lived cache"),
    pagination: PaginationParams = Depends(get_pagination),
    service: MetaAdsService = Depends(get_meta_ads_service),
) -> ApiResponse[MetaCampaignListResponse]:
    """List Meta campaigns with dynamic pagination and optional live date-range querying."""
    data = await service.list_campaigns(
        ad_account_id=ad_account_id,
        status=status_filter,
        channel_id=channel_id,
        search=search,
        start_date=start_date,
        end_date=end_date,
        live=live,
        refresh=refresh,
        skip=pagination.offset,
        limit=pagination.limit,
        page=pagination.page,
    )
    return ApiResponse[MetaCampaignListResponse](
        success=True,
        message="Meta campaigns retrieved successfully.",
        data=data,
    )


@router.post(
    "/campaigns/{campaign_id}/link",
    response_model=ApiResponse[MetaCampaignItem],
    status_code=status.HTTP_200_OK,
    summary="Link Campaign to Telegram Channel & Invite Link",
    description="Maps a Meta campaign to a specific Telegram channel and custom campaign invite link for ROI tracking.",
)
async def link_campaign_to_channel(
    campaign_id: str = Path(..., description="Meta Campaign ID"),
    payload: LinkCampaignRequest = Body(...),
    service: MetaAdsService = Depends(get_meta_ads_service),
) -> ApiResponse[MetaCampaignItem]:
    """Link campaign to Telegram channel and invite link."""
    data = await service.link_campaign(
        campaign_id=campaign_id,
        link_data=payload,
    )
    return ApiResponse[MetaCampaignItem](
        success=True,
        message="Campaign successfully linked to Telegram channel for attribution tracking.",
        data=data,
    )


@router.patch(
    "/campaigns/{campaign_id}/cpr-rule",
    response_model=ApiResponse[MetaCampaignItem],
    status_code=status.HTTP_200_OK,
    summary="Configure or Manually Build Results & Cost Per Result (CPR)",
    description="Sets a campaign's primary Result definition using a Meta action/conversion, Telegram metric, combined formula, or manual count.",
)
async def update_campaign_cpr_rule(
    campaign_id: str = Path(..., description="Meta Campaign ID"),
    payload: UpdateCampaignCprRuleRequest = Body(...),
    service: MetaAdsService = Depends(get_meta_ads_service),
) -> ApiResponse[MetaCampaignItem]:
    """Configure custom/manual Results & CPR rule."""
    data = await service.update_cpr_rule(campaign_id=campaign_id, rule_data=payload)
    return ApiResponse[MetaCampaignItem](
        success=True,
        message="Campaign Results & CPR rule updated successfully.",
        data=data,
    )


@router.get(
    "/campaigns/{campaign_id}/attribution",
    response_model=ApiResponse[MetaAttributionReport],
    status_code=status.HTTP_200_OK,
    summary="Get Campaign Attribution & Cost Per Join (CPJ) Report",
    description="Calculates exact Cost Per Join (CPJ), Cost Per Approved Member (CPS), Cost Per Result (CPR), and Click-to-Join conversion rate.",
)
async def get_campaign_attribution(
    campaign_id: str = Path(..., description="Meta Campaign ID"),
    start_date: Optional[str] = Query(None, description="YYYY-MM-DD start date (triggers live Meta Graph API query)"),
    end_date: Optional[str] = Query(None, description="YYYY-MM-DD end date (triggers live Meta Graph API query)"),
    live: bool = Query(False, description="Force live query from Meta Graph API"),
    refresh: bool = Query(False, description="Bypass short-lived cache"),
    service: MetaAdsService = Depends(get_meta_ads_service),
) -> ApiResponse[MetaAttributionReport]:
    """Get attribution report for a campaign."""
    data = await service.get_campaign_attribution(
        campaign_id=campaign_id,
        start_date=start_date,
        end_date=end_date,
        live=live,
        refresh=refresh,
    )
    return ApiResponse[MetaAttributionReport](
        success=True,
        message="Campaign attribution report generated successfully.",
        data=data,
    )


@router.get(
    "/adsets",
    response_model=ApiResponse[MetaAdSetListResponse],
    status_code=status.HTTP_200_OK,
    summary="List Meta Ad Sets",
    description="Returns paginated Meta Ad Sets with direct and inherited (Ad Set -> Campaign) Telegram channel mappings.",
)
async def list_meta_adsets(
    ad_account_id: Optional[str] = Query(None, description="Filter by Meta Ad Account ID"),
    campaign_id: Optional[str] = Query(None, description="Filter by parent Meta Campaign ID"),
    channel_id: Optional[int] = Query(None, description="Filter by explicitly mapped Telegram channel ID"),
    status_filter: Optional[str] = Query(None, alias="status", description="Filter by status (ACTIVE, PAUSED)"),
    search: Optional[str] = Query(None, description="Search by Ad Set name, ID, campaign ID, or invite link"),
    pagination: PaginationParams = Depends(get_pagination),
    service: MetaAdsService = Depends(get_meta_ads_service),
) -> ApiResponse[MetaAdSetListResponse]:
    data = await service.list_adsets(
        ad_account_id=ad_account_id,
        campaign_id=campaign_id,
        channel_id=channel_id,
        status=status_filter,
        search=search,
        skip=pagination.offset,
        limit=pagination.limit,
        page=pagination.page,
    )
    return ApiResponse[MetaAdSetListResponse](
        success=True,
        message="Meta ad sets retrieved successfully.",
        data=data,
    )


@router.post(
    "/adsets/{adset_id}/link",
    response_model=ApiResponse[MetaAdSetItem],
    status_code=status.HTTP_200_OK,
    summary="Link Ad Set to Telegram Channel & Invite Link",
    description="Maps a Meta Ad Set to a specific Telegram channel/invite link (overrides parent Campaign mapping).",
)
async def link_adset_to_channel(
    adset_id: str = Path(..., description="Meta Ad Set ID"),
    payload: LinkCampaignRequest = Body(...),
    service: MetaAdsService = Depends(get_meta_ads_service),
) -> ApiResponse[MetaAdSetItem]:
    data = await service.link_adset(adset_id=adset_id, link_data=payload)
    return ApiResponse[MetaAdSetItem](
        success=True,
        message="Ad Set successfully linked to Telegram channel.",
        data=data,
    )


@router.get(
    "/ads",
    response_model=ApiResponse[MetaAdListResponse],
    status_code=status.HTTP_200_OK,
    summary="List Meta Ads",
    description="Returns paginated individual Meta Ads with priority (Ad -> Ad Set -> Campaign) Telegram channel resolution.",
)
async def list_meta_ads(
    ad_account_id: Optional[str] = Query(None, description="Filter by Meta Ad Account ID"),
    campaign_id: Optional[str] = Query(None, description="Filter by parent Meta Campaign ID"),
    adset_id: Optional[str] = Query(None, description="Filter by parent Meta Ad Set ID"),
    channel_id: Optional[int] = Query(None, description="Filter by explicitly mapped Telegram channel ID"),
    status_filter: Optional[str] = Query(None, alias="status", description="Filter by status (ACTIVE, PAUSED)"),
    search: Optional[str] = Query(None, description="Search by Ad name, ID, Ad Set ID, Campaign ID, or invite link"),
    pagination: PaginationParams = Depends(get_pagination),
    service: MetaAdsService = Depends(get_meta_ads_service),
) -> ApiResponse[MetaAdListResponse]:
    data = await service.list_ads(
        ad_account_id=ad_account_id,
        campaign_id=campaign_id,
        adset_id=adset_id,
        channel_id=channel_id,
        status=status_filter,
        search=search,
        skip=pagination.offset,
        limit=pagination.limit,
        page=pagination.page,
    )
    return ApiResponse[MetaAdListResponse](
        success=True,
        message="Meta ads retrieved successfully.",
        data=data,
    )


@router.post(
    "/ads/{ad_id}/link",
    response_model=ApiResponse[MetaAdItem],
    status_code=status.HTTP_200_OK,
    summary="Link Ad to Telegram Channel & Invite Link",
    description="Maps an individual Meta Ad to a specific Telegram channel/invite link (highest priority: Ad -> Ad Set -> Campaign).",
)
async def link_ad_to_channel(
    ad_id: str = Path(..., description="Meta Ad ID"),
    payload: LinkCampaignRequest = Body(...),
    service: MetaAdsService = Depends(get_meta_ads_service),
) -> ApiResponse[MetaAdItem]:
    data = await service.link_ad(ad_id=ad_id, link_data=payload)
    return ApiResponse[MetaAdItem](
        success=True,
        message="Ad successfully linked to Telegram channel.",
        data=data,
    )

