"""Pydantic schemas for Meta Ads Integration & Campaign Attribution (Phase 6)."""

from datetime import datetime
from typing import Literal, Optional
from pydantic import BaseModel, Field

from app.schemas.pagination import BasePaginatedResponse


class MetaActionMetricItem(BaseModel):
    """Normalized action/conversion/CPR entry extracted from Meta Insights or Telegram."""

    action_type: str = Field(description="Meta action_type or Telegram metric identifier")
    label: str = Field(description="Human-readable metric name")
    value: int = Field(default=0, description="Result count for this metric")
    cost_per_action: float = Field(default=0.0, description="Cost per result for this action")
    source: Literal["actions", "conversions", "cost_per_action_type", "telegram", "manual"] = Field(
        default="actions",
        description="Origin of the metric",
    )


class MetaCampaignItem(BaseModel):
    """Schema representing an individual Meta Ad Campaign."""

    id: int = Field(description="Internal database ID")
    ad_account_pk: Optional[int] = Field(None, description="Internal MetaAdAccount PK")
    ad_account_id: str = Field(description="Meta Ad Account ID")
    campaign_id: str = Field(description="Meta Campaign ID")
    name: str = Field(description="Campaign name")
    status: str = Field(description="Campaign status")
    effective_status: Optional[str] = Field(None, description="Meta effective status")
    objective: Optional[str] = Field(None, description="Campaign objective")
    associated_channel_id: Optional[int] = Field(None, description="Linked Telegram channel ID")
    associated_channel_title: Optional[str] = Field(None, description="Linked Telegram channel title")
    associated_invite_link: Optional[str] = Field(None, description="Linked campaign invite link")
    adsets_count: int = Field(default=0, description="Number of synced child Ad Sets")
    ads_count: int = Field(default=0, description="Number of synced child Ads")
    child_mapped_count: int = Field(default=0, description="Number of Ad Sets or Ads with explicit channel overrides")
    spend: float = Field(description="Total ad spend amount")
    currency: str = Field(description="Currency code")
    impressions: int = Field(description="Total impressions")
    reach: int = Field(default=0, description="Total unique users reached")
    frequency: float = Field(default=0.0, description="Average frequency")
    clicks: int = Field(description="Total clicks")
    inline_link_clicks: int = Field(default=0, description="Inline link clicks")
    outbound_clicks: int = Field(default=0, description="Outbound clicks")
    ctr: float = Field(default=0.0, description="Click-through rate %")
    cpc: float = Field(description="Cost per click")
    cpm: float = Field(description="Cost per thousand impressions")
    result_mode: str = Field(default="auto", description="Primary result mode: auto, meta_event, telegram_metric, manual, formula")
    result_event_name: Optional[str] = Field(None, description="Selected Meta or Telegram event key")
    result_formula_events: list[str] = Field(default_factory=list, description="Combined event keys in formula mode")
    manual_results_count: Optional[int] = Field(None, description="Manually set results count")
    manual_result_label: Optional[str] = Field(None, description="Custom display label for manual/built result")
    last_synced_at: Optional[datetime] = Field(None, description="Last sync timestamp")


class MetaCampaignListResponse(BasePaginatedResponse[MetaCampaignItem]):
    """Dynamically paginated list of Meta ad campaigns."""


class MetaCampaignSyncRequest(BaseModel):
    """Payload for initiating a Meta campaign synchronization."""

    ad_account_id: Optional[str] = Field(None, description="Ad Account ID (defaults to environment)")
    access_token: Optional[str] = Field(None, description="Meta Graph API access token")
    date_preset: str = Field("maximum", description="Date range: maximum, today, yesterday, last_7d, last_30d")
    start_date: Optional[str] = Field(None, description="Optional YYYY-MM-DD start date")
    end_date: Optional[str] = Field(None, description="Optional YYYY-MM-DD end date")


class MetaCampaignSyncResponse(BaseModel):
    """Result of Meta campaign & hierarchy synchronization."""

    ad_account_id: str = Field(description="Meta Ad Account ID (or 'ALL' across accessible accounts)")
    synced_count: int = Field(description="Number of campaigns synchronized")
    accounts_synced: int = Field(default=0, description="Number of Ad Accounts discovered and synced")
    adsets_synced: int = Field(default=0, description="Number of Ad Sets synchronized")
    ads_synced: int = Field(default=0, description="Number of Ads synchronized")
    sync_log_id: Optional[int] = Field(None, description="Recorded MetaSyncLog database ID")
    campaigns: list[MetaCampaignItem] = Field(description="List of updated campaigns")


