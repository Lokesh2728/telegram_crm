"""Lifecycle & Churn Analytics API Endpoints."""

from typing import Optional
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db_session
from app.managers.telegram_client_manager import get_telegram_client_manager
from app.schemas.analytics import GlobalLifecycleSummary
from app.schemas.common import ApiResponse
from app.services.analytics_service import AnalyticsService

router = APIRouter(prefix="/analytics", tags=["Lifecycle & Retention Analytics"])


def get_analytics_service(
    session: AsyncSession = Depends(get_db_session),
) -> AnalyticsService:
    return AnalyticsService(session, get_telegram_client_manager())


@router.get(
    "/lifecycle",
    response_model=ApiResponse[GlobalLifecycleSummary],
    status_code=status.HTTP_200_OK,
    summary="Get Channel Lifecycle, Retention & Churn Analytics",
    description="Returns gross members joined, active channel subscribers, users left (churned), retention rate %, and active CRM leads pipeline.",
)
async def get_lifecycle_analytics(
    channel_id: Optional[int] = Query(None, description="Optional channel database ID to filter by"),
    start_date: Optional[str] = Query(None, description="YYYY-MM-DD start date (IST)"),
    end_date: Optional[str] = Query(None, description="YYYY-MM-DD end date (IST)"),
    live: bool = Query(False, description="Attempt live Telegram MTProto refresh before computing metrics"),
    service: AnalyticsService = Depends(get_analytics_service),
) -> ApiResponse[GlobalLifecycleSummary]:
    """Get lifecycle and retention analytics."""
    data = await service.get_lifecycle_summary(
        channel_id=channel_id,
        start_date=start_date,
        end_date=end_date,
        live=live,
    )
    return ApiResponse[GlobalLifecycleSummary](
        success=True,
        message="Lifecycle and churn analytics retrieved successfully.",
        data=data,
    )


@router.post(
    "/lifecycle/sync",
    response_model=ApiResponse[GlobalLifecycleSummary],
    status_code=status.HTTP_200_OK,
    summary="Synchronize Live Telegram Participants & Churn Events",
    description="Connects to Telegram MTProto, syncs latest member counts, audits leave logs, and updates CRM lifecycle stages.",
)
async def sync_live_channel_analytics(
    phone_number: Optional[str] = Query(None, description="Optional phone number of managing account"),
    service: AnalyticsService = Depends(get_analytics_service),
) -> ApiResponse[GlobalLifecycleSummary]:
    """Sync live metrics from Telegram."""
    data = await service.sync_live_metrics_from_telegram(phone_number=phone_number)
    return ApiResponse[GlobalLifecycleSummary](
        success=True,
        message="Live channel metrics and churn events synchronized successfully.",
        data=data,
    )


@router.get(
    "/member-events/summary",
    response_model=ApiResponse[dict],
    status_code=status.HTTP_200_OK,
    summary="Get Membership Event Counts Summary",
)
async def get_member_events_summary(
    channel_id: Optional[int] = Query(None),
    start_date: Optional[str] = Query(None, description="YYYY-MM-DD start date (IST)"),
    end_date: Optional[str] = Query(None, description="YYYY-MM-DD end date (IST)"),
    service: AnalyticsService = Depends(get_analytics_service),
) -> ApiResponse[dict]:
    data = await service.get_member_events_summary(
        channel_id=channel_id,
        start_date=start_date,
        end_date=end_date,
    )
    return ApiResponse[dict](
        success=True,
        message="Membership event summary retrieved successfully.",
        data=data,
    )


@router.get(
    "/member-events",
    response_model=ApiResponse[dict],
    status_code=status.HTTP_200_OK,
    summary="Get Membership Event History Log",
)
async def get_member_events_history(
    channel_id: Optional[int] = Query(None),
    event_type: Optional[str] = Query(None),
    telegram_user_id: Optional[int] = Query(None),
    start_date: Optional[str] = Query(None, description="YYYY-MM-DD start date (IST)"),
    end_date: Optional[str] = Query(None, description="YYYY-MM-DD end date (IST)"),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    service: AnalyticsService = Depends(get_analytics_service),
) -> ApiResponse[dict]:
    data = await service.get_member_events_history(
        channel_id=channel_id,
        event_type=event_type,
        telegram_user_id=telegram_user_id,
        start_date=start_date,
        end_date=end_date,
        limit=limit,
        offset=offset,
    )
    return ApiResponse[dict](
        success=True,
        message="Membership event history retrieved successfully.",
        data=data,
    )


@router.get(
    "/trends",
    response_model=ApiResponse[dict],
    status_code=status.HTTP_200_OK,
    summary="Get Daily Channel Joined/Left & Followers Trends",
)
async def get_channel_trends(
    channel_id: Optional[int] = Query(None),
    start_date: Optional[str] = Query(None, description="YYYY-MM-DD start date"),
    end_date: Optional[str] = Query(None, description="YYYY-MM-DD end date"),
    service: AnalyticsService = Depends(get_analytics_service),
) -> ApiResponse[dict]:
    data = await service.get_channel_trends(
        channel_id=channel_id,
        start_date=start_date,
        end_date=end_date,
    )
    return ApiResponse[dict](
        success=True,
        message="Channel trends retrieved successfully.",
        data=data,
    )

