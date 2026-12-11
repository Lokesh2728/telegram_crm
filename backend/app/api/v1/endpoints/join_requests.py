"""Join Requests Management API Endpoints (Phase 3)."""

from typing import Optional
from fastapi import APIRouter, Body, Depends, Path, Query, status

from app.dependencies.join_request import get_join_request_service
from app.dependencies.pagination import PaginationParams, get_pagination
from app.schemas.common import ApiResponse
from app.schemas.join_request import (
    AllJoinRequestsActionResponse,
    BatchJoinRequestActionResponse,
    BatchJoinRequestRequest,
    JoinRequestActionResponse,
    JoinRequestListResponse,
    JoinRequestSummaryData,
    JoinRequestSyncData,
)
from app.services.join_request_service import JoinRequestService

router = APIRouter(prefix="/channels/{channel_id}/join-requests", tags=["Telegram Join Requests"])


@router.post(
    "/sync",
    response_model=ApiResponse[JoinRequestSyncData],
    status_code=status.HTTP_200_OK,
    summary="Fetch & Sync Pending Join Requests",
    description=(
        "Connects to Telegram MTProto and retrieves all users currently waiting in the approval queue "
        "for this channel/supergroup. Extracts user profiles (ID, name, username, bio, premium status, "
        "join timestamp, campaign link) and saves them into the database."
    ),
)
async def sync_join_requests(
    channel_id: int = Path(..., description="Internal channel database ID"),
    link: Optional[str] = Query(
        None,
        description="Optional invite link to filter join requests for a specific ad campaign or link.",
    ),
    phone_number: Optional[str] = Query(
        None,
        description="Optional phone number of the managing account. Defaults to the active account.",
    ),
    service: JoinRequestService = Depends(get_join_request_service),
) -> ApiResponse[JoinRequestSyncData]:
    """Fetch pending join requests from Telegram MTProto."""
    data = await service.sync_join_requests(
        channel_id=channel_id,
        link=link,
        phone_number=phone_number,
    )
    return ApiResponse[JoinRequestSyncData](
        success=True,
        message=f"Successfully fetched and synced {data.synced_count} pending join requests.",
        data=data,
    )


@router.get(
    "",
    response_model=ApiResponse[JoinRequestListResponse],
    status_code=status.HTTP_200_OK,
    summary="List Channel Join Requests",
    description=(
        "Returns a dynamically paginated list of join requests for a channel (default: 20 per page). "
        "Supports filtering by status (pending, approved, declined) and search by requester name or handle."
    ),
)
async def list_join_requests(
    channel_id: int = Path(..., description="Internal channel database ID"),
    status_filter: Optional[str] = Query(
        "pending",
        alias="status",
        description="Filter by request status: 'pending', 'approved', 'declined', or omit for all.",
    ),
    search: Optional[str] = Query(
        None,
        description="Search by requester first name, last name, or username.",
    ),
    start_date: Optional[str] = Query(None, description="YYYY-MM-DD start date (IST)"),
    end_date: Optional[str] = Query(None, description="YYYY-MM-DD end date (IST)"),
    live: bool = Query(False, description="Sync live from Telegram MTProto before listing"),
    pagination: PaginationParams = Depends(get_pagination),
    service: JoinRequestService = Depends(get_join_request_service),
) -> ApiResponse[JoinRequestListResponse]:
    """List join requests with dynamic pagination."""
    data = await service.list_join_requests(
        channel_id=channel_id,
        status=status_filter,
        search=search,
        start_date=start_date,
        end_date=end_date,
        live=live,
        skip=pagination.offset,
        limit=pagination.limit,
        page=pagination.page,
    )
    return ApiResponse[JoinRequestListResponse](
        success=True,
        message="Join requests retrieved successfully.",
        data=data,
    )


@router.get(
    "/summary",
    response_model=ApiResponse[JoinRequestSummaryData],
    status_code=status.HTTP_200_OK,
    summary="Get Join Request Counts & Summary",
    description="Returns aggregate counts: total pending requests waiting for approval, approved, and declined.",
)
async def get_join_request_summary(
    channel_id: int = Path(..., description="Internal channel database ID"),
    start_date: Optional[str] = Query(None, description="YYYY-MM-DD start date (IST)"),
    end_date: Optional[str] = Query(None, description="YYYY-MM-DD end date (IST)"),
    live: bool = Query(False, description="Reconcile pending queue with Telegram MTProto before summarizing"),
    service: JoinRequestService = Depends(get_join_request_service),
) -> ApiResponse[JoinRequestSummaryData]:
    """Get aggregated metrics and counts of join requests for a channel."""
    data = await service.get_summary(
        channel_id=channel_id,
        start_date=start_date,
        end_date=end_date,
        live=live,
    )
    return ApiResponse[JoinRequestSummaryData](
        success=True,
        message="Join request summary retrieved successfully.",
        data=data,
    )


