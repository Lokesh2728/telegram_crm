"""Scheduled Background Jobs & Automation API Endpoints (Phase 8)."""

from fastapi import APIRouter, Body, Depends, Path, status

from app.dependencies.scheduler import get_scheduler_service
from app.schemas.common import ApiResponse
from app.schemas.scheduler import (
    CreateOrUpdateJobRequest,
    JobToggleRequest,
    JobTriggerResponse,
    ScheduledJobItem,
    ScheduledJobListResponse,
)
from app.services.scheduler_service import SchedulerService

router = APIRouter(prefix="/jobs", tags=["Background Automation & Scheduled Jobs"])


@router.get(
    "",
    response_model=ApiResponse[ScheduledJobListResponse],
    status_code=status.HTTP_200_OK,
    summary="List Scheduled Background Jobs",
    description="Returns all registered background automation tasks, their execution intervals, status, and run history.",
)
async def list_scheduled_jobs(
    service: SchedulerService = Depends(get_scheduler_service),
) -> ApiResponse[ScheduledJobListResponse]:
    """List scheduled jobs."""
    data = await service.list_jobs()
    return ApiResponse[ScheduledJobListResponse](
        success=True,
        message="Scheduled jobs retrieved successfully.",
        data=data,
    )


@router.post(
    "",
    response_model=ApiResponse[ScheduledJobItem],
    status_code=status.HTTP_200_OK,
    summary="Create or Update Scheduled Job",
    description="Registers a new background automation task or updates its frequency interval and configuration parameters.",
)
async def upsert_scheduled_job(
    payload: CreateOrUpdateJobRequest = Body(...),
    service: SchedulerService = Depends(get_scheduler_service),
) -> ApiResponse[ScheduledJobItem]:
    """Create or update scheduled job."""
    data = await service.upsert_job(payload)
    return ApiResponse[ScheduledJobItem](
        success=True,
        message=f"Job '{data.job_name}' saved successfully.",
        data=data,
    )


@router.post(
    "/{job_name}/toggle",
    response_model=ApiResponse[ScheduledJobItem],
    status_code=status.HTTP_200_OK,
    summary="Enable or Pause Scheduled Job",
    description="Enables or temporarily pauses execution of a scheduled automation task.",
)
async def toggle_scheduled_job(
    job_name: str = Path(..., description="Unique job identifier"),
    payload: JobToggleRequest = Body(...),
    service: SchedulerService = Depends(get_scheduler_service),
) -> ApiResponse[ScheduledJobItem]:
    """Enable or pause scheduled job."""
    data = await service.toggle_job(job_name=job_name, enabled=payload.enabled)
    action_text = "enabled" if payload.enabled else "paused"
    return ApiResponse[ScheduledJobItem](
        success=True,
        message=f"Job '{job_name}' has been {action_text}.",
        data=data,
    )


@router.post(
    "/{job_name}/trigger",
    response_model=ApiResponse[JobTriggerResponse],
    status_code=status.HTTP_200_OK,
    summary="Manually Trigger Scheduled Job Now",
    description="Executes a background task immediately outside of its regular schedule and returns execution duration.",
)
async def trigger_scheduled_job(
    job_name: str = Path(..., description="Unique job identifier"),
    service: SchedulerService = Depends(get_scheduler_service),
) -> ApiResponse[JobTriggerResponse]:
    """Manually trigger background job."""
    data = await service.trigger_job_now(job_name=job_name)
    return ApiResponse[JobTriggerResponse](
        success=True,
        message=data.message,
        data=data,
    )

