"""Pydantic schemas for the Dynamic Control Playground."""

from datetime import datetime
from typing import Literal, Optional
from pydantic import BaseModel, Field

from app.schemas.meta_ads import MetaActionMetricItem
from app.schemas.pagination import BasePaginatedResponse


class PlaygroundEvaluateRequest(BaseModel):
    """Input controls for live Playground evaluation."""

    level: Literal["campaign", "adset", "ad"] = Field("campaign", description="Meta hierarchy level")
    entity_id: Optional[str] = Field(None, description="Campaign, Ad Set, or Ad ID (falls back to campaign_id)")
    campaign_id: Optional[str] = Field(None, description="Meta Campaign ID (backward compatible)")
    channel_id: int = Field(..., ge=1, description="Target Telegram Channel DB ID")
    start_date: Optional[str] = Field(None, description="Optional YYYY-MM-DD start date (IST)")
    end_date: Optional[str] = Field(None, description="Optional YYYY-MM-DD end date (IST)")
    refresh: bool = Field(False, description="Force refresh cached Meta & Telegram metrics")


class PlaygroundEvaluationResult(BaseModel):
    """Live dynamic calculated attribution metrics for a Campaign/AdSet/Ad + Channel + Date Range pairing."""

    entity_type: Literal["campaign", "adset", "ad"] = "campaign"
    entity_id: Optional[str] = None
    entity_name: Optional[str] = None
    campaign_id: str
    campaign_name: str
    channel_id: int
    channel_title: str
    date_start: Optional[str] = None
    date_end: Optional[str] = None
    is_live_data: bool = False
    currency: str = "INR"

    # Meta performance inputs
    total_spend: float = 0.0
    total_impressions: int = 0
    total_reach: int = 0
    total_clicks: int = 0
    ctr_pct: float = 0.0
    cpc: float = 0.0
    cpm: float = 0.0
    primary_results: int = 0
    primary_result_label: str = "Results"
    cost_per_result: float = 0.0

    # Channel-wide Telegram funnel inputs
    total_join_requests: int = 0
    total_pending_requests: int = 0
    total_approved_members: int = 0
    total_declined_requests: int = 0

    # Calculated ROI / unit economics
    cost_per_pending_request: float = 0.0
    cost_per_join: float = 0.0
    cost_per_approved_member: float = 0.0
    click_to_join_rate_pct: float = 0.0

    evaluated_at: datetime
    events_breakdown: list[MetaActionMetricItem] = Field(default_factory=list)


class CreatePlaygroundSnapshotRequest(BaseModel):
    """Payload to save a calculated Playground evaluation into database history."""

    title: Optional[str] = Field(None, max_length=255, description="Optional label for this saved calculation")
    notes: Optional[str] = Field(None, description="Optional notes")
    campaign_id: str = Field(..., min_length=1)
    campaign_name: str = Field(..., min_length=1)
    channel_id: int = Field(..., ge=1)
    channel_title: str = Field(..., min_length=1)
    date_start: Optional[str] = None
    date_end: Optional[str] = None
    is_live_data: bool = False
    currency: str = "INR"

    total_spend: float = Field(0.0, ge=0.0)
    total_impressions: int = Field(0, ge=0)
    total_reach: int = Field(0, ge=0)
    total_clicks: int = Field(0, ge=0)
    ctr_pct: float = Field(0.0, ge=0.0)
    primary_results: int = Field(0, ge=0)
    primary_result_label: str = "Results"
    cost_per_result: float = Field(0.0, ge=0.0)

    total_join_requests: int = Field(0, ge=0)
    total_pending_requests: int = Field(0, ge=0)
    total_approved_members: int = Field(0, ge=0)
    total_declined_requests: int = Field(0, ge=0)


class PlaygroundSnapshotItem(BaseModel):
    """Saved Playground evaluation snapshot stored in DB."""

    id: int
    title: str
    notes: Optional[str] = None
    campaign_id: str
    campaign_name: str
    channel_id: Optional[int] = None
    channel_title: str
    date_start: Optional[str] = None
    date_end: Optional[str] = None
    is_live_data: bool
    currency: str

    total_spend: float
    total_impressions: int
    total_reach: int
    total_clicks: int
    ctr_pct: float
    cpc: float
    cpm: float
    primary_results: int
    primary_result_label: str
    cost_per_result: float

    total_join_requests: int
    total_pending_requests: int
    total_approved_members: int
    total_declined_requests: int

    cost_per_pending_request: float
    cost_per_join: float
    cost_per_approved_member: float
    click_to_join_rate_pct: float
    created_at: datetime


class PlaygroundSnapshotListResponse(BasePaginatedResponse[PlaygroundSnapshotItem]):
    """Paginated list of saved Playground calculation snapshots."""