class CreateMetaCampaignRequest(BaseModel):
    """Payload for manually registering or importing a Meta campaign."""

    campaign_id: str = Field(..., description="Unique Meta Campaign ID")
    name: str = Field(..., description="Campaign Name")
    ad_account_id: str = Field(default="act_default", description="Meta Ad Account ID")
    spend: float = Field(default=0.0, description="Spend in currency")
    currency: str = Field(default="USD", description="Currency (USD, EUR, INR)")
    clicks: int = Field(default=0, description="Total link clicks")
    impressions: int = Field(default=0, description="Total impressions")
    objective: Optional[str] = Field("OUTCOME_TRAFFIC", description="Campaign objective")
    status: str = Field(default="ACTIVE", description="Campaign status")
    associated_channel_id: Optional[int] = Field(None, description="Linked channel database ID")
    associated_invite_link: Optional[str] = Field(None, description="Linked Telegram invite link")


class LinkCampaignRequest(BaseModel):
    """Payload for linking a Meta Campaign to a Telegram channel and invite link."""

    channel_id: Optional[int] = Field(None, description="Telegram channel database ID to attribute joins to")
    invite_link: Optional[str] = Field(None, description="Campaign invite link (e.g. https://t.me/+AbCdEfGhIjK)")


class UpdateCampaignCprRuleRequest(BaseModel):
    """Payload for configuring or manually building Results & Cost Per Result (CPR) for a campaign."""

    result_mode: Literal["auto", "meta_event", "telegram_metric", "manual", "formula"] = Field(
        ...,
        description="How Results & CPR are calculated for this campaign",
    )
    result_event_name: Optional[str] = Field(
        None,
        description="Meta event name (e.g. subscribe_total, offsite_conversion.fb_pixel_custom) or Telegram metric (join_requests, approved_members)",
    )
    result_formula_events: list[str] = Field(
        default_factory=list,
        description="List of Meta/Telegram event keys to sum when result_mode='formula'",
    )
    manual_results_count: Optional[int] = Field(
        None,
        ge=0,
        description="Manually entered result count when result_mode='manual'",
    )
    manual_result_label: Optional[str] = Field(
        None,
        max_length=64,
        description="Custom label shown for Results (e.g. 'Trial Subscribes', 'Paid Leads')",
    )


