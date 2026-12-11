"""Pydantic schemas for Telegram Join Requests (Phase 3)."""

from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field

from app.schemas.pagination import BasePaginatedResponse


class JoinRequestItem(BaseModel):
    """Schema representing an individual join request."""

    id: int = Field(description="Internal join request database ID")
    channel_id: int = Field(description="Internal channel database ID")
    telegram_user_id: int = Field(description="Telegram User ID of the requester")
    first_name: str = Field(description="Requester first name")
    last_name: Optional[str] = Field(None, description="Requester last name")
    username: Optional[str] = Field(None, description="Requester Telegram handle without @")
    phone_number: Optional[str] = Field(None, description="Requester phone number if shared")
    bio: Optional[str] = Field(None, description="Requester profile bio / about text")
    is_bot: bool = Field(description="Whether the requester is an automated bot")
    is_premium: bool = Field(description="Whether the requester has Telegram Premium")
    invite_link: Optional[str] = Field(None, description="Invite link or campaign URL used")
    status: str = Field(description="Status: pending, approved, declined")
    requested_at: datetime = Field(description="When the user submitted the join request")
    processed_at: Optional[datetime] = Field(None, description="When an admin approved or declined the request")
    approved_by: Optional[int] = Field(None, description="Admin Telegram User ID who approved/declined")
    latest_member_event: Optional[str] = Field(None, description="Latest membership event: approved, joined, rejoined, left, removed, banned")
    latest_member_event_at: Optional[datetime] = Field(None, description="Timestamp of the latest membership event")
    member_event_admin_id: Optional[int] = Field(None, description="Admin ID for the latest membership event")
    created_at: datetime = Field(description="Record created timestamp")


class JoinRequestListResponse(BasePaginatedResponse[JoinRequestItem]):
    """Dynamically paginated list of join requests."""


class JoinRequestSummaryData(BaseModel):
    """Aggregated join request metrics for a channel."""

    channel_id: int = Field(description="Internal channel database ID")
    channel_title: str = Field(description="Channel title")
    pending_count: int = Field(description="Number of join requests waiting for approval")
    approved_count: int = Field(description="Number of approved requests")
    declined_count: int = Field(description="Number of declined requests")
    total_count: int = Field(description="Total lifetime join requests tracked")


class JoinRequestSyncData(BaseModel):
    """Result of join request discovery synchronization."""

    channel_id: int = Field(description="Internal channel database ID")
    channel_title: str = Field(description="Channel display title")
    total_found: int = Field(description="Total pending requests discovered from MTProto")
    synced_count: int = Field(description="Number of requests upserted in database")
    requests: list[JoinRequestItem] = Field(description="List of synced join requests")


class JoinRequestActionResponse(BaseModel):
    """Result of an individual join request approval or decline action."""

    channel_id: int = Field(description="Internal channel database ID")
    telegram_user_id: int = Field(description="Telegram User ID of the requester")
    action: str = Field(description="Action executed: 'approved' or 'declined'")
    status: str = Field(description="New status of the request")
    success: bool = Field(True, description="Whether the action succeeded")
    message: str = Field(description="Descriptive outcome message")


class BatchJoinRequestRequest(BaseModel):
    """Request payload for approving or declining multiple join requests."""

    user_ids: list[int] = Field(
        ...,
        min_length=1,
        max_length=100,
        description="List of Telegram user IDs to process (up to 100)",
    )
    action: str = Field(
        ...,
        pattern="^(approve|decline)$",
        description="Action to perform: 'approve' or 'decline'",
    )
    phone_number: Optional[str] = Field(
        None,
        description="Optional phone number of the managing account. Defaults to active account.",
    )


class BatchJoinRequestItemResult(BaseModel):
    """Result for an individual user in a batch operation."""

    telegram_user_id: int = Field(description="Telegram User ID")
    success: bool = Field(description="Whether the action succeeded for this user")
    status: str = Field(description="Current status or error note")
    error: Optional[str] = Field(None, description="Error message if failed")


class BatchJoinRequestActionResponse(BaseModel):
    """Response payload for a batch join request operation."""

    channel_id: int = Field(description="Internal channel database ID")
    action: str = Field(description="Action executed: 'approved' or 'declined'")
    total_requested: int = Field(description="Total user IDs provided in batch")
    successful_count: int = Field(description="Number of successfully processed requests")
    failed_count: int = Field(description="Number of failed requests")
    results: list[BatchJoinRequestItemResult] = Field(description="Per-user outcome details")


class AllJoinRequestsActionResponse(BaseModel):
    """Response payload when approving or declining all pending join requests."""

    channel_id: int = Field(description="Internal channel database ID")
    action: str = Field(description="Action executed: 'approved' or 'declined'")
    affected_count: int = Field(description="Number of join requests updated in database")
    link_filter: Optional[str] = Field(None, description="Filtered invite link if specified")
    message: str = Field(description="Descriptive outcome message")


