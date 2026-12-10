"""Dashboard V2 API Endpoints (Meta Ads x Telegram Analytics)."""

from typing import Optional
from fastapi import APIRouter, Depends, Path, Query, status
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db_session
from app.managers.telegram_client_manager import get_telegram_client_manager
from app.schemas.common import ApiResponse
from app.services.dashboard_v2_service import DashboardV2Service

router = APIRouter(prefix="/dashboard-v2", tags=["Dashboard V2 (Meta Ads x Telegram)"])


def get_v2_service(session: AsyncSession = Depends(get_db_session)) -> DashboardV2Service:
    return DashboardV2Service(session, get_telegram_client_manager())


class SaveMappingRequest(BaseModel):
    ad_account_id: str
    campaign_id: str
    channel_id: int
    invite_link: str
    invite_link_title: Optional[str] = None


@router.get("/filters", response_model=ApiResponse[dict], status_code=status.HTTP_200_OK)
async def get_v2_filters(
    ad_account_id: Optional[str] = Query(None),
    channel_id: Optional[int] = Query(None),
    service: DashboardV2Service = Depends(get_v2_service),
) -> ApiResponse[dict]:
    data = await service.get_filters(ad_account_id=ad_account_id, channel_id=channel_id)
    return ApiResponse[dict](success=True, message="V2 filters retrieved.", data=data)


@router.get("/overview", response_model=ApiResponse[dict], status_code=status.HTTP_200_OK)
async def get_v2_overview(
    channel_id: Optional[int] = Query(None),
    ad_account_id: Optional[str] = Query(None),
    campaign_id: Optional[str] = Query(None),
    start_date: Optional[str] = Query(None),
    end_date: Optional[str] = Query(None),
    service: DashboardV2Service = Depends(get_v2_service),
) -> ApiResponse[dict]:
    data = await service.get_overview(
        channel_id=channel_id,
        ad_account_id=ad_account_id,
        campaign_id=campaign_id,
        start_date=start_date,
        end_date=end_date,
    )
    return ApiResponse[dict](success=True, message="Dashboard V2 overview retrieved.", data=data)


@router.post("/mappings", response_model=ApiResponse[dict], status_code=status.HTTP_200_OK)
async def save_v2_mapping(
    payload: SaveMappingRequest,
    service: DashboardV2Service = Depends(get_v2_service),
) -> ApiResponse[dict]:
    m = await service.save_mapping(
        ad_account_id=payload.ad_account_id,
        campaign_id=payload.campaign_id,
        channel_id=payload.channel_id,
        invite_link=payload.invite_link,
        invite_link_title=payload.invite_link_title,
    )
    return ApiResponse[dict](
        success=True,
        message="Campaign-to-invite-link mapping saved.",
        data={
            "id": m.id,
            "ad_account_id": m.ad_account_id,
            "campaign_id": m.campaign_id,
            "channel_id": m.channel_id,
            "invite_link": m.invite_link,
            "status": m.status,
            "valid_from": m.valid_from.isoformat() if m.valid_from else None,
        },
    )


@router.patch("/mappings/{mapping_id}/unmap", response_model=ApiResponse[dict], status_code=status.HTTP_200_OK)
async def unmap_v2_mapping(
    mapping_id: int = Path(...),
    service: DashboardV2Service = Depends(get_v2_service),
) -> ApiResponse[dict]:
    m = await service.unmap_mapping(mapping_id)
    return ApiResponse[dict](
        success=True,
        message="Mapping unmapped (historical attribution preserved).",
        data={"id": m.id, "status": m.status},
    )


@router.get("/daily-performance", response_model=ApiResponse[dict], status_code=status.HTTP_200_OK)
async def get_v2_daily_performance(
    channel_id: Optional[int] = Query(None),
    ad_account_id: Optional[str] = Query(None),
    campaign_id: Optional[str] = Query(None),
    start_date: Optional[str] = Query(None),
    end_date: Optional[str] = Query(None),
    search: Optional[str] = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    service: DashboardV2Service = Depends(get_v2_service),
) -> ApiResponse[dict]:
    data = await service.get_daily_performance(
        channel_id=channel_id,
        ad_account_id=ad_account_id,
        campaign_id=campaign_id,
        start_date=start_date,
        end_date=end_date,
        search=search,
        page=page,
        page_size=page_size,
    )
    return ApiResponse[dict](success=True, message="Daily performance retrieved.", data=data)
