"""Channel & Group Discovery and Permissions Inspection API Endpoints (Phase 2)."""

from typing import Optional
from fastapi import APIRouter, Depends, Path, Query, status

from app.dependencies.channel import get_channel_service
from app.schemas.channel import (
    ChannelInviteLinksResponse,
    ChannelListResponse,
    ChannelResponse,
    ChannelSyncData,
    CreateInviteLinkRequest,
    GlobalInviteLinksOverview,
    InviteLinkItem,
)
from app.schemas.common import ApiResponse
from app.services.channel_service import ChannelService

router = APIRouter(prefix="/channels", tags=["Telegram Channels & Groups"])


@router.post(
    "/sync",
    response_model=ApiResponse[ChannelSyncData],
    status_code=status.HTTP_200_OK,
    summary="Synchronize & Discover Channels",
    description=(
        "Connects to Telegram MTProto using the active authenticated session, scans all accessible "
        "dialogs, categorizes channels, supergroups, and basic groups, inspects administrator permissions "
        "(such as invite users, post messages, etc.), and persists the metadata to the database."
    ),
)
async def sync_channels(
    phone_number: Optional[str] = Query(
        None,
        description="Optional phone number of the account to sync. Defaults to primary active account.",
    ),
    admin_only: bool = Query(
        True,
        description="If true (default), only fetches channels where you are creator or administrator.",
    ),
    service: ChannelService = Depends(get_channel_service),
) -> ApiResponse[ChannelSyncData]:
    """Scan and synchronize channels from Telegram MTProto."""
    data = await service.sync_channels(
        phone_number=phone_number,
        admin_only=admin_only,
    )
    return ApiResponse[ChannelSyncData](
        success=True,
        message=f"Successfully discovered and synchronized {data.total_discovered} channels and groups.",
        data=data,
    )


@router.get(
    "",
    response_model=ApiResponse[ChannelListResponse],
    status_code=status.HTTP_200_OK,
    summary="List Discovered Channels & Groups",
    description=(
        "Returns a paginated list of discovered channels and groups. Supports filtering by role "
        "(creator, administrator, member), channel type (broadcast, supergroup, group), or only channels "
        "where the account has invite/join request management permissions."
    ),
)
async def list_channels(
    phone_number: Optional[str] = Query(
        None,
        description="Optional phone number of the account. Defaults to primary active account.",
    ),
    role: Optional[str] = Query(
        None,
        description="Filter by role: 'creator', 'administrator', or 'member'",
    ),
    channel_type: Optional[str] = Query(
        None,
        description="Filter by type: 'broadcast', 'supergroup', or 'group'",
    ),
    can_invite_only: bool = Query(
        False,
        description="If true, returns only channels where the user can manage join requests (can_invite_users=True)",
    ),
    admin_only: bool = Query(
        True,
        description="If true (default), returns only channels where you are creator or administrator.",
    ),
    skip: int = Query(0, ge=0, description="Pagination offset"),
    limit: int = Query(50, ge=1, le=100, description="Items per page"),
    service: ChannelService = Depends(get_channel_service),
) -> ApiResponse[ChannelListResponse]:
    """List tracked channels and groups with filters."""
    data = await service.list_channels(
        phone_number=phone_number,
        role=role,
        channel_type=channel_type,
        can_invite_only=can_invite_only,
        admin_only=admin_only,
        skip=skip,
        limit=limit,
    )
    return ApiResponse[ChannelListResponse](
        success=True,
        message="Channels retrieved successfully.",
        data=data,
    )


@router.get(
    "/invite-links/overview",
    response_model=ApiResponse[GlobalInviteLinksOverview],
    status_code=status.HTTP_200_OK,
    summary="Global Invite Links & Attribution Overview",
    description="Returns aggregate metrics on members joined via invite links, top campaign links, and per-channel breakdown.",
)
async def get_invite_links_overview(
    service: ChannelService = Depends(get_channel_service),
) -> ApiResponse[GlobalInviteLinksOverview]:
    """Retrieve global invite links metrics and top campaign links."""
    data = await service.get_global_invite_links_overview()
    return ApiResponse[GlobalInviteLinksOverview](
        success=True,
        message="Invite links overview retrieved successfully.",
        data=data,
    )


@router.get(
    "/{channel_id}/invite-links",
    response_model=ApiResponse[ChannelInviteLinksResponse],
    status_code=status.HTTP_200_OK,
    summary="Get Channel Invite Links",
    description="Returns all active and revoked invite links for a channel, including usage and join request counters.",
)
async def get_channel_invite_links(
    channel_id: int = Path(..., description="Internal database channel ID"),
    service: ChannelService = Depends(get_channel_service),
) -> ApiResponse[ChannelInviteLinksResponse]:
    """Retrieve invite links for a specific channel."""
    data = await service.get_channel_invite_links(channel_id=channel_id)
    return ApiResponse[ChannelInviteLinksResponse](
        success=True,
        message="Channel invite links retrieved successfully.",
        data=data,
    )


@router.post(
    "/{channel_id}/invite-links",
    response_model=ApiResponse[InviteLinkItem],
    status_code=status.HTTP_200_OK,
    summary="Create Tracked Invite Link",
    description="Creates a new invite link with optional campaign title and join request approval requirement.",
)
async def create_channel_invite_link(
    channel_id: int = Path(..., description="Internal database channel ID"),
    payload: CreateInviteLinkRequest = None,
    service: ChannelService = Depends(get_channel_service),
) -> ApiResponse[InviteLinkItem]:
    """Generate a new invite link for a channel."""
    if payload is None:
        payload = CreateInviteLinkRequest()
    data = await service.create_channel_invite_link(channel_id=channel_id, request=payload)
    return ApiResponse[InviteLinkItem](
        success=True,
        message="Invite link created successfully.",
        data=data,
    )


@router.get(
    "/{channel_id}/raw-report",
    response_model=ApiResponse[dict],
    status_code=status.HTTP_200_OK,
    summary="Get Full Channel Raw Report",
    description="Returns complete raw channel info, admins, kicked/banned, invite links, pending requests, admin log, recent members, broadcast stats, and day report.",
)
async def get_channel_raw_report(
    channel_id: int = Path(..., description="Internal database channel ID"),
    days_ago: int = Query(1, ge=0, le=30, description="Day report offset in IST (0=today, 1=yesterday)"),
    service: ChannelService = Depends(get_channel_service),
) -> ApiResponse[dict]:
    """Fetch complete raw Telegram channel report."""
    data = await service.get_raw_report(channel_id=channel_id, days_ago=days_ago)
    return ApiResponse[dict](
        success=True,
        message="Channel raw report generated successfully.",
        data=data,
    )


@router.get(
    "/{channel_id}",
    response_model=ApiResponse[ChannelResponse],
    status_code=status.HTTP_200_OK,
    summary="Get Channel Details & Permissions",
    description="Returns detailed metadata and granular administrator rights for a specific channel ID.",
)
async def get_channel_detail(
    channel_id: int = Path(..., description="Internal database channel ID"),
    service: ChannelService = Depends(get_channel_service),
) -> ApiResponse[ChannelResponse]:
    """Retrieve detailed channel information by ID."""
    data = await service.get_channel(channel_id=channel_id)
    return ApiResponse[ChannelResponse](
        success=True,
        message="Channel details retrieved successfully.",
        data=data,
    )