class MetaAttributionReport(BaseModel):
    """Comprehensive ROI, Cost-Per-Join (CPJ), and Cost-Per-Result (CPR) Attribution Report."""

    entity_type: Literal["campaign", "adset", "ad"] = Field(
        default="campaign",
        description="Hierarchy level of this report row: campaign, adset, or ad",
    )
    entity_id: Optional[str] = Field(None, description="ID of the entity at entity_type level")
    entity_name: Optional[str] = Field(None, description="Display name of the entity at entity_type level")
    adset_id: Optional[str] = Field(None, description="Meta Ad Set ID when entity_type is adset or ad")
    adset_name: Optional[str] = Field(None, description="Meta Ad Set name when entity_type is adset or ad")
    ad_id: Optional[str] = Field(None, description="Meta Ad ID when entity_type is ad")
    ad_name: Optional[str] = Field(None, description="Meta Ad name when entity_type is ad")
    mapping_source: Literal["ad", "adset", "campaign", "unmapped"] = Field(
        default="unmapped",
        description="Effective channel mapping level following priority Ad -> Ad Set -> Campaign",
    )
    direct_channel_id: Optional[int] = Field(None, description="Explicit channel ID set directly at this level")
    direct_invite_link: Optional[str] = Field(None, description="Explicit invite link set directly at this level")
    child_mapped_count: int = Field(
        default=0,
        description="Count of child Ad Sets / Ads with explicit channel overrides",
    )
    campaign_id: str = Field(description="Meta Campaign ID")
    campaign_name: str = Field(description="Meta Campaign Name")
    ad_account_id: str = Field(description="Meta Ad Account ID")
    currency: str = Field(description="Currency code")
    objective: Optional[str] = Field(None, description="Campaign objective")
    total_spend: float = Field(description="Total ad spend on this campaign")
    total_impressions: int = Field(description="Ad impressions delivered")
    total_reach: int = Field(default=0, description="Unique users reached")
    frequency: float = Field(default=0.0, description="Average impressions per person")
    total_clicks: int = Field(description="Link clicks to Telegram")
    inline_link_clicks: int = Field(default=0, description="Inline link clicks")
    outbound_clicks: int = Field(default=0, description="Outbound clicks")
    ctr_pct: float = Field(default=0.0, description="Click-through rate percentage")
    channel_id: Optional[int] = Field(None, description="Associated channel ID")
    channel_title: Optional[str] = Field(None, description="Associated channel title")
    invite_link: Optional[str] = Field(None, description="Associated Telegram invite link")
    total_join_requests: int = Field(description="Telegram join requests generated by this campaign")
    total_approved_members: int = Field(description="Approved members gained from this campaign")
    total_pending_requests: int = Field(description="Pending requests currently in queue")
    cost_per_pending_request: float = Field(default=0.0, description="Cost per Pending Join Request (Spend / Pending Requests)")
    cost_per_join: float = Field(description="Cost Per Join Request (CPJ = Spend / Total Requests)")
    cost_per_approved_member: float = Field(description="Cost Per Approved Subscriber (CPS = Spend / Approved Members)")
    click_to_join_rate_pct: float = Field(description="Click-to-Join conversion rate percentage (Requests / Clicks * 100)")
    # Custom / Built Results & CPR fields
    result_mode: str = Field(default="auto", description="Active CPR rule mode")
    result_event_name: Optional[str] = Field(None, description="Active result event key")
    result_formula_events: list[str] = Field(default_factory=list, description="Event keys summed when formula mode is active")
    manual_results_count: Optional[int] = Field(None, description="Saved manual results count if configured")
    manual_result_label: Optional[str] = Field(None, description="Custom display label if configured")
    primary_results: int = Field(default=0, description="Computed primary result count for CPR")
    primary_result_label: str = Field(default="Results", description="Human-readable label for primary results")
    cost_per_result: float = Field(default=0.0, description="Computed Cost Per Result (CPR)")
    is_live_data: bool = Field(default=False, description="True when fetched live from Meta Graph API for date range")
    date_start: Optional[str] = Field(None, description="Effective start date (YYYY-MM-DD)")
    date_stop: Optional[str] = Field(None, description="Effective end date (YYYY-MM-DD)")
    events_breakdown: list[MetaActionMetricItem] = Field(
        default_factory=list,
        description="Full Meta actions/conversions/cost_per_action_type & Telegram metrics breakdown",
    )


class MetaAttributionSummary(BaseModel):
    """Aggregate overall costings and conversion rates across all filtered campaigns."""

    total_campaigns: int = Field(default=0, description="Total campaigns matching active filters")
    currency: str = Field(default="INR", description="Account currency code")
    total_spend: float = Field(default=0.0, description="Sum of spend across filtered campaigns")
    total_impressions: int = Field(default=0, description="Sum of impressions across filtered campaigns")
    total_reach: int = Field(default=0, description="Sum of reach across filtered campaigns")
    total_clicks: int = Field(default=0, description="Sum of clicks across filtered campaigns")
    overall_ctr_pct: float = Field(default=0.0, description="Blended CTR % (total_clicks / total_impressions * 100)")
    overall_cpc: float = Field(default=0.0, description="Blended CPC (total_spend / total_clicks)")
    overall_cpm: float = Field(default=0.0, description="Blended CPM (total_spend / total_impressions * 1000)")
    total_results: int = Field(default=0, description="Sum of primary results across filtered campaigns")
    overall_cpr: float = Field(default=0.0, description="Blended CPR (total_spend / total_results)")
    total_join_requests: int = Field(default=0, description="Sum of Telegram join requests")
    total_approved_members: int = Field(default=0, description="Sum of approved Telegram members")
    total_pending_requests: int = Field(default=0, description="Sum of pending Telegram requests")
    overall_cost_per_pending: float = Field(default=0.0, description="Blended Cost per Pending Request (total_spend / total_pending_requests)")
    overall_cpj: float = Field(default=0.0, description="Blended CPJ (total_spend / total_join_requests)")
    overall_cps: float = Field(default=0.0, description="Blended CPS (total_spend / total_approved_members)")
    overall_conv_rate_pct: float = Field(default=0.0, description="Blended click-to-join conversion rate %")


class MetaAttributionListResponse(BasePaginatedResponse[MetaAttributionReport]):
    """Dynamically paginated, searchable, and sortable list of Meta attribution reports."""

    summary: Optional[MetaAttributionSummary] = Field(
        None,
        description="Overall aggregated costings across all campaigns matching filters",
    )


