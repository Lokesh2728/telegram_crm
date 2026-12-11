"""Channel Posts & Analytics API Endpoints (Phase 5)."""

from typing import Optional
from fastapi import APIRouter, Depends, Path, Query, status

from app.dependencies.pagination import PaginationParams, get_pagination
from app.dependencies.post import get_post_service
from app.schemas.common import ApiResponse
from app.schemas.post import (
    ChannelPostStatsData,
    PostListResponse,
    PostSyncData,
)
from app.services.post_service import PostService

router = APIRouter(prefix="/channels/{channel_id}/posts", tags=["Telegram Channel Posts & Analytics"])


@router.post(
    "/sync",
    response_model=ApiResponse[PostSyncData],
    status_code=status.HTTP_200_OK,
    summary="Fetch & Sync Channel Posts",
    description="Connects to Telegram MTProto and synchronizes the latest posts, media metadata, view counts, and reactions.",
)
async def sync_channel_posts(
    channel_id: int = Path(..., description="Internal channel database ID"),
    limit: int = Query(50, ge=1, le=100, description="Maximum posts to sync"),
    phone_number: Optional[str] = Query(None, description="Optional managing phone number"),
    service: PostService = Depends(get_post_service),
) -> ApiResponse[PostSyncData]:
    """Sync posts from MTProto into database."""
    data = await service.sync_channel_posts(
        channel_id=channel_id,
        limit=limit,
        phone_number=phone_number,
    )
    return ApiResponse[PostSyncData](
        success=True,
        message=f"Successfully synchronized {data.synced_count} posts for channel.",
        data=data,
    )


@router.get(
    "",
    response_model=ApiResponse[PostListResponse],
    status_code=status.HTTP_200_OK,
    summary="List Channel Posts",
    description="Returns dynamically paginated posts (default: 20 per page) with optional text search and media filter.",
)
async def list_channel_posts(
    channel_id: int = Path(..., description="Internal channel database ID"),
    search: Optional[str] = Query(None, description="Search in post text"),
    media_type: Optional[str] = Query(None, description="Filter by media type (photo, video, audio, document, poll)"),
    is_pinned: Optional[bool] = Query(None, description="Filter pinned posts"),
    start_date: Optional[str] = Query(None, description="YYYY-MM-DD start date (triggers live Telegram MTProto fetch)"),
    end_date: Optional[str] = Query(None, description="YYYY-MM-DD end date (triggers live Telegram MTProto fetch)"),
    live: bool = Query(False, description="Force live fetch from Telegram MTProto"),
    pagination: PaginationParams = Depends(get_pagination),
    service: PostService = Depends(get_post_service),
) -> ApiResponse[PostListResponse]:
    """List posts with search, filters, live date range support, and dynamic pagination."""
    data = await service.list_channel_posts(
        channel_id=channel_id,
        search=search,
        media_type=media_type,
        is_pinned=is_pinned,
        start_date=start_date,
        end_date=end_date,
        live=live,
        skip=pagination.offset,
        limit=pagination.limit,
        page=pagination.page,
    )
    return ApiResponse[PostListResponse](
        success=True,
        message="Channel posts retrieved successfully.",
        data=data,
    )


@router.get(
    "/stats",
    response_model=ApiResponse[ChannelPostStatsData],
    status_code=status.HTTP_200_OK,
    summary="Get Channel Post Analytics & Performance",
    description="Returns aggregated metrics: total views, forwards, reactions, and average views per post.",
)
async def get_channel_post_stats(
    channel_id: int = Path(..., description="Internal channel database ID"),
    start_date: Optional[str] = Query(None, description="YYYY-MM-DD start date (triggers live Telegram MTProto fetch)"),
    end_date: Optional[str] = Query(None, description="YYYY-MM-DD end date (triggers live Telegram MTProto fetch)"),
    live: bool = Query(False, description="Force live stats from Telegram MTProto"),
    service: PostService = Depends(get_post_service),
) -> ApiResponse[ChannelPostStatsData]:
    """Get channel engagement metrics."""
    data = await service.get_channel_stats(
        channel_id=channel_id,
        start_date=start_date,
        end_date=end_date,
        live=live,
    )
    return ApiResponse[ChannelPostStatsData](
        success=True,
        message="Channel post analytics retrieved successfully.",
        data=data,
    )

