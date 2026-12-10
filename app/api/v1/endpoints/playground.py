"""API Endpoints for Dynamic Control Playground evaluations & saved snapshots."""

from typing import Optional
from fastapi import APIRouter, Body, Depends, Path, Query, status

from app.dependencies.pagination import PaginationParams, get_pagination
from app.dependencies.playground import get_playground_service
from app.schemas.common import ApiResponse
from app.schemas.playground import (
    CreatePlaygroundSnapshotRequest,
    PlaygroundEvaluateRequest,
    PlaygroundEvaluationResult,
    PlaygroundSnapshotItem,
    PlaygroundSnapshotListResponse,
)
from app.services.playground_service import PlaygroundService

router = APIRouter(prefix="/meta/playground", tags=["Meta Ads Playground"])


@router.post(
    "/evaluate",
    response_model=ApiResponse[PlaygroundEvaluationResult],
    status_code=status.HTTP_200_OK,
    summary="Evaluate Campaign + Channel + Date Range Live",
    description="Dynamically computes preset ROI, Cost/Pending, CPJ, CPS, and conversion metrics without mutating campaign links.",
)
async def evaluate_playground(
    payload: PlaygroundEvaluateRequest = Body(...),
    service: PlaygroundService = Depends(get_playground_service),
) -> ApiResponse[PlaygroundEvaluationResult]:
    """Run live dynamic calculation for selected Campaign, Channel, and Date Range."""
    data = await service.evaluate(payload)
    return ApiResponse[PlaygroundEvaluationResult](
        success=True,
        message="Playground evaluation completed successfully.",
        data=data,
    )


@router.get(
    "/snapshots",
    response_model=ApiResponse[PlaygroundSnapshotListResponse],
    status_code=status.HTTP_200_OK,
    summary="List Saved Playground Snapshots",
    description="Returns paginated saved calculation snapshots filtered by search, campaign, channel, or saved IST date range.",
)
async def list_playground_snapshots(
    search: Optional[str] = Query(None, description="Search snapshot title, campaign, channel, or notes"),
    campaign_id: Optional[str] = Query(None, description="Filter by Meta campaign ID"),
    channel_id: Optional[int] = Query(None, description="Filter by Telegram channel ID"),
    start_date: Optional[str] = Query(None, description="Filter saved date >= YYYY-MM-DD (IST)"),
    end_date: Optional[str] = Query(None, description="Filter saved date <= YYYY-MM-DD (IST)"),
    pagination: PaginationParams = Depends(get_pagination),
    service: PlaygroundService = Depends(get_playground_service),
) -> ApiResponse[PlaygroundSnapshotListResponse]:
    """List paginated saved calculation snapshots."""
    data = await service.list_snapshots(
        search=search,
        campaign_id=campaign_id,
        channel_id=channel_id,
        start_date=start_date,
        end_date=end_date,
        skip=pagination.offset,
        limit=pagination.limit,
        page=pagination.page,
    )
    return ApiResponse[PlaygroundSnapshotListResponse](
        success=True,
        message="Playground snapshots retrieved successfully.",
        data=data,
    )


@router.post(
    "/snapshots",
    response_model=ApiResponse[PlaygroundSnapshotItem],
    status_code=status.HTTP_201_CREATED,
    summary="Save Calculated Result Snapshot",
    description="Persists a live Playground evaluation into the database history log.",
)
async def create_playground_snapshot(
    payload: CreatePlaygroundSnapshotRequest = Body(...),
    service: PlaygroundService = Depends(get_playground_service),
) -> ApiResponse[PlaygroundSnapshotItem]:
    """Save a calculated evaluation snapshot."""
    data = await service.save_snapshot(payload)
    return ApiResponse[PlaygroundSnapshotItem](
        success=True,
        message=f"Snapshot '{data.title}' saved successfully.",
        data=data,
    )


@router.delete(
    "/snapshots/{snapshot_id}",
    response_model=ApiResponse[dict[str, int]],
    status_code=status.HTTP_200_OK,
    summary="Delete Saved Playground Snapshot",
    description="Deletes a saved snapshot entry from database history.",
)
async def delete_playground_snapshot(
    snapshot_id: int = Path(..., ge=1, description="Snapshot database ID"),
    service: PlaygroundService = Depends(get_playground_service),
) -> ApiResponse[dict[str, int]]:
    """Delete saved snapshot by ID."""
    await service.delete_snapshot(snapshot_id=snapshot_id)
    return ApiResponse[dict[str, int]](
        success=True,
        message="Snapshot deleted successfully.",
        data={"id": snapshot_id},
    )