class MetaAdAccountItem(BaseModel):
    """Schema representing a discovered Meta Ad Account."""

    id: int
    account_id: str
    raw_account_id: Optional[str] = None
    name: str
    account_status: Optional[int] = None
    currency: str = "USD"
    timezone_name: Optional[str] = None
    amount_spent: float = 0.0
    balance: float = 0.0
    is_active: bool = True
    sync_status: str = "idle"
    last_sync_error: Optional[str] = None
    last_synced_at: Optional[datetime] = None
    campaigns_count: int = 0
    adsets_count: int = 0
    ads_count: int = 0


class MetaAdAccountListResponse(BasePaginatedResponse[MetaAdAccountItem]):
    """Paginated list of accessible Meta Ad Accounts."""


class MetaAdSetItem(BaseModel):
    """Schema representing a Meta Ad Set with both direct and inherited channel mapping."""

    id: int
    adset_id: str
    ad_account_id: str
    campaign_id: str
    campaign_name: Optional[str] = None
    name: str
    status: str
    effective_status: Optional[str] = None
    optimization_goal: Optional[str] = None
    daily_budget: Optional[float] = None
    lifetime_budget: Optional[float] = None
    associated_channel_id: Optional[int] = None
    associated_channel_title: Optional[str] = None
    associated_invite_link: Optional[str] = None
    effective_channel_id: Optional[int] = None
    effective_channel_title: Optional[str] = None
    effective_invite_link: Optional[str] = None
    mapping_source: Literal["ad", "adset", "campaign", "unmapped"] = "unmapped"
    spend: float = 0.0
    currency: str = "USD"
    impressions: int = 0
    reach: int = 0
    clicks: int = 0
    ctr: float = 0.0
    cpc: float = 0.0
    cpm: float = 0.0
    ads_count: int = 0
    last_synced_at: Optional[datetime] = None


class MetaAdSetListResponse(BasePaginatedResponse[MetaAdSetItem]):
    """Paginated list of Meta Ad Sets."""


class MetaAdItem(BaseModel):
    """Schema representing an individual Meta Ad with priority Ad -> Ad Set -> Campaign channel resolution."""

    id: int
    ad_id: str
    ad_account_id: str
    campaign_id: str
    campaign_name: Optional[str] = None
    adset_id: str
    adset_name: Optional[str] = None
    name: str
    status: str
    effective_status: Optional[str] = None
    creative_id: Optional[str] = None
    associated_channel_id: Optional[int] = None
    associated_channel_title: Optional[str] = None
    associated_invite_link: Optional[str] = None
    effective_channel_id: Optional[int] = None
    effective_channel_title: Optional[str] = None
    effective_invite_link: Optional[str] = None
    mapping_source: Literal["ad", "adset", "campaign", "unmapped"] = "unmapped"
    spend: float = 0.0
    currency: str = "USD"
    impressions: int = 0
    reach: int = 0
    clicks: int = 0
    ctr: float = 0.0
    cpc: float = 0.0
    cpm: float = 0.0
    last_synced_at: Optional[datetime] = None


class MetaAdListResponse(BasePaginatedResponse[MetaAdItem]):
    """Paginated list of Meta Ads."""


class MetaSyncLogItem(BaseModel):
    """Historical or active Meta Graph API synchronization run status."""

    id: int
    status: str
    trigger_source: str
    ad_account_id: Optional[str] = None
    accounts_discovered: int = 0
    accounts_synced: int = 0
    campaigns_synced: int = 0
    adsets_synced: int = 0
    ads_synced: int = 0
    errors_count: int = 0
    error_summary: Optional[str] = None
    started_at: datetime
    completed_at: Optional[datetime] = None
    duration_seconds: Optional[float] = None


class MetaSyncStatusResponse(BaseModel):
    """Current and historical Meta Ads synchronization status & hierarchy summary."""

    latest_sync: Optional[MetaSyncLogItem] = None
    recent_logs: list[MetaSyncLogItem] = Field(default_factory=list)
    total_accounts: int = 0
    total_campaigns: int = 0
    total_adsets: int = 0
    total_ads: int = 0


class MetaFullSyncResponse(BaseModel):
    """Result payload returned after full multi-account hierarchy synchronization."""

    sync_log_id: int
    status: str
    accounts_discovered: int
    accounts_synced: int
    campaigns_synced: int
    adsets_synced: int
    ads_synced: int
    errors_count: int
    error_summary: Optional[str] = None
    duration_seconds: float
    accounts: list[MetaAdAccountItem] = Field(default_factory=list)
