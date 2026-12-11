"""Lifecycle & Churn Analytics Schema definitions."""

from typing import Any, List, Optional
from pydantic import BaseModel, Field


class ChannelLifecycleItem(BaseModel):
    """Lifecycle, member retention, and churn metrics for an individual channel."""

    channel_id: int = Field(description="Internal database channel ID")
    telegram_channel_id: int = Field(description="Telegram peer channel ID")
    channel_title: str = Field(description="Channel title")
    total_joined: int = Field(default=0, description="Gross historical members joined / approved")
    current_members: int = Field(default=0, description="Net active members currently in the channel")
    total_left: int = Field(default=0, description="Calculated or audited members who left/churned")
    active_leads: int = Field(default=0, description="Prospective leads in CRM (lead, join_requested)")
    active_clients: int = Field(default=0, description="Active clients in CRM (member, vip)")
    churned_clients: int = Field(default=0, description="Contacts marked churned in CRM")
    retention_rate_pct: float = Field(default=100.0, description="Percentage of joined members still retained")
    churn_rate_pct: float = Field(default=0.0, description="Attrition / churn percentage")


class GlobalLifecycleSummary(BaseModel):
    """Global aggregated acquisition, retention, churn and lead funnel metrics."""

    total_channels: int = Field(description="Total channels tracked")
    total_joined_historical: int = Field(description="Total historical gross joins across all channels")
    total_current_active_members: int = Field(description="Total live active subscribers")
    total_left_channel: int = Field(description="Total users who left channels (churned)")
    total_active_leads_pipeline: int = Field(description="Active leads awaiting conversion in CRM")
    total_active_clients: int = Field(description="Active verified clients in CRM")
    total_joined_through_links: int = Field(default=0, description="Total members joined via invite links")
    total_pending_join_requests: int = Field(default=0, description="Total pending join requests across links")
    overall_retention_rate_pct: float = Field(description="Overall retention percentage")
    overall_churn_rate_pct: float = Field(description="Overall churn percentage")
    channels_breakdown: List[ChannelLifecycleItem] = Field(default_factory=list, description="Per-channel lifecycle metrics")
    recent_churn_events: List[dict[str, Any]] = Field(default_factory=list, description="Recent participant leave events")

