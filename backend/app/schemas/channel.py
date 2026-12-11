"""Pydantic schemas for Telegram Channel and Group Discovery (Phase 2)."""

from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field


class ChannelPermissions(BaseModel):
    """Administrator permissions model."""

    can_invite_users: bool = Field(description="Can create invite links and approve join requests")
    can_change_info: bool = Field(description="Can change channel metadata and description")
    can_post_messages: bool = Field(description="Can post messages (broadcast channels)")
    can_edit_messages: bool = Field(description="Can edit existing messages")
    can_delete_messages: bool = Field(description="Can delete messages")
    can_restrict_members: bool = Field(description="Can ban or mute participants")
    can_promote_members: bool = Field(description="Can add or promote other administrators")
    can_manage_topics: bool = Field(description="Can manage forum topics in supergroups")


class ChannelResponse(BaseModel):
    """Detailed channel entity response schema."""

    id: int = Field(description="Internal database channel ID")
    telegram_channel_id: int = Field(description="Telegram peer ID")
    title: str = Field(description="Display title of the channel or group")
    username: Optional[str] = Field(None, description="Public handle without @")
    channel_type: str = Field(description="broadcast, supergroup, or group")
    role: str = Field(description="creator, administrator, or member")
    is_creator: bool = Field(description="Whether the user is the channel creator / owner")
    member_count: Optional[int] = Field(None, description="Subscriber or participant count")
    is_active: bool = Field(description="Whether channel is actively accessible")
    permissions: ChannelPermissions = Field(description="Detailed permissions")
    created_at: datetime = Field(description="Record creation timestamp")
    updated_at: datetime = Field(description="Last record update timestamp")
    last_synced_at: Optional[datetime] = Field(None, description="Last discovery sync timestamp")


class ChannelListResponse(BaseModel):
    """Paginated list of discovered channels."""

    total: int = Field(description="Total matching channels count")
    skip: int = Field(description="Pagination offset")
    limit: int = Field(description="Pagination limit")
    items: list[ChannelResponse] = Field(description="List of channel records")


class ChannelSyncData(BaseModel):
    """Result of channel discovery sync operation."""

    account_phone: str = Field(description="Masked phone number of the synced account")
    total_discovered: int = Field(description="Total channels and groups discovered from MTProto")
    synced_channels: list[ChannelResponse] = Field(description="List of synced channel details")


class InviteLinkItem(BaseModel):
    """Trackable Telegram invite link item."""

    link: str = Field(description="Full invite link URL")
    title: Optional[str] = Field(None, description="Custom campaign or link label")
    usage: int = Field(0, description="Total members who joined via this link")
    requested: int = Field(0, description="Pending join requests waiting on this link")
    request_needed: bool = Field(False, description="Whether admin approval is required to join")
    revoked: bool = Field(False, description="Whether this link is revoked / expired")
    permanent: bool = Field(False, description="Whether this is the permanent channel invite link")
    created_at: Optional[datetime] = Field(None, description="Link creation timestamp")
    expire_date: Optional[datetime] = Field(None, description="Expiration timestamp")


class ChannelInviteLinksResponse(BaseModel):
    """Invite links response for an individual channel."""

    channel_id: int
    channel_title: str
    telegram_channel_id: int
    total_joined_through_links: int
    total_pending_requests: int
    active_links: list[InviteLinkItem]
    revoked_links: list[InviteLinkItem]


class GlobalInviteLinksOverview(BaseModel):
    """Aggregate invite links metrics across all managed channels."""

    total_joined_through_links: int = Field(description="Gross members who entered via invite links")
    total_pending_requests: int = Field(description="Total pending join requests across links")
    total_active_links: int = Field(description="Total active tracked invite links")
    top_campaign_links: list[InviteLinkItem] = Field(description="Top performing campaign links")
    channels: list[ChannelInviteLinksResponse] = Field(description="Breakdown per channel")


class CreateInviteLinkRequest(BaseModel):
    """Payload to create a new trackable invite link."""

    title: Optional[str] = Field(None, description="Custom campaign name (e.g. NRJ_META_C4)")
    request_needed: bool = Field(True, description="Whether admin approval is required (default: True)")
    expire_date: Optional[datetime] = Field(None, description="Optional expiry timestamp")
    usage_limit: Optional[int] = Field(None, description="Optional maximum join limit")

