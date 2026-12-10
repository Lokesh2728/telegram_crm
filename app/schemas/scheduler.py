"""Pydantic schemas for Scheduled Background Jobs (Phase 8)."""

from datetime import datetime
from typing import Any, Optional
from pydantic import BaseModel, Field


class ScheduledJobItem(BaseModel):
    """Schema representing a background scheduled job."""

    id: int = Field(description="Internal job ID")
    job_name: str = Field(description="Unique job identifier")
    job_type: str = Field(description="interval, cron, one_off")
    interval_seconds: int = Field(description="Frequency in seconds")
    is_enabled: bool = Field(description="Whether the job is actively running")
    status: str = Field(description="idle, running, failed, paused")
    last_run_at: Optional[datetime] = Field(None, description="Timestamp of last run")
    next_run_at: Optional[datetime] = Field(None, description="Timestamp of next scheduled run")
    total_runs: int = Field(description="Total runs count")
    total_failures: int = Field(description="Total failures count")
    last_run_duration_seconds: Optional[float] = Field(None, description="Last execution duration in seconds")
    last_error: Optional[str] = Field(None, description="Error note from last failure")
    target_channel_id: Optional[int] = Field(None, description="Associated channel ID")
    parameters: Optional[dict[str, Any]] = Field(None, description="Job parameters")
    created_at: datetime = Field(description="Creation timestamp")


class ScheduledJobListResponse(BaseModel):
    """List of all registered scheduled background jobs."""

    total: int = Field(description="Total jobs")
    items: list[ScheduledJobItem] = Field(description="List of jobs")


class CreateOrUpdateJobRequest(BaseModel):
    """Payload to create or update a background job."""

    job_name: str = Field(..., min_length=3, max_length=64, description="Unique job identifier")
    interval_seconds: int = Field(300, ge=10, le=86400, description="Interval in seconds (10s to 24h)")
    is_enabled: bool = Field(True, description="Whether to activate immediately")
    job_type: str = Field("interval", description="interval, cron, one_off")
    target_channel_id: Optional[int] = Field(None, description="Associated channel ID")
    parameters: Optional[dict[str, Any]] = Field(None, description="Job configuration")


class JobToggleRequest(BaseModel):
    """Payload to enable or disable a background job."""

    enabled: bool = Field(..., description="True to enable, False to pause")


class JobTriggerResponse(BaseModel):
    """Result of manual background job execution trigger."""

    job_name: str = Field(description="Triggered job name")
    success: bool = Field(description="Whether execution succeeded")
    duration_seconds: float = Field(description="Execution time in seconds")
    message: str = Field(description="Result summary")

