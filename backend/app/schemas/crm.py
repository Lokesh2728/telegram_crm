"""Pydantic schemas for CRM Leads, Lifecycle & Direct Outreach (Phase 7)."""

from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field

from app.schemas.pagination import BasePaginatedResponse


class CrmContactItem(BaseModel):
    """Schema representing a CRM Contact."""

    id: int = Field(description="CRM Contact primary key")
    telegram_user_id: int = Field(description="Telegram User ID")
    first_name: str = Field(description="First name")
    last_name: Optional[str] = Field(None, description="Last name")
    username: Optional[str] = Field(None, description="Telegram handle without @")
    phone_number: Optional[str] = Field(None, description="Phone number")
    bio: Optional[str] = Field(None, description="Bio or about text")
    is_premium: bool = Field(False, description="Telegram Premium status")
    lifecycle_stage: str = Field(description="lead, join_requested, member, vip, unsubscribed")
    tags: Optional[list[str]] = Field(default_factory=list, description="Marketing tags")
    notes: Optional[str] = Field(None, description="Agent notes")
    first_source_link: Optional[str] = Field(None, description="First campaign invite link")
    associated_channel_id: Optional[int] = Field(None, description="Associated channel ID")
    last_contacted_at: Optional[datetime] = Field(None, description="Timestamp of last outreach")
    created_at: datetime = Field(description="Contact created timestamp")


class CrmContactListResponse(BasePaginatedResponse[CrmContactItem]):
    """Dynamically paginated list of CRM Contacts."""


class CrmContactUpdateRequest(BaseModel):
    """Request payload to update contact stage, tags, or notes."""

    lifecycle_stage: Optional[str] = Field(None, description="lead, member, vip, churned")
    tags: Optional[list[str]] = Field(None, description="Updated tags list")
    notes: Optional[str] = Field(None, description="Agent notes")


class CrmSendMessageRequest(BaseModel):
    """Request payload to send a direct message to a contact."""

    message_text: str = Field(..., min_length=1, max_length=4096, description="Direct message text to deliver")
    phone_number: Optional[str] = Field(None, description="Optional sending account phone")


class CrmOutreachMessageItem(BaseModel):
    """Schema representing an individual outreach message record."""

    id: int = Field(description="Message ID")
    contact_id: int = Field(description="Contact ID")
    telegram_user_id: int = Field(description="Recipient User ID")
    message_text: str = Field(description="Message body")
    status: str = Field(description="sent, failed")
    error_message: Optional[str] = Field(None, description="Error note if delivery failed")
    sent_at: datetime = Field(description="Sent timestamp")


class CrmOutreachHistoryResponse(BaseModel):
    """Outreach message history for a contact."""

    telegram_user_id: int = Field(description="Recipient User ID")
    total_messages: int = Field(description="Total messages sent")
    messages: list[CrmOutreachMessageItem] = Field(description="List of outreach messages")


class CrmImportFromRequestsResponse(BaseModel):
    """Result of importing join requesters into CRM contacts."""

    channel_id: int = Field(description="Channel ID from which requesters were imported")
    total_imported: int = Field(description="Number of contacts imported or updated in CRM")