@router.post(
    "/batch",
    response_model=ApiResponse[BatchJoinRequestActionResponse],
    status_code=status.HTTP_200_OK,
    summary="Batch Approve or Decline Join Requests",
    description="Processes multiple join requests in a single call (action: 'approve' or 'decline').",
)
async def batch_process_join_requests(
    channel_id: int = Path(..., description="Internal channel database ID"),
    payload: BatchJoinRequestRequest = Body(...),
    service: JoinRequestService = Depends(get_join_request_service),
) -> ApiResponse[BatchJoinRequestActionResponse]:
    """Approve or decline a batch of join requests."""
    data = await service.process_batch_join_requests(
        channel_id=channel_id,
        user_ids=payload.user_ids,
        action=payload.action,
        phone_number=payload.phone_number,
    )
    return ApiResponse[BatchJoinRequestActionResponse](
        success=True,
        message=f"Batch {payload.action} operation completed: {data.successful_count} succeeded, {data.failed_count} failed.",
        data=data,
    )


@router.post(
    "/approve-all",
    response_model=ApiResponse[AllJoinRequestsActionResponse],
    status_code=status.HTTP_200_OK,
    summary="Approve All Pending Join Requests",
    description=(
        "Approves all pending join requests for this channel in one MTProto call via "
        "messages.HideAllChatJoinRequestsRequest. Optionally filters by a specific campaign invite link."
    ),
)
async def approve_all_join_requests(
    channel_id: int = Path(..., description="Internal channel database ID"),
    link: Optional[str] = Query(None, description="Optional invite link to approve all requesters for"),
    phone_number: Optional[str] = Query(None, description="Optional managing phone number"),
    service: JoinRequestService = Depends(get_join_request_service),
) -> ApiResponse[AllJoinRequestsActionResponse]:
    """Approve all pending join requests for the channel."""
    data = await service.process_all_join_requests(
        channel_id=channel_id,
        approved=True,
        link=link,
        phone_number=phone_number,
    )
    return ApiResponse[AllJoinRequestsActionResponse](
        success=True,
        message=data.message,
        data=data,
    )


@router.post(
    "/decline-all",
    response_model=ApiResponse[AllJoinRequestsActionResponse],
    status_code=status.HTTP_200_OK,
    summary="Decline All Pending Join Requests",
    description=(
        "Declines all pending join requests for this channel in one MTProto call via "
        "messages.HideAllChatJoinRequestsRequest. Optionally filters by a specific campaign invite link."
    ),
)
async def decline_all_join_requests(
    channel_id: int = Path(..., description="Internal channel database ID"),
    link: Optional[str] = Query(None, description="Optional invite link to decline all requesters for"),
    phone_number: Optional[str] = Query(None, description="Optional managing phone number"),
    service: JoinRequestService = Depends(get_join_request_service),
) -> ApiResponse[AllJoinRequestsActionResponse]:
    """Decline all pending join requests for the channel."""
    data = await service.process_all_join_requests(
        channel_id=channel_id,
        approved=False,
        link=link,
        phone_number=phone_number,
    )
    return ApiResponse[AllJoinRequestsActionResponse](
        success=True,
        message=data.message,
        data=data,
    )


@router.post(
    "/{user_id}/approve",
    response_model=ApiResponse[JoinRequestActionResponse],
    status_code=status.HTTP_200_OK,
    summary="Approve Single Join Request",
    description="Approves a specific requester, granting them access to the channel via MTProto.",
)
async def approve_single_join_request(
    channel_id: int = Path(..., description="Internal channel database ID"),
    user_id: int = Path(..., description="Telegram User ID of the requester to approve"),
    phone_number: Optional[str] = Query(None, description="Optional managing phone number"),
    service: JoinRequestService = Depends(get_join_request_service),
) -> ApiResponse[JoinRequestActionResponse]:
    """Approve a single join request."""
    data = await service.process_single_join_request(
        channel_id=channel_id,
        telegram_user_id=user_id,
        approved=True,
        phone_number=phone_number,
    )
    return ApiResponse[JoinRequestActionResponse](
        success=True,
        message=data.message,
        data=data,
    )


@router.post(
    "/{user_id}/decline",
    response_model=ApiResponse[JoinRequestActionResponse],
    status_code=status.HTTP_200_OK,
    summary="Decline Single Join Request",
    description="Declines a specific requester's join request via MTProto.",
)
async def decline_single_join_request(
    channel_id: int = Path(..., description="Internal channel database ID"),
    user_id: int = Path(..., description="Telegram User ID of the requester to decline"),
    phone_number: Optional[str] = Query(None, description="Optional managing phone number"),
    service: JoinRequestService = Depends(get_join_request_service),
) -> ApiResponse[JoinRequestActionResponse]:
    """Decline a single join request."""
    data = await service.process_single_join_request(
        channel_id=channel_id,
        telegram_user_id=user_id,
        approved=False,
        phone_number=phone_number,
    )
    return ApiResponse[JoinRequestActionResponse](
        success=True,
        message=data.message,
        data=data,
    )


